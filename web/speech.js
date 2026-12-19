// Speech behind one small interface, so the engine can be swapped without touching the panel:
//   available, start({lang, onInterim, onFinal(text, confidence), onError(code), onEnd}), stop(), speak(text), cancelSpeech()

const YES = new Set(["yes", "confirm", "go ahead", "yes confirm", "yes go ahead"]);
const NO = new Set(["no", "cancel", "stop", "no cancel"]);
export const MIN_CONFIDENCE = 0.6;

export function clean(text) {
  return String(text || "").toLowerCase().replace(/[^a-z0-9 ]+/g, " ").replace(/\s+/g, " ").trim();
}

/** "yes", "no" or "unclear". The whole utterance must be one of the clear words; callers treat "unclear" as no. */
export function classifyReply(text, confidence = 1) {
  const said = clean(text);
  if (NO.has(said)) return "no";
  if (YES.has(said) && (!confidence || confidence >= MIN_CONFIDENCE)) return "yes"; // 0 = engine gave no score
  return "unclear";
}

/** While a preview waits, a longer unclear phrase ("make it 4", "no, for Verma") is a correction: it goes to the assistant as a new request,
 * which replaces the old preview. One word or noise still just cancels (voice) or asks for yes/no (typed). */
export function isCorrection(text) {
  return classifyReply(text) === "unclear" && clean(text).split(" ").filter(Boolean).length >= 3;
}

/** One listening turn: interim text is shown, only the final text is delivered, silence times out. */
const PROCESSING_MS = 120000;

export class Listener {
  constructor(engine, { lang, timeoutMs, onInterim = () => {}, onFinal, onError = () => {}, onState = () => {}, onLevel = () => {} }) {
    Object.assign(this, { engine, lang, timeoutMs, onInterim, onFinal, onError, onState, onLevel });
    this.turn = 0;
    this.active = false;
  }

  start() {
    if (this.active) return;
    this.engine.cancelSpeech(); // never let our own voice be heard as an answer
    const turn = ++this.turn;
    const current = () => this.active && turn === this.turn;
    this.active = true;
    this.onState(true);
    const wait = () => {
      clearTimeout(this.timer);
      this.timer = setTimeout(() => { if (current()) { this.abort(); this.onError("timeout"); } }, this.timeoutMs);
    };
    wait();
    this.engine.start({
      lang: this.lang,
      onLevel: (level) => { if (current()) this.onLevel(level); },
      onInterim: (text) => { if (current()) { wait(); this.onInterim(text); } },
      // the recording is over and the computer is working it out: that takes longer for a longer message, so the listening timeout must not cut it off
      onProcessing: (text) => {
        if (!current()) return;
        clearTimeout(this.timer);
        this.timer = setTimeout(() => { if (current()) { this.abort(); this.onError("timeout"); } }, PROCESSING_MS);
        this.onInterim(text);
      },
      onFinal: (text, confidence) => { if (current()) { this.done(); this.onFinal(text, confidence); } },
      onError: (code) => { if (current()) { this.done(); this.onError(code); } },
      onEnd: () => { if (current()) { this.done(); this.onError("silence"); } },
    });
  }

  /** Push-to-talk released: ask for the final text, keep waiting for it. */
  release() {
    if (this.active) this.engine.stop();
  }

  abort() {
    if (!this.active) return;
    this.done();
    (this.engine.abort || this.engine.stop).call(this.engine); // a timeout or a cancel must not send the recording away
  }

  done() {
    clearTimeout(this.timer);
    this.active = false;
    this.onState(false);
  }
}

export class BrowserEngine {
  constructor(win = window) {
    this.win = win;
    this.Recognition = win.SpeechRecognition || win.webkitSpeechRecognition;
  }

  get available() { return Boolean(this.Recognition); }

  start({ lang, onInterim, onFinal, onError, onEnd }) {
    const r = new this.Recognition();
    this.recognition = r;
    r.lang = lang;
    r.interimResults = true;
    r.continuous = false;
    r.onresult = (event) => {
      const results = Array.from(event.results);
      const text = results.map((x) => x[0].transcript).join(" ").trim();
      const last = results[results.length - 1];
      if (last.isFinal) onFinal(text, last[0].confidence);
      else onInterim(text);
    };
    r.onerror = (event) => onError(event.error);
    r.onend = onEnd;
    try { r.start(); } catch { onError("start-failed"); }
  }

  stop() { this.recognition?.stop(); }

  speak(text, onDone = () => {}) {
    if (!this.win.speechSynthesis) return onDone();
    this.cancelSpeech();
    const u = new this.win.SpeechSynthesisUtterance(text);
    u.onend = u.onerror = () => onDone();
    this.win.speechSynthesis.speak(u);
  }

  cancelSpeech() { this.win.speechSynthesis?.cancel(); }
}

/** The hook for a streaming recognition service later: same interface, not configured yet. */
export class StreamingEngine {
  get available() { return false; }
  start({ onError }) { onError("not-configured"); }
  stop() {}
  speak(_text, onDone = () => {}) { onDone(); }
  cancelSpeech() {}
}

