# Live demo: Apertus 70B backend, public link, QR code

## How it runs

```
phone (scans QR) ──HTTPS──► public tunnel ──► laptop: Gradio app
                                               ├─ Whisper large-v3-turbo (local GPU, RTX 3060 6 GB)
                                               ├─ BM25 retrieval over chunks.core.jsonl (CPU, in memory)
                                               └─ calculator (code)
                                                      │ OpenAI-compatible API
                                                      ▼
                                   Apertus v1.5 70B on the endpoint at CSCS (Keera gateway)
```

Apertus does **not** run on the laptop (not even the 8B): in bf16 it needs about 16 GB of GPU memory, and the laptop has
6 GB. Use the hosted endpoint. Phones need **HTTPS** for the microphone, so a plain
`http://<laptop-ip>:7860` link will not work for voice; use one of the tunnels below.

## 1. Connect Apertus

CSCS serves Apertus through the **Keera gateway** (OpenAI-compatible):

| Setting | Value |
| --- | --- |
| `LLM_BASE_URL` | `https://gateway.keera.ch/api/v1` |
| `LLM_NAME` | `apertus-v1-5-70b` (supports tool calls) |
| `LLM_API_KEY` | your key for the endpoint |

Other models on the gateway: `apertus-v1-5-70b-thinking` (reasoning mode, slower, no tool calls),
`apertus-v1-5-8b` and `apertus-v1-5-8b-thinking`. We use the plain 70B: first text after 0.1–0.6 s
(streamed), full answer 2–5 s with the 120-word limit. The 8B (under 1 s) is the fallback if the 70B is slow.
Arithmetic is done in code, so we don't need the reasoning mode.

```bash
cp .env.example .env      # paste the team key into LLM_API_KEY
uv run css-voicebot check
```

`check` lists the models the gateway serves and sends one test message.

## 2. Start the demo with a public link and QR code

```bash
uv sync --extra ui --extra voice
uv run css-voicebot ui --share
```

This prints a `https://….gradio.live` URL and a QR code in the terminal, and saves `demo_qr.png`.

