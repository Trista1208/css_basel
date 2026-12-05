"""Read an answer aloud with ElevenLabs.

Claris uses the female voice and Claus the male voice, in the language of the answer
(de is Swiss German). Only the answer text is sent — never the question, never audio.
If the key or the voice id is missing, callers should fall back to the browser voice.
"""

from __future__ import annotations

import os
import re

from .config import settings, voice_id

_CITATION = re.compile(r"\s*[\(\[]?\bQ\d+(?:\s*[,;]\s*Q?\d+)*\b[\)\]]?")   # [Q1], (Q1, Q3), Q2
_MARKDOWN = re.compile(r"[*#_`>\[\]]+")
_URL = re.compile(r"https?://\S+")
_BULLET = re.compile(r"(?m)^\s*[-•]\s+")
_CHF = re.compile(r"\bCHF\s*(\d(?:[\d'’]|\s(?=\d))*(?:[.,]\d{2})?)|(\d(?:[\d'’]|\s(?=\d))*(?:[.,]\d{2})?)\s*CHF\b")
CURRENCY = {"de": "Franken", "fr": "francs", "it": "franchi", "en": "francs"}
MAX_CHARS = 2500

# Natural delivery: a little expressive variation, the voice's own timbre, no exaggerated style.
VOICE_SETTINGS = {"stability": 0.45, "similarity_boost": 0.8, "style": 0.15, "use_speaker_boost": True}
# Kid mode: livelier and a touch brighter (more expressive, slightly faster), same voice.
KIDS_VOICE_SETTINGS = {"stability": 0.3, "similarity_boost": 0.8, "style": 0.5, "use_speaker_boost": True, "speed": 1.06}


def _amount(number: str, lang: str) -> str:
    n = re.sub(r"['’ ]", "", number)
    n = re.sub(r"[.,]00$", "", n)              # "300.00" -> "300"
    return f"{n} {CURRENCY.get(lang, 'Franken')}"


# German numbers as words (Jiaqi, 2026-12-05: the Swiss German voice read "37" as "73"). Digits are ambiguous for a
# German voice because the units come first ("sieben-und-dreissig"); words are not. Swiss spelling (ss, no ß).
_ONES = ["null", "eins", "zwei", "drei", "vier", "fünf", "sechs", "sieben", "acht", "neun", "zehn", "elf", "zwölf",
         "dreizehn", "vierzehn", "fünfzehn", "sechzehn", "siebzehn", "achtzehn", "neunzehn"]
_TENS = ["", "", "zwanzig", "dreissig", "vierzig", "fünfzig", "sechzig", "siebzig", "achtzig", "neunzig"]


def _de_below_1000(n: int) -> str:
    h, r = divmod(n, 100)
    out = (("ein" if h == 1 else _ONES[h]) + "hundert") if h else ""
    if r:
        if r < 20:
            out += _ONES[r]
        else:
            t, u = divmod(r, 10)
            out += (("ein" if u == 1 else _ONES[u]) + "und" if u else "") + _TENS[t]
    return out


def german_number(n: int) -> str:
    """0 <= n < 1'000'000 as one German word: 37 -> siebenunddreissig, 2500 -> zweitausendfünfhundert."""
    if n == 0:
        return "null"
    th, r = divmod(n, 1000)
    out = ""
    if th:
        out = ("ein" if th == 1 else _de_below_1000(th)) + "tausend"
    if r:
        out += _de_below_1000(r) if (th or r != 1) else "eins"
    return out


_PHONE = re.compile(r"\+?\d{2,3}(?:[ .]\d{2,3}){2,}")
_HOTLINE = re.compile(r"\b1(?:12|17|18|43|44|45|47)\b")          # emergency numbers: spoken digit by digit
_NUMBER = re.compile(r"(?<![\d'’.,])(\d{1,3}(?:['’]\d{3})+|\d{1,6})(?:[.,](\d{1,2}))?(?![\d'’])")


