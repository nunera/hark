"""Microphone capture through pw-record, only while a dictation runs."""

from __future__ import annotations

import subprocess
import threading

import numpy as np

RATE = 16000
_CHUNK_BYTES = RATE * 4 // 50  # 20 ms of float32 mono


class Recorder:
    """Raw 16 kHz mono float32 from the default source, accumulated in memory."""

    def __init__(self) -> None:
        self._chunks: list[np.ndarray] = []
        self._lock = threading.Lock()
        self._proc = subprocess.Popen(
            [
                "pw-record", "--raw", "--rate", str(RATE), "--channels", "1", "--format", "f32",
                "--latency", "20ms", "--media-role", "Communication",
                "-P", '{ application.name = "hark" node.description = "hark dictation" }',
                "-",
            ],
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
        )
        self._reader = threading.Thread(target=self._read, daemon=True)
        self._reader.start()

    def _read(self) -> None:
        pending = b""
        assert self._proc.stdout is not None
        while chunk := self._proc.stdout.read1(_CHUNK_BYTES):
            pending += chunk
            whole = len(pending) - len(pending) % 4
            if whole:
                samples = np.frombuffer(pending[:whole], dtype="<f4").copy()
                pending = pending[whole:]
                with self._lock:
                    self._chunks.append(samples)

    def snapshot(self) -> np.ndarray:
        with self._lock:
            if len(self._chunks) > 1:
                self._chunks = [np.concatenate(self._chunks)]
            return self._chunks[0].copy() if self._chunks else np.zeros(0, dtype=np.float32)

    def stop(self) -> np.ndarray:
        self._proc.terminate()
        try:
            self._proc.wait(timeout=2)
        except subprocess.TimeoutExpired:
            self._proc.kill()
            self._proc.wait()
        self._reader.join(timeout=2)
        return self.snapshot()


def has_speech(audio: np.ndarray, threshold: float) -> bool:
    """True if any 30 ms frame is louder than `threshold` RMS.

    Whisper invents text ("Thank you.") for silence, so near-silent audio is
    never transcribed.
    """
    frame = RATE * 30 // 1000
    usable = len(audio) - len(audio) % frame
    if usable == 0:
        return False
    rms = np.sqrt(np.mean(audio[:usable].reshape(-1, frame) ** 2, axis=1))
    return bool(rms.max() > threshold)
