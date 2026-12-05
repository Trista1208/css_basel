/* Embed script for a customer portal (e.g. myCSS): one <script src=".../widget.js" defer></script>.
 *
 * Adds an "assistance" launcher at the bottom right. Its help menu keeps the portal's existing
 * channels (contact centre, medical advice) and adds the voice assistant, which opens as a panel
 * (an iframe of /assistant) or full screen on small screens. No portal data is read or sent:
 * the assistant only gets what the user types or says in it.
 *
 * Options as data attributes on the script tag:
 *   data-lang="de|fr|it|en"      language of the launcher and the assistant (default: <html lang>)
 *   data-open="true"             open the assistant right away (demo)
 *   data-mascot="2d"             keep the flat SVG penguin (no WebGL / three.js download)
 *   data-hide-on="/login,/pay*"  the portal decides: no launcher on these paths (* = prefix)
 *   data-start="tab"             start tucked away as a small side tab (e.g. on busy pages)
 *   data-bottom="90"             lift the launcher (px), e.g. above a portal's own help button
 *
 * Visitors can tuck the launcher away themselves (× on the button); it becomes a small "Claris" tab at
 * the right edge and stays tucked on the portal's other pages until they bring it back.
 * JavaScript API for the portal: window.Claris.hide() / .tuck() / .show() / .open() / .setLang("fr")
 * Visitors can also switch the language in the help menu (De · Fr · It · En); the choice is remembered.
 */
