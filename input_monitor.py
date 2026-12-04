from __future__ import annotations

from typing import Optional
from PySide6.QtCore import QObject, Signal

try:
    from pynput import keyboard, mouse
except ImportError:  # pragma: no cover
    keyboard = None
    mouse = None


# Windows Virtual Key code -> normalized key code & display label
VK_MAP: dict[int, tuple[str, str]] = {
    # Top numbers
    48: ("0", "0"), 49: ("1", "1"), 50: ("2", "2"), 51: ("3", "3"), 52: ("4", "4"),
    53: ("5", "5"), 54: ("6", "6"), 55: ("7", "7"), 56: ("8", "8"), 57: ("9", "9"),
    # Letters A-Z
    **{code: (chr(code), chr(code)) for code in range(65, 91)},
    # Numpad
    96: ("NP0", "0"), 97: ("NP1", "1"), 98: ("NP2", "2"), 99: ("NP3", "3"), 100: ("NP4", "4"),
    101: ("NP5", "5"), 102: ("NP6", "6"), 103: ("NP7", "7"), 104: ("NP8", "8"), 105: ("NP9", "9"),
    106: ("NP*", "*"), 107: ("NP+", "+"), 109: ("NP-", "-"), 110: ("NP.", "."), 111: ("NP/", "/"),
    # Punctuation
    186: (";", ";"), 187: ("=", "="), 188: (",", ","), 189: ("-", "-"),
    190: (".", "."), 191: ("/", "/"), 192: ("`", "`"),
    219: ("[", "["), 220: ("\\", "\\"), 221: ("]", "]"), 222: ("'", "'"),
}

SPECIAL_KEY_MAP: dict[str, tuple[str, str]] = {
    "space": ("SPACE", "SPACE"),
    "enter": ("ENTER", "ENTER"),
    "backspace": ("BACK", "⌫"),
    "tab": ("TAB", "TAB"),
    "esc": ("ESC", "ESC"),
    "caps_lock": ("CAPS", "CAPS"),
    "shift": ("LSHIFT", "SHIFT"),
    "shift_l": ("LSHIFT", "SHIFT"),
    "shift_r": ("RSHIFT", "SHIFT"),
    "ctrl": ("LCTRL", "CTRL"),
    "ctrl_l": ("LCTRL", "CTRL"),
    "ctrl_r": ("RCTRL", "CTRL"),
    "alt": ("LALT", "ALT"),
    "alt_l": ("LALT", "ALT"),
    "alt_r": ("RALT", "ALT"),
    "alt_gr": ("RALT", "ALT"),
    "cmd": ("WIN", "WIN"),
    "cmd_l": ("WIN", "WIN"),
    "cmd_r": ("RWIN", "WIN"),
    "up": ("UP", "↑"),
    "down": ("DOWN", "↓"),
    "left": ("LEFT", "←"),
    "right": ("RIGHT", "→"),
    "delete": ("DEL", "DEL"),
    "insert": ("INS", "INS"),
    "home": ("HOME", "HOME"),
    "end": ("END", "END"),
    "page_up": ("PGUP", "PGUP"),
    "page_down": ("PGDN", "PGDN"),
    **{f"f{i}": (f"F{i}", f"F{i}") for i in range(1, 13)},
}


def normalize_key(key: object) -> tuple[str, str]:
    """Return (internal_key_code, display_label) for a pynput key object."""
    # Check special pynput Key enum first
    name = getattr(key, "name", None)
    if name:
        lower = name.lower()
        if lower in SPECIAL_KEY_MAP:
            return SPECIAL_KEY_MAP[lower]
        return (lower.upper()[:6], lower.upper()[:5])

    # Check Windows VK code (robust even when Ctrl/Alt modifiers or Chinese IME are active!)
    vk = getattr(key, "vk", None)
    if isinstance(vk, int) and vk in VK_MAP:
        return VK_MAP[vk]

    # Fallback to character
    ch = getattr(key, "char", None)
    if ch and isinstance(ch, str):
        ch_up = ch.upper()
        if ch_up.isprintable() and ch_up.strip():
            return (ch_up, ch_up)

    return ("SPACE", "KEY")


class GlobalInputMonitor(QObject):
    """Thread-safe global keyboard & mouse hook emitting Qt signals."""

    key_pressed = Signal(str, str)       # (key_code, display_label)
    key_released = Signal(str)           # (key_code)
    mouse_button = Signal(str, bool)     # (button_name, is_down)
    mouse_scrolled = Signal(int)         # (dy)

    def __init__(self, parent: Optional[QObject] = None) -> None:
        super().__init__(parent)
        self._kb_listener = None
        self._mouse_listener = None
        self._held_keys: set[str] = set()

    def start(self) -> None:
        if keyboard is None or mouse is None:
            return
        if self._kb_listener is None:
            self._kb_listener = keyboard.Listener(
                on_press=self._on_key_press,
                on_release=self._on_key_release,
            )
            self._kb_listener.daemon = True
            self._kb_listener.start()

        if self._mouse_listener is None:
            self._mouse_listener = mouse.Listener(
                on_click=self._on_mouse_click,
                on_scroll=self._on_mouse_scroll,
            )
            self._mouse_listener.daemon = True
            self._mouse_listener.start()

    def stop(self) -> None:
        if self._kb_listener is not None:
            try:
                self._kb_listener.stop()
            except Exception:
                pass
            self._kb_listener = None
        if self._mouse_listener is not None:
            try:
                self._mouse_listener.stop()
            except Exception:
                pass
            self._mouse_listener = None

    def _on_key_press(self, key: object) -> None:
        code, label = normalize_key(key)
        # Emit even on auto-repeat? Keep first press distinct, allow soft repeat pulse
        self._held_keys.add(code)
        self.key_pressed.emit(code, label)

    def _on_key_release(self, key: object) -> None:
        code, _ = normalize_key(key)
        self._held_keys.discard(code)
        self.key_released.emit(code)

    def _on_mouse_click(self, _x: int, _y: int, button: object, pressed: bool) -> None:
        bname = getattr(button, "name", "left")
        if bname not in ("left", "right", "middle"):
            bname = "left"
        self.mouse_button.emit(bname, bool(pressed))

    def _on_mouse_scroll(self, _x: int, _y: int, _dx: int, dy: int) -> None:
        if dy != 0:
            self.mouse_scrolled.emit(int(dy))