def _de_numbers(text: str) -> str:
    keep: list[str] = []

    def hold(m: re.Match) -> str:
        raw = m.group(0)
        if _PHONE.fullmatch(raw):   # +41 58 277 77 77 -> plus einundvierzig, achtundfünfzig, zweihundert…
            groups = [("null " if g.startswith("0") and len(g) > 1 else "") + german_number(int(g))
                      for g in re.findall(r"\d+", raw)]
            keep.append(("plus " if raw.startswith("+") else "") + ", ".join(groups))
        else:
            keep.append(" ".join(_ONES[int(d)] for d in raw))
        return chr(0xE000 + len(keep) - 1)   # a private-use character: no digit for the next step to read

    text = _PHONE.sub(hold, text)
    text = _HOTLINE.sub(hold, text)

    def word(m: re.Match) -> str:
        whole = int(re.sub(r"['’]", "", m.group(1)))
        if whole >= 1_000_000:
            return m.group(0)
        out = german_number(whole)
        if m.group(2):
            cents = int(m.group(2).ljust(2, "0"))
            tail = text[m.end():m.end() + 8]
            if tail.lstrip().startswith("Franken"):   # "370.50 Franken" -> "dreihundertsiebzig Franken fünfzig"
                return out + "\x01" + german_number(cents) if cents else out
            out += " Komma " + " ".join(_ONES[int(d)] for d in m.group(2))
        return out

    text = _NUMBER.sub(word, text)
    text = re.sub(r"\x01(\w+)\s+Franken", r" Franken \1", text)
    text = text.replace("%", " Prozent")
    return re.sub("[\ue000-\ue0ff]", lambda m: keep[ord(m.group(0)) - 0xE000], text)


def plain(text: str, lang: str = "de") -> str:
    """Spoken text: no citations, Markdown, bullets or URLs; amounts as words a voice reads well."""
    cleaned = _CITATION.sub("", text or "")
    cleaned = _URL.sub("", cleaned)
    cleaned = _BULLET.sub("", cleaned)
    cleaned = _MARKDOWN.sub("", cleaned)
    cleaned = _CHF.sub(lambda m: _amount(m.group(1) or m.group(2), lang), cleaned)
    if (lang or "de")[:2] == "de":
        cleaned = _de_numbers(cleaned)
    cleaned = re.sub(r"\s+([.,;:!?])", r"\1", cleaned)
    return " ".join(cleaned.split())[:MAX_CHARS]


def sentence_ends(spoken: str, alignment: dict | None) -> list[float]:
    """End time, in seconds, of each sentence, from ElevenLabs character alignment."""
    if not alignment:
        return []
    chars = alignment.get("characters") or []
    ends = alignment.get("character_end_times_seconds") or []
    if not chars or len(chars) != len(ends):
        return []
    joined = "".join(chars)
    parts = [p for p in re.split(r"(?<=[.!?])\s+", (spoken or "").strip()) if p.strip()]
    if not parts:
        return [round(float(ends[-1]), 3)]
    times: list[float] = []
    cursor = 0
    for part in parts:
        at = joined.find(part, cursor)
        if at < 0:
            at = min(cursor, len(ends) - 1)
            end_i = min(len(ends) - 1, at + max(len(part) - 1, 0))
        else:
            end_i = min(len(ends) - 1, at + len(part) - 1)
            cursor = at + len(part)
        times.append(round(float(ends[end_i]), 3))
    return times


def _payload(spoken: str, kids: bool) -> dict:
    model = os.getenv("ELEVENLABS_TTS_MODEL", "eleven_multilingual_v2")
    return {"text": spoken, "model_id": model, "voice_settings": KIDS_VOICE_SETTINGS if kids else VOICE_SETTINGS}


def synthesize_timed(text: str, lang: str, pal: str, kids: bool = False) -> tuple[bytes, list[float]]:
    """MP3 plus the end time of each sentence. The times come from ElevenLabs, not from a guess.

    Falls back to audio without times if the timestamp endpoint is unavailable. The voice is still ElevenLabs.
    """
    import base64

    import httpx

    code = (lang or "de").lower()[:2]
    spoken = plain(text, code)
    voice = voice_id(code, pal)
    if not spoken or not settings.elevenlabs_api_key or not voice:
        raise RuntimeError("ElevenLabs TTS needs ELEVENLABS_API_KEY and a voice id for this language")
    headers = {"xi-api-key": settings.elevenlabs_api_key, "accept": "application/json"}
    body = _payload(spoken, kids)
    timed = httpx.post(
        f"https://api.elevenlabs.io/v1/text-to-speech/{voice}/with-timestamps",
        headers=headers, json=body, timeout=60,
    )
    if timed.status_code < 400:
        data = timed.json()
        audio = base64.b64decode(data.get("audio_base64") or "")
        align = data.get("alignment") or data.get("normalized_alignment") or {}
        if audio:
            return audio, sentence_ends(spoken, align)
    audio_only = httpx.post(
        f"https://api.elevenlabs.io/v1/text-to-speech/{voice}",
        headers={"xi-api-key": settings.elevenlabs_api_key, "accept": "audio/mpeg"},
        json=body, timeout=60,
    )
    audio_only.raise_for_status()
    return audio_only.content, []


def synthesize(text: str, lang: str, pal: str, kids: bool = False) -> bytes:
    """MP3 bytes for this penguin and language. Raises RuntimeError when TTS is not configured."""
    audio, _times = synthesize_timed(text, lang, pal, kids)
    return audio
