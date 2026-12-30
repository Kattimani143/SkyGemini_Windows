"""Microphone WAV recorder and non-blocking Windows Text-to-Speech helper."""

from __future__ import annotations

import io
import threading
import wave
from typing import Optional


class VoiceRecorder:
    """Push-to-talk / toggle microphone recorder producing 16kHz mono PCM WAV bytes."""

    def __init__(self, sample_rate: int = 16000) -> None:
        self.sample_rate = sample_rate
        self._frames: list = []
        self._stream = None
        self._recording = False
        self._lock = threading.Lock()

    @property
    def is_recording(self) -> bool:
        return self._recording

    def start(self) -> None:
        import sounddevice as sd

        with self._lock:
            if self._recording:
                return
            self._frames = []
            self._recording = True

            def _callback(indata, frames, time_info, status) -> None:  # noqa: ANN001
                if self._recording:
                    self._frames.append(indata.copy())

            self._stream = sd.InputStream(
                samplerate=self.sample_rate,
                channels=1,
                dtype="int16",
                callback=_callback,
            )
            self._stream.start()

    def stop(self) -> bytes:
        import numpy as np

        with self._lock:
            if not self._recording:
                return b""
            self._recording = False
            stream = self._stream
            self._stream = None
            frames = self._frames
            self._frames = []

        if stream is not None:
            try:
                stream.stop()
                stream.close()
            except Exception:
                pass

        if not frames:
            return b""

        audio = np.concatenate(frames, axis=0)
        buf = io.BytesIO()
        with wave.open(buf, "wb") as wf:
            wf.setnchannels(1)
            wf.setsampwidth(2)
            wf.setframerate(self.sample_rate)
            wf.writeframes(audio.tobytes())
        return buf.getvalue()


class Speaker:
    """Thread-safe non-blocking offline Windows TTS (pyttsx3)."""

    def __init__(self, enabled: bool = True) -> None:
        self.enabled = enabled
        self._lock = threading.Lock()

    def speak(self, text: Optional[str]) -> None:
        if not self.enabled or not text:
            return
        msg = str(text).strip()
        if not msg:
            return

        def _run() -> None:
            if not self._lock.acquire(blocking=False):
                return
            try:
                import pyttsx3

                engine = pyttsx3.init()
                engine.setProperty("rate", 185)
                engine.say(msg)
                engine.runAndWait()
            except Exception:
                pass
            finally:
                self._lock.release()

        threading.Thread(target=_run, daemon=True).start()
