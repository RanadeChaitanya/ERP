"""The demo script of demo_run.py, spoken: Windows text-to-speech makes each line, a real Chrome window on the panel hears it
through its own speech recognition (fed as an audio track instead of the microphone, so no one has to talk), and the panel is
worked as a person would: "yes" by voice, the code typed for sensitive actions. Demo instance only; reset first, panel running.
Needs a network: Chrome's recognition runs on Google's servers. `--lines N` stops after N lines."""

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
from playwright.sync_api import TimeoutError as Timeout
from playwright.sync_api import sync_playwright

PANEL = "http://localhost:8000/"
FEED = """
const Recognition = window.webkitSpeechRecognition;
const start = Recognition.prototype.start;
Recognition.prototype.start = function () {
  const audio = new AudioContext(), out = audio.createMediaStreamDestination(), source = audio.createBufferSource();
  const bytes = Uint8Array.from(atob(window.nextUtterance), (c) => c.charCodeAt(0));
  audio.decodeAudioData(bytes.buffer).then((buffer) => {
    source.buffer = buffer;
    source.connect(out);
    start.call(this, out.stream.getAudioTracks()[0]);
    source.start(audio.currentTime + 1.5);
  });
};
"""
SAY = (
    "Add-Type -AssemblyName System.Speech; $s = New-Object System.Speech.Synthesis.SpeechSynthesizer; "
    "$s.SelectVoice('Microsoft Zira Desktop'); $s.SetOutputToWaveFile($env:SAY_FILE); $s.Speak($env:SAY_TEXT); $s.Dispose()"
)


def utterance(text: str, folder: Path) -> str:
    wav = folder / "say.wav"
    subprocess.run(["powershell", "-NoProfile", "-Command", SAY], check=True, env={**os.environ, "SAY_FILE": str(wav), "SAY_TEXT": text})
    return base64.b64encode(wav.read_bytes()).decode()


def speak(page, text: str, folder: Path) -> str:
    """One spoken turn. Returns what the panel answered, or why nothing was heard."""
    before = page.locator("#log li:not(.me)").count()
    page.evaluate("([a]) => { window.nextUtterance = a; document.querySelector('#transcript').textContent = ''; "
                  "document.querySelector('#notice').hidden = true; }", [utterance(text, folder)])
    page.click("#mic")
    return answered(page, before)


def answered(page, before: int) -> str:
    try:
        page.wait_for_function(
            "n => document.querySelectorAll('#log li:not(.me)').length > n || !document.querySelector('#notice').hidden",
            arg=before, timeout=90000)
    except Timeout:
        return "(no answer in 90 s)"
    if page.locator("#log li:not(.me)").count() > before:
        return page.locator("#log li:not(.me)").last.inner_text()
    return "NOT HEARD: " + page.locator("#notice").inner_text()


def main() -> int:
    s = load_settings()
    base = str(s.dolibarr_base_url)
    assert base.startswith("http://127.0.0.1:8081"), "demo instance only"
    secrets = ROOT.parent / "secrets"
    key = re.search(r"api_key\s*=\s*(\S+)", (secrets / "dolibarr-admin.txt").read_text(encoding="utf-8")).group(1)
    password = json.loads((secrets / "demo-users.txt").read_text(encoding="utf-8"))["demo_admin"]
    client = DolibarrClient(key, base_url=base)
    lines = SCRIPT[: int(sys.argv[sys.argv.index("--lines") + 1])] if "--lines" in sys.argv else SCRIPT
    known = {"bank": client.get("/bankaccounts", limit=1)[0]["label"]}
    ids: dict[str, str] = {}
    failed = 0
    with tempfile.TemporaryDirectory() as tmp, sync_playwright() as p:
        browser = p.chromium.launch(channel="chrome", headless=False, args=["--autoplay-policy=no-user-gesture-required"])
        page = browser.new_page()
        page.context.grant_permissions(["microphone"], origin=PANEL)
        page.add_init_script(FEED)
        page.goto(PANEL)
        page.fill("#username", "demo_admin")
        page.fill("#password", password)
        page.click("#login button[type=submit]")
        page.wait_for_selector("#panel:not([hidden])")
        page.check("#mute")
        for template, want, _tool in lines:
            try:
                # a reference is read out character by character, as a person would
                text = template.format(**{k: v if k == "bank" else " ".join(v.strip("()")).replace("-", "dash") for k, v in known.items()})
            except KeyError as e:
                print(f"SKIP {template}  (no {e} from an earlier step)", flush=True)
                failed += 1
                continue
            time.sleep(12)  # a person's pace: faster than this meets the write limit
            shown = [speak(page, text, Path(tmp))]
            heard = page.locator("#transcript").inner_text()
            for _ in range(5):
                if not page.locator("#preview").is_visible():
                    break
                if want == "Created proposal" and "DRAFT order" in page.locator("#preview-text").inner_text():
                    shown.append(speak(page, "no, cancel", Path(tmp)))  # a person reads the preview and refuses the wrong one
                    break
                if page.locator("#challenge-box").is_visible():
                    before = page.locator("#log li:not(.me)").count()
                    page.fill("#challenge", page.locator("#challenge-code").inner_text())
                    page.click("#confirm")
                    shown.append(answered(page, before))
                else:
                    shown.append(speak(page, "yes, go ahead", Path(tmp)))
            out = "\n".join(shown)
            ok = want.lower() in out.lower() and ("Verma" not in template or "verma" in out.lower())  # the right name, not only a customer
            failed += not ok
            print(f"{'PASS' if ok else 'FAIL'} said:  {text}\n     heard: {heard}", flush=True)
            if not ok:
                print("     got:   " + out[:700].replace("\n", "\n            "), flush=True)
                if page.locator("#preview").is_visible():
                    page.click("#cancel")
                if want.startswith("Created"):  # type it instead, so the lines that depend on it are still tried
                    before = page.locator("#log li:not(.me)").count()
                    page.fill("#text", template.format(**known))
                    page.click("#command button[type=submit]")
                    out = answered(page, before)
                    if page.locator("#preview").is_visible():
                        before = page.locator("#log li:not(.me)").count()
                        page.click("#confirm")
                        out += "\n" + answered(page, before)
                    print("     (typed instead, to continue)", flush=True)
            for kind, path, word in (("quote", "/proposals", "Created proposal"), ("order", "/orders", "Created order"), ("invoice", "/invoices", "Created invoice")):
                if word in out:
                    newest = client.get(path, sortfield="t.rowid", sortorder="DESC", limit=1)[0]
                    ids[kind], known[kind] = newest["id"], newest["ref"]
                elif kind in ids and ok:  # validating renames a draft: follow the same record
                    known[kind] = (client.get(f"{path}/{ids[kind]}") or {}).get("ref", known[kind])
        browser.close()
    print(f"{len(lines) - failed}/{len(lines)} steps passed by voice")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
