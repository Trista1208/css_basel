"""Phone-app style demo: the help sheet of an insurance app ("Wir sind für Sie da") gets a third entry,
the AI assistant, which opens a chat. Looks like a phone screen on phones and on desktop (phone frame).

Run locally:              uv run css-voicebot ui
Public link + QR code:    uv run css-voicebot ui --share

Mock-up of the myCSS integration (an optional deliverable of the challenge). Deliberately **no CSS logo
and no login screen**: a public page imitating an insurer's login would look like phishing. A visible
"Prototyp" label says this is not the official app. Photos of bills are read locally (OCR) and personal
data is removed before the model sees text; nothing is stored (re-enabled by Aditya, see documents.py).
"""

from __future__ import annotations

import html
import threading
from concurrent.futures import ThreadPoolExecutor

from .config import ROOT, settings
from .style import CSS, HEAD_STYLE

_asr_lock = threading.Lock()  # one transcription at a time
_ocr_lock = threading.Lock()  # one OCR at a time (CPU-heavy)
_pool = ThreadPoolExecutor(max_workers=8)  # infographic design runs next to the streamed text
MAX_TURNS = 8  # turns kept on screen (in the browser session only; never stored, never sent to the model)

# Contact rows as shown in the app's help sheet (screenshot provided by the team). Verify before the demo.
CONTACTS = [
    ("Kundencenter", "Mo–Fr, 8–18 Uhr", "0844 277 277", "tel:+41844277277"),
    ("Medizinische Beratung 24/7", "", "+41 58 277 77 77", "tel:+41582777777"),
]
CHIPS = [
    "Was ist der Unterschied zwischen Franchise und Selbstbehalt?",
    "Franchise 300 Franken, Rechnung 1000 Franken: was zahle ich?",
    "Welche Franchise passt zu mir?",
]
SAMPLE_BILLS = {
    "📄 Beispielrechnung Anna": "synthetic_leistungsabrechnung.pdf",
    "📄 Beispielrechnung Lea": "synthetic_leistungsabrechnung_v2.pdf",
}
REJECTED = {
    "not_supported": "Diese Datei kann ich nicht lesen. Bitte ein Foto (JPG/PNG) oder ein PDF verwenden.",
    "too_long": "Das PDF ist zu lang (max. 5 Seiten).",
}
PHOTO_NOTE = ("Fotos werden **lokal** gelesen (Texterkennung), Namen, Versichertennummer und Adresse werden "
              "entfernt, bevor die KI den Text sieht, und nichts wird gespeichert. Am liebsten mit einer "
              "Beispielrechnung oder erfundenen Daten ausprobieren.")
PROTO = '<div class="proto">Prototyp · CSS-Challenge · keine offizielle CSS-App · keine echten Daten eingeben</div>'

WELCOME = (
    '<div class="msg bot"><div class="welcome">👋 <b>Grüezi!</b> Ich erkläre Ihnen die Schweizer Grundversicherung: '
    "Franchise, Selbstbehalt, Prämien und Rechnungen, mit Quellen. Sprechen oder schreiben Sie Ihre Frage, "
    "auf Deutsch, Schweizerdeutsch oder Französisch.<br><br>🔒 Bitte keine Versichertennummer oder "
    "Gesundheitsdaten nennen. Keine medizinische Beratung. <b>Im Notfall: 144.</b></div></div>"
)


def home_html() -> str:
    rows = "".join(
        f'<a class="row" href="{href}"><div><div class="t">{t} '
        f'{f"<small>({sub})</small>" if sub else ""}</div><div class="s">{num}</div></div>'
        f'<span class="chev">›</span></a>' for t, sub, num, href in CONTACTS)
    return (PROTO + '<div class="home-top"><span class="qmark">?</span></div>'
            '<div class="home-hero"><div class="mark">🩺</div><h1>Willkommen</h1>'
            '<p>Fragen zur Krankenversicherung? Wir helfen.</p></div>'
            f'<div class="sheet"><h2>Wir sind für Sie da</h2>{rows}</div>')


