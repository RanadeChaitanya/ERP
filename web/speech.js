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

/** One listening turn: interim text is shown, only the final text is delivered, silence times out. */
export class Listener {
  constructor(engine, { lang, timeoutMs, onInterim = () => {}, onFinal, onError = () => {}, onState = () => {} }) {
    Object.assign(this, { engine, lang, timeoutMs, onInterim, onFinal, onError, onState });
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
      onInterim: (text) => { if (current()) { wait(); this.onInterim(text); } },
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
    this.engine.stop();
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
