"""Deploy the voicebot demo to a Hugging Face Space (stable HTTPS URL for the QR code).

    uv run python deploy/hf_space.py --space <hf-user>/css-voicebot             # build + upload
    uv run python deploy/hf_space.py --space <hf-user>/css-voicebot --dry-run   # build only (build/hf-space)

Needs a Hugging Face token with write access: `HF_TOKEN=hf_...` in the environment or .env,
or a prior `hf auth login`. Secrets (LLM_API_KEY, ELEVENLABS_API_KEY) are read from .env and stored as
Space *secrets* (encrypted, not visible in the Space files). They never enter the repository.

The Space runs on the free CPU tier: speech-to-text via ElevenLabs Scribe, answers via Apertus 70B on the
Keera gateway, BM25 retrieval in memory. Hugging Face is not Swiss hosting: document this in the report.
"""

from __future__ import annotations

import argparse
import os
import shutil
import sys
from pathlib import Path

from dotenv import dotenv_values

ROOT = Path(__file__).resolve().parents[1]
STAGE = ROOT / "build" / "hf-space"

# Settings the Space gets as plain variables (visible) or secrets (encrypted).
VARIABLES = {
    "LLM_NAME": "apertus-v1-5-70b",
    "LLM_BASE_URL": "https://gateway.keera.ch/api/v1",
    "ASR_BACKEND": "elevenlabs",
    "RAG_FILE": "chunks.core.jsonl",
    "DEMO_CONCURRENCY": "4",
}
SECRETS = ["LLM_API_KEY", "ELEVENLABS_API_KEY"]

APP_PY = '''"""Hugging Face Space entry point."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent / "src"))

from css_voicebot.app import launch  # noqa: E402

launch()
'''

README = """---
title: Krankenversicherung einfach erklärt
emoji: 🩺
colorFrom: red
colorTo: gray
sdk: gradio
sdk_version: {gradio}
python_version: "3.12"
app_file: app.py
pinned: false
header: mini
license: apache-2.0
short_description: Voicebot on Swiss health insurance (Apertus v1.5 70B)
---

Prototype for the CSS challenge. Speak or type a question about Franchise and
Selbstbehalt and get an answer with sources. Answers come from Apertus v1.5 70B (CSCS, Keera gateway);
speech recognition uses ElevenLabs Scribe. General information only, no personal advice.
Please do not say personal or health data. Source code: https://github.com/Trista1208/css_basel
"""


def build() -> Path:
    import gradio

    if STAGE.exists():
        shutil.rmtree(STAGE)
    (STAGE / "src" / "bag_scraper").mkdir(parents=True)
    (STAGE / "knowledge").mkdir()
    shutil.copytree(ROOT / "src" / "css_voicebot", STAGE / "src" / "css_voicebot",
                    ignore=shutil.ignore_patterns("__pycache__"))
    # The retriever is stdlib-only; the rest of the scraper (crawler deps) is not needed at runtime.
    for f in ("__init__.py", "retrieve.py"):
        shutil.copy(ROOT / "scraper" / "src" / "bag_scraper" / f, STAGE / "src" / "bag_scraper" / f)
    shutil.copy(ROOT / "knowledge" / VARIABLES["RAG_FILE"], STAGE / "knowledge" / VARIABLES["RAG_FILE"])
    (STAGE / "data").mkdir()  # the synthetic sample bills behind the "Beispielrechnung" buttons
    for pdf in ("synthetic_leistungsabrechnung.pdf", "synthetic_leistungsabrechnung_v2.pdf"):
        shutil.copy(ROOT / "data" / pdf, STAGE / "data" / pdf)
    (STAGE / "app.py").write_text(APP_PY, encoding="utf-8")
    (STAGE / "README.md").write_text(README.format(gradio=gradio.__version__), encoding="utf-8")
    (STAGE / "requirements.txt").write_text(
        "openai>=1.50\npython-dotenv>=1.0\nhttpx>=0.27\nqrcode[pil]>=8.0\n"
        # documents: text PDFs; scans and photos via local OCR (CPU, no system packages)
        "pypdf>=5.0\npypdfium2>=4.30\nrapidocr-onnxruntime>=1.4\nnumpy\npillow\n", encoding="utf-8"
    )
    return STAGE


def upload(space: str, private: bool, hardware: str) -> None:
    from huggingface_hub import HfApi

    env = {**dotenv_values(ROOT / ".env"), **os.environ}
    missing = [s for s in SECRETS if not env.get(s)]
    if missing:
        sys.exit(f"Missing in .env: {', '.join(missing)}")
    api = HfApi(token=env.get("HF_TOKEN"))
    print(f"Logged in to Hugging Face as: {api.whoami()['name']}")
    # Free cpu-basic Gradio Spaces need HF PRO (since late 2026); paid hardware is billed to the account
    api.create_repo(space, repo_type="space", space_sdk="gradio", private=private, exist_ok=True,
                    space_hardware=hardware)
    for k, v in VARIABLES.items():
        api.add_space_variable(space, k, v)
    for k in SECRETS:
        api.add_space_secret(space, k, env[k])
    api.upload_folder(repo_id=space, repo_type="space", folder_path=str(STAGE),
                      commit_message="Deploy css-voicebot demo")
    url = f"https://{space.replace('/', '-').replace('_', '-').lower()}.hf.space"
    print(f"\nSpace page: https://huggingface.co/spaces/{space}")
    print(f"App URL (for the QR code): {url}")
    print(f"QR code:  uv run css-voicebot qr {url}")


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--space", required=True, help="<hf-user-or-org>/<space-name>")
    p.add_argument("--private", action="store_true", help="private Space (visitors would need HF access)")
    p.add_argument("--hardware", default="cpu-upgrade",
                   help="Space hardware: cpu-upgrade (paid, ~$0.03/h, default) or cpu-basic (needs HF PRO)")
    p.add_argument("--dry-run", action="store_true", help="only build the folder in build/hf-space")
    args = p.parse_args()
    print(f"Built {build()}")
    if not args.dry_run:
        upload(args.space, args.private, args.hardware)


if __name__ == "__main__":
    main()
