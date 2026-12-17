/* app.js - views, routing and chat controller for MindHaven. */
(function (MH) {
  const { el, $, $$, api, esc, md, toast } = MH;
  const app = $("#app");
  const S = { user: null, meta: null, conv: { id: null, title: "New conversation", messages: [] }, list: [], autoSpeak: localStorage.getItem("mh_autospeak") === "1", sending: false };

  const ICON = {
    home: '<path d="M3 11l9-8 9 8"/><path d="M5 10v10h5v-6h4v6h5V10"/>',
    chat: '<path d="M21 12a8 8 0 0 1-11.5 7.2L4 20l1.2-4.3A8 8 0 1 1 21 12z"/>',
    heart: '<path d="M20.8 5.6a5 5 0 0 0-7.1 0L12 7.3l-1.7-1.7a5 5 0 0 0-7.1 7.1L12 21.5l8.8-8.8a5 5 0 0 0 0-7.1z"/>',
    leaf: '<path d="M5 19c0-9 5-14 15-14 0 10-5 15-14 15"/><path d="M5 19c3-5 6-8 10-10"/>',
    mic: '<rect x="9" y="3" width="6" height="11" rx="3"/><path d="M5 11a7 7 0 0 0 14 0M12 18v3"/>',
    micoff: '<path d="M3 3l18 18"/><path d="M9 9v2a3 3 0 0 0 5 2M15 10V6a3 3 0 0 0-5.7-1.3"/><path d="M5 11a7 7 0 0 0 11 5.7M19 11a7 7 0 0 1-.6 2.8M12 18v3"/>',
    send: '<path d="M22 2L11 13"/><path d="M22 2l-7 20-4-9-9-4 20-7z"/>',
    copy: '<rect x="9" y="9" width="12" height="12" rx="2"/><path d="M5 15V5a2 2 0 0 1 2-2h10"/>',
    refresh: '<path d="M21 12a9 9 0 1 1-3-6.7L21 8"/><path d="M21 3v5h-5"/>',
    vol: '<path d="M11 5L6 9H3v6h3l5 4z"/><path d="M15.5 8.5a5 5 0 0 1 0 7M18.5 5.5a9 9 0 0 1 0 13"/>',
    volx: '<path d="M11 5L6 9H3v6h3l5 4z"/><path d="M22 9l-6 6M16 9l6 6"/>',
    pause: '<rect x="6" y="5" width="4" height="14" rx="1"/><rect x="14" y="5" width="4" height="14" rx="1"/>',
    play: '<path d="M7 4l13 8-13 8z"/>',
    stop: '<rect x="6" y="6" width="12" height="12" rx="2"/>',
    trash: '<path d="M4 7h16M10 11v6M14 11v6M6 7l1 13h10l1-13M9 7V4h6v3"/>',
    plus: '<path d="M12 5v14M5 12h14"/>',
    menu: '<path d="M4 6h16M4 12h16M4 18h16"/>',
    phone: '<path d="M22 16.9v3a2 2 0 0 1-2.2 2 19.8 19.8 0 0 1-8.6-3.1 19.5 19.5 0 0 1-6-6A19.8 19.8 0 0 1 2.1 4.2 2 2 0 0 1 4.1 2h3a2 2 0 0 1 2 1.7c.1 1 .4 1.9.7 2.8a2 2 0 0 1-.5 2.1L8 9.9a16 16 0 0 0 6 6l1.3-1.3a2 2 0 0 1 2.1-.4c.9.3 1.8.6 2.8.7a2 2 0 0 1 1.7 2z"/>',
    phoneoff: '<path d="M10.7 13.3a16 16 0 0 0 3 2.3l1.3-1.3a2 2 0 0 1 2.1-.4c.9.3 1.8.6 2.8.7a2 2 0 0 1 1.7 2v3a2 2 0 0 1-2.2 2A19.8 19.8 0 0 1 2.1 4.2 2 2 0 0 1 4.1 2h3a2 2 0 0 1 2 1.7c.1 1 .4 1.9.7 2.8a2 2 0 0 1-.5 2.1L8 9.9"/><path d="M3 3l18 18"/>',
    settings: '<circle cx="12" cy="12" r="3"/><path d="M19.4 15a1.7 1.7 0 0 0 .3 1.8l.1.1a2 2 0 1 1-2.8 2.8l-.1-.1a1.7 1.7 0 0 0-1.8-.3 1.7 1.7 0 0 0-1 1.5V21a2 2 0 1 1-4 0v-.1a1.7 1.7 0 0 0-1.1-1.5 1.7 1.7 0 0 0-1.8.3l-.1.1a2 2 0 1 1-2.8-2.8l.1-.1a1.7 1.7 0 0 0 .3-1.8 1.7 1.7 0 0 0-1.5-1H3a2 2 0 1 1 0-4h.1a1.7 1.7 0 0 0 1.5-1.1 1.7 1.7 0 0 0-.3-1.8l-.1-.1a2 2 0 1 1 2.8-2.8l.1.1a1.7 1.7 0 0 0 1.8.3H9a1.7 1.7 0 0 0 1-1.5V3a2 2 0 1 1 4 0v.1a1.7 1.7 0 0 0 1 1.5 1.7 1.7 0 0 0 1.8-.3l.1-.1a2 2 0 1 1 2.8 2.8l-.1.1a1.7 1.7 0 0 0-.3 1.8V9a1.7 1.7 0 0 0 1.5 1H21a2 2 0 1 1 0 4h-.1a1.7 1.7 0 0 0-1.5 1z"/>',
    logout: '<path d="M9 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h4M16 17l5-5-5-5M21 12H9"/>',
    life: '<circle cx="12" cy="12" r="9"/><circle cx="12" cy="12" r="3.5"/><path d="M5.6 5.6l3.9 3.9M14.5 14.5l3.9 3.9M18.4 5.6l-3.9 3.9M9.5 14.5l-3.9 3.9"/>',
    spark: '<path d="M12 3l1.8 5.2L19 10l-5.2 1.8L12 17l-1.8-5.2L5 10l5.2-1.8z"/>',
    chart: '<path d="M4 20V4M4 20h16"/><path d="M8 15l4-5 3 3 5-7"/>',
    down: '<path d="M6 9l6 6 6-6"/>',
  };
  const ic = (n, cls = "") => `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" class="${cls}" aria-hidden="true">${ICON[n]}</svg>`;
  const iconBtn = (name, label, onclick, cls = "") => el("button", { class: `icon-btn ${cls}`, "aria-label": label, title: label, html: ic(name), onclick });
  const logo = `<div class="logo">${ic("leaf")}</div>`;

  /* ================= modals ================= */
  function modal(content, { onClose } = {}) {
    const root = $("#modal-root");
    const bg = el("div", { class: "modal-bg", role: "dialog", "aria-modal": "true" });
    const box = el("div", { class: "modal" }, content);
    bg.append(box); root.append(bg);
    const close = () => { bg.remove(); document.removeEventListener("keydown", esc_); onClose && onClose(); };
    const esc_ = (e) => { if (e.key === "Escape") close(); };
    document.addEventListener("keydown", esc_);
    bg.addEventListener("mousedown", (e) => { if (e.target === bg) close(); });
    const f = box.querySelector("button, input"); f && f.focus();
    return { close, box };
  }
  function helpModal() {
    const rows = S.meta.helplines.map((h) => `<div class="helpline"><span>${esc(h.name)}<br><span class="small muted">${esc(h.region)}</span></span><b>${esc(h.contact)}</b></div>`).join("");
    const m = modal(el("div", {},
      el("h2", {}, "You're not alone"),
      el("p", { class: "muted" }, "If you are in immediate danger, call your local emergency number now. These services have trained people ready to listen."),
      el("div", { html: rows }),
      el("p", { class: "small muted", style: "margin-top:1rem" }, S.meta.disclaimer),
      el("div", { class: "actions" }, el("button", { class: "btn primary", onclick: () => m.close() }, "Close"))));
  }
  function firstRunDisclaimer() {
    let seen = false; try { seen = localStorage.getItem("mh_ack") === "1"; } catch (_) {}
    if (seen) return;
    const m = modal(el("div", {},
      el("h2", {}, "Before we begin"),
      el("p", {}, S.meta.disclaimer),
      el("p", { class: "muted" }, "MindHaven can listen, help you reflect and suggest simple self-care ideas. It can't diagnose, treat or replace a mental health professional. If you ever feel unsafe, use the “Need help now?” button for crisis lines."),
      el("div", { class: "actions" }, el("button", { class: "btn primary", onclick: () => { try { localStorage.setItem("mh_ack", "1"); } catch (_) {} m.close(); } }, "I understand"))));
  }

  /* ================= auth ================= */
  function renderAuth(mode = "login") {
    app.innerHTML = "";
    const err = el("div", { class: "err", role: "alert" });
    const form = el("form", { novalidate: true, autocomplete: "on" });
    const build = (mode) => {
      form.innerHTML = "";
      form.append(
        mode === "register" ? el("div", { class: "field" }, el("label", { for: "dn" }, "What should I call you? (optional)"), el("input", { id: "dn", type: "text", maxlength: "60", autocomplete: "nickname" })) : "",
        el("div", { class: "field" }, el("label", { for: "un" }, "Username"), el("input", { id: "un", type: "text", required: true, autocomplete: "username", maxlength: "30", autocapitalize: "none" })),
        el("div", { class: "field" }, el("label", { for: "pw" }, "Password"), el("input", { id: "pw", type: "password", required: true, autocomplete: mode === "login" ? "current-password" : "new-password", maxlength: "72", placeholder: mode === "register" ? "At least 8 characters" : "" })),
        mode === "register" ? el("div", { class: "field" }, el("label", { for: "pw2" }, "Confirm password"), el("input", { id: "pw2", type: "password", required: true, autocomplete: "new-password", maxlength: "72" })) : "",
        err, el("button", { class: "btn primary", style: "width:100%", type: "submit" }, mode === "login" ? "Sign in" : "Create account"));
    };
    form.addEventListener("submit", async (e) => {
      e.preventDefault(); err.textContent = "";
      const u = $("#un").value.trim(), p = $("#pw").value;
      if (mode === "register" && p !== $("#pw2").value) { err.textContent = "Passwords do not match."; return; }
      const btn = $("button[type=submit]", form); btn.disabled = true;
      try {
        const r = await api("POST", `/api/auth/${mode}`, { username: u, password: p, display_name: mode === "register" ? $("#dn").value : undefined });
        S.user = r.user; MH.loadVoiceConfig(); history.replaceState(null, "", "#/dashboard"); route();
      } catch (ex) { err.textContent = ex.message; btn.disabled = false; }
    });
    build(mode);
    const tabs = el("div", { class: "tabs", role: "tablist" },
      ...["login", "register"].map((m) => el("button", { type: "button", role: "tab", class: mode === m ? "on" : "", onclick: () => renderAuth(m) }, m === "login" ? "Sign in" : "Create account")));
    app.append(el("div", { class: "auth" }, el("div", { class: "card auth-card" },
      el("div", { class: "brand", html: `${logo}<span>MindHaven</span>` }),
      el("p", { class: "muted", style: "margin:.8rem 0 0" }, mode === "login" ? "Welcome back. A calm space to talk, breathe and check in with yourself." : "Create a private account to save your check-ins and conversations."),
      tabs, form, el("div", { class: "disclaimer" }, S.meta.disclaimer))));
    $("#un").focus();
  }

  /* ================= shell ================= */
  const NAV = [["dashboard", "home", "Home"], ["chat", "chat", "Chat"], ["mood", "chart", "Mood"], ["wellness", "leaf", "Wellness"]];
  function shell(active, content) {
    app.innerHTML = "";
    const name = S.user.display_name || S.user.username;
    const side = el("aside", { class: "side" },
      el("div", { class: "brand", html: `${logo}<span>MindHaven</span>` }),
      el("nav", { class: "nav", "aria-label": "Main" }, NAV.map(([r, i, l]) => el("a", { href: `#/${r}`, class: active === r ? "on" : "", "aria-current": active === r ? "page" : false, html: `${ic(i)}<span>${l}</span>` }))),
      el("div", { class: "spacer" }),
      el("button", { class: "btn help-btn sm", onclick: helpModal, html: `${ic("life")} Need help now?` }),
      el("div", { class: "userbox" }, el("div", { class: "avatar" }, name[0].toUpperCase()), el("div", { class: "nm", title: name }, name),
        iconBtn("settings", "Account & privacy", accountModal), iconBtn("logout", "Sign out", logout)));
    const main = el("main", { class: "main", id: "main" }, content);
    app.append(el("div", { class: "shell" }, side, main));
    return main;
  }
  async function logout() {
    try { await MH.post("/api/auth/logout"); } catch (_) {}
    S.user = null; S.conv = { id: null, title: "New conversation", messages: [] }; MH.speaker.stop(); history.replaceState(null, "", "#/"); renderAuth("login");
  }
  function accountModal() {
    const msg = el("div", { class: "err" });
    const pw = el("input", { type: "password", placeholder: "Confirm password to delete everything", autocomplete: "current-password" });
    const m = modal(el("div", {},
      el("h2", {}, "Account & privacy"),
      el("p", { class: "muted" }, "Your chat messages and mood notes are encrypted in the database. You can remove your data at any time."),
      el("div", { class: "row wrap" },
        el("button", { class: "btn ghost sm", onclick: async () => { if (confirm("Delete ALL your conversations? This can't be undone.")) { await MH.del("/api/conversations"); S.conv = { id: null, title: "New conversation", messages: [] }; toast("Conversations deleted", "ok"); m.close(); route(); } } }, "Delete all conversations")),
      el("hr", { style: "border:0;border-top:1px solid var(--line);margin:1.2rem 0" }),
      el("h3", {}, "Delete account"),
      el("p", { class: "small muted" }, "Permanently removes your account, conversations and mood history."),
      el("div", { class: "field" }, pw), msg,
      el("div", { class: "actions" }, el("button", { class: "btn ghost", onclick: () => m.close() }, "Cancel"),
        el("button", { class: "btn danger", onclick: async () => { try { await MH.post("/api/auth/delete-account", { password: pw.value }); m.close(); S.user = null; renderAuth("register"); toast("Your account was deleted."); } catch (e) { msg.textContent = e.message; } } }, "Delete account"))));
  }

  /* ================= router ================= */
  async function route() {
    if (!S.user) return renderAuth("login");
    if (S.voiceCall) return; // don't re-render under an active call
    const [, name = "dashboard", arg] = location.hash.split("/");
    const views = { dashboard: viewDashboard, chat: viewChat, mood: viewMood, wellness: viewWellness };
    MH.speaker.stop();
    await (views[name] || viewDashboard)(arg);
  }
  window.addEventListener("hashchange", route);

  /* ================= dashboard ================= */
  const FEELINGS = ["calm", "happy", "grateful", "energetic", "okay", "tired", "anxious", "stressed", "sad", "angry", "lonely", "overwhelmed"];
  const MOOD_NAMES = { 1: "Very low", 2: "Low", 3: "Okay", 4: "Good", 5: "Great" };

  function checkinCard(onSaved) {
    const st = { score: 0, label: "" };
    const card = el("section", { class: "card", "aria-labelledby": "ci-h" });
    const result = el("div");
    const picker = el("div", { class: "mood-picker", role: "radiogroup", "aria-label": "Mood" },
      [1, 2, 3, 4, 5].map((s) => el("button", { class: "mood-opt", role: "radio", "aria-checked": "false", "data-s": s, html: `${MH.face(s)}<span>${MOOD_NAMES[s]}</span>`, onclick: (e) => { st.score = s; $$(".mood-opt", picker).forEach((b) => { const on = +b.dataset.s === s; b.classList.toggle("sel", on); b.setAttribute("aria-checked", on); }); } })));
    const chips = el("div", { class: "chips" }, FEELINGS.map((f) => el("button", { class: "chip", type: "button", onclick: (e) => { st.label = st.label === f ? "" : f; $$(".chip", chips).forEach((c) => c.classList.toggle("sel", c.textContent === st.label)); } }, f)));
    const note = el("input", { type: "text", maxlength: "500", placeholder: "Anything you'd like to note? (optional, private)" });
    const save = el("button", { class: "btn primary", onclick: async () => {
      if (!st.score) return toast("Pick how you're feeling first", "error");
      try {
        await MH.post("/api/mood", { score: st.score, label: st.label, note: note.value, date: MH.localDate() });
        toast("Check-in saved. Thanks for taking a moment for yourself.", "ok");
        const a = await MH.get(`/api/wellness/activities?${st.label ? `mood=${st.label}` : `score=${st.score}`}`);
        result.innerHTML = ""; result.append(el("h3", { style: "margin:1rem 0 .6rem" }, "A few gentle ideas for you"), ...a.activities.map((x) => el("div", { class: "activity" }, el("b", {}, x.title), el("div", { class: "small muted" }, x.description))));
        onSaved && onSaved();
      } catch (e) { toast(e.message, "error"); }
    } }, "Save check-in");
    card.append(el("h2", { id: "ci-h" }, "How are you feeling today?"), el("p", { class: "muted small" }, "One quick check-in a day helps you notice patterns."), picker, chips, el("div", { class: "field" }, note), save, result);
    MH.get(`/api/mood/today?date=${MH.localDate()}`).then((r) => { if (r.entry) { st.score = r.entry.score; $(`.mood-opt[data-s="${r.entry.score}"]`, picker).click(); if (r.entry.label) st.label = r.entry.label; $$(".chip", chips).forEach((c) => c.classList.toggle("sel", c.textContent === st.label)); save.textContent = "Update today's check-in"; } }).catch(() => {});
    return card;
  }

  async function viewDashboard() {
    const hour = new Date().getHours();
    const greet = hour < 5 ? "Still up" : hour < 12 ? "Good morning" : hour < 18 ? "Good afternoon" : "Good evening";
    const name = (S.user.display_name || S.user.username).split(" ")[0];
    const aff = el("div", { class: "quote" }, "…");
    const chart = el("div", { html: '<div class="skeleton" style="height:170px"></div>' });
    const stats = el("div", { class: "stats" });
    const recent = el("div", {}, el("div", { class: "skeleton" }));
    const loadAff = async (ai) => { aff.style.opacity = .3; try { const r = await MH.get(`/api/wellness/affirmation${ai ? "?ai=1" : ""}`); aff.textContent = `“${r.text}”`; } catch (_) {} aff.style.opacity = 1; };
    const loadMood = async () => {
      try {
        const a = await MH.get("/api/mood/analytics");
        chart.innerHTML = MH.moodChart(a.series, 14);
        const trendTxt = { up: "↑ Improving", down: "↓ Lower lately", steady: "→ Steady" }[a.trend] || "–";
        stats.innerHTML = `<div class="stat"><b>${a.average_7d ?? "–"}</b><span>7-day average</span></div><div class="stat"><b>${a.streak}</b><span>day streak</span></div><div class="stat"><b style="font-size:1.05rem;padding-top:.6rem">${trendTxt}</b><span>vs. last week</span></div>`;
      } catch (_) {}
    };
    const loadRecent = async () => {
      try {
        const r = await MH.get("/api/conversations?limit=4"); S.list = r.conversations; recent.innerHTML = "";
        if (!r.conversations.length) recent.append(el("p", { class: "muted small" }, "No conversations yet. Say hello whenever you're ready."));
        r.conversations.forEach((c) => recent.append(el("a", { class: "list-item", href: `#/chat/${c.id}` }, el("span", { class: "t" }, c.title), el("span", { class: "s" }, MH.ago(c.updated_at)))));
      } catch (_) {}
    };
    const meds = el("div", { class: "grid g3" });
    MH.get("/api/wellness/meditations").then((r) => r.meditations.slice(0, 3).forEach((m) => meds.append(el("button", { class: "med-card", onclick: () => { location.hash = `#/wellness/${m.id}`; } }, el("b", {}, m.title), el("span", { class: "small muted" }, `${m.minutes} min · guided`))))).catch(() => {});

    shell("dashboard", el("div", { class: "page" },
      el("div", { class: "topbar" }, el("div", {}, el("h1", {}, `${greet}, ${name}`), el("p", { class: "muted", style: "margin:.2rem 0 0" }, "Take a breath. Let's see how you're doing.")),
        el("button", { class: "btn help-btn sm mobile-only", onclick: helpModal, html: `${ic("life")} Help` })),
      el("div", { class: "hero" }, el("div", {}, el("h2", {}, "Ready to talk?"), el("p", {}, "Type it out, or start a voice conversation and just speak. I'm listening.")),
        el("div", { class: "actions" }, el("a", { class: "btn primary", href: "#/chat", html: `${ic("chat")} Open chat` }), el("button", { class: "btn", onclick: () => { S.startVoice = true; location.hash = "#/chat"; }, html: `${ic("phone")} Voice conversation` }))),
      el("div", { class: "grid g2", style: "margin-top:1.1rem" },
        checkinCard(loadMood),
        el("section", { class: "card" }, el("div", { class: "row between" }, el("h2", {}, "Your mood"), el("a", { class: "small", href: "#/mood", style: "color:var(--purple-d)" }, "Details →")), stats, chart)),
      el("div", { class: "grid g2", style: "margin-top:1.1rem" },
        el("section", { class: "card" }, el("div", { class: "row between" }, el("h2", {}, "Today's affirmation"), el("div", { class: "row" }, iconBtn("refresh", "Another affirmation", () => loadAff(false)), iconBtn("spark", "Write a fresh one with AI", () => loadAff(true)))), aff,
          el("button", { class: "btn ghost sm", onclick: () => { MH.speaker.setMuted(false); MH.speaker.speak(aff.textContent); }, html: `${ic("vol")} Read aloud` })),
        el("section", { class: "card" }, el("div", { class: "row between" }, el("h2", {}, "Recent conversations"), el("a", { class: "small", href: "#/chat", style: "color:var(--purple-d)" }, "All →")), recent)),
      el("section", { style: "margin-top:1.1rem" }, el("div", { class: "row between", style: "margin:.4rem .2rem .7rem" }, el("h2", {}, "Guided meditation"), el("a", { class: "small", href: "#/wellness", style: "color:var(--purple-d)" }, "More →")), meds),
      el("p", { class: "small muted", style: "margin-top:1.8rem;text-align:center" }, S.meta.disclaimer)));
    loadAff(false); loadMood(); loadRecent();
    firstRunDisclaimer();
  }

  /* ================= mood page ================= */
  async function viewMood() {
    const chartBox = el("div"), stats = el("div", { class: "stats" }), dist = el("div"), list = el("div"), feel = el("div", { class: "chips" });
    let days = 30;
    const load = async () => {
      chartBox.innerHTML = '<div class="skeleton" style="height:190px"></div>';
      const [h, a] = await Promise.all([MH.get(`/api/mood?days=${days}`), MH.get("/api/mood/analytics")]);
      chartBox.innerHTML = MH.moodChart(h.entries, days === 7 ? 7 : 30);
      const trendTxt = { up: "↑ Improving", down: "↓ Lower lately", steady: "→ Steady" }[a.trend] || "–";
      stats.innerHTML = `<div class="stat"><b>${a.average_30d ?? "–"}</b><span>30-day average</span></div><div class="stat"><b>${a.streak}</b><span>day streak</span></div><div class="stat"><b>${a.total_checkins}</b><span>check-ins (90 days)</span></div>`;
      const max = Math.max(1, ...Object.values(a.distribution));
      dist.innerHTML = ""; [5, 4, 3, 2, 1].forEach((s) => dist.append(el("div", { class: "row", style: "margin:.4rem 0" }, el("span", { class: "small muted", style: "width:62px" }, MOOD_NAMES[s]), el("div", { class: "bar" }, el("i", { style: `width:${(a.distribution[s] / max) * 100}%` })), el("span", { class: "small", style: "width:22px;text-align:right" }, a.distribution[s]))));
      feel.innerHTML = a.top_feelings.length ? "" : '<span class="small muted">Add a feeling word in your check-ins to see patterns.</span>'; a.top_feelings.forEach((f) => feel.append(el("span", { class: "chip" }, `${f.label} · ${f.count}`)));
      list.innerHTML = ""; [...h.entries].reverse().slice(0, 14).forEach((e) => list.append(el("div", { class: "list-item", style: "cursor:default" }, el("div", { class: "row" }, el("span", { style: "color:var(--purple)", html: MH.face(e.score, 28) }), el("div", {}, el("div", { class: "t" }, `${e.score_name}${e.label ? " · " + e.label : ""}`), e.note ? el("div", { class: "small muted" }, e.note) : "")), el("span", { class: "s" }, new Date(e.date + "T00:00").toLocaleDateString(undefined, { weekday: "short", month: "short", day: "numeric" })))));
      if (!h.entries.length) list.append(el("p", { class: "muted small" }, "No check-ins yet."));
    };
    shell("mood", el("div", { class: "page" }, el("div", { class: "topbar" }, el("h1", {}, "Mood"), el("button", { class: "btn help-btn sm mobile-only", onclick: helpModal, html: `${ic("life")} Help` })),
      el("div", { class: "grid g2" }, checkinCard(load),
        el("section", { class: "card" }, el("div", { class: "row between" }, el("h2", {}, "Trend"), el("div", { class: "row" }, [7, 30].map((d) => el("button", { class: `chip ${d === days ? "sel" : ""}`, onclick: (e) => { days = d; $$(".chip", e.target.parentNode).forEach((c) => c.classList.toggle("sel", c === e.target)); load(); } }, `${d} days`)))), stats, chartBox)),
      el("div", { class: "grid g2", style: "margin-top:1.1rem" },
        el("section", { class: "card" }, el("h2", { style: "margin-bottom:.6rem" }, "Last 30 days"), dist, el("h3", { style: "margin:1rem 0 .2rem" }, "Most common feelings"), feel),
        el("section", { class: "card" }, el("h2", { style: "margin-bottom:.4rem" }, "Recent check-ins"), list)),
      el("p", { class: "small muted", style: "margin-top:1.4rem" }, "Mood tracking is for self-reflection only. It isn't a clinical assessment.")));
    load().catch((e) => toast(e.message, "error"));
  }

  /* ================= wellness page ================= */
  function breathingCard() {
    const circle = el("div", { class: "circle" }, "Ready"), btn = el("button", { class: "btn primary" }, "Start");
    const sel = el("select", { "aria-label": "Breathing pattern", style: "width:auto" }, el("option", { value: "46" }, "Calming · in 4, out 6"), el("option", { value: "box" }, "Box · 4-4-4-4"));
    let run = false, timers = [];
    const stop = () => { run = false; timers.forEach(clearTimeout); circle.className = "circle"; circle.textContent = "Ready"; btn.textContent = "Start"; };
    const cycle = () => {
      if (!run) return; const box = sel.value === "box";
      const phases = box ? [["in", "Breathe in", 4], ["hold", "Hold", 4], ["out", "Breathe out", 4], ["hold out", "Hold", 4]] : [["in", "Breathe in", 4], ["out", "Breathe out", 6]];
      let t = 0; phases.forEach(([cls, txt, sec]) => { timers.push(setTimeout(() => { if (!run) return; circle.className = `circle ${cls}`; circle.style.transitionDuration = `${sec}s`; circle.textContent = txt; }, t * 1000)); t += sec; });
      timers.push(setTimeout(cycle, t * 1000));
    };
    btn.onclick = () => { if (run) return stop(); run = true; btn.textContent = "Stop"; cycle(); };
    return el("section", { class: "card" }, el("div", { class: "row between wrap" }, el("h2", {}, "Breathing space"), sel), el("div", { class: "breath" }, circle), el("div", { class: "row", style: "justify-content:center" }, btn));
  }

  function meditationPlayer(med) {
    let i = 0, playing = false, timer = null, voice = !MH.speaker.muted;
    const text = el("div", { class: "step-text", "aria-live": "polite" }), bar = el("i"), pbtn = el("button", { class: "btn primary" }), vbtn = el("button", { class: "btn ghost sm" });
    const m = modal(el("div", {}, el("h2", {}, med.title), el("p", { class: "small muted" }, `${med.minutes} min · find a comfortable position. Non-clinical relaxation exercise.`), text, el("div", { class: "progress" }, bar),
      el("div", { class: "row between wrap" }, vbtn, el("div", { class: "row" }, el("button", { class: "btn ghost sm", onclick: () => go(i - 1) }, "Back"), pbtn, el("button", { class: "btn ghost sm", onclick: () => go(i + 1) }, "Next")))), { onClose: halt });
    const label = () => { pbtn.textContent = playing ? "Pause" : "Play"; vbtn.innerHTML = `${ic(voice ? "vol" : "volx")} ${voice ? "Voice on" : "Voice off"}`; };
    function halt() { playing = false; clearTimeout(timer); MH.speaker.stop(); }
    function show() { text.textContent = med.steps[i]; bar.style.width = `${((i + 1) / med.steps.length) * 100}%`; label(); }
    function go(n) { if (n < 0 || n >= med.steps.length) { if (n >= med.steps.length) { halt(); text.textContent = "Well done. Take a moment before you continue."; bar.style.width = "100%"; label(); } return; } clearTimeout(timer); MH.speaker.stop(); i = n; show(); if (playing) play(); }
    function play() {
      const next = () => { if (playing) timer = setTimeout(() => go(i + 1), voice ? 2500 : Math.max(6000, med.steps[i].length * 110)); };
      if (voice) { MH.speaker.setMuted(false); MH.speaker.rate = .85; MH.speaker.speak(med.steps[i], { onEnd: (done) => { MH.speaker.rate = .98; if (done) next(); } }); } else next();
    }
    pbtn.onclick = () => { playing = !playing; if (playing) play(); else { clearTimeout(timer); MH.speaker.stop(); } label(); };
    vbtn.onclick = () => { voice = !voice; if (!voice) MH.speaker.stop(); else if (playing) play(); label(); };
    show();
  }

  async function viewWellness(arg) {
    const aff = el("div", { class: "quote" }, "…");
    const loadAff = async (ai) => { aff.style.opacity = .3; try { aff.textContent = `“${(await MH.get(`/api/wellness/affirmation${ai ? "?ai=1" : ""}`)).text}”`; } catch (_) {} aff.style.opacity = 1; };
    const meds = el("div", { class: "grid g2" });
    const theme = el("input", { type: "text", maxlength: "60", placeholder: "e.g. letting go of exam stress", "aria-label": "Meditation theme" });
    const genBtn = el("button", { class: "btn primary", onclick: async () => {
      genBtn.disabled = true; genBtn.textContent = "Writing…";
      try { const r = await MH.post("/api/wellness/meditation/generate", { theme: theme.value || "calming the mind", minutes: 3 }); meditationPlayer(r.meditation); }
      catch (e) { toast(e.message, "error"); } genBtn.disabled = false; genBtn.textContent = "Create with AI";
    } }, "Create with AI");
    shell("wellness", el("div", { class: "page" }, el("div", { class: "topbar" }, el("h1", {}, "Wellness"), el("button", { class: "btn help-btn sm mobile-only", onclick: helpModal, html: `${ic("life")} Help` })),
      el("div", { class: "grid g2" },
        el("section", { class: "card" }, el("div", { class: "row between" }, el("h2", {}, "Affirmation"), el("div", { class: "row" }, iconBtn("refresh", "Another affirmation", () => loadAff(false)), iconBtn("spark", "Write a fresh one with AI", () => loadAff(true)))), aff,
          el("button", { class: "btn ghost sm", onclick: () => { MH.speaker.setMuted(false); MH.speaker.speak(aff.textContent); }, html: `${ic("vol")} Read aloud` })),
        breathingCard()),
      el("section", { style: "margin-top:1.1rem" }, el("h2", { style: "margin:.4rem .2rem .7rem" }, "Guided meditations"), meds,
        el("div", { class: "card", style: "margin-top:1.1rem" }, el("h3", { style: "margin-bottom:.6rem" }, "A meditation made for you"), el("div", { class: "row wrap" }, el("div", { style: "flex:1;min-width:220px" }, theme), genBtn))),
      el("p", { class: "small muted", style: "margin-top:1.4rem" }, "These are relaxation exercises, not medical treatment.")));
    loadAff(false);
    const r = await MH.get("/api/wellness/meditations");
    r.meditations.forEach((m) => meds.append(el("button", { class: "med-card", onclick: () => meditationPlayer(m) }, el("b", {}, m.title), el("span", { class: "small muted" }, `${m.minutes} min · ${m.steps.length} steps`))));
    if (arg) { const m = r.meditations.find((x) => x.id === arg); if (m) meditationPlayer(m); }
  }

  /* ================= chat ================= */
  function renderMsg(m, { last = false } = {}) {
    const ai = m.role === "assistant";
    const row = el("div", { class: `msg ${ai ? "ai" : "user"} ${m.crisis && ai ? "crisis" : ""}`, "data-id": m.id },
      el("div", { class: "bubble", html: ai ? md(m.content) : `${m.via_voice ? `<span class="mic-tag">${ic("mic")}</span>` : ""}${esc(m.content).replace(/\n/g, "<br>")}` }));
    if (ai) {
      const meta = el("div", { class: "meta" },
        iconBtn("copy", "Copy response", async () => { try { await navigator.clipboard.writeText(m.content); toast("Copied", "ok", 1600); } catch (_) { toast("Couldn't copy", "error"); } }),
        iconBtn("vol", "Read aloud", () => { MH.speaker.setMuted(false); syncMute(); MH.speaker.speak(m.content); }));
      if (last) meta.append(iconBtn("refresh", "Regenerate response", regenerate, "regen"));
      if (m.source === "fallback") meta.append(el("span", { title: "The cloud AI was unavailable, so a simpler offline reply was used" }, " · offline reply"));
      row.append(meta);
    }
    return row;
  }
  let msgsEl, speechBar, inputEl, sendBtn, titleEl, histEl, muteBtn;
  const scrollDown = () => { if (msgsEl) msgsEl.scrollTop = msgsEl.scrollHeight; };
  function paintMsgs() {
    msgsEl.innerHTML = "";
    if (!S.conv.messages.length) {
      msgsEl.append(el("div", { class: "empty" }, el("div", { class: "orb" }), el("h2", {}, "What's on your mind?"), el("p", { class: "muted" }, "Share as much or as little as you like. This is a judgement-free space."),
        el("div", { class: "suggest" }, ["I'm feeling anxious", "I had a rough day", "Help me relax", "I can't sleep"].map((t) => el("button", { class: "chip", onclick: () => sendText(t) }, t)))));
    } else S.conv.messages.forEach((m, i) => msgsEl.append(renderMsg(m, { last: i === S.conv.messages.length - 1 && m.role === "assistant" })));
    titleEl.textContent = S.conv.title; scrollDown();
  }
  function typing(on) {
    const ex = $("#typing"); if (ex) ex.remove();
    if (on) { msgsEl.append(el("div", { class: "msg ai", id: "typing" }, el("div", { class: "bubble typing", "aria-label": "MindHaven is typing" }, el("i"), el("i"), el("i")))); scrollDown(); }
  }
  function lastPaint() { $$(".regen").forEach((b) => b.remove()); }

  async function sendText(text, { voice = false, signal } = {}) {
    text = text.trim(); if (!text || S.sending) return null;
    S.sending = true; sendBtn && (sendBtn.disabled = true);
    const tmp = { id: "tmp", role: "user", content: text, via_voice: voice };
    if (!voice || msgsEl) { if (!S.conv.messages.length) msgsEl.innerHTML = ""; S.conv.messages.push(tmp); lastPaint(); msgsEl.append(renderMsg(tmp)); typing(true); }
    try {
      const r = await MH.post("/api/chat", { message: text, conversation_id: S.conv.id, voice }, { signal });
      S.conv.id = r.conversation_id; S.conv.title = r.title; if (titleEl) titleEl.textContent = r.title;
      S.conv.messages[S.conv.messages.length - 1] = r.user_message; S.conv.messages.push(r.assistant_message);
      if (msgsEl) { typing(false); paintMsgs(); }
      loadHistory();
      if (!voice && S.autoSpeak && !MH.speaker.muted) MH.speaker.speak(r.assistant_message.content);
      return { text: r.assistant_message.content, crisis: r.risk === "crisis", source: r.source };
    } catch (e) {
      S.conv.messages = S.conv.messages.filter((m) => m !== tmp); if (msgsEl) { typing(false); paintMsgs(); }
      if (e.name !== "AbortError") toast(e.message, "error");
      throw e;
    } finally { S.sending = false; sendBtn && (sendBtn.disabled = false); }
  }
  async function regenerate() {
    if (S.sending || !S.conv.id) return; S.sending = true; MH.speaker.stop();
    S.conv.messages = S.conv.messages.filter((m, i, a) => !(i === a.length - 1 && m.role === "assistant")); paintMsgs(); typing(true);
    try { const r = await MH.post("/api/chat/regenerate", { conversation_id: S.conv.id }); S.conv.messages.push(r.assistant_message); typing(false); paintMsgs(); }
    catch (e) { typing(false); toast(e.message, "error"); await openConversation(S.conv.id, true); }
    finally { S.sending = false; }
  }
  async function loadHistory() {
    try { S.list = (await MH.get("/api/conversations")).conversations; } catch (_) { return; }
    if (!histEl) return; const box = $(".items", histEl); box.innerHTML = "";
    if (!S.list.length) box.append(el("p", { class: "small muted", style: "padding:.5rem 1rem" }, "Your conversations will appear here."));
    S.list.forEach((c) => box.append(el("div", { class: `hitem ${c.id === S.conv.id ? "on" : ""}` },
      el("button", { class: "open", onclick: () => { openConversation(c.id); histEl.classList.remove("open"); } }, el("div", { class: "t" }, c.title), el("div", { class: "s" }, MH.ago(c.updated_at))),
      iconBtn("trash", "Delete conversation", async () => { if (!confirm("Delete this conversation?")) return; await MH.del(`/api/conversations/${c.id}`); if (c.id === S.conv.id) newConversation(); loadHistory(); }))));
  }
  async function openConversation(id, silent) {
    try { const c = await MH.get(`/api/conversations/${id}`); S.conv = { id: c.id, title: c.title, messages: c.messages }; MH.speaker.stop(); paintMsgs(); loadHistory(); if (!silent) history.replaceState(null, "", `#/chat/${id}`); }
    catch (e) { toast(e.message, "error"); newConversation(); }
  }
  function newConversation() { S.conv = { id: null, title: "New conversation", messages: [] }; MH.speaker.stop(); history.replaceState(null, "", "#/chat"); paintMsgs(); loadHistory(); inputEl && inputEl.focus(); }
  const syncMute = () => { if (muteBtn) { muteBtn.innerHTML = ic(MH.speaker.muted ? "volx" : "vol"); muteBtn.classList.toggle("on", !MH.speaker.muted); muteBtn.setAttribute("aria-label", MH.speaker.muted ? "Unmute voice" : "Mute voice"); } };

  function voiceSettings() {
    const v = MH.voiceSupport, sp = MH.speaker;
    const auto = el("input", { type: "checkbox", checked: S.autoSpeak, id: "as" });
    const sel = el("select", { id: "vs" });
    if (sp.usingCloud) { v.voices.forEach((n) => sel.append(el("option", { value: n, selected: n === (sp.cloudVoice || v.defaultCloudVoice) }, n))); }
    else { const vs = sp.voices(); if (!vs.length) sel.append(el("option", {}, "Default voice")); vs.forEach((x) => sel.append(el("option", { value: x.name, selected: x.name === (sp.pickBrowserVoice() || {}).name }, `${x.name} (${x.lang})`))); }
    const lang = el("select", { id: "ln" }, [["en-US", "English (US)"], ["en-IN", "English (India)"], ["en-GB", "English (UK)"], ["hi-IN", "हिन्दी (Hindi)"], ["es-ES", "Español"], ["fr-FR", "Français"], ["de-DE", "Deutsch"]].map(([c, n]) => el("option", { value: c, selected: c === (localStorage.getItem("mh_lang") || "en-US") }, n)));
    const m = modal(el("div", {}, el("h2", {}, "Voice settings"),
      el("div", { class: "field", style: "margin-top:1rem" }, el("label", { for: "vs" }, sp.usingCloud ? "AI voice (cloud, natural)" : "AI voice (your browser's voices)"), sel),
      el("div", { class: "field" }, el("label", { for: "ln" }, "Speech recognition language"), lang),
      el("label", { class: "row", style: "cursor:pointer" }, auto, el("span", {}, "Read AI replies aloud in text chat")),
      el("p", { class: "small muted", style: "margin-top:1rem" }, `Speech recognition: ${v.webSpeechSTT ? "browser (Web Speech API)" : v.cloudSTT ? "cloud (Whisper)" : "not available in this browser"} · Voice output: ${sp.usingCloud ? "cloud TTS" : v.browserTTS ? "browser voices" : "not available"}. Tip: use headphones during voice calls so the microphone doesn't pick up the assistant.`),
      el("div", { class: "actions" }, el("button", { class: "btn ghost", onclick: () => { sp.speak("Hi, I'm here whenever you want to talk."); } }, "Preview"),
        el("button", { class: "btn primary", onclick: () => { sp.usingCloud ? sp.setCloudVoice(sel.value) : sp.setBrowserVoice(sel.value); localStorage.setItem("mh_lang", lang.value); S.autoSpeak = auto.checked; localStorage.setItem("mh_autospeak", auto.checked ? "1" : "0"); m.close(); } }, "Save"))));
  }

  async function viewChat(arg) {
    msgsEl = el("div", { class: "msgs", role: "log", "aria-live": "polite", "aria-label": "Conversation" });
    titleEl = el("h2", {}, S.conv.title);
    inputEl = el("textarea", { rows: "1", maxlength: "2000", placeholder: "Type or tap the mic to speak…", "aria-label": "Message" });
    sendBtn = iconBtn("send", "Send message", () => submit(), "send");
    muteBtn = el("button", { class: "icon-btn", onclick: () => { MH.speaker.setMuted(!MH.speaker.muted); syncMute(); }, title: "Mute / unmute voice" });
    speechBar = el("div", { class: "speechbar", role: "group", "aria-label": "Speech controls" });
    const paintSpeech = (st) => {
      speechBar.classList.toggle("show", st === "speaking" || st === "paused"); speechBar.innerHTML = "";
      if (st === "speaking" || st === "paused") speechBar.append(el("span", { class: "wave", html: "<i></i><i></i><i></i><i></i>" }), el("span", {}, st === "paused" ? "Paused" : "Speaking"),
        st === "paused" ? iconBtn("play", "Resume", () => MH.speaker.resume()) : iconBtn("pause", "Pause", () => MH.speaker.pause()), iconBtn("stop", "Stop speaking", () => MH.speaker.stop()));
    };
    MH.speaker.onState = paintSpeech;

    const dict = new MH.Dictation({ lang: localStorage.getItem("mh_lang") || navigator.language,
      onText: (t, fin) => { inputEl.value = (dict.base ? dict.base + " " : "") + t; resize(); if (fin) { dict.base = inputEl.value; inputEl.focus(); } },
      onState: (on) => { micBtn.classList.toggle("rec", on); micBtn.setAttribute("aria-pressed", on); inputEl.placeholder = on ? "Listening… speak now, then edit before sending" : "Type or tap the mic to speak…"; },
      onError: (m) => toast(m, "error", 6000) });
    const micBtn = iconBtn("mic", "Dictate a message", () => { dict.base = inputEl.value.trim(); dict.toggle(); });
    const resize = () => { inputEl.style.height = "auto"; inputEl.style.height = Math.min(inputEl.scrollHeight, 160) + "px"; };
    async function submit() { const t = inputEl.value; if (!t.trim()) return; dict.stop(); inputEl.value = ""; resize(); try { await sendText(t); } catch (_) { inputEl.value = t; } inputEl.focus(); }
    inputEl.addEventListener("input", resize);
    inputEl.addEventListener("keydown", (e) => { if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); submit(); } });

    histEl = el("aside", { class: "history", "aria-label": "Conversation history" },
      el("header", {}, el("h3", {}, "Conversations"), el("button", { class: "btn sm primary", onclick: () => { newConversation(); histEl.classList.remove("open"); }, html: `${ic("plus")} New` })), el("div", { class: "items" }));
    const chat = el("section", { class: "chat" },
      el("div", { class: "chat-head" }, el("button", { class: "icon-btn mobile-only", "aria-label": "Conversations", onclick: () => histEl.classList.toggle("open"), html: ic("menu") }), titleEl,
        el("button", { class: "btn sm", onclick: () => startVoiceCall(), html: `${ic("phone")} Voice call` }), muteBtn,
        iconBtn("settings", "Voice settings", voiceSettings),
        iconBtn("trash", "Clear this chat", async () => { if (!S.conv.id || !confirm("Clear all messages in this chat?")) return; await MH.post(`/api/conversations/${S.conv.id}/clear`); S.conv.messages = []; S.conv.title = "New conversation"; paintMsgs(); loadHistory(); }),
        el("button", { class: "btn help-btn sm", onclick: helpModal, "aria-label": "Need help now?", html: ic("life") })),
      msgsEl, speechBar,
      el("div", { class: "composer" }, el("div", { class: "box" }, inputEl, micBtn, sendBtn),
        el("div", { class: "foot-note" }, "MindHaven is an AI companion, not a therapist. In an emergency, call your local emergency number.")));
    shell("chat", el("div", { class: "chat-wrap" }, histEl, chat));
    syncMute(); paintMsgs(); loadHistory();
    if (arg && +arg !== S.conv.id) await openConversation(+arg, true);
    else if (!arg && S.conv.id) history.replaceState(null, "", `#/chat/${S.conv.id}`);
    firstRunDisclaimer();
    if (S.startVoice) { S.startVoice = false; startVoiceCall(); } else inputEl.focus();
  }

  /* ================= voice call overlay ================= */
  async function startVoiceCall() {
    if (S.voiceCall) return;
    if (!MH.voiceSupport.secure) { toast("Voice needs a secure (HTTPS) connection.", "error", 6000); return; }
    MH.speaker.stop();
    const statusEl = el("div", { class: "voice-status" }, "Connecting…"), hint = el("div", { class: "voice-hint" }), live = el("div", { class: "live", "aria-live": "off" });
    const tr = el("div", { class: "transcript", role: "log", "aria-label": "Call transcript" }), warn = el("div", { class: "voice-warn", style: "display:none", role: "alert" });
    const micPill = el("span", { class: "pill" }, el("i", { class: "dot-s wait" }), el("span", {}, "Microphone: requesting"));
    const mode = MH.voiceSupport.webSpeechSTT ? "Browser speech recognition" : "Cloud speech recognition";
    const ov = el("div", { class: "voice", "data-state": "idle", role: "dialog", "aria-modal": "true", "aria-label": "Voice conversation" });
    const btn = (icon, label, fn, cls = "") => { const b = el("button", { class: `vbtn ${cls}`, "aria-label": label, title: label, html: ic(icon), onclick: fn }); return el("div", { class: "vlabel", style: "cursor:pointer", onclick: (e) => { if (!b.contains(e.target)) b.click(); } }, b, el("span", {}, label)); };
    let micB, spkB, call;
    const labels = { listening: ["I'm listening…", "Speak naturally. I'll respond when you pause."], thinking: ["Thinking…", ""], speaking: ["Speaking", "Just start talking to interrupt me."], idle: ["Call ended", ""] };
    const cleanup = () => { S.voiceCall = null; ov.remove(); document.removeEventListener("keydown", onKey); MH.speaker.onState = () => {}; if (msgsEl) { paintMsgs(); } };
    const onKey = (e) => { if (e.key === "Escape") call.end(); };
    call = new MH.VoiceCall({
      send: async (text, signal) => { const r = await sendText(text, { voice: true, signal }); if (!r) throw new Error("Please wait a moment."); return r; },
      onState: (s) => { ov.dataset.state = s; const [a, b] = labels[s] || ["", ""]; statusEl.textContent = a; hint.textContent = (s === "listening" && call.micMuted) ? "Your microphone is muted." : b; },
      onTranscript: (role, text, meta = {}) => { tr.append(el("div", { class: `t ${role === "user" ? "user" : "ai"} ${meta.crisis ? "crisis" : ""}` }, text)); tr.scrollTop = tr.scrollHeight; },
      onInterim: (t) => { live.textContent = t ? `“${t}”` : ""; },
      onError: (m) => { warn.style.display = "block"; warn.textContent = m; setTimeout(() => { warn.style.display = "none"; }, 9000); },
      onMic: (s) => { const map = { on: ["", "Microphone: on"], requesting: ["wait", "Microphone: requesting permission…"], blocked: ["off", "Microphone: blocked"], muted: ["off", "Microphone: muted"], error: ["off", "Microphone: error"], off: ["off", "Microphone: off"] }; const [c, t] = map[s] || ["", s]; micPill.innerHTML = `<i class="dot-s ${c}"></i><span>${t}</span>`; },
      onEnd: cleanup,
    });
    S.voiceCall = call; document.addEventListener("keydown", onKey);
    micB = btn("mic", "Mute mic", () => { call.setMicMuted(!call.micMuted); const b = $(".vbtn", micB); b.innerHTML = ic(call.micMuted ? "micoff" : "mic"); b.classList.toggle("on", call.micMuted); $("span", micB).textContent = call.micMuted ? "Unmute mic" : "Mute mic"; });
    spkB = btn(MH.speaker.muted ? "volx" : "vol", "Mute voice", () => { MH.speaker.setMuted(!MH.speaker.muted); const b = $(".vbtn", spkB); b.innerHTML = ic(MH.speaker.muted ? "volx" : "vol"); b.classList.toggle("on", MH.speaker.muted); $("span", spkB).textContent = MH.speaker.muted ? "Unmute voice" : "Mute voice"; });
    ov.append(
      el("div", { class: "voice-top" }, el("div", { class: "pill" }, "MindHaven · voice"), micPill, el("button", { class: "pill", style: "border:0;color:#fff;cursor:pointer", onclick: helpModal, html: `${ic("life")} Need help?` })),
      el("div", { class: "voice-stage" }, el("div", {}, el("div", { class: "orb-wrap" }, el("div", { class: "orb" })), statusEl, hint, live)),
      warn,
      el("div", { class: "voice-hint", style: "margin-bottom:.3rem" }, `${mode} → cloud AI → ${MH.speaker.usingCloud ? "cloud" : "browser"} voice · use headphones for the best experience`),
      tr,
      el("div", { class: "voice-ctrl" }, micB, btn("phoneoff", "End call", () => call.end(), "end"), spkB, btn("stop", "Interrupt", () => call.interrupt())));
    document.body.append(ov);
    const ok = await call.start();
    if (!ok) { statusEl.textContent = "Can't start the call"; hint.textContent = "You can keep chatting by typing."; setTimeout(() => { if (S.voiceCall === call) { call.active = false; cleanup(); } }, 5500); }
  }

  /* ================= boot ================= */
  async function boot() {
    try {
      S.meta = await MH.get("/api/meta");
      const me = await MH.get("/api/auth/me"); S.user = me.user;
    } catch (e) { app.innerHTML = ""; app.append(el("div", { class: "auth" }, el("div", { class: "card auth-card" }, el("h2", {}, "Can't reach MindHaven"), el("p", { class: "muted" }, "Please check your connection and refresh.")))); return; }
    if (S.user) MH.loadVoiceConfig();
    route();
  }
  boot();
})(window.MH);
