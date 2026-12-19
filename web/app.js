// The panel. It shows what the server says, word for word, and only ever inserts it as text (never as HTML).
import { BrowserEngine, Listener, LocalEngine, classifyReply, clean, isCorrection } from "./speech.js";

const $ = (id) => document.getElementById(id);
let engine = window.voiceEngine || new BrowserEngine(); // tests may supply their own; the server's own models replace it below when configured
const embedded = window.parent !== window; // shown inside the Dolibarr drawer
const parentOrigin = location.ancestorOrigins?.[0] || (document.referrer ? new URL(document.referrer).origin : "");
if (embedded) document.body.classList.add("embedded");
const remembered = JSON.parse(sessionStorage.getItem("voice-log") || "[]"); // survives Dolibarr moving to another page
const NOT_HEARD = {
  "not-allowed": "The microphone is blocked. Allow it in the browser, or type instead.",
  "service-not-allowed": "Speech recognition is not allowed here. Please type instead.",
  "audio-capture": "No microphone was found. Please type instead.",
  network: "Speech recognition needs a network connection. Please type instead.",
  "not-configured": "Speech recognition is not set up. Please type instead.",
};

const NO_SPEECH = "Speech recognition is not available in this browser. Typing works.";

const HOLD_MS = 500;
let csrf = null;
let pending = null; // {token, sensitive} while a preview waits for yes or no
let busy = false;
let config = { speech_language: "en-IN", speech_timeout_seconds: 8, stop_phrase: "stop listening" };
let listener = null;

// ---- small helpers for the parts of the page

function status(text) { $("status").textContent = text; }

function notice(text) {
  $("notice").textContent = text;
  $("notice").hidden = !text;
}

function logLine(text, mine = false, steps = [], keep = true) {
  const li = document.createElement("li");
  li.textContent = text;
  if (mine) li.className = "me";
  if (steps.length) {
    const small = document.createElement("small");
    small.textContent = steps.join(" > ");
    li.append(small);
  }
  $("log").append(li);
  if (keep) {
    remembered.push({ text, mine, steps });
    sessionStorage.setItem("voice-log", JSON.stringify(remembered.slice(-40)));
  }
}

/** Asks the Dolibarr page around us (if any) to show a record. The page checks who is asking and where to. */
function openInDolibarr(path) {
  if (embedded && path) window.parent.postMessage({ type: "voice-open", path }, parentOrigin || "*");
}

async function api(path, body) {
  const headers = { "Content-Type": "application/json" };
  if (csrf) headers["X-CSRF-Token"] = csrf;
  return fetch(path, { method: body === undefined ? "GET" : "POST", headers, body: body === undefined ? undefined : JSON.stringify(body) });
}

// Read a reply aloud (unless muted), then call `then`, which decides what happens next.
function speak(text, then = () => {}) {
  if ($("mute").checked || !text) return then();
  engine.speak(text, then);
}

function listenAgain() {
  if ($("handsfree").checked && listener && !busy) listener.start();
}

// Show the sign-in form or the panel. Signing out also wipes the conversation kept in this tab.
function signedIn(me) {
  csrf = me?.csrf_token || null;
  $("login").hidden = Boolean(me);
  $("panel").hidden = !me;
  $("who").hidden = !me;
  $("dock").hidden = !me;
  if (me && !engine.available) notice(NO_SPEECH);
  $("who-name").textContent = me ? `${me.display_name || me.login} (${me.roles.join(", ") || "no voice role"})` : "";
  if (!me) {
    pending = null;
    $("preview").hidden = $("result").hidden = true;
    $("log").replaceChildren();
    remembered.length = 0;
    sessionStorage.removeItem("voice-log");
    listener?.abort();
    engine.cancelSpeech();
  }
}

function sessionEnded() {
  signedIn(null);
  notice("Your session ended. Please sign in again.");
}

