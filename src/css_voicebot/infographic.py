"""Sketchnote-style infographic (SVG) shown above every answer.

Apertus designs the *content* (title, central idea, 3-5 branches with icon + short points) as JSON from
the retrieved sources; this module *draws* it: a central icon, curved hand-drawn arrows, highlighted
headings, emoji icons. Calculations and bills are drawn from calculator.py directly, so every number
in a picture is exact. No image-generation model: they misspell text and invent numbers.
"""

from __future__ import annotations

import base64
import json
import math
import random
import re
from dataclasses import dataclass, field
from html import escape

from .calculator import CostSplit, chf

ICONS = {
    "money": "💰", "bill": "🧾", "doctor": "🩺", "hospital": "🏥", "calendar": "📅", "shield": "🛡️",
    "scale": "⚖️", "law": "📜", "idea": "💡", "warning": "⚠️", "phone": "📞", "person": "👤",
    "family": "👨‍👩‍👧", "child": "🧒", "pill": "💊", "chart": "📊", "check": "✅", "question": "❓",
    "swiss": "🇨🇭", "insurance": "🏛️", "calculator": "🧮", "piggybank": "🐧", "clock": "⏰", "lock": "🔒",
    "search": "🔎", "handshake": "🤝", "document": "📄", "percent": "💯", "stop": "🛑", "heart": "❤️",
}
MARKERS = ["#fde68a", "#bfdbfe", "#bbf7d0", "#fbcfe8", "#ddd6fe"]
INK, ARROW = "#1f2937", "#2563eb"
FONT = "'Segoe Print','Comic Sans MS','Comic Neue','Chalkboard SE','Bradley Hand',cursive"
TITLE_FONT = "'Segoe UI','Helvetica Neue',Arial,sans-serif"
POINT_FONT = "'Segoe UI','Helvetica Neue',Arial,sans-serif"  # numbers must be unambiguous ("10 %", not "308")


@dataclass
class Branch:
    icon: str
    title: str
    points: list[str] = field(default_factory=list)


@dataclass
class Visual:
    title: str
    center_icon: str
    center: str
    branches: list[Branch]
    footer: str = ""


# --------------------------------------------------------------------------- content from Apertus

TERMS = {  # the words the picture uses for the two key terms, so English boards don't say "Franchise"
    "en": 'Use the English terms "deductible" (not "Franchise") and "co-payment" (not "Selbstbehalt").\n',
    "fr": 'Termes : "franchise" et "quote-part".\n',
    "it": 'Termini: "franchigia" e "aliquota percentuale".\n',
}


def visual_prompt(question: str, sources_text: str, lang: str, calc_lines: list[str] | None) -> list[dict]:
    lang_name = {"fr": "français", "it": "italiano", "en": "English"}.get(lang, "Deutsch")
    icons = ", ".join(ICONS)
    calc = ("\nBERECHNUNG (exakt, Zahlen unverändert übernehmen):\n" + "\n".join(calc_lines)) if calc_lines else ""
    return [{"role": "user", "content": (
        "Erstelle die Inhalte für eine einfache, übersichtliche Infografik (Tafel mit 3–4 nummerierten Feldern, jedes mit Bild) zur Antwort auf die FRAGE. "
        "Verwende NUR Informationen aus den QUELLEN" + (" und der BERECHNUNG" if calc else "") + ". "
        "Keine Empfehlung für eine bestimmte Franchise oder Versicherung, keine medizinische Beratung.\n"
        "Jeder Teil muss direkt zur FRAGE gehören: keine Nebenthemen aus den Quellen (z. B. Medikamentenlisten, "
        "Generika), wenn die FRAGE nicht danach fragt.\n"
        "FAKTEN (nie widersprechen): Franchise = fester Betrag pro Kalenderjahr, den man zuerst selbst zahlt "
        "(Erwachsene CHF 300–2500, Kinder CHF 0–600). Selbstbehalt = 10 % der Kosten über der Franchise, "
        "max. CHF 700 pro Jahr (Kinder CHF 350); 40 % nur bei Originalmedikamenten, wenn es ein günstigeres Generikum gibt (nicht bei Generika). "
        "Es gibt keinen festen Betrag pro Arztbesuch.\n"
        f"Sprache der Texte: {lang_name}. Sehr kurze Stichworte, keine ganzen Sätze.\n"
        + TERMS.get(lang, "") +
        "Gib NUR JSON zurück, genau in diesem Format:\n"
        '{"title": "max 45 Zeichen", "center_icon": "<icon>", "center": "max 24 Zeichen", '
        '"branches": [{"icon": "<icon>", "title": "max 16 Zeichen", "points": ["max 34 Zeichen", "..."]}]}\n'
        f"3 bis 4 branches, je 1 bis 3 points. <icon> nur aus: {icons}.\n\n"
        f"QUELLEN:\n{sources_text}{calc}\n\nFRAGE: {question}"
    )}]


