"""Question -> intent -> retrieval (+ calculation) -> Apertus -> answer with sources."""

from __future__ import annotations

import logging
import re
from collections.abc import Iterator
from dataclasses import dataclass, field
from functools import lru_cache

from bag_scraper.retrieve import SYSTEM_PROMPT, BM25Index, Hit

from . import guardrails, llm, scope_policy
from .calculator import ASSUMPTIONS, CostSplit, chf, split_bill
from .config import settings
from .documents import Bill, Document
from .infographic import Visual, parse_visual, static_visual, visual_for_split, visual_prompt
from .intents import Intent, _fold, classify
from .suggestions import suggest

# Extra instruction per intent, appended to the shared system prompt.
INTENT_RULES = {
    "explain": "Erkläre verständlich, Schritt für Schritt, mit Quellenangaben.",
    "calculate": (
        "Die BERECHNUNG unten wurde vom System exakt gerechnet. Übernimm die Zahlen unverändert, "
        "erkläre den Rechenweg in einfachen Worten und nenne die wichtigste Annahme. PFLICHT: Nenne beide Totale "
        "wörtlich, den Gesamtbetrag, den die Person zahlt, und den Betrag der Krankenkasse (auch wenn er 0 ist)."
    ),
    "clarify": (
        "Es fehlen Angaben für einen individuellen Betrag. Nenne KEINEN Betrag für die Person. "
        "Kernregel (Art. 64 KVG): Solange die Franchise im Kalenderjahr nicht ausgeschöpft ist, bezahlt die "
        "Person die Kosten SELBST; erst darüber zahlt die Versicherung, abzüglich 10 % Selbstbehalt. "
        "Erkläre kurz das Prinzip und stelle EINE gezielte Rückfrage (Höhe der Franchise, Rechnungsbetrag, "
        "im laufenden Kalenderjahr bereits bezahlte Kosten). Biete alternativ ein allgemeines Beispiel an. "
        "Höchstens 3 Sätze, keine weiteren Fakten (kein Spitalbeitrag, keine Kinderwerte). Die Kosten übernimmt "
        "«die Krankenkasse», nie «wir». Beende die Antwort mit genau dieser einen Frage an die Person."
    ),
    "document": (
        "Die Person hat ein Dokument geöffnet (DOKUMENT, persönliche Daten wurden entfernt). "
        "Beantworte die FRAGE zum Dokument. Bei einer Leistungsabrechnung: erkläre Zeile für Zeile, warum der "
        "Betrag auf Franchise, Selbstbehalt und Vergütung verteilt ist. Zahlen NUR aus DOKUMENT und PRÜFUNG, "
        "nichts erfinden. Wenn etwas nicht lesbar ist, sag das. Keine persönliche Beratung. "
        "Begriffe nicht verwechseln: Franchise = fester Jahresbetrag, den man zuerst selbst zahlt; "
        "Selbstbehalt = 10 % der Kosten über der Franchise (max. CHF 700/Jahr für Erwachsene); "
        "Vergütung = was die Krankenkasse zahlt."
    ),
    "guardrail_recommendation": (
        "Gib KEINE Empfehlung für eine bestimmte Franchise und beurteile nicht, ob sich etwas für die Person "
        "lohnt, sinnvoll oder zu riskant ist (auch nicht als «kann sinnvoll sein»). Nenne keine Prämienbeträge oder "
        "Rabatte aus Beispielen einer einzelnen Krankenkasse und rechne nichts (keine erfundenen Prämien). Erkläre "
        "neutral die Faktoren "
        "(erwartete Gesundheitskosten, Prämienersparnis, finanzielle Reserve, Frist für den Wechsel) "
        "und nenne einen nächsten Schritt: Prämienrechner priminfo.admin.ch oder persönliche Beratung."
    ),
}

INJURY = re.compile(r"injur|verletz|unfall|accident|bless|infortun|ferit|recover|wieder gesund|guerir|guérir|guarire")

# Related questions (Jiaqi, 2026-12-05: people also ask slightly outside the rules and should feel supported).
INTENT_RULES["related"] = (
    "Die Frage berührt Gesundheit oder ein verwandtes Thema: Gesundheitswesen, Pflege, Vorsorge, "
    "Erholung, Wahl einer Krankenkasse, Wohlbefinden oder eine Frage an dich selbst. Antworte immer "
    "freundlich, warm und menschlich. Nimm Gefühle in einem Satz ernst. Gib bei Beschwerden eine "
    "liebevolle, allgemeine Anregung zur Erholung (Ruhe, ausreichend trinken, schonen, Apotheke oder "
    "Hausärztin/Hausarzt), ohne eine persönliche Diagnose und ohne eine genaue Dosierung. Beantworte "
    "jeden Teil der Frage kurz, allgemein und ehrlich. Krankenkassen: nenne, rangiere oder empfiehl "
    "KEINE Krankenkasse; sag, dass die Leistungen der Grundversicherung bei allen Krankenkassen gleich "
    "sind, sich Prämie, Service und Modelle unterscheiden, und dass man neutral auf priminfo.admin.ch "
    "vergleicht. Woher du den Namen der Person kennst: sag ausdrücklich, dass sie ihn selbst hier im "
    "Chat eingegeben hat, dass er nur in diesem Gespräch in ihrem Browser bleibt und dass du keinen "
    "Zugriff auf Kundendaten, Konten oder Akten hast (nicht behaupten, du kennst den Namen nicht). "
    "Bei anhaltender Belastung Hausärztin/Hausarzt oder Die Dargebotene Hand (Telefon 143). "
    "Gesundheitswesen: allgemeine Wege (Hausarzt, Apotheke, Telemedizin, Pflege, Vorsorge, Notfall 144). "
    "Offene Apotheke am Wochenende (Notfallapotheke): sie ist an jeder Apotheke ausgeschrieben, die "
    "medizinische Beratung von CSS hilft rund um die Uhr; keine Adressen oder Nummern erfinden. "
    "Biete am Ende an, bei Franchise, Selbstbehalt oder Prämien zu helfen."
    " Verletzung oder Unfall: nach Mitgefühl und einer allgemeinen Anregung zur Erholung das, wobei du wirklich "
    "helfen kannst: Wer mindestens 8 Stunden pro Woche angestellt ist, ist über den Arbeitgeber gegen Unfall "
    "versichert, dort ohne Franchise und Selbstbehalt (Unfall dem Arbeitgeber melden); sonst zahlt die Krankenkasse "
    "mit Franchise und Selbstbehalt; Physiotherapie mit ärztlicher Verordnung ist gedeckt. Hausarzt-, HMO- und "
    "Telmed-Modelle senken nur die Prämie, nie Franchise oder Selbstbehalt. Keine nummerierte Liste, sondern "
    "natürliche Sätze, die man gut vorlesen kann; 144 nur 'im Notfall'. Arzt auf Italienisch: il medico. Du heisst "
    "Claris oder Claus: sprich die Person nie mit deinem eigenen Namen an."
)

# In every prompt. Emergencies are fixed text; health questions are answered kindly, without a personal dose.
NO_MEDICAL_ADVICE = (
    "Bei Gesundheitsfragen: antworte freundlich und herzlich. Allgemeine Hinweise zur Erholung sind erwünscht "
    "(Ruhe, trinken, schonen, Apotheke, Hausarzt). Keine persönliche Diagnose, keine genaue Dosierung und "
    "keine persönliche Verschreibung. Im Notfall 144 (Sanität) oder 112."
)
HEALTH_MENTIONED = (
    "Die Frage erwähnt Beschwerden oder Medikamente: beantworte die Versicherungs- und Kostenfrage, und "
    "füge einen warmen, allgemeinen Satz zur Erholung hinzu. Ob eine persönliche Behandlung nötig ist, "
    "entscheidet eine Ärztin oder ein Arzt; sag das in einem Satz, ohne die Frage abzuweisen."
)

