from css_voicebot import tts
from css_voicebot.config import voice_id


def test_spoken_text_has_no_citations_markdown_or_links():
    text = ("**Zuerst** zahlen Sie die Franchise von CHF 300.00 [Q1]. Vom Rest von CHF 1'700.00 zahlen Sie 10 % "
            "(Q1, Q3).\n- Mehr auf https://www.priminfo.admin.ch")
    assert tts.plain(text, "de") == ("Zuerst zahlen Sie die Franchise von dreihundert Franken. Vom Rest von "
                                     "eintausendsiebenhundert Franken zahlen Sie zehn Prozent. Mehr auf")


def test_amounts_are_read_in_the_answer_language():
    assert tts.plain("Vous payez 370 CHF [Q2].", "fr") == "Vous payez 370 francs."
    assert tts.plain("Paga CHF 85.50.", "it") == "Paga 85.50 franchi."


def test_sentence_ends_follow_elevenlabs_alignment():
    spoken = "Erster Satz. Zweiter Satz."
    ends = [(i + 1) * 0.1 for i in range(len(spoken))]
    times = tts.sentence_ends(spoken, {"characters": list(spoken), "character_end_times_seconds": ends})
    assert times == [round(ends[spoken.index(".")], 3), round(ends[-1], 3)]


def test_every_language_and_penguin_has_a_voice(monkeypatch):
    for lang in ("de", "fr", "it", "en", "xx"):
        for pal in ("claris", "claus"):
            monkeypatch.delenv(f"ELEVENLABS_VOICE_{lang.upper()}_FEMALE", raising=False)
            assert voice_id(lang, pal)
    assert voice_id("de", "claris") != voice_id("de", "claus")
    monkeypatch.setenv("ELEVENLABS_VOICE_FR_MALE", "custom")
    assert voice_id("fr", "claus") == "custom"


def test_answer_language_slip_is_detected():
    from css_voicebot.pipeline import wrong_language

    assert wrong_language("Die premiums you pay each month depend on your canton.", "en")
    assert wrong_language("Die Franchise ist der Betrag, den Sie jedes Jahr zahlen.", "fr")
    assert not wrong_language("The premiums you pay each month depend on your canton.", "en")
    assert not wrong_language("La franchigia è l'importo che paga ogni anno.", "it")
    assert not wrong_language("La franchise est le montant que vous payez chaque année.", "fr")
