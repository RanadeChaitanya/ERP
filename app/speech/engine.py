"""Hearing and speaking with models on this computer (loaded on first use, then kept).

Parakeet (default) is much faster on a CPU but takes no word hints. Whisper (STT_ENGINE=whisper) is told the words it will hear: ERP vocabulary plus this company's customer and product names, which is
what fixes "quote" heard as "acquired" and a customer name heard as a different company.
"""

from __future__ import annotations

import io
import math
import threading
import time
import wave
from pathlib import Path

from ..config import Settings

VOCABULARY = (
    "Dolibarr ERP voice commands. quote, order, invoice, customer, product, stock, warehouse, validate, accept, decline, "
    "create draft quote, create draft order, create invoice, record payment, unpaid invoices, delivery date, line, "
    "reference PROV, CO, FA, PR, SO. Rupees, units, kits."
)
PARAKEET = "nemo-parakeet-tdt-0.6b-v2"  # English; int8, about 620 MB, downloaded from Hugging Face on first use
NAMES_TTL = 600  # seconds a user's customer and product names are reused


class LocalSpeech:
    def __init__(self, s: Settings):
        self._s = s
        self._lock = threading.Lock()
        self._whisper = self._parakeet = self._voice = None
        self._names: dict[str, tuple[float, str]] = {}

    # -- hearing
    def _model(self):
        with self._lock:
            if self._whisper is None:
                from faster_whisper import WhisperModel  # heavy import: only when speech is first used

                self._whisper = WhisperModel(str(Path(self._s.stt_model_path)), device="cpu", compute_type="int8", cpu_threads=self._s.stt_threads)
            return self._whisper

    def _nemo(self):
        with self._lock:
            if self._parakeet is None:
                import onnx_asr  # heavy import: only when speech is first used
                import onnxruntime

                options = onnxruntime.SessionOptions()
                options.intra_op_num_threads = self._s.stt_threads
                self._parakeet = onnx_asr.load_model(PARAKEET, quantization="int8", sess_options=options)
            return self._parakeet

    def hint(self, user_id: str, client) -> str:
        """Customer and product names of this user's Dolibarr, so the recogniser has heard them before."""
        if self._s.stt_engine != "whisper":
            return ""  # Parakeet takes no hints, so do not read names from Dolibarr for nothing
        at, text = self._names.get(user_id, (0.0, ""))
        if time.monotonic() - at > NAMES_TTL:
            try:
                rows = client.get("/thirdparties", limit=60, sortfield="t.rowid", sortorder="DESC") or []
                customers = [r.get("name") for r in rows]
                towns = sorted({r["town"] for r in rows if r.get("town")})
                products = [r.get("label") for r in client.get("/products", limit=40, sortfield="t.rowid", sortorder="DESC") or []]
                text = "Customers: " + ", ".join(n for n in customers if n) + ". Towns: " + ", ".join(towns) + ". Products: " + ", ".join(n for n in products if n) + "."
            except Exception:  # noqa: BLE001  a hint is optional: never fail hearing because of it
                text = ""
            self._names[user_id] = (time.monotonic(), text)
        return f"{VOCABULARY} {text}"[:1200]

    def transcribe(self, audio: bytes, hint: str, language: str = "en") -> tuple[str, float]:
        """Text and a 0..1 confidence from one recording (any format ffmpeg-free PyAV can read)."""
        if self._s.stt_engine != "whisper":
            from faster_whisper.audio import decode_audio  # turns the browser's recording into 16 kHz samples

            samples = decode_audio(io.BytesIO(audio), sampling_rate=16000)
            return (self._nemo().recognize(samples, sample_rate=16000).strip() if len(samples) else ""), 0.0  # 0 = no score
        segments, _ = self._model().transcribe(io.BytesIO(audio), language=language, initial_prompt=hint, beam_size=self._s.stt_beam_size, vad_filter=True, condition_on_previous_text=False)
        parts = list(segments)
        text = " ".join(p.text.strip() for p in parts).strip()
        if not parts:
            return "", 0.0
        logprob = sum(p.avg_logprob for p in parts) / len(parts)
        return text, max(0.0, min(1.0, math.exp(logprob)))

    def warm(self) -> None:
        """Loads both models and runs each once, so the first spoken request pays no start-up cost."""
        import numpy as np

        silence = np.zeros(16000, dtype="float32")
        if self._s.stt_engine == "whisper":
            self._model().transcribe(silence, language="en", beam_size=1)
        else:
            self._nemo().recognize(silence, sample_rate=16000)
        self.speak("ok")

    # -- speaking
    def speak(self, text: str) -> bytes:
        from piper import PiperVoice

        with self._lock:
            if self._voice is None:
                self._voice = PiperVoice.load(str(Path(self._s.tts_voice_path)))
        buf = io.BytesIO()
        with wave.open(buf, "wb") as w:
            self._voice.synthesize_wav(text[:600], w)
        return buf.getvalue()