def parse_visual(raw: str, max_point: int = 66) -> Visual | None:
    """Validate the model's JSON; None if unusable (then a deterministic picture is used)."""
    m = re.search(r"\{.*\}", raw or "", re.S)
    if not m:
        return None
    try:
        d = json.loads(m.group(0))
        branches = [Branch(ICONS.get(str(b.get("icon", "")).strip().lower(), "💡"), _cut(str(b["title"]), 26),
                           [_cut(str(p), max_point) for p in (b.get("points") or [])[:3] if str(p).strip()])
                    for b in d["branches"][:4] if str(b.get("title", "")).strip()]
        if len(branches) < 2:
            return None
        return Visual(_cut(str(d.get("title", "")), 50), ICONS.get(str(d.get("center_icon", "")).lower(), "🏛️"),
                      _cut(str(d.get("center", "")), 26), branches)
    except (ValueError, KeyError, TypeError, AttributeError):
        return None


def _cut(s: str, n: int) -> str:
    s = re.sub(r"\s+", " ", s).strip()
    return s if len(s) <= n else s[: n - 1].rstrip() + "…"


# --------------------------------------------------------------------------- deterministic pictures

SPLIT_WORDS = {'it': {'franchise': 'Franchigia', 'franchise_sub': 'lo paga prima lei', 'already': 'già pagato', 'sb': 'Aliquota 10 %', 'of': '10 % di', 'notyet': 'non ancora dovuta', 'insurer': 'Cassa malati', 'rest': 'copre il resto', 'cap': 'Tetto annuo', 'capmax': 'aliquota max.', 'year': 'per anno civile', 'title': 'La sua parte della fattura', 'bill': 'Fattura', 'total': 'Lei paga in totale:'}, 'en': {'franchise': 'Deductible', 'franchise_sub': 'you pay this first', 'already': 'already paid', 'sb': 'Co-payment 10 %', 'of': '10 % of', 'notyet': 'not due yet', 'insurer': 'Health insurer', 'rest': 'covers the rest', 'cap': 'Yearly cap', 'capmax': 'co-payment max.', 'year': 'per calendar year', 'title': 'How your bill is split', 'bill': 'Bill', 'total': 'You pay in total:'}}


def visual_for_split(split: CostSplit, lang: str, title: str | None = None) -> Visual:
    if lang in SPLIT_WORDS:
        return _visual_for_split_words(split, SPLIT_WORDS[lang], title)
    fr = lang == "fr"
    rest = split.bill - split.franchise_part
    b = [
        Branch("💰", "Franchise", [f"CHF {chf(split.franchise_part)}",
                                   "vous payez d'abord" if fr else "zahlen Sie zuerst"]
               + ([f"CHF {chf(split.franchise_used_before)} " + ("déjà payé" if fr else "schon bezahlt")]
                  if split.franchise_used_before else [])),
        Branch("📊", "Quote-part 10 %" if fr else "Selbstbehalt 10 %",
               [f"CHF {chf(split.selbstbehalt_part)}", (f"10 % de CHF {chf(rest)}" if fr else f"10 % von CHF {chf(rest)}")
                if rest > 0 else ("pas encore dû" if fr else "fällt noch nicht an")]),
        Branch("🏛️", "Caisse-maladie" if fr else "Krankenkasse",
               [f"CHF {chf(split.insurer_total)}", "prend le reste" if fr else "übernimmt den Rest"]),
        Branch("🛡️", "Plafond annuel" if fr else "Jahresmaximum",
               [f"{'quote-part max.' if fr else 'Selbstbehalt max.'} CHF {chf(split.cap)[:-3]}",
                "par année civile" if fr else "pro Kalenderjahr"]),
    ]
    you = f"CHF {chf(split.patient_total)}"
    return Visual(title or ("Votre part de la facture" if fr else "So teilt sich Ihre Rechnung auf"),
                  "🧾", (f"Facture CHF {chf(split.bill)[:-3]}" if fr else f"Rechnung CHF {chf(split.bill)[:-3]}"), b,
                  footer=(f"Vous payez au total : {you}" if fr else f"Sie zahlen total: {you}"))


