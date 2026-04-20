"""Markdown renderer for ResearchReport."""

from __future__ import annotations

from shared.schemas import ResearchReport


def render_markdown(report: ResearchReport, critique: str | None) -> str:
    lines: list[str] = []
    lines.append(f"# Research Report — {report.query}\n")
    lines.append("## Executive Summary\n")
    lines.append(report.executive_summary.strip() + "\n")

    for s in report.sections:
        lines.append(f"## {s.heading}\n")
        lines.append(s.body_markdown.strip() + "\n")
        if s.cited_paper_ids:
            lines.append(f"*Cited:* {', '.join(f'`{i}`' for i in s.cited_paper_ids)}\n")

    lines.append("## Compared Findings\n")
    lines.append(report.compared_findings.strip() + "\n")

    if report.open_questions:
        lines.append("## Open Questions\n")
        for q in report.open_questions:
            lines.append(f"- {q}")
        lines.append("")

    lines.append("## Sources\n")
    for p in report.sources:
        pid = p.arxiv_id or p.doi or p.semantic_scholar_id or "-"
        date = p.publication_date.isoformat() if p.publication_date else "n.d."
        authors = ", ".join(p.authors[:3]) + (" et al." if len(p.authors) > 3 else "")
        lines.append(f"- `{pid}` [{p.title}]({p.url}) — {authors} ({date}) [{p.source_platform}]")
    lines.append("")

    if critique:
        lines.append("## Critique\n")
        lines.append(critique.strip() + "\n")

    if report.confidence is not None:
        lines.append(f"\n*Overall confidence: {report.confidence:.2f}*")

    return "\n".join(lines)