If `--share` fails (Windows Defender sometimes quarantines Gradio's tunnel program), use Cloudflare:

```bash
winget install Cloudflare.cloudflared
uv run css-voicebot ui                                  # terminal 1
cloudflared tunnel --url http://localhost:7860          # terminal 2: prints https://….trycloudflare.com
uv run css-voicebot qr https://….trycloudflare.com      # terminal 3: QR for that URL
```

Both tunnels give a **new URL on every restart**, so the QR changes too. For a printed poster, either
keep the process running, or put a stable short link (one you can re-point) in the QR.

### Option: stable URL on a Hugging Face Space (no laptop needed)

**Live now:** https://aditya747-css-voicebot.hf.space (QR code: [demo_qr.png](demo_qr.png)), on
`cpu-upgrade` paid hardware, paid hardware (about $0.03/h).
Since late 2026, free `cpu-basic` Gradio Spaces need HF PRO, so the script defaults to `--hardware cpu-upgrade`.
Measured from outside: typed question 2.3 s, Wallis voice question 3.6 s.

**One command** (needs a Hugging Face write token, see below):

```bash
uv sync --extra ui                                         # gradio + huggingface_hub
uv run python deploy/hf_space.py --space <hf-user>/css-voicebot
uv run css-voicebot qr https://<hf-user>-css-voicebot.hf.space   # QR for the printed URL
```

1. Create a token at https://huggingface.co/settings/tokens (type **Write**) and put `HF_TOKEN=hf_...` in `.env`.
2. The script builds `build/hf-space/` (voicebot, retriever, `knowledge/chunks.core.jsonl`), creates a
   public Gradio Space, stores `LLM_API_KEY` and `ELEVENLABS_API_KEY` as encrypted Space secrets, and uploads.
3. The first build takes 2-4 minutes (watch the "Logs" tab on the Space page). Re-run the script to update.
4. Anyone with the link can use the Space, which uses our Keera and ElevenLabs quota. Pause it in the Space
   settings when you're not demoing. `--dry-run` only builds the folder.

Each participant can claim $10 of Hugging Face credit (see the perks page). A Space gives a **permanent
HTTPS URL**, so a printed QR code keeps working.

- With `ASR_BACKEND=elevenlabs`, the Space only does retrieval and API calls: the free CPU tier is enough.
- With Whisper, use a small GPU (e.g. T4); $10 covers roughly a day of uptime. Pause it when not demoing.
- Secrets (`LLM_API_KEY`, `ELEVENLABS_API_KEY`) go in the Space settings, never in the repo.
- The Space needs the knowledge base: `knowledge/` is in the repo; `chunks.core.jsonl` alone is 3.5 MB if you want to keep the Space small.
- Hugging Face is not Swiss hosting: say so in the report. The sovereign target remains vLLM on Swiss/on-prem infrastructure.

## 3. Demo-day checklist

- Laptop on power, sleep and Windows updates off, app started and warmed up (ask one question first:
  the first request loads Whisper onto the GPU).
- Event Wi-Fi may block tunnels: test early, keep a phone hotspot as backup.
- Test with an iPhone (Safari) and an Android (Chrome): allow the microphone when asked.
- Capacity: transcription runs one at a time (a 20 s question takes a few seconds on the 3060);
  up to `DEMO_CONCURRENCY` (default 4) Apertus calls run in parallel, the rest wait in a queue of 64.
- Keep the typed questions and examples as a fallback if a dialect is misrecognised.

## 4. Privacy and the challenge rules

- Visitors' recordings are only transcribed; Gradio's temp files are deleted after about 10 minutes, and
  nothing is logged or stored by our code. The UI asks people not to say personal data.
- Questions are sent to the Apertus endpoint. Tunnel traffic passes through Gradio's or
  Cloudflare's servers. Both count as external services: **document them in the technical report**
  (the challenge requires saying what is sent where).
- This demo setup is for the event. The sovereign target (report section 2) is: the same app plus
  Apertus served with vLLM on a Swiss cloud or on-premise GPU (24 GB or more, e.g. L4/A10), with no
  tunnel.

## Speech recognition: Whisper (local) vs ElevenLabs Scribe (API)

```bash
uv run css-voicebot asr-eval --backend whisper -v
uv run css-voicebot asr-eval --backend elevenlabs -v     # needs ELEVENLABS_API_KEY in .env
```

Each run prints an approximate WER per dialect, the latency, and whether the intent survives
transcription. Use the results in the technical report.

- **Whisper** (default): open weights, runs on the laptop GPU, no audio leaves the machine. Fits the
  sovereignty criterion.
- **ElevenLabs Scribe**: fast and accurate (Creator
  plan), but an external service with a closed model. It cannot be trained on our recordings; we can
  only measure it. The rules still apply: document that audio is sent to ElevenLabs, and remember that
  at the live demo this means **visitors' voices**. Tell users on screen. Ask the data owner once if
  that is fine. Whisper stays the sovereign fallback (`ASR_BACKEND=whisper`).
- ElevenLabs fits better for the optional **text-to-speech** read-out: only our own
  answer text is sent (not the question, not the visitor's voice). Claris uses the female voice id
  and Claus the male one, chosen by the answer language (`ELEVENLABS_VOICE_{DE,FR,IT,EN}_{FEMALE,MALE}`;
  de is Swiss German). The browser voice is the fallback when the key or a voice id is missing.

## Fallback if there is no endpoint

A 4-bit quantised Apertus 8B (about 5 GB) might fit the 6 GB GPU through llama.cpp or Ollama, with a
short context. **This is not verified**: first check that a GGUF exists for Apertus v1.5 and that your
llama.cpp version supports the architecture. Both serve an OpenAI-compatible API, so you only need to
change `LLM_BASE_URL` and `LLM_NAME`.
