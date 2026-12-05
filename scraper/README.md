# bag-scraper

A polite scraper for Swiss health-insurance information. It turns public pages from federal authorities, CSS and the ombudsman, plus the federal law texts, into one clean, cited knowledge base. The output is built for retrieval-augmented generation (RAG) with a small model such as **Apertus 8B**, for the CSS voicebot challenge.

## Sources

| Key | Source | Kind | What it adds |
| --- | --- | --- | --- |
| `bag` | www.bag.admin.ch | authority | KVG basics, premiums, benefits, tariffs, medicines (+ linked PDFs) |
| `chch` | www.ch.ch | authority | Plain-language explanations: costs, franchise, Selbstbehalt, switching |
| `priminfo` | www.priminfo.admin.ch | authority | Official premium site: models, franchises, premium reductions, FAQ |
| `kvg` | www.kvg.org | authority | Gemeinsame Einrichtung KVG: EU/EFTA, treatment abroad, insurance obligation |
| `ombudsman` | om-kv.ch | ombudsman | Where to send people with disputes (the "refer" step) |
| `ahviv` | www.ahv-iv.ch | authority | Cantonal offices for premium reduction; EL reimburses Franchise/Selbstbehalt (up to CHF 1,000/year) |
| `css` | www.css.ch | insurer | CSS insurance models, bills, changing your franchise, contact channels |
| `fedlex` | fedlex.admin.ch | authority | KVG, KVV, KLV law texts, one source per article (e.g. Art. 103 KVV) |
| `provider` | challenge data | synthetic | The two synthetic sample bills (Anna, Lea) as tables |

`bag-scraper sites` lists the web profiles. Each profile sets the topic filter, languages, start pages and site-specific cleanup ([src/bag_scraper/sites.py](src/bag_scraper/sites.py)).

## Setup