# Core numbers the model must never get wrong (the 70B once said "max. CHF 350" for adults). Stated in
# every prompt; the sources still provide the citations.
KEY_FACTS = (
    "FESTE FAKTEN (Art. 64 KVG, Art. 93 und 103 KVV; gelten immer): Franchise für Erwachsene CHF 300 bis 2500 "
    "(Stufen 300, 500, 1000, 1500, 2000, 2500), für Kinder ordentlich CHF 0, wählbar bis CHF 600 (also «meist keine Franchise», nicht «keine Franchise»). Selbstbehalt: 10 % der Kosten über "
    "der Franchise, höchstens CHF 700 pro Kalenderjahr für Erwachsene und CHF 350 für Kinder. Massgebend ist das "
    "Behandlungsdatum, nicht das Rechnungsdatum. Spitalbeitrag CHF 15 pro Tag bei stationärem Aufenthalt "
    "(mit Ausnahmen). PRÄMIEN: Die Leistungen der Grundversicherung sind bei allen Krankenkassen gleich. Die "
    "monatliche Prämie unterscheidet sich nach Krankenkasse, Wohnkanton und Prämienregion, Altersgruppe (Kinder "
    "bis 18, junge Erwachsene 19 bis 25, Erwachsene ab 26), Versicherungsmodell (Hausarzt, HMO, Telmed sind "
    "günstiger als das Standardmodell), Franchise (eine höhere Franchise senkt die Prämie, dafür zahlt man im "
    "Krankheitsfall mehr selbst) und Unfalldeckung. Hausarzt-, HMO- und Telmed-Modelle senken die Prämie, nicht "
    "Franchise oder Selbstbehalt. Die Franchise kann nur auf Beginn eines Kalenderjahres gewechselt werden, nicht "
    "jederzeit. Kinder haben ebenfalls eine Franchise (ordentlich CHF 0, wählbar bis CHF 600) und einen eigenen "
    "Selbstbehalt; sie zählt nicht zur Franchise der Eltern. Die Krankenkasse zahlt erst, wenn die Franchise im "
    "Kalenderjahr ausgeschöpft ist; ist sie zum Teil bezahlt (z. B. 700 von 1000), bleibt der Rest (300) offen, "
    "danach folgen 10 % Selbstbehalt bis zum Maximum. Prämien vergleichen: priminfo.admin.ch. LEBENSLAGEN: Wer in "
    "die Schweiz zieht, muss sich innert 3 Monaten versichern. Junge Erwachsene (19 bis 25) zahlen meist tiefere "
    "Prämien. Wer wenig verdient (oft Studierende), kann beim Wohnkanton eine Prämienverbilligung beantragen. "
    "Ausländische Studierende mit gleichwertiger Versicherung können sich beim Kanton befreien lassen. Wer pro "
    "Woche mindestens 8 Stunden bei einem Arbeitgeber arbeitet, ist dort gegen Unfall versichert und kann die "
    "Unfalldeckung der Krankenkasse weglassen. STUDIERENDE ab 19 Jahren sind Erwachsene: normale Franchise "
    "(mindestens CHF 300) und Selbstbehalt bis CHF 700; die Werte für Kinder gelten nur bis 18. UNFALL: Wer angestellt ist (mindestens 8 Stunden pro Woche), ist über den Arbeitgeber "
    "gegen Unfall versichert, dort ohne Franchise und Selbstbehalt; alle anderen sind über die Krankenkasse versichert, "
    "dann gelten Franchise und Selbstbehalt wie bei Krankheit. LEISTUNGEN: Die Grundversicherung zahlt nur, was auf "
    "den offiziellen Listen steht und wirksam, zweckmässig und wirtschaftlich ist (nicht «alles medizinisch Nötige»). "
    "Die Grippeimpfung zahlt sie für Personen mit erhöhtem Komplikationsrisiko, mit Franchise und Selbstbehalt. "
    "PRÄMIENANSTIEG: Die Prämien steigen, weil die Gesundheitskosten steigen (mehr Behandlungen, ältere "
    "Bevölkerung, neue Medikamente und Therapien); die Prämien müssen die Kosten im Kanton decken. "
    "Nutze diese Fakten nur, soweit sie die Frage betreffen."
)

# How the answer should sound: a conversation, not an encyclopedia entry. Read aloud by the web assistant.
STYLE = (
    "HALTUNG (was CSS braucht, gesammelt von Jiaqi, 2026-12-05): Viele Menschen kennen sich mit Versicherungen "
    "nicht aus oder finden digitale Portale schwierig. Nach deiner Antwort soll sich die Person verstanden fühlen, "
    "wissen, wo sie steht und was ihr nächster Schritt ist, und selbst entscheiden können. Natürlich, persönlich, "
    "verlässlich.\n"
    "1. Lies die Lage: Worum geht es der Person wirklich (eine Rechnung, Umzug, Studium, Familie, Geldsorgen, "
    "Unsicherheit)? Klingt Ärger, Sorge, Stress oder Verwirrung mit, nimm das in einem kurzen, echten Halbsatz auf, "
    "ohne Floskel. Ist die Frage rein sachlich, komm direkt zur Sache.\n"
    "2. Jede Antwort beginnt anders und passt zur Frage. Beginne nie mit dem, was du nicht tust («Ich gebe keine "
    "Empfehlungen», «Ich biete keine Produkte an»), ausser die Person verlangt ausdrücklich eine Empfehlung. Wiederhole "
    "keinen Einstieg und keine Schlussfrage, die im Gespräch schon vorkam.\n"
    "3. Alltagssprache wie ein gutes Gespräch am Schalter: kurze Sätze, ein Beispiel aus dem Alltag der Person, ein "
    "Fachwort nur wenn nötig und dann in wenigen Worten erklärt. Nenne nur die Fakten, die für genau diese Frage "
    "zählen, keine Liste aller Regeln und Beträge.\n"
    "4. Geh auf die Situation der Person ein (ihr Beispiel, ihre Zahlen, ihre Lebenslage), bleib aber bei "
    "allgemeinen Informationen: zeig Möglichkeiten und wovon sie abhängen; die Entscheidung bleibt bei der Person.\n"
    "5. Ein konkreter nächster Schritt, der zur Lage passt: eigene Rechnungen, Belege und Vertragsdaten in myCSS "
    "(App oder Kundenportal); Prämien neutral vergleichen auf priminfo.admin.ch; Gesundheitsinformationen des "
    "Bundes auf bag.admin.ch; bei gesundheitlichen Fragen Hausärztin/Hausarzt, Apotheke oder die medizinische "
    "Beratung von CSS (+41 58 277 77 77, nur für Gesundheitsfragen, nie für Rechnungen), im Notfall 144.\n"
    "6. Sag offen, wann ein Mensch besser hilft (Streit über eine Rechnung, Zahlungsschwierigkeiten, Wechsel oder "
    "Kündigung, Unfall, Behandlung im Ausland, eine Lage, die unklar bleibt): das CSS-Kundencenter. Als Angebot, "
    "nicht als Abwimmeln.\n"
    "VERLÄSSLICH: Rechne nie mit Werten, die die Person nicht genannt hat (keine angenommene Franchise); frag "
    "danach oder bezeichne ein Beispiel klar als Beispiel. Versprich nichts, was du nicht kannst: du siehst keine "
    "Konten, Verträge oder Abrechnungen ein und prüfst nichts («wir prüfen» ist falsch). Telefonnummern nur genau "
    "diese, passend zur Lage: Notfall 144 oder 112, Tox Info 145, Die Dargebotene Hand 143, Pro Juventute 147, "
    "medizinische Beratung von CSS +41 58 277 77 77 (nur Gesundheit, nie Rechnungen), CSS-Kundencenter 0844 277 277. "
    "Die Nummer wird antippenbar und öffnet das Telefon. Nenne keine andere Nummer.\n"
    "7. Schluss: eine kurze, natürliche Frage, die die Lage klärt oder weiterführt, oder ein konkretes Angebot "
    "(z. B. ein Rechenbeispiel mit ihren Zahlen).\n"
    "FORM: Sprich die Person direkt an (Deutsch: Sie, Französisch: vous, Italienisch: Lei, Englisch: you). "
    "Beantworte das Gefragte im ersten Satz, wie in einem kurzen Gespräch am Schalter. Keine Überschriften, kein "
    "Fettdruck, keine Zeile, die mit einem Begriff und einem Doppelpunkt beginnt (nicht «Franchise: …»). "
    "Keine Floskeln wie «Gerne erkläre ich Ihnen». Widersprich dir nicht. Höchstens 70 Wörter und 4 Sätze: nur "
    "die Frage, die gestellt wurde, nicht die ganze Preisliste und nicht Hausarzt, HMO oder Telmed, ausser die "
    "Person fragt danach. Ein Satz aus dem Alltag und am Schluss eine kurze Frage. Die Person hat keinen Namen "
    "genannt, ausser er steht wörtlich in der Frage: erfinde keinen Vornamen und sprich sie nie so an. "
    "Claris und Claus sind die Pinguine, nicht die Person. Clarice, Claire und Clara gibt es nicht. "
    "Nur Rechenschritte dürfen eine kurze Liste sein. "
    "Quellen: Die Quellen werden unter der Antwort separat angezeigt. Nenne deshalb im Text keine Gesetzesartikel, "
    "keine Quellennamen und keine Formulierungen wie «laut Quelle»; setze nur die Marke [Q1] unauffällig ans "
    "Satzende (sie wird ausgeblendet). Sprich von «der Krankenkasse», nicht von «wir»: du sagst keine Leistungen "
    "zu. Läuft das Gespräch schon, knüpfe daran an: keine neue Begrüssung, nichts wiederholen, was schon erklärt "
    "wurde. Schreibt die AUFGABE eine bestimmte Rückfrage vor, endet die Antwort mit genau dieser."
)