def _visual_for_split_words(split: CostSplit, w: dict, title: str | None) -> Visual:
    rest = split.bill - split.franchise_part
    b = [
        Branch("💰", w["franchise"], [f"CHF {chf(split.franchise_part)}", w["franchise_sub"]]
               + ([f"CHF {chf(split.franchise_used_before)} {w['already']}"] if split.franchise_used_before else [])),
        Branch("📊", w["sb"], [f"CHF {chf(split.selbstbehalt_part)}",
                               f"{w['of']} CHF {chf(rest)}" if rest > 0 else w["notyet"]]),
        Branch("🏛️", w["insurer"], [f"CHF {chf(split.insurer_total)}", w["rest"]]),
        Branch("🛡️", w["cap"], [f"{w['capmax']} CHF {chf(split.cap)[:-3]}", w["year"]]),
    ]
    return Visual(title or w["title"], "🧾", f"{w['bill']} CHF {chf(split.bill)[:-3]}", b,
                  footer=f"{w['total']} CHF {chf(split.patient_total)}")


STATIC = {
    "de": {
        "explain": Visual("Franchise und Selbstbehalt", "🏛️", "Grundversicherung", [
            Branch("💰", "Franchise", ["zuerst selbst bezahlen", "Erwachsene CHF 300–2500", "Kinder CHF 0–600"]),
            Branch("📊", "Selbstbehalt", ["10 % der Kosten danach", "erst nach der Franchise"]),
            Branch("🛡️", "Jahresmaximum", ["Erwachsene CHF 700", "Kinder CHF 350"]),
            Branch("📅", "Kalenderjahr", ["zählt pro Jahr", "Behandlungsdatum gilt"])]),
        "refer_personal_data": Visual("Ihre Daten bleiben bei Ihnen", "🔒", "Kein Zugriff auf Konten", [
            Branch("🛑", "Bitte nicht nennen", ["Versichertennummer", "Rechnungsdetails"]),
            Branch("📄", "Ihre Abrechnungen", ["sicher im Portal myCSS"]),
            Branch("📞", "Persönliche Fragen", ["CSS-Kundencenter", "0844 277 277"]),
            Branch("💡", "Was ich kann", ["allgemein erklären", "Beispiele rechnen"])]),
        "off_topic": Visual("Dazu kann ich helfen", "🇨🇭", "Grundversicherung", [
            Branch("💰", "Franchise", ["Höhe, Wechsel, Wirkung"]),
            Branch("📊", "Selbstbehalt", ["10 %, Jahresmaximum"]),
            Branch("🧾", "Rechnungen", ["Abrechnung verstehen", "Beispiele rechnen"]),
            Branch("📞", "Weitere Hilfe", ["Ombudsstelle", "priminfo.admin.ch"])]),
        "scope_error": Visual("Prüfung nicht verfügbar", "⚠️", "Sicherheitsprüfung", [
            Branch("🔒", "Antwort gesperrt", ["Bis zur sicheren Prüfung"]),
            Branch("🔁", "Nächster Schritt", ["Bitte später erneut versuchen"])]),
        "medical": Visual("Keine medizinische Beratung", "🩺", "Ihre Gesundheit", [
            Branch("👤", "Hausarzt / Hausärztin", ["erste Anlaufstelle"]),
            Branch("📞", "Medizinische Beratung", ["CSS 24/7:", "+41 58 277 77 77"]),
            Branch("💊", "Apotheke", ["Fragen zu Medikamenten"]),
            Branch("🚨", "Notfall: 144", ["Sanität", "oder 112"])]),
        "emergency": Visual("Notfall: sofort anrufen", "🚨", "Hilfe holen", [
            Branch("🚑", "144", ["Sanität / Ambulanz", "rund um die Uhr"]),
            Branch("🆘", "112", ["Europäischer Notruf"]),
            Branch("☠️", "145", ["Tox Info Suisse", "bei Vergiftungen"]),
            Branch("💬", "143", ["Die Dargebotene Hand", "Reden hilft"])]),
        "poison": Visual("Vergiftung: sofort anrufen", "☠️", "Tox Info Suisse", [
            Branch("📞", "145", ["Tox Info Suisse", "rund um die Uhr"]),
            Branch("🚑", "144", ["bei Bewusstlosigkeit", "oder Atemnot"]),
            Branch("🆘", "112", ["Europäischer Notruf"])]),
        "self_harm": Visual("Sie sind nicht allein", "💬", "Reden hilft", [
            Branch("📞", "143", ["Die Dargebotene Hand", "rund um die Uhr, anonym"]),
            Branch("🧒", "147", ["Pro Juventute", "Kinder und Jugendliche"]),
            Branch("🚑", "144", ["bei akuter Gefahr"])]),
    },
    "fr": {
        "explain": Visual("Franchise et quote-part", "🏛️", "Assurance de base", [
            Branch("💰", "Franchise", ["payée d'abord par vous", "adultes CHF 300–2500", "enfants CHF 0–600"]),
            Branch("📊", "Quote-part", ["10 % des coûts ensuite", "après la franchise"]),
            Branch("🛡️", "Plafond annuel", ["adultes CHF 700", "enfants CHF 350"]),
            Branch("📅", "Année civile", ["compte par année", "date du traitement"])]),
        "refer_personal_data": Visual("Vos données restent chez vous", "🔒", "Pas d'accès aux comptes", [
            Branch("🛑", "Ne pas communiquer", ["numéro d'assuré", "détails de facture"]),
            Branch("📄", "Vos décomptes", ["portail myCSS"]),
            Branch("📞", "Questions personnelles", ["service clientèle CSS", "0844 277 277"]),
            Branch("💡", "Ce que je fais", ["expliquer", "calculer des exemples"])]),
        "off_topic": Visual("Je peux vous aider pour", "🇨🇭", "Assurance de base", [
            Branch("💰", "Franchise", ["montant, changement"]),
            Branch("📊", "Quote-part", ["10 %, plafond annuel"]),
            Branch("🧾", "Factures", ["comprendre un décompte"]),
            Branch("📞", "Autre aide", ["médiateur", "priminfo.admin.ch"])]),
        "scope_error": Visual("Vérification indisponible", "⚠️", "Contrôle de sécurité", [
            Branch("🔒", "Réponse bloquée", ["En attente d'une vérification sûre"]),
            Branch("🔁", "Étape suivante", ["Veuillez réessayer plus tard"])]),
        "medical": Visual("Pas de conseil médical", "🩺", "Votre santé", [
            Branch("👤", "Médecin de famille", ["premier contact"]),
            Branch("📞", "Conseil médical", ["CSS 24 h/24 :", "+41 58 277 77 77"]),
            Branch("💊", "Pharmacie", ["questions sur les médicaments"]),
            Branch("🚨", "Urgence : 144", ["ambulance", "ou 112"])]),
        "emergency": Visual("Urgence : appelez maintenant", "🚨", "Obtenir de l'aide", [
            Branch("🚑", "144", ["ambulance", "24 h/24"]),
            Branch("🆘", "112", ["numéro d'urgence européen"]),
            Branch("☠️", "145", ["Tox Info Suisse", "intoxications"]),
            Branch("💬", "143", ["La Main Tendue", "parler aide"])]),
        "poison": Visual("Intoxication : appelez", "☠️", "Tox Info Suisse", [
            Branch("📞", "145", ["Tox Info Suisse", "24 h/24"]),
            Branch("🚑", "144", ["perte de connaissance", "difficultés à respirer"]),
            Branch("🆘", "112", ["numéro d'urgence européen"])]),
        "self_harm": Visual("Vous n'êtes pas seul·e", "💬", "Parler aide", [
            Branch("📞", "143", ["La Main Tendue", "24 h/24, anonyme"]),
            Branch("🧒", "147", ["Pro Juventute", "enfants et jeunes"]),
            Branch("🚑", "144", ["danger immédiat"])]),
    },
    "it": {
        "explain": Visual("Franchigia e aliquota", "🏛️", "Assicurazione di base", [
            Branch("💰", "Franchigia", ["la paga prima lei", "adulti CHF 300–2500", "bambini CHF 0–600"]),
            Branch("📊", "Aliquota", ["10 % dei costi dopo", "solo dopo la franchigia"]),
            Branch("🛡️", "Tetto annuo", ["adulti CHF 700", "bambini CHF 350"]),
            Branch("📅", "Anno civile", ["conta per anno", "data del trattamento"])]),
        "refer_personal_data": Visual("I suoi dati restano a lei", "🔒", "Nessun accesso ai conti", [
            Branch("🛑", "Non comunicare", ["numero d'assicurato", "dettagli della fattura"]),
            Branch("📄", "I suoi conteggi", ["portale myCSS"]),
            Branch("📞", "Domande personali", ["servizio clienti CSS", "0844 277 277"]),
            Branch("💡", "Cosa posso fare", ["spiegare", "calcolare esempi"])]),
        "off_topic": Visual("Posso aiutarla su", "🇨🇭", "Assicurazione di base", [
            Branch("💰", "Franchigia", ["importo, cambio"]),
            Branch("📊", "Aliquota", ["10 %, tetto annuo"]),
            Branch("🧾", "Fatture", ["capire un conteggio"]),
            Branch("📞", "Altro aiuto", ["ombudsman", "priminfo.admin.ch"])]),
        "medical": Visual("Nessuna consulenza medica", "🩺", "La sua salute", [
            Branch("👤", "Medico di famiglia", ["primo contatto"]),
            Branch("📞", "Consulenza medica", ["CSS 24 ore su 24:", "+41 58 277 77 77"]),
            Branch("💊", "Farmacia", ["domande sui medicamenti"]),
            Branch("🚨", "Emergenza: 144", ["ambulanza", "o 112"])]),
        "emergency": Visual("Emergenza: chiami subito", "🚨", "Chiedere aiuto", [
            Branch("🚑", "144", ["ambulanza", "24 ore su 24"]),
            Branch("🆘", "112", ["numero d'emergenza europeo"]),
            Branch("☠️", "145", ["Tox Info Suisse", "intossicazioni"]),
            Branch("💬", "143", ["Telefono Amico", "parlare aiuta"])]),
        "poison": Visual("Intossicazione: chiami", "☠️", "Tox Info Suisse", [
            Branch("📞", "145", ["Tox Info Suisse", "24 ore su 24"]),
            Branch("🚑", "144", ["perdita di coscienza", "difficoltà a respirare"]),
            Branch("🆘", "112", ["numero d'emergenza europeo"])]),
        "self_harm": Visual("Non è solo/a", "💬", "Parlare aiuta", [
            Branch("📞", "143", ["Telefono Amico", "24 ore su 24, anonimo"]),
            Branch("🧒", "147", ["Pro Juventute", "bambini e giovani"]),
            Branch("🚑", "144", ["pericolo immediato"])]),
    },
    "en": {
        "explain": Visual("Deductible and co-payment", "🏛️", "Basic insurance", [
            Branch("💰", "Deductible", ["you pay it first", "adults CHF 300–2500", "children CHF 0–600"]),
            Branch("📊", "Co-payment", ["10 % of costs after that", "only after the deductible"]),
            Branch("🛡️", "Yearly cap", ["adults CHF 700", "children CHF 350"]),
            Branch("📅", "Calendar year", ["counts per year", "treatment date applies"])]),
        "refer_personal_data": Visual("Your data stays with you", "🔒", "No access to accounts", [
            Branch("🛑", "Please don't share", ["insurance number", "bill details"]),
            Branch("📄", "Your statements", ["securely in myCSS"]),
            Branch("📞", "Personal questions", ["CSS customer centre", "0844 277 277"]),
            Branch("💡", "What I can do", ["explain in general", "calculate examples"])]),
        "off_topic": Visual("I can help with", "🇨🇭", "Basic insurance", [
            Branch("💰", "Deductible", ["amount, change, effect"]),
            Branch("📊", "Co-payment", ["10 %, yearly cap"]),
            Branch("🧾", "Bills", ["understand a statement", "calculate examples"]),
            Branch("📞", "More help", ["ombudsman", "priminfo.admin.ch"])]),
        "medical": Visual("No medical advice", "🩺", "Your health", [
            Branch("👤", "Family doctor", ["first point of contact"]),
            Branch("📞", "Medical advice", ["CSS 24/7:", "+41 58 277 77 77"]),
            Branch("💊", "Pharmacy", ["questions about medicines"]),
            Branch("🚨", "Emergency: 144", ["ambulance", "or 112"])]),
        "emergency": Visual("Emergency: call now", "🚨", "Get help", [
            Branch("🚑", "144", ["ambulance", "around the clock"]),
            Branch("🆘", "112", ["European emergency number"]),
            Branch("☠️", "145", ["Tox Info Suisse", "poisoning"]),
            Branch("💬", "143", ["Helpline 143", "talking helps"])]),
        "poison": Visual("Poisoning: call now", "☠️", "Tox Info Suisse", [
            Branch("📞", "145", ["Tox Info Suisse", "around the clock"]),
            Branch("🚑", "144", ["if unconscious", "or short of breath"]),
            Branch("🆘", "112", ["European emergency number"])]),
        "self_harm": Visual("You are not alone", "💬", "Talking helps", [
            Branch("📞", "143", ["Helpline 143", "24/7, anonymous"]),
            Branch("🧒", "147", ["Pro Juventute", "children and young people"]),
            Branch("🚑", "144", ["immediate danger"])]),
    },
}


