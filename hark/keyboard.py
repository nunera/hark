"""One zwp_virtual_keyboard per dictation, typing on real US key positions.

Chromium/Electron map keycodes to physical DOM keys, so a keymap that hands out
arbitrary keycodes (as wtype does) loses characters there. ASCII goes out on
its US key with a real Shift; anything else sits on the spare ISO key <LSGT>,
whose keysym is the only part of the keymap that ever changes. One keymap
upload covers a dictation unless it needs a second non-ASCII character.

The user is physically holding the dictation keys (Super+BackSpace) and may
release them mid-typing. Each physical key event makes the compositor resend
the physical keyboard's modifiers, so every keystroke here carries its own
modifier state; otherwise a held Super turns typed letters into shortcuts.
BackSpace goes out on <FK24> instead of <BKSP>: a key the user is holding
already counts as pressed, and presses of it from here get lost.
"""

from __future__ import annotations

import ctypes
import os
import re
import time

from pywayland.client import Display
from pywayland.protocol.wayland import WlSeat

from .protocol.virtual_keyboard_unstable_v1 import ZwpVirtualKeyboardManagerV1


class _RuleNames(ctypes.Structure):
    _fields_ = [(name, ctypes.c_char_p) for name in ("rules", "model", "layout", "variant", "options")]


_xkb = ctypes.CDLL(os.environ["HARK_XKBCOMMON_LIB"])
_xkb.xkb_context_new.restype = ctypes.c_void_p
_xkb.xkb_context_unref.argtypes = [ctypes.c_void_p]
_xkb.xkb_keymap_new_from_names.restype = ctypes.c_void_p
_xkb.xkb_keymap_new_from_names.argtypes = [ctypes.c_void_p, ctypes.POINTER(_RuleNames), ctypes.c_int]
_xkb.xkb_keymap_get_as_string.restype = ctypes.c_void_p
_xkb.xkb_keymap_get_as_string.argtypes = [ctypes.c_void_p, ctypes.c_int]
_xkb.xkb_keymap_unref.argtypes = [ctypes.c_void_p]
_xkb.xkb_utf32_to_keysym.restype = ctypes.c_uint32
_xkb.xkb_keysym_get_name.argtypes = [ctypes.c_uint32, ctypes.c_char_p, ctypes.c_size_t]
_libc = ctypes.CDLL(None)
_libc.free.argtypes = [ctypes.c_void_p]

KEY_LEFTSHIFT, KEY_102ND, KEY_F24 = 42, 86, 194
MOD_SHIFT = 1
_KEYMAP_FORMAT_XKB_V1 = 1

# char -> (evdev keycode, needs Shift) on a US layout.
US: dict[str, tuple[int, bool]] = {" ": (57, False)}
for _codes, _plain, _shifted in (
    ([41, *range(2, 14)], "`1234567890-=", "~!@#$%^&*()_+"),
    ([*range(16, 28), 43], "qwertyuiop[]\\", "QWERTYUIOP{}|"),
    (list(range(30, 41)), "asdfghjkl;'", 'ASDFGHJKL:"'),
    (list(range(44, 54)), "zxcvbnm,./", "ZXCVBNM<>?"),
):
    for _code, _p, _s in zip(_codes, _plain, _shifted):
        US[_p], US[_s] = (_code, False), (_code, True)


def _keysym_name(ch: str) -> str:
    buf = ctypes.create_string_buffer(64)
    _xkb.xkb_keysym_get_name(_xkb.xkb_utf32_to_keysym(ord(ch)), buf, len(buf))
    return buf.value.decode()


def _us_keymap() -> str:
    ctx = _xkb.xkb_context_new(0)
    names = _RuleNames(b"evdev", b"pc105", b"us", b"", b"")
    keymap = _xkb.xkb_keymap_new_from_names(ctx, ctypes.byref(names), 0)
    if not keymap:
        _xkb.xkb_context_unref(ctx)
        raise RuntimeError("xkbcommon could not compile the US keymap")
    raw = _xkb.xkb_keymap_get_as_string(keymap, _KEYMAP_FORMAT_XKB_V1)
    text = ctypes.string_at(raw).decode()
    _libc.free(raw)
    _xkb.xkb_keymap_unref(keymap)
    _xkb.xkb_context_unref(ctx)
    return text


_US_KEYMAP = _us_keymap()
_LSGT = re.compile(r"key <LSGT>\s*\{[^}]*\};")
_US_KEYMAP = re.sub(r"key <FK24>\s*\{.*?\};", "key <FK24> { [ BackSpace ] };", _US_KEYMAP, flags=re.S)
KEY_BACKSPACE = KEY_F24


class VirtualKeyboard:
    def __init__(self, key_gap: float):
        self._gap = key_gap
        self._display = Display()
        self._display.connect()
        registry = self._display.get_registry()
        found: dict[str, int] = {}
        registry.dispatcher["global"] = lambda _r, name, interface, _v: found.setdefault(interface, name)
        self._display.roundtrip()
        missing = {"wl_seat", "zwp_virtual_keyboard_manager_v1"} - found.keys()
        if missing:
            self._display.disconnect()
            raise RuntimeError(f"compositor lacks {', '.join(sorted(missing))}")
        seat = registry.bind(found["wl_seat"], WlSeat, 1)
        manager = registry.bind(found["zwp_virtual_keyboard_manager_v1"], ZwpVirtualKeyboardManagerV1, 1)
        self._keyboard = manager.create_virtual_keyboard(seat)
        self._spare: str | None = None
        self._upload("emdash")

    def _upload(self, spare_keysym: str) -> None:
        keymap = _LSGT.sub(f"key <LSGT> {{ [ {spare_keysym} ] }};", _US_KEYMAP).encode() + b"\0"
        fd = os.memfd_create("hark-keymap", os.MFD_CLOEXEC)
        try:
            os.write(fd, keymap)
            self._keyboard.keymap(_KEYMAP_FORMAT_XKB_V1, fd, len(keymap))
        finally:
            os.close(fd)
        self._keyboard.modifiers(0, 0, 0, 0)
        self._display.flush()
        self._spare = spare_keysym

    def _key(self, code: int, pressed: bool) -> None:
        self._keyboard.key(int(time.monotonic() * 1000) & 0xFFFFFFFF, code, 1 if pressed else 0)

    def _tap(self, code: int, shift: bool = False) -> None:
        mods = MOD_SHIFT if shift else 0
        self._keyboard.modifiers(mods, 0, 0, 0)
        if shift:
            self._key(KEY_LEFTSHIFT, True)
        self._key(code, True)
        self._key(code, False)
        if shift:
            self._key(KEY_LEFTSHIFT, False)
        self._keyboard.modifiers(0, 0, 0, 0)
        self._display.flush()
        time.sleep(self._gap)

    def type(self, text: str) -> None:
        for ch in text:
            if ch in US:
                self._tap(*US[ch])
                continue
            keysym = _keysym_name(ch)
            if keysym == "NoSymbol":
                continue
            if keysym != self._spare:
                self._upload(keysym)
            self._tap(KEY_102ND)

    def backspace(self, count: int) -> None:
        for _ in range(count):
            self._tap(KEY_BACKSPACE)

    def close(self) -> None:
        self._keyboard.destroy()
        self._display.flush()
        self._display.disconnect()
