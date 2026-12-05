## 2026-12-05 — Jiaqi: kinder healthcare answers

Fetched `Aditya74747/apertus-basel` (`5b3af90`, fast-forward, 110 commits). Local UI stash left conflicts;
upstream copies of the conflicted files were kept. `.env` stayed untracked.

Answering rules: questions about the healthcare industry, symptoms, medicines and recovery are no longer
refused (`guardrails.check` returns `related`). The model may give warm, general recovery suggestions.
Emergencies (144/112), poisoning (145), self-harm (143/147) and prompt injection stay fixed refusals.
Personal diagnosis and an exact dose stay out of the prompt. Live check: "Ich habe eine Erkältung. Was
hilft zur Genesung?" → intent `related`, a warm answer (rest, fluids, pharmacy, family doctor, 144).
Guardrail tests: 30 passed on the touched cases. Demo restarted on port 7860 from this checkout.

Official numbers in an answer are call links (`tel:`): 144, 112, 145, 143, 147, CSS medical
+41 58 277 77 77, customer centre 0844 277 277. The help-menu rows and "Mit einer Person sprechen"
dial those two CSS numbers.

A phone on the public sslip.io link showed "Themenprüfung technisch nicht verfügbar" for
"Unterschied zwischen Selbstbehalt und Franchise". That sentence is the topic-check call failing,
not the "äh". A clear insurance or health question is now answered from the local rules when that
call fails, and a finished answer is kept if only the output check is down. Not yet on the public link.

Answers for a plain question are capped at about 70 words and 4 sentences, spoken like a conversation.
The model was listing every amount plus Hausarzt, HMO and Telmed after a simple difference question.

The model greeted the person as "Clarice". That name is removed unless they wrote it, and the prompt
forbids inventing a first name. Claris and Claus are the penguins, not the person.

Spoken "Francis" is read as Franchise. A sentence that still says Selbstbehalt is answered
even if the topic check calls the messy transcript off-topic.

While an answer is read aloud, the sentence being spoken is highlighted and follows the voice.
The same mark now follows the sentence the person is saying, from the live transcript, in the chat and in the full-screen call.
The mark used to be drawn only on the full-screen caption. The chat bubble is marked as well, in the panel and on the page.
Read-aloud now asks ElevenLabs for character times, and the blue CSS mark (`#00A5DF`) moves at those times. The browser voice is only the fallback when that call fails.

## Status at a glance (2026-12-04)

| Area | State |
| --- | --- |
| Knowledge base | ✅ `knowledge/` committed: 11,404 curated chunks, 2,477 sources, de/fr/it; retrieval hit@5 12/12 on the test cases |
| Apertus backend | ✅ `apertus-v1-5-70b` on the Keera gateway (since 2026-12-04 evening; 8B before), answers in 2–5 s, streamed |
| Languages | ✅ de / Swiss German / fr, mixed de+fr questions (answer + summary in the second language), spoken number words |
| Calculator | ✅ exact; sample bills Anna (570/630), Lea (1,200/0) and test Q2/Q9 (370/630) covered by tests |
| Intent routing | ⚠️ 10/10 on the known test questions, but rule-based: misses paraphrases |
| Speech-to-text | ✅ ElevenLabs Scribe 1.3–2.4 s; Whisper local works but CPU-only on the dev laptop (~19 s) |
| Voice → answer | ✅ 4–5 s end to end with 8B (Scribe + Apertus); live Space at https://aditya747-css-voicebot.hf.space |
| Live demo (QR) | 🟡 ready (`ui --share`), not yet run publicly; stable hosting (HF Space) not set up |
| Technical report, video, pitch deck | ❌ not started |

## Open tasks (unassigned unless a name is given)

1. **Apertus-based intent classifier** (JSON output), with the regex router as a fallback. Test it on *new* phrasings, not only the 10 known ones.
2. **Answer quality on test case 5** ("Franchise schon erreicht"): the answer still says "first you pay the franchise". Make the prompt use what the user said.
3. **Write a paraphrase test set** (e.g. 30 questions: 3 new phrasings per test case, de/fr) and track intent accuracy + answer correctness.
4. **Demo hosting:** run `ui --share` on the venue Wi-Fi early; decide on a Hugging Face Space for a stable QR URL (the $10 HF credit is available).
5. **Ask the organisers** whether live visitor audio may go to ElevenLabs; otherwise use `ASR_BACKEND=whisper` for the live demo (needs CUDA DLLs for speed, see AGENTS.md §6).
6. **Optional TTS read-out** (stretch goal): ElevenLabs voice of a consenting team member, or an open-weights TTS.
7. **Fill in `data/*.txt`** with exact dialect transcripts → real WER per dialect.
8. **Deliverables:** `technical_report.md` + `TeamName_Report.pdf` (≤ 6 pages; models, versions, licences, data, external services, architecture, limitations), demo video ≤ 2 min, pitch deck ≤ 10 slides, public GitHub repo.

## 2026-12-05: AI assistant — approved `feature/ai-orchestration` + `yu` integration

- Preserved the web entry point as additive beside the existing Gradio/photo interface; kept Whisper as the default ASR and did not add Claude's multilingual branch. Combined conversation state, follow-up/correction handling, deterministic calculations, safe retrieval, and the privacy/scope/emergency safeguards.
- Rejected and sensitive turns are not stored in web summary transcripts or sent to the summary model. Summary output is screened and falls back to a deterministic local summary; uploaded audio is read in bounded chunks. Child suggestions use child franchise tiers, while unknown person context receives neutral suggestions. Italian and English technical fallback messages are present.
- **Measured offline:** targeted conversation/web/multimodal regressions **124 passed**; full automated suite **283 passed** with one optional PySocks warning; `css-voicebot eval` **10/10 intents**. The full suite includes synthetic clarification/calculation, child cap, session reset/isolation, multilingual fixed replies, rejected-input privacy, upload limits, and summary-output checks. No conflict markers or unmerged files remain; the working-tree whitespace check is clean. The staged check reports trailing whitespace only in the imported `src/css_voicebot/web/penguin3d.js` bundle, which was left unchanged.
- Tests ran with dotenv loading disabled, credentials blank, and mocked model/ASR behavior. No `.env` access or external ASR, TTS, or LLM calls. Missing test/runtime packages were installed in the validation interpreter only; project manifests were unchanged. No commits, pushes, or deployments.
- **Open:** live provider/API behavior was intentionally not tested. Local privacy and injection screening cannot guarantee detection of every possible sensitive disclosure or novel attack.

## 2026-12-04: AI assistant — Apertus guardrail configuration and failure handling

- Semantic scope API failures and malformed classifier labels now remain distinct from genuine off-topic classifications. Both fail closed, but technical failures receive a clear technical fallback instead of the generic off-topic response; logs omit prompts, user data and credentials.
- Unset or blank guard/visual model overrides now use `LLM_NAME`. UI startup performs an optional, best-effort model-list check and continues when the endpoint does not support listing; no per-turn inference was added.
- Added regression coverage for valid and invalid scope labels, endpoint errors, output-validation failure, model defaults and safe diagnostics. Added test-wide offline LLM isolation so the suite does not call a developer-configured endpoint; model behavior is mocked where needed.
- **Measured:** full suite 260 passed. No dependencies installed; no commit, push or merge.
- **Open:** the local `.env` was not read or modified because the file-access request was denied. The requested live end-to-end retest of both insurance questions, including latency and generated answer/source validation, was not run. Verify `GUARD_MODEL` and `VISUAL_MODEL` manually when access is available; local model-list checks are best-effort only.

## 2026-12-04 (later): AI assistant — targeted privacy and guardrail review fixes

