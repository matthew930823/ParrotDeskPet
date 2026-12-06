from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List, Tuple

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import (
    QBrush,
    QColor,
    QFont,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPen,
    QPolygonF,
)


@dataclass
class KeySpec:
    code: str
    u0: float  # normalized horizontal start [0..1] (0 = viewer-left, 1 = viewer-right)
    u1: float  # normalized horizontal end
    v0: float  # normalized depth start [0..1] (0 = TOP edge closest to pet, 1 = BOTTOM edge closest to viewer)
    v1: float  # normalized depth end
    accent: bool = False
    hand: str = "left"  # "left" (viewer-right arm) or "right" (viewer-left arm)


@dataclass
class DeskTheme:
    frame_dark: QColor = field(default_factory=lambda: QColor("#2B303A"))
    frame_mid: QColor = field(default_factory=lambda: QColor("#434A59"))
    outline: QColor = field(default_factory=lambda: QColor("#222630"))
    key_base: QColor = field(default_factory=lambda: QColor("#F8FAFD"))
    key_accent: QColor = field(default_factory=lambda: QColor("#AEDDF8"))
    key_pressed: QColor = field(default_factory=lambda: QColor("#53C0FF"))
    key_shadow: QColor = field(default_factory=lambda: QColor("#CBD6E3"))
    pad_top: QColor = field(default_factory=lambda: QColor("#4C5464"))
    pad_bottom: QColor = field(default_factory=lambda: QColor("#3A404D"))
    mouse_body: QColor = field(default_factory=lambda: QColor("#F7F9FC"))
    mouse_active: QColor = field(default_factory=lambda: QColor("#4BC3FF"))
    win_title_l: QColor = field(default_factory=lambda: QColor("#6BC2F5"))
    win_title_r: QColor = field(default_factory=lambda: QColor("#9DD9FA"))


