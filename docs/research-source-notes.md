# Research Source Notes

Last reviewed: 2026-04-19

This file maps each research source URL from the project spec to its recommended access method, API or machine-access availability, authentication requirements, scraping restrictions, and implementation priority.

The research workflow must support both configured sources and ad hoc source URLs supplied by the user at runtime. Ad hoc URLs are accepted as input, but they still have to follow each target site's access rules.

Priority scale:

| Priority | Meaning |
| --- | --- |
| P0 | Implement first. Strong fit for automated research workflows. |
| P1 | Implement early. Good source, usually with API or bulk metadata support. |
| P2 | Implement after core sources. Useful but narrower, key-gated, or less central. |
| P3 | Manual or fallback source. Avoid automated collection unless a compliant API or data export is confirmed. |
| P4 | Reference only. Do not automate by default. |

## Summary Table

| Source URL | Access Method | API / Machine Access | Auth Required | Scraping Restrictions | Priority |
| --- | --- | --- | --- | --- | --- |
| https://arxiv.org/ | Official API, OAI-PMH, RSS, bulk options | Yes | No | Do not crawl the website broadly; use machine interfaces and polite rates | P0 |
| https://scholar.google.com/ | Manual search, alerts, citation export | No official public API | N/A | Do not scrape automated search results; Google flags automated search traffic | P4 |
| https://citeseerx.ist.psu.edu/ | Web search/manual discovery | No stable public API confirmed | N/A | Treat as manual unless official data endpoint is confirmed | P3 |
| http://www.arxiv-sanity.com/ | Manual discovery/reference only | No stable public API | N/A | Prefer arXiv API directly; do not depend on this site for automation | P3 |
| https://doaj.org/ | API, OAI-PMH, CSV, public dump, website search | Yes | Usually no for public metadata; keys may apply for publisher actions | Use official metadata interfaces; avoid scraping website pages | P1 |
| https://openai.com/research/ | Curated web source/manual seed list | No dedicated research API confirmed | No for public pages | Avoid broad crawling; fetch known pages sparingly if needed | P2 |
| https://www.researchgate.net/ | Manual reference only | No public API for this use case | Login often required | Terms prohibit scripts, robots, scraping, or copying content from the service | P4 |
| https://open.ieee.org/ | IEEE Open Access portal and IEEE Xplore APIs | Yes | Usually yes for IEEE Xplore APIs | Use APIs or open access pages; do not scrape Xplore pages | P2 |
| https://www.semanticscholar.org/ | Official REST APIs and datasets | Yes | No for many endpoints; key recommended or required for some endpoints/higher limits | Use API and license terms; avoid website scraping | P0 |
| https://hal.science/ | Official HAL search API | Yes | No for public search API | Use API; avoid broad page scraping | P1 |
| https://www.mdpi.com/ | Publisher pages, article XML/PDF pages, Crossref/DOAJ metadata | Partial; no general public search API confirmed | No for public pages | XML pages can trigger robot checks; prefer Crossref/DOAJ/Semantic Scholar metadata | P2 |
| https://paperswithcode.com/ | Official data dumps, GitHub data repo, website | Yes, via data dumps/repos | No for public data dumps | Prefer data dumps; avoid scraping dynamic website pages | P1 |
| User-provided ad hoc URLs | URL intake, canonicalization, metadata extraction, known-source routing | Depends on URL | Depends on URL | Follow target-site rules; fail closed on CAPTCHA, login walls, or unclear terms | P0 |

## Ad Hoc User-Provided URLs

The workflow should accept user-provided source URLs in addition to the configured research sources.

Supported ad hoc URL types:

- Paper landing pages
- Direct PDF links
- arXiv abstract or PDF links
- DOI resolver links
- Semantic Scholar paper links
- Publisher article pages
- GitHub repositories
- Dataset pages
- Benchmark pages
- Technical documentation pages
- Research blog posts
- Manually supplied Google Scholar or ResearchGate links as references only

Recommended processing order:

