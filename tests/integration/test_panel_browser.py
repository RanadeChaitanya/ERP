"""The panel in a real browser (installed Microsoft Edge, headless), with a fake model and a mock Dolibarr."""

import json
import socket
import threading
import time

import httpx
import pytest
import uvicorn

from app.llm.adapter import ModelReply
from app.llm.providers.fake import FakeAdapter
from app.main import create_app

from ..unit.conftest import PASSWORD, fake_dolibarr, settings  # noqa: F401

sync_api = pytest.importorskip("playwright.sync_api")

FAKE_ENGINE = """
window.voiceEngine = {
  available: true, spoken: [], handlers: null,
  start(h) { this.handlers = h; }, stop() {},
  speak(text, done) { this.spoken.push(text); done && done(); }, cancelSpeech() {},
};
"""


@pytest.fixture(scope="module")
def browser():
    with sync_api.sync_playwright() as p:
        try:
            b = p.chromium.launch(channel="msedge")
        except sync_api.Error:
            pytest.skip("Microsoft Edge is not available")
        yield b
        b.close()


@pytest.fixture
def served(settings):  # noqa: F811
    model = FakeAdapter()
    s = settings.model_copy(update={"feature_orchestrator": True, "feature_web_panel": True, "cookie_secure": True})
    app = create_app(s, transport=httpx.MockTransport(fake_dolibarr), model=model)
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    server = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=port, log_level="warning", log_config=None))
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    while not server.started:
        time.sleep(0.05)
    yield f"http://localhost:{port}/", model
    server.should_exit = True
    thread.join(10)


@pytest.fixture
def page(browser, served):
    context = browser.new_context()
    context.add_init_script(FAKE_ENGINE)
    page = context.new_page()
    page.set_default_timeout(10000)
    problems = []
    page.on("pageerror", lambda e: problems.append(str(e)))
    page.goto(served[0])
    yield page
    context.close()
    assert not problems


def sign_in(page):
    page.fill("#username", "asha")
    page.fill("#password", PASSWORD)
    page.click("#login button[type=submit]")
    page.wait_for_selector("#panel:not([hidden])")


def type_request(page, text):
    page.fill("#text", text)
    page.press("#text", "Enter")


def say(page, text, confidence=0.9):
    page.evaluate("([t, c]) => { document.querySelector('#mic').dispatchEvent(new PointerEvent('pointerdown')); window.voiceEngine.handlers.onFinal(t, c); }", [text, confidence])


def preview_response(route, sensitive=False):
    """What the server will answer once writes exist (Phase D): the panel must render it now."""
    body = {
        "kind": "confirm",
        "screen": "Create a DRAFT order for <b>Sharma</b>: 2 x Widget.",
        "spoken": "Please confirm the draft order.",
        "choices": [],
        "token": "tok-1",
        "sensitive": sensitive,
        "challenge": "418" if sensitive else None,
        "trace_id": "t",
    }
    route.fulfill(content_type="text/event-stream", body=f"event: result\ndata: {json.dumps(body)}\n\n")


def open_preview(page, sensitive=False):
    calls = []

    def decide(route):
        calls.append((route.request.url.rsplit("/", 1)[1], route.request.post_data_json))
        route.fulfill(json={"message": "ok"})

    page.route("**/command/stream", lambda r: preview_response(r, sensitive))
    page.route("**/confirm", decide)
    page.route("**/cancel", decide)
    type_request(page, "order two widgets for Sharma")
    page.wait_for_selector("#preview:not([hidden])")
    return calls


def test_typed_request_is_answered_and_the_cookie_is_not_readable(page, served):
    sign_in(page)
    served[1].script.append(ModelReply(text="Which customer?"))
    type_request(page, "show the balance")
    page.wait_for_selector("#result:not([hidden])")
    assert page.inner_text("#result-text") == "Which customer?"
    assert page.evaluate("window.voiceEngine.spoken") == ["Which customer?"]
    assert page.evaluate("document.cookie + JSON.stringify(localStorage)") == "{}"
    page.reload()
    page.wait_for_selector("#panel:not([hidden])")  # the session survives a reload
    page.click("#logout")
    page.wait_for_selector("#login:not([hidden])")