// Draw one answer from the server. kind "confirm" opens the Confirm card; anything else is a result, a question
// (with numbered buttons) or a problem.
function show(result) {
  pending = null;
  $("preview").hidden = $("result").hidden = true;
  $("choices").replaceChildren();
  logLine(result.screen, false, result.steps || []);
  $("steps").hidden = !(result.steps || []).length;
  $("steps").textContent = (result.steps || []).join(" > ");
  $("open").hidden = !(embedded && result.link);
  $("open").onclick = () => openInDolibarr(result.link);
  if (result.kind === "confirm" && result.token) {
    pending = { token: result.token, sensitive: result.sensitive };
    $("preview-text").textContent = result.screen;
    $("challenge-box").hidden = !result.sensitive;
    $("challenge-code").textContent = result.challenge || "";
    $("challenge").value = "";
    $("confirm").disabled = $("cancel").disabled = false;
    $("preview").hidden = false;
    status("Waiting for your answer");
  } else {
    $("result-title").textContent = { clarify: "Reply", blocked: "Not done", error: "Problem" }[result.kind] || "Result";
    $("result-text").textContent = result.screen;
    for (const [i, name] of (result.choices || []).entries()) {
      const b = document.createElement("button");
      b.type = "button";
      b.textContent = `${i + 1}. ${name}`;
      b.addEventListener("click", () => send(String(i + 1)));
      $("choices").append(b);
    }
    $("result").hidden = false;
    status("Done");
  }
  // after a change, Dolibarr shows the record once the reply has been spoken (the page reloads and would cut it off)
  const follow = $("follow").checked && result.kind === "done" && result.link;
  let moved = false;
  const next = () => { if (moved) return; moved = true; if (follow) openInDolibarr(result.link); listenAgain(); };
  setTimeout(next, 6000); // a reply that never finishes playing must not keep Dolibarr from showing the record
  speak(result.spoken, next);
}

// The server streams "status" lines while it works and one "result" at the end (server-sent events).
function parseEvent(block) {
  const name = /^event: (.*)$/m.exec(block)?.[1];
  const data = /^data: (.*)$/m.exec(block)?.[1];
  return name && data ? [name, JSON.parse(data)] : null;
}

/** Sends a request once. If the connection drops we say so and do NOT send it again. */
async function send(text) {
  if (busy || !text.trim()) return;
  if (pending) return answer(classifyReply(text), "typed", text);
  busy = true;
  notice("");
  logLine(text, true);
  status("Thinking");
  let result = null;
  try {
    const response = await api("/command/stream", { text });
    if (response.status === 401) return sessionEnded();
    if (!response.ok) throw new Error((await response.json()).message);
    const reader = response.body.pipeThrough(new TextDecoderStream()).getReader();
    let buffer = "";
    for (;;) {
      const { value, done } = await reader.read();
      if (done) break;
      buffer += value;
      const blocks = buffer.split("\n\n");
      buffer = blocks.pop();
      for (const [name, data] of blocks.map(parseEvent).filter(Boolean)) {
        if (name === "status") status({ reading: "Looking it up", previewing: "Preparing the preview" }[data.state] || "Thinking");
        else if (name === "result") result = data;
        else result = { kind: "error", screen: data.message, spoken: data.message };
      }
    }
    if (!result) throw new Error("");
  } catch (e) {
    const message = e instanceof TypeError || !e.message ? "The connection was lost. Check, then ask again." : e.message;
    result = { kind: "error", screen: message, spoken: message };
  } finally {
    busy = false;
  }
  show(result);
}

/** yes | no | unclear, from voice or keyboard. Only a clear yes can confirm, and never a sensitive action. */
async function answer(reply, how, lastText = "") {
  if (!pending) return;
  if (reply === "yes") { // a spoken or typed yes never confirms: only the button does
    const message = "To go ahead, press Confirm. Saying yes does not confirm.";
    notice(message);
    return speak(message);
  }
  if (reply === "unclear" && isCorrection(lastText)) { // a correction: a new request that replaces this preview
    pending = null;
    $("preview").hidden = true;
    return send(lastText);
  }
  if (reply === "unclear" && how === "typed") return notice("Please answer yes or no, or use the buttons. Nothing has been done.");
  return decide("/cancel");
}

/** The token is dropped before the request goes out, so one preview can be answered at most once. */
async function decide(path) {
  const current = pending;
  if (!current || busy) return;
  const body = { token: current.token };
  if (path === "/confirm" && current.sensitive) {
    body.challenge = $("challenge").value.trim();
    if (!body.challenge) return notice("Type the code shown above first.");
  }
  pending = null;
  busy = true;
  $("confirm").disabled = $("cancel").disabled = true;
  status(path === "/confirm" ? "Doing it" : "Cancelling");
  let message;
  try {
    const response = await api(path, body);
    if (response.status === 401) return sessionEnded();
    const data = await response.json();
    if (data.kind) {
      busy = false;
      $("preview").hidden = true;
      notice("");
      return show(data);
    }
    message = data.message; // an error answer
  } catch {
    message = "The connection was lost. It may or may not have happened: check in Dolibarr before trying again.";
  } finally {
    busy = false;
  }
  $("preview").hidden = true;
  notice("");
  show({ kind: "done", screen: message, spoken: message });
}