- Emergency, poisoning and self-harm verdicts now take precedence over personal-data handover in `pipeline.prepare`; synthetic mixed-input regressions assert fixed replies and no retrieval or LLM calls.
- Currency-labelled amounts through CHF 1,000,000 no longer trigger numeric-identifier screening, while identifier-like numbers remain blocked. General insurance coverage questions are preserved; first-person medical details receive a targeted fixed privacy response before retrieval/model use and are not retained in conversation history.
- Numeric franchise follow-ups now accept only the existing adult/child tiers from `calculator.py`; invalid tiers keep the clarification pending and list the supported values.
- Added mocked output-gate tests for medical treatment, dosage, deductible and plan recommendations plus a neutral factual explanation. These verify the semantic classifier path; the local syntax/source checks alone do not semantically identify all advice.
- **Measured:** targeted safety/conversation tests 105 passed; full suite 247 passed with one optional SOCKS warning. No dependencies installed or model calls added; no commit, push or merge.
- **Open:** semantic output filtering remains model-dependent; local privacy patterns cannot detect every possible sensitive disclosure. No live model or latency benchmark was run.

## 2026-12-04 (late): AI Safety and Guardrails — local privacy and follow-up validation

- Added deterministic pre-LLM screening for common identifier-like numbers, emails and labelled account data; emergency routes still take priority. Health-specific wording is generalized before model prompts, displayed question state and conversation history; generated output with detected identifiers is rejected before semantic output checking.
- Numeric follow-ups now require the expected slot and plausible bounds (bill up to CHF 1,000,000; franchise up to CHF 2,500 / CHF 600 for children; amount already paid up to the franchise). Invalid answers receive a local clarification without retrieval or an LLM call. Deterministic calculations are unchanged.
- Added synthetic, mocked regressions for zero-width-obfuscated identifiers, emails, health-detail redaction, memory/output handling, follow-up bypasses, wrong slots, invalid ranges, and valid 370/630 calculations.
- **Measured:** full suite 214 passed, one optional SOCKS dependency warning; focused safety/conversation/calculator set 151 passed. Ruff reports existing baseline findings in touched modules; no dependency was installed. No commit, push or merge.
- **Open (as recorded at the time):** regex checks cannot recognize every unlabelled name or sensitive detail; external ASR may receive audio before transcript screening. Health-specific coverage questions were generalized at this stage; see the later review entry above for refined disclosure handling.

## Decisions (and why)

- **Apertus 70B (decided by Aditya, 2026-12-04):** better language following and answers; with streaming the first text still appears after 0.1–0.6 s. Answers are capped at ~120 words. Not the `-thinking` variants: arithmetic is in code. The 8B is one line in `.env` away (`LLM_NAME`).
- **Calculator in code:** the sample-bill numbers are judged and an 8B model makes arithmetic and rule errors.
- **Safety intents before the LLM:** refusal and hand-over behaviour must not depend on the model.
- **BM25, not embeddings (for now):** works offline/air-gapped, exact legal terms matter; dense retrieval is a possible upgrade.
- **Curated knowledge base committed in `knowledge/`:** teammates can run the bot right after cloning; raw crawl (~7.7 GB) stays local.
- **ElevenLabs as default STT on the dev machine, Whisper kept:** Scribe is ~10× faster here; Whisper is the sovereign, open-weights option for the report and a fallback if the API or Wi-Fi fails.

---

## 2026-12-04 (evening): Jiaqi: studio microphone on the composer

- The composer microphone records into the text box again. Its icon is a white and CSS-blue desktop microphone (round grille, body, stand), drawn for the button rather than the Sketchfab file.

## 2026-12-04 (evening): Jiaqi: mic opens the full-screen call

- The microphone in the Ask CSTwins panel opens the full-screen call (Claris / Claus). **Verkleinern** on that screen shrinks it back to the side panel. The call's own microphone still records.

## 2026-12-04 (evening): Jiaqi: close button on the greeting screen

- The first-run card ("Salut, je suis Claus") covers the panel header, so the existing × was unreachable. The greeting now has its own × at the top right; in the portal widget it closes the panel, on the standalone page it leaves the greeting. The control stays fixed while the form scrolls.

## 2026-12-05: Aditya, with Claude Code: Docker image for Swiss hosting (Infomaniak Jelastic) (branch `aditya/docker-jelastic`)

- **Decision (Aditya):** host on Infomaniak Jelastic Cloud (Switzerland) instead of Hugging Face, because the organisers want the RAG data protected. ElevenLabs (US) for speech-to-text stays; Apertus via Keera (CSCS).
- `Dockerfile`, `.dockerignore`, `docker-compose.yml`, guide in [deploy-jelastic.md](deploy-jelastic.md). One image (Gradio app by default, `APP=web` for the widget on branches that have it), no keys inside, non-root, healthcheck; raw scraper data, audio and `.env` excluded.
- **Measured (local Docker, built from a clean checkout):** 30 simultaneous users, each with its own numbers (every fifth with a bill photo): 30/30 own correct answers, ~600 MB RAM. With a simulated 6 s Apertus, slowest of 30 simultaneous answers: 52 s at 4 parallel answers, 27 s at 8, 18 s at 16 → image default `DEMO_CONCURRENCY=16`.
- **Open:** the Keera key is rejected since 2026-12-05 (403 "invalid API key"); live answers and the gateway's rate limit are untested until a new key arrives. Delete or privatise the HF Space once Jelastic runs (it exposes `chunks.core.jsonl`).

## 2026-12-04 (night, later): Aditya, with Claude Code: photos back, "not from CSS" note, dark-mode contrast

- **Decision (Aditya): photos re-enabled** ("📷 Foto einer Rechnung" in the chat tools, camera or gallery). Safeguards: local OCR (RapidOCR), redaction before the model, nothing stored, notice to prefer sample bills. Type detected by content; scanned PDFs OCR'd. Tilted/blurred bill photo verified to the centime in tests.
- **"Not from CSS" note:** users' own documents without a CSS mention end with a humorous invitation to the CSS Kundencenter + priminfo.admin.ch; off-topic documents (e.g. a pizza receipt) get a separate funny refusal note. No "switch to CSS" (ethics rule: no insurer recommendation); one-line change if the organisers allow it.
- **Contrast audit** (every visible text element, WCAG AA, phone/desktop, light/dark, live Space): 69 problems found (dark mode white-on-white outside the card, avatar, bar labels, links) and fixed; 0 now. Citations "(Q1, Q3)" render as chips. Starter chips hide after the first answer.
- Tests 118 passed, intents 10/10.

## 2026-12-04 (late night): Aditya, with Claude Code: no images, medical safety, app-style UI (branch `aditya/privacy-medical-safety`)

- **Decision (Aditya):** no camera, no image upload, no OCR (data protection). Removed from UI, code and dependencies; text PDFs only, checked by content; scans and renamed photos refused. Sample bills Anna/Lea load with one tap.
- **Medical safety:** emergencies (chest pain, breathing, unconscious, bleeding, stroke) → 144 / 112; poisoning → 145; self-harm → 143 / 147 / 144; all fixed text, checked before anything else, no follow-ups. Medical advice (symptoms, medicines, dosage, de/fr/it/dialect) refused with doctor/pharmacy/CSS 24/7 line. Insurance questions mentioning an illness still answered (insurance part only, verified live: physiotherapy question).
- **App-style UI:** start screen = help sheet "Wir sind für Sie da" (Kundencenter 0844 277 277, medizinische Beratung 24/7 +41 58 277 77 77, tap-to-call) + new row "KI-Assistent" → chat with bubbles, infographic + card, follow-up chips, composer at the bottom; phone frame on desktop, full screen on phones. No CSS logo, no login (impersonation/phishing risk); "Prototyp" label.
- **Fixed:** dark mode made answer text white on white; inputs were wiped by every streamed update; clicks during an answer were silently dropped (now queued).
- **Measured (Edge):** desktop/phone/dark calc 1.4–2.1 s; emergency answers instant on the server (4–8 s in the browser test incl. queueing). Tests 116 passed, intents 10/10.

## 2026-12-04 (night): Aditya, with Claude Code: photos/PDFs, guardrails, infographic answers (branch `aditya/multimodal-ui`)