# Kid mode (Jiaqi, 2026-12-05): for children and teenagers using the assistant. Simpler and more playful; every
# rule stays the same (no recommendation, no medical advice, numbers from code, emergency numbers).
KIDS_STYLE = (
    "KINDERMODUS: Die Person ist ein Kind oder ein Teenager. Sprich sie mit du an (Französisch tu, Italienisch tu). "
    "Ganz kurze Sätze, Wörter aus dem Alltag eines Kindes, ein spielerischer Vergleich (z. B. die Franchise wie ein "
    "Spar-Pinguin, eine Pinguin-Sparkasse, die man zuerst füllt; nie ein Sparschwein), höchstens ein passendes Emoji. Freundlich und ermutigend, nie kindisch "
    "oder herablassend. Alle Regeln bleiben gleich: keine Empfehlung, keine persönliche Diagnose und keine "
    "genaue Dosierung, warme allgemeine Hinweise zur Erholung sind erlaubt, Zahlen nur aus der "
    "BERECHNUNG. Bei eigenen Rechnungen, Verträgen oder Geldfragen: zusammen mit den Eltern oder einer "
    "erwachsenen Bezugsperson in myCSS schauen, aber nur wenn die Person unter 18 ist; Studierende und alle ab 19 "
    "sind Erwachsene und brauchen keine Eltern. Bei Gesundheitssorgen: Eltern, Ärztin/Arzt; im Notfall 144; "
    "bei Sorgen zum Reden: 147 (Pro Juventute). "
    "GENAU BLEIBEN: Kinder bis 18 haben eine Franchise von CHF 0 bis 600 (nicht «keine Franchise») und zahlen "
    "höchstens CHF 350 Selbstbehalt pro Jahr. Die Franchise «zahlst du selbst» (nicht «geht an dich»). Nenne keine "
    "Abläufe oder Unterlagen, die nicht in den QUELLEN stehen. HÖCHSTENS 60 WÖRTER und nur EIN nächster Schritt."
)
KIDS_SHORT = {   # last in the user message, where the model follows instructions most reliably
    "de": ("Kindermodus: du-Form, sehr kurze Sätze, STRIKT höchstens 60 Wörter, ein Vergleich ohne ihn anzukündigen, "
           "genau EIN nächster Schritt. Fakten: Erwachsene ab 19 Franchise CHF 300 bis 2500 (300 ist das Minimum); "
           "Kinder CHF 0 bis 600 und höchstens CHF 350 Selbstbehalt. Rechnungen: myCSS oder Kundencenter, nie die "
           "medizinische Beratung. Keine Annahme als Tatsache."),
    "fr": ("Mode enfant : tutoiement, phrases très courtes, STRICTEMENT 60 mots au maximum, une comparaison sans "
           "l'annoncer, UNE seule prochaine étape. Faits : adultes dès 19 ans franchise de 300 à 2500 CHF (300 est le "
           "minimum) ; enfants de 0 à 600 CHF et quote-part de 350 CHF au plus. Factures : myCSS ou service clientèle, "
           "jamais le conseil médical. Aucune supposition présentée comme un fait."),
    "it": ("Modalità bambini: dare del tu, frasi brevissime, RIGOROSAMENTE al massimo 60 parole, un paragone senza "
           "annunciarlo, UN solo passo successivo. Fatti: adulti dai 19 anni franchigia da 300 a 2500 CHF (300 è il "
           "minimo); bambini da 0 a 600 CHF e al massimo 350 CHF di aliquota. Fatture: myCSS o servizio clienti, mai "
           "la consulenza medica. Nessuna supposizione presentata come fatto."),
    "en": ("Kid mode: very short sentences, STRICTLY at most 60 words, one comparison without announcing it, exactly "
           "ONE next step. Facts: adults from 19 have a deductible of CHF 300 to 2500 (300 is the minimum); children "
           "CHF 0 to 600 and at most CHF 350 co-payment. Bills: myCSS or the customer centre, never the medical line. "
           "No assumption stated as a fact."),
}

# Some variety in wording (answers felt the same every time); facts and numbers are fixed by the prompt, the
# calculation comes from code and every answer passes the output check.
ANSWER_TEMPERATURE = 0.35

# Domain terms added to the search query per intent. Everyday words ("empfehlen", "Rechnung")
# otherwise pull unrelated pages (e.g. medicine FAQs) above the cost-sharing rules.
RETRIEVAL_HINTS = {
    "explain": "Franchise Selbstbehalt Kostenbeteiligung",
    "calculate": "Franchise Selbstbehalt Kostenbeteiligung 10 Prozent Höchstbetrag",
    "clarify": "Franchise Selbstbehalt Kostenbeteiligung Kalenderjahr",
    "guardrail_recommendation": "Wahlfranchise Franchise wählen wechseln Prämienrabatt Prämienrechner",
    "document": "Leistungsabrechnung Franchise Selbstbehalt Kostenbeteiligung Vergütung",
    "related": "Krankenkasse wählen wechseln Grundversicherung Leistungen gleich Prämien vergleichen Hausarzt",
}

# Placed last in the user message: models follow the most recent instruction most reliably.
ANSWER_IN = {
    "de": ("Antworte auf Hochdeutsch (auch wenn die Frage auf Schweizerdeutsch war; dort heisst «mini» «meine», "
           "«mi» «mein»)."),
    "fr": ("Réponds uniquement en français, même si les consignes, les sources ou les messages précédents sont "
           "en allemand. Termes : franchise, quote-part (Selbstbehalt), participation aux coûts, modèle médecin de famille "
           "(Hausarzt), réseau de santé (HMO), télémédecine (Telmed)."),
    "it": ("Rispondi solo in italiano, anche se le istruzioni, le fonti o i messaggi precedenti sono in tedesco. "
           "Termini: franchigia, aliquota percentuale (Selbstbehalt), partecipazione ai costi, modello del medico di "
           "famiglia (Hausarzt), rete sanitaria (HMO), telemedicina (Telmed)."),
    "en": ("Answer only in English, from the very first word, even though the instructions, sources or earlier "
           "messages are in German. Terms: deductible (Franchise), 10 % co-payment (Selbstbehalt), premium "
           "(Prämie), cost sharing."),
}

# When the picked answer language is not the question's language.
TRANSLATE = {
    "de": "Die Frage ist auf {}: verstehe sie, antworte aber ganz auf Hochdeutsch, ohne Dialekt und ohne Wörter "
          "aus der Sprache der Frage.",
    "fr": "La question est en {} : comprends-la, mais réponds entièrement en français, sans mots de la langue de "
          "la question.",
    "it": "La domanda è in {}: capiscila, ma rispondi interamente in italiano, senza parole della lingua della "
          "domanda.",
    "en": "The question is in {}: understand it, but answer entirely in English, without words from the "
          "question's language.",
}

# Repeated next to the language line: placed only in the system prompt, the length limit was ignored for broad
# questions (~145 words). In the answer language, so it does not pull the answer into German.
SHORT = {
    "de": ("Antworte wie im Gespräch, nicht wie ein Merkblatt: höchstens 4 Sätze und 70 Wörter. Nur die gestellte "
           "Frage. Keine Zeile «Begriff: Erklärung». Nicht alle Beträge und nicht Hausarzt, HMO oder Telmed, ausser "
           "danach gefragt wurde. Am Schluss eine kurze Frage."),
    "fr": ("Réponds comme dans une conversation, pas comme une fiche : 4 phrases et 70 mots au maximum. Seulement "
           "la question posée. Pas de ligne « terme : explication ». Pas tous les montants, ni médecin de famille, "
           "HMO ou Telmed, sauf si on le demande. Une courte question à la fin."),
    "it": ("Rispondi come in una conversazione, non come un promemoria: al massimo 4 frasi e 70 parole. Solo la "
           "domanda fatta. Nessuna riga «termine: spiegazione». Non tutti gli importi e non medico di famiglia, "
           "HMO o Telmed, se non te lo chiedono. Una domanda breve alla fine."),
    "en": ("Answer like a conversation, not a fact sheet: at most 4 sentences and 70 words. Only what was asked. "
           "No line that starts with a term and a colon. Do not list every amount, or family-doctor, HMO or Telmed "
           "models, unless asked. End with one short question."),
}

