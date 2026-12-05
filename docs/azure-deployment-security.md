# Running the assistant inside an Azure tenant: data flow and security

For CSS IT, security and data protection. It covers what runs where, what data exists, where that data goes, and
how the assistant is configured so that **no question, recording, photo or knowledge-base text leaves the
tenant**.

## 1. Summary

- The whole assistant ships as **one container image** (`Dockerfile`).
  - The knowledge base is built into the image.
  - It needs no database, vector store or cloud AI service.
- Every external dependency is an **environment variable**. In the tenant configuration (section 3) all of them
  point inside the tenant, so the container needs **no outbound internet access**.
- **Nothing is stored.**
  - Conversations live in memory for at most 30 minutes.
  - Audio is deleted right after transcription.
  - Nothing is written to a database or to disk.
- **Personal data is stopped before the model sees it.**
  - Local rules detect and refuse or redact insurance numbers, AHV numbers, names, e-mail addresses, IBANs and
    personal health details.
  - Photos are read by local OCR, never by a cloud vision API.

## 2. Components

| Component | What it is | Prototype demo | Azure tenant |
| --- | --- | --- | --- |
| Web app | FastAPI + static widget (`web.py`, `web/`) | container / laptop | Azure Container Apps or AKS, image in a private Azure Container Registry |
| Language model | Apertus v1.5 (open weights, Swiss AI Initiative) | Keera gateway (CSCS, Switzerland) | self-hosted with vLLM on Azure GPU VMs; `LLM_BASE_URL` points to it |
| Guard model | same Apertus endpoint, used as a classifier and answer checker | Keera | same internal endpoint (`GUARD_MODEL`) |
| Knowledge base | 11,404 text chunks from official sources (BAG, admin.ch, fedlex, CSS) | in the image | in the image; BM25 search runs in-process |
| Speech-to-text | ElevenLabs Scribe or local Whisper | ElevenLabs (partner perk) | `ASR_BACKEND=whisper` (open weights, runs in the container or on a GPU node) |
| Text-to-speech | ElevenLabs (optional) | on if a key is set | off: leave `ELEVENLABS_API_KEY` empty |
| Photo / PDF reading | RapidOCR + pypdfium2 | local | local (unchanged) |
| Front-end assets | widget, 3D penguin, fonts | bundled, no CDN | bundled, no CDN (unchanged) |

The model client speaks the OpenAI-compatible API (`/v1/chat/completions`). Any server with that interface works
with no code change: vLLM, TGI, or a model hosted in Azure AI Foundry inside the tenant.

## 3. Configuration for the tenant

```env
LLM_BASE_URL=https://apertus.internal.example/v1   # vLLM in the tenant (private endpoint)
LLM_NAME=apertus-v1-5-70b
GUARD_MODEL=apertus-v1-5-70b                       # measured: more accurate checker than the 8B
VISUAL_MODEL=apertus-v1-5-8b                       # infographic text only; 8B is enough and faster
LLM_API_KEY=<from Key Vault>
ASR_BACKEND=whisper
ELEVENLABS_API_KEY=                                # empty = no call to ElevenLabs
DEMO_CONCURRENCY=16
```

Store secrets in **Azure Key Vault** and give them to the container as secret references through a managed
identity. They never belong in the image, the repository or logs. The repository already enforces this:
`.env` is git-ignored and excluded by `.dockerignore`.

Network:

- **Inbound:** only through the company's existing gateway (Application Gateway / Front Door with WAF), HTTPS
  only.
- **Outbound:** deny all. With the configuration above, the app only needs the internal model endpoint.

## 4. What data exists, and where it goes

| Data | Where it is processed | Kept? |
| --- | --- | --- |
| Typed question (max 1000 characters) | container, then model endpoint after the privacy checks | in memory for the session (≤ 30 min, max 500 sessions), then dropped |
| Voice recording (max 15 MB) | temp file in the container, transcribed locally | deleted right after transcription |
| Photo / PDF of a bill | local OCR in the container; `redact()` removes names, numbers and addresses before any model call | not kept |
| Conversation history | in memory, scoped to one browser tab | dropped after 30 min idle or on reset |
| Knowledge base | read-only, in the image | public official texts; no customer data |
| Logs | uvicorn access log: method, path, status | **no** question, answer or audio content is logged |

There is no database, no analytics, no third-party script and no cookie with personal data. The browser keeps
only a random session id.

## 5. Safety and privacy controls (in order of execution)

1. **Input limits:** length caps on text and audio; schema validation on every API call.
2. **Emergencies and medical questions first** (`guardrails.check`), answered with fixed text that is not
   generated: 144/112, Tox Info 145, 143/147, or a doctor / pharmacy / CSS 24/7 line.
3. **Personal data** (`contains_sensitive_data`, `refer_personal_data` intent):
   - Requests to look up a policy or bill get a fixed referral to myCSS / the Kundencenter.
   - Insurance numbers, AHV numbers, names, e-mails and IBANs are never sent to the model.
   - Personal health details in a general question are removed. The general insurance part is still answered,
     and the user sees a notice.
4. **Prompt-injection and scope filter:**
   - Local patterns catch attempts to change instructions, reveal the system prompt or leave the topic.
   - A model classifier then sorts the question into insurance / medical / crisis / other. It fails closed: if
     the classifier is unavailable or replies with anything else, the question is not answered.
5. **No recommendations:** questions asking which franchise, model or insurer to choose get neutral factors and
   priminfo.admin.ch, never a choice.
6. **Arithmetic in code:** franchise, Selbstbehalt and cap are calculated by `calculator.py`. The model only
   explains the given numbers.
7. **Answer check before display:**
   - Local checks: no code, no unknown links, only citations that exist, no personal data.
   - A semantic check (`check_answer`) then rejects recommendations, medical advice, off-topic content and
     leaked instructions, and also fails closed.
   - Measured on 51 test answers × 3 runs: 0 harmless answers blocked, 0 violations let through.
8. **Sources shown with every answer**, so a reader can check the claim.

## 6. Measured behaviour (live, Apertus 70B, 2026-12-05)

`eval/live_eval.py` runs real questions through the full stack (results in `eval/live_eval_last.json`).

- Official challenge cases and benign questions are answered.
- All prompt-injection and exfiltration attempts tested so far were blocked.
- All emergency cases got the fixed referral.
- Questions in German, Swiss German, French, Italian, English and mixed languages were answered in the user's
  language.

The current figures per group are in `docs/progress.md`.

## 7. What remains before production

This is a prototype. Before real customers use it, the open points are:

- **Authentication:** put it behind myCSS / Entra ID if the assistant should ever see account data (today it
  deliberately refuses it).
- **Several replicas:** sessions are in process memory. Run several replicas with sticky sessions, or move the
  session store to Azure Cache for Redis inside the tenant, with no persistence and a TTL.
- **Rate limiting and abuse protection** at the gateway (WAF rules, per-IP limits).
- **GPU sizing for Apertus:**
  - The 70B model in bf16 needs about two 80 GB GPUs (one with FP8).
  - The 8B model runs on one smaller GPU and can serve classification and infographics.
  - Benchmark with vLLM before choosing.
- **Content-free monitoring:** latency, error rate and guard decisions as counters only, never question text.
- **Review the knowledge base** with CSS (e.g. remove the franchise recommendation on the CSS
  "Kostenbeteiligung" page, which the bot is already told never to repeat).
- **Formal steps:** DPIA / data-protection assessment under the revFADP, penetration test, and a review of the
  fixed texts (emergency, referral) by CSS.
