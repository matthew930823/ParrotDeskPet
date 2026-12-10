from __future__ import annotations

import ctypes
import math
import random
import shutil
import subprocess
import sys
import time
from collections import deque
from pathlib import Path
from typing import Dict, Optional

from PySide6.QtCore import QPoint, QPointF, QRectF, QSize, Qt, QTimer
from PySide6.QtGui import (
    QAction,
    QActionGroup,
    QColor,
    QCursor,
    QFont,
    QIcon,
    QImage,
    QPainter,
    QPen,
    QPixmap,
    QWheelEvent,
)
from PySide6.QtWidgets import (
    QApplication,
    QFileDialog,
    QMenu,
    QSystemTrayIcon,
    QWidget,
)

from config import APP_DIR, CUSTOM_SKINS_DIR, IS_FROZEN, DailyStats, PetSettings
from desk_renderer import DeskRenderer
from input_monitor import GlobalInputMonitor, is_running_as_admin
from settings_dialog import SettingsDialog
from skins import BaseSkin, PetAnimState, load_all_skins

BASE_W = 520
BASE_H = 304
VISUAL_BOTTOM_Y = 295.0  # Exact visual bottom lip of the keyboard/mousepad for flush taskbar docking
TASKBAR_SNAP_MARGIN = 34  # Magnetic pull distance (px) when dragging near the bottom taskbar

# Windows extended style flags for click-through overlay
GWL_EXSTYLE = -20
WS_EX_LAYERED = 0x00080000
WS_EX_TRANSPARENT = 0x00000020


def _set_win_click_through(hwnd: int, enable: bool) -> None:
    """Toggle Windows WS_EX_TRANSPARENT so clicks pass cleanly to windows underneath."""
    try:
        user32 = ctypes.windll.user32
        ex_style = user32.GetWindowLongW(hwnd, GWL_EXSTYLE)
        if enable:
            ex_style |= WS_EX_LAYERED | WS_EX_TRANSPARENT
        else:
            ex_style &= ~WS_EX_TRANSPARENT
        user32.SetWindowLongW(hwnd, GWL_EXSTYLE, ex_style)
    except Exception:
        pass


def _exp_lerp(current: float, target: float, speed: float, dt: float) -> float:
    alpha = 1.0 - math.exp(-speed * dt)
    return current + (target - current) * alpha


def _step_spring(
    pos: float,
    vel: float,
    target: float,
    stiffness: float,
    damping: float,
    dt: float,
    limit: float,
) -> tuple[float, float]:
    """Stable semi-implicit 2nd-order damped spring oscillator for Live2D hair/ahoge/cloth physics."""
    sub_dt = min(dt, 0.025)
    acc = -stiffness * (pos - target) - damping * vel
    vel = vel + acc * sub_dt
    pos = pos + vel * sub_dt
    if pos > limit:
        pos = limit
        vel *= -0.25
    elif pos < -limit:
        pos = -limit
        vel *= -0.25
    return pos, vel