HOME_NOTE = ('<div class="home-note">Der KI-Assistent gibt allgemeine Informationen mit Quellen (Apertus v1.5, '
             "Schweizer Open-Source-Sprachmodell). Keine persönliche oder medizinische Beratung.</div>")


def chat_head_html() -> str:
    asr = "Spracherkennung: ElevenLabs" if settings.asr_backend == "elevenlabs" else "Spracherkennung: lokal"
    return (f'<div style="display:flex;align-items:center"><span class="avatar">AI</span><div>'
            f'<div class="head-title">KI-Assistent</div><div class="head-sub">Apertus v1.5 · {asr} · Prototyp</div>'
            "</div></div>")


def _user_bubble(text: str, note: str = "") -> str:
    small = f"<small>{html.escape(note)}</small>" if note else ""
    return f'<div class="msg user"><div class="bubble">{html.escape(text)}{small}</div></div>'


def _bot(inner: str) -> str:
    return f'<div class="msg bot">{inner}</div>'


def _visual_html(a, future=None) -> str:
    from .infographic import placeholder, svg_block, to_svg

    if a.visual:
        return svg_block(to_svg(a.visual))
    if future is not None and future.done():
        return svg_block(to_svg(future.result()))
    return placeholder()


def _log(turns: list[str], current: str = "") -> str:
    return WELCOME + "".join(turns) + current


def _buttons(suggestions: list[str]):
    import gradio as gr

    s = (suggestions or [])[:3]
    return [gr.update(value=s[i], visible=True) if i < len(s) else gr.update(visible=False) for i in range(3)]


def respond(audio_path: str | None, typed: str, file_obj, image_path: str | None, turns: list[str] | None, conv=None):
    """Generator: chat log, turns state, 3 follow-ups, then cleared audio, file and text box."""
    import gradio as gr

    from .conversation import Conversation, respond_stream
    from .pipeline import answer_stream, make_visual
    from .render import answer_card

    turns = list(turns or [])
    # Inputs are cleared once, when the question is taken. Later updates leave them alone, so text the
    # user starts typing while an answer is still streaming is not wiped.
    cleared = [False]
    hidden = [gr.update(visible=False)] * 3

    def inputs_update():
        if cleared[0]:
            return [gr.update(), gr.update(), gr.update(), gr.update()]
        cleared[0] = True
        return [gr.update(value=None), gr.update(value=None), gr.update(value=None),
                gr.update(value="")]  # audio, file, photo, text box
    question, note = (typed or "").strip(), ""
    doc_path = (getattr(file_obj, "name", None) or file_obj) if file_obj else image_path

    def out(log, buttons=hidden):
        # the 3 starter chips disappear after the first question; the follow-ups replace them
        return [log, turns, *buttons, *inputs_update(), *[gr.update(visible=False)] * len(CHIPS)]

    if audio_path:
        from .asr import transcribe

        yield out(_log(turns, _user_bubble("🎤 …") + _bot(
            '<div class="visual skeleton"><div class="pulse">🎤 Ich höre zu…</div></div>')))
        with _asr_lock:
            t = transcribe(audio_path)
        question, note = t.text, f"🎤 gesprochen · {t.language}"

    doc = None
    if doc_path:
        from .documents import DocumentRejected, read_document

        yield out(_log(turns, _user_bubble("📄 …") + _bot(
            '<div class="visual skeleton"><div class="pulse">📄 Dokument wird gelesen…</div></div>')))
        try:
            with _ocr_lock:
                doc = read_document(doc_path)
            note = (note + " · " if note else "") + f"📄 {doc.name}"
        except DocumentRejected as e:  # unsupported file or too long
            turns.append(_user_bubble("📄 Dokument") + _bot(
                '<div class="card"><p>' + REJECTED.get(str(e), REJECTED["not_supported"]) + "</p></div>"))
            yield out(_log(turns))
            return
        except Exception as e:  # broken file
            turns.append(_user_bubble("📄 Dokument") + _bot(
                f'<div class="card"><p>Das PDF konnte nicht gelesen werden ({type(e).__name__}).</p></div>'))
            yield out(_log(turns))
            return

    if not question and not doc:
        yield out(_log(turns))
        return

    future, a = None, None
    stream = answer_stream(question, doc=doc) if doc else respond_stream(conv or Conversation(), question)
    for a in stream:
        if future is None and not a.visual:
            future = _pool.submit(make_visual, a)  # Apertus designs the picture while the text streams
        vis = _visual_html(a, future) if (a.visual or future) else ""
        yield out(_log(turns, _user_bubble(a.question, note) + _bot(vis + answer_card(a, streaming=True))))
    if future is not None:
        try:
            future.result(timeout=30)
        except Exception:
            pass
    if a is not None and not a.visual:
        make_visual(a)  # fallback picture if the design call failed or timed out
    turns.append(_user_bubble(a.question, note) + _bot(_visual_html(a) + answer_card(a)))
    turns = turns[-MAX_TURNS:]
    yield out(_log(turns), _buttons(a.suggestions))