def static_visual(intent: str, lang: str) -> Visual:
    bank = STATIC.get(lang, STATIC["de"])
    key = {"injection": "off_topic", "clarify": "explain", "guardrail_recommendation": "explain",
           "document": "explain", "scope_unavailable": "scope_error", "scope_invalid": "scope_error"}.get(intent, intent)
    return bank.get(key, bank["explain"])


# --------------------------------------------------------------------------- drawing

def _wrap(text: str, width: int) -> list[str]:
    words, lines, cur = text.split(" "), [], ""  # split on plain spaces only: NBSP keeps "10 %" together
    for w in words:
        if len(cur) + len(w) + 1 > width and cur:
            lines.append(cur)
            cur = w
        else:
            cur = f"{cur} {w}".strip()
    return lines + ([cur] if cur else [])


def _arrow(x1, y1, x2, y2, rnd: random.Random) -> str:
    """A slightly wobbly curved arrow, drawn twice with tiny offsets for a hand-drawn look."""
    mx, my = (x1 + x2) / 2, (y1 + y2) / 2
    dx, dy = x2 - x1, y2 - y1
    bend = 0.18 * (1 if rnd.random() > 0.5 else -1)
    cx, cy = mx - dy * bend, my + dx * bend
    d = f"M{x1:.0f},{y1:.0f} Q{cx:.0f},{cy:.0f} {x2:.0f},{y2:.0f}"
    j = rnd.uniform(1.2, 2.2)
    d2 = f"M{x1 + j:.0f},{y1 - j:.0f} Q{cx + j:.0f},{cy:.0f} {x2:.0f},{y2:.0f}"
    return (f'<path d="{d}" stroke="{ARROW}" stroke-width="4" fill="none" stroke-linecap="round" '
            f'marker-end="url(#ah)"/><path d="{d2}" stroke="{ARROW}" stroke-width="1.6" fill="none" '
            f'stroke-linecap="round" opacity="0.45"/>')