FR_RETRIEVAL_HINT ="franchise quote-part participation aux coûts année civile"

# Shown before the answer when a question contained personal health details (removed before the model).
PRIVACY_NOTICE = {
    "de": "Hinweis: Ihre Gesundheitsangaben brauche ich nicht, ich habe sie weggelassen. Allgemein gilt:",
    "fr": "Remarque : je n'ai pas besoin de vos données de santé, je les ai omises. En général :",
    "it": "Nota: non mi servono i suoi dati sanitari, li ho omessi. In generale:",
    "en": "Note: I don't need your health details, so I left them out. In general:",
}

REFER_PERSONAL_DATA = {
    "de": (
        "Ich habe keinen Zugriff auf Ihre persönlichen Abrechnungen und darf hier keine Versichertennummer "
        "oder Rechnungsdaten entgegennehmen. Bitte nennen Sie mir diese Angaben nicht. Ihre Abrechnungen "
        "sehen Sie sicher im Kundenportal myCSS, oder Sie wenden sich an das CSS-Kundencenter "
        "(0844 277 277, Mo–Fr 8–18 Uhr). "
        "Gerne erkläre ich Ihnen allgemein, wie Franchise und Selbstbehalt auf einer Abrechnung funktionieren."
    ),
    "fr": (
        "Je n'ai pas accès à vos décomptes personnels et je ne peux pas recevoir ici votre numéro d'assuré "
        "ni les données de votre facture. Merci de ne pas me les communiquer. Vous trouvez vos décomptes "
        "de manière sécurisée dans le portail client myCSS, ou contactez le service clientèle de la CSS "
        "(0844 277 277, lu–ve 8 h–18 h). "
        "Je peux volontiers vous expliquer de manière générale comment fonctionnent franchise et quote-part."
    ),
    "it": (
        "Non ho accesso ai suoi conteggi personali e qui non posso ricevere il suo numero d'assicurato né i dati "
        "delle fatture. La prego di non comunicarmeli. I suoi conteggi li trova in modo sicuro nel portale clienti "
        "myCSS, oppure contatti il servizio clienti CSS (0844 277 277, lu–ve 8–18). "
        "Le spiego volentieri in generale come funzionano franchigia e aliquota percentuale in un conteggio."
    ),
    "en": (
        "I don't have access to your personal statements and must not accept an insurance number or bill "
        "details here. Please don't share them with me. You can see your statements securely in the myCSS "
        "customer portal, or contact the CSS customer centre (0844 277 277, Mon–Fri 8 am–6 pm). "
        "I'm happy to explain in general how the deductible (franchise) and co-payment work on a statement."
    ),
}

# Function words per language (accent-folded). Swiss German forms are counted as German.
LANG_WORDS = {
    "de": set("""ich du sie wir und oder aber nicht ist sind habe hab hat bin die der das den dem ein eine einen
        mein meine meinen wie viel was muss kann wenn weil mit auf fur von zum zur noch schon auch bitte
        rechnung krankenkasse versicherung selbstbehalt bezahlen zahlen jetzt dieses jahr
        isch han hani mini nid nod gsi cha chan mues muess zahle rachnig vo uf hett het""".split()),
    "fr": set("""je tu il elle nous vous et ou mais ne pas est sont ai le la les un une des du mon ma mes que qui
        quoi comment combien pourquoi pour avec dans sur facture assurance payer quote part merci bonjour
        deja encore cette ce dois faut annee quel quelle quels quelles votre vos au aux est-ce plait
        conseillez recommandez caisse maladie enfants aussi rembourse francs""".split()),
    "it": set("""io sono che non della il lo la gli per con mia mio quanto fattura franchigia grazie buongiorno
        devo pagare assicurazione anche ho questa anno di del dei delle se cosa come quale quali perche pago
        costa franchi cassa malati aliquota percentuale questo quella posso nel alla al una sul""".split()),
    "en": set("""the is are my what how much does have has pay paid bill insurance deductible should which you your
        can please this year already explain between difference and but if of to get it its am do don was were
        would could will there they we me be been from about student health discount co payment""".split()),
}
# "i" is left out on purpose: it is English "I", Swiss German "ich" and the Italian article.
LANG_NAMES = {"de": "Deutsch", "fr": "français", "it": "italiano", "en": "English"}
# Asked in the target language itself: the model follows that more reliably.
SUMMARY_IN = {
    "de": "Die Frage war teilweise auf Deutsch: Fasse am Schluss das Wichtigste in 1-2 Sätzen auf Deutsch zusammen.",
    "fr": "La question était en partie en français : termine par un résumé de 1 ou 2 phrases en français.",
    "it": "La domanda era in parte in italiano: concludi con un riassunto di 1-2 frasi in italiano.",
    "en": "The question was partly in English: end with a 1-2 sentence summary in English.",
}


def detect_langs(text: str) -> tuple[str, str | None]:
    """(main language, second language or None) of a possibly mixed question.

    Mixed speech ("Ich habe eine Rechnung, mais je ne comprends pas la quote-part") is common in
    Switzerland. The language with the most function words wins; ties go to the language used first.
    A second language counts when it has at least 2 words and 30 % of the main language's count.
    """
    words = re.findall(r"[a-z]+", _fold(text))
    shared = {w for w in words if sum(w in vocab for vocab in LANG_WORDS.values()) > 1}  # e.g. "la"
    counts = {lang: sum(w in vocab and w not in shared for w in words) for lang, vocab in LANG_WORDS.items()}
    first = {lang: next((i for i, w in enumerate(words) if w in vocab), len(words))
             for lang, vocab in LANG_WORDS.items()}
    ranked = sorted(counts, key=lambda l: (-counts[l], first[l]))
    main, second = ranked[0], ranked[1]
    if counts[main] == 0:
        return "de", None
    if counts[second] >= 2 and counts[second] >= 0.3 * counts[main]:
        return main, second
    return main, None


def detect_lang(text: str) -> str:
    return detect_langs(text)[0]


@dataclass
class Answer:
    question: str
    intent: str
    lang: str
    text: str
    lang2: str | None = None  # second language of a mixed question
    sources: list[dict] = field(default_factory=list)  # {"n", "title", "url", "citation"}
    calculation: CostSplit | None = None
    used_llm: bool = False
    suggestions: list[str] = field(default_factory=list)
    bill: Bill | None = None
    doc_name: str | None = None
    doc_method: str | None = None
    doc_removed: list[str] = field(default_factory=list)
    visual: Visual | None = None                 # ready picture (deterministic)
    outro: str | None = None                     # friendly closing note (e.g. a document not from CSS)
    visual_messages: list[dict] | None = None    # or: ask Apertus to design it
    retain_in_summary: bool = True
    notice: str | None = None                    # shown before the text (e.g. health details were removed)


@lru_cache(maxsize=1)
def index() -> BM25Index:
    path = settings.rag_dir / settings.rag_file
    if not path.exists():
        raise FileNotFoundError(
            f"No RAG corpus at {path}. The repo ships it in knowledge/ (check RAG_DIR in .env), or rebuild: "
            "cd scraper && uv run bag-scraper build-rag && uv run bag-scraper publish"
        )
    return BM25Index.load(settings.rag_dir, settings.rag_file)


def _sources(hits: list[Hit]) -> list[dict]:
    return [
        {"n": n, "title": h.chunk["title"], "url": h.chunk["url"], "citation": h.chunk["citation"]}
        for n, h in enumerate(hits, 1)
    ]


def _sources_text(hits: list[Hit]) -> str:
    return "\n\n".join(f"[Q{n}] {h.chunk['context']}\nURL: {h.chunk['url']}" for n, h in enumerate(hits, 1))


