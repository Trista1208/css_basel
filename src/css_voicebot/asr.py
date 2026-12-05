"""Speech-to-text. Default: local, open-weights Whisper (faster-whisper).
Optional: ASR_BACKEND=elevenlabs (Scribe API). That sends audio to an external, non-Swiss service;
the challenge allows this only for public/synthetic test data, so use it for the 10 test files or
with the data owner's explicit OK, and document it in the technical report.

Install with:  uv sync --extra voice
Whisper writes Swiss German as Standard German text, which is what the retriever expects.
To try: a Swiss-German fine-tuned Whisper checkpoint (set ASR_MODEL to its path / HF id,
converted to CTranslate2 format) and compare word error rates per dialect on data/*.wav.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from .config import settings


@dataclass
class Transcript:
    text: str
    language: str
    language_probability: float


_cpu_only = False


@lru_cache(maxsize=2)
def _model(force_cpu: bool = False):
    try:
        from faster_whisper import WhisperModel
    except ImportError as e:  # optional dependency
        raise RuntimeError("Speech recognition needs the 'voice' extra: uv sync --extra voice") from e
    device = "cpu" if force_cpu else settings.asr_device
    if device == "auto":
        try:
            import ctranslate2

            device = "cuda" if ctranslate2.get_cuda_device_count() > 0 else "cpu"
        except Exception:
            device = "cpu"
    if device == "cuda":
        try:
            return WhisperModel(settings.asr_model, device="cuda", compute_type="float16")
        except Exception as e:  # e.g. cuBLAS/cuDNN DLLs missing on Windows
            print(f"[asr] CUDA failed ({e}); falling back to CPU int8")
    return WhisperModel(settings.asr_model, device="cpu", compute_type="int8")


def _load_16k(path: str | Path):
    """Decode any audio file (wav/mp3/webm from browsers) to 16 kHz mono float32.

    Done here instead of faster_whisper.decode_audio, which passes an argument PyAV 19 removed.
    """
    import av
    import numpy as np

    resampler = av.AudioResampler(format="s16", layout="mono", rate=16000)
    chunks = []
    with av.open(str(path)) as container:
        for frame in container.decode(audio=0):
            chunks += [f.to_ndarray() for f in resampler.resample(frame)]
        chunks += [f.to_ndarray() for f in resampler.resample(None)]  # flush
    return (np.concatenate(chunks, axis=1).flatten().astype(np.float32) / 32768.0) if chunks else np.zeros(0, np.float32)


def transcribe(audio: str | Path, language: str | None = None, backend: str | None = None) -> Transcript:
    """Transcribe a .wav/.mp3 file. language=None auto-detects (de/fr/it)."""
    if (backend or settings.asr_backend) == "elevenlabs":
        return _elevenlabs(audio, language)
    global _cpu_only
    samples = _load_16k(audio)
    try:
        segments, info = _model(_cpu_only).transcribe(samples, language=language, beam_size=5, vad_filter=True)
        text = " ".join(s.text.strip() for s in segments).strip()  # segments are lazy: errors surface here
    except RuntimeError as e:
        if _cpu_only or not any(x in str(e).lower() for x in ("cublas", "cudnn", "cuda", ".dll")):
            raise
        # On Windows the CUDA model often loads but cuBLAS/cuDNN DLLs are missing at run time.
        print(f"[asr] GPU unusable ({e}); using CPU int8 from now on")
        _cpu_only = True
        segments, info = _model(True).transcribe(samples, language=language, beam_size=5, vad_filter=True)
        text = " ".join(s.text.strip() for s in segments).strip()
    return Transcript(text, info.language, info.language_probability)


def _elevenlabs(audio: str | Path, language: str | None) -> Transcript:
    """ElevenLabs Scribe speech-to-text (external API, see module docstring and docs/deployment.md)."""
    import httpx

    if not settings.elevenlabs_api_key:
        raise RuntimeError("ASR_BACKEND=elevenlabs needs ELEVENLABS_API_KEY in .env")
    data = {"model_id": settings.elevenlabs_stt_model, "tag_audio_events": "false"}
    if language:
        data["language_code"] = language
    with open(audio, "rb") as f:
        r = httpx.post(
            "https://api.elevenlabs.io/v1/speech-to-text",
            headers={"xi-api-key": settings.elevenlabs_api_key},
            data=data,
            files={"file": (Path(audio).name, f)},
            timeout=120,
        )
    r.raise_for_status()
    j = r.json()
    return Transcript(j.get("text", "").strip(), j.get("language_code", ""), j.get("language_probability", 0.0))


# Speech recognition sometimes writes a European-language sentence with Chinese punctuation and stray filler
# characters ("Hi，Klaus。no good啊", seen on Jiaqi's Mac, 2026-12-05). Tidy that before it is shown or routed.
_CJK_PUNCT = str.maketrans({"。": ". ", "，": ", ", "、": ", ", "？": "? ", "！": "! ", "：": ": ", "；": "; ",
                            "（": " (", "）": ") ", "「": '"', "」": '"', "“": '"', "”": '"'})
_CJK = re.compile(r"[぀-ヿ㐀-鿿가-힯]")
_FILLER = re.compile(r"(?i)(?<![\w'])(?:uh+|uhm+|ähm?|euh|ehm|erm)(?![\w'])[,.]?\s*")


def tidy(text: str) -> str:
    """Western punctuation, no stray CJK characters in a Latin-script sentence, no 'uh'/'äh' fillers."""
    t = text.translate(_CJK_PUNCT).replace("——", " – ").replace("……", "…")
    latin = len(re.findall(r"[A-Za-zÀ-ÿ]", t))
    if latin and latin >= 4 * len(_CJK.findall(t)):
        t = _CJK.sub("", t)
    t = _FILLER.sub("", t)
    t = re.sub(r"\.{3,}|…", "… ", t)
    t = re.sub(r"\s+([,.?!:;…])", r"\1", t)
    t = re.sub(r"([,.?!;])(?:\s*[,.;])+", r"\1", t)
    t = re.sub(r"\s{2,}", " ", t).strip()
    return t[:1].upper() + t[1:] if t else t
