"""The demo script, spoken, through the whole real path: a real Chrome window on the demo Dolibarr, the Voice drawer inside it,
the panel's own recording and silence detection, the local Whisper model on the server, the assistant, the preview, a click on
Confirm, and then a check that Dolibarr itself shows the record that was made. Windows text-to-speech supplies the voice, fed as
the microphone's audio track (so no one has to talk). Demo instance only; reset first, panel running (the real one, or
scripts/run_standin.py when the model key has no balance).

    python scripts/demo_voice.py [--lines N] [--shots]   # --shots saves screenshots to var/shots/
"""

import base64
import json
import os
import re
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from demo_run import ROOT, SCRIPT, DolibarrClient, load_settings
from playwright.sync_api import Error as PlaywrightError
from playwright.sync_api import TimeoutError as Timeout
from playwright.sync_api import sync_playwright

DOLIBARR = "http://127.0.0.1:8081/"
SHOTS = ROOT / "var" / "shots"
# the microphone, replaced by the next utterance as an audio track; everything after getUserMedia is the panel's real code
FEED = """
navigator.mediaDevices.getUserMedia = async () => {
  const context = new AudioContext(), out = context.createMediaStreamDestination(), source = context.createBufferSource();
  const bytes = Uint8Array.from(atob(window.nextUtterance || ''), (c) => c.charCodeAt(0));
  source.buffer = await context.decodeAudioData(bytes.buffer);
  source.connect(out);
  source.start(context.currentTime + 0.7);
  return out.stream;
};
"""
SAY = (
    "Add-Type -AssemblyName System.Speech; $s = New-Object System.Speech.Synthesis.SpeechSynthesizer; "
    "$s.SelectVoice('Microsoft Zira Desktop'); $s.SetOutputToWaveFile($env:SAY_FILE); $s.Speak($env:SAY_TEXT); $s.Dispose()"
)
SPOKEN = {"{quote}": "that quote", "{order}": "that order", "{invoice}": "that invoice"}


def utterance(text: str, folder: Path) -> str:
    wav = folder / "say.wav"
    subprocess.run(["powershell", "-NoProfile", "-Command", SAY], check=True, env={**os.environ, "SAY_FILE": str(wav), "SAY_TEXT": text})
    return base64.b64encode(wav.read_bytes()).decode()


def panel(page):
    for _ in range(40):  # the panel's frame is briefly gone while Dolibarr moves to another page
        frame = next((f for f in page.frames if f.url.startswith("http://127.0.0.1:8000")), None)
        if frame:
            return frame
        page.wait_for_timeout(500)
    raise RuntimeError("the panel frame did not come back")


def wait_panel(page):
    page.frame_locator("#voice-drawer iframe").locator("#panel:not([hidden])").wait_for(timeout=20000)


def answered(page, before: int) -> str:
    """Waits for a new answer line, a preview or a notice (nothing heard) and returns what it says."""
    f = panel(page)
    try:
        f.wait_for_function("n => document.querySelectorAll('#log li').length > n + 1 || !document.querySelector('#notice').hidden || !document.querySelector('#preview').hidden",
                            arg=before, timeout=120000)
    except Timeout:
        return "(no answer in 120 s)"
    f.page.wait_for_timeout(400)
    if not f.locator("#preview").is_hidden():
        return "PREVIEW: " + f.locator("#preview-text").text_content()
    if not f.locator("#notice").is_hidden():
        return "NOTICE: " + f.locator("#notice").text_content()
    return f.locator("#log li:not(.me)").last.text_content()


def say(page, text: str, folder: Path) -> str:
    f = panel(page)
    before = f.locator("#log li").count()
    f.evaluate("([a]) => { window.nextUtterance = a; document.querySelector('#transcript').textContent = ''; document.querySelector('#notice').hidden = true; }", [utterance(text, folder)])
    f.click("#mic")
    return answered(page, before)