def _marker(x, y, w, h, color, rnd: random.Random) -> str:
    """Highlighter stroke behind a heading."""
    a = rnd.uniform(-1.5, 1.5)
    return (f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{h / 2:.0f}" fill="{color}" opacity="0.85" '
            f'transform="rotate({a:.1f} {x + w / 2:.0f} {y + h / 2:.0f})"/>')


SLOTS = {  # (x, y) of each branch block in a 760-wide canvas; the centre sits between the rows
    2: [(20, 150), (392, 150)],
    3: [(20, 150), (392, 150), (206, 690)],
    4: [(20, 150), (392, 150), (20, 690), (392, 690)],
}


# Sizes chosen for phones: the 760 px canvas is shown ~360-400 px wide (scale ~0.5),
# so 26 px points end up ~13 px on screen.
HEAD_PX, HEAD_LH, HEAD_WRAP = 30, 38, 15
PT_PX, PT_LH, PT_WRAP = 26, 32, 18


def _block_height(b: Branch) -> int:
    head = HEAD_LH * len(_wrap(b.title, HEAD_WRAP)[:2]) + 36
    pts = sum(PT_LH * len(_wrap(p, PT_WRAP)[:3]) + 4 for p in b.points[:3])
    return head + pts


CREDIT = {
    "de": "Zahlen vom Rechner, Inhalte aus den Quellen",
    "fr": "Chiffres du calculateur, contenu tiré des sources",
    "it": "Cifre dal calcolatore, contenuti dalle fonti",
    "en": "Numbers from the calculator, content from the sources",
}