class DesktopPetWindow(QWidget):
    def __init__(self) -> None:
        super().__init__()
        self.settings = PetSettings.load()
        self.stats = DailyStats.load()
        self.desk = DeskRenderer()
        self.skins: Dict[str, BaseSkin] = load_all_skins()

        if self.settings.skin_id not in self.skins:
            self.settings.skin_id = next(iter(self.skins.keys()))
        self.current_skin: BaseSkin = self.skins[self.settings.skin_id]

        # Window setup: frameless, transparent, always on top, hidden from taskbar
        flags = Qt.FramelessWindowHint | Qt.Tool
        if self.settings.always_on_top:
            flags |= Qt.WindowStaysOnTopHint
        self.setWindowFlags(flags)
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WA_NoSystemBackground, True)
        self.setMouseTracking(True)

        # Drag, taskbar-docking & single gear icon hover state
        self._dragging = False
        self._drag_offset = QPoint()
        self._docked_to_taskbar = False
        self._mouse_inside = False
        self._hover_alpha = 0.0
        self._hover_btn: Optional[str] = None  # "gear_status" | "open_settings"
        self._settings_dialog: Optional[SettingsDialog] = None

        # Animation & input state
        self.state = PetAnimState(desk_y=self.desk.desk_y)
        self._last_tick = time.perf_counter()
        self._last_activity_t = time.perf_counter()
        self._last_key_t = -10.0
        self._last_mouse_move_t = -10.0
        self._last_right_key_t = -10.0
        self._last_cursor_global = QCursor.pos()

        # Keyboard & mouse visual state
        self._key_glow: Dict[str, float] = {}
        self._ripple_glow: Dict[str, float] = {}
        self._held_keys: set[str] = set()
        self._recent_keys: deque[str] = deque(maxlen=8)
        self._active_key_label: str = "READY"
        self._key_bounce: float = 0.0
        self._typing_timestamps: deque[float] = deque(maxlen=24)

        self._left_mouse_down = False
        self._right_mouse_down = False
        self._scroll_glow = 0.0
        self._knob_angle = -35.0
        self._knob_target_angle = -35.0
        self._mouse_u = 0.5
        self._mouse_v = 0.5
        self._mouse_grip_pt = self.desk.pad_point(0.5, 0.5)
        self._raw_dx_accum = 0.0
        self._raw_dy_accum = 0.0
        self._last_raw_mouse_t = -10.0
        self._last_cursor_move_t = -10.0
        self._locked_raw_dist = 0.0
        self._cursor_locked_mode = False
        self._raw_gaze_x = 0.0
        self._raw_gaze_y = 0.0
        self.is_admin = is_running_as_admin()

        # Hand target positions (smooth spring interpolation) — home row right in front of shoulders!
        self._left_rest = self.desk.kb_point(0.70, 0.38)
        self._right_rest_kb = self.desk.kb_point(0.40, 0.38)
        self._left_target = QPointF(self._left_rest)
        self._right_target = QPointF(self._mouse_grip_pt)
        self.state.left_hand_pos = QPointF(self._left_rest)
        self.state.right_hand_pos = QPointF(self._mouse_grip_pt)
        self._space_toggle = False

        # Blink scheduling
        self._next_blink_t = time.perf_counter() + random.uniform(2.2, 4.5)
        self._blink_phase = -1.0  # <0 means idle, 0..1 means blinking

        # Live2D 2nd-order spring physics state (hair, ahoge, cape, eye-open bounce)
        self._prev_head_dx = 0.0
        self._prev_head_dy = 0.0
        self._prev_head_rot = 0.0
        self._prev_blink = 0.0
        self._hair_vx = 0.0
        self._hair_vy = 0.0
        self._back_hair_v = 0.0
        self._ahoge_v = 0.0
        self._cape_v = 0.0
        self._eye_bounce_v = 0.0

        # Stats auto-save timer counter
        self._stats_dirty = False
        self._last_stats_save = time.perf_counter()

        # Apply initial scale & screen placement
        self._apply_scale(self.settings.scale, recenter=False)
        self._restore_or_place_window()

        # Start global keyboard/mouse/gamepad monitor (Raw Input + XInput)
        self.monitor = GlobalInputMonitor(self)
        self.monitor.key_pressed.connect(self._on_global_key_press)
        self.monitor.key_released.connect(self._on_global_key_release)
        self.monitor.mouse_button.connect(self._on_global_mouse_button)
        self.monitor.mouse_scrolled.connect(self._on_global_mouse_scroll)
        self.monitor.raw_mouse_delta.connect(self._on_raw_mouse_delta)
        self.monitor.start()

        # Setup System Tray icon
        self._tray: Optional[QSystemTrayIcon] = None
        self._setup_tray()

        # 60 FPS animation loop
        self._timer = QTimer(self)
        self._timer.setInterval(16)
        self._timer.timeout.connect(self._tick)
        self._timer.start()

    # ------------------------------------------------------------------
    # Window sizing, taskbar magnetic snapping & click-through
    # ------------------------------------------------------------------
    def _visual_bottom_offset(self, scale: Optional[float] = None) -> int:
        s = self.settings.scale if scale is None else scale
        return int(round(VISUAL_BOTTOM_Y * s))

    def _taskbar_dock_y(self, ref_pt: QPoint, scale: Optional[float] = None) -> tuple[bool, int, QRectF]:
        """Return (has_bottom_taskbar, dock_y, available_rect) for the monitor containing ref_pt."""
        scr = QApplication.screenAt(ref_pt) or QApplication.primaryScreen()
        if scr is None:
            return (False, 1080 - self._visual_bottom_offset(scale), QRectF(0, 0, 1920, 1080))
        full = scr.geometry()
        avail = scr.availableGeometry()
        has_bottom_bar = (full.bottom() - avail.bottom()) >= 16
        dock_y = (avail.bottom() + 1) - self._visual_bottom_offset(scale)
        return (has_bottom_bar, dock_y, QRectF(avail))

    def _snap_pos_to_taskbar(self, target_pos: QPoint, force_dock: bool = False) -> QPoint:
        """Magnetically align keyboard bottom flush onto the Windows bottom taskbar when dragging near it."""
        center = QPoint(target_pos.x() + self.width() // 2, target_pos.y() + self.height() // 2)
        has_bar, dock_y, avail = self._taskbar_dock_y(center)
        x = target_pos.x()
        y = target_pos.y()

        # Subtle left/right screen edge magnetic snap (keeps keyboard neatly inside monitor)
        kb_left_off = int(round(145.0 * self.settings.scale))
        kb_right_off = int(round(395.0 * self.settings.scale))
        if abs((x + kb_left_off) - int(avail.left())) <= 16:
            x = int(avail.left()) - kb_left_off
        elif abs((x + kb_right_off) - int(avail.right())) <= 16:
            x = int(avail.right()) - kb_right_off

        if force_dock:
            self._docked_to_taskbar = has_bar
            return QPoint(x, dock_y)

        if has_bar:
            # Automatically snap & align flush with the bottom taskbar when dragged near or against it!
            if y >= dock_y - TASKBAR_SNAP_MARGIN:
                self._docked_to_taskbar = True
                return QPoint(x, dock_y)
            self._docked_to_taskbar = False
            return QPoint(x, y)

        # Even if bottom taskbar is auto-hidden, gently snap near bottom screen edge
        if abs(y - dock_y) <= 20:
            self._docked_to_taskbar = True
            return QPoint(x, dock_y)
        self._docked_to_taskbar = False
        return QPoint(x, y)

    def _apply_scale(self, scale: float, recenter: bool = True) -> None:
        scale = max(0.55, min(1.85, round(scale, 2)))
        old_center = self.geometry().center() if recenter else None
        was_docked = self._docked_to_taskbar
        self.settings.scale = scale
        w = int(round(BASE_W * scale))
        h = int(round(BASE_H * scale))
        self.setFixedSize(w, h)
        if old_center is not None:
            new_x = old_center.x() - w // 2
            if was_docked:
                # Stay glued flush on top of the taskbar while resizing!
                _, dock_y, _ = self._taskbar_dock_y(old_center, scale)
                self.move(new_x, dock_y)
            else:
                self.move(new_x, old_center.y() - h // 2)

    def _restore_or_place_window(self) -> None:
        screen = QApplication.primaryScreen()
        geo = screen.availableGeometry() if screen else QRectF(0, 0, 1920, 1080).toRect()
        if self.settings.pos_x is not None and self.settings.pos_y is not None:
            x = max(geo.left() - self.width() // 2, min(geo.right() - 60, self.settings.pos_x))
            y = max(geo.top() - 40, min(geo.bottom() - 40, self.settings.pos_y))
            snapped = self._snap_pos_to_taskbar(QPoint(x, y), force_dock=False)
            self.move(snapped)
        else:
            # Default: sit neatly flush right on top of the bottom-right taskbar!
            default_x = geo.right() - int(round(418.0 * self.settings.scale))
            snapped = self._snap_pos_to_taskbar(QPoint(default_x, geo.bottom()), force_dock=True)
            self.move(snapped)

    def showEvent(self, event) -> None:
        super().showEvent(event)
        if self.settings.click_through:
            _set_win_click_through(int(self.winId()), True)

    def set_click_through(self, enable: bool) -> None:
        self.settings.click_through = enable
        _set_win_click_through(int(self.winId()), enable)
        self.settings.save()
        self._rebuild_tray_menu()
        if self._settings_dialog is not None and self._settings_dialog.isVisible():
            self._settings_dialog.sync_from_pet()
        if self._tray and enable:
            self._tray.showMessage(
                "桌寵點擊穿透已開啟",
                "現在滑鼠會直接點到後方視窗。想關閉請右鍵點右下角系統匣圖示。",
                QSystemTrayIcon.Information,
                2600,
            )

    def set_always_on_top(self, enable: bool) -> None:
        if self.settings.always_on_top == enable:
            return
        self.settings.always_on_top = enable
        self.settings.save()
        pos = self.pos()
        flags = Qt.FramelessWindowHint | Qt.Tool
        if enable:
            flags |= Qt.WindowStaysOnTopHint
        self.setWindowFlags(flags)
        self.move(pos)
        self.show()
        if self.settings.click_through:
            _set_win_click_through(int(self.winId()), True)
        self._rebuild_tray_menu()

    def set_skin(self, skin_id: str) -> None:
        if skin_id not in self.skins:
            return
        self.settings.skin_id = skin_id
        self.current_skin = self.skins[skin_id]
        self.settings.save()
        self._update_tray_icon()
        self._rebuild_tray_menu()
        if self._settings_dialog is not None and self._settings_dialog.isVisible():
            self._settings_dialog.sync_from_pet()
        self.update()

    def cycle_skin(self, delta: int) -> None:
        ordered = []
        for cat in ("anime", "animal", "custom"):
            ordered.extend(s.skin_id for s in self.skins.values() if s.category == cat)
        if not ordered:
            return
        try:
            idx = ordered.index(self.current_skin.skin_id)
        except ValueError:
            idx = 0
        self.set_skin(ordered[(idx + delta) % len(ordered)])

    def open_settings_dialog(self) -> None:
        if self._settings_dialog is None:
            self._settings_dialog = SettingsDialog(self)
        else:
            self._settings_dialog.rebuild_skin_grid()
            self._settings_dialog.sync_from_pet()

        # Position cleanly beside the pet without going off-screen
        scr = QApplication.screenAt(self.geometry().center()) or QApplication.primaryScreen()
        geo = scr.availableGeometry() if scr else QRectF(0, 0, 1920, 1080).toRect()
        dlg_w = self._settings_dialog.width()
        dlg_h = self._settings_dialog.sizeHint().height()
        px = self.x() - dlg_w - 12
        if px < geo.left() + 10:
            px = min(geo.right() - dlg_w - 10, self.x() + self.width() + 12)
        py = max(geo.top() + 16, min(geo.bottom() - dlg_h - 16, self.y() - 40))
        self._settings_dialog.move(px, py)
        self._settings_dialog.show()
        self._settings_dialog.raise_()
        self._settings_dialog.activateWindow()

    # ------------------------------------------------------------------
    # Global Input Slots
    # ------------------------------------------------------------------
    def _on_global_key_press(self, key_code: str, label: str) -> None:
        now = time.perf_counter()
        self._last_activity_t = now
        self._last_key_t = now

        resolved_code = self.desk.layout.get_key(key_code).code
        is_new_press = resolved_code not in self._held_keys
        self._held_keys.add(resolved_code)
        self._key_glow[resolved_code] = 1.0
        for nb_code in self.desk.layout.neighbors.get(resolved_code, ()):
            self._ripple_glow[nb_code] = max(self._ripple_glow.get(nb_code, 0.0), 0.72)
        self._active_key_label = label
        self._key_bounce = 1.0

        if is_new_press:
            self.stats.ensure_today()
            self.stats.keys += 1
            self._stats_dirty = True
            self._recent_keys.append(label)
            self._typing_timestamps.append(now)
            self.state.typing_bounce = 1.0
            # Lively Live2D spring impulses on keypress (ahoge hops + hair bobs!)
            self._ahoge_v += random.choice((-1.0, 1.0)) * 95.0
            self._hair_vy += 2.6
            self._cape_v += random.choice((-1.0, 1.0)) * 0.55

        # Move corresponding paw onto the exact key location
        pt, hand = self.desk.key_target_pos(key_code)
        if key_code == "SPACE":
            # Spacebar is at TOP row (v ~ 0.10, right next to the pet!)
            if (now - self._last_mouse_move_t) < 0.8 or self._left_mouse_down or self._right_mouse_down:
                hand = "left"
                pt = self.desk.kb_point(0.66, 0.10)
            else:
                self._space_toggle = not self._space_toggle
                hand = "left" if self._space_toggle else "right"
                pt = self.desk.kb_point(0.66 if hand == "left" else 0.52, 0.10)

        if hand == "left":
            self._left_target = pt
            self.state.left_hand_press = 1.0
        else:
            self._right_target = pt
            self._last_right_key_t = now
            self.state.right_on_mouse = False
            self.state.right_hand_press = 1.0

    def _on_global_key_release(self, key_code: str) -> None:
        resolved_code = self.desk.layout.get_key(key_code).code
        self._held_keys.discard(resolved_code)

    def _on_global_mouse_button(self, button: str, is_down: bool) -> None:
        now = time.perf_counter()
        self._last_activity_t = now
        self._last_mouse_move_t = now
        self.state.right_on_mouse = True

        if button == "left":
            if is_down and not self._left_mouse_down:
                self.stats.ensure_today()
                self.stats.clicks += 1
                self._stats_dirty = True
                self.state.right_hand_press = 0.85
                self.state.typing_bounce = 0.55
            self._left_mouse_down = is_down
        elif button == "right":
            if is_down and not self._right_mouse_down:
                self.stats.ensure_today()
                self.stats.clicks += 1
                self._stats_dirty = True
                self.state.right_hand_press = 0.85
            self._right_mouse_down = is_down

    def _on_global_mouse_scroll(self, dy: int) -> None:
        now = time.perf_counter()
        self._last_activity_t = now
        self._last_mouse_move_t = now
        self.state.right_on_mouse = True
        self._scroll_glow = 1.0
        self._knob_target_angle += (1 if dy > 0 else -1) * 28.0

    def _on_raw_mouse_delta(self, dx: int, dy: int) -> None:
        now = time.perf_counter()
        self._raw_dx_accum += float(dx)
        self._raw_dy_accum += float(dy)
        self._last_raw_mouse_t = now
        self._last_activity_t = now
        self._last_mouse_move_t = now
        if (now - self._last_right_key_t) > 0.25:
            self.state.right_on_mouse = True

    def relaunch_as_admin(self) -> bool:
        """Relaunch with Windows UAC elevation so Administrator-level PC games are detected."""
        if sys.platform != "win32" or self.is_admin:
            return False
        self.stats.save()
        self.settings.save()
        try:
            if IS_FROZEN:
                exe = str(Path(sys.executable).resolve())
                params = ""
            else:
                py_exe = Path(sys.executable).resolve()
                pyw = py_exe.with_name("pythonw.exe")
                exe = str(pyw if pyw.exists() else py_exe)
                main_py = (APP_DIR / "main.py").resolve()
                params = f'"{main_py}"'
            ret = ctypes.windll.shell32.ShellExecuteW(
                None, "runas", exe, params, str(APP_DIR), 1
            )
            if int(ret) > 32:
                self.quit_app()
                return True
        except Exception:
            pass
        return False

    # ------------------------------------------------------------------
    # 60 FPS Animation Loop
    # ------------------------------------------------------------------
    def _tick(self) -> None:
        now = time.perf_counter()
        dt = min(0.05, max(0.001, now - self._last_tick))
        self._last_tick = now
        self.state.time += dt
        self.state.breath = math.sin(self.state.time * 2.4)

        # ---- 1. Poll Global Cursor + Raw Mouse Delta (Jitter-Free Desktop + 3D Cursor-Lock!) ----
        cursor = QCursor.pos()
        cursor_delta = (cursor - self._last_cursor_global).manhattanLength()
        cursor_moved = cursor_delta > 0  # Any 1px+ OS cursor motion = normal unlocked desktop!
        rdx, rdy = self._raw_dx_accum, self._raw_dy_accum
        self._raw_dx_accum = 0.0
        self._raw_dy_accum = 0.0

        scr = QApplication.screenAt(cursor) or QApplication.primaryScreen()
        at_screen_edge = False
        if scr is not None:
            sgeo = scr.geometry()
            at_screen_edge = (
                cursor.x() <= sgeo.left() + 4
                or cursor.x() >= sgeo.right() - 4
                or cursor.y() <= sgeo.top() + 4
                or cursor.y() >= sgeo.bottom() - 4
            )
            abs_u = max(0.0, min(1.0, (cursor.x() - sgeo.x()) / max(1, sgeo.width())))
            abs_v = max(0.0, min(1.0, (cursor.y() - sgeo.y()) / max(1, sgeo.height())))
        else:
            abs_u, abs_v = self._mouse_u, self._mouse_v

        if cursor_moved:
            self._last_cursor_global = cursor
            self._last_cursor_move_t = now
            self._last_activity_t = now
            self._last_mouse_move_t = now
            self._locked_raw_dist = 0.0
            self._cursor_locked_mode = False
            if (now - self._last_right_key_t) > 0.25:
                self.state.right_on_mouse = True
            self._mouse_u = _exp_lerp(self._mouse_u, abs_u, 36.0, dt)
            self._mouse_v = _exp_lerp(self._mouse_v, abs_v, 36.0, dt)
        elif (abs(rdx) > 0.5 or abs(rdy) > 0.5) and (not at_screen_edge):
            # Only treat as a 3D cursor-locked game if cursor stayed 0px frozen for >=80ms
            # AND substantial raw hardware mouse delta accumulated (never triggers on normal desktop!)
            self._locked_raw_dist += abs(rdx) + abs(rdy)
            if self._cursor_locked_mode or ((now - self._last_cursor_move_t) >= 0.08 and self._locked_raw_dist >= 32.0):
                self._cursor_locked_mode = True
                # Continue smoothly from current (u, v) — NEVER snap/jump to (0.5, 0.5)!
                self._mouse_u = max(0.06, min(0.94, self._mouse_u + rdx / 420.0))
                self._mouse_v = max(0.06, min(0.94, self._mouse_v + rdy / 420.0))
                self._raw_gaze_x = max(-1.0, min(1.0, self._raw_gaze_x + rdx / 180.0))
                self._raw_gaze_y = max(-1.0, min(1.0, self._raw_gaze_y + rdy / 160.0))
        elif self._cursor_locked_mode:
            # Gently re-center paw on mousepad & gaze while mouse rests in locked 3D game
            self._mouse_u = _exp_lerp(self._mouse_u, 0.5, 2.2, dt)
            self._mouse_v = _exp_lerp(self._mouse_v, 0.5, 2.2, dt)
            self._raw_gaze_x = _exp_lerp(self._raw_gaze_x, 0.0, 3.2, dt)
            self._raw_gaze_y = _exp_lerp(self._raw_gaze_y, 0.0, 3.2, dt)
            if (now - self._last_raw_mouse_t) > 1.8:
                self._cursor_locked_mode = False
                self._locked_raw_dist = 0.0
        else:
            # Idle unlocked desktop: smoothly settle to exact cursor position
            self._locked_raw_dist = max(0.0, self._locked_raw_dist - dt * 120.0)
            self._mouse_u = _exp_lerp(self._mouse_u, abs_u, 28.0, dt)
            self._mouse_v = _exp_lerp(self._mouse_v, abs_v, 28.0, dt)

        # Head & Eye Tracking Vector relative to the character's head center on screen
        if self.settings.head_tracking:
            if self._cursor_locked_mode:
                target_gx = self._raw_gaze_x
                target_gy = self._raw_gaze_y
            else:
                hc_local = self.current_skin.head_center()
                scale = self.settings.scale
                hc_global = self.mapToGlobal(QPoint(int(hc_local.x() * scale), int(hc_local.y() * scale)))
                dx = cursor.x() - hc_global.x()
                dy = cursor.y() - hc_global.y()
                # Smooth nonlinear response: responsive near the pet, softly saturates across full screen
                target_gx = math.tanh(dx / 260.0)
                target_gy = math.tanh(dy / 220.0)
        else:
            target_gx, target_gy = 0.0, 0.0

        self.state.gaze_x = _exp_lerp(self.state.gaze_x, target_gx, 11.5, dt)
        self.state.gaze_y = _exp_lerp(self.state.gaze_y, target_gy, 11.5, dt)

        # Head follows cursor slightly slower than eyes (natural human/animal eye-lead-head motion!)
        target_rot = self.state.gaze_x * 10.5 + self.state.gaze_x * self.state.gaze_y * 2.5
        target_hdx = self.state.gaze_x * 10.5
        target_hdy = self.state.gaze_y * 6.5
        self.state.head_rot = _exp_lerp(self.state.head_rot, target_rot, 7.5, dt)
        self.state.head_dx = _exp_lerp(self.state.head_dx, target_hdx, 7.5, dt)
        self.state.head_dy = _exp_lerp(self.state.head_dy, target_hdy, 7.5, dt)

        # Smooth fade for hover quick-action toolbar (◀ ▶ ⚙ 設定)
        target_hover = 1.0 if self._mouse_inside else 0.0
        self._hover_alpha = _exp_lerp(self._hover_alpha, target_hover, 14.0, dt)

        # ---- 2. Typing Energy (WPM excitement) & Sleepy Idle State ----
        while self._typing_timestamps and (now - self._typing_timestamps[0]) > 2.2:
            self._typing_timestamps.popleft()
        kps = len(self._typing_timestamps) / 2.2
        target_energy = min(1.0, kps / 6.5)
        self.state.typing_energy = _exp_lerp(self.state.typing_energy, target_energy, 4.5, dt)
        self.state.typing_bounce = max(0.0, self.state.typing_bounce - dt * 5.2)
        self._key_bounce = max(0.0, self._key_bounce - dt * 6.5)
        self._scroll_glow = max(0.0, self._scroll_glow - dt * 4.5)
        sleep_sec = self.settings.sleep_timeout_sec
        self.state.is_sleepy = (sleep_sec > 0) and ((now - self._last_activity_t) > sleep_sec)

        # ---- 3. Natural 3-Stage Blinking Animation (open -> half -> closed -> half -> open) ----
        if self._blink_phase >= 0.0:
            self._blink_phase += dt / 0.20  # smooth 200ms blink with crisp half-lid frames
            if self._blink_phase >= 1.0:
                self._blink_phase = -1.0
                self.state.blink = 0.0
                gap = 0.22 if random.random() < 0.14 else random.uniform(2.6, 5.4)
                self._next_blink_t = now + gap
            else:
                self.state.blink = math.sin(self._blink_phase * math.pi)
        elif now >= self._next_blink_t:
            self._blink_phase = 0.0

        # ---- 3.5 Live2D 2nd-Order Spring Physics (Hair Pendulum, Ahoge, Cape, Eye Bounce) ----
        h_vx = (self.state.head_dx - self._prev_head_dx) / dt
        h_vy = (self.state.head_dy - self._prev_head_dy) / dt
        h_vr = (self.state.head_rot - self._prev_head_rot) / dt
        self._prev_head_dx = self.state.head_dx
        self._prev_head_dy = self.state.head_dy
        self._prev_head_rot = self.state.head_rot

        # Eye-open micro-bounce impulse right as eyelid lifts back open
        if self._prev_blink >= 0.35 and self.state.blink < 0.35:
            self._eye_bounce_v += 11.5
        self._prev_blink = self.state.blink

        t = self.state.time
        # Front bangs pendulum inertia (lags smoothly behind head turn & bobs on typing)
        self._hair_vx += (-h_vx * 0.048 - h_vr * 0.036) * dt * 22.0
        self._hair_vy += (-h_vy * 0.045) * dt * 20.0
        self.state.hair_sway_x, self._hair_vx = _step_spring(
            self.state.hair_sway_x, self._hair_vx, math.sin(t * 1.75) * 0.08, 56.0, 6.0, dt, 1.45
        )
        self.state.hair_sway_y, self._hair_vy = _step_spring(
            self.state.hair_sway_y, self._hair_vy, self.state.breath * 0.12 - self.state.typing_bounce * 0.48, 62.0, 6.4, dt, 1.35
        )

        # Slower back-hair counter-sway
        self._back_hair_v += (-h_vx * 0.055 - h_vr * 0.042) * dt * 20.0
        self.state.back_hair_sway, self._back_hair_v = _step_spring(
            self.state.back_hair_sway, self._back_hair_v, math.sin(t * 1.45 + 0.65) * 0.12, 34.0, 4.6, dt, 1.45
        )

        # Bouncy crown ahoge spring (flops on turns, hops on typing, droops gently when sleepy!)
        ahoge_target = 10.0 if self.state.is_sleepy else (math.sin(t * 2.35) * 2.2 - self.state.head_rot * 0.42)
        self._ahoge_v += (-h_vr * 0.65 - h_vx * 0.55) * dt * 20.0
        self.state.ahoge_rot, self._ahoge_v = _step_spring(
            self.state.ahoge_rot, self._ahoge_v, ahoge_target, 68.0, 4.4, dt, 15.0
        )

        # Flowing heroic cape breeze & lean inertia
        cape_target = (
            math.sin(t * 1.85) * 0.42
            + math.sin(t * 3.05) * 0.16
            + self.state.typing_energy * math.sin(t * 6.4) * 0.28
        )
        self._cape_v += (-h_vx * 0.048) * dt * 18.0
        self.state.cape_sway, self._cape_v = _step_spring(
            self.state.cape_sway, self._cape_v, cape_target, 20.0, 3.2, dt, 1.45
        )

        # Glossy eye-open bounce
        self.state.eye_bounce, self._eye_bounce_v = _step_spring(
            self.state.eye_bounce, self._eye_bounce_v, 0.0, 175.0, 11.5, dt, 1.0
        )

        # ---- 4. Key Glow Decay & Hand Interpolation ----
        if self._held_keys and (now - self._last_key_t) > 6.0:
            self._held_keys.clear()
        to_delete = []
        for k, val in self._key_glow.items():
            if k in self._held_keys:
                self._key_glow[k] = 1.0
            else:
                nv = val - dt * 4.2
                if nv <= 0.01:
                    to_delete.append(k)
                else:
                    self._key_glow[k] = nv
        for k in to_delete:
            del self._key_glow[k]

        # Smooth decay of neighbor key light ripple + rotary knob spin
        rip_del = []
        for k, val in self._ripple_glow.items():
            nv = val - dt * 3.6
            if nv <= 0.01:
                rip_del.append(k)
            else:
                self._ripple_glow[k] = nv
        for k in rip_del:
            del self._ripple_glow[k]
        self._knob_angle = _exp_lerp(self._knob_angle, self._knob_target_angle, 16.0, dt)

        # Return right hand back to mouse if idle from right-side keys for >1.1s
        if not self.state.right_on_mouse and (now - self._last_right_key_t) > 1.1:
            self.state.right_on_mouse = True
        if self.state.right_on_mouse:
            self._right_target = self.desk.pad_point(self._mouse_u, self._mouse_v)

        # Return left hand smoothly to resting pose if idle from keys >2.0s
        if (now - self._last_key_t) > 2.0:
            self._left_target = QPointF(self._left_rest)

        # Smooth spring interpolation of both paws
        lh = self.state.left_hand_pos
        rh = self.state.right_hand_pos
        self.state.left_hand_pos = QPointF(
            _exp_lerp(lh.x(), self._left_target.x(), 26.0, dt),
            _exp_lerp(lh.y(), self._left_target.y(), 26.0, dt),
        )
        r_speed = 30.0 if self.state.right_on_mouse else 26.0
        self.state.right_hand_pos = QPointF(
            _exp_lerp(rh.x(), self._right_target.x(), r_speed, dt),
            _exp_lerp(rh.y(), self._right_target.y(), r_speed, dt),
        )

        self.state.left_hand_press = max(0.0, self.state.left_hand_press - dt * 6.5)
        self.state.right_hand_press = max(0.0, self.state.right_hand_press - dt * 6.5)

        # Periodic stats save (every 5 seconds if changed)
        if self._stats_dirty and (now - self._last_stats_save) > 5.0:
            self.stats.save()
            self._stats_dirty = False
            self._last_stats_save = now

        self.update()

    # ------------------------------------------------------------------
    # Master Rendering Pipeline
    # ------------------------------------------------------------------
    def paint_scene(self, p: QPainter) -> None:
        """Render the complete desktop pet scene in logical 520x355 coordinates."""
        p.setRenderHint(QPainter.Antialiasing, True)
        p.setRenderHint(QPainter.SmoothPixmapTransform, True)

        theme = self.current_skin.desk_theme()

        # 1. Character torso & cape behind desk
        self.current_skin.draw_back_and_body(p, self.state)

        # 2. Desk horizon line + perspective mousepad/mouse + 75% mirrored keyboard
        self.desk.draw_desk_edge(p, theme)
        self._mouse_grip_pt = self.desk.draw_mousepad_and_mouse(
            p,
            theme,
            self._mouse_u,
            self._mouse_v,
            self._left_mouse_down,
            self._right_mouse_down,
            self._scroll_glow,
        )
        self.desk.draw_keyboard(
            p,
            theme,
            self._key_glow,
            ripple_glow=self._ripple_glow,
            anim_time=self.state.time,
            typing_energy=self.state.typing_energy,
            knob_angle=self._knob_angle,
        )
        self.desk.draw_desk_buddy(
            p,
            theme,
            anim_time=self.state.time,
            breath=self.state.breath,
            typing_energy=self.state.typing_energy,
            typing_bounce=self.state.typing_bounce,
            is_sleepy=self.state.is_sleepy,
        )

        # 3. Dynamic arms / hands ON TOP of keyboard & mouse (roots tucked inside shoulders!)
        self.current_skin.draw_arms(p, self.state)

        # 4. Foreground shoulder armor / pauldron / collar / chest blend OVER arm roots!
        #    -> Arms visibly emerge 100% seamlessly from inside the character's real shoulders!
        self.current_skin.draw_body_overlay(p, self.state)

        # 5. Character head (with 2.5D tilt, shift, live cursor-tracking irises & full blink/sleep)
        self.current_skin.draw_head(p, self.state)

        # 6. Retro Win95/98 floating status window ("打字中" / "操作中" + keycap + daily stats + clickable ⚙)
        if self.settings.show_status_window:
            is_typing = (time.perf_counter() - self._last_key_t) < 1.8
            self.desk.draw_status_window(
                p,
                theme,
                is_typing=is_typing,
                active_label=self._active_key_label,
                recent_keys=list(self._recent_keys),
                today_keys=self.stats.keys,
                left_down=self._left_mouse_down,
                right_down=self._right_mouse_down,
                key_bounce=self._key_bounce,
                gear_hovered=(self._hover_btn == "gear_status"),
                anim_time=self.state.time,
                typing_energy=self.state.typing_energy,
            )

        # 7. Minimalist floating single ⚙ icon button on hover
        if self._hover_alpha > 0.03:
            self._draw_hover_gear_button(p)

    # ------------------------------------------------------------------
    # Minimalist Hover Settings Gear Icon (⚙ only, no ◀ ▶ or text)
    # ------------------------------------------------------------------
    @staticmethod
    def _hover_gear_rect() -> QRectF:
        return QRectF(374.0, 26.0, 28.0, 28.0)

    def _draw_hover_gear_button(self, p: QPainter) -> None:
        a = self._hover_alpha
        rect = self._hover_gear_rect()
        hovered = (self._hover_btn == "open_settings")

        p.save()
        p.setOpacity(a)
        p.setPen(QPen(QColor(135, 195, 250, 210) if hovered else QColor(120, 165, 210, 145), 1.6))
        p.setBrush(QColor(56, 142, 226, 235) if hovered else QColor(24, 30, 44, 205))
        p.drawEllipse(rect)

        font = QFont("Segoe UI Symbol", 12, QFont.Bold)
        p.setFont(font)
        p.setPen(QColor("#FFFFFF") if hovered else QColor("#DCE8F8"))
        p.drawText(rect.adjusted(0.0, -1.0, 0.0, 0.0), Qt.AlignCenter, "⚙")
        p.restore()

    def _hit_test_ui_btn(self, local_pos: QPointF) -> Optional[str]:
        s = self.settings.scale
        lp = QPointF(local_pos.x() / s, local_pos.y() / s)
        if self.settings.show_status_window:
            if self.desk.status_settings_btn_rect().adjusted(-3, -3, 3, 3).contains(lp):
                return "gear_status"
        if self._hover_alpha > 0.15:
            if self._hover_gear_rect().adjusted(-3, -3, 3, 3).contains(lp):
                return "open_settings"
        return None

    def paintEvent(self, _event) -> None:
        p = QPainter(self)
        s = self.settings.scale
        p.scale(s, s)
        self.paint_scene(p)
        p.end()

    # ------------------------------------------------------------------
    # Mouse Drag (with Bottom Taskbar Magnetic Snap), Gear Click & Zoom
    # ------------------------------------------------------------------
    def enterEvent(self, event) -> None:
        self._mouse_inside = True
        super().enterEvent(event)

    def leaveEvent(self, event) -> None:
        self._mouse_inside = False
        self._hover_btn = None
        self.setCursor(Qt.ArrowCursor)
        super().leaveEvent(event)

    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.LeftButton:
            hit = self._hit_test_ui_btn(event.position())
            if hit in ("gear_status", "open_settings"):
                self.open_settings_dialog()
                event.accept()
                return

            if not self.settings.locked:
                self._dragging = True
                self._drag_offset = event.globalPosition().toPoint() - self.frameGeometry().topLeft()
                event.accept()
        elif event.button() == Qt.RightButton:
            self._build_menu().exec(event.globalPosition().toPoint())
            event.accept()

    def mouseMoveEvent(self, event) -> None:
        if self._dragging and (event.buttons() & Qt.LeftButton):
            raw_pos = event.globalPosition().toPoint() - self._drag_offset
            snapped = self._snap_pos_to_taskbar(raw_pos, force_dock=False)
            self.move(snapped)
            event.accept()
            return
        hit = self._hit_test_ui_btn(event.position())
        if hit != self._hover_btn:
            self._hover_btn = hit
            self.setCursor(Qt.PointingHandCursor if hit is not None else Qt.ArrowCursor)
            self.update()

    def mouseReleaseEvent(self, event) -> None:
        if event.button() == Qt.LeftButton and self._dragging:
            self._dragging = False
            pos = self.pos()
            self.settings.pos_x = pos.x()
            self.settings.pos_y = pos.y()
            self.settings.save()
            event.accept()

    def wheelEvent(self, event: QWheelEvent) -> None:
        if self.settings.locked:
            return
        delta = event.angleDelta().y()
        if delta != 0:
            step = 0.08 if delta > 0 else -0.08
            self._apply_scale(self.settings.scale + step, recenter=True)
            self.settings.save()
            event.accept()

    # ------------------------------------------------------------------
    # Context Menu, Custom Skin Import & System Tray
    # ------------------------------------------------------------------
    def delete_custom_skin(self, skin_id: str) -> bool:
        skin = self.skins.get(skin_id)
        if skin is None or skin.category != "custom":
            return False
        img_path = getattr(skin, "image_path", None)
        was_active = (self.current_skin.skin_id == skin_id)
        if img_path is not None:
            try:
                Path(img_path).unlink(missing_ok=True)
            except Exception:
                return False

        self.skins = load_all_skins()
        if was_active or self.settings.skin_id not in self.skins:
            fallback = "parrot" if "parrot" in self.skins else next(iter(self.skins.keys()))
            self.set_skin(fallback)
        else:
            self._rebuild_tray_menu()
            if self._settings_dialog is not None and self._settings_dialog.isVisible():
                self._settings_dialog.rebuild_skin_grid()
                self._settings_dialog.sync_from_pet()
        return True

    def _import_custom_skin(self) -> None:
        file_path, _ = QFileDialog.getOpenFileName(
            self,
            "匯入自訂角色圖片",
            "",
            "圖片檔案 (*.png *.jpg *.jpeg *.webp)",
        )
        if not file_path:
            return
        src = Path(file_path)
        CUSTOM_SKINS_DIR.mkdir(parents=True, exist_ok=True)
        dest = CUSTOM_SKINS_DIR / f"{src.stem}.png"

        try:
            from PIL import Image
            import numpy as np

            im = Image.open(src).convert("RGBA")
            # If user imports a JPG / opaque image with near-white background, auto-key border white nicely
            arr = np.array(im)
            if arr[:, :, 3].min() > 250:
                corner = arr[0, 0, :3].astype(np.int32)
                if corner.mean() > 235:  # white bg
                    dist = np.abs(arr[:, :, :3].astype(np.int32) - corner).max(axis=-1)
                    arr[dist < 22, 3] = 0
                    im = Image.fromarray(arr, mode="RGBA")
            bbox = im.getbbox()
            if bbox:
                im = im.crop(bbox)
            im.thumbnail((420, 420), Image.Resampling.LANCZOS)
            im.save(dest)
        except Exception:
            shutil.copy2(src, dest)

        self.skins = load_all_skins()
        self.set_skin(f"custom:{src.stem}")

    def _build_menu(self) -> QMenu:
        menu = QMenu(self)
        menu.setStyleSheet(
            "QMenu { background-color: #1F2430; color: #F0F4FA; border: 1px solid #3D475C; "
            "border-radius: 8px; padding: 5px; font-family: 'Microsoft JhengHei UI'; font-size: 9.5pt; }"
            "QMenu::item { padding: 6px 22px 6px 14px; border-radius: 5px; }"
            "QMenu::item:selected { background-color: #3B82C4; color: #FFFFFF; }"
            "QMenu::separator { height: 1px; background: #364055; margin: 4px 8px; }"
        )

        # Quick entry to full visual Settings Panel at very top!
        open_cfg_act = QAction("⚙ 開啟設定中心...", menu)
        open_cfg_act.triggered.connect(self.open_settings_dialog)
        menu.addAction(open_cfg_act)
        menu.addSeparator()

        # Skin switcher submenu
        skin_menu = menu.addMenu("切換外觀")
        skin_group = QActionGroup(skin_menu)
        skin_group.setExclusive(True)

        # Group order: anime -> animals -> custom
        order_cats = [("anime", "角色外觀"), ("animal", "可愛小動物"), ("custom", "自訂匯入")]
        first_group = True
        for cat_key, _cat_label in order_cats:
            items = [s for s in self.skins.values() if s.category == cat_key]
            if not items:
                continue
            if not first_group:
                skin_menu.addSeparator()
            first_group = False
            for skin in items:
                act = QAction(skin.display_name, skin_menu, checkable=True)
                act.setChecked(skin.skin_id == self.current_skin.skin_id)
                act.triggered.connect(lambda _checked=False, sid=skin.skin_id: self.set_skin(sid))
                skin_group.addAction(act)
                skin_menu.addAction(act)

        skin_menu.addSeparator()
        imp_act = QAction("＋ 匯入自訂圖片...", skin_menu)
        imp_act.triggered.connect(self._import_custom_skin)
        skin_menu.addAction(imp_act)

        # Scale submenu
        scale_menu = menu.addMenu(f"縮放大小（目前 {int(round(self.settings.scale * 100))}%）")
        for pct in (70, 85, 100, 120, 145):
            sc = pct / 100.0
            act = QAction(f"{pct}%", scale_menu, checkable=True)
            act.setChecked(abs(self.settings.scale - sc) < 0.04)
            act.triggered.connect(lambda _c=False, v=sc: (self._apply_scale(v, True), self.settings.save()))
            scale_menu.addAction(act)

        menu.addSeparator()

        # Toggles
        track_act = QAction("頭部與眼睛跟隨游標", menu, checkable=True)
        track_act.setChecked(self.settings.head_tracking)
        track_act.triggered.connect(self._toggle_head_tracking)
        menu.addAction(track_act)

        win_act = QAction("顯示復古狀態視窗", menu, checkable=True)
        win_act.setChecked(self.settings.show_status_window)
        win_act.triggered.connect(self._toggle_status_window)
        menu.addAction(win_act)

        lock_act = QAction("鎖定位置（防誤拖）", menu, checkable=True)
        lock_act.setChecked(self.settings.locked)
        lock_act.triggered.connect(self._toggle_locked)
        menu.addAction(lock_act)

        ct_act = QAction("點擊穿透模式", menu, checkable=True)
        ct_act.setChecked(self.settings.click_through)
        ct_act.triggered.connect(lambda checked: self.set_click_through(checked))
        menu.addAction(ct_act)

        if sys.platform == "win32":
            if self.is_admin:
                admin_act = QAction("✓ 已啟用管理員遊戲相容模式", menu)
                admin_act.setEnabled(False)
                menu.addAction(admin_act)
            else:
                admin_act = QAction("🛡 以系統管理員身分重啟（相容高權限遊戲）", menu)
                admin_act.triggered.connect(self.relaunch_as_admin)
                menu.addAction(admin_act)

        menu.addSeparator()

        # Stats info + reset
        stats_act = QAction(f"今日統計：{self.stats.keys:,} 鍵 / {self.stats.clicks:,} 點擊", menu)
        stats_act.setEnabled(False)
        menu.addAction(stats_act)

        reset_act = QAction("重置今日計數", menu)
        reset_act.triggered.connect(self._reset_today_stats)
        menu.addAction(reset_act)

        menu.addSeparator()

        toggle_vis = QAction("隱藏桌寵" if self.isVisible() else "顯示桌寵", menu)
        toggle_vis.triggered.connect(self._toggle_visibility)
        menu.addAction(toggle_vis)

        restart_act = QAction("↻ 重新啟動桌寵", menu)
        restart_act.triggered.connect(self.restart_app)
        menu.addAction(restart_act)

        quit_act = QAction("結束桌寵", menu)
        quit_act.triggered.connect(self.quit_app)
        menu.addAction(quit_act)

        return menu

    def _toggle_head_tracking(self, checked: bool) -> None:
        self.settings.head_tracking = checked
        self.settings.save()
        self._rebuild_tray_menu()

    def _toggle_status_window(self, checked: bool) -> None:
        self.settings.show_status_window = checked
        self.settings.save()
        self._rebuild_tray_menu()

    def _toggle_locked(self, checked: bool) -> None:
        self.settings.locked = checked
        self.settings.save()
        self._rebuild_tray_menu()

    def _reset_today_stats(self) -> None:
        self.stats.keys = 0
        self.stats.clicks = 0
        self.stats.save()
        self._recent_keys.clear()
        self._rebuild_tray_menu()

    def _toggle_visibility(self) -> None:
        if self.isVisible():
            self.hide()
        else:
            self.show()
            self.raise_()
        self._rebuild_tray_menu()

    def _render_tray_icon(self) -> QIcon:
        img = QImage(QSize(64, 64), QImage.Format_ARGB32_Premultiplied)
        img.fill(Qt.transparent)
        p = QPainter(img)
        p.setRenderHint(QPainter.Antialiasing, True)
        p.setRenderHint(QPainter.SmoothPixmapTransform, True)
        # Render centered zoomed head preview for tray icon
        p.translate(-68.0, -14.0)
        p.scale(0.34, 0.34)
        self.current_skin.draw_head(p, PetAnimState())
        p.end()
        return QIcon(QPixmap.fromImage(img))

    def _update_tray_icon(self) -> None:
        if self._tray is not None:
            self._tray.setIcon(self._render_tray_icon())
            suffix = " [管理員遊戲模式]" if self.is_admin else ""
            self._tray.setToolTip(f"桌面小夥伴 - {self.current_skin.display_name}{suffix}")

    def _rebuild_tray_menu(self) -> None:
        if self._tray is not None:
            self._tray.setContextMenu(self._build_menu())

    def _setup_tray(self) -> None:
        if not QSystemTrayIcon.isSystemTrayAvailable():
            return
        self._tray = QSystemTrayIcon(self._render_tray_icon(), self)
        suffix = " [管理員遊戲模式]" if self.is_admin else ""
        self._tray.setToolTip(f"桌面小夥伴 - {self.current_skin.display_name}{suffix}")
        self._tray.setContextMenu(self._build_menu())
        self._tray.activated.connect(self._on_tray_activated)
        self._tray.show()

    def _on_tray_activated(self, reason) -> None:
        if reason == QSystemTrayIcon.DoubleClick:
            if not self.isVisible():
                self.show()
            if self.settings.click_through:
                self.set_click_through(False)
            self.raise_()

    def restart_app(self) -> None:
        """Cleanly restart the desktop pet in-place (reloads skins/code; preserves Admin mode if elevated)."""
        self.stats.save()
        self.settings.save()
        self.monitor.stop()
        try:
            if IS_FROZEN:
                cmd = [str(Path(sys.executable).resolve())]
            else:
                py_exe = Path(sys.executable).resolve()
                pyw = py_exe.with_name("pythonw.exe")
                exe = str(pyw if pyw.exists() else py_exe)
                main_py = str((APP_DIR / "main.py").resolve())
                cmd = [exe, main_py]

            creationflags = 0
            if sys.platform == "win32":
                creationflags = (
                    getattr(subprocess, "DETACHED_PROCESS", 0x00000008)
                    | getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0x00000200)
                )
            subprocess.Popen(
                cmd,
                cwd=str(APP_DIR),
                creationflags=creationflags,
                close_fds=True,
            )
        except Exception:
            pass
        self.quit_app()

    def quit_app(self) -> None:
        self.stats.save()
        self.settings.save()
        self.monitor.stop()
        if self._settings_dialog is not None:
            self._settings_dialog.close()
        if self._tray is not None:
            self._tray.hide()
        QApplication.quit()

    def closeEvent(self, event) -> None:
        self.quit_app()
        event.accept()
