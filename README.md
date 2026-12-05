# CS twins: Claris & Claus

**A voice and chat assistant for the CSS challenge: explaining Swiss basic health insurance**

A voice and chat assistant that explains Swiss basic health insurance (KVG/LAMal) in plain language, in Swiss
German, German, French, Italian and English. Two penguin assistants, Claris and Claus, show how a bill is split
between the **Franchise** (deductible), the **Selbstbehalt** (10 % co-payment, capped at CHF 700 a year) and the
insurer, and every answer cites official sources.

- **Apertus v1.5 70B** writes the answers; **amounts are calculated in code**, never by the model.
- **Safe and neutral:** never recommends a franchise, model or insurer; no medical advice; emergencies get
  144/112 and personal data is refused before any model call.
- **Personal and kind:** it takes the person's situation and worries seriously and always names a next step.
- **Swiss hosting:** the app and the knowledge base run on **Infomaniak Jelastic Cloud** (Swiss data centres);
  Apertus runs at CSCS. The same Docker image runs on-premise or in CSS's own cloud.
- **Measured:** 60/66 live test turns pass, including all 10 challenge test cases.

| Document | Where |
| --- | --- |
| Technical report | [technical_report.md](technical_report.md) |
| Pitch deck | [docs/pitch/CSTwins-pitch-deck.pdf](docs/pitch/CSTwins-pitch-deck.pdf) |
| Architecture, data, deployment | [docs/architecture.md](docs/architecture.md), [knowledge/README.md](knowledge/README.md), [docs/deploy-jelastic.md](docs/deploy-jelastic.md) |
| Project log | [docs/progress.md](docs/progress.md) |

## 🐧 Where the idea came from

The look of Claris and Claus comes from a personal trip to Melbourne. At St Kilda, at dusk, the little penguins
come home from the sea to the breakwater, and that image stayed with me. Small, calm and a bit funny, they felt
like the right companions for a topic that makes many people nervous. So the assistant became two penguins in CSS
blue and white: Claris with a female voice and Claus with a male one, who explain the same things in a friendly
way, a penguin money box instead of a piggy bank, and coins that rain into it when a bill is split.

## ⚡ Quickstart