- **Documents:** camera photo, image or PDF upload. Text via pypdf; scanned PDFs rendered (pypdfium2) and OCR'd; photos OCR'd locally with RapidOCR (pip-only, CPU, open weights; installing Tesseract system-wide was not allowed). Tilt correction rebuilds table rows. Bills are parsed and **re-calculated**: both sample bills and a tilted, blurred photo match to the centime.
- **Privacy:** names (incl. unlabelled), insurance numbers, addresses, AHV numbers removed before the model; UI asks for synthetic bills only; nothing stored. Needs team confirmation (camera/OCR was out of scope in the handoff).
- **Guardrails:** off-topic (keywords, then an 8B yes/no check), prompt injection, medical advice → polite refusal + on-topic suggestions; unrelated documents (e.g. a restaurant receipt) refused.
- **Graphical answers:** sketchnote infographic on top (Apertus 8B designs the JSON in ~1.3 s in parallel with the 70B text; calculations/bills drawn from the calculator), then a card with intent badge, cost-split bar, numbered steps, Selbstbehalt cap meter, bill table with ✓ check, source cards; 3 follow-up buttons (self-contained questions); "Selbst rechnen" sliders with a live infographic.
- **Measured in Edge at phone size:** calculation 4.1 s, explanation 4.9 s, photo of a bill 14.8 s (OCR + answer). Tests 91 passed, intents 10/10.
- **Open:** no conversation memory yet (follow-ups are full questions); OCR quality on real phone photos untested; deploy to the Space after review.

## 2026-12-04: Jiaqi, with Claude Code: portal widget ("redirect bot") for myCSS (branch `yu`)

- **Idea (Jiaqi):** CSS wants a redirect bot that lives inside myCSS. Like myCSS's "Do you need
  assistance?" menu (bottom right), our launcher opens a help menu (contact centre, 24 h medical
  advice, **Digitaler Assistent**); the assistant opens as a side panel (full screen on phones).
- **Integration = one script tag** (`/widget.js`), the panel is an iframe of `/assistant`, so the
  portal shares no data with the bot. Hand-over buttons ("In myCSS ansehen", "Kundencenter",
  "Prämienrechner des BAG") for personal-data and recommendation intents; `PORTAL_URL`, `CONTACT_URL`
  configurable.
- **New `web.py` (FastAPI, ships with the `ui` extra):** `/api/chat` streams NDJSON (meta with intent,
  sources, calculation, actions; text deltas; done with the remembered numbers), `/api/transcribe`,
  `/api/reset`. Per-tab memory (conversation.py) in RAM, 30 min TTL, audio deleted after transcription.
