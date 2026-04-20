"""LLM-as-judge scoring for research reports.

Rubric (0.0 - 1.0 per dimension):
  - source_coverage     : did the report use the available sources well?
  - claim_grounding     : are claims cited to specific papers?
  - structure_adherence : does the report match ResearchReport shape?
  - factual_consistency : do claims match what cited sources say?

Judge model defaults to local Ollama. Set EVAL_JUDGE=openai for a GPT-4o
second opinion; requires OPENAI_API_KEY.
"""

from __future__ import annotations

import json
import os
from typing import Literal

import httpx
from pydantic import BaseModel, ConfigDict, Field

from shared.schemas import ResearchReport

JudgeKind = Literal["ollama", "openai"]

JUDGE_PROMPT_SYSTEM = """You are a strict research-report JUDGE.

You will be given a research query, a report, and the paper list the report
was built from. Score the report on four dimensions, each in [0.0, 1.0]:

  source_coverage     — Did the report meaningfully use the available
                        sources? Penalize if most papers are ignored or
                        mentioned only once.
  claim_grounding     — Are specific claims cited to paper IDs? Penalize
                        uncited factual statements and over-general citations.
  structure_adherence — Does the report follow the ResearchReport shape
                        (executive_summary, sections, compared_findings,
                        open_questions, sources)?
  factual_consistency — Do the report's claims match what the cited sources
                        actually say? Penalize contradictions and stretches.

Return STRICTLY valid JSON, no prose, matching:

  {
    "source_coverage":     {"score": 0.0-1.0, "justification": "..."},
    "claim_grounding":     {"score": 0.0-1.0, "justification": "..."},
    "structure_adherence": {"score": 0.0-1.0, "justification": "..."},
    "factual_consistency": {"score": 0.0-1.0, "justification": "..."},
    "overall":             {"score": 0.0-1.0, "justification": "..."}
  }

Be willing to give low scores. A report that merely looks polished but fails
to cite or synthesize should score below 0.5.
"""


class DimScore(BaseModel):
    model_config = ConfigDict(extra="forbid")

    score: float = Field(ge=0.0, le=1.0)
    justification: str


class JudgeScore(BaseModel):
    model_config = ConfigDict(extra="forbid")

    judge_kind: JudgeKind
    judge_model: str
    source_coverage: DimScore
    claim_grounding: DimScore
    structure_adherence: DimScore
    factual_consistency: DimScore
    overall: DimScore


def _build_user_prompt(report: ResearchReport) -> str:
    sources_brief = [
        {
            "id": p.arxiv_id or p.doi or p.semantic_scholar_id or str(p.url),
            "title": p.title,
            "abstract": (p.abstract or "")[:600],
            "summary": p.summary,
        }
        for p in report.sources
    ]
    payload = {
        "query": report.query,
        "report": report.model_dump(mode="json"),
        "sources_brief": sources_brief,
    }
    return json.dumps(payload, ensure_ascii=False)[:30000]  # cap tokens


async def _ollama_judge(user_prompt: str) -> str:
    base = os.environ.get("OLLAMA_BASE_URL", "http://host.docker.internal:11434")
    model = os.environ.get("EVAL_OLLAMA_JUDGE_MODEL") or os.environ.get(
        "OLLAMA_MODEL", "gemma4:31b-it-bf16"
    )
    async with httpx.AsyncClient(timeout=httpx.Timeout(connect=10.0, read=120.0)) as c:
        r = await c.post(
            f"{base}/api/chat",
            json={
                "model": model,
                "stream": False,
                "format": "json",
                "messages": [
                    {"role": "system", "content": JUDGE_PROMPT_SYSTEM},
                    {"role": "user", "content": user_prompt},
                ],
                "options": {"temperature": 0.0},
            },
        )
        r.raise_for_status()
        return r.json()["message"]["content"]


async def _openai_judge(user_prompt: str) -> str:
    key = os.environ.get("OPENAI_API_KEY")
    if not key:
        raise RuntimeError("EVAL_JUDGE=openai requires OPENAI_API_KEY")
    model = os.environ.get("EVAL_OPENAI_JUDGE_MODEL", "gpt-4o")
    base = os.environ.get("OPENAI_BASE_URL", "https://api.openai.com/v1")
    async with httpx.AsyncClient(timeout=httpx.Timeout(connect=10.0, read=120.0)) as c:
        r = await c.post(
            f"{base}/chat/completions",
            headers={"Authorization": f"Bearer {key}"},
            json={
                "model": model,
                "temperature": 0.0,
                "response_format": {"type": "json_object"},
                "messages": [
                    {"role": "system", "content": JUDGE_PROMPT_SYSTEM},
                    {"role": "user", "content": user_prompt},
                ],
            },
        )
        r.raise_for_status()
        return r.json()["choices"][0]["message"]["content"]


async def judge_report(report: ResearchReport) -> JudgeScore:
    kind: JudgeKind = (os.environ.get("EVAL_JUDGE", "ollama")).lower()  # type: ignore[assignment]
    prompt = _build_user_prompt(report)

    raw: str
    model_name: str
    if kind == "openai":
        raw = await _openai_judge(prompt)
        model_name = os.environ.get("EVAL_OPENAI_JUDGE_MODEL", "gpt-4o")
    else:
        raw = await _ollama_judge(prompt)
        model_name = os.environ.get("EVAL_OLLAMA_JUDGE_MODEL") or os.environ.get(
            "OLLAMA_MODEL", "gemma4:31b-it-bf16"
        )
        kind = "ollama"

    data = json.loads(raw)
    return JudgeScore(
        judge_kind=kind,
        judge_model=model_name,
        source_coverage=DimScore(**data["source_coverage"]),
        claim_grounding=DimScore(**data["claim_grounding"]),
        structure_adherence=DimScore(**data["structure_adherence"]),
        factual_consistency=DimScore(**data["factual_consistency"]),
        overall=DimScore(**data["overall"]),
    )