def main() -> int:
    s = load_settings()
    base = str(s.dolibarr_base_url)
    assert base.startswith("http://127.0.0.1:8081"), "demo instance only"
    secrets = ROOT.parent / "secrets"
    key = re.search(r"api_key\s*=\s*(\S+)", (secrets / "dolibarr-admin.txt").read_text(encoding="utf-8")).group(1)
    password = json.loads((secrets / "demo-users.txt").read_text(encoding="utf-8"))["demo_admin"]
    client = DolibarrClient(key, base_url=base)
    lines = SCRIPT[: int(sys.argv[sys.argv.index("--lines") + 1])] if "--lines" in sys.argv else SCRIPT
    shots = "--shots" in sys.argv
    SHOTS.mkdir(parents=True, exist_ok=True)
    known = {"bank": client.get("/bankaccounts", limit=1)[0]["label"]}
    failed = 0
    with tempfile.TemporaryDirectory() as tmp, sync_playwright() as p:
        browser = p.chromium.launch(channel="chrome", headless=False, args=["--autoplay-policy=no-user-gesture-required"])
        page = browser.new_context(viewport={"width": 1440, "height": 900}).new_page()
        page.context.grant_permissions(["microphone"])
        page.add_init_script(FEED)
        page.goto(DOLIBARR)
        page.fill("#username", "demo_admin")
        page.fill("#password", password)
        page.click("input[type=submit]")
        page.wait_for_load_state("networkidle")
        page.wait_for_selector("#voice-fab", timeout=20000, state="attached")  # the module adds it after the page loads
        page.click("#voice-fab")
        frame = page.frame_locator("#voice-drawer iframe")
        frame.locator("#username").fill("demo_admin")
        frame.locator("#password").fill(password)
        frame.locator("#login button[type=submit]").click()
        wait_panel(page)
        frame.locator("#mute").check()
        for n, (template, want, tool) in enumerate(lines, 1):
            for k, v in SPOKEN.items():
                template = template.replace(k, v)
            text = template.format(**known)
            page.wait_for_timeout(12000)  # a person's pace: faster than this meets the write limit
            wait_panel(page)
            shown = [say(page, text, Path(tmp))]
            heard = panel(page).locator("#transcript").text_content()
            for _ in range(4):
                if "PREVIEW" not in shown[-1]:
                    break
                if want == "Created proposal" and "DRAFT order" in shown[-1]:  # a person reads the preview and refuses the wrong one
                    panel(page).click("#cancel")
                    break
                if shots:
                    page.screenshot(path=SHOTS / f"{n:02d}_preview.png")
                panel(page).click("#confirm")  # only a click confirms; "yes" would not
                page.wait_for_timeout(2000)  # Dolibarr then shows the record, and the panel reloads inside that page
                page.wait_for_load_state("load")
                page.wait_for_timeout(1500)
                for _ in range(30):  # the real model answers slowly (the follow-up step takes 1-6 s), and Dolibarr may move to the record page at any moment
                    try:
                        wait_panel(page)
                        panel(page).locator("#history summary").click(timeout=8000)
                        latest = panel(page).locator("#log li:not(.me)").last.text_content() or ""
                        if latest != shown[-1] and "PREVIEW" not in latest[:12]:
                            shown.append(latest)
                            break
                        if latest != shown[-1] and _ > 20:  # a second preview (the next step) is also a result
                            shown.append(latest)
                            break
                    except PlaywrightError:
                        pass
                    page.wait_for_timeout(1500)
            out = "\n".join(shown)
            ok = want.lower() in out.lower() and ("Verma" not in template or "verma" in out.lower())
            failed += not ok
            print(f"{'PASS' if ok else 'FAIL'} said:  {text}\n     heard: {heard}\n     tool:  {tool or '(none)'}   Dolibarr is showing: {page.url.split('8081')[-1]}", flush=True)
            if not ok:
                print("     got:   " + out[:600].replace("\n", "\n            "), flush=True)
                try:  # the page may have moved to the record at this very moment
                    if panel(page).locator("#preview").is_visible():
                        panel(page).click("#cancel", timeout=5000)
                except PlaywrightError:
                    pass
            for kind, path, word in (("quote", "/proposals", "Created proposal"), ("order", "/orders", "Created order"), ("invoice", "/invoices", "Created invoice")):
                if word in out:
                    newest = client.get(path, sortfield="t.rowid", sortorder="DESC", limit=1)[0]
                    known[kind] = newest["ref"]
                    waited = time.monotonic()
                    for _ in range(120):  # Dolibarr moves to the record once the write has finished
                        if f"id={newest['id']}" in page.url:
                            break
                        page.wait_for_timeout(500)
                    print(f"     record page shown after a further {time.monotonic() - waited:.0f} s", flush=True)
                    page.wait_for_timeout(1000)
                    if f"id={newest['id']}" not in page.url or newest["ref"] not in page.content():  # the point of the module: Dolibarr shows what was made
                        print(f"     NOT SHOWN in Dolibarr: {newest['ref']} (page {page.url})", flush=True)
                        failed += 1
            if shots:
                page.screenshot(path=SHOTS / f"{n:02d}_after.png")
        browser.close()
    print(f"{len(lines) - failed}/{len(lines)} steps passed by voice")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
