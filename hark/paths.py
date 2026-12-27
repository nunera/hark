"""The daemon's socket, kept free of heavy imports: `hark start` runs on every key
press, and anything it imports delays the microphone opening."""

from __future__ import annotations

import os
import socket
from pathlib import Path


def socket_path() -> Path:
    return Path(os.environ["XDG_RUNTIME_DIR"]) / "hark.sock"


def request(command: str) -> str:
    """Send one command to the daemon; its one-line reply."""
    with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as sock:
        sock.settimeout(2)
        sock.connect(str(socket_path()))
        sock.sendall(command.encode() + b"\n")
        return sock.makefile().readline().strip()