Requires [uv](https://docs.astral.sh/uv/).

```bash
uv sync
```

## Build everything

```bash
# 1. Crawl all web sources (German, French, Italian) with linked PDFs  (~45-60 min, 1 request/s)
uv run bag-scraper crawl-all --lang de fr it --documents

# 2. Federal law: KVG, KVV, KLV from Fedlex, newest version in force
uv run bag-scraper law

# 3. The challenge's synthetic bills + the 10 test questions
uv run bag-scraper provider --dir "path/to/basel-css-main/data"

# 4. Merge into one curated RAG corpus: data/rag/  (+ the hand-written answers in curated/)
uv run bag-scraper build-rag

# 5. Copy what the bot needs into the committed knowledge base: ../knowledge/ (repo root)
uv run bag-scraper publish

# 6. Check retrieval against the 10 test questions, and try a question
uv run bag-scraper eval
uv run bag-scraper ask "Was ist der Unterschied zwischen Franchise und Selbstbehalt?"
uv run bag-scraper ask "Franchise 300, Rechnung 1000 Franken" --prompt   # full prompt for Apertus
```

Every step caches HTTP responses in `data/<site>/cache/`, so re-runs are fast and do not hit the sites again (`--refresh` to force).

One site only:

```bash
uv run bag-scraper crawl --site css --lang de fr          # uses the CSS profile's topic filter
uv run bag-scraper crawl --site bag --all-pages           # whole site, no topic filter
uv run bag-scraper crawl --site chch --max-pages 20       # small trial run
```

## Curation: what goes into the RAG corpus

The crawl is broad on purpose: every health-insurance page and every linked PDF, about 6,000 PDFs. Most of that is wrong for a customer bot on an 8B model. Examples: BAG drug lists, tariff annexes, consultation responses, research and HTA reports, supervision data, letters to insurers, CSS supplementary-insurance terms and kvg.org forms. Before curation they made up 95% of the chunks and pushed the useful passages out of the top 5.

`build-rag` therefore keeps only:

| Kept | Rule ([src/bag_scraper/curation.py](src/bag_scraper/curation.py)) |
| --- | --- |
| Law (KVG, KVV, KLV) and the challenge bills | always |
| Web pages | all, except BAG pages on specialist topics (drug lists, tariffs, legislative projects and votes, statistics, supervision, research, commissions) and CSS non-health products |
| BAG PDFs | consumer allow-list only: the guide "Die obligatorische Krankenversicherung", Prämienberatung, fact sheets (switching insurer, franchises, premium regions, premium reduction, differentiated cost share), insurance-card FAQ, cross-border workers |
| CSS PDFs | basic insurance only: cost-sharing calculation sheets, the bill reading guide, product sheets and rules of the models (Hausarzt, Callmed, Multimed, Gesundheitspraxis) |
| kvg.org / others | information sheets and FAQs; no forms, certificates or checklists |
| Hand-written answers (`curated/`) | always, tier `core` (see [curated/README.md](curated/README.md)) |

Every source must also pass a text-quality check: enough letters, not a table dump, at most 150,000 characters. Each decision is logged in `data/rag/curation.jsonl` (keep/drop + reason), and `data/rag/curation.md` summarises it for the technical report. `--no-curation` keeps everything.

## Output

```
data/
  <site>/                 one folder per source (bag, css, chch, priminfo, kvg, ombudsman, fedlex, provider)
    pages.jsonl           url, lang, title, breadcrumbs, last_modified, text (Markdown), links ...
    documents.jsonl       linked PDFs with extracted text (with --documents)
    markdown/*.md         readable copy of every page
    chunks.jsonl          per-site chunks
    site.json             publisher name and kind (used for citations)
  rag/                    the merged knowledge base: see data/rag/README.md
    chunks.jsonl          all chunks, core first
    chunks.core.jsonl     the challenge's minimum scope only (start here with an 8B model)
    chunks.<lang>.jsonl   per language
    sources.jsonl         one row per source, with a ready citation
    corpus/<site>/*.md    one Markdown file per source (the challenge asks for Markdown)
    eval/test_questions.jsonl   the 10 test cases with intent + expected sources
    system_prompt.md      prompt rules: cite, clarify, no recommendation, no personal data
    manifest.json         counts per site, language, topic, tier, curation
    curation.jsonl / .md  every crawled source with keep/drop and the reason
curated/                  hand-written answers (Markdown + sources), merged as tier core
../knowledge/             `publish` copy of data/rag for the voicebot (committed; no per-language files, no curation.jsonl)
```

### A chunk in `data/rag/chunks.jsonl`

```json
{
  "id": "fedlex-3f1c...-000",
  "site": "fedlex", "publisher": "Fedlex – Systematische Rechtssammlung des Bundes",
  "authority": "authority", "authority_rank": 1, "tier": "core",
  "lang": "de", "type": "page",
  "title": "Art. 103 KVV – Franchise und Selbstbehalt", "section": "",
  "url": "https://www.fedlex.admin.ch/eli/cc/1995/3867_3867_3867/de#art_103",
  "last_modified": "2026-08-01",
  "topics": ["deductible", "cost_sharing", ...],
  "text": "1 Die Franchise nach Artikel 64 ... beträgt 300 Franken je Kalenderjahr. ...",
  "text_for_embedding": "Art. 103 KVV – Franchise und Selbstbehalt\n\n1 Die Franchise ...",
  "context": "Quelle: Fedlex ... | Stand: 2026-08-01\nTitel: Art. 103 KVV ...\n\n1 Die Franchise ...",
  "citation": "Fedlex ...: Art. 103 KVV – Franchise und Selbstbehalt (Stand 2026-08-01) – https://..."
}
```

- **Embed** `text_for_embedding`, **paste** `context` into the prompt, **show** `citation` to the user.
- `tier`: `core` = the challenge's minimum scope (franchise, Selbstbehalt, annual cap, calendar year, children vs adults, sample bills, ombudsman); `extended` = models, premiums, premium reduction, hospital, abroad, switching ...; `background` = everything else (e.g. drug-listing PDFs, tariffs).
- `authority`: prefer `authority` sources for rules, use `insurer` (CSS) for CSS processes and contact channels, never treat `synthetic` as a rule.

## Why it is shaped like this (Apertus 8B)

- **Small chunks** (≤1200 characters, about 300 tokens): 4–6 chunks plus instructions fit easily, and an 8B model stays focused.
- **Provenance in the text** (`context`): the model sees publisher, date and title next to every passage, which makes `[Q1]`-style citations reliable.
- **Law articles as single sources**: "Art. 103 Abs. 3 KVV: the treatment date counts" is a perfect, short, citable chunk.
- **Duplicates merged** (ch.ch publishes some pages twice); `also_at` lists the other URLs.
- **Arithmetic stays out of the model**: the sample-bill tables are in the corpus for explanation, but compute amounts in code.

## Tests

```bash
uv run pytest
```

The tests run against a small local copy of a site (sitemap, robots.txt, pages, a PDF), so they need no internet.

## Notes

- **Be polite.** Keep `--delay` at 1 second or more. All sites allow crawling in robots.txt; robots.txt is respected.
- **Content selection.** The page body comes from `<main>` / `#main-content` (or a site-specific selector). Collapsed accordions are kept, and their titles become headings. If a layout changes and yields almost no text, [trafilatura](https://trafilatura.readthedocs.io/) is used as a fallback.
- **Premium figures** are published as open data (opendata.swiss / priminfo); use those datasets for exact numbers, not scraped text.
- **Terms of use.** Content belongs to its publishers. Show users where answers come from; CSS content is insurer information, not law.