1. Normalize and validate the URL.
2. Detect known source patterns such as arXiv, DOI, Semantic Scholar, GitHub, Papers with Code, HAL, DOAJ, IEEE, MDPI, OpenAI Research, Google Scholar, or ResearchGate.
3. If a known source has an official API or metadata endpoint, route through that connector instead of fetching the page directly.
4. Extract canonical identifiers where possible: DOI, arXiv ID, Semantic Scholar paper ID, GitHub owner/repo, PubMed ID, OpenAlex ID, or publisher URL.
5. For direct PDFs, download only the requested file, enforce size/time limits, and extract metadata/text with a PDF parser.
6. For HTML pages, extract only standard metadata, citation tags, Open Graph tags, JSON-LD, and visible article text when terms allow.
7. If the page requires login, shows CAPTCHA, blocks automated access, or has unclear terms, store the URL as `manual_reference` and do not fetch content automatically.
8. Deduplicate ad hoc sources against configured-source results using canonical URL, DOI, arXiv ID, normalized title, and author/year signals.

Ad hoc URL input format:

```json
{
  "query": "Compare recent approaches to multi-agent orchestration in LLM systems.",
  "source_urls": [
    "https://arxiv.org/abs/2401.00001",
    "https://github.com/example/research-code",
    "https://example.org/paper.pdf"
  ]
}
```

Ad hoc URL output metadata should include:

```text
user_provided_url
canonical_url
resolved_source_type
access_method_used
manual_reference_only
fetch_status
fetch_error
content_type
content_length
retrieved_at
license
terms_note
```

Implementation priority: P0

Implementation notes:

- Ad hoc URL intake should be part of the first shared tool layer, because it gives the user a way to supply sources that the configured connectors miss.
- The source-intake tool should be shared across all framework implementations.
- The first version can support arXiv URLs, direct PDFs, GitHub repositories, DOI URLs, and generic HTML metadata extraction.
- Restricted sources such as Google Scholar and ResearchGate should be accepted as references but not automatically scraped.

## Source Details

### 1. arXiv

URL: https://arxiv.org/

Recommended access method:

- Use the official arXiv API for search and metadata.
- Use OAI-PMH for metadata harvesting.
- Use RSS for recent category feeds where useful.
- Use bulk access options only when the project needs large-scale offline metadata or full-text processing.

API / machine access:

- API endpoint: `https://export.arxiv.org/api/query`
- OAI-PMH endpoint: `https://export.arxiv.org/oai2`
- No API key is required for normal metadata API usage.

Scraping restrictions:

- Do not crawl arXiv listing pages or download indiscriminately.
- arXiv explicitly asks automated users to use machine-access interfaces such as OAI-PMH, the arXiv API, RSS, and bulk data.
- Implement request throttling, retries with backoff, a clear `User-Agent`, and query-size limits.

Implementation priority: P0

Implementation notes:

- Start here for the first automated paper discovery tool.
- Parse Atom XML into the shared `ResearchSource` schema.
- Store arXiv IDs, abstract URLs, PDF URLs, authors, categories, publication date, and updated date.

### 2. Google Scholar

URL: https://scholar.google.com/

Recommended access method:

- Use manually during research and study-note writing.
- Use Google Scholar alerts manually if helpful.
- Use citation export manually for specific papers.

API / machine access:

- No official public Google Scholar API is available for this project.

Scraping restrictions:

- Do not automate Google Scholar result scraping.
- Google documents automated searches from robots, computer programs, automated services, and search scrapers as automated traffic that can trigger blocking or CAPTCHA.

Implementation priority: P4

Implementation notes:

- Treat Google Scholar as a human research aid, not an automated data source.
- For automated discovery, prefer Semantic Scholar, arXiv, DOAJ, HAL, and Papers with Code.

### 3. CiteSeerX

URL: https://citeseerx.ist.psu.edu/

Recommended access method:

- Use website search manually unless an official machine-access endpoint is confirmed.
- Treat results as supplementary because availability and access behavior may be less predictable than arXiv or Semantic Scholar.

API / machine access:

- No stable official public API was confirmed for this project spec.

Scraping restrictions:

- Do not scrape by default.
- If a future official data/API endpoint is found, document the endpoint, terms, rate limits, and fields before implementing.

Implementation priority: P3

Implementation notes:

- Use as a fallback source for older computer science papers.
- Prefer Semantic Scholar for automated citation graph and metadata workflows.

### 4. arXiv Sanity Preserver

URL: http://www.arxiv-sanity.com/

Recommended access method:

- Manual discovery/reference only.
- Prefer the direct arXiv API for automation.

API / machine access:

- No stable public API should be assumed.
- The original open-source project is available at https://github.com/karpathy/arxiv-sanity-preserver.

Scraping restrictions:

- Do not depend on the website for automated collection.
- If a self-hosted instance is used later, document that separately and keep it outside the default source pipeline.