Requires [uv](https://docs.astral.sh/uv/) and Python 3.12+.

```bash
uv sync                                   # core: retrieval + calculator + Apertus client
cp .env.example .env                      # fill in LLM_NAME, LLM_BASE_URL, LLM_API_KEY

# 1. The knowledge base ships with the repo in knowledge/ (11k curated chunks, de/fr/it).
#    Only to rebuild it from the web (~1 h crawl, cached afterwards):
#      cd scraper
#      uv run bag-scraper crawl-all --lang de fr it --documents && uv run bag-scraper law
#      uv run bag-scraper crawl --site ahviv --lang de fr it
#      uv run bag-scraper provider --dir ../data
#      uv run bag-scraper build-rag && uv run bag-scraper publish   # -> ../knowledge
#      cd ..

# 2. Use it
# Portal demo with Claris & Claus (needs: uv sync --extra ui --extra voice):
#   uv run css-voicebot web               -> http://localhost:7860/  (help menu bottom right)
# Same in Docker (this is what runs on Infomaniak): docker compose up -d --build
uv run css-voicebot ask "Was ist der Unterschied zwischen Franchise und Selbstbehalt?"
uv run css-voicebot calc --bill 1000 --franchise 300
uv run css-voicebot eval                  # the 10 challenge test cases

# 3. Voice + browser demo (local Whisper, Gradio)
uv sync --extra voice --extra ui
uv run css-voicebot voice data/01_basel_frage01.wav
uv run css-voicebot ui
uv run pytest
```

Without `LLM_BASE_URL` the bot runs offline and shows intent, calculation and retrieved sources,
so you can work on retrieval without an endpoint. Layout and data: [docs/architecture.md](docs/architecture.md);
what is in the knowledge base and why: [knowledge/README.md](knowledge/README.md), [knowledge/curation.md](knowledge/curation.md).

**Live demo for phones (public HTTPS link + QR code):** `uv run css-voicebot check`, then
`uv run css-voicebot ui --share`. Details and demo checklist: [docs/deployment.md](docs/deployment.md).
Swiss hosting on Infomaniak Jelastic Cloud: [docs/deploy-jelastic.md](docs/deploy-jelastic.md).

## 🎯 The Challenge

**Voicebot for Swiss Health Insurance Customers** (challenge partner CSS): help customers, especially young ones,
understand how Swiss basic health insurance works, with sources and clarifying questions. Full brief and the
10 test cases: [challenge_description.md](challenge_description.md), [data/data_description.md](data/data_description.md).

## 🔧 Models

| Model | Use in this project | Weights |
| --- | --- | --- |
| Apertus v1.5 70B | Answers, scope check and answer check (via the Keera gateway at CSCS) | [huggingface.co/swiss-ai/Apertus-v1.5-70B](https://huggingface.co/swiss-ai/Apertus-v1.5-70B) |
| Apertus v1.5 8B | Optional faster model for the summary picture (`VISUAL_MODEL`) | [huggingface.co/swiss-ai/Apertus-v1.5-8B](https://huggingface.co/swiss-ai/Apertus-v1.5-8B) |

Speech-to-text, read-aloud and OCR models, with their licences: [technical_report.md](technical_report.md), section 3.

## 📁 Repository layout

| Path | What it is |
| --- | --- |
| `README.md` | This overview |
| `technical_report.md` | The write-up: architecture, models, data, safety, evaluation, limitations |
| `challenge_description.md` | The challenge brief from CSS |
| `LICENSE` | Apache-2.0 |
| `src/css_voicebot/` | The assistant: pipeline, guardrails, calculator, speech, web app |
| `knowledge/` | The knowledge base (11,404 chunks from official sources, de/fr/it) |
| `scraper/` | Crawler and curation that build `knowledge/` |
| `data/`, `eval/`, `tests/` | Test cases and recordings, live evaluation, unit tests |
| `docs/` | Architecture, deployment (Infomaniak, Azure), pitch deck, project log |
| `Dockerfile`, `docker-compose.yml` | The container that runs on Infomaniak Jelastic Cloud |
| `archive/` | Earlier coordination notes and the AI-assistant context files, kept for the record |

## ⚙️ Environment

Copy `.env.example` to `.env` and fill in the keys; `.env` is never committed.

```
LLM_NAME=apertus-v1-5-70b                      # model name and version
LLM_BASE_URL=https://gateway.keera.ch/api/v1   # OpenAI-compatible endpoint
LLM_API_KEY=                                   # your API key for the endpoint
ASR_BACKEND=whisper                            # local speech-to-text; or "elevenlabs"
ELEVENLABS_API_KEY=                            # optional: Scribe speech-to-text and read-aloud voices
```

All other settings (`GUARD_MODEL`, `VISUAL_MODEL`, retrieval, voices) have working defaults; see `.env.example`.

## 🚀 Getting started

```bash
git clone https://github.com/Trista1208/css_basel.git && cd css_basel
uv sync --extra ui --extra voice
cp .env.example .env                  # add LLM_API_KEY
uv run css-voicebot check             # is Apertus reachable?
uv run css-voicebot web               # http://localhost:7860/
uv run pytest                         # unit tests (models mocked)
uv run python eval/live_eval.py       # 66 live test turns through the full stack
```

Or with Docker: `docker build -t css-voicebot . && docker run --env-file .env -p 7860:7860 css-voicebot`.

## 📄 License

The code is open source under the [Apache License 2.0](LICENSE). The texts in `knowledge/` remain the work of their
publishers (Fedlex, BAG, CSS and others) and are cited with their source URLs; see
[technical_report.md](technical_report.md), section 4.

## 💬 Support

Questions about this project: open an issue in [this repository](https://github.com/Trista1208/css_basel/issues).
