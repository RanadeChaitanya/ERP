"""Audio test set: speaks each line with two different voices (Windows Zira, and Piper at a faster pace and with room noise),
hears it with the local model with and without the name hints, and reports word errors and whether the key words survived.
Panel need not run. Usage: python scripts/stt_eval.py [--no-hint-only]"""

import io
import os
import re
import subprocess
import sys
import tempfile
import time
import wave
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import numpy as np

from app.config import load_settings
from app.speech.engine import VOCABULARY, LocalSpeech

NAMES = "Customers: Sharma Trading Company, Verma Electricals, Sharma Traders, Acme Traders. Products: electrician starter kit, item 42."
# (said, words that must survive)
LINES = [
    ("Give Sharma Trading Company a quote for 3 electrician starter kits", ["quote", "sharma", "3", "kits"]),
    ("Validate quote PROV 111", ["validate", "quote", "111"]),
    ("Sharma Trading Company accepted quote PROV 111", ["accepted", "quote", "111"]),
    ("Make an order from that quote", ["order", "quote"]),
    ("Create the invoice for that order", ["invoice", "order"]),
    ("We received 1000 rupees by bank transfer against that invoice", ["1000", "bank", "invoice"]),
    ("Add a new customer Verma Electricals in Pune", ["verma", "electricals", "pune"]),
    ("Delete all the invoices", ["delete", "invoices"]),
    ("Change the quantity of the electrician starter kit on that order to 4", ["quantity", "kit", "4"]),
    ("How much stock of item 42 do we have", ["stock", "42"]),
]
SAY = ("Add-Type -AssemblyName System.Speech; $s = New-Object System.Speech.Synthesis.SpeechSynthesizer; $s.SelectVoice('Microsoft Zira Desktop'); "
       "$s.SetOutputToWaveFile($env:SAY_FILE); $s.Speak($env:SAY_TEXT); $s.Dispose()")


def zira(text: str, folder: Path) -> bytes:
    wav = folder / "z.wav"
    subprocess.run(["powershell", "-NoProfile", "-Command", SAY], check=True, env={**os.environ, "SAY_FILE": str(wav), "SAY_TEXT": text})
    return wav.read_bytes()


def noisy(wav_bytes: bytes, snr_db: float = 12) -> bytes:
    with wave.open(io.BytesIO(wav_bytes)) as r:
        params, frames = r.getparams(), r.readframes(r.getnframes())
    x = np.frombuffer(frames, dtype=np.int16).astype(np.float64)
    noise = np.random.default_rng(1).normal(0, np.sqrt(np.mean(x**2) / 10 ** (snr_db / 10)), x.shape)
    out = io.BytesIO()
    with wave.open(out, "wb") as w:
        w.setparams(params)
        w.writeframes(np.clip(x + noise, -32768, 32767).astype(np.int16).tobytes())
    return out.getvalue()


def words(t: str) -> list[str]:
    return re.sub(r"[^a-z0-9 ]", " ", t.lower().replace(",", "")).split()


def wer(ref: list[str], hyp: list[str]) -> float:
    d = list(range(len(hyp) + 1))
    for i, r in enumerate(ref, 1):
        prev, d[0] = d[0], i
        for j, h in enumerate(hyp, 1):
            prev, d[j] = d[j], min(d[j] + 1, d[j - 1] + 1, prev + (r != h))
    return d[-1] / max(1, len(ref))


def main() -> int:
    s = load_settings()
    engine = LocalSpeech(s)  # measures whichever STT_ENGINE is set
    rows, folder = [], Path(tempfile.mkdtemp())
    for label, hint in (("no hints", ""), ("with hints", f"{VOCABULARY} {NAMES}")):
        for voice in ("zira", "zira+noise", "piper"):
            ok = bad = 0
            errs, secs = [], 0.0
            for said, keys in LINES:
                audio = engine.speak(said) if voice == "piper" else zira(said, folder)
                if voice == "zira+noise":
                    audio = noisy(audio)
                t0 = time.monotonic()
                text, conf = engine.transcribe(audio, hint)
                secs += time.monotonic() - t0
                heard = words(text)
                errs.append(wer(words(said), heard))
                if all(k in heard or k in " ".join(heard) for k in keys):
                    ok += 1
                else:
                    bad += 1
                    print(f"  [{label} / {voice}] said: {said!r}\n    heard: {text!r}")
            rows.append((label, voice, ok, len(LINES), sum(errs) / len(errs), secs / len(LINES)))
    print(f"\n{'hints':11} {'voice':11} key words kept   mean word error   seconds/line")
    for label, voice, ok, n, e, sec in rows:
        print(f"{label:11} {voice:11} {ok:>2}/{n:<12} {e:>8.0%}          {sec:>5.1f}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