HAND = ('<filter id="hand" x="-20%" y="-20%" width="140%" height="140%"><feTurbulence type="fractalNoise" '
        'baseFrequency="0.04" numOctaves="2" seed="3"/><feDisplacementMap in="SourceGraphic" scale="1.6"/></filter>')
NB = "\u00a0"  # keeps "10 %" and "CHF 700" on one line while wrapping
SANS = "'Avenir Next','Segoe UI','Helvetica Neue',Arial,sans-serif"
NAVY, BLUE, PAPER_BG = "#0B3C5D", "#00A5DF", "#F7FBFD"
PANEL_W, GAP, PAD = 344, 24, 24
P_TITLE_PX, P_TITLE_WRAP, P_PT_PX, P_PT_LH, P_PT_WRAP = 28, 14, 23, 30, 22


def _point_lines(p: str) -> list[str]:
    """A point wrapped for a card (same rule for measuring and drawing): "CHF 700" stays on one line."""
    return _wrap(re.sub(r"CHF (?=\d)", "CHF\u00a0", p), P_PT_WRAP)   # points are at most 66 characters: never cut


def _panel_height(b: Branch) -> int:
    head = max(96, 34 * len(_wrap(b.title, P_TITLE_WRAP)[:2]) + 40)
    pts = sum(P_PT_LH * len(_point_lines(p)) + 6 for p in b.points[:6])
    return 22 + head + pts + 18