(function () {
  "use strict";
  var script = document.currentScript;
  var base = new URL(script.src).origin;
  var LANG_KEY = "claris-lang", chosen = null;
  try { chosen = localStorage.getItem(LANG_KEY); } catch (e) {}
  var lang = (chosen || script.dataset.lang || document.documentElement.lang || "de").slice(0, 2);
  // Only an explicit choice decides the answer language; the default "de" must not (a French question from someone
  // who never picked a language was answered in German).
  var picked = !!chosen || script.dataset.langPicked === "1";

  var TEXTS = {
    de: { voice: "Vollbild-Gespräch", voiceSub: "Mit Claris oder Claus sprechen · grosse Ansicht", hide: "Ausblenden", back: "Claris wieder anzeigen", launchSub: "CSTwins & unser Team helfen", tease: "Hoi! Wir sind <b>Claris &amp; Claus</b>, die <b>CSTwins</b> 🐧🐧 Fragen zu Franchise oder Selbstbehalt? Wir erklären es Ihnen.", assist: "Brauchen Sie Hilfe?", help: "Hilfe erhalten", bot: "CSTwins fragen", botSub: "Claris & Claus erklären Franchise & Selbstbehalt · sprechen oder tippen", with: "Mit %s sprechen", twinHi: "Hoi!", twinHi2: "Grüezi!", beta: "Beta",
          contact: "Kundencenter", contactSub: "0844 277 277 anrufen", med: "Medizinische Beratung 24 h", medSub: "+41 58 277 77 77 anrufen", close: "Schliessen" },
    fr: { voice: "Conversation plein écran", voiceSub: "Parler avec Claris ou Claus · grand affichage", hide: "Masquer", back: "Réafficher Claris", launchSub: "CSTwins & notre équipe vous aident", tease: "Salut ! Nous sommes <b>Claris &amp; Claus</b>, les <b>CSTwins</b> 🐧🐧 Des questions sur la franchise ou la quote-part ? On vous explique.", assist: "Besoin d'aide ?", help: "Obtenir de l'aide", bot: "Demander à CSTwins", botSub: "Claris & Claus expliquent franchise et quote-part · parler ou écrire", with: "Parler avec %s", twinHi: "Salut !", twinHi2: "Bonjour !", beta: "Bêta",
          contact: "Service clientèle", contactSub: "Appeler le 0844 277 277", med: "Conseil médical 24 h/24", medSub: "Appeler le +41 58 277 77 77", close: "Fermer" },
    it: { voice: "Conversazione a schermo intero", voiceSub: "Parlare con Claris o Claus · vista grande", hide: "Nascondi", back: "Mostra di nuovo Claris", launchSub: "CSTwins & il nostro team aiutano", tease: "Ciao! Siamo <b>Claris &amp; Claus</b>, i <b>CSTwins</b> 🐧🐧 Domande su franchigia o aliquota? Le spieghiamo noi.", assist: "Serve aiuto?", help: "Ottenere aiuto", bot: "Chiedi a CSTwins", botSub: "Claris & Claus spiegano franchigia e aliquota · parlare o scrivere", with: "Parlare con %s", twinHi: "Ciao!", twinHi2: "Salve!", beta: "Beta",
          contact: "Servizio clienti", contactSub: "Chiamare lo 0844 277 277", med: "Consulenza medica 24 h", medSub: "Chiamare il +41 58 277 77 77", close: "Chiudi" },
    en: { voice: "Full-screen conversation", voiceSub: "Talk to Claris or Claus · big view", hide: "Hide", back: "Show Claris again", launchSub: "CSTwins & our team can help", tease: "Hi! We're <b>Claris &amp; Claus</b>, the <b>CSTwins</b> 🐧🐧 Questions about your deductible or co-payment? We'll explain.", assist: "Do you need assistance?", help: "Get help", bot: "Ask CSTwins", botSub: "Claris & Claus explain deductible & co-payment · speak or type", with: "Talk to %s", twinHi: "Hi!", twinHi2: "Hello!", beta: "Beta",
          contact: "Contact centre", contactSub: "Call 0844 277 277", med: "24-hr medical advice", medSub: "Call +41 58 277 77 77", close: "Close" }
  };
  if (!TEXTS[lang]) lang = "de";
  var T = TEXTS[lang];

  var css = [
    ".vb-launch{position:fixed;right:28px;bottom:var(--vb-b,24px);z-index:2147483000;display:flex;align-items:center;gap:12px;border:0;cursor:pointer;",
    "padding:8px 22px 8px 8px;border-radius:40px;color:#fff;font:600 16px/1.2 system-ui,-apple-system,'Segoe UI',sans-serif;letter-spacing:.01em;",
    "background:linear-gradient(135deg,#00A5DF 0%,#0077b6 100%);box-shadow:0 10px 28px rgba(0,119,182,.35),inset 0 1px 0 rgba(255,255,255,.25);",
    "transition:transform .18s ease,box-shadow .18s ease}",
    ".vb-launch:hover{transform:translateY(-2px);box-shadow:0 14px 34px rgba(0,119,182,.45),inset 0 1px 0 rgba(255,255,255,.25)}",
    ".vb-launch:focus-visible{outline:3px solid #9fdcf5;outline-offset:3px}",
    ".vb-launch[aria-expanded=true]{background:linear-gradient(135deg,#0090c8,#005f92)}",
    ".vb-launch small{display:block;font-weight:400;font-size:12px;opacity:.9;margin-top:2px}",
    ".vb-face{position:relative;width:52px;height:52px;border-radius:50%;background:#fff;display:grid;place-items:center;overflow:hidden;flex:none;",
    "box-shadow:0 0 0 3px rgba(255,255,255,.35)}",
    ".vb-face::before{content:'';position:absolute;inset:-6px;border-radius:50%;border:2px solid rgba(255,255,255,.6);animation:vb-ring 2.6s ease-out infinite}",
    "@keyframes vb-ring{0%{transform:scale(.85);opacity:.9}100%{transform:scale(1.35);opacity:0}}",
    ".vb-face img{width:46px;height:46px;display:block}",
    ".vb-face.has3d{overflow:visible}",
    ".vb-stage{position:absolute;left:-36px;top:-44px;width:124px;height:104px;pointer-events:none}",
    ".vb-tease{position:fixed;right:34px;bottom:calc(var(--vb-b,24px) + 72px);z-index:2147483000;max-width:240px;background:#fff;color:#0b2a5b;border-radius:16px 16px 4px 16px;",
    "padding:12px 34px 12px 14px;font:14px/1.4 system-ui,-apple-system,'Segoe UI',sans-serif;box-shadow:0 10px 30px rgba(11,42,91,.18);",
    "opacity:0;transform:translateY(8px);transition:opacity .3s,transform .3s;pointer-events:none}",
    ".vb-tease.on{opacity:1;transform:none;pointer-events:auto;cursor:pointer}",
    ".vb-tease b{color:#0077b6}",
    ".vb-tease button{position:absolute;right:6px;top:6px;border:0;background:none;color:#5a6880;font-size:16px;cursor:pointer;width:24px;height:24px;border-radius:50%}",
    ".vb-x{position:fixed;right:18px;bottom:calc(var(--vb-b,24px) + 50px);z-index:2147483001;width:26px;height:26px;border-radius:50%;border:0;cursor:pointer;",
    "background:#fff;color:#0b2a5b;font:600 16px/26px system-ui,sans-serif;box-shadow:0 2px 8px rgba(11,42,91,.25);opacity:0;transform:scale(.8);",
    "transition:opacity .15s,transform .15s}",
    ".vb-x.on,.vb-x:focus-visible{opacity:1;transform:none}.vb-x:hover{background:#eef6fc}",
    "@media (hover:none){.vb-x{opacity:1;transform:none}}",
    ".vb-tab{position:fixed;right:0;bottom:120px;z-index:2147483000;display:flex;flex-direction:column;align-items:center;gap:4px;border:0;cursor:pointer;",
    "padding:8px 6px 10px 8px;border-radius:16px 0 0 16px;color:#fff;font:600 12px/1 system-ui,-apple-system,'Segoe UI',sans-serif;",
    "background:linear-gradient(160deg,#00A5DF,#0077b6);box-shadow:0 6px 18px rgba(0,119,182,.35);transform:translateX(110%);transition:transform .25s ease}",
    ".vb-tab.on{transform:none}.vb-tab:hover{padding-right:12px}",
    ".vb-tab img{width:30px;height:30px;border-radius:50%;background:#fff}",
    ".vb-launch.away{transform:translateX(140%);opacity:0;pointer-events:none}",
    ".vb-launch{transition:transform .25s ease,opacity .25s ease,box-shadow .18s ease}",
    "@media (prefers-reduced-motion:reduce){.vb-launch,.vb-tease,.vb-tab,.vb-x{transition:none}.vb-face::before{animation:none;opacity:0}}",
    ".vb-dim{position:fixed;inset:0;background:rgba(15,23,42,.28);z-index:2147482998;display:none}",
    ".vb-menu{position:fixed;right:28px;bottom:calc(var(--vb-b,24px) + 76px);z-index:2147482999;width:300px;background:#fff;border-radius:10px;",
    "box-shadow:0 12px 40px rgba(15,23,42,.22);font:15px/1.35 system-ui,-apple-system,'Segoe UI',sans-serif;color:#0b2a5b;overflow:hidden;display:none}",
    ".vb-menu h2{font-size:18px;font-weight:500;margin:0;padding:18px 18px 14px;border-bottom:1px solid #e6eaf0;display:flex;align-items:center;gap:8px}",
    ".vb-langs{margin-left:auto;display:flex;gap:2px}.vb-langs button{border:0;background:none;cursor:pointer;font:500 13px/1 system-ui,sans-serif;color:#51607a;",
    "width:30px;height:30px;border-radius:50%}.vb-langs button:hover{background:#f0f3f8}.vb-langs button[aria-pressed=true]{background:#e6eaf2;color:#0b2a5b;font-weight:700}",
    ".vb-item{display:flex;align-items:center;gap:12px;width:100%;text-align:left;padding:14px 18px;border:0;border-bottom:1px solid #e6eaf0;",
    "background:#fff;color:inherit;font:inherit;text-decoration:none;cursor:pointer}",
    ".vb-item:last-child{border-bottom:0}.vb-item:hover{background:#f5f7fb}",
    ".vb-item b{font-weight:600;display:block}.vb-item small{color:#51607a;font-size:13px}",
    ".vb-item .vb-chev{margin-left:auto;color:#51607a}",
    ".vb-item.vb-bot{position:relative;margin:10px;width:calc(100% - 20px);border:0;border-radius:14px;padding:14px 14px 14px 12px;color:#fff;overflow:hidden;",
    "background:linear-gradient(120deg,#00A5DF 0%,#0077b6 55%,#0b2a5b 100%);box-shadow:0 8px 22px rgba(0,119,182,.35);transition:transform .15s,box-shadow .15s}",
    ".vb-item.vb-bot:hover{background:linear-gradient(120deg,#12b3ea 0%,#0a82c2 55%,#123a75 100%);transform:translateY(-1px);box-shadow:0 12px 28px rgba(0,119,182,.45)}",
    ".vb-item.vb-bot::before{content:'';position:absolute;right:-30px;top:-40px;width:120px;height:120px;border-radius:50%;background:rgba(255,255,255,.10)}",
    ".vb-item.vb-bot::after{content:'';position:absolute;right:40px;bottom:-50px;width:90px;height:90px;border-radius:50%;background:rgba(255,255,255,.07)}",
    ".vb-item.vb-bot small{color:rgba(255,255,255,.88)}.vb-item.vb-bot .vb-chev{color:#fff;font-size:20px}",
    ".vb-item.vb-bot .vb-tag{background:rgba(255,255,255,.22);color:#fff}",
    ".vb-wm{font-weight:800;letter-spacing:.2px}.vb-wm i{font-style:normal;font-weight:800;background:#fff;color:#0077b6;border-radius:5px;padding:0 3px;margin-right:1px}",
    ".vb-duo{position:relative;flex:none;width:62px;height:44px}",
    ".vb-pick{position:absolute;bottom:0;cursor:pointer;line-height:0;transition:transform .25s}",
    ".vb-pick img{width:38px;height:38px;border-radius:50%;background:#fff;border:2px solid #fff;box-shadow:0 2px 6px rgba(11,42,91,.3);transition:border-color .2s}",
    ".vb-pick:nth-of-type(1){left:0;z-index:1;transform:rotate(-8deg)}.vb-pick:nth-of-type(2){right:0;transform:rotate(8deg)}",
    ".vb-bot:hover .vb-pick:nth-of-type(1){transform:rotate(-14deg) translateY(-3px)}.vb-bot:hover .vb-pick:nth-of-type(2){transform:rotate(14deg) translateY(-3px)}",
    ".vb-pick:hover{z-index:2}.vb-pick:hover img{border-color:#ffd166}",
    ".vb-duo s{position:absolute;top:-9px;text-decoration:none;font:700 9px/1 system-ui,sans-serif;color:#0b2a5b;background:#fff;border-radius:7px;padding:3px 5px;",
    "opacity:0;transform:translateY(4px) scale(.8);transition:opacity .2s,transform .2s;white-space:nowrap;z-index:3;pointer-events:none}",
    ".vb-duo s:nth-of-type(1){left:-6px}.vb-duo s:nth-of-type(2){right:-8px;transition-delay:.12s}",
    ".vb-bot:hover .vb-duo s,.vb-bot:focus-visible .vb-duo s{opacity:1;transform:none}",
    "@media (prefers-reduced-motion:reduce){.vb-item.vb-bot,.vb-pick,.vb-duo s{transition:none}}",
    ".vb-ico{flex:none;width:34px;height:34px;border-radius:50%;background:#1d5fbf;color:#fff;display:grid;place-items:center}",
    ".vb-ico svg{width:18px;height:18px}",
    ".vb-ico-v{background:linear-gradient(135deg,#00A5DF,#0b2a5b)}",
    ".vb-ico-p{background:#fff;border:2px solid #00A5DF;overflow:hidden}.vb-ico-p img{width:32px;height:32px}",
    ".vb-tag{display:inline-block;margin-left:6px;padding:1px 6px;border-radius:6px;background:#dbe8fb;color:#1d4f9a;font-size:11px;font-weight:600;vertical-align:1px}",
    ".vb-panel{position:fixed;right:24px;bottom:24px;z-index:2147483001;width:420px;height:min(720px,calc(100vh - 48px));",
    "border:0;border-radius:14px;box-shadow:0 18px 60px rgba(15,23,42,.30);background:#fff;display:none}",
    ".vb-panel.vb-full{inset:0;right:0;bottom:0;width:100vw;height:100vh;max-width:none;border-radius:0}",
    "@media (max-width:560px){.vb-panel{inset:0;width:100vw;height:100%;max-width:100vw;border-radius:0}.vb-menu{left:12px;right:12px;width:auto}}"
  ].join("");
  var lift = parseInt(script.dataset.bottom, 10);
  if (lift > 0 && lift < 400) css = ":root{--vb-b:" + lift + "px}" + css;
  var style = document.createElement("style");
  style.textContent = css;
  document.head.appendChild(style);

  var mascot = '<img src="' + base + '/static/penguin-head.svg" alt="" width="40" height="40">';
  // The pair Claris & Claus ("CSTwins": C-S like CSS). Speech bubbles pop up on hover.
  // Each face is its own choice: tap Claris or Claus to talk to that penguin.
  var duo = ["claris", "claus"].map(function (p) {
    var n = p === "claris" ? "Claris" : "Claus";
    return '<span class="vb-pick" data-pal="' + p + '" title="' + T.with.replace("%s", n) + '"><img src="' + base + "/static/penguin-" + p +
      '.svg" alt="' + n + '" width="38" height="38"></span>';
  }).join("") + "<s>" + T.twinHi + "</s><s>" + T.twinHi2 + "</s>";
  function wordmark(t) { return t.replace("CSTwins", '<span class="vb-wm"><i>CS</i>Twins</span>'); }
  var phone = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"><path d="M5 4h3l2 5-2.5 1.5a11 11 0 0 0 6 6L15 14l5 2v3a2 2 0 0 1-2 2A16 16 0 0 1 3 6a2 2 0 0 1 2-2"/></svg>';
  var mic = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><rect x="9" y="3" width="6" height="11" rx="3"/><path d="M5 11a7 7 0 0 0 14 0M12 18v3"/></svg>';

  var dim = document.createElement("div");
  dim.className = "vb-dim";
  var launch = document.createElement("button");
  launch.className = "vb-launch";
  launch.type = "button";
  launch.setAttribute("aria-expanded", "false");
  launch.setAttribute("aria-haspopup", "menu");
  launch.innerHTML = '<span class="vb-face">' + mascot + "</span><span>" + T.assist + "<small>" + T.launchSub + "</small></span>";

  // Small greeting bubble above the button, once per visit, until the user opens the menu.
  var tease = document.createElement("div");
  tease.className = "vb-tease";
  tease.setAttribute("role", "status");
  tease.innerHTML = T.tease + '<button type="button" aria-label="' + T.close + '">×</button>';
  tease.addEventListener("click", function (e) {
    tease.classList.remove("on");
    if (e.target.tagName !== "BUTTON") openBot();   // the bubble itself opens Claris directly
  });

  // Tuck away: a small × on the launcher; the side tab brings it back.
  var hideBtn = document.createElement("button");
  hideBtn.className = "vb-x"; hideBtn.type = "button"; hideBtn.textContent = "×";
  hideBtn.setAttribute("aria-label", T.hide); hideBtn.title = T.hide;
  var tab = document.createElement("button");
  tab.className = "vb-tab"; tab.type = "button"; tab.setAttribute("aria-label", T.back); tab.title = T.back;
  tab.innerHTML = mascot + "<span>Claris</span>";
  tab.tabIndex = -1;

  var menu = document.createElement("div");
  menu.className = "vb-menu";
  menu.setAttribute("role", "menu");
  menu.innerHTML =
    "<h2>" + T.help + '<span class="vb-langs" role="group" aria-label="Sprache · Langue · Lingua · Language">' +
    ["de", "fr", "it", "en"].map(function (l) {
      return '<button type="button" data-lang="' + l + '" aria-pressed="' + (l === lang) + '" lang="' + l + '">' + l.charAt(0).toUpperCase() + l.charAt(1) + "</button>";
    }).join("") + "</span></h2>" +
    '<button class="vb-item vb-bot" role="menuitem" data-open-bot><span class="vb-duo">' + duo + "</span><span><b>" + wordmark(T.bot) +
    '<span class="vb-tag">' + T.beta + "</span></b><small>" + T.botSub + '</small></span><span class="vb-chev">›</span></button>' +
    '<button class="vb-item" role="menuitem" data-open-voice><span class="vb-ico vb-ico-v">' + phone + "</span><span><b>" + T.voice + "</b><small>" + T.voiceSub +
    '</small></span><span class="vb-chev">›</span></button>' +
    '<a class="vb-item" role="menuitem" href="tel:+41844277277"><span><b>' + T.contact + "</b><small>" + T.contactSub +
    '</small></span><span class="vb-chev">›</span></a>' +
    '<a class="vb-item" role="menuitem" href="tel:+41582777777"><span><b>' + T.med + "</b><small>" + T.medSub +
    '</small></span><span class="vb-chev">›</span></a>';

  var panel = document.createElement("iframe");
  panel.className = "vb-panel";
  panel.setAttribute("aria-label", T.bot);
  panel.allow = "microphone; autoplay";

  function setMenu(open) {
    if (open) tease.classList.remove("on");
    menu.style.display = open ? "block" : "none";
    dim.style.display = open ? "block" : "none";
    launch.setAttribute("aria-expanded", String(open));
  }
  var VER = "18";
  function assistantUrl(voice, pal) {
    return base + "/assistant?lang=" + encodeURIComponent(lang) + (picked ? "&picked=1" : "") + "&embedded=1&v=" + VER + (voice ? "&voice=1" : "") + (pal ? "&pal=" + pal : "");
  }
  function openBot(voice, pal) {
    setMenu(false);
    var url = assistantUrl(voice === true, pal);
    if (pal && panel.src && panel.src.indexOf("v=" + VER) !== -1 && panel.contentWindow) panel.contentWindow.postMessage({ type: "vb-pal", pal: pal }, base);
    // An already-open panel keeps its old page until the address changes, so a new version reloads once.
    if (!panel.src || panel.src.indexOf("v=" + VER) === -1) panel.src = url;
    else if (voice === true && panel.contentWindow) panel.contentWindow.postMessage({ type: "vb-voice" }, base);
    panel.style.display = "block";
    launch.style.display = "none";
    hideBtn.style.display = "none";
    tease.classList.remove("on");
  }
  function closeBot() {
    panel.style.display = "none";
    launch.style.display = "";
    if (!launch.classList.contains("away")) { hideBtn.style.display = ""; launch.focus(); }
  }

  var KEY = "claris-tucked";
  function store(v) { try { v ? localStorage.setItem(KEY, "1") : localStorage.removeItem(KEY); } catch (e) {} }
  function tucked() { try { return localStorage.getItem(KEY) === "1"; } catch (e) { return false; } }
  function tuck(remember) {
    setMenu(false);
    tease.classList.remove("on");
    launch.classList.add("away"); launch.tabIndex = -1;
    hideBtn.style.display = "none";
    tab.classList.add("on"); tab.tabIndex = 0;
    if (remember) store(true);
  }
  function untuck() {
    launch.classList.remove("away"); launch.tabIndex = 0;
    hideBtn.style.display = "";
    tab.classList.remove("on"); tab.tabIndex = -1;
    store(false);
    if (penguin) penguin.wave();
  }
  var peek = 0;
  function showX(on) { clearTimeout(peek); if (on) hideBtn.classList.add("on"); else peek = setTimeout(function () { hideBtn.classList.remove("on"); }, 400); }
  launch.addEventListener("mouseenter", function () { showX(true); });
  launch.addEventListener("mouseleave", function () { showX(false); });
  hideBtn.addEventListener("mouseenter", function () { showX(true); });
  hideBtn.addEventListener("mouseleave", function () { showX(false); });
  hideBtn.addEventListener("click", function () { tuck(true); tab.focus(); });
  tab.addEventListener("click", function () { untuck(); launch.focus(); });

  // The portal decides per page: no launcher at all on matching paths.
  function hiddenHere() {
    var rules = (script.dataset.hideOn || "").split(",").map(function (r) { return r.trim(); }).filter(Boolean);
    var path = location.pathname;
    return rules.some(function (r) { return r.slice(-1) === "*" ? path.indexOf(r.slice(0, -1)) === 0 : path === r; });
  }

  launch.addEventListener("click", function () { setMenu(menu.style.display !== "block"); });
  dim.addEventListener("click", function () { setMenu(false); });
  menu.querySelector("[data-open-bot]").addEventListener("click", function (e) {
    var pick = e.target.closest && e.target.closest(".vb-pick");
    openBot(false, pick ? pick.dataset.pal : null);
  });
  menu.querySelector("[data-open-voice]").addEventListener("click", function () { openBot(true); });
  [].forEach.call(menu.querySelectorAll(".vb-langs button"), function (b) {
    b.addEventListener("click", function (e) { e.stopPropagation(); setLang(b.dataset.lang, true); });
  });
  document.addEventListener("keydown", function (e) {
    if (e.key !== "Escape") return;
    setMenu(false);
    // Esc pressed on the page (not inside the panel) also leaves full screen.
    if (panel.classList.contains("vb-full") && panel.contentWindow) panel.contentWindow.postMessage({ type: "vb-exitfull" }, base);
  });
  window.addEventListener("message", function (e) {
    if (e.origin !== base || !e.data) return;
    if (e.data.type === "vb-close") closeBot();
    if (e.data.type === "vb-full") panel.classList.toggle("vb-full", !!e.data.on);
    // The language was changed inside the panel: remember it and let the page mark the same language.
    if (e.data.type === "vb-lang" && TEXTS[e.data.lang]) {
      try { localStorage.setItem(LANG_KEY, e.data.lang); } catch (err) {}
      try { document.dispatchEvent(new CustomEvent("claris-lang", { detail: e.data.lang })); } catch (err) {}
    }
  });

  // 3D penguin on the launcher (loaded after the page; the SVG stays if WebGL is missing).
  var penguin = null, waveTimer = 0;
  function mount3d() {
    import(base + "/static/penguin3d.js").then(function (mod) {
      var face = launch.querySelector(".vb-face"), stage = document.createElement("span");
      stage.className = "vb-stage"; face.appendChild(stage);
      penguin = mod.mountPenguin(stage, { scale: 0.85, interactive: true });   // bigger stage, same size: room for notes
      if (!penguin) { stage.remove(); return; }
      face.classList.add("has3d"); face.querySelector("img").style.visibility = "hidden";
      setTimeout(function () { penguin.wave(); }, 800);
      waveTimer = setInterval(function () { if (menu.style.display !== "block" && panel.style.display !== "block") penguin.wave(); }, 30000);   // in between it sings, dances, twirls …
      launch.addEventListener("mouseenter", function () { penguin.hop(); });
    }).catch(function (e) { console.warn("3D mascot not available", e); });
  }

  var mounted = false;
  function mount() {
    if (mounted || hiddenHere()) return;
    mounted = true;
    document.body.appendChild(dim);
    document.body.appendChild(menu);
    document.body.appendChild(launch);
    document.body.appendChild(tease);
    document.body.appendChild(panel);
    document.body.appendChild(hideBtn);
    document.body.appendChild(tab);
    if (tucked() || script.dataset.start === "tab") tuck(false);
    setTimeout(function () {
      if (menu.style.display !== "block" && panel.style.display !== "block" && !launch.classList.contains("away")) tease.classList.add("on");
    }, 2500);
    if (script.dataset.open === "true") openBot();
    if (script.dataset.menu === "open") { tease.classList.remove("on"); setMenu(true); }
    if (script.dataset.mascot !== "2d") (window.requestIdleCallback || setTimeout)(mount3d);
  }
  // Language switch: rebuild the widget in the new language (simplest way to change every text).
  function setLang(l, reopen) {
    l = String(l || "").slice(0, 2);
    if (!TEXTS[l] || (l === lang && !reopen)) return;
    try { localStorage.setItem(LANG_KEY, l); } catch (e) {}
    if (l === lang) return;
    unmount();
    clearInterval(waveTimer);
    var s2 = document.createElement("script");
    for (var k in script.dataset) s2.dataset[k] = script.dataset[k];
    s2.dataset.lang = l;
    if (reopen) s2.dataset.menu = "open";
    delete s2.dataset.open;
    s2.src = script.src;
    document.body.appendChild(s2);
    try { document.dispatchEvent(new CustomEvent("claris-lang", { detail: l })); } catch (e) {}
  }
  function unmount() {
    if (!mounted) return;
    mounted = false;
    [dim, menu, launch, tease, panel, hideBtn, tab].forEach(function (el) { if (el.parentNode) el.parentNode.removeChild(el); });
  }
  window.Claris = {
    hide: unmount,                                    // remove from this page (e.g. checkout, login)
    tuck: function () { if (mounted) tuck(false); }, // side tab only
    show: function () { mount(); if (mounted) untuck(); },
    open: function () { mount(); if (mounted) { untuck(); openBot(false); } },
    talk: function () { mount(); if (mounted) { untuck(); openBot(true); } },  // full-screen voice picker
    setLang: function (l) { setLang(l, false); },
    lang: lang
  };
  window.Franzi = window.Claris;  // old name, kept for pages that already call it
  if (document.body) mount(); else document.addEventListener("DOMContentLoaded", mount);
})();
