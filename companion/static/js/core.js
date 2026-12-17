/* core.js - API client + small helpers. No inline scripts / no secrets in the frontend. */
window.MH = window.MH || {};
(function (MH) {
  let csrf = "";

  MH.setCsrf = (t) => { if (t) csrf = t; };

  MH.api = async function (method, url, body, opts = {}) {
    const init = { method, headers: { "X-CSRF-Token": csrf }, credentials: "same-origin", signal: opts.signal };
    if (body instanceof FormData) init.body = body;
    else if (body !== undefined) { init.headers["Content-Type"] = "application/json"; init.body = JSON.stringify(body); }
    let res;
    try { res = await fetch(url, init); }
    catch (e) { if (e.name === "AbortError") throw e; const err = new Error("Can't reach the server. Check your connection."); err.network = true; throw err; }
    if (opts.raw) return res;
    let data = {};
    try { data = await res.json(); } catch (_) { /* non-JSON */ }
    if (data && data.csrf) csrf = data.csrf;
    if (!res.ok) { const err = new Error(data.error || "Something went wrong."); err.status = res.status; throw err; }
    return data;
  };
  MH.get = (u, o) => MH.api("GET", u, undefined, o);
  MH.post = (u, b, o) => MH.api("POST", u, b || {}, o);
  MH.del = (u) => MH.api("DELETE", u);

  MH.esc = (s) => String(s).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));

  /* Minimal, safe markdown: escape first, then bold / italics / lists / paragraphs. */
  MH.md = function (text) {
    const lines = MH.esc(text).split("\n");
    let out = "", inList = false;
    for (const raw of lines) {
      let l = raw.replace(/\*\*(.+?)\*\*/g, "<strong>$1</strong>").replace(/(^|[\s(])\*(?!\s)(.+?)\*(?=[\s).,!?]|$)/g, "$1<em>$2</em>");
      const li = /^\s*(?:[-*•]|\d+\.)\s+(.*)$/.exec(l);
      if (li) { if (!inList) { out += "<ul>"; inList = true; } out += `<li>${li[1]}</li>`; continue; }
      if (inList) { out += "</ul>"; inList = false; }
      out += l.trim() ? `<p>${l}</p>` : "";
    }
    if (inList) out += "</ul>";
    return out || "<p></p>";
  };

  MH.el = function (tag, attrs = {}, ...kids) {
    const e = document.createElement(tag);
    for (const [k, v] of Object.entries(attrs || {})) {
      if (v === false || v == null) continue;
      if (k === "class") e.className = v;
      else if (k === "html") e.innerHTML = v;
      else if (k.startsWith("on")) e.addEventListener(k.slice(2), v);
      else e.setAttribute(k, v === true ? "" : v);
    }
    for (const k of kids.flat()) if (k != null && k !== false) e.append(k.nodeType ? k : document.createTextNode(k));
    return e;
  };
  MH.$ = (s, r = document) => r.querySelector(s);
  MH.$$ = (s, r = document) => [...r.querySelectorAll(s)];

  MH.toast = function (msg, kind = "info", ms = 4200) {
    const box = MH.$("#toasts");
    const t = MH.el("div", { class: `toast ${kind}`, role: "status" }, msg);
    box.append(t);
    setTimeout(() => { t.classList.add("out"); setTimeout(() => t.remove(), 300); }, ms);
  };

  MH.localDate = () => { const d = new Date(); return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`; };
  MH.ago = (iso) => {
    const s = (Date.now() - new Date(iso).getTime()) / 1000;
    if (s < 60) return "just now"; if (s < 3600) return `${Math.floor(s / 60)}m ago`;
    if (s < 86400) return `${Math.floor(s / 3600)}h ago`; if (s < 604800) return `${Math.floor(s / 86400)}d ago`;
    return new Date(iso).toLocaleDateString(undefined, { month: "short", day: "numeric" });
  };

  /* Face icons for mood score 1..5 (inline SVG, calm line style) */
  MH.face = function (score, size = 36) {
    const mouths = { 1: "M12 27 Q18 21 24 27", 2: "M12 26 Q18 23 24 26", 3: "M12 25 L24 25", 4: "M12 23 Q18 28 24 23", 5: "M11 22 Q18 31 25 22" };
    const brows = score === 1 ? '<path d="M10 12 L15 14 M26 12 L21 14" />' : "";
    return `<svg viewBox="0 0 36 36" width="${size}" height="${size}" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" aria-hidden="true"><circle cx="18" cy="18" r="15"/><circle cx="13" cy="16" r=".6" fill="currentColor"/><circle cx="23" cy="16" r=".6" fill="currentColor"/>${brows}<path d="${mouths[score]}"/></svg>`;
  };

  /* Mood line/area chart as inline SVG (no chart library). entries: [{date, score}] */
  MH.moodChart = function (entries, days = 14) {
    const W = 560, H = 190, pl = 34, pr = 12, pt = 14, pb = 26;
    const end = new Date(); end.setHours(0, 0, 0, 0);
    const slots = [];
    for (let i = days - 1; i >= 0; i--) { const d = new Date(end); d.setDate(end.getDate() - i); slots.push(d); }
    const key = (d) => `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
    const map = Object.fromEntries(entries.map((e) => [e.date, e.score]));
    const x = (i) => pl + (i * (W - pl - pr)) / Math.max(1, days - 1);
    const y = (s) => pt + (1 - (s - 1) / 4) * (H - pt - pb);
    let grid = "";
    for (let s = 1; s <= 5; s++) grid += `<line x1="${pl}" x2="${W - pr}" y1="${y(s)}" y2="${y(s)}" class="grid"/><text x="${pl - 8}" y="${y(s) + 4}" class="ax" text-anchor="end">${s}</text>`;
    const pts = slots.map((d, i) => (map[key(d)] ? { i, s: map[key(d)], d } : null)).filter(Boolean);
    const labelEvery = days > 20 ? 7 : days > 10 ? 2 : 1;
    let xl = slots.map((d, i) => (i % labelEvery === (days - 1) % labelEvery) ? `<text x="${x(i)}" y="${H - 6}" class="ax" text-anchor="middle">${d.getDate()}/${d.getMonth() + 1}</text>` : "").join("");
    if (!pts.length) return `<svg viewBox="0 0 ${W} ${H}" class="chart" role="img" aria-label="No mood data yet">${grid}<text x="${W / 2}" y="${H / 2}" class="ax" text-anchor="middle">Your mood check-ins will appear here</text></svg>`;
    const line = pts.map((p, k) => `${k ? "L" : "M"}${x(p.i).toFixed(1)} ${y(p.s).toFixed(1)}`).join(" ");
    const area = `${line} L${x(pts[pts.length - 1].i)} ${y(1)} L${x(pts[0].i)} ${y(1)} Z`;
    const dots = pts.map((p) => `<circle cx="${x(p.i).toFixed(1)}" cy="${y(p.s).toFixed(1)}" r="4.5" class="dot"><title>${p.d.toLocaleDateString(undefined, { month: "short", day: "numeric" })}: ${p.s}/5</title></circle>`).join("");
    return `<svg viewBox="0 0 ${W} ${H}" class="chart" role="img" aria-label="Mood over the last ${days} days"><defs><linearGradient id="mg" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="var(--purple)" stop-opacity=".28"/><stop offset="1" stop-color="var(--purple)" stop-opacity="0"/></linearGradient></defs>${grid}<path d="${area}" fill="url(#mg)"/><path d="${line}" class="line"/>${dots}${xl}</svg>`;
  };
})(window.MH);