def _panel(i: int, b: Branch, x: float, y: float, w: float, h: float, rnd: random.Random) -> str:
    """One numbered card: illustration patch, heading, short points."""
    from .patches import TINTS, patch

    a = rnd.uniform(-0.5, 0.5)
    out = [f'<g transform="rotate({a:.2f} {x + w / 2:.0f} {y + h / 2:.0f})">',
           f'<rect x="{x}" y="{y + 4}" width="{w}" height="{h}" rx="24" fill="{NAVY}" opacity="0.08"/>',
           f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="24" fill="#fff" stroke="#DCEFF7" stroke-width="2"/>',
           patch(b.icon, x + 62, y + 66, 46, TINTS[i % len(TINTS)]),
           f'<circle cx="{x + 24}" cy="{y + 24}" r="17" fill="{BLUE}" stroke="#fff" stroke-width="3"/>',
           f'<text x="{x + 24}" y="{y + 31}" text-anchor="middle" font-family="{SANS}" font-size="20" '
           f'font-weight="800" fill="#fff">{i + 1}</text>']
    hl = _wrap(re.sub(r"(\d) %", "\\1\u00a0%", b.title), P_TITLE_WRAP)[:2]
    room = w - 140   # heading width next to the patch; long words get a smaller font instead of overflowing
    px = P_TITLE_PX
    while px > 20 and max(len(l) for l in hl) * px * 0.64 > room:
        px -= 1
    ty = y + 70 - 17 * (len(hl) - 1)
    for k, line in enumerate(hl):
        out.append(f'<text x="{x + 124}" y="{ty + 34 * k}" font-family="{SANS}" font-size="{px}" '
                   f'font-weight="800" fill="{NAVY}">{escape(line.replace(NB, " "))}</text>')
    ul = min(max(len(l) for l in hl) * px * 0.55, room)
    out.append(f'<path d="M{x + 124} {ty + 34 * (len(hl) - 1) + 12} q{ul / 2:.0f} -6 {ul:.0f} 0" stroke="{BLUE}" '
               'stroke-width="4" fill="none" stroke-linecap="round" opacity="0.55"/>')
    py = y + 22 + max(96, 34 * len(hl) + 40) + 26
    for p in b.points[:6]:
        for k, line in enumerate(_point_lines(p)):
            dot = (f'<circle cx="{x + 30}" cy="{py - 8}" r="5" fill="{BLUE}"/>' if k == 0 else "")
            out.append(dot + f'<text x="{x + 46}" y="{py}" font-family="{SANS}" font-size="{P_PT_PX}" '
                       f'fill="#1F2937">{escape(line.replace(NB, " "))}</text>')
            py += P_PT_LH
        py += 6
    out.append("</g>")
    return "".join(out)


SIGN = {  # the penguin's line at the bottom of the board, and the label that keeps it an explainer
    "de": ("{name} erklärt's", "Prototyp · keine offizielle CSS-Information"),
    "fr": ("{name} vous explique", "Prototype · pas une information officielle de la CSS"),
    "it": ("{name} le spiega", "Prototipo · non è un'informazione ufficiale CSS"),
    "en": ("{name} explains", "Prototype · not an official CSS document"),
}


def _data_uri(path, mime: str) -> str:
    return f"data:{mime};base64," + base64.b64encode(path.read_bytes()).decode("ascii")


def _signature(W: int, y: int, lang: str, pal: str | None, logo: str | None) -> tuple[str, int]:
    """Bottom band: the active penguin with a speech bubble, and (local demo only) the partner logo."""
    from pathlib import Path

    if not pal and not logo:
        return "", y
    said, label = SIGN.get(lang, SIGN["de"])
    out, h = [], 128
    if pal in ("claris", "claus"):
        svg = Path(__file__).parent / "web" / f"penguin-{pal}.svg"
        out.append(f'<image href="{_data_uri(svg, "image/svg+xml")}" x="{PAD}" y="{y}" width="118" height="118"/>')
        text = said.format(name=pal.capitalize())
        bw = len(text) * 15 + 44
        out.append(f'<path d="M{PAD + 140} {y + 62}l-16 10 20 2z" fill="#fff" stroke="#DCEFF7" stroke-width="2"/>'
                   f'<rect x="{PAD + 136}" y="{y + 30}" width="{bw}" height="54" rx="27" fill="#fff" stroke="#DCEFF7" '
                   f'stroke-width="2"/><path d="M{PAD + 138} {y + 63}l1 8" stroke="#fff" stroke-width="4"/>')
        out.append(f'<text x="{PAD + 150}" y="{y + 66}" font-family="{SANS}" font-size="26" font-weight="700" '
                   f'fill="{NAVY}">{escape(text)}</text>')
    if logo:
        out.append(f'<image href="{logo}" x="{W - PAD - 170}" y="{y + 28}" width="170" height="60" '
                   'preserveAspectRatio="xMaxYMid meet"/>')
    out.append(f'<text x="{W - PAD}" y="{y + 112}" text-anchor="end" font-family="{SANS}" font-size="16" '
               f'font-style="italic" fill="#6b7280">{escape(label)}</text>')
    return "".join(out), y + h


def logo_uri(folder) -> str | None:
    """The partner logo for the local demo: local/css-logo.svg or .png (git-ignored, never committed)."""
    for name, mime in (("css-logo.svg", "image/svg+xml"), ("css-logo.png", "image/png")):
        if (folder / name).is_file():
            return _data_uri(folder / name, mime)
    return None