class MirroredKeyboardLayout:
    """
    Physically accurate 180-degree Bongo-Cat perspective keyboard (character facing viewer across desk):
    - TOP row (v near 0, closest to pet's hands/chest): SPACEBAR / Ctrl / Alt / Bottom Numpad
    - MIDDLE rows: ZXCV -> ASDF -> QWERTY -> 12345
    - BOTTOM row (v near 1, farthest from pet, closest to viewer): ESC / F1-F12
    - Viewer-LEFT  = Character's RIGHT hand (Mousepad + Numpad + Arrows + Right keys)
    - Viewer-RIGHT = Character's LEFT hand  (Spacebar left / WASD / QWER / Shift / Tab / ESC)
    """

    def __init__(self) -> None:
        self.keys: List[KeySpec] = []
        self.key_lookup: Dict[str, KeySpec] = {}
        self._build_layout()

    def _build_layout(self) -> None:
        # Authentic, mathematically exact 16.00u standard 75% mechanical keyboard!
        # Every single row sums to EXACTLY 16.00 units -> zero squashed keys, crisp aligned columns,
        # aligned UP/DOWN arrows, and symmetric F-row groups.
        total_w = 16.0

        # Ordered from pet's nearest row (Row 0 = SPACEBAR at TOP) to farthest row (Row 5 = F-keys at BOTTOM)!
        rows_def: list[tuple[int, list[tuple[str, float, bool, str]]]] = [
            # Row 0 (TOP, right next to pet!): 1.25+1.25+1.25+6.25+1+1+1+1+1+1 = 16.00
            (0, [
                ("LCTRL", 1.25, True, "L"), ("WIN", 1.25, True, "L"), ("LALT", 1.25, True, "L"),
                ("SPACE", 6.25, False, "L"),
                ("RALT", 1.0, True, "R"), ("FN", 1.0, True, "R"), ("RCTRL", 1.0, True, "R"),
                ("LEFT", 1.0, True, "R"), ("DOWN", 1.0, True, "R"), ("RIGHT", 1.0, True, "R"),
            ]),
            # Row 1 (ZXCV + UP aligned with DOWN + END): 2.25 + 10*1.0 + 1.75 + 1.0 + 1.0 = 16.00
            (1, [
                ("LSHIFT", 2.25, True, "L"), ("Z", 1.0, False, "L"), ("X", 1.0, False, "L"), ("C", 1.0, False, "L"),
                ("V", 1.0, False, "L"), ("B", 1.0, False, "L"), ("N", 1.0, False, "R"), ("M", 1.0, False, "R"),
                (",", 1.0, False, "R"), (".", 1.0, False, "R"), ("/", 1.0, False, "R"),
                ("RSHIFT", 1.75, True, "R"), ("UP", 1.0, True, "R"), ("END", 1.0, True, "R"),
            ]),
            # Row 2 (ASDF + ENTER + PGDN): 1.75 + 11*1.0 + 2.25 + 1.0 = 16.00
            (2, [
                ("CAPS", 1.75, True, "L"), ("A", 1.0, False, "L"), ("S", 1.0, False, "L"), ("D", 1.0, False, "L"),
                ("F", 1.0, False, "L"), ("G", 1.0, False, "L"), ("H", 1.0, False, "R"), ("J", 1.0, False, "R"),
                ("K", 1.0, False, "R"), ("L", 1.0, False, "R"), (";", 1.0, False, "R"), ("'", 1.0, False, "R"),
                ("ENTER", 2.25, True, "R"), ("PGDN", 1.0, True, "R"),
            ]),
            # Row 3 (QWERTY + \ + PGUP): 1.5 + 12*1.0 + 1.5 + 1.0 = 16.00
            (3, [
                ("TAB", 1.5, True, "L"), ("Q", 1.0, False, "L"), ("W", 1.0, False, "L"), ("E", 1.0, False, "L"),
                ("R", 1.0, False, "L"), ("T", 1.0, False, "L"), ("Y", 1.0, False, "R"), ("U", 1.0, False, "R"),
                ("I", 1.0, False, "R"), ("O", 1.0, False, "R"), ("P", 1.0, False, "R"), ("[", 1.0, False, "R"),
                ("]", 1.0, False, "R"), ("\\", 1.5, True, "R"), ("PGUP", 1.0, True, "R"),
            ]),
            # Row 4 (Numbers + BACK + HOME): 1.0 + 12*1.0 + 2.0 + 1.0 = 16.00
            (4, [
                ("`", 1.0, True, "L"), ("1", 1.0, False, "L"), ("2", 1.0, False, "L"), ("3", 1.0, False, "L"),
                ("4", 1.0, False, "L"), ("5", 1.0, False, "L"), ("6", 1.0, False, "R"), ("7", 1.0, False, "R"),
                ("8", 1.0, False, "R"), ("9", 1.0, False, "R"), ("0", 1.0, False, "R"), ("-", 1.0, False, "R"),
                ("=", 1.0, False, "R"), ("BACK", 2.0, True, "R"), ("HOME", 1.0, True, "R"),
            ]),
            # Row 5 (BOTTOM: ESC + symmetric F1-F12 + DEL): 1.0+0.5+4+0.5+4+0.5+4+0.5+1.0 = 16.00
            (5, [
                ("ESC", 1.0, True, "L"), ("_g1", 0.5, False, "L"),
                ("F1", 1.0, False, "L"), ("F2", 1.0, False, "L"), ("F3", 1.0, False, "L"), ("F4", 1.0, False, "L"),
                ("_g2", 0.5, False, "L"),
                ("F5", 1.0, False, "L"), ("F6", 1.0, False, "R"), ("F7", 1.0, False, "R"), ("F8", 1.0, False, "R"),
                ("_g3", 0.5, False, "R"),
                ("F9", 1.0, False, "R"), ("F10", 1.0, False, "R"), ("F11", 1.0, False, "R"), ("F12", 1.0, False, "R"),
                ("_g4", 0.5, False, "R"),
                ("DEL", 1.0, True, "R"),
            ]),
        ]

        n_rows = 6
        row_gap_v = 0.030
        row_h = (1.0 - row_gap_v * (n_rows + 1)) / n_rows

        for r_idx, items in rows_def:
            v0 = row_gap_v + r_idx * (row_h + row_gap_v)
            v1 = v0 + row_h
            x = 0.0
            for code, w, accent, hand in items:
                x_next = x + w
                if not code.startswith("_"):
                    # Mirror horizontally: viewer-left = right-hand keys, viewer-right = WASD/left-hand keys
                    pad_u = 0.0055
                    u0 = 1.0 - (x_next / total_w) + pad_u
                    u1 = 1.0 - (x / total_w) - pad_u
                    spec = KeySpec(
                        code=code,
                        u0=max(0.0, u0),
                        u1=min(1.0, u1),
                        v0=v0,
                        v1=v1,
                        accent=accent,
                        hand="left" if hand == "L" else "right",
                    )
                    self.keys.append(spec)
                    self.key_lookup[code] = spec
                x = x_next

        # Alias numpad keys onto matching digits/operators so numpad presses still animate nicely
        for d in "0123456789":
            self.key_lookup[f"NP{d}"] = self.key_lookup[d]
        self.key_lookup["NP+"] = self.key_lookup["="]
        self.key_lookup["NP-"] = self.key_lookup["-"]
        self.key_lookup["NP*"] = self.key_lookup["8"]
        self.key_lookup["NP/"] = self.key_lookup["/"]
        self.key_lookup["NP."] = self.key_lookup["."]
        self.key_lookup["NPENT"] = self.key_lookup["ENTER"]
        self.key_lookup["INS"] = self.key_lookup["DEL"]
        self.key_lookup["RWIN"] = self.key_lookup["RALT"]

    def get_key(self, code: str) -> KeySpec:
        if code in self.key_lookup:
            return self.key_lookup[code]
        return self.key_lookup["SPACE"]


