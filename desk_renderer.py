from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import (
    QBrush,
    QColor,
    QFont,
    QImage,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPen,
    QPolygonF,
    QRadialGradient,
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
    style: str = "default"  # "default" | "sunblade" | "parrot" | "tabby" | "shiba" | "chick" | "white_cat" | "capybara" | "streamer_rabbit"
    frame_dark: QColor = field(default_factory=lambda: QColor("#2B303A"))
    frame_mid: QColor = field(default_factory=lambda: QColor("#434A59"))
    frame_trim: QColor = field(default_factory=lambda: QColor("#8CC4F0"))
    plate_color: QColor = field(default_factory=lambda: QColor("#1E232D"))
    outline: QColor = field(default_factory=lambda: QColor("#222630"))
    key_base: QColor = field(default_factory=lambda: QColor("#F8FAFD"))
    key_accent: QColor = field(default_factory=lambda: QColor("#AEDDF8"))
    key_special: QColor = field(default_factory=lambda: QColor("#6BB8F2"))
    key_space: Optional[QColor] = None
    key_pressed: QColor = field(default_factory=lambda: QColor("#53C0FF"))
    spacebar_art: Optional[QImage] = None
    key_shadow: QColor = field(default_factory=lambda: QColor("#CBD6E3"))
    led_color: QColor = field(default_factory=lambda: QColor("#58C4FF"))
    led_color_2: Optional[QColor] = None
    knob_color: QColor = field(default_factory=lambda: QColor("#D6DEE8"))
    knob_accent: QColor = field(default_factory=lambda: QColor("#6BC2F5"))
    cable_color: QColor = field(default_factory=lambda: QColor("#5CAEE8"))
    cable_accent: QColor = field(default_factory=lambda: QColor("#DCE5F0"))
    pad_top: QColor = field(default_factory=lambda: QColor("#454E60"))
    pad_bottom: QColor = field(default_factory=lambda: QColor("#333A48"))
    pad_stitch: QColor = field(default_factory=lambda: QColor("#8EA7C8"))
    pad_motif: QColor = field(default_factory=lambda: QColor("#9CD2FA"))
    mouse_body: QColor = field(default_factory=lambda: QColor("#F7F9FC"))
    mouse_trim: QColor = field(default_factory=lambda: QColor("#B7D8F2"))
    mouse_active: QColor = field(default_factory=lambda: QColor("#4BC3FF"))
    mouse_right_active: QColor = field(default_factory=lambda: QColor("#FF99C8"))
    win_style: str = "classic"  # "classic" | "live_rabbit"
    win_title_l: QColor = field(default_factory=lambda: QColor("#6BC2F5"))
    win_title_r: QColor = field(default_factory=lambda: QColor("#9DD9FA"))
    desk_buddy: str = ""  # "" | "white_rabbit" | "mushroom_rabbits"


WASD_CODES = frozenset({"W", "A", "S", "D"})
HERO_KEY_CODES = frozenset({"ESC", "ENTER"})


def _blend_color(c1: QColor, c2: QColor, t: float) -> QColor:
    t = max(0.0, min(1.0, t))
    return QColor(
        int(c1.red() + (c2.red() - c1.red()) * t),
        int(c1.green() + (c2.green() - c1.green()) * t),
        int(c1.blue() + (c2.blue() - c1.blue()) * t),
        int(c1.alpha() + (c2.alpha() - c1.alpha()) * t),
    )


def _draw_four_star(p: QPainter, cx: float, cy: float, rx: float, ry: float, color: QColor) -> None:
    path = QPainterPath()
    for i in range(8):
        ang = i * math.pi / 4.0
        sc = 1.0 if i % 2 == 0 else 0.28
        pt = QPointF(cx + math.cos(ang) * rx * sc, cy + math.sin(ang) * ry * sc)
        if i == 0:
            path.moveTo(pt)
        else:
            path.lineTo(pt)
    path.closeSubpath()
    p.setPen(Qt.NoPen)
    p.setBrush(color)
    p.drawPath(path)


def _draw_mini_paw(p: QPainter, cx: float, cy: float, s: float, color: QColor) -> None:
    p.setPen(Qt.NoPen)
    p.setBrush(color)
    p.drawEllipse(QPointF(cx, cy + s * 0.28), s * 0.56, s * 0.42)
    for ox, oy in ((-0.56, -0.26), (0.0, -0.44), (0.56, -0.26)):
        p.drawEllipse(QPointF(cx + ox * s, cy + oy * s), s * 0.23, s * 0.24)


def _draw_bird_claw_mark(p: QPainter, cx: float, cy: float, s: float, color: QColor) -> None:
    """Draw a 3-toed bird footprint upright in local coordinates (toes spread upward)."""
    p.setPen(QPen(color, max(1.0, s * 0.28), Qt.SolidLine, Qt.RoundCap))
    for deg in (-35.0, 0.0, 35.0):
        rad = math.radians(-90.0 + deg)
        p.drawLine(
            QPointF(cx, cy + s * 0.35),
            QPointF(cx + math.cos(rad) * s * 0.85, cy + s * 0.35 + math.sin(rad) * s * 0.85),
        )


def _draw_mini_fish(p: QPainter, cx: float, cy: float, s: float, color: QColor) -> None:
    p.setPen(Qt.NoPen)
    p.setBrush(color)
    p.drawEllipse(QPointF(cx - s * 0.15, cy), s * 0.72, s * 0.36)
    tail = QPolygonF([
        QPointF(cx + s * 0.42, cy),
        QPointF(cx + s * 0.95, cy - s * 0.40),
        QPointF(cx + s * 0.95, cy + s * 0.40),
    ])
    p.drawPolygon(tail)


def _draw_mini_bone(p: QPainter, cx: float, cy: float, s: float, color: QColor) -> None:
    p.setPen(QPen(color, max(1.1, s * 0.42), Qt.SolidLine, Qt.RoundCap))
    p.drawLine(QPointF(cx - s * 0.75, cy), QPointF(cx + s * 0.75, cy))
    p.setPen(Qt.NoPen)
    p.setBrush(color)
    for sx in (-0.82, 0.82):
        for sy in (-0.26, 0.26):
            p.drawEllipse(QPointF(cx + sx * s, cy + sy * s), s * 0.24, s * 0.24)


def _draw_mini_tangerine(p: QPainter, cx: float, cy: float, s: float) -> None:
    p.setPen(Qt.NoPen)
    p.setBrush(QColor("#FF8C24"))
    p.drawEllipse(QPointF(cx, cy + s * 0.12), s * 0.72, s * 0.56)
    p.setBrush(QColor("#FFB85C"))
    p.drawEllipse(QPointF(cx - s * 0.22, cy - s * 0.05), s * 0.22, s * 0.14)
    p.setBrush(QColor("#52B249"))
    leaf = QPolygonF([
        QPointF(cx, cy - s * 0.40),
        QPointF(cx + s * 0.52, cy - s * 0.76),
        QPointF(cx + s * 0.34, cy - s * 0.28),
    ])
    p.drawPolygon(leaf)


def draw_pixel_heart(p: QPainter, cx: float, cy: float, px: float, color: QColor) -> None:
    """Draw a crisp 7x6 Y2K 8-bit pixel heart centered at (cx, cy)."""
    rows = (
        ".##.##.",
        "#######",
        "#######",
        ".#####.",
        "..###..",
        "...#...",
    )
    p.save()
    p.setPen(Qt.NoPen)
    p.setBrush(color)
    ox = cx - 3.5 * px
    oy = cy - 3.0 * px
    for r, line in enumerate(rows):
        for c, ch in enumerate(line):
            if ch == "#":
                p.drawRect(QRectF(ox + c * px, oy + r * px, px + 0.15, px + 0.15))
    p.restore()


def _draw_mini_rabbit(p: QPainter, cx: float, cy: float, s: float, color: QColor) -> None:
    """Draw a sleek minimalist rabbit head with twin upright ears."""
    p.setPen(Qt.NoPen)
    p.setBrush(color)
    p.drawEllipse(QPointF(cx, cy + s * 0.28), s * 0.68, s * 0.50)
    p.save()
    p.translate(cx - s * 0.30, cy - s * 0.36)
    p.rotate(-14.0)
    p.drawEllipse(QPointF(0.0, 0.0), s * 0.22, s * 0.52)
    p.restore()
    p.save()
    p.translate(cx + s * 0.30, cy - s * 0.36)
    p.rotate(14.0)
    p.drawEllipse(QPointF(0.0, 0.0), s * 0.22, s * 0.52)
    p.restore()


def _draw_poker_spade(p: QPainter, cx: float, cy: float, s: float, color: QColor) -> None:
    p.setPen(Qt.NoPen)
    p.setBrush(color)
    path = QPainterPath()
    path.moveTo(cx, cy - s * 0.85)
    path.cubicTo(cx + s * 0.95, cy - s * 0.05, cx + s * 0.85, cy + s * 0.58, cx, cy + s * 0.28)
    path.cubicTo(cx - s * 0.85, cy + s * 0.58, cx - s * 0.95, cy - s * 0.05, cx, cy - s * 0.85)
    p.drawPath(path)
    stem = QPolygonF([
        QPointF(cx, cy + s * 0.18),
        QPointF(cx + s * 0.34, cy + s * 0.82),
        QPointF(cx - s * 0.34, cy + s * 0.82),
    ])
    p.drawPolygon(stem)


class MirroredKeyboardLayout:
    """
    Physically accurate 180-degree Bongo-Cat perspective keyboard (character facing viewer across desk):
    - TOP row (v near 0, closest to pet's hands/chest): SPACEBAR / Ctrl / Alt / Arrows
    - MIDDLE rows: ZXCV -> ASDF -> QWERTY -> 12345
    - BOTTOM row (v near 1, farthest from pet, closest to viewer): ESC / F1-F12 / Rotary Knob (DEL)
    - Viewer-LEFT  = Character's RIGHT hand (Mousepad + Arrows + Right keys)
    - Viewer-RIGHT = Character's LEFT hand  (Spacebar left / WASD / QWER / Shift / Tab / ESC)
    """

    def __init__(self) -> None:
        self.keys: List[KeySpec] = []
        self.key_lookup: Dict[str, KeySpec] = {}
        self.neighbors: Dict[str, List[str]] = {}
        self._build_layout()
        self._build_neighbors()

    def _build_layout(self) -> None:
        total_w = 16.0

        rows_def: list[tuple[int, list[tuple[str, float, bool, str]]]] = [
            # Row 0 (TOP, right next to pet!): 1.25+1.25+1.25+6.25+1+1+1+1+1+1 = 16.00
            (0, [
                ("LCTRL", 1.25, True, "L"), ("WIN", 1.25, True, "L"), ("LALT", 1.25, True, "L"),
                ("SPACE", 6.25, False, "L"),
                ("RALT", 1.0, True, "R"), ("FN", 1.0, True, "R"), ("RCTRL", 1.0, True, "R"),
                ("LEFT", 1.0, True, "R"), ("DOWN", 1.0, True, "R"), ("RIGHT", 1.0, True, "R"),
            ]),
            # Row 1 (ZXCV + UP aligned with DOWN + END)
            (1, [
                ("LSHIFT", 2.25, True, "L"), ("Z", 1.0, False, "L"), ("X", 1.0, False, "L"), ("C", 1.0, False, "L"),
                ("V", 1.0, False, "L"), ("B", 1.0, False, "L"), ("N", 1.0, False, "R"), ("M", 1.0, False, "R"),
                (",", 1.0, False, "R"), (".", 1.0, False, "R"), ("/", 1.0, False, "R"),
                ("RSHIFT", 1.75, True, "R"), ("UP", 1.0, True, "R"), ("END", 1.0, True, "R"),
            ]),
            # Row 2 (ASDF + ENTER + PGDN)
            (2, [
                ("CAPS", 1.75, True, "L"), ("A", 1.0, False, "L"), ("S", 1.0, False, "L"), ("D", 1.0, False, "L"),
                ("F", 1.0, False, "L"), ("G", 1.0, False, "L"), ("H", 1.0, False, "R"), ("J", 1.0, False, "R"),
                ("K", 1.0, False, "R"), ("L", 1.0, False, "R"), (";", 1.0, False, "R"), ("'", 1.0, False, "R"),
                ("ENTER", 2.25, True, "R"), ("PGDN", 1.0, True, "R"),
            ]),
            # Row 3 (QWERTY + \ + PGUP)
            (3, [
                ("TAB", 1.5, True, "L"), ("Q", 1.0, False, "L"), ("W", 1.0, False, "L"), ("E", 1.0, False, "L"),
                ("R", 1.0, False, "L"), ("T", 1.0, False, "L"), ("Y", 1.0, False, "R"), ("U", 1.0, False, "R"),
                ("I", 1.0, False, "R"), ("O", 1.0, False, "R"), ("P", 1.0, False, "R"), ("[", 1.0, False, "R"),
                ("]", 1.0, False, "R"), ("\\", 1.5, True, "R"), ("PGUP", 1.0, True, "R"),
            ]),
            # Row 4 (Numbers + BACK + HOME)
            (4, [
                ("`", 1.0, True, "L"), ("1", 1.0, False, "L"), ("2", 1.0, False, "L"), ("3", 1.0, False, "L"),
                ("4", 1.0, False, "L"), ("5", 1.0, False, "L"), ("6", 1.0, False, "R"), ("7", 1.0, False, "R"),
                ("8", 1.0, False, "R"), ("9", 1.0, False, "R"), ("0", 1.0, False, "R"), ("-", 1.0, False, "R"),
                ("=", 1.0, False, "R"), ("BACK", 2.0, True, "R"), ("HOME", 1.0, True, "R"),
            ]),
            # Row 5 (BOTTOM: ESC + symmetric F1-F12 + DEL/Rotary Knob)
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
        row_gap_v = 0.032
        row_h = (1.0 - row_gap_v * (n_rows + 1)) / n_rows

        for r_idx, items in rows_def:
            v0 = row_gap_v + r_idx * (row_h + row_gap_v)
            v1 = v0 + row_h
            x = 0.0
            for code, w, accent, hand in items:
                x_next = x + w
                if not code.startswith("_"):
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

    def _build_neighbors(self) -> None:
        """Precompute adjacent keys for smooth mechanical RGB light-ripple propagation."""
        centers = {k.code: ((k.u0 + k.u1) * 0.5, (k.v0 + k.v1) * 0.5) for k in self.keys}
        for k in self.keys:
            cu, cv = centers[k.code]
            adj: List[Tuple[float, str]] = []
            for other in self.keys:
                if other.code == k.code:
                    continue
                ou, ov = centers[other.code]
                d = math.hypot((ou - cu) * 1.15, (ov - cv) * 0.55)
                if d < 0.115:
                    adj.append((d, other.code))
            adj.sort()
            self.neighbors[k.code] = [code for _, code in adj[:4]]

    def get_key(self, code: str) -> KeySpec:
        if code in self.key_lookup:
            return self.key_lookup[code]
        return self.key_lookup["SPACE"]


class DeskRenderer:
    """Renders the boutique 75% custom mechanical keyboard, coiled aviator cable, stitched deskmat, mouse, and status window."""

    def __init__(self) -> None:
        self.layout = MirroredKeyboardLayout()

        # Compact, cozy desk geometry (logical canvas: 520 x 304, visual bottom = 295.0)
        self.desk_y = 224.0

        # Centered 75% keyboard trapezoid (directly in front of character's shoulders!)
        self.kb_tl = QPointF(214.0, 226.0)
        self.kb_tr = QPointF(378.0, 226.0)
        self.kb_br = QPointF(390.0, 290.0)
        self.kb_bl = QPointF(202.0, 290.0)

        # Mousepad / deskmat trapezoid (snug right next to keyboard)
        self.pad_tl = QPointF(158.0, 227.0)
        self.pad_tr = QPointF(207.0, 227.0)
        self.pad_br = QPointF(195.0, 291.0)
        self.pad_bl = QPointF(145.0, 291.0)

    def kb_point(self, u: float, v: float) -> QPointF:
        """Bilinear interpolation inside the perspective keyboard interior."""
        in_u = 0.036 + u * 0.928
        in_v = 0.072 + v * 0.852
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
        right_x = 456.0 if theme.desk_buddy == "mushroom_rabbits" else 424.0
        # Subtle warm/cool desk surface horizon line + faint under-glow accent
        p.setPen(QPen(QColor(theme.frame_trim.red(), theme.frame_trim.green(), theme.frame_trim.blue(), 65), 4.0, Qt.SolidLine, Qt.RoundCap))
        p.drawLine(QPointF(132.0, self.desk_y + 1.2), QPointF(right_x - 4.0, self.desk_y + 1.2))
        p.setPen(QPen(theme.outline, 2.6, Qt.SolidLine, Qt.RoundCap))
        p.drawLine(QPointF(126.0, self.desk_y), QPointF(right_x, self.desk_y))

    def _draw_pad_watermark(self, p: QPainter, theme: DeskTheme) -> None:
        """Draw a subtle character-themed emblem printed on the deskmat (180° facing character)."""
        cx, cy = self.pad_tl.x() + 14.0, self.pad_tl.y() + 13.5
        c = QColor(theme.pad_motif.red(), theme.pad_motif.green(), theme.pad_motif.blue(), 95)
        style = theme.style

        p.save()
        p.translate(cx, cy)
        p.rotate(180.0)
        p.translate(-cx, -cy)
        if style == "sunblade":
            _draw_four_star(p, cx, cy, 7.2, 6.2, c)
            p.setPen(QPen(c, 1.0))
            p.setBrush(Qt.NoBrush)
            p.drawEllipse(QPointF(cx, cy), 4.4, 3.8)
        elif style == "parrot":
            _draw_bird_claw_mark(p, cx, cy, 6.2, QColor(255, 192, 206, 120))
            p.setPen(QPen(c, 1.2, Qt.SolidLine, Qt.RoundCap))
            p.drawArc(QRectF(cx - 8.5, cy - 6.0, 8.0, 5.0), 20 * 16, 120 * 16)
        elif style == "tabby":
            _draw_mini_fish(p, cx + 1.0, cy, 5.5, c)
        elif style == "shiba":
            _draw_mini_bone(p, cx + 1.0, cy, 5.0, c)
        elif style == "chick":
            _draw_four_star(p, cx, cy, 5.5, 5.5, c)
        elif style == "white_cat":
            _draw_mini_paw(p, cx, cy, 5.4, c)
        elif style == "capybara":
            p.setOpacity(0.55)
            _draw_mini_tangerine(p, cx, cy, 5.5)
        elif style == "streamer_rabbit":
            _draw_mini_rabbit(p, cx - 0.5, cy, 6.2, c)
            draw_pixel_heart(p, cx + 6.5, cy + 4.0, 0.85, QColor(255, 76, 148, 130))
        else:
            _draw_four_star(p, cx, cy, 5.0, 4.5, c)
        p.restore()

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
        """Draw stitched character deskmat and sleek two-tone custom mouse."""
        shadow_poly = QPolygonF([
            QPointF(self.pad_tl.x() + 2, self.pad_tl.y() + 5),
            QPointF(self.pad_tr.x() + 2, self.pad_tr.y() + 5),
            QPointF(self.pad_br.x() + 2, self.pad_br.y() + 6),
            QPointF(self.pad_bl.x() + 2, self.pad_bl.y() + 6),
        ])
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(15, 22, 36, 68))
        p.drawPolygon(shadow_poly)

        # Deskmat thickness lip (bottom edge)
        pad_lip = QPolygonF([
            self.pad_bl,
            self.pad_br,
            QPointF(self.pad_br.x(), self.pad_br.y() + 2.6),
            QPointF(self.pad_bl.x(), self.pad_bl.y() + 2.6),
        ])
        p.setBrush(theme.pad_bottom.darker(135))
        p.setPen(QPen(theme.outline, 2.2, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
        p.drawPolygon(pad_lip)

        # Main deskmat body
        pad_poly = QPolygonF([self.pad_tl, self.pad_tr, self.pad_br, self.pad_bl])
        grad = QLinearGradient(self.pad_tl, self.pad_br)
        grad.setColorAt(0.0, theme.pad_top)
        grad.setColorAt(0.55, _blend_color(theme.pad_top, theme.pad_bottom, 0.55))
        grad.setColorAt(1.0, theme.pad_bottom)
        p.setBrush(QBrush(grad))
        p.setPen(QPen(theme.outline, 2.6, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
        p.drawPolygon(pad_poly)

        # Subtle diagonal surface sheen & themed motif watermark clipped cleanly inside deskmat
        pad_clip = QPainterPath()
        pad_clip.addPolygon(pad_poly)
        p.save()
        p.setClipPath(pad_clip)
        sheen = QLinearGradient(self.pad_tl, QPointF(self.pad_br.x(), self.pad_tl.y() + 42.0))
        sheen.setColorAt(0.0, QColor(255, 255, 255, 26))
        sheen.setColorAt(0.5, QColor(255, 255, 255, 0))
        sheen.setColorAt(1.0, QColor(0, 0, 0, 22))
        p.setPen(Qt.NoPen)
        p.setBrush(QBrush(sheen))
        p.drawPolygon(pad_poly)
        self._draw_pad_watermark(p, theme)
        p.restore()

        # Boutique stitched deskmat border
        inset_poly = QPolygonF([
            QPointF(self.pad_tl.x() + 3.8, self.pad_tl.y() + 3.6),
            QPointF(self.pad_tr.x() - 3.8, self.pad_tr.y() + 3.6),
            QPointF(self.pad_br.x() - 3.8, self.pad_br.y() - 3.6),
            QPointF(self.pad_bl.x() + 3.8, self.pad_bl.y() - 3.6),
        ])
        stitch_pen = QPen(
            QColor(theme.pad_stitch.red(), theme.pad_stitch.green(), theme.pad_stitch.blue(), 135),
            1.15,
            Qt.DashLine,
            Qt.RoundCap,
            Qt.RoundJoin,
        )
        stitch_pen.setDashPattern([3.2, 2.6])
        p.setBrush(Qt.NoBrush)
        p.setPen(stitch_pen)
        p.drawPolygon(inset_poly)

        # ---- Sleek Two-Tone Custom Gaming/Boutique Mouse ----
        mc = self.pad_point(mouse_u, mouse_v)

        p.save()
        p.translate(mc)
        p.rotate(9.0)

        # Mouse drop shadow + soft click glow
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(15, 20, 30, 86))
        p.drawEllipse(QPointF(1.6, 3.8), 12.0, 15.4)
        if left_down or right_down or scroll_glow > 0.15:
            gc = theme.mouse_active if (left_down or scroll_glow > 0.15) else theme.mouse_right_active
            g_rad = QRadialGradient(QPointF(0.0, 4.0), 18.0)
            g_rad.setColorAt(0.0, QColor(gc.red(), gc.green(), gc.blue(), 85))
            g_rad.setColorAt(1.0, QColor(gc.red(), gc.green(), gc.blue(), 0))
            p.setBrush(QBrush(g_rad))
            p.drawEllipse(QPointF(0.0, 4.0), 17.5, 18.0)

        body_rect = QRectF(-11.5, -15.0, 23.0, 30.0)
        body_grad = QLinearGradient(QPointF(-11.0, -15.0), QPointF(11.0, 15.0))
        body_grad.setColorAt(0.0, theme.mouse_body.lighter(104))
        body_grad.setColorAt(1.0, theme.mouse_body.darker(106))
        p.setBrush(QBrush(body_grad))
        p.setPen(QPen(theme.outline, 2.3))
        p.drawRoundedRect(body_rect, 10.5, 12.0)

        clip_path = QPainterPath()
        clip_path.addRoundedRect(body_rect.adjusted(1.1, 1.1, -1.1, -1.1), 9.6, 11.0)
        p.save()
        p.setClipPath(clip_path)

        # Two-tone palm accent band at upper/back palm shell (character color signature!)
        p.setPen(Qt.NoPen)
        p.setBrush(theme.mouse_trim)
        p.drawEllipse(QPointF(0.0, -13.5), 14.0, 8.8)
        # Subtle curved glossy top specular arc
        p.setBrush(QColor(255, 255, 255, 95))
        p.drawEllipse(QPointF(-3.2, -9.5), 6.2, 3.0)

        # Buttons at the BOTTOM half of the mouse (facing away from character, toward viewer!)
        if left_down:
            p.setBrush(theme.mouse_active)
            p.drawRect(QRectF(-12.0, -1.5, 12.0, 17.0))
        if right_down:
            p.setBrush(theme.mouse_right_active)
            p.drawRect(QRectF(0.0, -1.5, 12.0, 17.0))

        # Tiny themed heel LED strip near back of mouse
        p.setPen(QPen(QColor(theme.led_color.red(), theme.led_color.green(), theme.led_color.blue(), 195), 1.6, Qt.SolidLine, Qt.RoundCap))
        p.drawArc(QRectF(-7.5, -13.8, 15.0, 7.0), 25 * 16, 130 * 16)
        p.restore()

        # Crisp mouse shell outline & split button seams
        p.setBrush(Qt.NoBrush)
        p.setPen(QPen(theme.outline, 2.3))
        p.drawRoundedRect(body_rect, 10.5, 12.0)
        p.setPen(QPen(theme.outline, 1.7))
        p.drawLine(QPointF(-10.5, -1.2), QPointF(10.5, -1.2))
        p.drawLine(QPointF(0.0, -1.2), QPointF(0.0, 14.0))

        # Ribbed glowing scroll wheel
        wheel_color = theme.mouse_active if scroll_glow > 0.1 else _blend_color(theme.mouse_trim, QColor("#A6B4C8"), 0.5)
        p.setBrush(wheel_color)
        p.setPen(QPen(theme.outline, 1.5))
        p.drawRoundedRect(QRectF(-2.3, 1.4, 4.6, 7.6), 2.1, 2.1)
        p.setPen(QPen(QColor(255, 255, 255, 135), 0.9))
        for wy in (3.2, 5.2, 7.2):
            p.drawLine(QPointF(-1.1, wy), QPointF(1.1, wy))

        # Tiny DPI LED dot behind wheel
        p.setPen(Qt.NoPen)
        p.setBrush(theme.led_color)
        p.drawEllipse(QPointF(0.0, -4.4), 1.25, 1.25)

        p.restore()
        return QPointF(mc.x() + 2.0, mc.y() - 5.0)

    def _draw_coiled_cable(self, p: QPainter, theme: DeskTheme) -> None:
        """Draw a boutique braided coiled aviator cable exiting cleanly from the back-right of the keyboard."""
        p.save()
        # 1. USB-C metallic connector emerging from back-right edge of keyboard (x~356, y~225)
        p.setPen(QPen(theme.outline, 1.8))
        p.setBrush(theme.cable_accent)
        p.drawRoundedRect(QRectF(352.0, 221.0, 8.5, 5.5), 1.8, 1.8)

        # Short lead wire curving right from USB-C into coils
        lead = QPainterPath()
        lead.moveTo(359.0, 222.5)
        lead.cubicTo(364.0, 217.5, 369.0, 219.5, 372.0, 224.0)
        p.setBrush(Qt.NoBrush)
        p.setPen(QPen(theme.outline, 4.4, Qt.SolidLine, Qt.RoundCap))
        p.drawPath(lead)
        p.setPen(QPen(theme.cable_color, 2.3, Qt.SolidLine, Qt.RoundCap))
        p.drawPath(lead)

        # 2. Trailing host wire exiting right past aviator coupler
        tail = QPainterPath()
        tail.moveTo(411.0, 225.0)
        tail.quadTo(419.0, 225.0, 424.0, 221.5)
        p.setPen(QPen(theme.outline, 4.2, Qt.SolidLine, Qt.RoundCap))
        p.drawPath(tail)
        p.setPen(QPen(theme.cable_color, 2.2, Qt.SolidLine, Qt.RoundCap))
        p.drawPath(tail)

        # 3. 6 tight braided cable coils (with drop shadow + glossy specular ridge!)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(14, 18, 28, 55))
        p.drawRoundedRect(QRectF(371.0, 225.2, 31.0, 4.8), 2.4, 2.4)

        for i in range(6):
            cx = 373.5 + i * 4.8
            coil_r = QRectF(cx - 2.3, 220.0, 4.6, 8.6)
            p.setBrush(theme.cable_color)
            p.setPen(QPen(theme.outline, 1.5))
            p.drawRoundedRect(coil_r, 2.2, 2.2)
            # Glossy top highlight bead on each coil
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(255, 255, 255, 115))
            p.drawEllipse(QPointF(cx - 0.3, 222.0), 1.1, 1.3)

        # 4. Sleek machined metallic GX16 Aviator Coupler cylinder!
        av_rect = QRectF(401.5, 222.2, 10.5, 5.2)
        av_grad = QLinearGradient(av_rect.topLeft(), av_rect.bottomLeft())
        av_grad.setColorAt(0.0, theme.cable_accent.lighter(115))
        av_grad.setColorAt(0.5, theme.cable_accent)
        av_grad.setColorAt(1.0, theme.cable_accent.darker(125))
        p.setBrush(QBrush(av_grad))
        p.setPen(QPen(theme.outline, 1.6))
        p.drawRoundedRect(av_rect, 1.8, 1.8)
        # Coupling ring seam
        p.setPen(QPen(theme.outline, 1.2))
        p.drawLine(QPointF(406.8, 222.4), QPointF(406.8, 227.2))
        p.restore()

    def _draw_artisan_key_motif(
        self,
        p: QPainter,
        code: str,
        center: QPointF,
        key_w: float,
        key_h: float,
        theme: DeskTheme,
        glow: float,
    ) -> None:
        """Draw crisp character-signature artisan motifs on SPACE, ESC, and ENTER (180° aligned with physical keyboard!)."""
        style = theme.style
        cx, cy = center.x(), center.y()

        # Rotate 180° around keycap center so legends/art are right-side-up on the character's physical keyboard!
        p.save()
        p.translate(cx, cy)
        p.rotate(180.0)
        p.translate(-cx, -cy)

        if code == "SPACE":
            if theme.spacebar_art is not None and not theme.spacebar_art.isNull():
                p.save()
                # Fit custom artisan spacebar artwork crisply inside the 6.25u keycap face!
                pad_x = max(1.0, key_w * 0.03)
                pad_y = max(0.6, key_h * 0.06)
                dst = QRectF(
                    cx - key_w * 0.5 + pad_x,
                    cy - key_h * 0.5 + pad_y,
                    max(4.0, key_w - pad_x * 2.0),
                    max(2.0, key_h - pad_y * 2.0),
                )
                p.setRenderHint(QPainter.SmoothPixmapTransform, True)
                p.drawImage(dst, theme.spacebar_art)
                if glow > 0.15:
                    p.setCompositionMode(QPainter.CompositionMode_Plus)
                    p.setOpacity(min(0.65, glow * 0.55))
                    p.drawImage(dst, theme.spacebar_art)
                p.restore()
                p.restore()
                return

            p.save()
            if style == "sunblade":
                # Golden blade-light bar + central 4-point solar star emblem!
                gold = QColor("#FFE58F") if glow > 0.25 else QColor("#E4BD62")
                p.setPen(QPen(gold, 1.25, Qt.SolidLine, Qt.RoundCap))
                p.drawLine(QPointF(cx - 19.0, cy), QPointF(cx - 5.5, cy))
                p.drawLine(QPointF(cx + 5.5, cy), QPointF(cx + 19.0, cy))
                _draw_four_star(p, cx, cy, 4.4, 3.6, gold)
            elif style == "parrot":
                # Cute pink bird clawprint + flanking sky-blue feather curves!
                pink = QColor("#FFFFFF") if glow > 0.35 else QColor("#F29EB2")
                sky = QColor("#FFFFFF") if glow > 0.35 else QColor("#67A5EE")
                _draw_bird_claw_mark(p, cx, cy + 0.4, 3.6, pink)
                p.setPen(QPen(sky, 1.3, Qt.SolidLine, Qt.RoundCap))
                p.drawLine(QPointF(cx - 17.5, cy), QPointF(cx - 7.5, cy - 0.6))
                p.drawLine(QPointF(cx + 7.5, cy - 0.6), QPointF(cx + 17.5, cy))
            elif style == "tabby":
                accent = QColor("#FFFFFF") if glow > 0.35 else QColor("#D96B1F")
                _draw_mini_fish(p, cx, cy, 4.2, accent)
                p.setPen(Qt.NoPen)
                p.setBrush(QColor("#FFB0A8"))
                p.drawEllipse(QPointF(cx - 13.0, cy), 1.6, 1.3)
                p.drawEllipse(QPointF(cx + 13.0, cy), 1.6, 1.3)
            elif style == "shiba":
                accent = QColor("#FFFFFF") if glow > 0.35 else QColor("#C47228")
                _draw_mini_bone(p, cx, cy, 4.6, accent)
            elif style == "chick":
                accent = QColor("#FFFFFF") if glow > 0.35 else QColor("#F09A24")
                p.setPen(QPen(accent, 1.3, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
                zig = QPainterPath()
                zig.moveTo(cx - 13.0, cy + 1.0)
                zig.lineTo(cx - 7.0, cy - 1.4)
                zig.lineTo(cx, cy + 1.2)
                zig.lineTo(cx + 7.0, cy - 1.4)
                zig.lineTo(cx + 13.0, cy + 1.0)
                p.setBrush(Qt.NoBrush)
                p.drawPath(zig)
            elif style == "white_cat":
                pink = QColor("#FFFFFF") if glow > 0.35 else QColor("#EC5E8C")
                _draw_mini_paw(p, cx - 9.5, cy, 3.0, pink)
                _draw_mini_paw(p, cx + 9.5, cy, 3.0, pink)
                p.setPen(QPen(pink, 1.15, Qt.SolidLine, Qt.RoundCap))
                p.drawLine(QPointF(cx - 3.5, cy), QPointF(cx + 3.5, cy))
            elif style == "capybara":
                leaf_c = QColor("#FFFFFF") if glow > 0.35 else QColor("#569943")
                p.setPen(QPen(leaf_c, 1.2, Qt.SolidLine, Qt.RoundCap))
                p.drawLine(QPointF(cx - 16.0, cy), QPointF(cx - 5.5, cy))
                p.drawLine(QPointF(cx + 5.5, cy), QPointF(cx + 16.0, cy))
                _draw_mini_tangerine(p, cx, cy, 3.4)
            elif style == "streamer_rabbit":
                pink = QColor("#FFFFFF") if glow > 0.35 else QColor("#FF4A8E")
                cyan = QColor("#FFFFFF") if glow > 0.35 else QColor("#44EEFF")
                _draw_mini_rabbit(p, cx, cy, 3.5, QColor("#FFFFFF"))
                draw_pixel_heart(p, cx - 12.0, cy, 0.75, pink)
                _draw_poker_spade(p, cx + 12.0, cy, 3.0, cyan)
            else:
                bar_c = QColor(255, 255, 255, 190) if glow > 0.3 else QColor(theme.frame_trim.red(), theme.frame_trim.green(), theme.frame_trim.blue(), 170)
                p.setPen(QPen(bar_c, 1.4, Qt.SolidLine, Qt.RoundCap))
                p.drawLine(QPointF(cx - 14.0, cy), QPointF(cx + 14.0, cy))
            p.restore()

        elif code == "ESC":
            p.save()
            s = min(key_w, key_h) * 0.42
            if style == "sunblade":
                _draw_four_star(p, cx, cy, s * 1.15, s * 1.10, QColor("#FFE58F"))
            elif style == "parrot":
                # Mini blue parrotlet silhouette + tiny pink beak dot!
                p.setPen(Qt.NoPen)
                p.setBrush(QColor("#5C9CE6"))
                p.drawEllipse(QPointF(cx, cy), s * 0.95, s * 0.85)
                p.setBrush(QColor("#F7C8CF"))
                p.drawEllipse(QPointF(cx, cy + s * 0.25), s * 0.35, s * 0.26)
                p.setBrush(QColor("#1A2230"))
                p.drawEllipse(QPointF(cx - s * 0.36, cy - s * 0.10), s * 0.18, s * 0.18)
                p.drawEllipse(QPointF(cx + s * 0.36, cy - s * 0.10), s * 0.18, s * 0.18)
            elif style in ("tabby", "shiba", "white_cat"):
                _draw_mini_paw(p, cx, cy + 0.3, s * 0.92, QColor("#FFFFFF"))
            elif style == "chick":
                # Tiny orange diamond beak
                p.setPen(Qt.NoPen)
                p.setBrush(QColor("#FF9226"))
                beak = QPolygonF([
                    QPointF(cx, cy - s * 0.72),
                    QPointF(cx + s * 0.82, cy),
                    QPointF(cx, cy + s * 0.72),
                    QPointF(cx - s * 0.82, cy),
                ])
                p.drawPolygon(beak)
            elif style == "capybara":
                _draw_mini_tangerine(p, cx, cy + 0.3, s * 0.95)
            elif style == "streamer_rabbit":
                _draw_mini_rabbit(p, cx, cy + 0.2, s * 0.96, QColor("#FFFFFF"))
            else:
                _draw_four_star(p, cx, cy, s * 0.85, s * 0.85, QColor("#FFFFFF"))
            p.restore()

        elif code == "ENTER":
            # Crisp minimalist return arrow icon on Enter keycap
            p.save()
            ic = QColor("#FFFFFF") if (glow > 0.25 or theme.key_special.lightness() < 165) else QColor("#2D394A")
            p.setPen(QPen(QColor(ic.red(), ic.green(), ic.blue(), 185), 1.25, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
            p.setBrush(Qt.NoBrush)
            ep = QPainterPath()
            ep.moveTo(cx + 4.5, cy - 1.5)
            ep.lineTo(cx + 4.5, cy + 0.8)
            ep.lineTo(cx - 4.2, cy + 0.8)
            ep.lineTo(cx - 2.0, cy - 1.0)
            p.drawPath(ep)
            p.restore()

        p.restore()

    def _draw_rotary_knob(
        self,
        p: QPainter,
        center: QPointF,
        theme: DeskTheme,
        knob_angle: float,
        glow: float,
    ) -> None:
        """Draw the signature 75% boutique machined metallic rotary knob (rotates smoothly on mouse scroll!)."""
        p.save()
        cx, cy = center.x(), center.y()
        press_dy = glow * 0.9

        # Subtle glowing LED under-ring around the knob socket
        ring_a = int(85 + min(1.0, glow) * 145)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(theme.led_color.red(), theme.led_color.green(), theme.led_color.blue(), ring_a))
        p.drawEllipse(QPointF(cx, cy + 0.8), 6.2, 4.9)

        # Cylindrical knurled base wall
        p.setBrush(theme.knob_color.darker(140))
        p.setPen(QPen(theme.outline, 1.35))
        p.drawEllipse(QPointF(cx, cy + 1.1), 5.0, 3.9)

        # Machined brushed-metal top cap
        cap_cy = cy - 0.8 + press_dy
        cap_grad = QLinearGradient(QPointF(cx - 4.5, cap_cy - 3.5), QPointF(cx + 4.5, cap_cy + 3.5))
        cap_grad.setColorAt(0.0, theme.knob_color.lighter(122))
        cap_grad.setColorAt(0.55, theme.knob_color)
        cap_grad.setColorAt(1.0, theme.knob_color.darker(120))
        p.setBrush(QBrush(cap_grad))
        p.setPen(QPen(theme.outline, 1.25))
        p.drawEllipse(QPointF(cx, cap_cy), 4.7, 3.6)

        # Inner chamfer accent ring
        p.setBrush(Qt.NoBrush)
        p.setPen(QPen(theme.knob_accent, 0.95))
        p.drawEllipse(QPointF(cx, cap_cy), 3.2, 2.35)

        # Rotating indicator notch driven live by scroll wheel!
        rad = math.radians(knob_angle)
        nx = cx + math.cos(rad) * 3.1
        ny = cap_cy + math.sin(rad) * 2.2
        p.setPen(QPen(theme.outline, 1.35, Qt.SolidLine, Qt.RoundCap))
        p.drawLine(QPointF(cx, cap_cy), QPointF(nx, ny))
        p.restore()

    def draw_keyboard(
        self,
        p: QPainter,
        theme: DeskTheme,
        key_glow: Dict[str, float],
        ripple_glow: Optional[Dict[str, float]] = None,
        anim_time: float = 0.0,
        typing_energy: float = 0.0,
        knob_angle: float = 0.0,
    ) -> None:
        # 1. Grounded ambient shadow + subtle colored LED underglow under front edge
        shadow_poly = QPolygonF([
            QPointF(self.kb_tl.x() + 2, self.kb_tl.y() + 5),
            QPointF(self.kb_tr.x() + 2, self.kb_tr.y() + 5),
            QPointF(self.kb_br.x() + 2, self.kb_br.y() + 8),
            QPointF(self.kb_bl.x() + 2, self.kb_bl.y() + 8),
        ])
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(12, 18, 30, 74))
        p.drawPolygon(shadow_poly)

        pulse = 0.55 + 0.25 * math.sin(anim_time * 2.4) + typing_energy * 0.35
        pulse = min(1.0, pulse)
        underglow = QLinearGradient(QPointF(296.0, 289.0), QPointF(296.0, 297.5))
        underglow.setColorAt(0.0, QColor(theme.led_color.red(), theme.led_color.green(), theme.led_color.blue(), int(95 * pulse)))
        underglow.setColorAt(1.0, QColor(theme.led_color.red(), theme.led_color.green(), theme.led_color.blue(), 0))
        p.setBrush(QBrush(underglow))
        p.drawRoundedRect(QRectF(206.0, 290.0, 180.0, 7.5), 3.5, 3.5)

        # 3. Sculpted keyboard front lip + glowing LED diffuser bar
        front_lip = QPolygonF([
            self.kb_bl,
            self.kb_br,
            QPointF(self.kb_br.x(), self.kb_br.y() + 4.8),
            QPointF(self.kb_bl.x(), self.kb_bl.y() + 4.8),
        ])
        lip_grad = QLinearGradient(self.kb_bl, self.kb_br)
        lip_grad.setColorAt(0.0, theme.frame_dark.darker(112))
        lip_grad.setColorAt(0.5, theme.frame_dark.lighter(108))
        lip_grad.setColorAt(1.0, theme.frame_dark.darker(112))
        p.setBrush(QBrush(lip_grad))
        p.setPen(QPen(theme.outline, 2.5, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
        p.drawPolygon(front_lip)

        # Centered glowing LED diffuser light strip embedded in front bezel (supports dual-color cyber gradient!)
        led_alpha = int(165 + 90 * pulse)
        p.setPen(Qt.NoPen)
        if theme.led_color_2 is not None:
            led_g = QLinearGradient(QPointF(252.0, 291.5), QPointF(340.0, 291.5))
            led_g.setColorAt(0.0, QColor(theme.led_color.red(), theme.led_color.green(), theme.led_color.blue(), led_alpha))
            led_g.setColorAt(1.0, QColor(theme.led_color_2.red(), theme.led_color_2.green(), theme.led_color_2.blue(), led_alpha))
            p.setBrush(QBrush(led_g))
        else:
            p.setBrush(QColor(theme.led_color.red(), theme.led_color.green(), theme.led_color.blue(), led_alpha))
        p.drawRoundedRect(QRectF(252.0, 291.5, 88.0, 2.1), 1.0, 1.0)
        p.setBrush(QColor(255, 255, 255, int(130 * pulse)))
        p.drawRoundedRect(QRectF(268.0, 291.8, 56.0, 1.1), 0.5, 0.5)

        # 4. Machined / themed outer top bezel frame
        kb_poly = QPolygonF([self.kb_tl, self.kb_tr, self.kb_br, self.kb_bl])
        grad = QLinearGradient(self.kb_tl, self.kb_bl)
        grad.setColorAt(0.0, theme.frame_mid)
        grad.setColorAt(1.0, theme.frame_dark)
        p.setBrush(QBrush(grad))
        p.setPen(QPen(theme.outline, 2.7, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
        p.drawPolygon(kb_poly)

        # Material finish details clipped inside outer bezel (anodized sheen / woodgrain)
        kb_clip = QPainterPath()
        kb_clip.addPolygon(kb_poly)
        p.save()
        p.setClipPath(kb_clip)
        if theme.style == "capybara":
            # Subtle warm walnut woodgrain streaks on the desk case!
            p.setPen(QPen(QColor(70, 42, 20, 48), 1.1))
            for gy in range(229, 289, 5):
                p.drawLine(QPointF(200.0, gy), QPointF(392.0, gy + 1.5))
        else:
            # Subtle brushed metallic top bezel specular sheen
            sheen = QLinearGradient(self.kb_tl, self.kb_tr)
            sheen.setColorAt(0.0, QColor(255, 255, 255, 28))
            sheen.setColorAt(0.45, QColor(255, 255, 255, 6))
            sheen.setColorAt(0.6, QColor(255, 255, 255, 34))
            sheen.setColorAt(1.0, QColor(255, 255, 255, 10))
            p.setPen(Qt.NoPen)
            p.setBrush(QBrush(sheen))
            p.drawPolygon(kb_poly)
        p.restore()

        # Inner chamfer accent trim line (e.g. champagne gold on sunblade, pastel pink on parrot!)
        trim_poly = QPolygonF([
            QPointF(self.kb_tl.x() + 2.6, self.kb_tl.y() + 2.4),
            QPointF(self.kb_tr.x() - 2.6, self.kb_tr.y() + 2.4),
            QPointF(self.kb_br.x() - 3.0, self.kb_br.y() - 2.4),
            QPointF(self.kb_bl.x() + 3.0, self.kb_bl.y() - 2.4),
        ])
        p.setBrush(Qt.NoBrush)
        p.setPen(QPen(QColor(theme.frame_trim.red(), theme.frame_trim.green(), theme.frame_trim.blue(), 195), 1.35))
        p.drawPolygon(trim_poly)

        # 5. Recessed inner switch plate cavity (gives keys authentic 3D depth!)
        plate_poly = QPolygonF([
            QPointF(self.kb_tl.x() + 5.0, self.kb_tl.y() + 4.0),
            QPointF(self.kb_tr.x() - 5.0, self.kb_tr.y() + 4.0),
            QPointF(self.kb_br.x() - 5.6, self.kb_br.y() - 3.8),
            QPointF(self.kb_bl.x() + 5.6, self.kb_bl.y() - 3.8),
        ])
        p.setBrush(theme.plate_color)
        p.setPen(QPen(QColor(0, 0, 0, 120), 1.1))
        p.drawPolygon(plate_poly)

        # Tiny glowing theme accent LED badge in the top F-row gap (_g1 between ESC and F1!)
        badge_pt = self.kb_point(1.0 - (1.25 / 16.0), 0.90)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(theme.led_color.red(), theme.led_color.green(), theme.led_color.blue(), int(170 * pulse)))
        p.drawRoundedRect(QRectF(badge_pt.x() - 1.5, badge_pt.y() - 3.0, 3.0, 6.0), 1.2, 1.2)

        # 6. Sculpted 3D Mechanical Keycaps + Per-Key Backlight Glow + Artisan Motifs!
        key_pen = QPen(theme.outline, 1.15, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin)
        top_hi_pen = QPen(QColor(255, 255, 255, 130), 0.95, Qt.SolidLine, Qt.RoundCap)
        ripples = ripple_glow or {}

        for spec in self.layout.keys:
            glow = key_glow.get(spec.code, 0.0)
            rip = ripples.get(spec.code, 0.0)
            eff_glow = max(glow, rip * 0.55)

            p0 = self.kb_point(spec.u0, spec.v0)
            p1 = self.kb_point(spec.u1, spec.v0)
            p2 = self.kb_point(spec.u1, spec.v1)
            p3 = self.kb_point(spec.u0, spec.v1)
            center = QPointF((p0.x() + p2.x()) * 0.5, (p0.y() + p2.y()) * 0.5)

            # Render signature 75% machined metallic Rotary Knob in the DEL corner!
            if spec.code == "DEL":
                self._draw_rotary_knob(p, center, theme, knob_angle, glow)
                continue

            # Pick role-based boutique keycap colorway
            if spec.code in HERO_KEY_CODES:
                base_c = theme.key_special
            elif spec.code == "SPACE":
                base_c = theme.key_space if theme.key_space is not None else _blend_color(theme.key_base, theme.key_accent, 0.42)
            elif spec.code in WASD_CODES:
                base_c = _blend_color(theme.key_base, theme.key_accent, 0.30)
            elif spec.accent:
                base_c = theme.key_accent
            else:
                base_c = theme.key_base

            if eff_glow > 0.02:
                fill = _blend_color(base_c, theme.key_pressed, min(1.0, eff_glow))
            else:
                fill = base_c

            # Per-key LED underglow aura peeking out around switch stem when pressed/rippled!
            if eff_glow > 0.06:
                aura_c = QColor(
                    theme.led_color.red(),
                    theme.led_color.green(),
                    theme.led_color.blue(),
                    int(min(1.0, eff_glow) * 145),
                )
                p.setPen(Qt.NoPen)
                p.setBrush(aura_c)
                p.drawPolygon(QPolygonF([
                    QPointF(p0.x() - 1.1, p0.y() - 0.8),
                    QPointF(p1.x() + 1.1, p1.y() - 0.8),
                    QPointF(p2.x() + 1.2, p2.y() + 1.8),
                    QPointF(p3.x() - 1.2, p3.y() + 1.8),
                ]))

            # Physical travel: unpressed keys stand +1.6px tall with 3D lower bevel wall; pressed keys sink down!
            travel = glow * 1.15
            wall_h = max(0.55, 1.75 - travel * 0.95)
            top_off = QPointF(0.0, travel - 0.55)
            bot_off = QPointF(0.0, travel - 0.55 + wall_h)

            tp0, tp1, tp2, tp3 = p0 + top_off, p1 + top_off, p2 + top_off, p3 + top_off
            bp2, bp3 = p2 + bot_off, p3 + bot_off

            # 3D keycap front skirt/wall (gives instant sculpted mechanical keycap volume!)
            wall_poly = QPolygonF([tp3, tp2, bp2, bp3])
            p.setBrush(fill.darker(134))
            p.setPen(key_pen)
            p.drawPolygon(wall_poly)

            # Top sculpted keycap face
            top_poly = QPolygonF([tp0, tp1, tp2, tp3])
            p.setBrush(fill)
            p.setPen(key_pen)
            p.drawPolygon(top_poly)

            # Crisp specular highlight along upper rim of keycap
            p.setPen(top_hi_pen)
            p.drawLine(QPointF(tp0.x() + 1.0, tp0.y() + 0.7), QPointF(tp1.x() - 1.0, tp1.y() + 0.7))

            # Artisan / character motifs on hero keys (SPACE, ESC, ENTER)
            if spec.code in ("SPACE", "ESC", "ENTER"):
                kw = abs(tp1.x() - tp0.x())
                kh = abs(tp3.y() - tp0.y())
                t_center = QPointF((tp0.x() + tp2.x()) * 0.5, (tp0.y() + tp2.y()) * 0.5)
                self._draw_artisan_key_motif(p, spec.code, t_center, kw, kh, theme, glow)

    def _draw_one_mushroom_rabbit(
        self,
        p: QPainter,
        cx: float,
        by: float,
        is_dark: bool,
        hop: float,
        breath: float,
        is_excited: bool,
        is_sleepy: bool,
        ear_wiggle: float,
        scale: float = 1.0,
    ) -> None:
        """Draw a single chubby mushroom-cap rabbit plushie (white or jet-black, Expr A idle / Expr B excited)."""
        outline = QColor("#181520") if not is_dark else QColor("#3E364D")
        sx = scale * (1.0 + (0.06 if is_sleepy else -hop * 0.012 + breath * 0.018))
        sy = scale * (1.0 + (-0.07 if is_sleepy else hop * 0.018 - breath * 0.018))
        ear_droop = 16.0 if is_sleepy else 0.0

        p.save()
        # Grounded contact shadow on desk horizon
        sh_sc = max(0.65, 1.0 - hop * 0.04) * scale
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(12, 16, 26, 78))
        p.drawEllipse(QPointF(cx, by + 1.4), 11.5 * sh_sc, 3.0 * sh_sc)

        p.translate(cx, by - hop)
        p.scale(sx, sy)

        body_top = QColor("#201D26") if is_dark else QColor("#FFFFFF")
        body_bot = QColor("#110F16") if is_dark else QColor("#E2E6F2")
        cap_top = QColor("#2B2734") if is_dark else QColor("#FFFFFF")
        cap_mid = QColor("#191620") if is_dark else QColor("#EDF0F8")
        gill_c = QColor("#534F5E") if is_dark else QColor("#C6CBD8")
        ear_c = QColor("#18151E") if is_dark else QColor("#FAFBFD")

        # 1. Two tiny stubby plush feet at very bottom
        p.setBrush(body_bot)
        p.setPen(QPen(outline, 1.8))
        p.drawEllipse(QPointF(-5.5, -1.5), 3.1, 2.3)
        p.drawEllipse(QPointF(5.5, -1.5), 3.1, 2.3)

        # 2. Plump rounded mushroom-stem body
        bgrad = QLinearGradient(QPointF(0.0, -15.0), QPointF(0.0, -1.0))
        bgrad.setColorAt(0.0, body_top)
        bgrad.setColorAt(1.0, body_bot)
        p.setBrush(QBrush(bgrad))
        p.setPen(QPen(outline, 1.9))
        p.drawRoundedRect(QRectF(-10.2, -15.5, 20.4, 14.5), 7.2, 6.8)

        # Subtle highlight rim on black plushie so silhouette reads crisply on dark desktops!
        if is_dark:
            p.setPen(QPen(QColor(255, 255, 255, 42), 1.0))
            p.setBrush(Qt.NoBrush)
            p.drawRoundedRect(QRectF(-9.2, -14.6, 18.4, 12.6), 6.4, 6.0)

        # 3. Facial expression right on the chubby stem under the mushroom cap!
        if is_sleepy:
            p.setPen(QPen(QColor("#FF5C7C") if is_dark else QColor("#687082"), 1.5, Qt.SolidLine, Qt.RoundCap))
            p.setBrush(Qt.NoBrush)
            p.drawArc(QRectF(-6.2, -9.8, 4.2, 2.8), 195 * 16, 150 * 16)
            p.drawArc(QRectF(2.0, -9.8, 4.2, 2.8), 195 * 16, 150 * 16)
        elif is_dark:
            if is_excited:
                # Dark buddy excited expression: glowing crimson crescent grin
                p.setPen(QPen(QColor("#FF3355"), 2.1, Qt.SolidLine, Qt.RoundCap))
                p.setBrush(Qt.NoBrush)
                p.drawArc(QRectF(-5.8, -11.4, 11.6, 5.2), 205 * 16, 130 * 16)
            else:
                # Dark buddy idle expression: glowing crimson eyes + tiny smile
                p.setPen(Qt.NoPen)
                p.setBrush(QColor("#FF385C"))
                p.drawEllipse(QPointF(-4.0, -8.8), 1.8, 2.1)
                p.drawEllipse(QPointF(4.0, -8.8), 1.8, 2.1)
                p.setBrush(QColor("#FFC2CC"))
                p.drawEllipse(QPointF(-4.4, -9.4), 0.55, 0.55)
                p.drawEllipse(QPointF(3.6, -9.4), 0.55, 0.55)
                p.setPen(QPen(QColor("#FF4A6E"), 1.3, Qt.SolidLine, Qt.RoundCap))
                p.setBrush(Qt.NoBrush)
                p.drawArc(QRectF(-2.2, -8.3, 4.4, 2.4), 205 * 16, 130 * 16)
        else:
            if is_excited:
                # Light buddy excited expression: happy > < squint + tiny open mouth
                p.setPen(QPen(QColor("#6E7485"), 1.45, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
                p.setBrush(Qt.NoBrush)
                p.drawLine(QPointF(-5.8, -9.8), QPointF(-3.4, -8.5))
                p.drawLine(QPointF(-5.8, -7.2), QPointF(-3.4, -8.5))
                p.drawLine(QPointF(5.8, -9.8), QPointF(3.4, -8.5))
                p.drawLine(QPointF(5.8, -7.2), QPointF(3.4, -8.5))
                p.setPen(Qt.NoPen)
                p.setBrush(QColor("#F294AC"))
                p.drawEllipse(QPointF(0.0, -6.9), 1.6, 1.3)
            else:
                # Light buddy idle expression: soft gray dot eyes + tiny round mouth + soft cheeks
                p.setPen(Qt.NoPen)
                p.setBrush(QColor("#697082"))
                p.drawEllipse(QPointF(-4.0, -8.9), 1.45, 1.8)
                p.drawEllipse(QPointF(4.0, -8.9), 1.45, 1.8)
                p.setBrush(QColor(255, 165, 190, 125))
                p.drawEllipse(QPointF(-6.4, -7.5), 1.8, 1.0)
                p.drawEllipse(QPointF(6.4, -7.5), 1.8, 1.0)
                p.setBrush(QColor("#B0B6C6"))
                p.drawEllipse(QPointF(0.0, -7.3), 1.25, 1.1)

        # 4. Twin chubby upright rabbit ears sprouting cleanly from the mushroom cap crown!
        for side, ex, base_ang in ((-1.0, -4.8, -18.0), (1.0, 4.8, 18.0)):
            p.save()
            p.translate(ex, -21.5)
            p.rotate(base_ang + side * (ear_droop + ear_wiggle))
            p.setBrush(ear_c)
            p.setPen(QPen(outline, 1.9, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
            p.drawRoundedRect(QRectF(-3.6, -13.5, 7.2, 14.5), 3.6, 3.6)
            if is_dark:
                p.setPen(QPen(QColor(255, 255, 255, 48), 0.9))
                p.setBrush(Qt.NoBrush)
                p.drawRoundedRect(QRectF(-2.6, -12.3, 5.2, 11.5), 2.5, 2.5)
            p.restore()

        # 5. Wide flared mushroom dome cap + soft silver/charcoal underside gills!
        # Underside gills ellipse
        p.setBrush(gill_c)
        p.setPen(QPen(outline, 1.8))
        p.drawEllipse(QPointF(0.0, -14.8), 14.6, 4.4)

        # Upper plump mushroom dome cap
        cap_path = QPainterPath()
        cap_path.moveTo(-14.6, -15.2)
        cap_path.cubicTo(-13.8, -24.5, -5.5, -26.2, 0.0, -26.2)
        cap_path.cubicTo(5.5, -26.2, 13.8, -24.5, 14.6, -15.2)
        cap_path.quadTo(0.0, -18.8, -14.6, -15.2)
        cgrad = QLinearGradient(QPointF(0.0, -26.2), QPointF(0.0, -14.5))
        cgrad.setColorAt(0.0, cap_top)
        cgrad.setColorAt(1.0, cap_mid)
        p.setBrush(QBrush(cgrad))
        p.setPen(QPen(outline, 1.95, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
        p.drawPath(cap_path)

        # Subtle glossy plush rim highlight on top of mushroom cap
        p.setPen(QPen(QColor(255, 255, 255, 85 if is_dark else 160), 1.15, Qt.SolidLine, Qt.RoundCap))
        p.setBrush(Qt.NoBrush)
        p.drawArc(QRectF(-10.0, -24.4, 20.0, 9.0), 35 * 16, 110 * 16)

        p.restore()

    def draw_desk_buddy(
        self,
        p: QPainter,
        theme: DeskTheme,
        anim_time: float = 0.0,
        breath: float = 0.0,
        typing_energy: float = 0.0,
        typing_bounce: float = 0.0,
        is_sleepy: bool = False,
    ) -> None:
        """Draw optional desk-side mascot plushie buddies that cheer & hop when typing rapidly!"""
        if theme.desk_buddy == "mushroom_rabbits":
            # Twin chubby mushroom-cap rabbits perched snugly beside the keyboard!
            # Left: White mushroom-rabbit buddy  |  Right: Dark mushroom-rabbit buddy
            is_excited = (not is_sleepy) and (typing_energy > 0.30)
            hop_w = 0.0
            hop_b = 0.0
            if not is_sleepy and (typing_energy > 0.22 or typing_bounce > 0.1):
                hop_w = abs(math.sin(anim_time * 9.2)) * (5.2 * typing_energy) + typing_bounce * 3.2
                hop_b = abs(math.sin(anim_time * 9.2 + math.pi * 0.5)) * (5.2 * typing_energy) + typing_bounce * 2.6
            wiggle = math.sin(anim_time * (9.2 if is_excited else 2.2)) * (8.5 if is_excited else 2.2)

            # Draw dark buddy slightly behind-right, light buddy slightly front-left
            self._draw_one_mushroom_rabbit(
                p, cx=436.0, by=self.desk_y - 2.0, is_dark=True,
                hop=hop_b, breath=-breath, is_excited=is_excited, is_sleepy=is_sleepy,
                ear_wiggle=-wiggle, scale=0.95,
            )
            self._draw_one_mushroom_rabbit(
                p, cx=409.0, by=self.desk_y - 0.5, is_dark=False,
                hop=hop_w, breath=breath, is_excited=is_excited, is_sleepy=is_sleepy,
                ear_wiggle=wiggle, scale=0.98,
            )

            # Floating pixel pink & cyber-cyan cheer hearts popping between them during rapid typing!
            if is_excited:
                ph = (anim_time * 1.5) % 1.0
                a1 = int(math.sin(ph * math.pi) * 235)
                a2 = int(math.sin(((ph + 0.5) % 1.0) * math.pi) * 235)
                draw_pixel_heart(p, 422.0 + math.sin(ph * 6.0) * 3.0, self.desk_y - 38.0 - ph * 11.0, 1.15, QColor(255, 58, 134, a1))
                draw_pixel_heart(p, 444.0 - math.sin(ph * 6.0) * 2.5, self.desk_y - 35.0 - ((ph + 0.5) % 1.0) * 10.0, 0.95, QColor(56, 238, 255, a2))
            return

        if theme.desk_buddy != "white_rabbit":
            return

        # Perched cleanly on the right edge of the desk beside the keyboard (never blocking arms or keys!)
        bx = 415.0
        by = self.desk_y - 1.5
        outline = QColor("#231919")

        # Energetic hop + squash/stretch when typing fast, gentle breathing when idle, soft squish when sleepy
        cheer_hop = 0.0
        if not is_sleepy and (typing_energy > 0.25 or typing_bounce > 0.1):
            wave = abs(math.sin(anim_time * 9.5))
            cheer_hop = wave * (4.5 * typing_energy) + typing_bounce * 3.8
        sx = 1.0 + (0.06 if is_sleepy else -cheer_hop * 0.012 + breath * 0.018)
        sy = 1.0 + (-0.07 if is_sleepy else cheer_hop * 0.018 - breath * 0.018)
        ear_wiggle = math.sin(anim_time * (9.5 if typing_energy > 0.35 else 2.2)) * (9.0 if typing_energy > 0.35 else 2.5)
        ear_droop = 22.0 if is_sleepy else 0.0

        p.save()
        # Grounded desk contact shadow (shrinks softly as rabbit hops!)
        sh_scale = max(0.65, 1.0 - cheer_hop * 0.04)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(15, 20, 32, 72))
        p.drawEllipse(QPointF(bx, by + 1.5), 14.5 * sh_scale, 3.8 * sh_scale)

        p.translate(bx, by - cheer_hop)
        p.scale(sx, sy)

        # ---- Trailing crimson ribbon tails behind neck ----
        p.setBrush(QColor("#E33252"))
        p.setPen(QPen(outline, 1.7, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
        rib_l = QPolygonF([QPointF(-4.0, -5.0), QPointF(-12.5, -1.5), QPointF(-10.5, 2.2), QPointF(-3.0, -2.5)])
        rib_r = QPolygonF([QPointF(4.0, -5.0), QPointF(12.5, -1.5), QPointF(10.5, 2.2), QPointF(3.0, -2.5)])
        p.drawPolygon(rib_l)
        p.drawPolygon(rib_r)

        # ---- Twin upright white plush rabbit ears with soft pink inner ears ----
        for side, base_x, base_ang in ((-1.0, -6.2, -16.0), (1.0, 6.2, 16.0)):
            p.save()
            p.translate(base_x, -21.5)
            p.rotate(base_ang + side * (ear_droop + ear_wiggle))
            p.setBrush(QColor("#FAFBFD"))
            p.setPen(QPen(outline, 2.0, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
            p.drawEllipse(QPointF(0.0, -8.5), 4.1, 10.0)
            p.setPen(Qt.NoPen)
            p.setBrush(QColor("#FFC2D6"))
            p.drawEllipse(QPointF(0.0, -8.0), 2.0, 6.2)
            p.restore()

        # ---- Plump mochi-round plush rabbit body/head ----
        body_rect = QRectF(-13.8, -24.5, 27.6, 24.5)
        bgrad = QLinearGradient(QPointF(0.0, -24.5), QPointF(0.0, 0.0))
        bgrad.setColorAt(0.0, QColor("#FFFFFF"))
        bgrad.setColorAt(0.75, QColor("#F4F6FC"))
        bgrad.setColorAt(1.0, QColor("#DCE2F0"))
        p.setBrush(QBrush(bgrad))
        p.setPen(QPen(outline, 2.1))
        p.drawRoundedRect(body_rect, 12.5, 11.5)

        # ---- Cute ruby-red plush eyes (or peaceful sleeping arcs!) ----
        if is_sleepy:
            p.setPen(QPen(outline, 1.6, Qt.SolidLine, Qt.RoundCap))
            p.setBrush(Qt.NoBrush)
            p.drawArc(QRectF(-8.8, -16.0, 5.2, 3.6), 195 * 16, 150 * 16)
            p.drawArc(QRectF(3.6, -16.0, 5.2, 3.6), 195 * 16, 150 * 16)
        else:
            for ex in (-5.8, 5.8):
                p.setPen(QPen(outline, 1.1))
                p.setBrush(QColor("#E62E5C"))
                p.drawEllipse(QPointF(ex, -14.2), 2.5, 2.8)
                p.setPen(Qt.NoPen)
                p.setBrush(QColor("#FFFFFF"))
                p.drawEllipse(QPointF(ex - 0.8, -15.2), 0.95, 0.95)

        # Soft rosy blush + tiny 'w' mouth
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(255, 130, 168, 135))
        p.drawEllipse(QPointF(-9.2, -11.5), 2.5, 1.4)
        p.drawEllipse(QPointF(9.2, -11.5), 2.5, 1.4)

        p.setPen(QPen(outline, 1.35, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
        p.setBrush(Qt.NoBrush)
        mp = QPainterPath()
        mp.moveTo(-2.6, -11.4)
        mp.quadTo(-1.3, -9.8, 0.0, -11.2)
        mp.quadTo(1.3, -9.8, 2.6, -11.4)
        p.drawPath(mp)

        # ---- Signature Sky-Blue Bowtie at neck! ----
        bow_c = QColor("#42D8FF")
        p.setBrush(bow_c)
        p.setPen(QPen(outline, 1.5, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
        left_wing = QPolygonF([QPointF(0.0, -5.2), QPointF(-6.8, -8.2), QPointF(-6.4, -2.0)])
        right_wing = QPolygonF([QPointF(0.0, -5.2), QPointF(6.8, -8.2), QPointF(6.4, -2.0)])
        p.drawPolygon(left_wing)
        p.drawPolygon(right_wing)
        p.setBrush(QColor("#FFE27A"))
        p.drawEllipse(QPointF(0.0, -5.2), 2.1, 2.1)

        # ---- Floating pixel pink cheer heart when typing rapidly! ----
        if not is_sleepy and typing_energy > 0.35:
            phase = (anim_time * 1.4) % 1.0
            ha = int(math.sin(phase * math.pi) * 235)
            draw_pixel_heart(p, 11.5 + math.sin(phase * 6.0) * 2.5, -34.0 - phase * 10.0, 1.15, QColor(255, 58, 134, ha))

        p.restore()

    def status_settings_btn_rect(self) -> QRectF:
        """Logical rect of the clickable gear settings button in the status window title bar."""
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
        anim_time: float = 0.0,
        typing_energy: float = 0.0,
    ) -> None:
        """Draw the floating status window (Classic Win95 or Streamer 'LIVE Rabbit-Ear' style!)."""
        rect = QRectF(78.0, 134.0, 96.0, 72.0)
        is_live = (theme.win_style == "live_rabbit")

        p.setPen(Qt.NoPen)
        p.setBrush(QColor(18, 26, 40, 58))
        p.drawRoundedRect(rect.translated(3.0, 4.0), 6.0, 6.0)

        # Signature Twin Hot-Pink Rabbit Ears sprouting from top-left of LIVE stream window!
        if is_live:
            p.save()
            ear_c = theme.win_title_l
            p.setBrush(ear_c)
            p.setPen(QPen(theme.outline, 2.2, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
            # Left tilted rabbit ear
            p.save()
            p.translate(rect.x() + 13.0, rect.y() + 2.0)
            p.rotate(-18.0)
            p.drawRoundedRect(QRectF(-4.2, -14.5, 8.4, 16.5), 4.2, 4.2)
            p.setPen(Qt.NoPen)
            p.setBrush(QColor("#FFC2DC"))
            p.drawRoundedRect(QRectF(-1.9, -11.5, 3.8, 9.5), 1.9, 1.9)
            p.restore()
            # Right tilted rabbit ear
            p.save()
            p.translate(rect.x() + 25.0, rect.y() + 2.0)
            p.rotate(10.0)
            p.setBrush(ear_c)
            p.setPen(QPen(theme.outline, 2.2, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
            p.drawRoundedRect(QRectF(-4.2, -16.0, 8.4, 18.0), 4.2, 4.2)
            p.setPen(Qt.NoPen)
            p.setBrush(QColor("#FFC2DC"))
            p.drawRoundedRect(QRectF(-1.9, -12.8, 3.8, 10.5), 1.9, 1.9)
            p.restore()
            p.restore()

        p.setBrush(QColor("#1E1A2A") if is_live else QColor("#ECEEF2"))
        p.setPen(QPen(theme.outline, 2.4))
        p.drawRoundedRect(rect, 6.0 if is_live else 5.0, 6.0 if is_live else 5.0)

        title_h = 18.0
        title_rect = QRectF(rect.x() + 1.2, rect.y() + 1.2, rect.width() - 2.4, title_h)
        t_path = QPainterPath()
        t_path.addRoundedRect(title_rect, 4.4 if is_live else 3.8, 4.4 if is_live else 3.8)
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

        title_font = QFont("Microsoft JhengHei UI", 7.8 if is_live else 8, QFont.Bold)
        p.setFont(title_font)
        if is_live:
            # Blinking crimson-white LIVE broadcast dot!
            blink_on = (math.sin(anim_time * 5.2) > -0.25) or is_typing
            dot_c = QColor("#FFFFFF") if blink_on else QColor(255, 255, 255, 110)
            p.setPen(Qt.NoPen)
            p.setBrush(QColor("#FF1A4B"))
            p.drawEllipse(QPointF(rect.x() + 9.5, rect.y() + 10.2), 3.6, 3.6)
            p.setBrush(dot_c)
            p.drawEllipse(QPointF(rect.x() + 9.5, rect.y() + 10.2), 2.0, 2.0)

            p.setPen(QColor("#FFFFFF"))
            mode_text = "LIVE 連擊" if is_typing else "LIVE 待機"
            p.drawText(
                QRectF(rect.x() + 15.5, rect.y() + 1.5, rect.width() - 36.0, title_h),
                Qt.AlignVCenter | Qt.AlignLeft,
                mode_text,
            )
        else:
            p.setPen(QColor("#1A2636"))
            mode_text = "打字中" if is_typing else "操作中"
            p.drawText(
                QRectF(rect.x() + 6.0, rect.y() + 1.5, rect.width() - 28.0, title_h),
                Qt.AlignVCenter | Qt.AlignLeft,
                mode_text,
            )

        # Clickable Settings Gear Button on title bar right!
        btn_r = self.status_settings_btn_rect()
        if is_live:
            p.setBrush(QColor("#FFFFFF") if gear_hovered else QColor("#282038"))
            p.setPen(QPen(QColor("#52F0FF") if gear_hovered else theme.outline, 1.3))
        else:
            p.setBrush(QColor("#FFFFFF") if gear_hovered else QColor("#E4F1FC"))
            p.setPen(QPen(theme.outline, 1.3))
        p.drawRoundedRect(btn_r, 3.0, 3.0)
        gear_font = QFont("Segoe UI Symbol", 8, QFont.Bold)
        p.setFont(gear_font)
        if is_live:
            p.setPen(QColor("#FF2E7A") if gear_hovered else QColor("#FFFFFF"))
        else:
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
                p.setBrush(theme.mouse_right_active)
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

            p.setBrush(QColor("#482848") if is_live else QColor("#C2CBD6"))
            p.setPen(QPen(theme.outline, 1.9))
            p.drawRoundedRect(cap_rect.translated(0.0, 2.6 - key_bounce * 1.4), 5.0, 5.0)

            if is_live:
                top_color = QColor("#FF4B8E") if key_bounce > 0.25 else QColor("#2D253E")
                p.setBrush(top_color)
                p.setPen(QPen(QColor("#52F0FF") if key_bounce > 0.25 else QColor("#FF5C98"), 1.6))
                p.drawRoundedRect(cap_rect, 5.0, 5.0)
                text_c = QColor("#FFFFFF")
            else:
                top_color = QColor("#E4F5FF") if key_bounce > 0.25 else QColor("#FFFFFF")
                p.setBrush(top_color)
                p.setPen(QPen(theme.outline, 1.9))
                p.drawRoundedRect(cap_rect, 5.0, 5.0)
                text_c = QColor("#1E2430")

            font_sz = 11 if len(label) <= 2 else (9 if len(label) <= 4 else 8)
            cap_font = QFont("Segoe UI", font_sz, QFont.Bold)
            p.setFont(cap_font)
            p.setPen(text_c)
            p.drawText(cap_rect, Qt.AlignCenter, label)

        bot_rect = QRectF(rect.x() + 4.0, rect.bottom() - 15.5, rect.width() - 8.0, 13.5)
        bot_font = QFont("Microsoft JhengHei UI", 7, QFont.DemiBold)
        p.setFont(bot_font)
        p.setPen(QColor("#B9C4E4") if is_live else QColor("#4F5B6B"))

        if is_typing and recent_keys:
            ticker = " · ".join(k[:4] for k in recent_keys[-5:])
            p.drawText(bot_rect, Qt.AlignCenter, ticker)
        else:
            p.drawText(bot_rect, Qt.AlignCenter, f"今日 {today_keys:,} 鍵")

        # Cute floating pixel pink heart beside LIVE window during energetic typing!
        if is_live and typing_energy > 0.30:
            ph = (anim_time * 1.6) % 1.0
            a = int(math.sin(ph * math.pi) * 235)
            draw_pixel_heart(p, rect.x() + 4.0, rect.y() - 6.0 - ph * 9.0, 1.25, QColor(255, 58, 138, a))
            if typing_energy > 0.55:
                draw_pixel_heart(p, rect.right() - 4.0, rect.y() - 4.0 - ((ph + 0.45) % 1.0) * 8.0, 1.0, QColor(56, 238, 255, a))
