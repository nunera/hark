"""The hark daemon: push-to-talk sessions driven over a Unix socket.

One worker thread owns the microphone, the Whisper pipelines and the virtual
keyboard. `hark start` begins a session bound to the window focused at that
moment; while it runs, the live pipeline re-transcribes the growing recording
every `step` seconds and the typed text follows the Agreement (committed
words append-only, a short tentative tail). `hark stop` ends capture, and the
final pipeline's transcript of the whole recording replaces whatever differs.
`hark toggle` does whichever of the two applies. If focus leaves the window,
the session stops typing and deletes nothing.
"""

from __future__ import annotations

import json
import logging
import os
import queue
import socket
import threading
import time
from dataclasses import dataclass
from pathlib import Path

from . import devices, niri
from .asr import Transcriber
from .audio import RATE, Recorder, has_speech
from .keyboard import VirtualKeyboard
from .paths import socket_path
from .text import Agreement, edit

log = logging.getLogger("hark")

# Whisper sees at most 30 s; live passes stop short of that and the final
# pass covers the rest.
LIVE_LIMIT_S = 28


@dataclass
class Settings:
    model: Path
    live_device: str
    final_device: str
    cache_dir: Path
    step: float
    tail_words: int
    key_gap: float
    speech_threshold: float


class State:
    """Current daemon state, logged on change and served by `hark status`.

    Nothing on disk: the bar's privacy indicator already shows the
    microphone in use for exactly as long as a dictation listens.
    """

    def __init__(self) -> None:
        self.current: dict = {}

    def set(self, state: str, detail: str = "") -> None:
        self.current = {"state": state, "detail": detail, "since": int(time.time() * 1000)}
        log.info("state %s%s", state, f" ({detail})" if detail else "")


class Typist:
    """Typed text in the target window, guarded by the focus lock."""

    def __init__(self, target: int, key_gap: float):
        self.target = target
        self.shown = ""
        self.lost_focus = False
        self._keyboard = VirtualKeyboard(key_gap)

    def show(self, text: str) -> bool:
        if self.lost_focus:
            return False
        if niri.focused_window() != self.target:
            self.lost_focus = True
            return False
        backspaces, insert = edit(self.shown, text)
        self._keyboard.backspace(backspaces)
        self._keyboard.type(insert)
        self.shown = text
        return True

    def close(self) -> None:
        self._keyboard.close()


class Daemon:
    def __init__(self, settings: Settings):
        self.settings = settings
        self.state = State()
        self.state.set("loading")
        present = devices.available()
        live = devices.choose(settings.live_device, devices.LIVE, present)
        final = devices.choose(settings.final_device, devices.FINAL, present)
        log.info("live passes on %s, final pass on %s (present: %s)", live, final, ", ".join(present))
        self.live = Transcriber(settings.model, live, settings.cache_dir / live.lower())
        # Two pipelines on one device would hold the model in memory twice.
        self.final = (
            self.live if final == live else Transcriber(settings.model, final, settings.cache_dir / final.lower())
        )
        self.events: queue.Queue[str] = queue.Queue()
        self.state.set("idle")

    # --- IPC -------------------------------------------------------------
    def serve(self) -> None:
        path = socket_path()
        path.unlink(missing_ok=True)
        server = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        server.bind(str(path))
        os.chmod(path, 0o600)
        server.listen(8)
        threading.Thread(target=self._accept, args=(server,), daemon=True).start()

    def _accept(self, server: socket.socket) -> None:
        while True:
            conn, _ = server.accept()
            with conn:
                command = conn.makefile().readline().strip()
                if command in ("start", "stop", "toggle"):
                    self.events.put(command)
                    conn.sendall(b"ok\n")
                elif command == "status":
                    conn.sendall(json.dumps(self.state.current).encode() + b"\n")
                else:
                    conn.sendall(b"unknown command\n")

    # --- Sessions --------------------------------------------------------
    def run(self) -> None:
        while True:
            if self.events.get() in ("start", "toggle"):
                try:
                    self._session()
                except Exception:
                    log.exception("session failed")
                    self.state.set("error", "session failed; see journal")

    def _session(self) -> None:
        # The microphone opens first, so speech that starts with the key press
        # is captured while the focus query and keyboard setup run.
        recorder = Recorder()
        typist: Typist | None = None
        try:
            target = niri.focused_window()
            if target is None:
                self.state.set("aborted", "no focused window")
                return
            s = self.settings
            typist = Typist(target, s.key_gap)
            self.state.set("listening")
            agreement = Agreement(tail_words=s.tail_words)
            transcribed = 0
            while True:
                try:
                    if self.events.get(timeout=0.03) in ("stop", "toggle"):
                        break
                except queue.Empty:
                    pass
                if typist.lost_focus:
                    continue
                audio = recorder.snapshot()
                if len(audio) - transcribed < s.step * RATE or len(audio) > LIVE_LIMIT_S * RATE:
                    continue
                transcribed = len(audio)
                if not has_speech(audio, s.speech_threshold):
                    continue
                typist.show(agreement.update(self.live(audio).split()))
            audio = recorder.stop()
            if typist.lost_focus:
                self.state.set("aborted", "focus changed; left the text as typed")
                return
            self.state.set("finishing")
            final = self.final(audio) if has_speech(audio, s.speech_threshold) else ""
            if not typist.show(final):
                self.state.set("aborted", "focus changed; left the text as typed")
                return
            self.state.set("idle")
        finally:
            recorder.stop()
            if typist is not None:
                typist.close()