def calculator_view(franchise, bill, used, child):
    """Interactive 'what if' calculator: picture + bar + steps, recomputed on every change (no LLM)."""
    from .calculator import split_bill
    from .infographic import svg_block, to_svg, visual_for_split
    from .render import cap_meter, cost_bar, steps

    franchise = float(franchise or 0)
    s = split_bill(float(bill or 0), franchise, min(float(used or 0), franchise), 0.0, "child" if child else "adult")
    card = '<div class="card">' + cost_bar(s) + steps(s) + cap_meter(s) + "</div>"
    return svg_block(to_svg(visual_for_split(s, "de")), "rechnung.svg"), card


# Scroll the newest question into view whenever the chat log changes (plain DOM, no framework).
HEAD = """<script>
new MutationObserver(() => {
  const log = document.querySelector('#chatlog'); if (!log) return;
  const users = log.querySelectorAll('.msg.user'); const last = users[users.length - 1];
  if (last && last.dataset.seen !== '1') { last.dataset.seen = '1'; last.scrollIntoView({behavior: 'smooth', block: 'start'}); }
}).observe(document.documentElement, {childList: true, subtree: true});
</script>"""


def build():
    import gradio as gr

    with gr.Blocks(title="KI-Assistent Krankenversicherung (Prototyp)", delete_cache=(300, 600)) as demo:
        from .conversation import Conversation

        turns = gr.State([])
        conv = gr.State(Conversation())
        with gr.Column(elem_id="phone"):
            # ---------------- screen 1: app start with the help sheet ----------------
            with gr.Column(visible=True, elem_id="home") as home:
                gr.HTML(home_html())
                open_ai = gr.Button("🤖  KI-Assistent: Fragen zu Franchise & Co.   ›", elem_id="ai-row")
                gr.HTML(HOME_NOTE)
            # ---------------- screen 2: the chat ----------------
            with gr.Column(visible=False, elem_id="chat") as chat:
                with gr.Row(elem_id="chat-head"):
                    back = gr.Button("‹", elem_id="back")
                    gr.HTML(chat_head_html())
                gr.HTML(PROTO)
                log = gr.HTML(_log([]), elem_id="chatlog")
                with gr.Column(elem_classes="followups", elem_id="chips"):
                    follow = [gr.Button(visible=False, size="sm") for _ in range(3)]
                    starters = [gr.Button(c, size="sm") for c in CHIPS]
                with gr.Row(elem_id="composer"):
                    typed = gr.Textbox(show_label=False, placeholder="Frage schreiben …", lines=1, max_lines=4,
                                       container=False, scale=8)
                    send = gr.Button("➤", elem_id="send", scale=1)
                with gr.Column(elem_id="tools"):
                    with gr.Accordion("🎤 Sprechen", open=False):
                        audio = gr.Audio(sources=["microphone", "upload"], type="filepath", show_label=False)
                    with gr.Accordion("📷 Foto einer Rechnung", open=False):
                        gr.Markdown(PHOTO_NOTE)
                        image = gr.Image(sources=["upload", "webcam"], type="filepath", show_label=False,
                                         height=260)
                        photo_send = gr.Button("Foto erklären lassen", size="sm", elem_classes="app-primary")
                    with gr.Accordion("📄 Beispielrechnung erklären lassen", open=False):
                        gr.Markdown("Synthetische Abrechnungen der Challenge, keine echten Daten. "
                                    "Optional zuerst eine Frage eintippen, z. B. *Warum zahle ich beim Labor nur "
                                    "einen Teil?*")
                        samples = [gr.Button(label, size="sm") for label in SAMPLE_BILLS]
                        file = gr.File(label="…oder eigenes PDF oder Bild hochladen",
                                       file_types=[".pdf", "image"], type="filepath")
                    with gr.Accordion("🧮 Selbst rechnen", open=False):
                        f_dd = gr.Dropdown([0, 100, 200, 300, 400, 500, 600, 1000, 1500, 2000, 2500], value=300,
                                           label="Franchise (CHF)")
                        child = gr.Checkbox(label="Kind (Selbstbehalt max. CHF 350)")
                        bill_s = gr.Slider(0, 10000, value=1000, step=50, label="Rechnungsbetrag (CHF)")
                        used_s = gr.Slider(0, 2500, value=0, step=50, label="Franchise dieses Jahr schon bezahlt")
                        calc_visual = gr.HTML()
                        calc_card = gr.HTML()

        # navigation between the two screens
        open_ai.click(lambda: (gr.update(visible=False), gr.update(visible=True)), None, [home, chat])
        back.click(Conversation, None, conv)  # leaving the chat forgets the remembered amounts
        back.click(lambda: (gr.update(visible=True), gr.update(visible=False)), None, [home, chat])

        inputs = [audio, typed, file, image, turns, conv]
        outputs = [log, turns, *follow, audio, file, image, typed, *starters]
        # "always_last": a question sent while the previous answer is still streaming is queued and
        # answered next (Gradio's default would silently drop the click).
        queued = dict(trigger_mode="always_last")
        send.click(respond, inputs, outputs, **queued)
        typed.submit(respond, inputs, outputs, **queued)
        audio.stop_recording(respond, inputs, outputs, **queued)  # answer as soon as the recording stops
        photo_send.click(respond, inputs, outputs, **queued)
        for b in [*follow, *starters]:  # a suggestion is asked right away
            b.click(lambda q: q, b, typed, **queued).then(respond, inputs, outputs)
        for b, name in zip(samples, SAMPLE_BILLS.values()):
            b.click(lambda n=name: str(ROOT / "data" / n), None, file).then(respond, inputs, outputs)
        for c in (f_dd, bill_s, used_s, child):
            c.change(calculator_view, [f_dd, bill_s, used_s, child], [calc_visual, calc_card])
        demo.load(calculator_view, [f_dd, bill_s, used_s, child], [calc_visual, calc_card])
    return demo


def launch(share: bool = False, public_url: str | None = None) -> None:
    try:
        import gradio  # noqa: F401
    except ImportError as e:
        raise RuntimeError("The demo UI needs the 'ui' extra: uv sync --extra ui --extra voice") from e
    from .llm import validate_models
    from .pipeline import index
    from .qr import make_qr

    validate_models()
    index()  # load the corpus now, not on the first visitor's request
    demo = build()
    demo.queue(default_concurrency_limit=settings.concurrency, max_size=64)
    _, local_url, share_url = demo.launch(
        server_name=settings.host, server_port=settings.port, share=share, prevent_thread_lock=True,
        css=CSS, head=HEAD_STYLE + HEAD,
    )
    url = public_url or share_url or local_url
    print(f"\nDemo URL: {url}")
    if public_url or share_url:
        make_qr(url, ROOT / "demo_qr.png")
    else:
        print("Local only. Use --share (or a tunnel + --public-url) to reach it from phones.")
    demo.block_thread()