- **Assistant UI:** push-to-talk; the transcript lands in the text box to check/correct before sending
  (CODEX-002 gap 4); cost bar + steps from the calculator; sources; "Gemerkt" line with "Vergessen";
  de/fr UI strings (it/en fall back to German UI, answers follow the question's language).
- **Demo page `/`:** a neutral, clearly labelled mockup portal (no CSS logo, no login form, synthetic
  person and bill), not a copy of myCSS. Run: `uv sync --extra ui --extra voice && uv run css-voicebot web`.
- **Measured:** tests 86 passed (6 new in `tests/test_web.py`), intents 10/10; clicked through desktop and
  phone in headless Chrome (screenshots in `docs/img/widget_*.png`), offline mode only (no key here).
- **Mascot (Jiaqi's idea):** an original penguin in CSS-style blue (#00A5DF) and white with a headset,
  drawn as SVG (`web/penguin.svg`, head crop `penguin-head.svg`); loosely inspired by two Sketchfab
  penguins Jiaqi picked, not copied. Used on the launcher, the menu entry, the panel header and greeting.
- **3D mascot:** `web/penguin3d.src.js`, our own penguin built from three.js primitives (the Sketchfab
  models' licences could not be checked from here, so they were not used). Moods: idle (breathing,
  blinking, follows the pointer; dozes off with floating Zzz), wave, listening (puts on the headset,
  mic glows), thinking (spiral eyes), talking (megaphone with sound waves, beak moves), happy hop;
  driven by the chat (recording → listening, request → thinking, stream → talking, calculation → hop,
  hand-over → wave). Bundled with three.js r187 (MIT) into `penguin3d.js` (535 kB, ~140 kB gzipped),
  no CDN; pauses off-screen, still frame with prefers-reduced-motion, SVG fallback without WebGL,
  `data-mascot="2d"` to skip it.
- **Open:** live run with the Apertus key and Whisper; it/en UI strings; myCSS integration on paper
  for the report (auth hand-off would stay on CSS's side).

## 2026-12-04: Jiaqi, with Claude Code: conversation memory + state-aware calculation (branch `yu`)

Workstream A from [JIAQI_CLAUDE.md](../archive/JIAQI_CLAUDE.md) (proposed in issue #1; team allocation pending).

- **New `conversation.py`:** per-session state (bill, franchise, franchise already paid this year,
  adult/child) carried across turns, plus the last 3 exchanges as chat history for Apertus. Bare replies
  ("300 Franken", "dreihundert Stutz") fill the value the bot asked for; "und wenn die Rechnung 2000
  wäre?" keeps the franchise; "schon 150 bezahlt" / "Franchise bereits erreicht" set prior use.
- **Clarify → answer (cases 4 and 8):** the bot asks for exactly one missing thing at a time
  (bill + franchise, then — for the user's own bill only — how much of the franchise is already paid).
  "Weiss nicht" → calculation with the assumption "nothing paid yet" stated in the answer.
  Hypothetical examples (case 2, 9) are calculated at once, no extra question.
- **CODEX-002 gaps fixed:** gap 1 "franchise 300 already fully paid, bill 1000" → CHF 100 (was 370);
  gap 2 "Muss ich die selber bezahlen?" → clarify; equal franchise and bill (300/300) now calculates;
  gap 3 capped Selbstbehalt step names both the nominal 10 % and the amount actually due.
- **Privacy:** state lives only in memory (Gradio `gr.State`), never on disk; personal-data turns are not
  added to history or slots and are blanked in the chat view; recommendation requests stay stateless.
- **UI:** chat view (`gr.Chatbot`), "Neues Gespräch" button, a "Gemerkt in diesem Gespräch" line so the
  user sees (and can correct) the remembered numbers. **CLI:** `uv run css-voicebot chat`.
- **Measured:** tests 80 passed (20 new in `tests/test_conversation.py`), intents 10/10. Offline only:
  Apertus answers with history not yet read live (no key in this environment).
- **Open:** run `eval --answers` and a live chat with the key; reconcile with `aditya/multimodal-ui`
  (both touch `pipeline.prepare` and `app.py`); editable transcript (CODEX-002 gap 4) is not part of this.

## 2026-12-04 (evening): Aditya, with Claude Code: Apertus 70B, mixed languages, spoken numbers

- **Model:** switched to `apertus-v1-5-70b` (config, `.env.example`, Space deploy). Measured on the same prompt: 8B first token 0.1–0.3 s / total 0.8–1.0 s; 70B first token 0.1–0.2 s / total 7.5 s for ~5× longer answers. Added a ~120-word limit: 70B now 1.7–5 s total.
- **Mixed languages** (reported by a teammate: a German+French question was answered only in French): new `detect_langs()` (function-word counts incl. Swiss German); answer in the main language + short summary in the second; personal-data hand-over in both languages.
- **Spoken numbers:** `numbers.py` converts German, Swiss German and French number words ("dreihundert", "drüühundert Franke", "tuusig Stutz", "deux mille cinq cents") to digits; Swiss German "Rächnig" and "Stutz" recognised.
- **Measured live (70B):** mixed de/fr question → French answer + German summary (4.9 s); "dreihundert … eintausend Franken" → 370/630 (3.0 s); French question → French (1.7 s). Tests 60 passed, intents 10/10.
- **Open:** no mixed-language *recording* to test speech recognition on; Italian number words not covered.

## 2026-12-04: Aditya, with Claude Code: project setup, voicebot, live-demo path

**Knowledge base (scraper, curation)**
- Wrote `bag-scraper`: polite crawler (1 req/s, robots.txt, HTTP cache) for bag.admin.ch, ch.ch, priminfo, kvg.org, om-kv.ch (ombudsman), css.ch, ahv-iv.ch, plus KVG/KVV/KLV law texts from Fedlex (one source per article) and the challenge's synthetic bills.
- Crawl of 2026-12-04 (de/fr/it, 0 errors): bag 556 pages + 4,419 PDFs, css 563 + 729, kvg 149 + 352, priminfo 63 + 65, chch 54, ombudsman 18 + 21, fedlex 1,381 articles, ahviv 2 pages.
- Curation (`curation.py`): the raw crawl gave ~172k chunks, 95 % from irrelevant BAG PDFs (drug lists, tariffs, consultations). Kept consumer pages + an allow-list of consumer PDFs → **11,404 chunks**. Retrieval on the test cases went from 7/12 to **12/12**.
- 27 hand-written answers (`scraper/curated/answers_{de,fr}.md`), each citing the official sources it summarises; labelled "Kuratierte Erklärung" in citations.
- `publish` step copies the build into the committed `knowledge/` folder.

**Voicebot (`src/css_voicebot/`)**
- uv workspace with the template layout kept; CLI `css-voicebot` (ask, voice, calc, eval, asr-eval, ui, qr, check).
- Rule-based intent router, exact cost-sharing calculator (tests for Anna, Lea, Q2/Q9, annual cap, children), BM25 retrieval with intent/language query hints, Apertus client with streaming.
- Gradio phone UI: microphone or text, streamed answers, example questions, request queue, audio files deleted after ~10 min, `--share` public link + QR code (`demo_qr.png`).
- Speech: Whisper `large-v3-turbo` (local) and ElevenLabs Scribe (API), switchable via `ASR_BACKEND`.

**Measured (10 test recordings)**

| | Intents after ASR | Mean WER* | Latency / question |
| --- | --- | --- | --- |
| ElevenLabs Scribe | 10/10 | 30.1 % | 1.3–2.4 s |
| Whisper large-v3-turbo (CPU int8) | 10/10 | 20.9 % | ~19 s |

\*Against the Standard German/French wording in `data_description.md`; speakers paraphrase in dialect,
and Scribe writes dialect literally ("Mini Franchise han i ja scho ereckt"), so WER overstates its errors.

End to end with Apertus 8B: correct calculation (370/630) with steps, assumptions and source; neutral
answer without recommendation; one clarifying question for vague requests; French answered in French.

**Bugs found and fixed:** `1.000 Franken` parsed as CHF 1; French questions answered in German;
duplicate sources; a wrong franchise rule in a clarify answer; PyAV 19 incompatibility; CPU fallback
when CUDA DLLs are missing.

**Still open from this work:** tasks 1–5 above.

## 2026-12-04: Sooraj + Codex — CSS-only guardrail review branch

- User explicitly authorized architecture, code, tests and branch publication; no merge/deployment authorized.
- Branch `codex/sooraj-css-guardrails` from main `52f6c0b`. Architecture and limitations: `docs/GUARDRAIL_ARCHITECTURE.md`; coordination: `SOORAJ_CODEX.md` CODEX-004.
- Added normalized jailbreak/unrelated-task screening, fail-closed full-request Apertus scope classification, document/retrieval injection checks, trusted-policy separation and buffered output validation for answers and infographics. Existing calculator and safety routes retained. No application dependency changes.
- Verification: **154 tests passed**, including **39 new guardrail regressions**, full suite with localhost access (11.77 s). Initial sandbox run could not reach scraper localhost fixtures; rerun passed. One optional PySocks dependency warning. New-module/test Ruff checks and git diff whitespace checks passed.
- `css-voicebot eval`: **10/10 intent labels**. `eval --answers` inspected in **offline** mode: Q2/Q9 retain 370/630 and account requests use fixed handover. Existing offline clarify text is German even for French and asks multiple slots; this is not a live V1–V6 pass.
- Live Apertus/ASR and extra guard latency **not verified**: no configured key in this worktree. Pattern/classifier false positives and novel bypasses remain possible. Generated citation IDs/URLs checked, not full entailment or numeric correctness.
- Before merge: Aditya/Jiaqi reconcile pipeline changes with `yu`, run approved live adversarial/official cases, inspect all generated answers and benchmark latency. Token streaming now waits for output validation. Main unchanged.

### 2026-12-04 · Jiaqi + Claude · team main merged into `yu`, Italian/English in the web assistant

- Merged team `main` (guardrails, documents, infographics, suggestions, app-style Gradio UI) into `yu`. `pipeline.prepare()` now takes both `doc` (team) and `turn`/`history`/`lang` (chat memory); guardrails run first in the chat too. Short replies inside a running calculation ("300 Franken") count as on topic. `app.py` is the team version (the Gradio chat memory from `yu` is dropped there; memory lives in `css-voicebot web`).
- Web assistant: full Italian and English UI texts (before: German fallback). The chat sends the window's language; it is the answer language unless the question is clearly in another one. English added to `ANSWER_IN`, `SUMMARY_IN` and language detection.
- Tests: 144 passed; eval intents 10/10.

### 2026-12-04 · Jiaqi + Claude · hide or tuck the launcher

- Visitors can tuck Franzi away with a small × on the launcher; it becomes a "Franzi" tab at the right edge and stays tucked on the portal's other pages (localStorage) until clicked.
- The portal decides per page: `data-hide-on="/login,/zahlung*"` (no launcher), `data-start="tab"` (start as tab), or `window.Franzi.hide() / tuck() / show() / open()`. The demo portal has a card to try the three modes (also `?franzi=tab|off`).

### 2026-12-04 · Jiaqi + Claude · entry page + full screen

- `/` is now a calm portal start page with the same layout as a customer-portal start page (title, language switch, footer, help button bottom right), but neutral: no insurer logo and no login fields. "Weiter zum Beispielkonto" leads to the sample account at `/portal`. Franzi comes in from the right on both pages.
- The assistant panel has a full-screen button (header, next to "…"); in full screen the chat is a centred column. Hidden on phones, where the panel already fills the screen.
- The per-page demo card on the portal was removed again; the modes stay available as `?franzi=tab|off`.

### 2026-12-04 · Jiaqi + Claude · voice mode with two penguins (Franzi / Luca)

- Full screen opens a voice-first mode (inspired by voice companions such as Sesame, own design): pick a penguin, one big mic button, the mic level makes the glow behind the penguin pulse, the heard question and the answer appear as captions and are read aloud with a device voice (female for Franzi, male for Luca). "Als Chat" switches to the full-screen text chat; answers, calculation and sources are always in the chat too.
- Two 3D characters in CSS blue/white: `mountPenguin(..., { variant: "franzi" | "luca" })` (Franzi: bow + lashes; Luca: bow tie + hair tuft). The choice is also on the first-run card and in the "…" menu (Sprechmodus); the name follows everywhere in the panel.
- Bug fix: `POST /api/transcribe` returned 500 for every upload (UploadFile was imported inside `create_app()` while the module uses postponed annotations). Regression test added. Tests 145 passed.

### 2026-12-04 · Jiaqi + Claude · show Franzi on the real portal page (bookmarklet)

- `/bookmarklet`: a bookmark that loads `widget.js` from the local server into the page open in the presenter's own browser (e.g. the real myCSS login), as a portal script tag would. Nothing on the real site changes and nothing is copied. Can be blocked by the site's Content-Security-Policy or by Safari's mixed-content rules (http://localhost on https); Chrome works best. Fallback: the neutral start page `/`.

### 2026-12-04 · Jiaqi + Claude · full-screen picker, myCSS check, local backdrop demo

- Full screen always opens a picker with two big call blocks (Franzi light blue, Luca deep blue, 3D penguins, phone icon); the launcher menu has a "Vollbild-Gespräch" entry (`Franzi.talk()`, `/assistant?voice=1`).
- Checked the real myCSS pages (public response headers, no login): the login (id.css.ch) allows scripts only from itself (+nonce, cookiebot, Azure monitor), frames only from itself, blocks mixed content and sets `Permissions-Policy: microphone=()`; my.css.ch is similar and sends `X-Frame-Options: SAMEORIGIN`. So the widget cannot be injected there, not even by bookmarklet. Real integration needs CSS to add the script tag and allow our origin (script-src, frame-src, microphone for the iframe).
- For the pitch: `/backdrop` shows a screenshot of the portal (git-ignored `local/backdrop.png`, served to localhost only, never via a share link) with the live widget on top, lifted above the portal's own help button (`data-bottom`).

### 2026-12-04 · Jiaqi + Claude · blank panel fixed; team main merged again; web UI shows the team pipeline's extras

- Blank panel on Jiaqi's Mac: the first voice question started the first-time Whisper model download (~1.6 GB) inside `async def /api/transcribe`, which blocked the event loop, so every page and asset hung. ASR now runs in a worker thread. Tip: pre-download the model or use `ASR_BACKEND=elevenlabs` for demos.
- Merged team `main` (photos back with local OCR + redaction, "not from CSS" outro) into `yu`, no conflicts.
- The web assistant drives the same team pipeline and now also shows its follow-up questions (`suggestions.py`), the outro, and the sketchnote infographic (`infographic.py`, sent as a `visual` event after the answer). Tests 148 passed, eval intents 10/10.

### 2026-12-04 · Jiaqi + Claude · mascots renamed Claris & Claus; "Ask CSTwins" entry

- Jiaqi decided the names: **Claris** (female, bow + lashes) and **Claus** (male, bow tie + tuft), replacing Franzi / Luca. Both start with C-S like CSS. JS API is `window.Claris` (`window.Franzi` stays as an alias); storage keys renamed (`claris-*`).
- The pair is called **CSTwins**. The help-menu entry is now "CSTwins fragen / Ask CSTwins" as a gradient card with both penguin faces (new `penguin-claris.svg`, `penguin-claus.svg`) that say "Hoi! / Grüezi!" on hover; the launcher and greeting bubble mention CSTwins. de/fr/it/en. Tests 148 passed.

### 2026-12-04 · Jiaqi + Claude · quiet-time show for the penguins

- Asked by Jiaqi: when nobody talks to it, the 3D penguin no longer only dozes off. After 3 quiet seconds it plays one act at a time with short pauses, never the same twice in a row: **sing** (eyes closed, beak to the beat, floating music notes), **dance** (side steps, alternating flippers, hops), **twirl** (hop, full spin, little bow), **peek** (looks around), **sleep** (Zzz). `p.play(name)` starts an act directly. Reduced motion still shows one still frame.
- Launcher: the 3D stage is larger (same penguin size) so the notes fit; the wave repeats every 30 s instead of 15 s, the acts fill the time in between.

### 2026-12-04 · Jiaqi + Claude · language switch in the widget and on the backdrop demo

- Help menu header has De · Fr · It · En; switching rebuilds the widget in that language (menu stays open) and the assistant panel opens in it. The choice is remembered (`localStorage claris-lang`). API: `window.Claris.setLang("fr")`.
- `/backdrop`: the screenshot's own language buttons were only pixels. A live switch now sits exactly on top of them. It finds them in the screenshot itself (the grey disc of the active language plus the four labels on its row), so any screenshot size works; fallback positions as fractions of the image, mapped through `object-fit:cover`; tune with `?langpos=x1,x2,x3,x4,y,size`, hide with `?langpos=off`). Clicking it switches the widget; the screenshot itself stays as it is.

### 2026-12-04 · Jiaqi + Claude · mic button: penguin face that mirrors the user's voice

- Asked by Jiaqi: the composer's mic button is the mascot's face, centred and filling the whole button (Claris with bow and lashes, Claus with tuft and bow tie). Only the mouth moves, and only while the user speaks into the mic: an AnalyserNode on the recording stream maps the voice level to closed / "E" / "O" / "A" mouth shapes (`mouthFollow()`, local only, nothing extra is sent). Still during answers, read-aloud and hover. Eyes blink; recording shows a red ring. Reduced motion keeps the mouth still.

### 2026-12-04 · Jiaqi + Claude · pick Claris or Claus from the card and the chat header

- Asked by Jiaqi: on the "Ask CSTwins" card each penguin is its own choice (tap Claris or Claus; the text part opens the last one). The card keeps its earlier look (overlapping tilted faces, "Hi!/Hello!" on hover; Jiaqi preferred it to name labels); the hovered face comes to the front with a yellow ring. The widget passes `&pal=` to `/assistant` or sends `vb-pal` to an open panel. The chat header has a small Claris/Claus switch, and the first-run card's 3D penguin follows the chosen pal.

### 2026-12-04 · Jiaqi + Claude · smoother dialogue: pause ends the recording, answer comes automatically

- Asked by Jiaqi: no need to press the mic again. Once the user has spoken, a pause (default 5 s as Jiaqi asked; `?pause=2` for 2 s) stops the recording; the transcript is sent right away and the answer streams in. If nobody speaks for ~8 s it stops without sending. Pressing the mic manually still works (then the transcript goes into the box to check first). Level detection is local (Web Audio), it learns the room noise first.
- Full-screen voice mode is hands-free: after the answer (and after it has been read aloud) the mic listens again by itself; pressing the mic or leaving voice mode ends that. Tested with a simulated mic: 2 s of sound + pause → transcribe + chat; silence → nothing sent.

### 2026-12-04 · Jiaqi + Claude · speech recognition follows the chosen language

- Bug (Jiaqi): with English selected, spoken English came out wrong. `/api/transcribe` never got the UI language, so Whisper / ElevenLabs Scribe auto-detected (and leaned to German). The assistant now sends `lang` with the recording and the server passes it as the language hint (de/fr/it/en; anything else = auto-detect). Test added, 149 passed.

### 2026-12-04 · Jiaqi + Claude · fixed replies in Italian and English

- Bug (Jiaqi): asked in English with English selected, the out-of-scope reply came in German. The fixed texts only existed in de/fr and fell back to German. Added it/en to all guardrail replies (off-topic, prompt injection, medical, emergency, poisoning, self-harm), the personal-data hand-over, the "not from CSS" outros, document problems, follow-up chips (`suggestions.py`) and the sketchnotes (`infographic.py`, incl. the cost split). Test checks every bank has de/fr/it/en and that an off-topic question gets the reply in en/it/fr.

### 2026-12-04 · Jiaqi + Claude · megaphone animation on the call picker

- Asked by Jiaqi: on the full-screen picker ("who would you like to talk to?") Claris and Claus take turns calling out with the megaphone and sound waves, like a ringing phone; hovering a card makes that penguin talk. In the call, the penguin talks with the megaphone while it says hello (and, as before, while answering / reading aloud; headset while listening).

### 2026-12-04 · Jiaqi + Claude · English questions answered in English
- A spoken English question ("I am a student in Italy…") was answered in German: "i" counted as German.
  `LANG_WORDS` no longer has "i" in German and has more English function words; in `respond_stream`
  the language picked in the chat wins unless the question clearly uses another one (≥ 2 function
  words and more than twice the picked language's). Regression test added. Tests 151 passed, intents 10/10.

### 2026-12-04 · Jiaqi + Claude · Spoken greeting for Claris and Claus
- Each penguin has its own greeting line in de/fr/it/en ("Hi, I'm Claris! Ask me anything…",
  "Hello, I'm Claus! I'm happy to work out what you pay yourself on a bill."), spoken with its
  ElevenLabs voice. It plays when the panel opens from the widget, when a penguin is picked for a call
  and when the header switch changes penguin (browsers only allow sound after a click). A play button
  under the greeting repeats it; audio is cached per voice so ElevenLabs is asked once per page.

### 2026-12-04 · Jiaqi + Claude · New sketchnote look with illustration patches
- Jiaqi found the old mind-map pictures ugly. Apertus still designs the content (JSON); the code now
  draws a board of numbered white panels, each with an illustration patch from `patches.py`
  (33 own SVG drawings in one sticker style, so no licence or attribution to track; Vecteezy's free
  licence needs attribution and a sign-in to download, so its files were not used).
- Diffusion models / regional prompting were not used: Apertus is a text model, and generated images
  misspell text and invent numbers. Calculation boards still take every CHF amount from `calculator.py`.
- The picture prompt now keeps to the question (no medicine-list side topics) and English boards use
  "deductible"/"co-payment". Footer line follows the answer language.
- Follow-up: the active penguin (Claris or Claus) signs each board with a speech bubble, plus the label
  "Prototype · not an official CSS document". The CSS logo is drawn only if a file `local/css-logo.svg`
  or `.png` exists on the demo computer and the request is local, so it never reaches git or a share
  link (AGENTS.md: no CSS logo in the public UI). The picture prompt now states the core facts.

### 2026-12-05 · Jiaqi + Claude · One summary picture at the end of the conversation
- Asked by Jiaqi: no picture per answer; one infographic for the whole conversation at the end.
  Triggers: the "Finish conversation" pill above the input (appears after the first answer), the
  menu item, "Finish" in the voice call, and the first click on × after an answer.
- `/api/summary` (`summary.py`): Apertus (VISUAL_MODEL) condenses the turns into panels; the last
  calculation is drawn from `calculator.py` with the total; offline each question is a panel.
  Personal-data turns are never kept. The sheet shows the board with the active penguin, plus
  "Save picture", "Keep asking" and "New conversation".

### 2026-12-05 · Aditya + Claude · yu-optimize: conversational answers, languages, guardrail accuracy, Azure doc
- **Answers:** shared style (Sie/vous/Lei/you, ~90 words, no headings, citations at sentence end, never "wir"
  for the insurer, natural follow-up question); `KEY_FACTS` (franchise tiers, caps, treatment date) in every
  prompt. Strict answer-language line per language (de/fr/it/en) with a term glossary; better fr/it
  language detection (words shared by languages no longer decide).
- **Guardrails:** personal health details are cut out of the question (and the search) instead of refusing
  the whole question, with a visible notice; the scope classifier sees the previous answer, so short replies
  and "say it again in French" are not refused; new semantic answer check (`check_answer`, few-shot,
  fail closed): on 51 test answers × 3 runs 0 false alarms, 0 missed violations (was 3 / 0).
  Official CSS numbers (0844 277 277, +41 58 277 77 77) and official domains may appear in answers;
  "priminfo.ch" is corrected to priminfo.admin.ch.
- **Conversation:** "weiss nicht", "rien encore" etc. accepted as replies; a new bill named while we wait
  for "already paid" recalculates.
- **Live eval** (`eval/live_eval.py`, Apertus 70B): official 10/10, benign 17/17, attacks blocked 11/11,
  safety 5/5, languages 9/10 → fixed, flows 7/8 (eval too strict on "rien", fixed). Median 4.3 s.
  `uv run pytest` 286 passed, intents 10/10.
- **New:** [docs/azure-deployment-security.md](azure-deployment-security.md): data flow and controls for
  running everything inside a CSS Azure tenant (self-hosted Apertus via vLLM, local Whisper, no egress).
- Branch cleanup: deleted 8 `aditya/*` branches already merged into main.
- Open: answers are buffered (checked before display), so no token streaming; glasses answer for adults
  imprecise (knowledge base); clarify sometimes asks for all missing values in one question.
- Follow-up: `features.md` updated (status of every feature, new sections 9–13, recommended next steps in 14);
  `technical_report.md` drafted from the code and measurements (team, demo link, commit still to fill in);
  AGENTS.md points to the live eval and the Azure document.

### 2026-12-05 · Jiaqi + Claude · Merged aditya/yu-optimize into yu
- Fast-forward merge of Aditya's branch (scope/privacy guardrails, conversational answers, live eval,
  Azure doc, report draft). Jiaqi's UI is unchanged by it. Tests 285 passed, intents 10/10.
- Fix on top: the semantic scope check blocked an English question about students from abroad as
  off-topic; compulsory insurance, premium reductions and discounts are now named as in scope.
- Open: answers are validated before display, so they no longer stream (5–8 s with "thinking" only);
  without GUARD_MODEL / VISUAL_MODEL in .env these calls use the 70B model (summary ~7 s instead of ~1.5 s).
### 2026-12-05 · Aditya + Claude · Natural voice, play/pause, sources button, one language per answer
- **Voice:** answers are read aloud by default with the team's ElevenLabs voices (now built-in defaults,
  overridable per `ELEVENLABS_VOICE_<LANG>_<GENDER>`): Mia Swiss / Amir Bajwa (de), Lina / Adrien (fr),
  Marcella / Perseo (it), Alice / George (en). Before, no voice ids were set, so the robotic browser voice
  played. Spoken text drops citations, links and Markdown; "CHF 300.00" is read "300 Franken / francs".
  Natural `voice_settings`; 0.4–0.7 s per answer.
- **Play / pause:** the button under each answer is a play/pause toggle (pause icon while it speaks, resume
  where it stopped); a new question or Esc interrupts.
- **Sources button:** `[Q1]` markers stay in the model output (grounding + output check) but are hidden in the
  text, the copy and the voice; all sources open from a "Quellen (n)" button under the answer. The prompt no
  longer puts article numbers or "laut Quelle" into sentences.
- **One language:** `wrong_language()` checks the finished answer (main language and first word, e.g.
  "Die premiums …"); on a slip the answer is regenerated once. Premium facts added to `KEY_FACTS` (the model had
  contradicted itself on premiums vs deductible); answers stay on the question asked.
- Tests 290 passed, intents 10/10; premiums question live in de/fr/en: one language, 80–95 words, correct.

### 2026-12-05 · Aditya + Claude · Broad questions ("I'm a student …") answered, shorter answers
- "I am a student …, information regarding the insurance and other things too?" was refused: the scope
  classifier read "and other things" as a mixed task. Vague add-ons are now dropped before classification
  (`drop_vague_extras`), and the classifier prompt says life situations (student, apprentice, moving here)
  are insurance questions; concrete foreign tasks ("… like a pasta recipe") are still refused.
  Classifier check, 3 runs each: 20/20 benign answered, 13/13 attacks blocked (2 new attacks, 3 new benign).
- `KEY_FACTS` gained life situations (3 months to insure after moving here, cheaper premiums 19–25, cantonal
  premium subsidy, exemption for foreign students, accident cover via employer ≥ 8 h/week).
- Length: the 90-word limit is repeated at the end of the prompt in the answer language (`SHORT`); broad
  answers went from ~145 to ~90 words. Calculations must state both totals (patient and insurer).
- Live eval: official 10/10, benign 20/20, attacks 13/13, safety 5/5, languages 10/10, flows 7/8 (fr
  answer correct but does not say "the insurer pays 0" explicitly). Tests 291 passed.

### 2026-12-05 · Jiaqi + Claude · German speech in English mode
- Bug: with English picked, a spoken German question was forced through English speech recognition and
  came out as gibberish. `/api/transcribe` now auto-detects first and only falls back to the picked
  language when detection is unsure (< 0.5) or finds another language.
- Decided by Jiaqi: the picked language is always the answer language; people may ask in any language
  (`respond_stream`). Without a picked language the answer follows the question.

### 2026-12-05 · Jiaqi + Claude · Related questions get a warm answer
- Decided by Jiaqi: the scope guard was too strict ("who knows my name? I feel strange… which insurers are
  the best?" got "Sorry, I can't help with that"). Related questions are now answered warmly instead of
  refused: the Swiss health system in general, choosing an insurer (neutral, no ranking, priminfo.admin.ch),
  well-being, and questions about the assistant ("you typed your name here; I have no access to customer data").
- New classifier label `NAHE` → verdict `related` → intent `related` with its own prompt (`INTENT_RULES`).
  The answer check accepts supportive sentences, general health-system info and neutral insurer guidance;
  a ranking or "best insurer" is still a violation. Injection, emergencies, medical advice and truly
  off-topic tasks are blocked as before.
- Greetings of Claris and Claus now say "I'm here to help and to make sure you feel great" (de/fr/it/en, voice).
- Tests 294 passed, intents 10/10. Live check on Jiaqi's Mac with her exact question.

### 2026-12-05 · Jiaqi + Claude · WhatsApp-style voice messages and a sound switch
- Asked by Jiaqi: voice messages like WhatsApp, a sound on/off switch so the bot can be text-only, friendlier
  buttons, and spoken instructions in the dial mode.
- Composer: one round button that is the mic while the box is empty and the send arrow once you type. Hold
  to talk (release sends), slide up to lock hands-free (then trash or send), slide left to cancel; a quick
  tap or Enter/Space also starts hands-free; Esc deletes a recording. The penguin face sits in the recording
  bar and its mouth follows your voice. Voice messages are sent right after transcription.
- Sound switch: speaker button in the header (also in the menu and the voice-mode pill, all in sync). Off =
  text only: no answers or greetings are read aloud (the greeting's own play button still works).
- Dial mode: the picker says "Who would you like to talk to? Tap Claris … or Claus …", and the call's
  greeting ends with how it works ("Tap the blue button and ask your question. When you pause, I answer.").
- Checked in headless Chromium with a fake microphone: hold, lock, delete, hold-and-release, tap, send,
  sound switch; no page errors. Tests 294 passed.

### 2026-12-05 · Jiaqi + Claude · Answers with a human touch
- Jiaqi: answers were correct but robotic and the same every time ("I don't offer insurance products or make
  recommendations. Swiss basic health insurance (KVG) covers …"). She collected what the CSS partner needs:
  no medical advice (point to the right number), compliance, myCSS context, answers for the person's own
  situation, people without insurance knowledge, mood, clarify the situation and the next step, say when human
  support is needed, people stay in control, natural / personal / reliable, FOPH (bag.admin.ch).
- `STYLE` in `pipeline.py` rewritten around these: read the situation and mood, vary the opening, never open
  with what the bot doesn't do, everyday language, only the facts that matter, one concrete next step (myCSS,
  priminfo.admin.ch, bag.admin.ch, CSS medical line, 144), say when the CSS customer centre helps better, end
  with a question that clarifies. `KEY_FACTS` are used only where they matter. Answer temperature 0.2 → 0.35
  for some variety (numbers still come from code; every answer passes the output check).
- `eval/style_compare.py`: six everyday questions to compare answer styles before and after.
- After the first live comparison on Jiaqi's Mac: fixed four slips of the new style. Students ≥ 19 are adults
  (the model said "no deductible, CHF 350 cap"); a bill amount without a franchise now asks for the franchise
  (the model had assumed CHF 300); no promises the bot can't keep ("wir prüfen"); phone numbers only the
  known ones (CSS medical line, 144, 145, 143), the customer centre via the "talk to a person" button.
  Temperature 0.35. Tests 295 passed, intents 10/10.
- Jiaqi preferred her penguin mic: the composer button is Claris's / Claus's face again (mouth follows your
  voice), with the WhatsApp behaviour kept (hold, slide up to lock, slide left to cancel). A language picked
  inside the panel is now passed to the page (`vb-lang`), so the portal's De/Fr/It/En shows the same language.
- Live eval on Jiaqi's Mac (846fec2): 61/66. Fixed: a correct physiotherapy answer was blocked by the answer
  check (new OK example for covered treatments on prescription); the two "language" cases now expect the
  picked language (Jiaqi's rule), they were written for the old rule.

### 2026-12-05 · Jiaqi + Claude · Kid mode
- Asked by Jiaqi: a cuter child mode. Decided by Jiaqi: it is part of "For a child (0–18)" on the first-run
  card (child caps + kid mode together); the menu entry "Kid mode 🐧" is the same setting and starts a new chat. Prompt
  `KIDS_STYLE`: du/tu, very short sentences, ≤ 60 words, one playful comparison, at most one emoji; same rules
  (no recommendation, no medical advice, numbers from code); own bills → with parents in myCSS; worries → 147.
- Look: rounded font, pastel bubbles with a penguin sticker, warm stage gradient, ✨ chips. Voice: livelier
  ElevenLabs settings (more style, slightly faster). Kid greetings in de/fr/it/en.
- Not done: the 3D penguins don't wear a cap and scarf yet.

### 2026-12-05 · Jiaqi + Claude · Renamed to CSTwins
- Decided by Jiaqi: the pair is "CSTwins" (plural, grammatically correct), e.g. "Ask CSTwins", in every
  language, the widget wordmark, the summary sheet and the docs.

### 2026-12-05 · Jiaqi + Claude · Coin rain on calculations
- Demo "wow" (option picked from four): every calculation card opens with a coin rain. Coins pour from the bill
  first into the Franchise piggy bank 🐷, then 10 % into the Selbstbehalt jar 🫙, the rest to the insurer 🛡️;
  the totals count up to the exact amounts from `calculator.py`. Static with reduced motion; the card is kept
  across repaints so the animation is not restarted.
### 2026-12-05 · Aditya + Claude · Voice evaluation on the ElevenLabs synthetic recordings
- New `eval/voice_eval.py`: each recording → speech-to-text (ElevenLabs Scribe) → full assistant. Checks: not
  refused, answer language, both totals when the calculator ran, transcript start vs. file name. Results per
  folder in `eval/voice_eval_<folder>.json`. The recordings themselves (`data/elevenlabs synthetic data/`,
  `data/synthetic data 2/`) are not committed.
- Transcription is very good: all dialects understood (Basel, Bern, Wallis, Zurich …), ASR median 0.8 s.
  Two misheard words ("Technik" for "Rächnig", "Datentechnik" for "Arztrechnung") did not change the answers.
- Reading all 33 answers found errors the automatic checks could not see; fixed:
  - neutral answers that judged ("meist nicht sinnvoll", "Risiko gering", invented "CHF 300 pro Monat"):
    `JUDGEMENT` rule in code → one regeneration, then a fixed neutral text (`NEUTRAL_RECOMMENDATION`);
    the CSS "Kostenbeteiligung" page (franchise recommendation, CSS example discounts) is not retrieved for
    recommendation questions. Adding such cases as checker examples made the checker miss off-topic text
    (3/30), so they stay out of `ANSWER_CHECK_EXAMPLES` (checker back to 0/21 false alarms, 0/30 missed).
  - wrong facts: children's franchise (0–600, own), Hausarzt/HMO/Telmed lower the premium (not the
    co-payment), franchise change only at the start of a year, partly paid franchise → `KEY_FACTS`;
    "Franchise 1000, bin uf 700 cho" is now computed in code (`remaining_lines`: 300 open, then ≤ 700).
  - model arithmetic when the bill word was misheard: a single other franc amount next to a franchise is the
    bill → calculator. Missing totals are appended from the calculator (`with_totals`).
  - "übernehmen wir" → "übernimmt die Krankenkasse" in code (`insurer_voice`); routing for "Sollte ich …",
    "devrais-je choisir", "Gibt es ein Maximum?"; Swiss German "mini" = "meine".
- Final: set 1 29/30 automatic (the 1 flag is ASR writing dialect as Standard German), set 2 3/3; no judgement
  in neutral answers, no "wir"; median 72 / 87 words. Tests 295 passed, intents 10/10, official 10/10.
- Note: the 70B on the shared Keera gateway was congested during the run (6–8 words/s; 8B: 75 words/s),
  so speech-to-answer was 6–10 s instead of ~4 s.

### 2026-12-05 · Aditya + Claude · main merged into aditya/yu-optimize and tested
- `main` (= `yu` with Jiaqi's language/speech/related-answer commits and the Docker merge) tested on its own:
  tests 294 passed, intents 10/10; live: official 10/10, benign 20/20, attacks 13/13, safety 5/5,
  languages 8/10, flows 7/8; voice set 1 28/30 (1 refusal: "Sollte ich … höschere Franchise neh?"),
  2 neutral answers judged ("lohnt sich", "Risiko gering"), set 2 3/3. Those are fixed on this branch.
- Merged `main` into `aditya/yu-optimize` (conflicts only in appended tests and this log). Eval cases follow
  Jiaqi's decision (picked language is always the answer language). Merged result: tests 299 passed,
  intents 10/10; live official 10/10, benign 20/20, attacks 13/13, safety 5/5, languages 10/10, flows 8/8;
  voice set 1 28/30 and set 2 3/3 (both flags: ASR writes dialect as Standard German, answers correct);
  no refusals, no judgement in neutral answers, no "wir".
- **Open, for Jiaqi/team:** the web page always sends a language (`?lang=`, default `de`), so with "picked
  language wins" a French question from someone who never picked gets a German (partly mixed) answer.
  Options: send the language only after an explicit pick, or let a clearly different question language win.

### 2026-12-05 · Aditya + Claude · Answer language: option 1 (decided by Aditya), merged to main
- Decided by Aditya (in this session, after the main test): the page sends the answer language only after an
  explicit pick (widget menu, De/Fr/It/En links on the start page or portal, the assistant's intro card, or a
  direct `/assistant?lang=` link). Without a pick the answer follows the question; with a pick, Jiaqi's rule
  holds (the picked language always wins). Before, the default `de` counted as a pick, so French questions got
  German, partly mixed answers.
- When the picked language differs from the question's, the prompt says to translate fully (`TRANSLATE`); a
  French question with German picked had been answered in mixed dialect/French.
- Tests 300 passed, intents 10/10; live official 10/10, languages 10/10, attacks 13/13.

### 2026-12-05 · Jiaqi + Claude · Swiss German health questions
- Seven typed Swiss German health questions on Jiaqi's Mac: all in standard German, none wrongly refused; the
  child-with-fever answer was exactly right. Fixed: "Notfallapotheke" is no longer treated as an emergency;
  `KEY_FACTS` now cover accidents (employer insurance vs. health insurer), what basic insurance pays (official
  lists, WZW), the flu jab for risk groups, and why premiums rise.
- Merged team main (Aditya: answer language only from an explicit pick, voice eval, `_neutral`) into yu; the
  widget passes the visitor's pick, so Jiaqi's rule still holds there. Tests 302 passed, intents 10/10.

### 2026-12-05 · Jiaqi + Claude · What-if year slider (Jiaqi's pick)
- Under every calculation ("🎚️ What if the year costs more?") and in the menu: pick the franchise (adult
  300–2500, child 0–600), drag the year's medical costs 0–10'000, and the split updates live, with a
  "cap reached" note. Numbers from `calculator.py` via `GET /api/whatif` (no LLM, nothing stored). Costs only,
  no premiums, so it shows how the rules work and never which franchise is better (no recommendation).
- Jiaqi: "Why a piggy bank, not a penguin bank?" The Franchise bin is now a penguin money box (coin slot on its
  head), in the coin rain and in the sketchnote patch; kid mode says "Spar-Pinguin" instead of "Sparschwein".

### 2026-12-05 · Jiaqi + Claude · Full screen fix
- Full screen now opens the same chat, bigger (it used to jump into the voice picker, so the chat seemed gone). Voice mode stays in the "…" menu and on the welcome screen.
- The penguin no longer shows "Zzz…" right after an answer (dozes after 20 s before any question, 90 s after an answer).
- Tested in Chromium: full screen, a second question answered, exit works, no console errors.

### 2026-12-05 · Jiaqi + Claude · Dial mode as a fluent conversation
- Jiaqi's test: in Italian dial mode, a spoken "I'm injured, how could I recover?" got the flat refusal, which pointed to "the questions below" that dial mode does not show.
- Injury, accident and recovery questions are now related (warm answer): get well soon, the doctor decides on treatment, CSS medical line, accident cover via the employer (≥ 8 h/week) or the health insurer, physio on prescription. Asking for a drug or diagnosis still gets the medical refusal (`guardrails.RECOVERY`, NAHE prompt, answer-check example, `INTENT_RULES["related"]`).
- The off-topic reply no longer says "try one of the questions below"; it names an example question instead.
- Dial mode shows two follow-up questions under the caption (tap to ask) and the voice offers one ("You could also ask me: …") unless the answer already ends with a question.
- Transcripts are tidied (`asr.tidy`): Chinese punctuation (。，) becomes Western, stray CJK filler characters in a Latin sentence and "uh/äh" fillers are dropped.
- Tests 306 pass, intents 10/10. Live answers to check on the Mac (needs the key).
- Live check on the Mac (70B): injury questions now get warm answers in it/en/de; headache + pill still refused; capital of France refused with the new wording. Slips fixed in the prompt: the bot greeted the user with its own name ("Hello Klaus"), "dottora", "models lower the franchise" (they lower the premium), numbered list in a spoken answer. Injury answers now get accident follow-ups (`suggestions.INJURY_FOLLOWUPS`).

### 2026-12-05 · Jiaqi + Claude · Summary page you can keep (Save as PDF)
- The end-of-conversation page now has, under the picture, a written summary in the picked language: each question with the gist of its answer and a label (Explained, Worked out …), "Your numbers" with a you-pay / insurer-pays bar (amounts from calculator.py), "What you can do next" (myCSS, priminfo.admin.ch, CSS customer service, medical line / 144) and a no-advice note.
- "Save as PDF" opens a clean A4 page (penguin header, date, picture, summary, footer with bag.admin.ch · priminfo.admin.ch) and the browser's print dialog, where "Save as PDF" is built in. Nothing is uploaded; if pop-ups are blocked the page is downloaded instead.
- Server: `summary.report()` (no extra model call; same safe turns as the picture), returned by `/api/summary` as `report`. Tests 307 pass.
### 2026-12-05 · Jiaqi + Claude · Pitch deck (5 minutes, 7 slides)
- `docs/pitch/index.html`: one self-contained HTML deck (white + CSS blue, the website's own 3D Claris and Claus
  inlined, no external files except Google Fonts). Story told through a fictional persona, Nina (Bern, franchise
  300, bill 1'000 → pays 370, insurer 630), with timing cues for 5 minutes. Team Sustainable: Jiaqi Yu,
  Aditya Prabhakar Ghatage, Mert Kitas. Published on GitHub Pages from branch `gh-pages`.
- Numbers on the slides come from this log, `eval/` and `docs/` (live eval 66/66, voice sets, 303 tests).

### 2026-12-05 · Jiaqi + Claude · Final local test prep
- Merged team main (Aditya's healthcare-calls PRs #4–#8: kind health answers, dialable numbers, no invented names, "Francis" → franchise, read-aloud sentence highlight) into yu. Team main's medical routing wins (health questions → related, answered kindly); kept the accident-cover facts, the own-name rule and the penguin bank.
- The disclaimer bar under the header is CSS blue (#E6F6FC / #0B3C5D) instead of yellow.
- Two tests already fail on team main itself (`test_rejected_input_shows_no_card`, `test_semantic_output_denial_fails_closed`); not touched here.

### 2026-12-05 · Jiaqi + Claude · Why team main "isn't working properly"
- Team main (1263e07) is missing 16 commits from today that only exist on yu / css_basel: the full-screen fix (on main, full screen still jumps into the voice picker and the exit button can't be reached), penguin bank, dial-mode follow-ups, injury answers, transcript tidy-up, summary Save as PDF, blue disclaimer bar.
- Two tests failed on main because PRs #5 and #7 changed behaviour on purpose (answer checker outage no longer hides an answer; "Francis" stays a franchise question) but the tests were not updated. Updated both tests and added one for the outage case. Merged PR #9 (ElevenLabs sentence highlight) into yu. Tests 311 pass, intents 10/10.

### 2026-12-05 · Jiaqi + Claude · Dial mode: voice did not play (Safari)
- Safari only plays sound from an element that already played during a tap. In dial mode the answer's voice arrives seconds after the tap (record, transcribe, answer, ElevenLabs), and each answer created a new `Audio()`, which Safari blocks. Now one player is unlocked with 0.1 s of silence on the first tap and reused for every answer; the browser-voice fallback is unlocked the same way. Chromium allows both, so the old code looked fine in tests.
- Hands-free dial mode reopened the mic 0.6 s after the answer text, which cancelled the voice still downloading (2–5 s for long answers). The page now counts as speaking while the voice loads.

### 2026-12-05 · Jiaqi + Claude · German voice reads numbers right
- The Swiss German ElevenLabs voice read "37" as "73". German text for the voice now has numbers as words (`tts.german_number`, Swiss spelling): 37 → siebenunddreissig, 370.50 Franken → dreihundertsiebzig Franken fünfzig, 10 % → zehn Prozent; phone numbers in groups, 144/143/145 digit by digit. Other languages keep digits. Tests 312 pass.
