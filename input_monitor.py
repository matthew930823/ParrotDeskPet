from __future__ import annotations

import ctypes
import sys
import threading
import time
from ctypes import wintypes
from typing import Optional

from PySide6.QtCore import QObject, Signal

try:
    from pynput import keyboard as pynput_keyboard
    from pynput import mouse as pynput_mouse
except ImportError:  # pragma: no cover
    pynput_keyboard = None
    pynput_mouse = None


# ---------------------------------------------------------------------------
# Windows Virtual Key code -> (internal_key_code, display_label)
# ---------------------------------------------------------------------------
VK_MAP: dict[int, tuple[str, str]] = {
    # Control / Navigation / Editing
    0x08: ("BACK", "⌫"),
    0x09: ("TAB", "TAB"),
    0x0D: ("ENTER", "ENTER"),
    0x14: ("CAPS", "CAPS"),
    0x1B: ("ESC", "ESC"),
    0x20: ("SPACE", "SPACE"),
    0x21: ("PGUP", "PGUP"),
    0x22: ("PGDN", "PGDN"),
    0x23: ("END", "END"),
    0x24: ("HOME", "HOME"),
    0x25: ("LEFT", "←"),
    0x26: ("UP", "↑"),
    0x27: ("RIGHT", "→"),
    0x28: ("DOWN", "↓"),
    0x2D: ("INS", "INS"),
    0x2E: ("DEL", "DEL"),
    # Top numbers 0-9
    48: ("0", "0"), 49: ("1", "1"), 50: ("2", "2"), 51: ("3", "3"), 52: ("4", "4"),
    53: ("5", "5"), 54: ("6", "6"), 55: ("7", "7"), 56: ("8", "8"), 57: ("9", "9"),
    # Letters A-Z
    **{code: (chr(code), chr(code)) for code in range(65, 91)},
    # Win keys
    0x5B: ("WIN", "WIN"),
    0x5C: ("RWIN", "WIN"),
    # Numpad
    96: ("NP0", "0"), 97: ("NP1", "1"), 98: ("NP2", "2"), 99: ("NP3", "3"), 100: ("NP4", "4"),
    101: ("NP5", "5"), 102: ("NP6", "6"), 103: ("NP7", "7"), 104: ("NP8", "8"), 105: ("NP9", "9"),
    106: ("NP*", "*"), 107: ("NP+", "+"), 109: ("NP-", "-"), 110: ("NP.", "."), 111: ("NP/", "/"),
    # Function keys F1-F12
    **{0x70 + i - 1: (f"F{i}", f"F{i}") for i in range(1, 13)},
    # Left/Right Modifiers
    0xA0: ("LSHIFT", "SHIFT"),
    0xA1: ("RSHIFT", "SHIFT"),
    0xA2: ("LCTRL", "CTRL"),
    0xA3: ("RCTRL", "CTRL"),
    0xA4: ("LALT", "ALT"),
    0xA5: ("RALT", "ALT"),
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


def is_running_as_admin() -> bool:
    """Return True if the current process has Windows Administrator privileges."""
    if sys.platform != "win32":
        return False
    try:
        return bool(ctypes.windll.shell32.IsUserAnAdmin())
    except Exception:
        return False


def normalize_key(key: object) -> tuple[str, str]:
    """Return (internal_key_code, display_label) for a pynput key object."""
    name = getattr(key, "name", None)
    if name:
        lower = name.lower()
        if lower in SPECIAL_KEY_MAP:
            return SPECIAL_KEY_MAP[lower]
        return (lower.upper()[:6], lower.upper()[:5])

    vk = getattr(key, "vk", None)
    if isinstance(vk, int) and vk in VK_MAP:
        return VK_MAP[vk]

    ch = getattr(key, "char", None)
    if ch and isinstance(ch, str):
        ch_up = ch.upper()
        if ch_up.isprintable() and ch_up.strip():
            return (ch_up, ch_up)

    return ("SPACE", "KEY")


def normalize_raw_vk(vkey: int, make_code: int, flags: int) -> Optional[tuple[str, str]]:
    """Map a Win32 RAWKEYBOARD (VKey, MakeCode, Flags) to (key_code, label)."""
    if vkey == 0 or vkey == 0xFF:
        return None  # Prefix / fake scancode

    is_e0 = bool(flags & 0x02)  # RI_KEY_E0

    # Disambiguate left/right modifiers cleanly
    if vkey == 0x10:  # VK_SHIFT
        mapped = 0
        if sys.platform == "win32":
            try:
                mapped = ctypes.windll.user32.MapVirtualKeyW(make_code, 3)  # MAPVK_VSC_TO_VK_EX
            except Exception:
                mapped = 0
        vkey = mapped if mapped in (0xA0, 0xA1) else (0xA1 if make_code == 0x36 else 0xA0)
    elif vkey == 0x11:  # VK_CONTROL
        vkey = 0xA3 if is_e0 else 0xA2
    elif vkey == 0x12:  # VK_MENU (Alt)
        vkey = 0xA5 if is_e0 else 0xA4
    elif vkey == 0x0D and is_e0:
        return ("NPENT", "ENTER")

    if vkey in VK_MAP:
        return VK_MAP[vkey]
    return None


# ---------------------------------------------------------------------------
# Win32 Raw Input Engine (Game-safe, anti-cheat friendly, cursor-lock aware)
# ---------------------------------------------------------------------------
if sys.platform == "win32":
    LRESULT = ctypes.c_ssize_t
    WNDPROC = ctypes.WINFUNCTYPE(LRESULT, wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM)

    WM_DESTROY = 0x0002
    WM_CLOSE = 0x0010
    WM_INPUT = 0x00FF

    HWND_MESSAGE = wintypes.HWND(-3)
    RID_INPUT = 0x10000003
    RIDEV_INPUTSINK = 0x00000100

    RIM_TYPEMOUSE = 0
    RIM_TYPEKEYBOARD = 1

    RI_KEY_BREAK = 0x01
    MOUSE_MOVE_ABSOLUTE = 0x01
    RI_MOUSE_LEFT_BUTTON_DOWN = 0x0001
    RI_MOUSE_LEFT_BUTTON_UP = 0x0002
    RI_MOUSE_RIGHT_BUTTON_DOWN = 0x0004
    RI_MOUSE_RIGHT_BUTTON_UP = 0x0008
    RI_MOUSE_MIDDLE_BUTTON_DOWN = 0x0010
    RI_MOUSE_MIDDLE_BUTTON_UP = 0x0020
    RI_MOUSE_WHEEL = 0x0400

    class WNDCLASSEXW(ctypes.Structure):
        _fields_ = [
            ("cbSize", wintypes.UINT),
            ("style", wintypes.UINT),
            ("lpfnWndProc", WNDPROC),
            ("cbClsExtra", ctypes.c_int),
            ("cbWndExtra", ctypes.c_int),
            ("hInstance", wintypes.HINSTANCE),
            ("hIcon", wintypes.HICON),
            ("hCursor", wintypes.HANDLE),
            ("hbrBackground", wintypes.HBRUSH),
            ("lpszMenuName", wintypes.LPCWSTR),
            ("lpszClassName", wintypes.LPCWSTR),
            ("hIconSm", wintypes.HICON),
        ]

    class RAWINPUTDEVICE(ctypes.Structure):
        _fields_ = [
            ("usUsagePage", wintypes.USHORT),
            ("usUsage", wintypes.USHORT),
            ("dwFlags", wintypes.DWORD),
            ("hwndTarget", wintypes.HWND),
        ]

    class RAWINPUTHEADER(ctypes.Structure):
        _fields_ = [
            ("dwType", wintypes.DWORD),
            ("dwSize", wintypes.DWORD),
            ("hDevice", wintypes.HANDLE),
            ("wParam", wintypes.WPARAM),
        ]

    class _RAWMOUSE_BUTTONS(ctypes.Structure):
        _fields_ = [
            ("usButtonFlags", wintypes.USHORT),
            ("usButtonData", wintypes.USHORT),
        ]

    class _RAWMOUSE_UNION(ctypes.Union):
        _fields_ = [
            ("ulButtons", wintypes.ULONG),
            ("buttons", _RAWMOUSE_BUTTONS),
        ]

    class RAWMOUSE(ctypes.Structure):
        _anonymous_ = ("_u",)
        _fields_ = [
            ("usFlags", wintypes.USHORT),
            ("_pad", wintypes.USHORT),
            ("_u", _RAWMOUSE_UNION),
            ("ulRawButtons", wintypes.ULONG),
            ("lLastX", wintypes.LONG),
            ("lLastY", wintypes.LONG),
            ("ulExtraInformation", wintypes.ULONG),
        ]

    class RAWKEYBOARD(ctypes.Structure):
        _fields_ = [
            ("MakeCode", wintypes.USHORT),
            ("Flags", wintypes.USHORT),
            ("Reserved", wintypes.USHORT),
            ("VKey", wintypes.USHORT),
            ("Message", wintypes.UINT),
            ("ExtraInformation", wintypes.ULONG),
        ]

    class _RAWINPUT_DATA(ctypes.Union):
        _fields_ = [
            ("mouse", RAWMOUSE),
            ("keyboard", RAWKEYBOARD),
        ]

    class RAWINPUT(ctypes.Structure):
        _fields_ = [
            ("header", RAWINPUTHEADER),
            ("data", _RAWINPUT_DATA),
        ]

    _user32 = ctypes.windll.user32
    _kernel32 = ctypes.windll.kernel32

    _kernel32.GetModuleHandleW.argtypes = [wintypes.LPCWSTR]
    _kernel32.GetModuleHandleW.restype = wintypes.HMODULE

    _user32.DefWindowProcW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
    _user32.DefWindowProcW.restype = LRESULT

    _user32.RegisterClassExW.argtypes = [ctypes.POINTER(WNDCLASSEXW)]
    _user32.RegisterClassExW.restype = wintypes.ATOM

    _user32.UnregisterClassW.argtypes = [wintypes.LPCWSTR, wintypes.HINSTANCE]
    _user32.UnregisterClassW.restype = wintypes.BOOL

    _user32.CreateWindowExW.argtypes = [
        wintypes.DWORD, wintypes.LPCWSTR, wintypes.LPCWSTR, wintypes.DWORD,
        ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int,
        wintypes.HWND, wintypes.HMENU, wintypes.HINSTANCE, wintypes.LPVOID,
    ]
    _user32.CreateWindowExW.restype = wintypes.HWND

    _user32.DestroyWindow.argtypes = [wintypes.HWND]
    _user32.DestroyWindow.restype = wintypes.BOOL

    _user32.PostMessageW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
    _user32.PostMessageW.restype = wintypes.BOOL

    _user32.PostQuitMessage.argtypes = [ctypes.c_int]
    _user32.PostQuitMessage.restype = None

    _user32.GetMessageW.argtypes = [ctypes.POINTER(wintypes.MSG), wintypes.HWND, wintypes.UINT, wintypes.UINT]
    _user32.GetMessageW.restype = ctypes.c_int

    _user32.TranslateMessage.argtypes = [ctypes.POINTER(wintypes.MSG)]
    _user32.TranslateMessage.restype = wintypes.BOOL

    _user32.DispatchMessageW.argtypes = [ctypes.POINTER(wintypes.MSG)]
    _user32.DispatchMessageW.restype = LRESULT

    _user32.RegisterRawInputDevices.argtypes = [ctypes.POINTER(RAWINPUTDEVICE), wintypes.UINT, wintypes.UINT]
    _user32.RegisterRawInputDevices.restype = wintypes.BOOL

    _user32.GetRawInputData.argtypes = [
        wintypes.HANDLE, wintypes.UINT, wintypes.LPVOID, ctypes.POINTER(wintypes.UINT), wintypes.UINT,
    ]
    _user32.GetRawInputData.restype = wintypes.UINT

    _user32.MapVirtualKeyW.argtypes = [wintypes.UINT, wintypes.UINT]
    _user32.MapVirtualKeyW.restype = wintypes.UINT

    # ---- Lightweight XInput Gamepad support (zero external packages) ----
    class XINPUT_GAMEPAD(ctypes.Structure):
        _fields_ = [
            ("wButtons", wintypes.WORD),
            ("bLeftTrigger", wintypes.BYTE),
            ("bRightTrigger", wintypes.BYTE),
            ("sThumbLX", ctypes.c_short),
            ("sThumbLY", ctypes.c_short),
            ("sThumbRX", ctypes.c_short),
            ("sThumbRY", ctypes.c_short),
        ]

    class XINPUT_STATE(ctypes.Structure):
        _fields_ = [
            ("dwPacketNumber", wintypes.DWORD),
            ("Gamepad", XINPUT_GAMEPAD),
        ]

    def _load_xinput():
        for dll_name in ("xinput1_4.dll", "xinput9_1_0.dll", "xinput1_3.dll"):
            try:
                dll = ctypes.windll.LoadLibrary(dll_name)
                dll.XInputGetState.argtypes = [wintypes.DWORD, ctypes.POINTER(XINPUT_STATE)]
                dll.XInputGetState.restype = wintypes.DWORD
                return dll
            except Exception:
                continue
        return None


class _Win32RawInputThread(threading.Thread):
    """Dedicated hidden Win32 HWND_MESSAGE thread receiving HID Raw Input (RIDEV_INPUTSINK)."""

    _class_counter = 0

    def __init__(self, monitor: "GlobalInputMonitor") -> None:
        super().__init__(daemon=True, name="ParrotRawInput")
        self._monitor = monitor
        self._hwnd: Optional[int] = None
        self._ready = threading.Event()
        self.started_ok = False
        self._wndproc_ref = None
        self._raw_buf = ctypes.create_string_buffer(128)
        self._header_size = ctypes.sizeof(RAWINPUTHEADER)

    def run(self) -> None:
        hinst = _kernel32.GetModuleHandleW(None)
        _Win32RawInputThread._class_counter += 1
        cls_name = f"ParrotDeskPetRawInput_{id(self)}_{_Win32RawInputThread._class_counter}"

        def _wnd_proc(hwnd, msg, wparam, lparam):
            if msg == WM_INPUT:
                self._handle_wm_input(lparam)
                return 0
            if msg == WM_CLOSE:
                _user32.DestroyWindow(hwnd)
                return 0
            if msg == WM_DESTROY:
                _user32.PostQuitMessage(0)
                return 0
            return _user32.DefWindowProcW(hwnd, msg, wparam, lparam)

        self._wndproc_ref = WNDPROC(_wnd_proc)
        wc = WNDCLASSEXW()
        wc.cbSize = ctypes.sizeof(WNDCLASSEXW)
        wc.lpfnWndProc = self._wndproc_ref
        wc.hInstance = hinst
        wc.lpszClassName = cls_name

        atom = _user32.RegisterClassExW(ctypes.byref(wc))
        if not atom:
            self._ready.set()
            return

        hwnd = _user32.CreateWindowExW(
            0, cls_name, "ParrotDeskPetRawInput", 0,
            0, 0, 0, 0,
            HWND_MESSAGE, None, hinst, None,
        )
        if not hwnd:
            _user32.UnregisterClassW(cls_name, hinst)
            self._ready.set()
            return

        self._hwnd = hwnd

        # Register both Raw Keyboard (Usage 6) and Raw Mouse (Usage 2) with RIDEV_INPUTSINK
        devices = (RAWINPUTDEVICE * 2)(
            RAWINPUTDEVICE(0x01, 0x06, RIDEV_INPUTSINK, hwnd),
            RAWINPUTDEVICE(0x01, 0x02, RIDEV_INPUTSINK, hwnd),
        )
        ok = _user32.RegisterRawInputDevices(devices, 2, ctypes.sizeof(RAWINPUTDEVICE))
        if not ok:
            _user32.DestroyWindow(hwnd)
            _user32.UnregisterClassW(cls_name, hinst)
            self._hwnd = None
            self._ready.set()
            return

        self.started_ok = True
        self._ready.set()

        msg = wintypes.MSG()
        while True:
            ret = _user32.GetMessageW(ctypes.byref(msg), None, 0, 0)
            if ret <= 0:
                break
            _user32.TranslateMessage(ctypes.byref(msg))
            _user32.DispatchMessageW(ctypes.byref(msg))

        self._hwnd = None
        _user32.UnregisterClassW(cls_name, hinst)

    def wait_ready(self, timeout: float = 2.0) -> bool:
        self._ready.wait(timeout)
        return self.started_ok

    def stop(self) -> None:
        hwnd = self._hwnd
        if hwnd:
            try:
                _user32.PostMessageW(hwnd, WM_CLOSE, 0, 0)
            except Exception:
                pass

    def _handle_wm_input(self, lparam: int) -> None:
        hraw = wintypes.HANDLE(lparam)
        size = wintypes.UINT(len(self._raw_buf))
        res = _user32.GetRawInputData(
            hraw, RID_INPUT, ctypes.byref(self._raw_buf), ctypes.byref(size), self._header_size
        )
        if res == 0xFFFFFFFF:
            # Buffer too small? Query exact size and grow once
            needed = wintypes.UINT(0)
            if _user32.GetRawInputData(hraw, RID_INPUT, None, ctypes.byref(needed), self._header_size) != 0:
                return
            if needed.value == 0 or needed.value > 4096:
                return
            self._raw_buf = ctypes.create_string_buffer(needed.value)
            size = wintypes.UINT(needed.value)
            res = _user32.GetRawInputData(
                hraw, RID_INPUT, ctypes.byref(self._raw_buf), ctypes.byref(size), self._header_size
            )
            if res == 0xFFFFFFFF:
                return

        raw = RAWINPUT.from_buffer(self._raw_buf)
        dtype = raw.header.dwType

        if dtype == RIM_TYPEKEYBOARD:
            kb = raw.data.keyboard
            mapped = normalize_raw_vk(kb.VKey, kb.MakeCode, kb.Flags)
            if mapped is None:
                return
            code, label = mapped
            is_break = bool(kb.Flags & RI_KEY_BREAK)
            if is_break:
                self._monitor._emit_key_release(code)
            else:
                self._monitor._emit_key_press(code, label)

        elif dtype == RIM_TYPEMOUSE:
            ms = raw.data.mouse
            bf = ms.buttons.usButtonFlags
            if bf:
                if bf & RI_MOUSE_LEFT_BUTTON_DOWN:
                    self._monitor.mouse_button.emit("left", True)
                if bf & RI_MOUSE_LEFT_BUTTON_UP:
                    self._monitor.mouse_button.emit("left", False)
                if bf & RI_MOUSE_RIGHT_BUTTON_DOWN:
                    self._monitor.mouse_button.emit("right", True)
                if bf & RI_MOUSE_RIGHT_BUTTON_UP:
                    self._monitor.mouse_button.emit("right", False)
                if bf & RI_MOUSE_MIDDLE_BUTTON_DOWN:
                    self._monitor.mouse_button.emit("middle", True)
                if bf & RI_MOUSE_MIDDLE_BUTTON_UP:
                    self._monitor.mouse_button.emit("middle", False)
                if bf & RI_MOUSE_WHEEL:
                    # Signed 16-bit wheel delta (typically +/-120 per detent)
                    wheel_raw = ctypes.c_short(ms.buttons.usButtonData).value
                    if wheel_raw != 0:
                        self._monitor.mouse_scrolled.emit(1 if wheel_raw > 0 else -1)

            # Hardware relative mouse delta — works even when 3D/FPS games lock cursor to center!
            if (ms.usFlags & MOUSE_MOVE_ABSOLUTE) == 0 and (ms.lLastX != 0 or ms.lLastY != 0):
                self._monitor.raw_mouse_delta.emit(int(ms.lLastX), int(ms.lLastY))


class _XInputPollerThread(threading.Thread):
    """Lightweight Windows XInput gamepad poller so controller games animate the pet too."""

    # Map XInput button bits -> desktop pet keyboard codes
    _BTN_MAP: tuple[tuple[int, str, str], ...] = (
        (0x0001, "UP", "↑"),        # DPAD_UP
        (0x0002, "DOWN", "↓"),      # DPAD_DOWN
        (0x0004, "LEFT", "←"),      # DPAD_LEFT
        (0x0008, "RIGHT", "→"),     # DPAD_RIGHT
        (0x0010, "ESC", "ESC"),     # START
        (0x0020, "TAB", "TAB"),     # BACK
        (0x0100, "F", "F"),         # LB
        (0x0200, "R", "R"),         # RB
        (0x1000, "SPACE", "SPACE"), # A
        (0x2000, "LSHIFT", "SHIFT"),# B
        (0x4000, "E", "E"),         # X
        (0x8000, "Q", "Q"),         # Y
    )

    def __init__(self, monitor: "GlobalInputMonitor") -> None:
        super().__init__(daemon=True, name="ParrotXInput")
        self._monitor = monitor
        self._stop_evt = threading.Event()

    def stop(self) -> None:
        self._stop_evt.set()

    def run(self) -> None:
        if sys.platform != "win32":
            return
        xinput = _load_xinput()
        if xinput is None:
            return

        state = XINPUT_STATE()
        prev_keys: set[str] = set()
        prev_lmb = False
        prev_rmb = False
        active_idx: Optional[int] = None
        last_hold_ping = 0.0

        while not self._stop_evt.is_set():
            # Discover connected gamepad without burning CPU when none is attached
            if active_idx is None:
                for i in range(4):
                    if xinput.XInputGetState(i, ctypes.byref(state)) == 0:
                        active_idx = i
                        break
                if active_idx is None:
                    self._stop_evt.wait(1.8)
                    continue

            res = xinput.XInputGetState(active_idx, ctypes.byref(state))
            if res != 0:
                # Controller disconnected — release any held synthetic keys
                for k in list(prev_keys):
                    self._monitor._emit_key_release(k)
                prev_keys.clear()
                if prev_lmb:
                    self._monitor.mouse_button.emit("left", False)
                    prev_lmb = False
                if prev_rmb:
                    self._monitor.mouse_button.emit("right", False)
                    prev_rmb = False
                active_idx = None
                self._stop_evt.wait(1.2)
                continue

            gp = state.Gamepad
            now_keys: dict[str, str] = {}
            btns = gp.wButtons
            for mask, code, label in self._BTN_MAP:
                if btns & mask:
                    now_keys[code] = label

            # Left thumbstick -> WASD
            if gp.sThumbLY > 11000:
                now_keys["W"] = "W"
            elif gp.sThumbLY < -11000:
                now_keys["S"] = "S"
            if gp.sThumbLX < -11000:
                now_keys["A"] = "A"
            elif gp.sThumbLX > 11000:
                now_keys["D"] = "D"

            now_t = time.perf_counter()
            for code, label in now_keys.items():
                if code not in prev_keys:
                    self._monitor._emit_key_press(code, label)
                    last_hold_ping = now_t
            if now_keys and (now_t - last_hold_ping) > 0.75:
                first_code, first_label = next(iter(now_keys.items()))
                self._monitor._emit_key_press(first_code, first_label)
                last_hold_ping = now_t
            for code in prev_keys - set(now_keys.keys()):
                self._monitor._emit_key_release(code)
            prev_keys = set(now_keys.keys())

            # Triggers -> mouse clicks
            lmb = gp.bRightTrigger > 75
            rmb = gp.bLeftTrigger > 75
            if lmb != prev_lmb:
                self._monitor.mouse_button.emit("left", lmb)
                prev_lmb = lmb
            if rmb != prev_rmb:
                self._monitor.mouse_button.emit("right", rmb)
                prev_rmb = rmb

            # Right thumbstick -> smooth raw mouse delta
            rx = gp.sThumbRX if abs(gp.sThumbRX) > 8500 else 0
            ry = gp.sThumbRY if abs(gp.sThumbRY) > 8500 else 0
            if rx != 0 or ry != 0:
                dx = int(rx / 1800)
                dy = int(-ry / 1800)
                if dx != 0 or dy != 0:
                    self._monitor.raw_mouse_delta.emit(dx, dy)

            self._stop_evt.wait(0.02)  # 50 Hz when controller active


class GlobalInputMonitor(QObject):
    """
    Thread-safe global keyboard, mouse & gamepad monitor emitting Qt signals.

    Uses Win32 Raw Input (RIDEV_INPUTSINK) as primary backend on Windows so
    3D/cursor-locked games and heavy CPU loads work reliably without hook timeouts,
    with automatic pynput fallback + lightweight XInput gamepad support.
    """

    key_pressed = Signal(str, str)       # (key_code, display_label)
    key_released = Signal(str)           # (key_code)
    mouse_button = Signal(str, bool)     # (button_name, is_down)
    mouse_scrolled = Signal(int)         # (dy)
    raw_mouse_delta = Signal(int, int)   # (dx, dy) hardware relative motion

    def __init__(self, parent: Optional[QObject] = None) -> None:
        super().__init__(parent)
        self._raw_thread: Optional[_Win32RawInputThread] = None
        self._xinput_thread: Optional[_XInputPollerThread] = None
        self._kb_listener = None
        self._mouse_listener = None
        self._held_keys: set[str] = set()
        self.backend_name: str = "none"

    def start(self) -> None:
        # 1. Prefer Win32 Raw Input (RIDEV_INPUTSINK) on Windows
        if sys.platform == "win32" and self._raw_thread is None:
            raw_t = _Win32RawInputThread(self)
            raw_t.start()
            if raw_t.wait_ready(2.0):
                self._raw_thread = raw_t
                self.backend_name = "raw_input"

        # 2. Fallback to pynput if Raw Input unavailable
        if self.backend_name == "none" and pynput_keyboard is not None and pynput_mouse is not None:
            if self._kb_listener is None:
                self._kb_listener = pynput_keyboard.Listener(
                    on_press=self._on_pynput_key_press,
                    on_release=self._on_pynput_key_release,
                )
                self._kb_listener.daemon = True
                self._kb_listener.start()

            if self._mouse_listener is None:
                self._mouse_listener = pynput_mouse.Listener(
                    on_click=self._on_pynput_mouse_click,
                    on_scroll=self._on_pynput_mouse_scroll,
                )
                self._mouse_listener.daemon = True
                self._mouse_listener.start()
            self.backend_name = "pynput"

        # 3. Start lightweight XInput gamepad poller on Windows
        if sys.platform == "win32" and self._xinput_thread is None:
            self._xinput_thread = _XInputPollerThread(self)
            self._xinput_thread.start()

    def stop(self) -> None:
        if self._raw_thread is not None:
            self._raw_thread.stop()
            self._raw_thread = None
        if self._xinput_thread is not None:
            self._xinput_thread.stop()
            self._xinput_thread = None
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
        self.backend_name = "none"

    def _emit_key_press(self, code: str, label: str) -> None:
        self._held_keys.add(code)
        self.key_pressed.emit(code, label)

    def _emit_key_release(self, code: str) -> None:
        self._held_keys.discard(code)
        self.key_released.emit(code)

    def _on_pynput_key_press(self, key: object) -> None:
        code, label = normalize_key(key)
        self._emit_key_press(code, label)

    def _on_pynput_key_release(self, key: object) -> None:
        code, _ = normalize_key(key)
        self._emit_key_release(code)

    def _on_pynput_mouse_click(self, _x: int, _y: int, button: object, pressed: bool) -> None:
        bname = getattr(button, "name", "left")
        if bname not in ("left", "right", "middle"):
            bname = "left"
        self.mouse_button.emit(bname, bool(pressed))

    def _on_pynput_mouse_scroll(self, _x: int, _y: int, _dx: int, dy: int) -> None:
        if dy != 0:
            self.mouse_scrolled.emit(int(dy))
