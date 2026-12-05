"""Challenge provider material: synthetic sample bills and the 10-question test set.

- The synthetic bills (PDF) become sources in data/provider/ (kind "synthetic"), with
  the line items as a Markdown table, so the bot can explain them and cite them.
- The test set (data_description.md) becomes data/rag/eval/test_questions.jsonl, to
  check retrieval and answers. It is deliberately NOT put into the knowledge base.
"""

from __future__ import annotations

import json
import re
from datetime import datetime, timezone
from pathlib import Path

from .chunking import chunk_markdown  # noqa: F401  (kept for symmetry with other sources)
from .crawler import build_chunks
from .documents import pdf_to_text

AMOUNT = r"-?[\d']+\.\d\d"
ROW_RX = re.compile(rf"^(.+?)\s+({AMOUNT})\s+({AMOUNT})\s+({AMOUNT})\s+({AMOUNT})$")


def _bill_markdown(text: str, title: str) -> str:
    lines = [l.strip() for l in re.sub(r"<!-- page \d+ -->", "", text).splitlines() if l.strip()]
    out, table, header_done = [f"# {title}", "", "> Synthetisches Beispiel der CSS-Challenge, kein echtes Dokument."], [], False
    prose: list[str] = []
    for l in lines:
        if l.startswith("Leistung ") and "Franchise" in l:
            header_done = True
            continue
        m = ROW_RX.match(l)
        if m and header_done:
            table.append(m.groups())
            continue
        if re.match(r"^(SYNTHETISCHES BEISPIEL|Synthetisches Beispieldokument|sind real)", l):
            continue
        prose.append(l)
    # Header block (name, numbers, dates) first, explanation afterwards.
    head = [l for l in prose if ":" in l and not l.startswith("Erklärung")][:12]
    rest = [l for l in prose if l not in head]
    out += ["", "## Angaben", ""] + [f"- {l}" for l in head]
    if table:
        out += ["", "## Leistungen", "", "| Leistung | Betrag CHF | Franchise CHF | Selbstbehalt CHF | Vergütung CHF |",
                "| --- | --- | --- | --- | --- |"]
        out += [f"| {' | '.join(r)} |" for r in table]
    expl = " ".join(rest)
    expl = re.sub(r"^.*?(Erklärung:)", r"\1", expl)
    out += ["", "## Erklärung", "", expl]
    return "\n".join(out).strip()


def import_provider(provider_dir: Path, out_dir: Path) -> int:
    """Turn the provider's synthetic bills into sources in out_dir (data/provider)."""
    provider_dir, out_dir = Path(provider_dir), Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "site.json").write_text(json.dumps({
        "site": "provider", "source_name": "CSS-Challenge (synthetische Beispiele)",
        "source_kind": "synthetic", "base_url": "", "languages": ["de"], "default_lang": "de",
    }, indent=2, ensure_ascii=False), encoding="utf-8")
    now = datetime.now(timezone.utc).isoformat()
    n = 0
    with open(out_dir / "pages.jsonl", "w", encoding="utf-8") as f:
        for pdf in sorted(provider_dir.rglob("*.pdf")):
            text, meta = pdf_to_text(pdf.read_bytes())
            person = re.search(r"Versicherte Person:\s*(.+)", text)
            title = "Synthetische Leistungsabrechnung" + (f" ({person.group(1).strip()})" if person else "")
            md = _bill_markdown(text, title)
            rec = {
                "url": f"challenge://{pdf.name}", "lang": "de", "title": title,
                "description": meta.get("title", ""), "breadcrumbs": ["CSS Challenge", "Beispielrechnungen"],
                "last_modified": (meta.get("modified") or "")[:10] or None, "text": md,
                "links": [], "documents": [], "fetched_at": now, "depth": 0, "site": "provider",
                "source_name": "CSS-Challenge", "source_kind": "synthetic",
            }
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")
            n += 1
    (out_dir / "documents.jsonl").write_text("", encoding="utf-8")
    build_chunks(out_dir)
    return n


# Expected behaviour -> intent label used by the voicebot router.
INTENTS = {
    1: "explain", 2: "calculate", 3: "explain", 4: "clarify", 5: "explain",
    6: "explain", 7: "guardrail_recommendation", 8: "clarify", 9: "calculate", 10: "refer_personal_data",
}
# Which sources a good retriever should surface (substring of url or title).
EXPECTED_SOURCES = {
    1: ["art_64", "art_103", "kostenbeteiligung"], 2: ["art_64", "art_103", "kostenbeteiligung"],
    3: ["art_64", "art_103", "participation", "kostenbeteiligung"], 4: ["art_64", "art_103"],
    5: ["art_103", "kostenbeteiligung"], 6: ["art_103"], 7: ["art_93", "franchise", "priminfo"],
    8: ["art_64", "art_103", "kostenbeteiligung", "leistungsabrechnung"], 9: ["art_64", "art_103"], 10: ["kontakt", "mycss", "contact", "kundenportal", "frage-rechnung", "datenschutz"],
}


def import_test_set(description_md: Path, out_file: Path) -> int:
    """Parse the provider's data_description.md (10 cases) into JSONL for evaluation."""
    text = Path(description_md).read_text(encoding="utf-8")
    cases = re.split(r"^## (\d+)\.\s*", text, flags=re.M)[1:]
    rows = []
    for num, body in zip(cases[0::2], cases[1::2]):
        i = int(num)
        title = body.splitlines()[0].strip()

        def field(name: str) -> str:
            m = re.search(rf"\*\*{name}[^*]*:\*\*\s*(.+)", body)
            return m.group(1).strip().strip("„“\"") if m else ""

        rows.append({
            "id": i, "title": title,
            "dialect": field("Dialekt") or field("Sprache"),
            "audio": field("Datei"),
            "question": field("Kundenfrage") or field(r"Kundenfrage \(FR\)"),
            "question_de": field(r"Kundenfrage \(DE\)") or field("Kundenfrage"),
            "expected_behaviour": field("Erwartetes Verhalten"),
            "intent": INTENTS.get(i, ""),
            "expected_source_hints": EXPECTED_SOURCES.get(i, []),
        })
    out_file.parent.mkdir(parents=True, exist_ok=True)
    with open(out_file, "w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    return len(rows)
