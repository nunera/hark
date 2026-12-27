"""hark: push-to-talk dictation into the focused window.

  hark daemon [options]   load Whisper and serve the commands below (hark.service)
  hark start | stop       begin / end a dictation (key press / release binds)
  hark toggle             whichever of the two applies (niri without release binds)
  hark status             current state as JSON
  hark doctor             check niri, keyboard, microphone, devices and daemon
"""

from __future__ import annotations

import argparse
import logging
import os
import sys
from pathlib import Path


def _client(command: str) -> int:
    from .paths import request, socket_path

    try:
        reply = request(command)
    except OSError as e:
        print(f"hark: daemon not reachable at {socket_path()}: {e}", file=sys.stderr)
        return 1
    print(reply)
    return 0 if reply != "unknown command" else 2


def _daemon(argv: list[str]) -> int:
    cache = Path(os.environ.get("XDG_CACHE_HOME", Path.home() / ".cache")) / "hark" / "openvino"
    p = argparse.ArgumentParser(prog="hark daemon")
    p.add_argument("--model", type=Path, default=Path(os.environ["HARK_MODEL"]))
    p.add_argument("--live-device", default="auto", help="auto, NPU, GPU or CPU: passes while you speak")
    p.add_argument("--final-device", default="auto", help="auto, GPU, NPU or CPU: the pass on release")
    p.add_argument("--cache-dir", type=Path, default=cache)
    p.add_argument("--step", type=float, default=0.5, help="seconds of new audio between live passes")
    p.add_argument("--tail-words", type=int, default=3, help="tentative words typed after committed text")
    p.add_argument("--key-gap-ms", type=float, default=5)
    p.add_argument("--speech-threshold", type=float, default=0.008, help="RMS a 30 ms frame must exceed")
    a = p.parse_args(argv)

    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    from .daemon import Daemon, Settings

    daemon = Daemon(
        Settings(
            model=a.model,
            live_device=a.live_device,
            final_device=a.final_device,
            cache_dir=a.cache_dir,
            step=a.step,
            tail_words=a.tail_words,
            key_gap=a.key_gap_ms / 1000,
            speech_threshold=a.speech_threshold,
        )
    )
    daemon.serve()
    daemon.run()
    return 0


def main() -> int:
    if len(sys.argv) < 2 or sys.argv[1] in ("-h", "--help"):
        print(__doc__.strip())
        return 0 if len(sys.argv) >= 2 else 2
    command, rest = sys.argv[1], sys.argv[2:]
    if command == "daemon":
        return _daemon(rest)
    if command == "doctor" and not rest:
        from .doctor import run

        return run()
    if command in ("start", "stop", "toggle", "status") and not rest:
        return _client(command)
    print(__doc__.strip(), file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main())