/** Hears with the server's own model (Whisper) and speaks with its voice (Piper): the browser only records and plays. */
/** Reading a whole long answer aloud is slow: say the first sentences (the screen shows all of it). */
export function spoken(text, max = 300) {
  if (text.length <= max) return text;
  const cut = text.slice(0, max);
  const end = Math.max(cut.lastIndexOf(". "), cut.lastIndexOf("\n"));
  return (end > 80 ? cut.slice(0, end + 1) : cut).trim();
}

export class LocalEngine {
  constructor({ csrf, win = window }) {
    this.csrf = csrf; // () => the current CSRF token
    this.win = win;
    this.heardSpeech = false;
  }

  get available() { return Boolean(this.win.navigator?.mediaDevices?.getUserMedia && this.win.MediaRecorder && this.win.AudioContext); }

  async start({ onInterim, onFinal, onError, onLevel = () => {}, onProcessing = onInterim }) {
    this.cancelled = false;
    this.heardSpeech = false;
    let stream;
    try {
      stream = await this.win.navigator.mediaDevices.getUserMedia({ audio: { echoCancellation: true, noiseSuppression: true } });
    } catch (e) {
      return onError(e?.name === "NotFoundError" ? "audio-capture" : "not-allowed");
    }
    if (this.cancelled) return stream.getTracks().forEach((t) => t.stop());
    const mime = ["audio/webm;codecs=opus", "audio/webm", "audio/ogg;codecs=opus"].find((t) => this.win.MediaRecorder.isTypeSupported(t)) || "";
    const recorder = new this.win.MediaRecorder(stream, mime ? { mimeType: mime } : {});
    const chunks = [];
    const context = new this.win.AudioContext();
    context.resume?.();
    const analyser = context.createAnalyser();
    analyser.fftSize = 1024;
    context.createMediaStreamSource(stream).connect(analyser);
    const samples = new Float32Array(analyser.fftSize);
    let floor = 0, calibrating = 0, lastTick = 0, quietSince = performance.now();
    const began = quietSince;
    Object.assign(this, { stream, recorder, context });
    recorder.ondataavailable = (e) => { if (e.data.size) chunks.push(e.data); };
    recorder.onstop = () => this.upload(chunks, recorder.mimeType || mime, { onProcessing, onFinal, onError });
    recorder.start();
    this.meter = setInterval(() => {
      analyser.getFloatTimeDomainData(samples);
      const rms = Math.sqrt(samples.reduce((s, v) => s + v * v, 0) / samples.length);
      onLevel(Math.min(1, rms * 8));
      const now = performance.now();
      if (now - began < 400) { floor = Math.max(floor, rms); calibrating += 1; return; } // the room's own noise, measured before anyone speaks
      if (rms > Math.max(floor * 3, 0.02)) {
        this.heardSpeech = true;
        quietSince = now;
        if (now - lastTick > 1000) { lastTick = now; onInterim("Listening..."); } // keeps the silence timeout from ending a long sentence
      }
      if ((this.heardSpeech && now - quietSince > (now - began > 8000 ? 3000 : 1500)) || now - began > 120000) this.stop(); // a long message gets longer pauses; two minutes at most
    }, 50);
  }

  release() {
    clearInterval(this.meter);
    this.context?.close?.();
    this.stream?.getTracks().forEach((t) => t.stop());
  }

  /** Done talking (silence, or push-to-talk released): send what was recorded. */
  stop() {
    if (this.recorder?.state === "recording") this.recorder.stop();
    this.release();
  }

  abort() {
    this.cancelled = true;
    if (this.recorder?.state === "recording") this.recorder.stop();
    this.release();
  }

  async upload(chunks, mime, { onProcessing, onFinal, onError }) {
    if (this.cancelled) return;
    if (!this.heardSpeech) return onError("no-speech");
    onProcessing("Understanding...");
    try {
      const response = await fetch("/speech/transcribe", { method: "POST", headers: { "Content-Type": mime || "audio/webm", "X-CSRF-Token": this.csrf() }, body: new Blob(chunks, { type: mime }) });
      if (!response.ok) return onError("network");
      const { text, confidence } = await response.json();
      if (this.cancelled) return;
      if (!text) onError("no-speech");
      else onFinal(text, confidence);
    } catch {
      onError("network");
    }
  }

  speak(text, onDone = () => {}) {
    this.cancelSpeech();
    const control = (this.control = new AbortController());
    fetch("/speech/speak", { method: "POST", signal: control.signal, headers: { "Content-Type": "application/json", "X-CSRF-Token": this.csrf() }, body: JSON.stringify({ text: spoken(text) }) })
      .then((r) => (r.ok ? r.blob() : Promise.reject(new Error("speak"))))
      .then((blob) => {
        const audio = (this.audio = new Audio(URL.createObjectURL(blob)));
        audio.onended = audio.onerror = () => { URL.revokeObjectURL(audio.src); onDone(); };
        return audio.play();
      })
      .catch(() => { if (!control.signal.aborted) onDone(); });
  }

  cancelSpeech() {
    this.control?.abort();
    this.audio?.pause();
    this.audio = null;
  }
}
