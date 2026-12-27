"""The focused window, straight from niri's IPC socket."""

from __future__ import annotations

import json
import os
import socket


def focused_window() -> int | None:
    """Id of the focused window, or None when nothing has focus."""
    with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as sock:
        sock.settimeout(2)
        sock.connect(os.environ["NIRI_SOCKET"])
        sock.sendall(b'"FocusedWindow"\n')
        reply = b""
        while not reply.endswith(b"\n"):
            chunk = sock.recv(65536)
            if not chunk:
                break
            reply += chunk
    window = json.loads(reply)["Ok"]["FocusedWindow"]
    return window["id"] if window else None