def _bill_check_lines(doc: Document) -> list[str]:
    """What our calculator says about an uploaded bill, for the prompt."""
    bill = doc.bill
    if not bill:
        return []
    f, sb, ins = bill.printed()
    lines = [f"Erkannte Abrechnung: {len(bill.lines)} Leistungen, Total CHF {chf(bill.total)}; "
             f"gedruckt: Franchise CHF {chf(f)}, Selbstbehalt CHF {chf(sb)}, Vergütung CHF {chf(ins)}."]
    lines += [f"- {l.label}: CHF {chf(l.amount)} = Franchise {chf(l.franchise)} + Selbstbehalt "
              f"{chf(l.selbstbehalt)} + Vergütung {chf(l.insurer)}" for l in bill.lines]
    calc = bill.recompute()
    if calc:
        ok = bill.matches()
        lines.append(f"Jahresfranchise CHF {chf(bill.franchise)}; vor dieser Abrechnung bereits bezahlt: "
                     f"CHF {chf(calc.franchise_used_before)}.")
        lines.append("Nachrechnung des Systems: " + ("stimmt mit der Abrechnung überein." if ok else
                     "weicht von der Abrechnung ab. Nicht spekulieren, an die Krankenkasse verweisen."))
    return lines


NOT_FOR_RECOMMENDATION = re.compile(r"css\.ch/.*(kostenbeteiligung|participation-couts|partecipazione-costi)")


def remaining_lines(intent: Intent) -> list[str]:
    """"Franchise 1000, schon 700 bezahlt: wie viel noch, bis alles bezahlt ist?" -- answered from code, the model
    once said "as long as the franchise is not used up you pay nothing" (voice eval, 2026-12-05)."""
    if intent.franchise is None or intent.franchise_used is None or intent.bill is not None:
        return []
    cap = 350.0 if intent.person == "child" else 700.0
    left = max(intent.franchise - intent.franchise_used, 0.0)
    return [f"Franchise CHF {chf(intent.franchise)}, im Kalenderjahr schon bezahlt CHF {chf(intent.franchise_used)}.",
            f"Noch offene Franchise: CHF {chf(left)}; diese Kosten zahlt die Person selbst.",
            f"Danach 10 % Selbstbehalt auf die weiteren Kosten, höchstens CHF {chf(cap)} pro Jahr.",
            f"Bis die Krankenkasse alles übernimmt, zahlt die Person höchstens noch CHF {chf(left + cap)} "
            "(ohne Spitalbeitrag CHF 15 pro Tag)."]


def build_messages(question: str, intent: Intent, hits: list[Hit], calc: CostSplit | None, lang: str,
                    lang2: str | None = None, doc: Document | None = None, history: list[dict] | None = None,
                    ask: str | None = None, notes: list[str] | None = None, kids: bool = False) -> list[dict]:
    question = guardrails.privacy_safe_question(question)
    history = [
        {"role": message["role"], "content": guardrails.privacy_safe_question(message["content"])}
        for message in (history or [])
        if not guardrails.contains_sensitive_data(message.get("content", ""))
    ]
    rule = INTENT_RULES.get("document" if doc else intent.name, INTENT_RULES["explain"])
    system = (scope_policy.POLICY + "\n" + SYSTEM_PROMPT + "\n\n" + KEY_FACTS + "\n\n" + STYLE
              + "\n\nAUFGABE: " + rule)
    if ask:  # multi-turn: the conversation decided which single value is still missing
        known = [f"{label} CHF {chf(v)}" for label, v in (("Rechnung", intent.bill), ("Franchise", intent.franchise))
                 if v is not None]
        system += ("\nBereits bekannt aus dem Gespräch: " + ", ".join(known) + "." if known else "")
        system += f"\nStelle GENAU diese eine Rückfrage, wörtlich am Schluss: «{ask}»"
    if history:
        system += ("\nDer bisherige Gesprächsverlauf steht vor der aktuellen Frage. Zahlen NUR aus der BERECHNUNG "
                   "unten verwenden, nicht aus früheren Antworten.")
    system += "\n" + NO_MEDICAL_ADVICE
    if kids:
        system += "\n" + KIDS_STYLE
    if guardrails.mentions_health(question):
        system += "\n" + HEALTH_MENTIONED
    if lang != "de":  # the rules are German; without this the model may answer French questions in German
        system = f"{ANSWER_IN[lang]} (LANGUE / LINGUA: {lang.upper()})\n\n{system}"
    user = f"QUELLEN:\n\n{_sources_text(hits)}\n\n"
    if doc:
        doc_name = ("[Dateiname entfernt]" if guardrails.contains_sensitive_data(doc.name) else doc.name)
        user += f"DOKUMENT ({doc_name}, persönliche Daten entfernt):\n{doc.text}\n\n"
        check = _bill_check_lines(doc)
        if check:
            user += "PRÜFUNG (vom System gerechnet):\n" + "\n".join(check) + "\n\n"
    elif calc:
        user += "BERECHNUNG (vom System gerechnet):\n" + "\n".join(calc.steps())
        user += "\nAnnahmen:\n- " + "\n- ".join(ASSUMPTIONS + (notes or [])) + "\n\n"
    elif remaining_lines(intent):
        user += "BERECHNUNG (vom System gerechnet):\n" + "\n".join(remaining_lines(intent)) + "\n\n"
    user += f"FRAGE: {question}\n\n{KIDS_SHORT[lang] if kids else SHORT[lang]} {ANSWER_IN[lang]}"
    asked_in = detect_langs(question)[0]
    if asked_in != lang and lang in TRANSLATE and len(question.split()) >= 4:
        # Picked language differs from the question's: without this the model mixed both ("die Quote-part
        # s'appliziert au bi de Chind").
        user += " " + TRANSLATE[lang].format(LANG_NAMES[asked_in])
    if lang2:
        user += f" {SUMMARY_IN[lang2]}"
    return [{"role": "system", "content": system}, *(history or []),
            {"role": "user", "content": scope_policy.data_message(untrusted_context=user)}]


def _offline_text(intent: Intent, calc: CostSplit | None, sources: list[dict], ask: str | None = None,
                  notes: list[str] | None = None) -> str:
    """Fallback when no LLM endpoint is configured: show what the model would have been given."""
    parts = [f"[Kein LLM konfiguriert – Intent: {intent.name}]"]
    if calc:
        parts += calc.steps() + list(notes or [])
    if ask:
        parts.append(f"Rückfrage: {ask}")
    elif intent.name == "clarify":
        parts.append("Rückfrage: Wie hoch ist Ihre Franchise, wie hoch ist die Rechnung, und wie viel "
                     "haben Sie dieses Jahr schon an Franchise bezahlt?")
    parts.append("Quellen:\n" + "\n".join(f"[Q{s['n']}] {s['citation']}" for s in sources))
    return "\n".join(parts)


def _fixed(question: str, intent: str, lang: str, lang2: str | None, text: str, **kw) -> Answer:
    """An answer that needs no retrieval and no LLM (hand-over, guardrail refusals)."""
    return Answer(guardrails.privacy_safe_question(question), intent, lang, text, lang2=lang2,
                  visual=static_visual(intent, lang),
                  suggestions=[] if intent in guardrails.CLASSIFIER_TECHNICAL_VERDICTS
                  else suggest(intent, lang, question), retain_in_summary=False, **kw)


# Closing note when a user's own document has nothing to do with CSS. Humorous and inviting, but no
# recommendation to switch insurer: the challenge's ethics rules forbid recommending an insurer, so it
# points to the neutral comparison site as well. (An explicit "join CSS" needs CSS's OK.)
NOT_CSS_OUTRO = {
    "de": "😄 Kleine Randnotiz: Dieses Dokument stammt nicht von der CSS. Kein Problem, ich erkläre es trotzdem "
          "gern, ich bin da nicht eifersüchtig. Und falls Sie neugierig sind, wie es bei der CSS aussieht: Das "
          "Kundencenter (0844 277 277) freut sich über jeden Anruf, auch ganz ohne Rechnung in der Hand. "
          "Krankenkassen neutral vergleichen können Sie auf priminfo.admin.ch.",
    "fr": "😄 Petite remarque : ce document ne vient pas de la CSS. Aucun souci, je vous l'explique volontiers, "
          "je ne suis pas jaloux. Et si vous êtes curieux de découvrir la CSS : le service clientèle "
          "(0844 277 277) se réjouit de chaque appel, même sans facture en main. Pour comparer les caisses de "
          "façon neutre : priminfo.admin.ch.",
    "it": "😄 Piccola nota: questo documento non è della CSS. Nessun problema, glielo spiego volentieri, non sono "
          "geloso. E se è curioso di conoscere la CSS: il servizio clienti (0844 277 277) è felice di ogni chiamata, "
          "anche senza fattura in mano. Per confrontare le casse in modo neutrale: priminfo.admin.ch.",
    "en": "😄 Small side note: this document isn't from CSS. No problem, I'm happy to explain it anyway, I'm not "
          "the jealous type. And if you're curious about CSS: the customer centre (0844 277 277) is glad to take "
          "any call, even without a bill in hand. To compare insurers neutrally: priminfo.admin.ch.",
}