// What the microphone heard. While a preview is waiting it can only be an answer or a correction.
function heard(text, confidence) {
  $("transcript").textContent = text;
  if (clean(text) === clean(config.stop_phrase) || (!pending && clean(text) === "stop")) {
    $("handsfree").checked = false;
    engine.cancelSpeech();
    return status("Stopped listening");
  }
  if (pending) return answer(classifyReply(text, confidence), "voice", text);
  send(text);
}

// The microphone failed or heard nothing: say why, and never treat silence as an answer.
function notHeard(code) {
  if (code === "timeout" || code === "silence" || code === "no-speech" || code === "aborted") {
    $("handsfree").checked = false; // silence ends hands-free; it never answers a preview with yes
    status(pending ? "I heard nothing. Nothing has been confirmed." : "I did not hear anything.");
    notice("I did not hear anything. Check that Chrome is using the right microphone, then tap the button and speak.");
    return;
  }
  $("handsfree").checked = false;
  notice(NOT_HEARD[code] || "I could not hear you. Please type instead.");
  status("Ready");
}

// Wire the microphone button (tap to talk, or hold and release) and the hands-free box.
function setUpSpeech() {
  if (!engine.available) {
    $("mic").disabled = $("handsfree").disabled = true;
    $("mic-label").textContent = "No microphone";
    return;
  }
  listener = new Listener(engine, {
    lang: config.speech_language,
    timeoutMs: config.speech_timeout_seconds * 1000,
    onInterim: (text) => { $("transcript").textContent = text; },
    onFinal: heard,
    onError: notHeard,
    onLevel: (level) => { document.documentElement.style.setProperty("--level", level.toFixed(2)); $("mic").style.setProperty("--level", level.toFixed(2)); },
    onState: (on) => {
      $("mic").setAttribute("aria-pressed", String(on));
      $("mic-label").textContent = on ? "Listening... tap to stop" : "Tap to talk";
      document.body.classList.toggle("listening", on);
      if (!on) { document.documentElement.style.setProperty("--level", "0"); $("mic").style.setProperty("--level", "0"); }
      if (on) status("Listening");
    },
  });
  let pressedAt = 0;
  const press = (e) => {
    if (busy || e.repeat) return;
    e.preventDefault();
    if (listener.active) { pressedAt = 0; return listener.release(); } // second tap
    pressedAt = Date.now();
    listener.start();
  };
  const lift = () => { if (pressedAt && Date.now() - pressedAt >= HOLD_MS) listener.release(); };
  $("mic").addEventListener("pointerdown", press);
  $("mic").addEventListener("pointerup", lift);
  $("mic").addEventListener("pointercancel", lift);
  $("mic").addEventListener("keydown", (e) => { if (e.key === " " || e.key === "Enter") press(e); });
  $("mic").addEventListener("keyup", (e) => { if (e.key === " " || e.key === "Enter") lift(); });
  $("handsfree").addEventListener("change", () => ($("handsfree").checked ? listener.start() : listener.abort()));
}

$("login").addEventListener("submit", async (e) => {
  e.preventDefault();
  notice("");
  const response = await api("/login", { username: $("username").value, password: $("password").value });
  $("password").value = "";
  const data = await response.json();
  if (!response.ok) return notice(data.message);
  signedIn(data);
  $("text").focus();
});

$("logout").addEventListener("click", async () => {
  await api("/logout", {});
  signedIn(null);
});

$("command").addEventListener("submit", (e) => {
  e.preventDefault();
  const text = $("text").value;
  $("text").value = "";
  send(text);
});

$("confirm").addEventListener("click", () => decide("/confirm"));
$("cancel").addEventListener("click", () => decide("/cancel"));
$("challenge-read").addEventListener("click", () => engine.speak([...$("challenge-code").textContent].join(" ")));
$("mute").addEventListener("change", () => engine.cancelSpeech());

// ---- start: read the settings, pick the speech engine, restore the conversation, and see if we are signed in
config = await (await api("/config")).json();
if (!window.voiceEngine && config.speech_engine === "local") {
  const local = new LocalEngine({ csrf: () => csrf || "" });
  if (local.available) engine = local;
}
$("engine-tag").textContent = window.voiceEngine ? "" : engine instanceof LocalEngine ? "Hearing: on this computer" : "Hearing: browser";
for (const line of remembered) logLine(line.text, line.mine, line.steps, false);
setUpSpeech();
const me = await api("/me");
signedIn(me.ok ? await me.json() : null);