Implementation priority: P3

Implementation notes:

- This source is useful for understanding paper recommendation UX.
- It should not be part of the first automated implementation.

### 5. Directory of Open Access Journals

URL: https://doaj.org/

Recommended access method:

- Use DOAJ metadata interfaces.
- Prefer API, OAI-PMH, public data dump, CSV, or Atom feed depending on the use case.

API / machine access:

- DOAJ documents multiple metadata access methods: API, OAI-PMH, CSV, Atom feed, public data dump, OpenURL, and website search.
- API keys may be needed for some publisher-side actions, but public metadata access should be evaluated separately during implementation.

Scraping restrictions:

- Use official metadata access methods.
- Avoid scraping website search result pages.

Implementation priority: P1

Implementation notes:

- Good source for peer-reviewed open-access journal articles.
- Useful as a complement to preprint-heavy arXiv results.
- Map DOAJ article records into the shared metadata schema and preserve journal/license metadata.

### 6. OpenAI Research

URL: https://openai.com/research/

Recommended access method:

- Use as a curated source for OpenAI research publications, system cards, safety posts, and technical reports.
- Prefer manual curation or fetching known article URLs over broad crawling.

API / machine access:

- No dedicated public research API was confirmed.
- The research index is available at https://openai.com/research/index/.

Scraping restrictions:

- Do not broadly crawl the site.
- If fetching known pages, use low request rates and preserve canonical URLs.

Implementation priority: P2

Implementation notes:

- Use this source for vendor-authored research and system-card material.
- It is not a general academic-search source.
- Store source type as `vendor_research` rather than `academic_index`.

### 7. ResearchGate

URL: https://www.researchgate.net/

Recommended access method:

- Manual reference only.
- Use when a human provides a specific ResearchGate link or when taking study notes.

API / machine access:

- No public API for this project use case.

Scraping restrictions:

- Do not automate ResearchGate access.
- ResearchGate terms prohibit using mechanisms, scripts, robots, crawlers, browser plugins, or similar technology to access, scrape, or copy content, data, or profiles from the service.

Implementation priority: P4

Implementation notes:

- Keep it out of the automated source-discovery pipeline.
- If a paper is found there, try to resolve the canonical DOI, publisher page, arXiv page, Semantic Scholar record, or author-hosted PDF instead.

### 8. IEEE Open / IEEE Xplore

URL: https://open.ieee.org/

Recommended access method:

- Use IEEE Open for open-access discovery.
- Use IEEE Xplore APIs where available and permitted.

API / machine access:

- IEEE Xplore documents APIs including Metadata Search, IEEE Open Access, Full-Text Access, and DOI lookup.
- API access may require registration, keys, and IEEE terms.

Scraping restrictions:

- Do not scrape IEEE Xplore pages.
- Use APIs or manually curated open-access pages.
- Respect access limitations between open-access full text and subscription/chargeable full text.

Implementation priority: P2

Implementation notes:

- Implement after the fully open and easier APIs.
- Start with open-access metadata and DOI lookup.
- Keep credentials optional and disabled by default.

### 9. Semantic Scholar

URL: https://www.semanticscholar.org/

Recommended access method:

- Use the official Semantic Scholar APIs.
- Use datasets for offline or bulk workflows if needed.

API / machine access:

- Academic Graph API: `https://api.semanticscholar.org/graph/v1`
- Recommendations API: `https://api.semanticscholar.org/recommendations/v1`
- Datasets API: `https://api.semanticscholar.org/datasets/v1`
- Many endpoints are public but rate-limited. API keys are recommended and may be required for some endpoints or higher limits.

Scraping restrictions:

- Use the API and API license terms.
- Do not scrape the website.

Implementation priority: P0

Implementation notes:

- Implement alongside arXiv as a core source.
- Strong fit for metadata enrichment, citation counts, author records, recommendations, references, citations, abstracts, and open-access PDF links.

### 10. HAL

URL: https://hal.science/

Recommended access method:

- Use the official HAL search API.

API / machine access:

- Search API endpoint: `https://api.archives-ouvertes.fr/search/`
- Supports query parameter `q`.
- Default response format is JSON.
- Other formats include XML, XML-TEI, BibTeX, EndNote, RSS, Atom, and CSV.

Scraping restrictions:

- Use the API rather than scraping website pages.
- Use pagination or cursor-based access for larger result sets.

Implementation priority: P1

Implementation notes:

