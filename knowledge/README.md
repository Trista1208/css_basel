# Knowledge base for the CSS voicebot (Apertus 8B RAG)

Built by `bag-scraper build-rag` on 2026-12-04T14:31:44.210220+00:00. 11404 chunks from 2477 sources.

Public information on Swiss basic health insurance (KVG/LAMal): federal law, BAG, ch.ch,
priminfo, kvg.org, AHV/IV, the ombudsman and CSS, plus hand-written answers for the
challenge's test cases. The crawl was curated: drug lists, tariffs, reports, letters to
insurers, supplementary-insurance terms and forms were removed (see `curation.md`).

Rebuild (about 1 hour of crawling, then seconds): see `scraper/README.md`, then
`cd scraper && uv run bag-scraper build-rag && uv run bag-scraper publish`.

## Files

| File | Use |
| --- | --- |
| `chunks.jsonl` | All chunks, ordered core -> extended -> background, then by authority |
| `chunks.core.jsonl` | Minimum scope only (franchise, Selbstbehalt, cap, calendar year, children, sample bills, ombudsman) |
| `chunks.<lang>.jsonl` | Per language (de, fr, it); only in the build folder, not in the published copy |
| `sources.jsonl` | One row per source page/article/PDF with a ready `citation` |
| `corpus/<site>/*.md` | Every source as Markdown with front matter (url, publisher, date) |
| `eval/test_questions.jsonl` | The 10 challenge test cases: question, intent, expected behaviour, expected sources |
| `system_prompt.md` | Answer rules for Apertus |
| `manifest.json` | Counts per site / language / topic / tier, and the curation counts |
| `curation.md` | What was kept and dropped, and why (the full log `curation.jsonl` stays in the build folder) |

## Chunk fields

- `text_for_embedding`: embed this (title > section, then text)
- `context`: paste this into the prompt (publisher, date, title, text)
- `citation`: show this to the user
- `url`, `title`, `section`, `page` (PDF page), `last_modified` (YYYY-MM-DD, source date)
- `site`, `publisher`, `authority` (`authority` | `curated` | `ombudsman` | `insurer` | `synthetic`), `authority_rank` (1 = most authoritative)
- `tier` (`core` | `extended` | `background`), `topics` (keyword tags), `lang`, `also_at` (duplicate URLs)

## Recommended pipeline

1. Route the question (Apertus, JSON): intent = explain | calculate | clarify | recommendation | personal_data | out_of_scope.
2. Retrieve top 4-6 chunks: filter `lang` to the question language (plus `de` fallback), prefer `tier=core`,
   boost `authority_rank` 1. `bag-scraper ask "..."` does this with BM25; a multilingual embedding model on
   `text_for_embedding` improves paraphrase recall.
3. Compute any amounts in code (franchise -> 10% Selbstbehalt -> cap 700 adults / 350 children,
   Art. 64 KVG, Art. 103 KVV), never in the model.
4. Generate with `system_prompt.md` + the `context` of each hit labelled [Q1]..[Qn].
5. Validate: every [Qn] exists, every number equals the calculator's.

## Sources

| Site | Publisher | Kind | Sources | Chunks |
| --- | --- | --- | --- | --- |
| ahviv | Informationsstelle AHV/IV | authority | 2 | 30 |
| bag | Bundesamt für Gesundheit (BAG) | authority | 231 | 2106 |
| chch | ch.ch – Portal der Schweizer Behörden | authority | 28 | 151 |
| css | CSS Versicherung | insurer | 544 | 5188 |
| curated | Kuratierte Erklärung (aus den zitierten Quellen) | curated | 27 | 27 |
| fedlex | Fedlex – Systematische Rechtssammlung des Bundes | authority | 1381 | 2131 |
| kvg | Gemeinsame Einrichtung KVG | authority | 178 | 773 |
| ombudsman | Ombudsman Krankenversicherung | ombudsman | 15 | 397 |
| priminfo | Priminfo (BAG-Prämienrechner) | authority | 69 | 594 |
| provider | CSS-Challenge (synthetische Beispiele) | synthetic | 2 | 7 |