class DeskRenderer:
    """Renders the cozy desk edge, perspective mousepad + mouse, centered 75% keyboard, and Win95 status window."""

    def __init__(self) -> None:
        self.layout = MirroredKeyboardLayout()

        # Compact, cozy desk geometry (logical canvas: 520 x 355)
        self.desk_y = 224.0

        # Centered 75% keyboard trapezoid (directly in front of character's shoulders!)
        self.kb_tl = QPointF(214.0, 226.0)
        self.kb_tr = QPointF(378.0, 226.0)
        self.kb_br = QPointF(390.0, 290.0)
        self.kb_bl = QPointF(202.0, 290.0)

        # Mousepad trapezoid (snug right next to keyboard)
        self.pad_tl = QPointF(158.0, 227.0)
        self.pad_tr = QPointF(207.0, 227.0)
        self.pad_br = QPointF(195.0, 291.0)
        self.pad_bl = QPointF(145.0, 291.0)

    def kb_point(self, u: float, v: float) -> QPointF:
        """Bilinear interpolation inside the perspective keyboard interior."""
        in_u = 0.036 + u * 0.928
        in_v = 0.070 + v * 0.855
        top_x = self.kb_tl.x() + (self.kb_tr.x() - self.kb_tl.x()) * in_u
        top_y = self.kb_tl.y() + (self.kb_tr.y() - self.kb_tl.y()) * in_u
        bot_x = self.kb_bl.x() + (self.kb_br.x() - self.kb_bl.x()) * in_u
        bot_y = self.kb_bl.y() + (self.kb_br.y() - self.kb_bl.y()) * in_u
        return QPointF(top_x + (bot_x - top_x) * in_v, top_y + (bot_y - top_y) * in_v)

    def pad_point(self, u: float, v: float) -> QPointF:
        """Bilinear interpolation inside the perspective mousepad (180° facing viewer)."""
        in_u = 0.22 + (1.0 - u) * 0.56
        in_v = 0.24 + (1.0 - v) * 0.52
        top_x = self.pad_tl.x() + (self.pad_tr.x() - self.pad_tl.x()) * in_u
        top_y = self.pad_tl.y() + (self.pad_tr.y() - self.pad_tl.y()) * in_u
        bot_x = self.pad_bl.x() + (self.pad_br.x() - self.pad_bl.x()) * in_u
        bot_y = self.pad_bl.y() + (self.pad_br.y() - self.pad_bl.y()) * in_u
        return QPointF(top_x + (bot_x - top_x) * in_v, top_y + (bot_y - top_y) * in_v)

    def key_target_pos(self, key_code: str) -> Tuple[QPointF, str]:
        spec = self.layout.get_key(key_code)
        pt = self.kb_point((spec.u0 + spec.u1) * 0.5, (spec.v0 + spec.v1) * 0.5)
        return pt, spec.hand

    def draw_desk_edge(self, p: QPainter, theme: DeskTheme) -> None:
        pen = QPen(theme.outline, 2.8, Qt.SolidLine, Qt.RoundCap)
        p.setPen(pen)
        p.drawLine(QPointF(126.0, self.desk_y), QPointF(420.0, self.desk_y))

    def draw_mousepad_and_mouse(
        self,
        p: QPainter,
        theme: DeskTheme,
        mouse_u: float,
        mouse_v: float,
        left_down: bool,
        right_down: bool,
        scroll_glow: float,
    ) -> QPointF:
        """Draw mousepad and mouse; returns mouse grip center point for the character's arm."""
        shadow_poly = QPolygonF([
            QPointF(self.pad_tl.x() + 2, self.pad_tl.y() + 5),
            QPointF(self.pad_tr.x() + 2, self.pad_tr.y() + 5),
            QPointF(self.pad_br.x() + 2, self.pad_br.y() + 6),
            QPointF(self.pad_bl.x() + 2, self.pad_bl.y() + 6),
        ])
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(15, 22, 36, 65))
        p.drawPolygon(shadow_poly)

        pad_poly = QPolygonF([self.pad_tl, self.pad_tr, self.pad_br, self.pad_bl])
        grad = QLinearGradient(self.pad_tl, self.pad_bl)
        grad.setColorAt(0.0, theme.pad_top)
        grad.setColorAt(1.0, theme.pad_bottom)
        p.setBrush(QBrush(grad))
        p.setPen(QPen(theme.outline, 2.8, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
        p.drawPolygon(pad_poly)

        inset_poly = QPolygonF([
            QPointF(self.pad_tl.x() + 4, self.pad_tl.y() + 4),
            QPointF(self.pad_tr.x() - 4, self.pad_tr.y() + 4),
            QPointF(self.pad_br.x() - 4, self.pad_br.y() - 4),
            QPointF(self.pad_bl.x() + 4, self.pad_bl.y() - 4),
        ])
        p.setBrush(Qt.NoBrush)
        p.setPen(QPen(QColor(255, 255, 255, 28), 1.2))
        p.drawPolygon(inset_poly)

        mc = self.pad_point(mouse_u, mouse_v)

        p.save()
        p.translate(mc)
        p.rotate(9.0)

        # Mouse drop shadow
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(15, 20, 30, 82))
        p.drawEllipse(QPointF(1.5, 3.5), 11.8, 15.2)

        body_rect = QRectF(-11.5, -15.0, 23.0, 30.0)
        p.setBrush(theme.mouse_body)
        p.setPen(QPen(theme.outline, 2.4))
        p.drawRoundedRect(body_rect, 10.5, 12.0)

        clip_path = QPainterPath()
        clip_path.addRoundedRect(body_rect.adjusted(1.1, 1.1, -1.1, -1.1), 9.6, 11.0)
        p.save()
        p.setClipPath(clip_path)

        # Buttons at the BOTTOM half of the mouse (facing away from character, toward viewer!)
        if left_down:
            p.setPen(Qt.NoPen)
            p.setBrush(theme.mouse_active)
            p.drawRect(QRectF(-12.0, -1.5, 12.0, 17.0))
        if right_down:
            p.setPen(Qt.NoPen)
            p.setBrush(QColor("#FF99C8"))
            p.drawRect(QRectF(0.0, -1.5, 12.0, 17.0))

        p.setBrush(QColor(160, 180, 205, 45))
        p.setPen(Qt.NoPen)
        p.drawRect(QRectF(-12.0, -16.0, 24.0, 6.5))
        p.restore()

        p.setBrush(Qt.NoBrush)
        p.setPen(QPen(theme.outline, 2.4))
        p.drawRoundedRect(body_rect, 10.5, 12.0)
        p.setPen(QPen(theme.outline, 1.9))
        p.drawLine(QPointF(-10.5, -1.2), QPointF(10.5, -1.2))
        p.drawLine(QPointF(0.0, -1.2), QPointF(0.0, 14.0))

        wheel_color = theme.mouse_active if scroll_glow > 0.1 else QColor("#B9C5D6")
        p.setBrush(wheel_color)
        p.setPen(QPen(theme.outline, 1.7))
        p.drawRoundedRect(QRectF(-2.4, 1.5, 4.8, 7.6), 2.2, 2.2)

        p.restore()
        # Grip point sits cleanly on the upper palm-rest of the mouse so hand rests naturally over it
        return QPointF(mc.x() + 2.0, mc.y() - 5.0)

    def draw_keyboard(
        self,
        p: QPainter,
        theme: DeskTheme,
        key_glow: Dict[str, float],
    ) -> None:
        shadow_poly = QPolygonF([
            QPointF(self.kb_tl.x() + 2, self.kb_tl.y() + 5),
            QPointF(self.kb_tr.x() + 2, self.kb_tr.y() + 5),
            QPointF(self.kb_br.x() + 2, self.kb_br.y() + 8),
            QPointF(self.kb_bl.x() + 2, self.kb_bl.y() + 8),
        ])
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(15, 22, 36, 68))
        p.drawPolygon(shadow_poly)

        front_lip = QPolygonF([
            self.kb_bl,
            self.kb_br,
            QPointF(self.kb_br.x(), self.kb_br.y() + 4.8),
            QPointF(self.kb_bl.x(), self.kb_bl.y() + 4.8),
        ])
        p.setBrush(theme.frame_dark)
        p.setPen(QPen(theme.outline, 2.6, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
        p.drawPolygon(front_lip)

        kb_poly = QPolygonF([self.kb_tl, self.kb_tr, self.kb_br, self.kb_bl])
        grad = QLinearGradient(self.kb_tl, self.kb_bl)
        grad.setColorAt(0.0, theme.frame_mid)
        grad.setColorAt(1.0, theme.frame_dark)
        p.setBrush(QBrush(grad))
        p.setPen(QPen(theme.outline, 2.8, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
        p.drawPolygon(kb_poly)

        key_pen = QPen(theme.outline, 1.25, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin)
        for spec in self.layout.keys:
            glow = key_glow.get(spec.code, 0.0)
            press_dy = glow * 1.1  # subtle depress without overlapping adjacent rows!

            p0 = self.kb_point(spec.u0, spec.v0)
            p1 = self.kb_point(spec.u1, spec.v0)
            p2 = self.kb_point(spec.u1, spec.v1)
            p3 = self.kb_point(spec.u0, spec.v1)

            if press_dy > 0.05:
                off = QPointF(0.0, press_dy)
                p0, p1, p2, p3 = p0 + off, p1 + off, p2 + off, p3 + off

            poly = QPolygonF([p0, p1, p2, p3])
            base_c = theme.key_accent if spec.accent else theme.key_base
            if glow > 0.02:
                t = min(1.0, glow)
                r = int(base_c.red() + (theme.key_pressed.red() - base_c.red()) * t)
                g = int(base_c.green() + (theme.key_pressed.green() - base_c.green()) * t)
                b = int(base_c.blue() + (theme.key_pressed.blue() - base_c.blue()) * t)
                fill = QColor(r, g, b)
            else:
                fill = base_c

            p.setBrush(fill)
            p.setPen(key_pen)
            p.drawPolygon(poly)

    def status_settings_btn_rect(self) -> QRectF:
        """Logical rect of the clickable gear settings button in the Win95 status window title bar."""
        return QRectF(78.0 + 96.0 - 19.5, 134.0 + 2.5, 16.5, 14.5)

    def draw_status_window(
        self,
        p: QPainter,
        theme: DeskTheme,
        is_typing: bool,
        active_label: str,
        recent_keys: List[str],
        today_keys: int,
        left_down: bool,
        right_down: bool,
        key_bounce: float,
        gear_hovered: bool = False,
    ) -> None:
        """Draw the iconic retro Win95/98 mini floating status window with a clickable ⚙ Settings button."""
        rect = QRectF(78.0, 134.0, 96.0, 72.0)

        p.setPen(Qt.NoPen)
        p.setBrush(QColor(18, 26, 40, 58))
        p.drawRoundedRect(rect.translated(3.0, 4.0), 6.0, 6.0)

        p.setBrush(QColor("#ECEEF2"))
        p.setPen(QPen(theme.outline, 2.4))
        p.drawRoundedRect(rect, 5.0, 5.0)

        title_h = 18.0
        title_rect = QRectF(rect.x() + 1.2, rect.y() + 1.2, rect.width() - 2.4, title_h)
        t_path = QPainterPath()
        t_path.addRoundedRect(title_rect, 3.8, 3.8)
        t_path.addRect(QRectF(title_rect.x(), title_rect.y() + 8.0, title_rect.width(), title_h - 8.0))

        tgrad = QLinearGradient(title_rect.topLeft(), title_rect.topRight())
        tgrad.setColorAt(0.0, theme.win_title_l)
        tgrad.setColorAt(1.0, theme.win_title_r)
        p.setBrush(QBrush(tgrad))
        p.setPen(Qt.NoPen)
        p.drawPath(t_path)

        p.setPen(QPen(theme.outline, 1.8))
        p.drawLine(
            QPointF(rect.x(), rect.y() + title_h + 1.0),
            QPointF(rect.right(), rect.y() + title_h + 1.0),
        )

        title_font = QFont("Microsoft JhengHei UI", 8, QFont.Bold)
        p.setFont(title_font)
        p.setPen(QColor("#1A2636"))
        mode_text = "打字中" if is_typing else "操作中"
        p.drawText(
            QRectF(rect.x() + 6.0, rect.y() + 1.5, rect.width() - 28.0, title_h),
            Qt.AlignVCenter | Qt.AlignLeft,
            mode_text,
        )

        # Clickable retro Settings Gear Button on title bar right!
        btn_r = self.status_settings_btn_rect()
        p.setBrush(QColor("#FFFFFF") if gear_hovered else QColor("#E4F1FC"))
        p.setPen(QPen(theme.outline, 1.3))
        p.drawRoundedRect(btn_r, 3.0, 3.0)
        gear_font = QFont("Segoe UI Symbol", 8, QFont.Bold)
        p.setFont(gear_font)
        p.setPen(QColor("#1B4D7E") if gear_hovered else QColor("#273549"))
        p.drawText(btn_r.adjusted(0.0, -0.5, 0.0, 0.0), Qt.AlignCenter, "⚙")

        cap_cx = rect.center().x()
        cap_cy = rect.y() + 40.0 + key_bounce * 2.0
        show_mouse_icon = (not is_typing) and (left_down or right_down)

        if show_mouse_icon:
            m_rect = QRectF(cap_cx - 12.0, cap_cy - 14.0, 24.0, 28.0)
            p.setBrush(QColor("#FFFFFF"))
            p.setPen(QPen(theme.outline, 2.0))
            p.drawRoundedRect(m_rect, 10.0, 10.0)
            if left_down:
                p.setBrush(theme.mouse_active)
                p.setPen(Qt.NoPen)
                p.drawRoundedRect(QRectF(cap_cx - 10.5, cap_cy - 12.5, 10.5, 12.0), 4.0, 4.0)
            if right_down:
                p.setBrush(QColor("#FF99C8"))
                p.setPen(Qt.NoPen)
                p.drawRoundedRect(QRectF(cap_cx, cap_cy - 12.5, 10.5, 12.0), 4.0, 4.0)
            p.setBrush(Qt.NoBrush)
            p.setPen(QPen(theme.outline, 1.8))
            p.drawRoundedRect(m_rect, 10.0, 10.0)
            p.drawLine(QPointF(cap_cx - 11.0, cap_cy - 0.5), QPointF(cap_cx + 11.0, cap_cy - 0.5))
            p.drawLine(QPointF(cap_cx, cap_cy - 13.0), QPointF(cap_cx, cap_cy - 0.5))
        else:
            label = active_label or "READY"
            w = 34.0 if len(label) <= 2 else (56.0 if len(label) <= 4 else 68.0)
            h = 26.0
            cap_rect = QRectF(cap_cx - w / 2.0, cap_cy - h / 2.0, w, h)

            p.setBrush(QColor("#C2CBD6"))
            p.setPen(QPen(theme.outline, 1.9))
            p.drawRoundedRect(cap_rect.translated(0.0, 2.6 - key_bounce * 1.4), 5.0, 5.0)

            top_color = QColor("#E4F5FF") if key_bounce > 0.25 else QColor("#FFFFFF")
            p.setBrush(top_color)
            p.setPen(QPen(theme.outline, 1.9))
            p.drawRoundedRect(cap_rect, 5.0, 5.0)

            font_sz = 11 if len(label) <= 2 else (9 if len(label) <= 4 else 8)
            cap_font = QFont("Segoe UI", font_sz, QFont.Bold)
            p.setFont(cap_font)
            p.setPen(QColor("#1E2430"))
            p.drawText(cap_rect, Qt.AlignCenter, label)

        bot_rect = QRectF(rect.x() + 4.0, rect.bottom() - 15.5, rect.width() - 8.0, 13.5)
        bot_font = QFont("Microsoft JhengHei UI", 7, QFont.DemiBold)
        p.setFont(bot_font)
        p.setPen(QColor("#4F5B6B"))

        if is_typing and recent_keys:
            ticker = " · ".join(k[:4] for k in recent_keys[-5:])
            p.drawText(bot_rect, Qt.AlignCenter, ticker)
        else:
            p.drawText(bot_rect, Qt.AlignCenter, f"今日 {today_keys:,} 鍵")