- Good source for open-access European and French institutional research.
- Useful for international coverage beyond arXiv.

### 11. MDPI

URL: https://www.mdpi.com/

Recommended access method:

- Prefer metadata from Crossref, DOAJ, Semantic Scholar, or the article DOI.
- Use MDPI article pages manually or with specific known URLs only when necessary.
- Use article XML/PDF links only when access is allowed and the page does not block automation.

API / machine access:

- No general public MDPI search API was confirmed for this project spec.
- Some article pages expose XML/PDF links, but XML pages may trigger robot checks.

Scraping restrictions:

- Do not broad-scrape MDPI.
- Avoid automating against pages that show robot checks.
- Respect article-specific license terms.

Implementation priority: P2

Implementation notes:

- MDPI is useful as an open-access publisher source, but it should not be the first automated connector.
- Prefer resolving MDPI records through DOI metadata providers first.

### 12. Papers with Code

URL: https://paperswithcode.com/

Recommended access method:

- Use the official data dumps.
- Use the GitHub data repository as the primary implementation reference.

API / machine access:

- Data repository: https://github.com/paperswithcode/paperswithcode-data
- The data repository provides downloadable datasets behind Papers with Code, including papers with abstracts, paper-code links, evaluation tables, methods, and datasets.
- Data is documented as regenerated daily in the repository README.

Scraping restrictions:

- Prefer official data dumps.
- Do not scrape dynamic website pages by default.

Implementation priority: P1

Implementation notes:

- Excellent source for linking papers to code repositories, datasets, tasks, methods, and evaluation tables.
- Use as an enrichment source after arXiv and Semantic Scholar identify candidate papers.

## Recommended Implementation Order

1. arXiv
2. Semantic Scholar
3. Papers with Code
4. DOAJ
5. HAL
6. IEEE Open / IEEE Xplore APIs
7. OpenAI Research
8. MDPI through DOI/Crossref/DOAJ/Semantic Scholar metadata
9. CiteSeerX manual/fallback
10. arXiv Sanity manual/fallback
11. Google Scholar manual only
12. ResearchGate manual only

## First Connector Set

For the first working multi-agent research workflow, implement only:

1. arXiv API
2. Semantic Scholar API
3. Papers with Code data dump or paper-code lookup

This gives enough coverage for recent AI research while avoiding sources with unclear or restrictive automated-access rules.

## Shared Connector Rules

All automated source connectors must:

1. Use official APIs, feeds, data dumps, or documented machine interfaces where available.
2. Include request throttling and retries with exponential backoff.
3. Use a clear `User-Agent` with project name and contact placeholder.
4. Cache responses during local development.
5. Store canonical URLs and access timestamps.
6. Preserve license and source-attribution metadata where available.
7. Avoid scraping search result pages unless the source explicitly allows it.
8. Fail closed when blocked by CAPTCHA, robot checks, login walls, or unclear terms.

## Suggested Shared Schema Fields

Each connector should map results into the shared source schema:

```text
source_id
source_name
source_url
access_method
canonical_url
title
authors
publication_date
updated_date
abstract
doi
arxiv_id
venue
publisher
pdf_url
code_url
dataset_url
citation_count
reference_count
license
keywords
source_priority
retrieved_at
raw_metadata
```

## Source References

- arXiv robots and machine access guidance: https://info.arxiv.org/help/robots.html
- arXiv API endpoint: https://export.arxiv.org/api/query
- Google automated traffic guidance: https://support.google.com/websearch/answer/86640
- Google Scholar help: https://scholar.google.com/intl/en/scholar/help.html
- CiteSeerX: https://citeseerx.ist.psu.edu/
- arXiv Sanity Preserver repository: https://github.com/karpathy/arxiv-sanity-preserver
- DOAJ metadata help: https://doaj.org/docs/faq/
- OpenAI Research: https://openai.com/research/
- OpenAI Research Index: https://openai.com/research/index/
- ResearchGate Terms of Service: https://www.researchgate.net/terms-of-service
- IEEE Xplore API documentation: https://developer.ieee.org/docs
- Semantic Scholar API: https://www.semanticscholar.org/product/api
- Semantic Scholar API tutorial: https://www.semanticscholar.org/product/api/tutorial
- HAL search API documentation: https://api.archives-ouvertes.fr/docs/search
- MDPI: https://www.mdpi.com/
- Papers with Code data repository: https://github.com/paperswithcode/paperswithcode-data