def test_preview_shows_the_server_text_as_text_with_the_right_controls(page):
    sign_in(page)
    calls = open_preview(page)
    assert page.inner_text("#preview-text") == "Create a DRAFT order for <b>Sharma</b>: 2 x Widget."
    assert page.is_visible("#confirm") and page.is_visible("#cancel") and not page.is_visible("#challenge-box")
    assert calls == []


@pytest.mark.parametrize(
    "said,confidence,expected", [("umm maybe", 0.9, "cancel"), ("no", 0.9, "cancel")]
)
def test_only_a_clear_no_or_unclear_speech_ends_a_preview_and_never_a_yes(page, said, confidence, expected):
    sign_in(page)
    calls = open_preview(page)
    say(page, said, confidence)
    page.wait_for_selector("#preview", state="hidden")
    assert calls == [(expected, {"token": "tok-1"})]


@pytest.mark.parametrize("said", ["make it 4", "yes but change it"])
def test_a_longer_unclear_phrase_is_a_correction_sent_as_a_new_request_and_never_a_yes(page, said):
    sign_in(page)
    calls = open_preview(page)
    sent = []
    page.route("**/command/stream", lambda r: (sent.append(r.request.post_data_json["text"]), preview_response(r)))
    say(page, said)
    page.wait_for_timeout(1500)
    assert sent == [said] and calls == []  # a new request went out; nothing was confirmed and no cancel was needed


@pytest.mark.parametrize("said", ["Yes.", "yes go ahead", "confirm"])
def test_a_spoken_yes_never_confirms_only_the_button_does(page, said):
    sign_in(page)
    calls = open_preview(page)
    say(page, said, 0.99)
    page.wait_for_selector("#notice:not([hidden])")
    assert calls == [] and page.is_visible("#preview") and "press Confirm" in page.inner_text("#notice")
    page.click("#confirm")
    page.wait_for_selector("#preview", state="hidden")
    assert calls == [("confirm", {"token": "tok-1"})]


def test_silence_confirms_nothing(page):
    sign_in(page)
    calls = open_preview(page)
    page.evaluate("document.querySelector('#mic').dispatchEvent(new PointerEvent('pointerdown')); window.voiceEngine.handlers.onEnd()")
    assert calls == [] and "Nothing has been confirmed" in page.inner_text("#status")


def test_a_sensitive_action_needs_the_button_and_the_code(page):
    sign_in(page)
    calls = open_preview(page, sensitive=True)
    assert "418" not in " ".join(page.evaluate("window.voiceEngine.spoken"))
    say(page, "yes")
    page.click("#confirm")  # no code yet
    assert calls == []
    page.click("#challenge-read")
    assert page.evaluate("window.voiceEngine.spoken.at(-1)") == "4 1 8"
    page.fill("#challenge", "418")
    page.click("#confirm")
    page.wait_for_selector("#preview", state="hidden")
    assert calls == [("confirm", {"token": "tok-1", "challenge": "418"})]


def test_without_speech_the_panel_still_works_typed(browser, served):
    context = browser.new_context()
    context.add_init_script("window.voiceEngine = { available: false, speak(t, d) { d && d(); }, cancelSpeech() {} };")
    page = context.new_page()
    page.goto(served[0])
    sign_in(page)
    assert page.is_disabled("#mic") and "Typing works" in page.inner_text("#notice")
    served[1].script.append(ModelReply(text="Which one?"))
    type_request(page, "find a customer")
    page.wait_for_selector("#result:not([hidden])")
    context.close()


def test_a_tap_keeps_listening_until_the_second_tap(page):
    sign_in(page)
    page.evaluate("window.voiceEngine.stops = 0; window.voiceEngine.stop = function () { this.stops++; };")
    page.click("#mic")
    assert page.evaluate("window.voiceEngine.stops") == 0 and "Listening" in page.inner_text("#mic")
    page.click("#mic")
    assert page.evaluate("window.voiceEngine.stops") == 1
