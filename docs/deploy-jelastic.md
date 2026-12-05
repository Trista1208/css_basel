# Deploy on Infomaniak Jelastic Cloud (Swiss hosting)

Why: the knowledge base (RAG data) has to stay protected. On Jelastic the app and the BM25 index
run in Infomaniak's Swiss data centres. Per answer, only the 5 matching snippets go to Apertus on the Keera
gateway (CSCS, Switzerland). Spoken audio goes to ElevenLabs (US) for speech-to-text; this was accepted by
the team (2026-12-05). State all three in `technical_report.md`.

Infomaniak offers a free 14-day trial of Jelastic Cloud: time it so it covers the demo and the judging.

## What gets deployed

`Dockerfile` (repo root) builds one image: Python 3.12, the app (`APP=ui`: Gradio app; `APP=web`: portal
widget, on branches that have `web.py`), the committed `knowledge/chunks.core.jsonl`, local OCR, and the two
synthetic sample bills. No keys inside the image; `.env`, raw scraper data and audio files are excluded by
`.dockerignore`.

## Steps (dashboard labels can differ slightly)

1. Create a Jelastic Cloud account at <https://www.infomaniak.com/en/jelastic-cloud> and open the dashboard.
2. **New Environment** → **Docker Engine** (Docker CE).
   - Choose **Deploy containers from compose repo**; repository `https://github.com/Trista1208/css_basel`,
     branch `main` (or the branch to demo). It runs `docker compose up -d --build` with `docker-compose.yml`.
   - Size: **16 cloudlets** (= 2 GiB RAM) are plenty; measured use is about 600 MB with OCR.
   - **Horizontal scaling: 1 node.** Conversations are kept in the app's memory, so a second node would
     not know the other's conversations.
   - Region: a Swiss one.
3. Put the keys on the node, never in the repo: open the node's **Web SSH** (or file manager), go to the
   cloned repository folder and create `.env`:
   ```
   LLM_API_KEY=...
   ELEVENLABS_API_KEY=...
   ```
   then run `docker compose up -d --build` once more (or restart the node).
4. **HTTPS:** enable the environment's built-in SSL. The app is reachable at the environment's domain
   (shown in the dashboard), e.g. `https://<env-name>.<jelastic-domain>/`. HTTPS is required: phones only
   allow the microphone on HTTPS pages. Use this URL for the QR code (`uv run css-voicebot qr <url>` or any
   QR generator); it stays the same across restarts.
5. Check: open the URL, ask "Franchise 300, Rechnung 1000 Franken, was zahle ich?" → 370 / 630.

**Update after a push:** Web SSH → in the repository folder `git pull && docker compose up -d --build`.

## Several people at once

Tested with the image (2026-12-05):

- **Isolation:** 30 simultaneous users, each with different numbers (every fifth one with a bill photo):
  30/30 got their own correct answer; each browser tab has its own conversation memory.
- **Waiting time:** Apertus is the bottleneck (5–10 s per answer). With a simulated 6 s Apertus and 30 users
  asking at the same moment, the slowest answer took 52 s with 4 parallel answers, 27 s with 8 and **18 s
  with 16** (`DEMO_CONCURRENCY=16`, the image default). Gradio queues up to 64 requests; a click during an
  answer is queued, not lost.
- **Limits:** OCR of photos runs one at a time (CPU-heavy, about 2–3 s each). The Keera gateway's own rate
  limit is unknown: if answers fail with 429, lower `DEMO_CONCURRENCY` (Jelastic: environment variables).

## Run the same image anywhere

```bash
docker build -t css-voicebot .
docker run --env-file .env -p 7860:7860 css-voicebot          # http://localhost:7860
docker compose up -d --build                                  # on a server, port 80
```
