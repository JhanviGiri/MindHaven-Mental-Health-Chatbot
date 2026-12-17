/* voice.js - speech output, speech input and the voice-call state machine.
 *
 * IMPORTANT (accuracy): this is a TURN-BASED PIPELINE  speech-to-text -> cloud LLM -> text-to-speech,
 * with barge-in (the user can interrupt). It is not native speech-to-speech streaming audio.
 */
(function (MH) {
  const SR = window.SpeechRecognition || window.webkitSpeechRecognition;
  const norm = (s) => s.toLowerCase().replace(/[^\p{L}\p{N}\s]/gu, " ").replace(/\s+/g, " ").trim();

  MH.voiceSupport = {
    webSpeechSTT: !!SR,
    browserTTS: "speechSynthesis" in window,
    secure: window.isSecureContext || ["localhost", "127.0.0.1"].includes(location.hostname),
    mediaDevices: !!(navigator.mediaDevices && navigator.mediaDevices.getUserMedia),
    recorder: typeof MediaRecorder !== "undefined",
    cloudSTT: false, cloudTTS: false, voices: [], defaultCloudVoice: "nova",
  };

  MH.loadVoiceConfig = async function () {
    try {
      const c = await MH.get("/api/voice/config");
      Object.assign(MH.voiceSupport, { cloudSTT: c.cloud_stt, cloudTTS: c.cloud_tts, voices: c.voices || [], defaultCloudVoice: c.default_voice });
    } catch (_) { /* optional */ }
  };

  /* ---------- Microphone permission ---------- */
  MH.micPermission = async function () {
    const v = MH.voiceSupport;
    if (!v.secure) return { ok: false, msg: "Microphone access needs a secure (HTTPS) connection." };
    if (!v.mediaDevices) return { ok: false, msg: "This browser can't access a microphone." };
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: { echoCancellation: true, noiseSuppression: true, autoGainControl: true } });
      return { ok: true, stream };
    } catch (e) {
      const m = {
        NotAllowedError: "Microphone permission was blocked. Click the lock icon in the address bar, allow the microphone, then try again.",
        SecurityError: "Microphone permission was blocked. Click the lock icon in the address bar, allow the microphone, then try again.",
        NotFoundError: "No microphone was found. Plug one in and try again.",
        NotReadableError: "Your microphone is being used by another app. Close it and try again.",
      }[e.name] || "Couldn't start the microphone.";
      return { ok: false, msg: m };
    }
  };

  /* ---------- Speaker (TTS): browser voices by default, optional cloud voice ---------- */
  class Speaker {
    constructor() {
      this.muted = false;
      this.rate = 0.98;
      this.browserVoice = localStorage.getItem("mh_voice") || "";
      this.cloudVoice = localStorage.getItem("mh_cloud_voice") || "";
      this.queue = []; this.current = null; this.audio = null; this.speaking = false; this.paused = false;
      this.gen = 0; this.onState = () => {}; this.currentText = "";
      this.cloudFailed = false;
    }
    get usingCloud() { return MH.voiceSupport.cloudTTS && !this.cloudFailed; }
    voices() { return MH.voiceSupport.browserTTS ? speechSynthesis.getVoices() : []; }
    pickBrowserVoice() {
      const vs = this.voices(); if (!vs.length) return null;
      if (this.browserVoice) { const v = vs.find((x) => x.name === this.browserVoice); if (v) return v; }
      const lang = (navigator.language || "en").slice(0, 2);
      const pref = ["Google UK English Female", "Samantha", "Microsoft Aria", "Microsoft Jenny", "Google US English", "Karen", "Moira"];
      for (const p of pref) { const v = vs.find((x) => x.name.includes(p)); if (v) return v; }
      return vs.find((x) => x.lang.startsWith(lang) && /female|natural|online/i.test(x.name)) || vs.find((x) => x.lang.startsWith(lang)) || vs[0];
    }
    setBrowserVoice(n) { this.browserVoice = n; localStorage.setItem("mh_voice", n); }
    setCloudVoice(n) { this.cloudVoice = n; localStorage.setItem("mh_cloud_voice", n); }
    static split(text) {
      const clean = text.replace(/[*_`#>~]+/g, "").replace(/\[(.*?)\]\(.*?\)/g, "$1").replace(/\n+/g, ". ").trim();
      const parts = clean.match(/[^.!?…]+[.!?…]*/g) || [clean];
      const out = []; let buf = "";
      for (const p of parts.map((s) => s.trim()).filter(Boolean)) {
        buf = buf ? `${buf} ${p}` : p;
        if (buf.length > 60) { out.push(buf); buf = ""; }
      }
      if (buf) out.push(buf);
      return out;
    }
    setMuted(m) { this.muted = m; if (m) this.stop(); }

    speak(text, { onEnd } = {}) {
      this.stop();
      if (this.muted || !text) { onEnd && onEnd(false); return; }
      this.currentText = norm(text);
      this.queue = Speaker.split(text); this.onEndAll = onEnd; this.gen++;
      this.speaking = true; this.paused = false; this.onState("speaking");
      this._next(this.gen);
    }
    async _next(gen) {
      if (gen !== this.gen) return;
      const chunk = this.queue.shift();
      if (!chunk) { this._finish(gen, true); return; }
      if (this.usingCloud) {
        try { await this._playCloud(chunk, gen); return this._next(gen); }
        catch (e) { if (gen !== this.gen) return; this.cloudFailed = true; /* fall back to the browser voice */ }
      }
      if (!MH.voiceSupport.browserTTS) { this._finish(gen, false); return; }
      await new Promise((resolve) => {
        const u = new SpeechSynthesisUtterance(chunk);
        const v = this.pickBrowserVoice(); if (v) { u.voice = v; u.lang = v.lang; }
        u.rate = this.rate; u.pitch = 1;
        u.onend = u.onerror = () => resolve();
        this.current = u; speechSynthesis.speak(u);
      });
      this._next(gen);
    }
    async _playCloud(text, gen) {
      const res = await MH.api("POST", "/api/voice/tts", { text, voice: this.cloudVoice || undefined }, { raw: true });
      if (!res.ok) throw new Error("tts");
      const url = URL.createObjectURL(await res.blob());
      if (gen !== this.gen) { URL.revokeObjectURL(url); return; }
      await new Promise((resolve, reject) => {
        const a = new Audio(url); this.audio = a;
        a.onended = () => { URL.revokeObjectURL(url); resolve(); };
        a.onerror = () => { URL.revokeObjectURL(url); reject(new Error("audio")); };
        a.play().catch(reject);
      });
    }
    _finish(gen, completed) {
      if (gen !== this.gen) return;
      this.speaking = false; this.paused = false; this.audio = null; this.onState("idle");
      const cb = this.onEndAll; this.onEndAll = null; cb && cb(completed);
    }
    pause() { if (!this.speaking || this.paused) return; this.paused = true; this.audio ? this.audio.pause() : speechSynthesis.pause(); this.onState("paused"); }
    resume() { if (!this.paused) return; this.paused = false; this.audio ? this.audio.play() : speechSynthesis.resume(); this.onState("speaking"); }
    stop() {
      this.gen++; this.queue = []; const was = this.speaking;
      if (MH.voiceSupport.browserTTS) speechSynthesis.cancel();
      if (this.audio) { try { this.audio.pause(); } catch (_) {} this.audio = null; }
      this.speaking = false; this.paused = false; this.onEndAll = null;
      if (was) this.onState("idle");
    }
  }
  MH.speaker = new Speaker();
  if (MH.voiceSupport.browserTTS) { speechSynthesis.onvoiceschanged = () => {}; speechSynthesis.getVoices(); }

  /* ---------- Ears (speech recognition) ----------
   * Common interface: start(), stop(), setMuted(bool); callbacks: onSpeechStart, onInterim(text), onFinal(text), onError(code,msg), onStatus(s)
   */
  class WebSpeechEar {
    constructor(lang, continuous = true) {
      this.lang = lang; this.continuous = continuous; this.active = false; this.muted = false; this.rec = null; this.restarts = 0;
      this.onSpeechStart = this.onInterim = this.onFinal = this.onError = this.onStatus = () => {};
      this.kind = "browser";
    }
    start() { this.active = true; this._spawn(); }
    _spawn() {
      if (!this.active || this.muted) return;
      const r = new SR(); this.rec = r;
      r.lang = this.lang; r.continuous = this.continuous; r.interimResults = true; r.maxAlternatives = 1;
      let started = false;
      r.onstart = () => this.onStatus("listening");
      r.onresult = (ev) => {
        this.restarts = 0;
        let interim = "", fin = "";
        for (let i = ev.resultIndex; i < ev.results.length; i++) {
          const t = ev.results[i][0].transcript;
          if (ev.results[i].isFinal) fin += t; else interim += t;
        }
        if (!started) { started = true; this.onSpeechStart(); }
        if (interim) this.onInterim(interim.trim());
        if (fin.trim()) { this.onFinal(fin.trim()); started = false; }
      };
      r.onerror = (e) => {
        const map = {
          "not-allowed": "Microphone permission was blocked. Allow it in your browser's address bar and try again.",
          "service-not-allowed": "Speech recognition is blocked in this browser.",
          "audio-capture": "No microphone was found.",
          "network": "Speech recognition lost its network connection (Chrome sends audio to Google's servers).",
          "language-not-supported": "That language isn't supported for speech recognition.",
        };
        if (e.error === "no-speech" || e.error === "aborted") return;
        if (map[e.error]) { this.active = false; this.onError(e.error, map[e.error]); }
      };
      r.onend = () => {
        this.rec = null;
        if (this.active && !this.muted) {
          if (++this.restarts > 25) { this.active = false; this.onError("restart", "Speech recognition keeps stopping. Please try again."); return; }
          setTimeout(() => this._spawn(), 180);
        } else if (!this.continuous) this.onStatus("ended");
      };
      try { r.start(); } catch (_) { setTimeout(() => this._spawn(), 400); }
    }
    stop() { this.active = false; if (this.rec) { try { this.rec.abort(); } catch (_) {} } this.rec = null; }
    setMuted(m) { this.muted = m; if (m) { if (this.rec) try { this.rec.abort(); } catch (_) {} this.rec = null; this.onStatus("muted"); } else if (this.active) this._spawn(); }
  }

  /* Fallback for browsers without Web Speech (e.g. Firefox): energy-based voice-activity detection ->
   * MediaRecorder -> server-side Whisper (Groq/OpenAI). Higher latency than Web Speech; needs STT_PROVIDER set. */
  class VadEar {
    constructor(stream, lang) {
      this.stream = stream; this.lang = lang; this.active = false; this.muted = false; this.kind = "cloud";
      this.onSpeechStart = this.onInterim = this.onFinal = this.onError = this.onStatus = () => {};
      this.recording = false; this.chunks = []; this.lastVoice = 0; this.voiceStart = 0; this.noise = 0.012;
    }
    start() {
      this.active = true;
      const AC = window.AudioContext || window.webkitAudioContext;
      this.ctx = new AC(); this.an = this.ctx.createAnalyser(); this.an.fftSize = 1024;
      this.ctx.createMediaStreamSource(this.stream).connect(this.an);
      this.buf = new Float32Array(this.an.fftSize);
      this.onStatus("listening");
      this.timer = setInterval(() => this._tick(), 60);
    }
    _rms() { this.an.getFloatTimeDomainData(this.buf); let s = 0; for (const v of this.buf) s += v * v; return Math.sqrt(s / this.buf.length); }
    _tick() {
      if (!this.active || this.muted) return;
      const now = performance.now(), lvl = this._rms();
      if (!this.recording) this.noise = this.noise * 0.97 + lvl * 0.03; // adapt to room noise
      const thr = Math.max(0.025, this.noise * 3);
      if (lvl > thr) {
        this.lastVoice = now;
        if (!this.recording) { this._begin(); this.voiceStart = now; this.onSpeechStart(); this.onInterim("…"); }
      } else if (this.recording && now - this.lastVoice > 1300) this._end();
    }
    _begin() {
      const mime = ["audio/webm;codecs=opus", "audio/webm", "audio/mp4", "audio/ogg"].find((m) => MediaRecorder.isTypeSupported(m));
      this.mr = new MediaRecorder(this.stream, mime ? { mimeType: mime } : undefined); this.chunks = [];
      this.mr.ondataavailable = (e) => e.data.size && this.chunks.push(e.data);
      this.mr.onstop = () => this._upload(this.mr.mimeType || "audio/webm");
      this.mr.start(); this.recording = true;
    }
    _end() { this.recording = false; try { this.mr.stop(); } catch (_) {} }
    async _upload(mime) {
      const dur = performance.now() - this.voiceStart;
      if (dur < 500) { this.onInterim(""); return; }
      const fd = new FormData(); fd.append("audio", new Blob(this.chunks, { type: mime }), "speech");
      try { const r = await MH.api("POST", "/api/voice/stt", fd); r.text ? this.onFinal(r.text) : this.onInterim(""); }
      catch (e) { this.onError("stt", e.message); }
    }
    stop() { this.active = false; clearInterval(this.timer); if (this.recording) { this.recording = false; try { this.mr.onstop = null; this.mr.stop(); } catch (_) {} } if (this.ctx) this.ctx.close().catch(() => {}); }
    setMuted(m) { this.muted = m; if (m && this.recording) { this.recording = false; try { this.mr.onstop = null; this.mr.stop(); } catch (_) {} } this.onStatus(m ? "muted" : "listening"); }
  }

  /* ---------- One-shot dictation for the text composer (user can edit before sending) ---------- */
  MH.Dictation = class {
    constructor({ onText, onState, onError, lang }) { Object.assign(this, { onText, onState, onError, lang: lang || navigator.language || "en-US" }); this.on = false; }
    async toggle() { return this.on ? this.stop() : this.start(); }
    async start() {
      const v = MH.voiceSupport;
      if (!v.webSpeechSTT && !(v.cloudSTT && v.recorder)) { this.onError("Voice input isn't supported in this browser. Try Chrome, Edge or Safari."); return; }
      const perm = await MH.micPermission(); if (!perm.ok) { this.onError(perm.msg); return; }
      this.on = true; this.onState(true);
      if (v.webSpeechSTT) {
        perm.stream.getTracks().forEach((t) => t.stop());
        this.ear = new WebSpeechEar(this.lang, false);
        this.ear.onInterim = (t) => this.onText(t, false);
        this.ear.onFinal = (t) => { this.onText(t, true); this.stop(); };
        this.ear.onError = (c, m) => { this.onError(m); this.stop(); };
        this.ear.onStatus = (s) => { if (s === "ended") this.stop(); };
        this.ear.start();
      } else {
        this.stream = perm.stream; this.chunks = [];
        const mime = ["audio/webm;codecs=opus", "audio/webm", "audio/mp4"].find((m) => MediaRecorder.isTypeSupported(m));
        this.mr = new MediaRecorder(perm.stream, mime ? { mimeType: mime } : undefined);
        this.mr.ondataavailable = (e) => e.data.size && this.chunks.push(e.data);
        this.mr.onstop = async () => {
          const fd = new FormData(); fd.append("audio", new Blob(this.chunks, { type: this.mr.mimeType }), "speech");
          try { const r = await MH.api("POST", "/api/voice/stt", fd); r.text ? this.onText(r.text, true) : this.onError("I didn't catch that. Try again."); }
          catch (e) { this.onError(e.message); }
        };
        this.mr.start();
      }
    }
    stop() {
      if (!this.on) return; this.on = false; this.onState(false);
      if (this.ear) { this.ear.stop(); this.ear = null; }
      if (this.mr && this.mr.state !== "inactive") this.mr.stop();
      if (this.stream) { this.stream.getTracks().forEach((t) => t.stop()); this.stream = null; }
    }
  };

  /* ---------- Voice call state machine ---------- */
  MH.VoiceCall = class {
    /* opts: send(text, signal) -> Promise<{text, crisis}>; callbacks: onState(state), onTranscript(role,text,meta), onInterim(text), onError(msg), onMic(status), onEnd() */
    constructor(opts) {
      Object.assign(this, opts);
      this.state = "idle"; this.micMuted = false; this.buffer = ""; this.timer = null; this.stream = null; this.busy = false;
      this.lang = localStorage.getItem("mh_lang") || navigator.language || "en-US";
    }
    _set(s) { if (this.state !== s) { this.state = s; this.onState(s); } }
    async start() {
      const v = MH.voiceSupport;
      if (!v.webSpeechSTT && !(v.cloudSTT && v.recorder)) {
        this.onError("Voice conversations need Chrome, Edge or Safari (Web Speech API), or a server with cloud speech-to-text enabled. You can still chat by typing."); return false;
      }
      this.onMic("requesting");
      const perm = await MH.micPermission();
      if (!perm.ok) { this.onMic("blocked"); this.onError(perm.msg); return false; }
      this.stream = perm.stream;
      if (v.webSpeechSTT) { this.stream.getTracks().forEach((t) => t.stop()); this.stream = null; this.ear = new WebSpeechEar(this.lang, true); }
      else this.ear = new VadEar(this.stream, this.lang);
      const ear = this.ear;
      ear.onStatus = (s) => this.onMic(s === "listening" ? "on" : s);
      ear.onSpeechStart = () => this._userSpeechStart();
      ear.onInterim = (t) => this._interim(t);
      ear.onFinal = (t) => this._final(t);
      ear.onError = (c, m) => { this.onMic("error"); this.onError(m); if (["not-allowed", "service-not-allowed", "audio-capture"].includes(c)) this.end(); };
      MH.speaker.onState = (s) => { if (this.active && s === "idle" && this.state === "speaking") this._set("listening"); };
      this.active = true; this._set("listening"); ear.start(); this.onMic("on");
      return true;
    }
    _isEcho(text) {
      // Guard against the mic hearing the assistant's own voice through speakers.
      const heard = norm(text); if (!heard) return true;
      const spoken = MH.speaker.currentText || "";
      if (spoken.includes(heard)) return true;
      const words = heard.split(" "); const hit = words.filter((w) => spoken.includes(w)).length;
      return words.length >= 3 && hit / words.length > 0.8;
    }
    _userSpeechStart() { /* real barge-in happens on interim text so noise doesn't cut the AI off */ }
    _interim(text) {
      if (!this.active || this.micMuted) return;
      if (this.state === "speaking") {
        if (text === "…" || (text.split(" ").length >= 2 && !this._isEcho(text)) || (text.length >= 5 && !this._isEcho(text))) {
          MH.speaker.stop(); this._set("listening");        // BARGE-IN: user interrupts the assistant
        } else return;
      }
      this.onInterim(text);
      clearTimeout(this.timer);
    }
    _final(text) {
      if (!this.active || this.micMuted) return;
      if (this.state === "speaking" && this._isEcho(text)) return;
      if (this.state === "speaking") { MH.speaker.stop(); this._set("listening"); }
      this.buffer = (this.buffer + " " + text).trim();
      this.onInterim(this.buffer);
      clearTimeout(this.timer);
      this.timer = setTimeout(() => this._flush(), 900); // short pause = end of the user's turn
    }
    async _flush() {
      const text = this.buffer.trim(); this.buffer = ""; this.onInterim("");
      if (!text || !this.active) return;
      if (this.busy) { this.buffer = text; return; }
      this.busy = true; this._set("thinking"); this.onTranscript("user", text);
      this.abort = new AbortController();
      try {
        const reply = await this.send(text, this.abort.signal);
        if (!this.active) return;
        this.onTranscript("assistant", reply.text, { crisis: reply.crisis });
        if (this.buffer) { this.busy = false; this._set("listening"); this._flush(); return; } // user spoke while thinking
        if (MH.speaker.muted) { this._set("listening"); }
        else { this._set("speaking"); MH.speaker.speak(reply.text, { onEnd: () => { if (this.active && this.state === "speaking") this._set("listening"); } }); }
      } catch (e) {
        if (e.name !== "AbortError" && this.active) { this.onError(e.message || "Something went wrong."); this._set("listening"); }
      } finally { this.busy = false; }
    }
    setMicMuted(m) { this.micMuted = m; if (this.ear) this.ear.setMuted(m); if (m) { MH.speaker.stop(); clearTimeout(this.timer); this.buffer = ""; this.onInterim(""); if (this.state === "speaking") this._set("listening"); } }
    interrupt() { MH.speaker.stop(); if (this.state === "speaking") this._set("listening"); }
    end() {
      if (!this.active && !this.ear) return;
      this.active = false; clearTimeout(this.timer);
      if (this.abort) this.abort.abort();
      MH.speaker.stop(); MH.speaker.onState = () => {};
      if (this.ear) { this.ear.stop(); this.ear = null; }
      if (this.stream) { this.stream.getTracks().forEach((t) => t.stop()); this.stream = null; }
      this._set("idle"); this.onMic("off"); this.onEnd && this.onEnd();
    }
  };
})(window.MH);