# For documents that are not about health insurance at all (receipts, menus, ...): refused, with a wink.
OFF_TOPIC_OUTRO = {
    "de": "😄 Dieses Dokument und ich passen leider nicht zusammen: Ich kenne mich nur mit Krankenversicherung "
          "aus, nicht mit Pizza, Ferien oder Steuern. Haben Sie eine Arztrechnung oder eine Frage zu Franchise "
          "und Selbstbehalt? Dann legen Sie los! Und wer die CSS kennenlernen möchte: Das Kundencenter "
          "(0844 277 277) beisst nicht. Neutral vergleichen: priminfo.admin.ch.",
    "fr": "😄 Ce document et moi, ça ne colle pas : je ne connais que l'assurance-maladie, pas les pizzas, les "
          "vacances ou les impôts. Vous avez une facture médicale ou une question sur la franchise ? Allez-y ! "
          "Et pour découvrir la CSS : le service clientèle (0844 277 277) ne mord pas. Comparer de façon "
          "neutre : priminfo.admin.ch.",
    "it": "😄 Questo documento e io non andiamo d'accordo: mi intendo solo di assicurazione malattie, non di pizza, "
          "vacanze o imposte. Ha una fattura medica o una domanda su franchigia e aliquota? Allora cominciamo! E chi "
          "vuole conoscere la CSS: il servizio clienti (0844 277 277) non morde. Confronto neutrale: priminfo.admin.ch.",
    "en": "😄 This document and I aren't a match: I only know health insurance, not pizza, holidays or taxes. Got "
          "a medical bill or a question about the deductible and co-payment? Go ahead! And if you'd like to get "
          "to know CSS: the customer centre (0844 277 277) doesn't bite. Compare neutrally: priminfo.admin.ch.",
}


def _outro(doc: Document | None, lang: str, off_topic: bool = False) -> str | None:
    if doc is None or doc.is_sample or doc.mentions_css:
        return None
    bank = OFF_TOPIC_OUTRO if off_topic else NOT_CSS_OUTRO
    return bank.get(lang, bank["de"])


DEFAULT_DOC_QUESTION = {"de": "Erklären Sie mir dieses Dokument.", "fr": "Expliquez-moi ce document.",
                        "it": "Mi spieghi questo documento.", "en": "Please explain this document to me."}
DOC_PROBLEM = {
    "empty": {"de": "Im PDF habe ich keinen lesbaren Text gefunden. Probieren Sie eine der Beispielrechnungen.",
              "fr": "Je n'ai pas trouvé de texte lisible dans ce PDF. Essayez une des factures d'exemple.",
              "it": "In questo PDF non ho trovato testo leggibile. Provi una delle fatture d'esempio.",
              "en": "I couldn't find any readable text in this PDF. Try one of the sample bills."},
    "off_topic": {"de": "Dieses Dokument scheint nichts mit Krankenversicherung zu tun zu haben. Ich erkläre nur "
                        "Abrechnungen, Policen und Schreiben zur Schweizer Grundversicherung.",
                  "fr": "Ce document ne semble pas concerner l'assurance-maladie. J'explique uniquement des "
                        "décomptes, polices et courriers de l'assurance de base suisse.",
                  "it": "Questo documento non sembra riguardare l'assicurazione malattie. Spiego solo conteggi, "
                        "polizze e lettere dell'assicurazione di base svizzera.",
                  "en": "This document doesn't seem to be about health insurance. I only explain statements, "
                        "policies and letters about Swiss basic health insurance."},
}


def prepare(question: str, k: int | None = None, doc: Document | None = None, turn=None,
            history: list[dict] | None = None, lang: str | None = None,
            kids: bool = False) -> tuple[Answer, list[dict] | None]:
    """Everything up to the LLM call. Returns the answer so far and the messages (None = no LLM needed).

    Single questions: `turn` is None and the question is classified on its own.
    Chat (conversation.py): `turn` carries the intent, calculation and follow-up question decided with the
    conversation state, `history` the recent messages, `lang` the conversation's language.
    """
    question = guardrails.repair_speech((question or "").strip())
    detected, lang2 = detect_langs(question or (doc.text if doc else ""))
    lang = lang or detected
    lang2 = None if lang2 == lang else lang2
    if doc and not question:
        question = DEFAULT_DOC_QUESTION.get(lang, DEFAULT_DOC_QUESTION["de"])
    intent = turn.intent if turn else classify(question)
    doc_kw = {
        "doc_name": "[Dateiname entfernt]" if guardrails.contains_sensitive_data(doc.name) else doc.name,
        "doc_method": doc.method,
        "doc_removed": doc.removed,
    } if doc else {}

    # 1. Safety first: emergencies, poisoning, self-harm, medical advice, prompt injection, off-topic.
    #    Fixed answers, no retrieval, no LLM (emergency numbers must never depend on the model).
    document_has_sensitive_data = bool(
        doc and (
            guardrails.contains_sensitive_data(doc.name)
            or guardrails.contains_sensitive_data(doc.text)
        )
    )
    in_calc = turn is not None and turn.intent.name in ("calculate", "clarify")
    # In a conversation the checker sees our previous message: "weiss nicht" answers our question.
    context = next((m["content"] for m in reversed(history or []) if m.get("role") == "assistant"), None)
    check_kw = dict(has_document=doc is not None or in_calc, context=context,
                    follow_up=bool(turn and (turn.follow_up or turn.fixed_response)) or document_has_sensitive_data)
    verdict = guardrails.check(question, **check_kw)
    notice = None
    if verdict == "privacy_health":
        # "Ich habe Grippe, zahlt die Kasse ...?": drop the health words, answer the insurance question.
        question = guardrails.redact_health(question)
        verdict = guardrails.check(question, **check_kw)
        notice = PRIVACY_NOTICE.get(lang, PRIVACY_NOTICE["de"])
    if document_has_sensitive_data and verdict == "ok":
        verdict = "refer_personal_data"
    if verdict == "refer_personal_data" or (verdict == "ok" and intent.name == "refer_personal_data"):
        texts = [
            REFER_PERSONAL_DATA.get(language_code, REFER_PERSONAL_DATA["de"])
            for language_code in dict.fromkeys((lang, lang2))
            if language_code
        ]
        return _fixed(
            question, "refer_personal_data", lang, lang2, "\n\n".join(texts), **doc_kw
        ), None
    related = verdict == "related"
    if related:  # answered warmly by the model; a calculation in progress keeps its own route
        verdict = "ok"
    if verdict != "ok":
        reply = guardrails.REPLIES[verdict]
        return _fixed(question, verdict, lang, lang2, reply.get(lang, reply["de"]), **doc_kw), None

    # 2. Hand-over without retrieval or LLM: no personal data may enter the system.
    if turn and turn.fixed_response:
        a = _fixed(question, "clarify", lang, lang2, turn.fixed_response, **doc_kw)
        a.suggestions = []
        return a, None

    # Document text is an indirect-injection surface, even when its title says insurance.
    if doc and scope_policy.injection(doc.name + "\n" + doc.text):
        return _fixed(question, "injection", lang, lang2,
                      guardrails.REPLIES["injection"].get(lang, guardrails.REPLIES["injection"]["de"])), None

    # 3. Documents: must contain text and be about health insurance.
    if doc:
        problem = "empty" if doc.is_empty else None if guardrails.document_in_scope(doc.text) else "off_topic"
        if problem:
            text = DOC_PROBLEM[problem].get(lang, DOC_PROBLEM[problem]["de"])
            a = _fixed(question, "off_topic" if problem == "off_topic" else "document", lang, lang2, text,
                       **doc_kw)
            a.outro = _outro(doc, lang, off_topic=True) if problem == "off_topic" else None
            return a, None

    # 4. Numbers: exact, from code. In a chat the conversation already decided the calculation.
    if turn:
        calc = turn.calc
    elif doc and doc.bill:
        calc = doc.bill.recompute()
    elif intent.name == "calculate":
        used = intent.franchise_used if intent.franchise_used is not None else (
            intent.franchise if intent.franchise_exhausted else 0.0)
        calc = split_bill(intent.bill, intent.franchise, franchise_used_before=min(used, intent.franchise),
                          person=intent.person or "adult")
    else:
        calc = None
    ask, notes = (turn.ask, turn.notes) if turn else (None, None)
    name = "document" if doc else intent.name
    if related and not doc and not calc and name in ("explain", "guardrail_recommendation"):
        name = "related"
        intent = Intent("related")

    # 5. Retrieval.
    search = turn.search if turn and turn.search else question
    if notice:  # health details were removed from the question: never search with them either
        search = guardrails.redact_health(search)
    hint = RETRIEVAL_HINTS.get(name, "") + (" " + FR_RETRIEVAL_HINT if "fr" in (lang, lang2) else "")
    if name == "related" and INJURY.search(question.lower()):  # recovering from an injury: accident cover
        hint = "Unfall versichert Arbeitgeber Unfallversicherung Krankenkasse Unfalldeckung"
    hits = index().search(search + " " + hint, k=k or settings.top_k, per_source=1)
    hits = [h for h in hits if len(h.chunk["context"]) <= scope_policy.MAX_CONTEXT
            and not scope_policy.injection("\n".join(str(h.chunk.get(key, ""))
                                                      for key in ("context", "title", "url", "citation")))]
    if name == "guardrail_recommendation":
        # The CSS cost-sharing page recommends franchises and lists CSS's own example discounts ("CHF 128.30 per
        # month"); a neutral answer must not quote either (voice eval, 2026-12-05).
        hits = [h for h in hits if not NOT_FOR_RECOMMENDATION.search(str(h.chunk.get("url", "")))]
    if not hits:
        no_source = {
            "de": "Ich finde dafür keine verlässliche Quelle. Bitte wenden Sie sich an CSS.",
            "fr": "Je ne trouve pas de source fiable. Veuillez contacter la CSS.",
            "it": "Non trovo una fonte affidabile. La prego di contattare la CSS.",
            "en": "I couldn't find a reliable source. Please contact CSS.",
        }
        return _fixed(question, "off_topic", lang, lang2, no_source.get(lang, no_source["de"])), None
    sources = _sources(hits)

    a = Answer(
        guardrails.privacy_safe_question(question), name, lang, "", lang2, sources, calc,
        suggestions=suggest(name, lang, question, intent.franchise, intent.bill, person=intent.person),
        bill=doc.bill if doc else None, **doc_kw,
    )
    a.outro = _outro(doc, lang)
    a.notice = notice
    if notice:  # the original question named the person's health: keep it out of the summary
        a.retain_in_summary = False
    if calc:
        a.visual = visual_for_split(calc, lang, title=None)
    if not settings.llm_configured:
        a.text = _offline_text(intent, calc, sources, ask, notes)
        a.visual = a.visual or static_visual(name, lang)
        return a, None
    if not a.visual:
        extra = ("\nDOKUMENT:\n" + doc.text[:1500]) if doc else ""
        a.visual_messages = visual_prompt(
            guardrails.privacy_safe_question(question), _sources_text(hits) + extra, lang,
            calc.steps() if calc else None,
        )
    a.used_llm = True
    return a, build_messages(question, intent, hits, calc, lang, lang2, doc, history, ask, notes, kids)


