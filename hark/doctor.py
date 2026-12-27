"""`hark doctor`: checks each thing a dictation needs, without typing anything."""

from __future__ import annotations

import os
import time
from collections.abc import Callable

from . import devices, niri
from .paths import request


def _niri() -> str:
    if "NIRI_SOCKET" not in os.environ:
        raise RuntimeError("NIRI_SOCKET is not set; run this inside a niri session")
    niri.focused_window()
    return "IPC answers"


def _keyboard() -> str:
    from .keyboard import VirtualKeyboard

    VirtualKeyboard(0).close()
    return "compositor accepts a virtual keyboard"


def _microphone() -> str:
    from .audio import RATE, Recorder

    recorder = Recorder()
    time.sleep(1)
    audio = recorder.stop()
    if len(audio) == 0:
        raise RuntimeError("no samples in 1 s; check the default source with `wpctl status`")
    if not audio.any():
        raise RuntimeError("only digital silence; the default source is muted or not a microphone")
    return f"{len(audio) / RATE:.1f} s captured, peak {abs(audio).max():.4f}"


def _devices() -> str:
    present = devices.available()
    live = devices.choose("auto", devices.LIVE, present)
    final = devices.choose("auto", devices.FINAL, present)
    return f"{', '.join(present)} present; auto picks {live} live, {final} final"


def _daemon() -> str:
    try:
        return request("status")
    except OSError as e:
        raise RuntimeError(f"{e}; not running or still loading, see `journalctl --user -u hark`") from e


CHECKS: tuple[tuple[str, Callable[[], str]], ...] = (
    ("niri", _niri),
    ("keyboard", _keyboard),
    ("microphone", _microphone),
    ("devices", _devices),
    ("daemon", _daemon),
)


def run() -> int:
    failed = False
    for name, check in CHECKS:
        try:
            print(f"ok    {name}: {check()}")
        except Exception as e:
            failed = True
            print(f"fail  {name}: {e}")
    return 1 if failed else 0
