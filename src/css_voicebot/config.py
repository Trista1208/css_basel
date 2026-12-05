"""Settings from environment variables (and a local .env file, if present)."""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[2]
load_dotenv(ROOT / ".env")


def _main_model() -> str:
    return os.getenv("LLM_NAME") or "apertus-v1-5-70b"


@dataclass(frozen=True)
class Settings:
    # Fixed names for the model endpoint.
    llm_name: str = field(default_factory=_main_model)
    llm_base_url: str = os.getenv("LLM_BASE_URL", "https://gateway.keera.ch/api/v1")
    llm_api_key: str = os.getenv("LLM_API_KEY", "")
    # Optional endpoint-specific overrides; unset/blank values follow LLM_NAME.
    guard_model: str = field(default_factory=lambda: os.getenv("GUARD_MODEL") or _main_model())
    visual_model: str = field(default_factory=lambda: os.getenv("VISUAL_MODEL") or _main_model())

    # Committed knowledge base (knowledge/, built by the scraper); absolute paths stay absolute.
    rag_dir: Path = ROOT / os.getenv("RAG_DIR", "knowledge")
    rag_file: str = os.getenv("RAG_FILE", "chunks.core.jsonl")
    top_k: int = int(os.getenv("RAG_TOP_K", "5"))

    asr_model: str = os.getenv("ASR_MODEL", "large-v3-turbo")
    asr_device: str = os.getenv("ASR_DEVICE", "auto")
    # "whisper" = local, open weights (default, sovereign). "elevenlabs" = external API: audio leaves the
    # machine, so only for synthetic/consented test audio unless the data owner allows it (see docs).
    asr_backend: str = os.getenv("ASR_BACKEND", "whisper")
    elevenlabs_api_key: str = os.getenv("ELEVENLABS_API_KEY", "")
    elevenlabs_stt_model: str = os.getenv("ELEVENLABS_STT_MODEL", "scribe_v1")
    # TTS voice ids. de is Swiss German. Male = Claus, female = Claris.
    elevenlabs_voice_de_male: str = os.getenv("ELEVENLABS_VOICE_DE_MALE", "")
    elevenlabs_voice_de_female: str = os.getenv("ELEVENLABS_VOICE_DE_FEMALE", "")
    elevenlabs_voice_en_male: str = os.getenv("ELEVENLABS_VOICE_EN_MALE", "")
    elevenlabs_voice_en_female: str = os.getenv("ELEVENLABS_VOICE_EN_FEMALE", "")
    elevenlabs_voice_it_male: str = os.getenv("ELEVENLABS_VOICE_IT_MALE", "")
    elevenlabs_voice_it_female: str = os.getenv("ELEVENLABS_VOICE_IT_FEMALE", "")
    elevenlabs_voice_fr_male: str = os.getenv("ELEVENLABS_VOICE_FR_MALE", "")
    elevenlabs_voice_fr_female: str = os.getenv("ELEVENLABS_VOICE_FR_FEMALE", "")

    # Demo server
    host: str = os.getenv("HOST", "0.0.0.0")
    port: int = int(os.getenv("PORT", "7860"))
    concurrency: int = int(os.getenv("DEMO_CONCURRENCY", "4"))  # parallel requests (LLM calls)

    @property
    def llm_configured(self) -> bool:
        return bool(self.llm_base_url and self.llm_api_key)


settings = Settings()


def voice_id(lang: str, pal: str) -> str:
    """ElevenLabs voice for this language and penguin. Claris is female, Claus is male.

    de is Swiss German. An unknown language uses the Swiss German voice of the same gender.
    """
    code = (lang or "de").lower()[:2]
    if code not in {"de", "fr", "it", "en"}:
        code = "de"
    gender = "MALE" if (pal or "").lower() == "claus" else "FEMALE"
    return os.getenv(f"ELEVENLABS_VOICE_{code.upper()}_{gender}") or DEFAULT_VOICES[(code, gender)]


# The team's ElevenLabs voices (native speakers per language). Voice ids are not secrets; an
# ELEVENLABS_VOICE_<LANG>_<GENDER> variable overrides them, e.g. for an account without these voices.
DEFAULT_VOICES = {
    ("de", "FEMALE"): "rf6om1hG105SScFBBLVW",  # Mia Swiss
    ("de", "MALE"): "CiJIsNSMBuMD4zyU5ZtP",    # Amir Bajwa, Swiss German
    ("fr", "FEMALE"): "nIrAvmS0cICU7mF3itpD",  # Lina, calm and friendly
    ("fr", "MALE"): "TTtB1x9U8PF0Vgf20IAP",    # Adrien
    ("it", "FEMALE"): "201hPjDVu4Q5DUV7tMQJ",  # Marcella
    ("it", "MALE"): "RhMuIPeBfnw96S06LmFX",    # Perseo
    ("en", "FEMALE"): "Xb7hH8MSUJpSbSDYk0k2",  # Alice, clear educator
    ("en", "MALE"): "JBFqnCBsd6RMkjVDRZzb",    # George, warm
}