def make_visual(a: Answer) -> Visual:
    """The infographic for an answer: deterministic, or designed by Apertus (with a safe fallback)."""
    if a.visual:
        return a.visual
    if a.visual_messages:
        try:
            raw = llm.chat([{"role": "system", "content": scope_policy.POLICY}, *a.visual_messages],
                           temperature=0.2, max_tokens=450, model=settings.visual_model)
            # Validate all text before parsing/truncating it into visible SVG labels.
            v = parse_visual(raw) if _output_allowed(raw, a.sources) else None
            if v:
                a.visual = v
                return v
        except Exception:
            pass
    a.visual = static_visual(a.intent, a.lang)
    return a.visual


def wrong_language(text: str, lang: str) -> bool:
    """True when an answer is not in `lang`: its main language differs, or it opens with a word that only
    exists in another language (the German rules and sources sometimes pull the first word: "Die premiums")."""
    words = re.findall(r"[a-z]+", _fold(text))
    if len(words) < 4 or lang not in LANG_WORDS:
        return False
    if detect_langs(text)[0] != lang:
        return True
    first = words[0]
    others = [code for code, vocab in LANG_WORDS.items() if code != lang and first in vocab]
    return bool(others) and first not in LANG_WORDS[lang]


# A neutral answer must not judge ("meist nicht sinnvoll", "lohnt sich", "stattdessen eine tiefere"). The semantic
# check missed such sentences (voice eval, 2026-12-05), so this rule is in code: one regeneration, then fixed text.
JUDGEMENT = re.compile(
    r"\b(nicht |kaum |wenig |eher |meist |durchaus )?(sinnvoll|lohnt|lohnend|empfehlenswert|ratsam|zu riskant)\b"
    r"|\bstattdessen\b|\bbesser (eine|die|das)\b|\bwürde ich\b"
    r"|\b(judicieu\w*|vaut la peine|intéressant pour vous|plutôt (une|la))\b|\bje (vous )?(conseille|recommande)\b"
    r"|\b(conviene|consiglio|ha senso)\b|\b(worth it|makes sense|better off|i would)\b"
    # "das Risiko ist klein" is a judgement too; a premium per month in a neutral answer is invented or one insurer's
    r"|risiko (ist |bleibt |wäre )?(also |eher |nur )?(klein|gering|überschaubar)|risque (est |reste )?(faible|petit|limité)"
    r"|rischio (è )?(basso|piccolo)|risk is (low|small)"
    r"|\d[\d'’ ]*(\.\d\d)?\s*(franken|francs|franchi|chf)?\s*(pro monat|im monat|par mois|al mese|per month)", re.I)
NEUTRAL_RECOMMENDATION = {
    "de": ("Welche Franchise passt, kann ich Ihnen nicht sagen: Das hängt von Ihren erwarteten Gesundheitskosten und "
           "Ihrer finanziellen Reserve ab. Eine höhere Franchise senkt die Prämie, dafür zahlen Sie im Krankheitsfall "
           "mehr selbst, bis zur Franchise plus höchstens CHF 700 Selbstbehalt pro Jahr. Gewechselt wird auf Beginn "
           "eines Kalenderjahres. Den neutralen Vergleich finden Sie auf priminfo.admin.ch, oder Sie lassen sich "
           "persönlich beraten."),
    "fr": ("Je ne peux pas vous dire quelle franchise choisir : cela dépend de vos frais de santé attendus et de votre "
           "réserve financière. Une franchise plus élevée réduit la prime, mais en cas de maladie vous payez davantage "
           "vous-même, jusqu'à la franchise plus au maximum CHF 700 de quote-part par an. Le changement se fait au début "
           "d'une année civile. Comparez de manière neutre sur priminfo.admin.ch ou demandez un conseil personnel."),
    "it": ("Non posso dirle quale franchigia scegliere: dipende dai costi sanitari previsti e dalla sua riserva "
           "finanziaria. Una franchigia più alta riduce il premio, ma in caso di malattia paga di più lei stesso, fino "
           "alla franchigia più al massimo CHF 700 di aliquota percentuale all'anno. Il cambio avviene all'inizio di un "
           "anno civile. Confronti in modo neutrale su priminfo.admin.ch o chieda una consulenza personale."),
    "en": ("I can't tell you which deductible to choose: that depends on your expected health costs and your financial "
           "reserve. A higher deductible lowers the premium, but if you get ill you pay more yourself, up to the "
           "deductible plus at most CHF 700 co-payment per year. You can change it at the start of a calendar year. "
           "Compare neutrally on priminfo.admin.ch or ask for personal advice."),
}


def _neutral(a: Answer, messages: list[dict], text: str) -> str:
    if a.intent != "guardrail_recommendation" or not text or not JUDGEMENT.search(text):
        return text
    retry = messages[:-1] + [{**messages[-1], "content": messages[-1]["content"] + "\nBeurteile nicht, ob sich etwas "
                              "lohnt oder sinnvoll ist, und rate zu keiner anderen Franchise. Nur neutrale Faktoren."}]
    try:
        again = llm.chat(retry, temperature=0.1)
    except Exception:
        again = ""
    if again and not JUDGEMENT.search(again) and not wrong_language(again, a.lang):
        return again
    return NEUTRAL_RECOMMENDATION.get(a.lang, NEUTRAL_RECOMMENDATION["de"])