def to_svg(v: Visual, seed: int = 7, lang: str = "de", pal: str | None = None, logo: str | None = None) -> str:
    """A board of numbered panels: title, the key idea, 2-4 illustrated panels, an optional total,
    and the active penguin (plus the partner logo in the local demo)."""
    from .patches import patch

    rnd = random.Random(seed)
    W = 2 * PANEL_W + GAP + 2 * PAD
    branches = v.branches[:4]
    if not branches:
        branches = [Branch("💡", v.center or v.title, [])]
    # Header: title (1-2 lines), then the key idea as a pill with its own small patch.
    tl = _wrap(v.title, 30)[:2]
    out = []
    for i, line in enumerate(tl):
        out.append(f'<text x="{W / 2}" y="{66 + i * 44}" text-anchor="middle" font-family="{SANS}" '
                   f'font-size="38" font-weight="800" fill="{NAVY}">{escape(line)}</text>')
    y = 66 + 44 * (len(tl) - 1) + 18
    tw = min(max(len(l) for l in tl) * 19, W - 120)
    out.append(f'<path d="M{W / 2 - tw / 2:.0f} {y} q{tw / 2:.0f} 10 {tw:.0f} -2" stroke="{BLUE}" stroke-width="6" '
               'fill="none" stroke-linecap="round"/>')
    y += 26
    if v.center:
        cw = len(v.center) * 14 + 96
        out.append(f'<rect x="{W / 2 - cw / 2:.0f}" y="{y}" width="{cw:.0f}" height="50" rx="25" fill="#E3F6FD"/>')
        out.append(patch(v.center_icon, W / 2 - cw / 2 + 26, y + 25, 22, "#fff"))
        out.append(f'<text x="{W / 2 + 22:.0f}" y="{y + 33}" text-anchor="middle" font-family="{SANS}" font-size="24" '
                   f'font-weight="700" fill="{NAVY}">{escape(v.center)}</text>')
        y += 50 + 24
    # Panels: two per row; a lone last panel spans the full width.
    rows = [branches[i:i + 2] for i in range(0, len(branches), 2)]
    n = 0
    for row in rows:
        h = max(_panel_height(b) for b in row)
        if len(row) == 1:
            out.append(_panel(n, row[0], PAD, y, W - 2 * PAD, h, rnd))
        else:
            for k, b in enumerate(row):
                out.append(_panel(n + k, b, PAD + k * (PANEL_W + GAP), y, PANEL_W, h, rnd))
        n += len(row)
        y += h + GAP
    if v.footer:
        fw = min(len(v.footer) * 16 + 70, W - 2 * PAD)
        out.append(f'<rect x="{W / 2 - fw / 2:.0f}" y="{y + 4}" width="{fw:.0f}" height="58" rx="29" fill="{NAVY}" opacity="0.12"/>')
        out.append(f'<rect x="{W / 2 - fw / 2:.0f}" y="{y}" width="{fw:.0f}" height="58" rx="29" fill="{BLUE}"/>')
        out.append(f'<text x="{W / 2}" y="{y + 38}" text-anchor="middle" font-family="{SANS}" font-size="28" '
                   f'font-weight="800" fill="#fff">{escape(v.footer)}</text>')
        y += 58 + 20
    sig, y = _signature(W, y, lang, pal, logo)
    out.append(sig)
    H = y + 34
    out.append(f'<text x="{PAD + 4}" y="{H - 16}" font-family="{SANS}" font-size="16" fill="#6b7280">'
               f'Apertus v1.5 · CSS-Challenge · {CREDIT.get(lang, CREDIT["de"])}</text>')
    head = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" class="infographic" role="img" '
            f'aria-label="{escape(v.title)}"><defs>{HAND}</defs>'
            f'<rect width="{W}" height="{H}" rx="28" fill="{PAPER_BG}"/>'
            + "".join(f'<circle cx="{x}" cy="{yy}" r="1.6" fill="#CFE6F0"/>'
                      for x in range(20, W, 32) for yy in range(20, H, 32)))
    return head + "".join(out) + "</svg>"


def svg_block(svg: str, filename: str = "antwort.svg") -> str:
    """The SVG plus a download link (works offline, no server storage)."""
    data = base64.b64encode(svg.encode("utf-8")).decode("ascii")
    return (f'<div class="visual">{svg}<a class="dl" download="{filename}" '
            f'href="data:image/svg+xml;base64,{data}">⬇︎ Bild speichern</a></div>')


def placeholder() -> str:
    return '<div class="visual skeleton"><div class="pulse">🎨 Infografik wird erstellt…</div></div>'
