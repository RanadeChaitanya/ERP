"""Same spoken lines through Whisper (with name hints) and Parakeet (no hints possible): word errors, key words kept, seconds per line.
Usage: python scripts/stt_compare.py [parakeet-model-name]"""
import io, sys, tempfile, time, wave
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / "scripts"))
import numpy as np
import onnx_asr

from app.config import load_settings
from app.speech.engine import VOCABULARY, LocalSpeech
from stt_eval import LINES, NAMES, noisy, wer, words, zira


DIGITS = {"one": "1", "two": "2", "three": "3", "four": "4", "five": "5", "six": "6", "seven": "7", "eight": "8", "nine": "9", "ten": "10"}


def norm(t: str) -> list[str]:
    """Spoken numbers count as the same word as digits, so "three" is not scored as a mistake."""
    return [DIGITS.get(w, w) for w in words(t)]


def pcm(audio: bytes) -> np.ndarray:
    with wave.open(io.BytesIO(audio)) as r:
        assert r.getsampwidth() == 2 and r.getnchannels() == 1
        x = np.frombuffer(r.readframes(r.getnframes()), dtype=np.int16).astype(np.float32) / 32768
        return x if r.getframerate() == 16000 else np.interp(np.linspace(0, len(x), int(len(x) * 16000 / r.getframerate()), endpoint=False), np.arange(len(x)), x).astype(np.float32)


def main() -> None:
    name = sys.argv[1] if len(sys.argv) > 1 else "nemo-parakeet-tdt-0.6b-v2"
    t0 = time.monotonic(); pk = onnx_asr.load_model(name, quantization="int8"); print(f"{name} loaded in {time.monotonic()-t0:.0f}s")
    pk.recognize(np.zeros(16000, dtype=np.float32), sample_rate=16000)  # warm up
    engine = LocalSpeech(load_settings().model_copy(update={"stt_engine": "whisper"})); folder = Path(tempfile.mkdtemp())
    engine.transcribe(engine.speak("test"), "")
    hint = f"{VOCABULARY} {NAMES}"
    rows = []
    for voice in ("zira", "zira+noise", "piper"):
        res = {"whisper": [0, [], 0.0], "parakeet": [0, [], 0.0]}
        for said, keys in LINES:
            audio = engine.speak(said) if voice == "piper" else zira(said, folder)
            if voice == "zira+noise": audio = noisy(audio)
            for eng in res:
                t = time.monotonic()
                text = engine.transcribe(audio, hint)[0] if eng == "whisper" else pk.recognize(pcm(audio), sample_rate=16000)
                res[eng][2] += time.monotonic() - t
                h = norm(text); res[eng][1].append(wer(norm(said), h))
                if eng == 'parakeet' and wer(norm(said), h): print(f'  (diff parakeet/{voice}) {text!r}')
                if all(k in h or k in " ".join(h) for k in keys): res[eng][0] += 1
                else: print(f"  [{eng} / {voice}] said {said!r}\n      heard {text!r}")
        rows += [(eng, voice, ok, sum(e) / len(e), s / len(LINES)) for eng, (ok, e, s) in res.items()]
    print(f"\n{'engine':9} {'voice':11} keys kept  word error  s/line")
    for eng, voice, ok, e, s in rows: print(f"{eng:9} {voice:11} {ok:>4}/{len(LINES)}   {e:>8.0%}   {s:>6.2f}")


main()