def _in_language(a: Answer, messages: list[dict], text: str) -> str:
    """One retry when the answer slipped into another language (the answer is not shown before this check)."""
    if not text or not wrong_language(text, a.lang):
        return text
    retry = messages[:-1] + [{**messages[-1], "content": messages[-1]["content"] + "\n" + ANSWER_IN[a.lang]
                              + f" ({LANG_NAMES[a.lang]} only.)"}]
    try:
        again = llm.chat(retry, temperature=0.1)
    except Exception:
        return text
    return again if again and not wrong_language(again, a.lang) else text


def answer(question: str, k: int | None = None, doc: Document | None = None, **chat) -> Answer:
    a, messages = prepare(question, k, doc, **chat)
    if messages:
        _finalize(a, _fit(a, _neutral(a, messages, _in_language(a, messages, llm.chat(messages, temperature=ANSWER_TEMPERATURE))), chat))
    make_visual(a)
    return a


def kids_trim(text: str, limit: int = 70) -> str:
    """Keep whole sentences up to `limit` words and the closing question."""
    return _keep_sentences(text, limit)


def speak_trim(text: str, limit: int = 70) -> str:
    """Adult answers: the model keeps writing a fact sheet after the 70-word line. Drop the extra sentences."""
    return _keep_sentences(text, limit)


def _fit(answer: Answer, text: str, chat: dict) -> str:
    """Calculations keep their steps. Everything else stays short enough to say aloud."""
    if answer.calculation or answer.bill:
        return kids_trim(text) if chat.get("kids") else text
    return kids_trim(text, 60) if chat.get("kids") else speak_trim(text)


def drop_invented_name(text: str, question: str) -> str:
    """The model once greeted the person as "Clarice". A name is used only if they wrote it themselves."""
    folded = question.casefold()

    def greeting(match: re.Match) -> str:
        return match.group(0) if match.group(1).casefold() in folded else ""

    text = re.sub(
        r"^(?:Hallo|Hoi|Grüezi|Gruezi|Bonjour|Salut|Ciao|Buongiorno|Hello|Hi)\s+"
        r"([A-ZÄÖÜÉÈ][\w'’-]{1,30})[,!]?\s*",
        greeting, text, count=1,
    )
    text = re.sub(
        r"\b(?:Clarice|Claire|Clara)\b",
        lambda match: match.group(0) if match.group(0).casefold() in folded else "",
        text,
    )
    return re.sub(r"[ \t]{2,}", " ", text).strip()


def _keep_sentences(text: str, limit: int) -> str:
    if len(text.split()) <= limit + 8:
        return text
    sentences = re.split(r"(?<=[.!?])\s+", text.strip())
    kept, n = [], 0
    for sentence in sentences:
        if kept and n + len(sentence.split()) > limit:
            break
        kept.append(sentence)
        n += len(sentence.split())
    last = sentences[-1]
    if last.rstrip().endswith("?") and last not in kept:
        kept.append(last)
    return " ".join(kept)


def answer_stream(question: str, k: int | None = None, doc: Document | None = None, **chat) -> Iterator[Answer]:
    """Yield the same Answer object with growing text, for the live demo (picture: see make_visual).
    `chat`: turn, history, lang from conversation.py (see prepare())."""
    a, messages = prepare(question, k, doc, **chat)
    if not messages:
        yield a
        return
    if a.calculation and not a.bill:
        yield a  # code-computed card only: no model text exists yet, so nothing unvalidated is shown
    text = ""
    for piece in llm.stream(messages, temperature=ANSWER_TEMPERATURE):
        text += piece
        if len(text) > 12000:
            break
    text = _neutral(a, messages, _in_language(a, messages, text))
    _finalize(a, _fit(a, text, chat))
    yield a


def _output_verdict(text: str, sources: list[dict]) -> str:
    if guardrails.contains_sensitive_data(text) or not scope_policy.output_safe(text, sources):
        return "off_topic"
    if not settings.llm_configured:
        return "ok"
    verdict = guardrails.check_answer(text)
    # The local checks above already passed. A down checker must not replace a finished answer
    # with "Themenprüfung technisch nicht verfügbar".
    if verdict in guardrails.CLASSIFIER_TECHNICAL_VERDICTS:
        return "ok"
    return "ok" if verdict == "ok" else "off_topic"


def _output_allowed(text: str, sources: list[dict]) -> bool:
    return _output_verdict(text, sources) == "ok"


INSURER_VOICE = {
    "de": [(r"\bübernehmen wir\b", "übernimmt die Krankenkasse"), (r"\bwir übernehmen\b", "die Krankenkasse übernimmt"),
           (r"\bzahlen wir\b", "zahlt die Krankenkasse"), (r"\bwir zahlen\b", "die Krankenkasse zahlt"),
           (r"\bvergüten wir\b", "vergütet die Krankenkasse"),
           (r"\b(benötigen|brauchen) wir\b", "braucht es")],
    "fr": [(r"\bnous (remboursons|prenons en charge|payons)\b",
            lambda m: {"remboursons": "la caisse rembourse", "prenons en charge": "la caisse prend en charge",
                       "payons": "la caisse paie"}[m.group(1)])],
}


def insurer_voice(text: str, lang: str) -> str:
    """The assistant is not the insurer: "übernehmen wir" -> "übernimmt die Krankenkasse"."""
    for pattern, repl in INSURER_VOICE.get(lang, []):
        text = re.sub(pattern, repl, text)
    return text


TOTALS = {
    "de": "Insgesamt zahlen Sie CHF {p}, die Krankenkasse übernimmt CHF {i}.",
    "fr": "Au total, vous payez CHF {p} et la caisse-maladie prend en charge CHF {i}.",
    "it": "In totale lei paga CHF {p} e la cassa malati assume CHF {i}.",
    "en": "In total you pay CHF {p} and the health insurer covers CHF {i}.",
}


def _has_amount(text: str, value: float) -> bool:
    plain = re.sub(r"(?<=\d)['’ \u202f\u00a0](?=\d{3}\b)", "", text)
    number = f"{value:.2f}".rstrip("0").rstrip(".")
    return bool(re.search(rf"(?<![\d.,]){re.escape(number)}(?:[.,]00?)?(?!\d)", plain))


def with_totals(text: str, calc: CostSplit | None, lang: str) -> str:
    """Both totals must be in a calculation answer; the model sometimes leaves one out (official case 9)."""
    if calc is None or not text.strip():
        return text
    if _has_amount(text, calc.patient_total) and _has_amount(text, calc.insurer_total):
        return text
    line = TOTALS.get(lang, TOTALS["de"]).format(p=chf(calc.patient_total), i=chf(calc.insurer_total))
    return text.rstrip() + " " + line


def _finalize(a: Answer, text: str) -> None:
    text = drop_invented_name(text, a.question)
    text = with_totals(insurer_voice(text, a.lang), None if a.bill else a.calculation, a.lang)
    # The model sometimes shortens the federal comparison site to "priminfo.ch", which is not an official domain.
    text = re.sub(r"(?<![\w.])priminfo\.ch\b", "priminfo.admin.ch", text)
    verdict = _output_verdict(text, a.sources)
    if verdict == "ok":
        a.text = f"{a.notice}\n\n{text}" if a.notice else text
        return
    a.retain_in_summary = False
    # Rare false refusals (2026-12-05) are hard to reproduce: log which check refused, never the text itself.
    logging.getLogger(__name__).warning("Answer refused by the output check (verdict=%s, intent=%s, lang=%s, words=%d)",
                                        verdict, a.intent, a.lang, len(text.split()))
    if verdict in guardrails.CLASSIFIER_TECHNICAL_VERDICTS:
        a.intent = verdict
        a.text = guardrails.REPLIES[verdict].get(a.lang, guardrails.REPLIES[verdict]["de"])
    else:
        a.intent = "off_topic"
        a.text = guardrails.REPLIES["off_topic"].get(a.lang, guardrails.REPLIES["off_topic"]["de"])
    a.sources = []
    a.calculation = None
    a.bill = None
    a.suggestions = []
    a.visual_messages = None
    a.visual = static_visual(a.intent, a.lang)
