// node --test tests/speech.test.mjs
import assert from "node:assert/strict";
import { test } from "node:test";
import { Listener, StreamingEngine, classifyReply } from "../web/speech.js";

class FakeEngine {
  start(handlers) { this.h = handlers; this.started = (this.started || 0) + 1; }
  stop() { this.stopped = true; }
  cancelSpeech() { this.silenced = true; }
}

const listen = (timeoutMs = 1000) => {
  const engine = new FakeEngine();
  const got = { interim: [], final: [], errors: [], states: [] };
  const listener = new Listener(engine, {
    lang: "en-IN", timeoutMs,
    onInterim: (t) => got.interim.push(t), onFinal: (t) => got.final.push(t),
    onError: (c) => got.errors.push(c), onState: (s) => got.states.push(s),
  });
  return { engine, listener, got };
};

test("only clear words are yes or no", () => {
  for (const s of ["yes", "Yes.", "confirm", "go ahead!"]) assert.equal(classifyReply(s), "yes", s);
  for (const s of ["no", "cancel", "STOP"]) assert.equal(classifyReply(s), "no", s);
  for (const s of ["", "um", "yeah maybe", "yes but not now", "yes no", "okay", "sure", "don't", "confirm later", "नहीं"]) {
    assert.equal(classifyReply(s), "unclear", s);
  }
  assert.equal(classifyReply("yes", 0.4), "unclear");
});

test("interim text is shown, only the final text is delivered, once", () => {
  const { engine, listener, got } = listen();
  listener.start();
  assert.ok(engine.silenced, "our own voice is stopped before listening");
  engine.h.onInterim("show ord");
  engine.h.onFinal("show orders", 0.9);
  engine.h.onFinal("show orders again", 0.9);
  engine.h.onEnd();
  assert.deepEqual(got, { interim: ["show ord"], final: ["show orders"], errors: [], states: [true, false] });
});

test("silence times out and late results are ignored", async () => {
  const { engine, listener, got } = listen(20);
  listener.start();
  await new Promise((r) => setTimeout(r, 40));
  engine.h.onFinal("yes", 1);
  assert.deepEqual(got.errors, ["timeout"]);
  assert.deepEqual(got.final, []);
  assert.ok(engine.stopped);
});

test("a second start while listening does nothing; errors end the turn", () => {
  const { engine, listener, got } = listen();
  listener.start();
  listener.start();
  assert.equal(engine.started, 1);
  engine.h.onError("not-allowed");
  assert.deepEqual(got.errors, ["not-allowed"]);
  assert.equal(listener.active, false);
});

test("the streaming hook says it is not configured", () => {
  let code;
  new StreamingEngine().start({ onError: (c) => { code = c; } });
  assert.equal(code, "not-configured");
});

test("the time limit counts silence, not a long sentence", async () => {
  const { engine, listener, got } = listen(60);
  listener.start();
  for (let i = 0; i < 4; i++) {
    await new Promise((r) => setTimeout(r, 30));
    engine.h.onInterim("still talking");
  }
  assert.deepEqual(got.errors, []);
  listener.abort();
});

test("a longer unclear phrase during a preview is a correction, a single word or yes/no is not", async () => {
  const { isCorrection } = await import("../web/speech.js");
  assert.equal(isCorrection("make it 4"), true);
  assert.equal(isCorrection("no for Verma Electricals"), true);
  assert.equal(isCorrection("hmm"), false);
  assert.equal(isCorrection("umm maybe"), false);
  assert.equal(isCorrection("yes"), false);
  assert.equal(isCorrection("no"), false);
});

test("a long transcription is not cut off by the listening timeout", async () => {
  const engine = new FakeEngine();
  const events = [];
  const listener = new Listener(engine, { lang: "en", timeoutMs: 50, onFinal: (t) => events.push(["final", t]), onError: (c) => events.push(["error", c]), onInterim: () => {} });
  listener.start();
  engine.h.onProcessing("Understanding..."); // recording is over; Whisper needs longer than the listening timeout
  await new Promise((r) => setTimeout(r, 200));
  engine.h.onFinal("a long message", 0.9);
  assert.deepEqual(events, [["final", "a long message"]]);
});

test("spoken() keeps short text and cuts long text at a sentence", async () => {
  const { spoken } = await import("../web/speech.js");
  assert.equal(spoken("Done."), "Done.");
  const long = "First sentence here. ".repeat(40);
  assert.ok(spoken(long).length <= 300 && spoken(long).endsWith("."));
});
