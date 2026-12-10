from __future__ import annotations

import json
import math
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import (
    QBrush,
    QColor,
    QFont,
    QImage,
    QPainter,
    QPainterPath,
    QPen,
    QPixmap,
    QPolygonF,
    QRadialGradient,
    QTransform,
)

from config import CUSTOM_SKINS_DIR, EXTERNAL_SKINS_DIR, SKINS_DIR
from desk_renderer import DeskTheme, draw_pixel_heart


@dataclass
class PetAnimState:
    time: float = 0.0
    breath: float = 0.0           # [-1..1]
    gaze_x: float = 0.0           # [-1..1] (-1 = viewer-left, +1 = viewer-right)
    gaze_y: float = 0.0           # [-1..1] (-1 = up, +1 = down)
    head_rot: float = 0.0         # degrees
    head_dx: float = 0.0          # pixels
    head_dy: float = 0.0          # pixels
    blink: float = 0.0            # [0..1] 0=open, 1=closed
    typing_energy: float = 0.0    # [0..1]
    typing_bounce: float = 0.0    # [0..1] brief impulse on keypress
    is_sleepy: bool = False
    right_hand_pos: QPointF = None  # viewer-left arm (mouse / right-side keys)
    left_hand_pos: QPointF = None   # viewer-right arm (WASD / left-side keys)
    right_hand_press: float = 0.0   # [0..1]
    left_hand_press: float = 0.0    # [0..1]
    right_on_mouse: bool = True
    desk_y: float = 248.0
    # Live2D 2nd-order spring physics channels (driven smoothly at 60 FPS in pet_window)
    hair_sway_x: float = 0.0        # [-1.5..1.5] front bangs pendulum horizontal lag
    hair_sway_y: float = 0.0        # [-1.5..1.5] front bangs vertical bounce lag
    back_hair_sway: float = 0.0     # [-1.5..1.5] slower back-hair inertia sway
    ahoge_rot: float = 0.0          # degrees — bouncy top cowlick / crown accessory spring
    cape_sway: float = 0.0          # [-1.5..1.5] flowing cape / cloak cloth inertia
    eye_bounce: float = 0.0         # [-1..1] subtle Live2D eye-open glossy micro-bounce

    def __post_init__(self) -> None:
        if self.right_hand_pos is None:
            self.right_hand_pos = QPointF(132.0, 286.0)
        if self.left_hand_pos is None:
            self.left_hand_pos = QPointF(345.0, 282.0)


def _draw_chibi_hand(
    p: QPainter,
    pos: QPointF,
    angle_rad: float,
    is_viewer_left: bool,
    skin_color: QColor,
    outline_color: QColor,
    glove_color: Optional[QColor] = None,
    glove_accent: Optional[QColor] = None,
    scale: float = 1.0,
    press_squash: float = 0.0,
) -> None:
    """
    Draw an adorable anime chibi hand (rounded palm + tucked inner thumb + soft curled fingertips),
    optionally wearing a sleek fingerless glove with warm-skin fingertips peeking out!
    """
    p.save()
    p.translate(pos)
    p.rotate(math.degrees(angle_rad))
    # Mirror Y so the cute little thumb always faces INWARD (toward center of keyboard)
    thumb_sign = -1.0 if is_viewer_left else 1.0
    sx = scale * (1.0 + press_squash * 0.12)
    sy = scale * (1.0 - press_squash * 0.06)
    p.scale(sx, sy * thumb_sign)

    # Soft grounded shadow directly beneath hand on keyboard/mouse
    p.setPen(Qt.NoPen)
    p.setBrush(QColor(15, 22, 36, 72))
    p.drawEllipse(QPointF(2.5, 2.5 * thumb_sign), 11.5, 9.2)

    # Sculpted chibi hand silhouette (pointing along +X, thumb tucked on +Y inner side)
    hand_path = QPainterPath()
    hand_path.moveTo(-8.5, -6.5)
    # Outer edge of palm -> rounded fingertips
    hand_path.cubicTo(-1.0, -9.2, 8.0, -8.5, 11.2, -3.5)
    # Soft curved fingertip cushion
    hand_path.cubicTo(13.2, -0.5, 12.6, 4.5, 8.8, 6.6)
    # Transition to cute small tucked inner thumb
    hand_path.cubicTo(6.2, 7.6, 5.2, 6.2, 4.4, 7.6)
    hand_path.cubicTo(2.8, 10.4, -2.5, 10.2, -4.5, 7.2)
    # Inner wrist base
    hand_path.cubicTo(-6.2, 6.5, -8.2, 5.8, -8.8, 3.8)
    hand_path.closeSubpath()

    # Fill base skin
    p.setBrush(skin_color)
    p.setPen(Qt.NoPen)
    p.drawPath(hand_path)

    if glove_color is not None:
        # Fingerless glove covering wrist & back of palm, leaving cute skin fingertips & thumb tip peeking!
        p.save()
        p.setClipPath(hand_path)
        glove_path = QPainterPath()
        glove_path.moveTo(-11.0, -11.0)
        glove_path.lineTo(4.2, -11.0)
        glove_path.quadTo(6.8, -1.0, 3.5, 5.5)
        glove_path.quadTo(0.8, 6.8, -1.2, 11.0)
        glove_path.lineTo(-11.0, 11.0)
        glove_path.closeSubpath()
        p.setBrush(glove_color)
        p.setPen(QPen(outline_color, 2.0))
        p.drawPath(glove_path)
        # Subtle highlight & golden diamond emblem on back of fingerless glove
        if glove_accent is not None:
            p.setPen(Qt.NoPen)
            p.setBrush(glove_accent)
            diamond = QPolygonF([
                QPointF(-2.5, -3.2),
                QPointF(0.2, -0.8),
                QPointF(-2.5, 1.6),
                QPointF(-5.2, -0.8),
            ])
            p.drawPolygon(diamond)
        p.restore()
    else:
        # Subtle rosy knuckle blush on bare chibi hand
        p.save()
        p.setClipPath(hand_path)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(255, 170, 175, 65))
        p.drawEllipse(QPointF(5.5, -1.0), 5.0, 5.2)
        p.restore()

    # Crisp dark ink outline around hand + tiny dainty finger-crease accent
    p.setBrush(Qt.NoBrush)
    p.setPen(QPen(outline_color, 2.5, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
    p.drawPath(hand_path)
    p.setPen(QPen(outline_color, 1.6, Qt.SolidLine, Qt.RoundCap))
    p.drawLine(QPointF(7.2, -2.5), QPointF(10.8, -1.8))
    p.drawLine(QPointF(6.8, 1.8), QPointF(10.3, 2.4))

    p.restore()


def draw_chibi_anime_arm(
    p: QPainter,
    shoulder: QPointF,
    target: QPointF,
    is_viewer_left: bool,
    sleeve_color: QColor,
    cuff_color: QColor,
    cuff_trim: QColor,
    skin_color: QColor,
    outline_color: QColor,
    glove_color: Optional[QColor] = None,
    glove_accent: Optional[QColor] = None,
    press_squash: float = 0.0,
) -> None:
    """
    Draw a short, stylish flared anime chibi coat sleeve (emerging cleanly from outer shoulder
    with natural bent elbow & open layered cuff) + sculpted chibi hand resting on the keys/mouse.
    """
    # Small downward press bounce onto keycap
    hand_pos = QPointF(target.x(), target.y() + press_squash * 2.2)

    dx = hand_pos.x() - shoulder.x()
    dy = hand_pos.y() - shoulder.y()
    dist = max(1.0, math.hypot(dx, dy))

    # Wrist sits just behind the sculpted chibi hand
    ux, uy = dx / dist, dy / dist
    wrist = QPointF(hand_pos.x() - ux * 8.0, hand_pos.y() - uy * 8.0)

    # Natural relaxed arm bend (hangs smoothly from under shoulder, ZERO weird outward splay / 外八!)
    wdx = wrist.x() - shoulder.x()
    wdy = wrist.y() - shoulder.y()
    out_sign = -1.0 if is_viewer_left else 1.0
    # Gentle natural elbow near outer flank, never bowed way out like crab claws
    elbow = QPointF(
        shoulder.x() + wdx * 0.38 + out_sign * 3.5,
        shoulder.y() + wdy * 0.56 + 3.0,
    )

    # Sample smooth quadratic curve from shoulder -> elbow -> wrist for flared anime sleeve
    steps = 14
    pts: List[QPointF] = []
    for i in range(steps + 1):
        t = i / steps
        mt = 1.0 - t
        x = mt * mt * shoulder.x() + 2 * mt * t * elbow.x() + t * t * wrist.x()
        y = mt * mt * shoulder.y() + 2 * mt * t * elbow.y() + t * t * wrist.y()
        pts.append(QPointF(x, y))

    left_edge: List[QPointF] = []
    right_edge: List[QPointF] = []
    for i, pt in enumerate(pts):
        t = i / steps
        p_prev = pts[max(0, i - 1)]
        p_next = pts[min(steps, i + 1)]
        tx = p_next.x() - p_prev.x()
        ty = p_next.y() - p_prev.y()
        tl = max(1e-4, math.hypot(tx, ty))
        nx, ny = -ty / tl, tx / tl
        # Cozy sleeve emerging smoothly from inside shoulder armor (8.8px -> 12.2px flared cuff)
        half_w = 8.8 + 3.4 * (t ** 1.1)
        left_edge.append(QPointF(pt.x() + nx * half_w, pt.y() + ny * half_w))
        right_edge.append(QPointF(pt.x() - nx * half_w, pt.y() - ny * half_w))

    # Wrist sleeve tangent angle
    end_tan = pts[-1] - pts[-2]
    end_ang = math.atan2(end_tan.y(), end_tan.x())
    # CRITICAL: Blend hand angle 75% toward straight-forward (+90° down onto keys/mouse) -> ZERO 外八!
    fwd_ang = math.pi * 0.5
    ang_diff = math.atan2(math.sin(end_ang - fwd_ang), math.cos(end_ang - fwd_ang))
    hand_ang = fwd_ang + ang_diff * 0.28

    # 1. Draw subtle grounded drop shadow under forearm sleeve (only near keyboard/desk)
    shadow_path = QPainterPath()
    shadow_path.moveTo(left_edge[4] + QPointF(0.0, 4.0))
    for pt in left_edge[5:]:
        shadow_path.lineTo(pt + QPointF(0.0, 4.0))
    for pt in reversed(right_edge[4:]):
        shadow_path.lineTo(pt + QPointF(0.0, 4.0))
    shadow_path.closeSubpath()
    p.setPen(Qt.NoPen)
    p.setBrush(QColor(15, 22, 36, 40))
    p.drawPath(shadow_path)

    # 2. Sleeve silhouette
    sleeve_path = QPainterPath()
    sleeve_path.moveTo(left_edge[0])
    for pt in left_edge[1:]:
        sleeve_path.lineTo(pt)
    cuff_mid = wrist + QPointF(math.cos(end_ang) * 2.5, math.sin(end_ang) * 2.5)
    sleeve_path.quadTo(cuff_mid, right_edge[-1])
    for pt in reversed(right_edge[:-1]):
        sleeve_path.lineTo(pt)
    sleeve_path.closeSubpath()

    # Dark inner cuff hollow behind hand
    p.save()
    p.translate(wrist)
    p.rotate(math.degrees(end_ang))
    p.setPen(Qt.NoPen)
    p.setBrush(QColor(28, 32, 44))
    p.drawEllipse(QPointF(0.0, 0.0), 4.2, 10.0)
    p.restore()

    # Draw the cute forward-oriented chibi hand emerging cleanly from the cuff!
    _draw_chibi_hand(
        p,
        pos=hand_pos,
        angle_rad=hand_ang,
        is_viewer_left=is_viewer_left,
        skin_color=skin_color,
        outline_color=outline_color,
        glove_color=glove_color,
        glove_accent=glove_accent,
        scale=1.12,
        press_squash=press_squash,
    )

    # 3. Draw sleeve body ON TOP of wrist seam so hand truly comes out of the sleeve!
    p.setPen(Qt.NoPen)
    p.setBrush(sleeve_color)
    p.drawPath(sleeve_path)

    # Cel-shaded underside fold + layered royal cuff band clipped cleanly inside sleeve
    p.save()
    p.setClipPath(sleeve_path)
    shade_c = QColor(sleeve_color).darker(112)
    shade_side = right_edge if is_viewer_left else left_edge
    sp = QPainterPath()
    sp.moveTo(shade_side[0])
    for pt in shade_side[1:]:
        sp.lineTo(pt)
    p.setPen(QPen(shade_c, 7.0, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
    p.setBrush(Qt.NoBrush)
    p.drawPath(sp)

    # Layered cuff band near wrist
    p.translate(wrist)
    p.rotate(math.degrees(end_ang))
    p.setPen(QPen(outline_color, 2.0))
    p.setBrush(cuff_color)
    p.drawRect(QRectF(-10.5, -14.0, 14.0, 28.0))
    p.setPen(QPen(cuff_trim, 2.2))
    p.drawLine(QPointF(-6.2, -13.0), QPointF(-6.2, 13.0))
    p.drawLine(QPointF(-2.2, -13.0), QPointF(-2.2, 13.0))
    p.restore()

    # Crisp dark ink outline on sides & cuff rim ONLY (seamless open shoulder root!)
    out_path = QPainterPath()
    out_path.moveTo(left_edge[1])
    for pt in left_edge[2:]:
        out_path.lineTo(pt)
    out_path.quadTo(cuff_mid, right_edge[-1])
    for pt in reversed(right_edge[1:-1]):
        out_path.lineTo(pt)
    p.setBrush(Qt.NoBrush)
    p.setPen(QPen(outline_color, 2.8, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
    p.drawPath(out_path)

    # Cute tiny Bongo-Cat tap impact sparkles when pressing a key!
    if press_squash > 0.35:
        a = int(min(1.0, (press_squash - 0.35) / 0.65) * 220)
        p.setPen(QPen(QColor(255, 255, 255, a), 2.0, Qt.SolidLine, Qt.RoundCap))
        for deg in (-35.0, 0.0, 35.0):
            rad = end_ang + math.radians(deg)
            r1 = 13.5
            r2 = 17.5
            p.drawLine(
                QPointF(hand_pos.x() + math.cos(rad) * r1, hand_pos.y() + math.sin(rad) * r1),
                QPointF(hand_pos.x() + math.cos(rad) * r2, hand_pos.y() + math.sin(rad) * r2),
            )


def draw_chubby_animal_paw(
    p: QPainter,
    shoulder: QPointF,
    target: QPointF,
    is_viewer_left: bool,
    paw_color: QColor,
    outline_color: QColor,
    press_squash: float = 0.0,
    is_wing: bool = False,
    tip_color: Optional[QColor] = None,
) -> None:
    """
    Draw a short, plump, squishy Bongo-Cat/Capoo-style mochi paw (or cute chick wing-flipper!)
    emerging seamlessly from the animal's round chubby side with cute paw-toe creases.
    """
    tip = QPointF(target.x(), target.y() + press_squash * 2.5)
    dx = tip.x() - shoulder.x()
    dy = tip.y() - shoulder.y()
    dist = max(1.0, math.hypot(dx, dy))

    # Gentle natural forward curve (no awkward outward splay!)
    ctrl = QPointF(
        shoulder.x() + dx * 0.42 + (-1.0 if is_viewer_left else 1.0) * 3.0,
        shoulder.y() + dy * 0.58 + 2.0,
    )

    steps = 14
    pts: List[QPointF] = []
    for i in range(steps + 1):
        t = i / steps
        mt = 1.0 - t
        pts.append(QPointF(
            mt * mt * shoulder.x() + 2 * mt * t * ctrl.x() + t * t * tip.x(),
            mt * mt * shoulder.y() + 2 * mt * t * ctrl.y() + t * t * tip.y(),
        ))

    left_edge: List[QPointF] = []
    right_edge: List[QPointF] = []
    for i, pt in enumerate(pts):
        t = i / steps
        p_prev = pts[max(0, i - 1)]
        p_next = pts[min(steps, i + 1)]
        tx, ty = p_next.x() - p_prev.x(), p_next.y() - p_prev.y()
        tl = max(1e-4, math.hypot(tx, ty))
        nx, ny = -ty / tl, tx / tl
        # Plump mochi proportions: cozy wide shoulder smoothly tapering to chubby rounded paw tip!
        if is_wing:
            # Plump teardrop wing: bulges gently in middle, softly rounded tip
            half_w = 12.0 + 3.0 * math.sin(t * math.pi) - 2.2 * t
        else:
            half_w = 13.5 - 2.0 * t + press_squash * 1.4 * t
        left_edge.append(QPointF(pt.x() + nx * half_w, pt.y() + ny * half_w))
        right_edge.append(QPointF(pt.x() - nx * half_w, pt.y() - ny * half_w))

    end_tan = pts[-1] - pts[-2]
    end_ang = math.atan2(end_tan.y(), end_tan.x())
    tip_r = (10.2 if is_wing else 11.6) + press_squash * 1.2

    fill_path = QPainterPath()
    fill_path.moveTo(left_edge[0])
    for pt in left_edge[1:]:
        fill_path.lineTo(pt)
    for k in range(1, 9):
        a = end_ang + math.pi * 0.5 - (math.pi * k / 8.0)
        fill_path.lineTo(QPointF(tip.x() + math.cos(a) * tip_r, tip.y() + math.sin(a) * tip_r))
    for pt in reversed(right_edge):
        fill_path.lineTo(pt)
    fill_path.closeSubpath()

    # Soft drop shadow under paw on keyboard
    p.setPen(Qt.NoPen)
    p.setBrush(QColor(15, 22, 36, 48))
    p.drawPath(fill_path.translated(0.0, 4.0))

    # Main chubby paw fill
    p.setBrush(paw_color)
    p.drawPath(fill_path)

    # Subtle underside cartoon shading + optional cute white mitten/sock tip!
    p.save()
    p.setClipPath(fill_path)
    if tip_color is not None:
        p.setPen(Qt.NoPen)
        p.setBrush(tip_color)
        p.drawEllipse(tip, tip_r * 1.45, tip_r * 1.45)
    shade_c = QColor(paw_color).darker(109)
    shade_side = right_edge if is_viewer_left else left_edge
    sp = QPainterPath()
    sp.moveTo(shade_side[0])
    for pt in shade_side[1:]:
        sp.lineTo(pt)
    p.setPen(QPen(shade_c, 7.5, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
    p.setBrush(Qt.NoBrush)
    p.drawPath(sp)
    p.restore()

    # Seamless outline (open at body shoulder join!)
    out_path = QPainterPath()
    out_path.moveTo(left_edge[1])
    for pt in left_edge[2:]:
        out_path.lineTo(pt)
    for k in range(1, 9):
        a = end_ang + math.pi * 0.5 - (math.pi * k / 8.0)
        out_path.lineTo(QPointF(tip.x() + math.cos(a) * tip_r, tip.y() + math.sin(a) * tip_r))
    for pt in reversed(right_edge[1:]):
        out_path.lineTo(pt)
    p.setBrush(Qt.NoBrush)
    p.setPen(QPen(outline_color, 3.3, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
    p.drawPath(out_path)

    # Cute tiny paw-toe marks (or soft feather ticks for chick!) at the paw tip
    p.save()
    p.translate(tip)
    p.rotate(math.degrees(end_ang))
    p.setPen(QPen(outline_color, 2.0, Qt.SolidLine, Qt.RoundCap))
    if not is_wing:
        p.drawLine(QPointF(tip_r * 0.45, -3.5), QPointF(tip_r * 0.85, -3.2))
        p.drawLine(QPointF(tip_r * 0.45, 3.5), QPointF(tip_r * 0.85, 3.2))
    p.restore()


def draw_bird_claw_arm(
    p: QPainter,
    hip: QPointF,
    target: QPointF,
    is_viewer_left: bool,
    leg_color: QColor,
    claw_color: QColor,
    fluff_color: QColor,
    outline_color: QColor,
    press_squash: float = 0.0,
) -> None:
    """
    Draw an adorable chibi parrot leg & 3-toed pink bird foot (雞爪!) reaching from
    fluffy belly feathers onto the keyboard keys or mouse, with tiny dark curved mini-claws!
    """
    foot_pos = QPointF(target.x(), target.y() + press_squash * 2.2)
    dx = foot_pos.x() - hip.x()
    dy = foot_pos.y() - hip.y()
    dist = max(1.0, math.hypot(dx, dy))

    # Gentle natural forward leg curve (no outward splay)
    ctrl = QPointF(
        hip.x() + dx * 0.44 + (-1.0 if is_viewer_left else 1.0) * 2.5,
        hip.y() + dy * 0.52 + 2.5,
    )

    # Ankle sits just slightly behind the spread 3-toed bird foot
    ux, uy = dx / dist, dy / dist
    ankle = QPointF(foot_pos.x() - ux * 5.0, foot_pos.y() - uy * 5.0)

    # 1. Soft drop shadow under leg & spread toes on keyboard/mouse
    p.setPen(Qt.NoPen)
    p.setBrush(QColor(15, 22, 36, 52))
    p.drawEllipse(QPointF(foot_pos.x() + 1.0, foot_pos.y() + 4.5), 13.0, 8.5)

    # 2. Cute slender pinkish bird leg (dark outline + warm pink fill + subtle scale rings)
    leg_path = QPainterPath()
    leg_path.moveTo(hip)
    leg_path.quadTo(ctrl, ankle)

    p.setBrush(Qt.NoBrush)
    p.setPen(QPen(outline_color, 11.4, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
    p.drawPath(leg_path)
    p.setPen(QPen(leg_color, 6.4, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
    p.drawPath(leg_path)

    # Tiny subtle ankle/leg scale lines
    p.setPen(QPen(QColor(leg_color).darker(122), 1.3, Qt.SolidLine, Qt.RoundCap))
    for t in (0.42, 0.62, 0.80):
        pt = leg_path.pointAtPercent(t)
        ang = math.radians(-leg_path.angleAtPercent(t) + 90.0)
        p.drawLine(
            QPointF(pt.x() - math.cos(ang) * 2.4, pt.y() - math.sin(ang) * 2.4),
            QPointF(pt.x() + math.cos(ang) * 2.4, pt.y() + math.sin(ang) * 2.4),
        )

    # 3. Fluffy feather thigh cuff right where the leg emerges from the parrot's round belly!
    p.setBrush(fluff_color)
    p.setPen(QPen(outline_color, 2.4))
    p.drawEllipse(hip, 9.5, 7.5)
    # Blend upper half of fluff cleanly into belly
    p.setPen(Qt.NoPen)
    p.drawEllipse(QPointF(hip.x(), hip.y() - 3.0), 9.0, 6.0)

    # 4. Cute 3-toed chibi bird foot (雞爪) oriented naturally forward (+90° down onto keys/mouse!)
    end_ang = math.atan2(foot_pos.y() - ctrl.y(), foot_pos.x() - ctrl.x())
    fwd_ang = math.pi * 0.5
    ang_diff = math.atan2(math.sin(end_ang - fwd_ang), math.cos(end_ang - fwd_ang))
    foot_ang = fwd_ang + ang_diff * 0.25

    p.save()
    p.translate(ankle)
    p.rotate(math.degrees(foot_ang))
    splay = 1.0 + press_squash * 0.14
    p.scale(1.0 + press_squash * 0.08, splay)

    # 3 adorable spread toes: (angle_deg, length, thickness)
    toes = [
        (-34.0, 13.5, 4.6),   # outer/side toe
        (0.0,   16.5, 5.0),   # middle longest toe
        (34.0,  13.5, 4.6),   # inner/side toe
    ]

    # First draw tiny sharp-cute dark curved claws at the tip of each toe
    for deg, length, _thick in toes:
        rad = math.radians(deg)
        tx = math.cos(rad) * (length + 1.0)
        ty = math.sin(rad) * (length + 1.0)
        cx = math.cos(rad) * (length + 4.8)
        cy = math.sin(rad) * (length + 4.8)
        p.setPen(QPen(claw_color, 2.6, Qt.SolidLine, Qt.RoundCap))
        p.drawLine(QPointF(tx, ty), QPointF(cx, cy))

    # Draw dark outlines of all 3 toes + central foot pad together (merged silhouette!)
    p.setBrush(Qt.NoBrush)
    for deg, length, thick in toes:
        rad = math.radians(deg)
        p.setPen(QPen(outline_color, thick + 4.6, Qt.SolidLine, Qt.RoundCap))
        p.drawLine(QPointF(0.0, 0.0), QPointF(math.cos(rad) * length, math.sin(rad) * length))
    p.setPen(QPen(outline_color, 2.4))
    p.setBrush(leg_color)
    p.drawEllipse(QPointF(0.0, 0.0), 5.6, 5.2)

    # Draw soft pink inner fill of all 3 toes (seamless over foot pad!)
    for deg, length, thick in toes:
        rad = math.radians(deg)
        p.setPen(QPen(leg_color, thick, Qt.SolidLine, Qt.RoundCap))
        p.drawLine(QPointF(0.0, 0.0), QPointF(math.cos(rad) * length, math.sin(rad) * length))

    # Tiny cute knuckle-crease dots on toes
    p.setPen(QPen(QColor(leg_color).darker(120), 1.1, Qt.SolidLine, Qt.RoundCap))
    for deg, length, _thick in toes:
        rad = math.radians(deg)
        mx, my = math.cos(rad) * (length * 0.56), math.sin(rad) * (length * 0.56)
        px_t, py_t = -math.sin(rad) * 1.8, math.cos(rad) * 1.8
        p.drawLine(QPointF(mx - px_t, my - py_t), QPointF(mx + px_t, my + py_t))

    # Cute Bongo tap sparks when bird claw slams a key!
    if press_squash > 0.38:
        a = int(min(1.0, (press_squash - 0.38) / 0.62) * 215)
        p.setPen(QPen(QColor(255, 255, 255, a), 1.9, Qt.SolidLine, Qt.RoundCap))
        for deg in (-42.0, 0.0, 42.0):
            rad = math.radians(deg)
            p.drawLine(
                QPointF(math.cos(rad) * 20.0, math.sin(rad) * 20.0),
                QPointF(math.cos(rad) * 24.0, math.sin(rad) * 24.0),
            )

    p.restore()


def draw_sleepy_zzz(p: QPainter, x: float, y: float, t: float, outline: QColor) -> None:
    """Cute floating Zzz animation when the user is idle."""
    p.save()
    for i in range(3):
        phase = (t * 0.75 + i * 0.33) % 1.0
        zx = x + i * 11.0 + math.sin(phase * math.pi * 2.0) * 4.0
        zy = y - phase * 26.0
        alpha = int(255 * math.sin(phase * math.pi))
        size = 8 + i * 2
        font = QFont("Segoe UI", size, QFont.Black)
        p.setFont(font)
        p.setPen(QColor(outline.red(), outline.green(), outline.blue(), alpha))
        p.drawText(QPointF(zx + 1.2, zy + 1.2), "Z")
        p.setPen(QColor(125, 200, 255, alpha))
        p.drawText(QPointF(zx, zy), "Z")
    p.restore()


def draw_sparkle(p: QPainter, cx: float, cy: float, size: float, color: QColor) -> None:
    """4-point anime star sparkle."""
    path = QPainterPath()
    r_in = size * 0.26
    for i in range(8):
        ang = i * math.pi / 4.0
        r = size if i % 2 == 0 else r_in
        pt = QPointF(cx + math.cos(ang) * r, cy + math.sin(ang) * r)
        if i == 0:
            path.moveTo(pt)
        else:
            path.lineTo(pt)
    path.closeSubpath()
    p.setPen(Qt.NoPen)
    p.setBrush(color)
    p.drawPath(path)


class BaseSkin:
    skin_id: str = "base"
    display_name: str = "Base"
    category: str = "animal"  # "anime" | "animal" | "custom"

    def desk_theme(self) -> DeskTheme:
        return DeskTheme()

    def head_center(self) -> QPointF:
        return QPointF(292.0, 128.0)

    def draw_back_and_body(self, p: QPainter, state: PetAnimState) -> None:
        raise NotImplementedError

    def draw_body_overlay(self, p: QPainter, state: PetAnimState) -> None:
        """Foreground shoulder armor / torso overlap drawn ON TOP of arm roots for 100% seamless connection."""
        pass

    def draw_head(self, p: QPainter, state: PetAnimState) -> None:
        raise NotImplementedError

    def draw_arms(self, p: QPainter, state: PetAnimState) -> None:
        raise NotImplementedError


class SpriteChibiSkin(BaseSkin):
    """
    Live2D-style 2.5D layered sprite skin (for modular community skin packs).
    Features separated iris tracking clipped to eye sockets, smooth bangs-preserved 3-stage blinking,
    2.5D head tilt/shift/perspective toward mouse cursor, breathing torso, and styled chibi arms.
    """

    def __init__(
        self,
        skin_id: str,
        display_name: str,
        skin_dir: Path,
        theme: DeskTheme,
        arm_style: dict,
        category: str = "anime",
    ) -> None:
        self.skin_id = skin_id
        self.display_name = display_name
        self.category = category
        self.skin_dir = skin_dir
        self._theme = theme
        self._arm_style = arm_style

        meta_path = skin_dir / "meta.json"
        self.meta: dict = json.loads(meta_path.read_text(encoding="utf-8")) if meta_path.exists() else {}
        self.rig: dict = self.meta.get("rig", {
            "head_scale": 0.34,
            "body_scale": 0.34,
            "body_cx": 292.0,
            "body_top_y": 138.0,
            "head_pivot_norm": [0.5, 0.88],
            "neck_attach": [292.0, 150.0],
            "shoulder_r": [254.0, 186.0],
            "shoulder_l": [332.0, 186.0],
            "base_tilt_deg": 0.0,
        })

        self.head_img = self._load_qimage(skin_dir / "head.png")
        self.head_closed_img = self._load_qimage(skin_dir / "head_closed.png")
        self.head_half_img = self._load_qimage(skin_dir / "head_half.png")
        self.body_img = self._load_qimage(skin_dir / "body.png")
        self.body_overlay_img = self._load_qimage(skin_dir / "body_overlay.png")
        self.sclera_img = self._load_qimage(skin_dir / "head_sclera.png")
        self.iris_left = self._load_qimage(skin_dir / "iris_left.png")
        self.iris_right = self._load_qimage(skin_dir / "iris_right.png")
        self.socket_left = self._load_qimage(skin_dir / "socket_left.png")
        self.socket_right = self._load_qimage(skin_dir / "socket_right.png")

        # Optional Live2D multi-layer pack (Z-depth parallax + spring physics!)
        self.l2d_cfg: dict = self.meta.get("live2d", {})
        l2d_dir = skin_dir / self.l2d_cfg.get("dir", "live2d")
        self.l2d_back_hair = self._load_qimage(l2d_dir / "back_hair.png")
        self.l2d_long_back_hair = self._load_qimage(l2d_dir / "long_back_hair.png")
        self.l2d_face_skin = self._load_qimage(l2d_dir / "face_skin.png")
        self.l2d_sclera_bg = self._load_qimage(l2d_dir / "face_sclera_bg.png")
        self.l2d_lashes_fg = self._load_qimage(l2d_dir / "face_lashes_fg.png")
        self.l2d_feat_sclera = self._load_qimage(l2d_dir / "face_features_sclera.png")
        self.l2d_feat_half = self._load_qimage(l2d_dir / "face_features_half.png")
        self.l2d_feat_closed = self._load_qimage(l2d_dir / "face_features_closed.png")
        self.l2d_feat_happy = self._load_qimage(l2d_dir / "face_features_happy.png")
        self.l2d_front_hair = self._load_qimage(l2d_dir / "front_hair.png")
        self.l2d_hair_shadow = self._load_qimage(l2d_dir / "front_hair_shadow.png")
        self.l2d_brows_fg = self._load_qimage(l2d_dir / "face_brows_fg.png")
        self.l2d_brows_happy = self._load_qimage(l2d_dir / "face_brows_happy.png")
        self.l2d_brows_closed = self._load_qimage(l2d_dir / "face_brows_closed.png")
        self.l2d_lashes_over = self._load_qimage(l2d_dir / "face_lashes_over.png")
        self.l2d_lashes_over_happy = self._load_qimage(l2d_dir / "face_lashes_over_happy.png")
        self.l2d_ahoge = self._load_qimage(l2d_dir / "ahoge.png")
        self.l2d_cape_back = self._load_qimage(l2d_dir / "cape_back.png")
        self.l2d_body_core = self._load_qimage(l2d_dir / "body_core.png")

        self.has_live2d = all(
            im is not None and not im.isNull()
            for im in (self.l2d_face_skin, self.l2d_feat_sclera, self.l2d_front_hair)
        )
        # Only use pre-blurred soft shadow image (never an unblurred sharp double-contour copy!)
        self._l2d_hair_shadow: Optional[QImage] = (
            self.l2d_hair_shadow
            if self.has_live2d and self.l2d_hair_shadow is not None and not self.l2d_hair_shadow.isNull()
            else None
        )

        self.has_live_eyes = all(
            im is not None and not im.isNull()
            for im in (self.sclera_img, self.iris_left, self.iris_right, self.socket_left, self.socket_right)
        ) and bool(self.meta.get("eyes"))

        # Reusable offscreen buffer for crisp real-time eye / Live2D face compositing (zero per-frame allocs!)
        if self.has_live_eyes or self.has_live2d:
            ref_im = self.l2d_face_skin if self.has_live2d else self.sclera_img
            self._head_buf = QImage(ref_im.size(), QImage.Format_ARGB32_Premultiplied)
            self._eye_buf = QImage(ref_im.size(), QImage.Format_ARGB32_Premultiplied)
            self._sock_l_alpha = self._alpha_mask_image(self.socket_left) if self.socket_left is not None else None
            self._sock_r_alpha = self._alpha_mask_image(self.socket_right) if self.socket_right is not None else None
        else:
            self._head_buf = None
            self._eye_buf = None
            self._sock_l_alpha = None
            self._sock_r_alpha = None

    @staticmethod
    def _make_tinted_shadow(src: QImage, tint: QColor) -> QImage:
        """Create a soft tinted alpha silhouette for dynamic Live2D hair cast-shadow on forehead."""
        out = QImage(src.size(), QImage.Format_ARGB32_Premultiplied)
        out.fill(Qt.transparent)
        sp = QPainter(out)
        sp.drawImage(0, 0, src)
        sp.setCompositionMode(QPainter.CompositionMode_SourceIn)
        sp.fillRect(out.rect(), tint)
        sp.end()
        return out

    @staticmethod
    def _load_qimage(path: Path) -> Optional[QImage]:
        if not path.exists():
            return None
        im = QImage(str(path))
        if im.isNull():
            return None
        return im.convertToFormat(QImage.Format_ARGB32_Premultiplied)

    @staticmethod
    def _alpha_mask_image(gray_img: QImage) -> QImage:
        """Convert a grayscale L mask image into an ARGB32 image whose alpha channel holds the mask."""
        g = gray_img.convertToFormat(QImage.Format_Grayscale8)
        w, h = g.width(), g.height()
        mask = QImage(w, h, QImage.Format_ARGB32_Premultiplied)
        mask.fill(Qt.white)
        mask.setAlphaChannel(g)
        return mask.convertToFormat(QImage.Format_ARGB32_Premultiplied)

    def desk_theme(self) -> DeskTheme:
        return self._theme

    def head_center(self) -> QPointF:
        nx, ny = self.rig["neck_attach"]
        return QPointF(nx, ny - 54.0)

    def _draw_body_image(self, p: QPainter, state: PetAnimState, img: Optional[QImage]) -> None:
        if img is None or img.isNull():
            return

        p.save()
        # Clip cleanly right at desk edge so coat/cape naturally sit behind keyboard!
        p.setClipRect(QRectF(0.0, 0.0, 520.0, state.desk_y + 1.5))

        bs = float(self.rig["body_scale"])
        bw = img.width() * bs
        bh = img.height() * bs
        cx = float(self.rig["body_cx"])
        top_y = float(self.rig["body_top_y"])

        # Gentle breathing & subtle lean toward mouse cursor
        breath_dy = state.breath * 1.6 - state.typing_bounce * 2.0
        lean_dx = state.gaze_x * 2.8
        lean_rot = state.gaze_x * 2.2
        scale_y = 1.0 + state.breath * 0.012 + state.typing_bounce * 0.014
        scale_x = 1.0 - state.breath * 0.006

        p.translate(cx + lean_dx, state.desk_y)
        p.rotate(lean_rot)
        p.scale(scale_x, scale_y)
        p.translate(-cx, -state.desk_y + breath_dy)

        p.setRenderHint(QPainter.SmoothPixmapTransform, True)
        p.drawImage(QRectF(cx - bw * 0.5, top_y, bw, bh), img)
        p.restore()

    def _draw_cape_back(self, p: QPainter, state: PetAnimState) -> None:
        if self.l2d_cape_back is None or self.l2d_cape_back.isNull():
            return
        p.save()
        p.setClipRect(QRectF(0.0, 0.0, 520.0, state.desk_y + 1.5))

        bs = float(self.rig["body_scale"])
        bw = self.l2d_cape_back.width() * bs
        bh = self.l2d_cape_back.height() * bs
        cx = float(self.rig["body_cx"])
        top_y = float(self.rig["body_top_y"])
        cp_x, cp_y = self.l2d_cfg.get("cape_pivot", [self.l2d_cape_back.width() * 0.5, 165.0])
        piv_x = (cx - bw * 0.5) + cp_x * bs
        piv_y = top_y + cp_y * bs

        # Live2D cloth counter-parallax & gentle breeze wave anchored at shoulder line!
        breath_dy = state.breath * 1.6 - state.typing_bounce * 1.8
        cape_dx = -state.gaze_x * 4.6 + state.cape_sway * 5.2
        cape_shear = state.cape_sway * 0.042 + math.sin(state.time * 2.0) * 0.014
        cape_rot = state.gaze_x * 1.1 + state.cape_sway * 2.4
        scale_y = 1.0 + state.breath * 0.018 + math.sin(state.time * 2.5) * 0.012

        p.translate(piv_x + cape_dx, piv_y + breath_dy)
        p.rotate(cape_rot)
        ct = QTransform()
        ct.scale(1.0 + abs(state.cape_sway) * 0.018, scale_y)
        ct.shear(cape_shear, 0.0)
        p.setTransform(ct, True)
        p.translate(-piv_x, -piv_y)

        p.setRenderHint(QPainter.SmoothPixmapTransform, True)
        p.drawImage(QRectF(cx - bw * 0.5, top_y, bw, bh), self.l2d_cape_back)
        p.restore()

    def _draw_long_back_hair(self, p: QPainter, state: PetAnimState) -> None:
        """
        Draw full-length back hair / long flowing twintails BEHIND body, arms, desk edge & UI
        while staying 100% locked to the head's 2.5D transform + back_hair_sway!
        """
        if self.l2d_long_back_hair is None or self.l2d_long_back_hair.isNull():
            return
        ref = self.l2d_face_skin if self.l2d_face_skin is not None else self.l2d_long_back_hair
        hs = float(self.rig["head_scale"])
        px_norm, py_norm = self.rig["head_pivot_norm"]
        nx, ny = self.rig["neck_attach"]
        base_tilt = float(self.rig.get("base_tilt_deg", 0.0))
        p_str = float(self.l2d_cfg.get("parallax", 1.0))

        breath_dy = state.breath * 2.2 - state.typing_bounce * 3.0
        p.save()
        # Clip cleanly right behind the desk horizon bar so long flowing twintails never poke below the desk!
        p.setClipRect(QRectF(0.0, 0.0, 520.0, state.desk_y - 1.0))

        p.translate(nx + state.head_dx, ny + state.head_dy + breath_dy)
        p.rotate(base_tilt + state.head_rot)
        yaw_squash_x = 1.0 - abs(state.gaze_x) * 0.048
        pitch_squash_y = 1.0 - abs(state.gaze_y) * 0.030
        shear_x = state.gaze_x * state.gaze_y * 0.036
        t25 = QTransform()
        t25.scale(yaw_squash_x, pitch_squash_y)
        t25.shear(shear_x, -state.gaze_x * 0.026)
        p.setTransform(t25, True)

        # Enter the EXACT same source head pixel space (with optional top-left offset for wider/taller long hair!)
        p.scale(hs, hs)
        p.translate(-ref.width() * px_norm, -ref.height() * py_norm)
        p.setRenderHint(QPainter.SmoothPixmapTransform, True)

        bh_px, bh_py = self.l2d_cfg.get("back_hair_pivot", [ref.width() * 0.5, ref.height() * 0.45])
        bh_scale = float(self.l2d_cfg.get("back_hair_sway_scale", 1.0))
        back_dx = (-state.gaze_x * 2.8 + state.back_hair_sway * 2.4) * p_str * bh_scale
        back_dy = (-state.gaze_y * 1.8 + state.hair_sway_y * 1.2) * p_str * bh_scale
        back_rot = state.back_hair_sway * 1.15 * bh_scale

        p.translate(bh_px + back_dx, bh_py + back_dy)
        p.rotate(back_rot)
        # Gentle breeze cloth-like bottom sway shear on long flowing hair!
        sw_t = QTransform()
        sw_t.shear(state.back_hair_sway * 0.022 + math.sin(state.time * 2.1) * 0.010, 0.0)
        p.setTransform(sw_t, True)
        p.translate(-bh_px, -bh_py)

        ox, oy = self.l2d_cfg.get("long_back_hair_offset", [0.0, 0.0])
        p.drawImage(QPointF(float(ox), float(oy)), self.l2d_long_back_hair)
        p.restore()

    def draw_back_and_body(self, p: QPainter, state: PetAnimState) -> None:
        if self.l2d_long_back_hair is not None:
            self._draw_long_back_hair(p, state)
        if self.l2d_cape_back is not None and self.l2d_body_core is not None:
            self._draw_cape_back(p, state)
            self._draw_body_image(p, state, self.l2d_body_core)
        elif self.l2d_body_core is not None:
            self._draw_body_image(p, state, self.l2d_body_core)
        else:
            self._draw_body_image(p, state, self.body_img)

    def draw_body_overlay(self, p: QPainter, state: PetAnimState) -> None:
        # Draws upper shoulder armor / collar overlay cleanly ON TOP of arm shoulder roots!
        self._draw_body_image(p, state, self.body_overlay_img)

    def _compose_live2d_face_surface(
        self,
        state: PetAnimState,
        fdx: float,
        fdy: float,
        front_dx: float,
        front_dy: float,
    ) -> QImage:
        """
        Composite curved-surface 2.5D facial features (brows + live tracking eyes + happy/sleep
        expressions + dynamic moving bangs cast-shadow) clipped cleanly inside face_skin!
        """
        buf = self._head_buf
        buf.fill(Qt.transparent)
        bp = QPainter(buf)
        bp.setRenderHint(QPainter.Antialiasing, True)
        bp.setRenderHint(QPainter.SmoothPixmapTransform, True)

        eyes_meta = self.meta.get("eyes", {})
        lid_t = max(state.blink, 1.0 if state.is_sleepy else 0.0)
        is_happy = (not state.is_sleepy) and (lid_t < 0.24) and (state.typing_energy > 0.45) and (self.l2d_feat_happy is not None)

        if lid_t >= 0.68 and self.l2d_feat_closed is not None:
            bp.drawImage(QPointF(fdx, fdy), self.l2d_feat_closed)
        elif lid_t >= 0.24 and self.l2d_feat_half is not None:
            bp.drawImage(QPointF(fdx, fdy), self.l2d_feat_half)
        elif is_happy:
            # Cute upward joyful bounce on rapid typing — supports full happy OR live single-eye Wink!
            h_dy = fdy - state.typing_bounce * 3.5
            happy_mode = self.l2d_cfg.get("happy_mode", "full")
            if happy_mode in ("wink_left", "wink_right") and self.has_live_eyes and eyes_meta:
                # Keep the non-winking eye live (sclera + cursor-tracking iris) underneath the Wink overlay!
                open_side = "right" if happy_mode == "wink_left" else "left"
                iris_img = self.iris_right if open_side == "right" else self.iris_left
                sock_mask = self._sock_r_alpha if open_side == "right" else self._sock_l_alpha
                if open_side in eyes_meta and iris_img is not None and sock_mask is not None:
                    # Fill open eye's white sclera (with soft upper-lid shade if available) inside its socket
                    if self.l2d_sclera_bg is not None:
                        self._eye_buf.fill(Qt.transparent)
                        ep = QPainter(self._eye_buf)
                        ep.drawImage(QPointF(fdx, h_dy), self.l2d_sclera_bg)
                    else:
                        self._eye_buf.fill(Qt.white)
                        ep = QPainter(self._eye_buf)
                    ep.setCompositionMode(QPainter.CompositionMode_DestinationIn)
                    ep.drawImage(QPointF(fdx, h_dy), sock_mask)
                    ep.end()
                    bp.drawImage(0, 0, self._eye_buf)

                    em = eyes_meta[open_side]
                    rx, ry, _rw, _rh = em["iris_rect"]
                    idx = state.gaze_x * float(em["max_dx"])
                    idy = state.gaze_y * float(em["max_dy"])
                    self._eye_buf.fill(Qt.transparent)
                    ep = QPainter(self._eye_buf)
                    ep.setRenderHint(QPainter.Antialiasing, True)
                    ep.setRenderHint(QPainter.SmoothPixmapTransform, True)
                    ep.drawImage(QPointF(rx + fdx + idx, ry + h_dy + idy), iris_img)
                    ep.setCompositionMode(QPainter.CompositionMode_DestinationIn)
                    ep.drawImage(QPointF(fdx, h_dy), sock_mask)
                    ep.end()
                    bp.drawImage(0, 0, self._eye_buf)
            bp.drawImage(QPointF(fdx, h_dy), self.l2d_feat_happy)
        else:
            # Open eyes with TRUE Live2D 3-layer stack:
            # 1) Pure white sclera_bg  ->  2) Live moving irises  ->  3) Razor-sharp lashes_fg ON TOP!
            if "left" in eyes_meta and "iris_center" in eyes_meta["left"]:
                eye_cy = float(eyes_meta["left"]["iris_center"][1]) + fdy
            else:
                eye_cy = 324.0 + fdy
            eye_sy = 1.0 + state.eye_bounce * 0.055
            bp.save()
            bp.translate(0.0, eye_cy)
            bp.scale(1.0, eye_sy)
            bp.translate(0.0, -eye_cy)
            has_split_eye = (self.l2d_sclera_bg is not None and self.l2d_lashes_fg is not None)
            bp.drawImage(QPointF(fdx, fdy), self.l2d_sclera_bg if has_split_eye else self.l2d_feat_sclera)

            if self.has_live_eyes and eyes_meta:
                for side, iris_img, sock_mask in (
                    ("left", self.iris_left, self._sock_l_alpha),
                    ("right", self.iris_right, self._sock_r_alpha),
                ):
                    if side not in eyes_meta or iris_img is None or sock_mask is None:
                        continue
                    em = eyes_meta[side]
                    rx, ry, _rw, _rh = em["iris_rect"]
                    idx = state.gaze_x * float(em["max_dx"])
                    idy = state.gaze_y * float(em["max_dy"]) - state.eye_bounce * 1.4

                    self._eye_buf.fill(Qt.transparent)
                    ep = QPainter(self._eye_buf)
                    ep.setRenderHint(QPainter.Antialiasing, True)
                    ep.setRenderHint(QPainter.SmoothPixmapTransform, True)
                    ep.drawImage(QPointF(rx + fdx + idx, ry + fdy + idy), iris_img)
                    ep.setCompositionMode(QPainter.CompositionMode_DestinationIn)
                    ep.drawImage(QPointF(fdx, fdy), sock_mask)
                    ep.end()
                    bp.drawImage(0, 0, self._eye_buf)

            if has_split_eye:
                # Draw razor-sharp upper/lower eyelashes, brows, nose & mouth cleanly OVER the irises!
                bp.drawImage(QPointF(fdx, fdy), self.l2d_lashes_fg)
            bp.restore()

            # Soft blush ramp when building typing momentum before full happy smile
            if state.typing_energy > 0.22 and eyes_meta:
                blush_alpha = int(min(1.0, (state.typing_energy - 0.22) / 0.45) * 90)
                bp.setPen(Qt.NoPen)
                for side in ("left", "right"):
                    if side not in eyes_meta:
                        continue
                    sx, sy, sw, sh = eyes_meta[side]["socket_rect"]
                    bcx = sx + fdx + sw * (0.35 if side == "left" else 0.65)
                    bcy = sy + fdy + sh + 16.0
                    grad = QRadialGradient(QPointF(bcx, bcy), 28.0)
                    grad.setColorAt(0.0, QColor(255, 130, 155, blush_alpha))
                    grad.setColorAt(1.0, QColor(255, 130, 155, 0))
                    bp.setBrush(QBrush(grad))
                    bp.drawEllipse(QPointF(bcx, bcy), 28.0, 16.0)

        # Dynamic bangs cast-shadow gliding across the forehead as front hair sways!
        if self._l2d_hair_shadow is not None:
            bp.drawImage(QPointF(front_dx + 4.0, front_dy + 9.0), self._l2d_hair_shadow)

        # Clip features + forehead shadow strictly inside face_skin alpha so nothing spills past cheeks!
        bp.setCompositionMode(QPainter.CompositionMode_DestinationIn)
        bp.drawImage(0, 0, self.l2d_face_skin)
        bp.end()
        return buf

    def _draw_live2d_head(self, p: QPainter, state: PetAnimState) -> None:
        ref = self.l2d_face_skin
        hs = float(self.rig["head_scale"])
        hw = ref.width() * hs
        hh = ref.height() * hs
        px_norm, py_norm = self.rig["head_pivot_norm"]
        nx, ny = self.rig["neck_attach"]
        base_tilt = float(self.rig.get("base_tilt_deg", 0.0))
        p_str = float(self.l2d_cfg.get("parallax", 1.0))

        breath_dy = state.breath * 2.2 - state.typing_bounce * 3.0
        p.save()
        p.translate(nx + state.head_dx, ny + state.head_dy + breath_dy)
        p.rotate(base_tilt + state.head_rot)

        # Subtle 2.5D head perspective foreshortening & shear
        yaw_squash_x = 1.0 - abs(state.gaze_x) * 0.048
        pitch_squash_y = 1.0 - abs(state.gaze_y) * 0.030
        shear_x = state.gaze_x * state.gaze_y * 0.036
        t25 = QTransform()
        t25.scale(yaw_squash_x, pitch_squash_y)
        t25.shear(shear_x, -state.gaze_x * 0.026)
        p.setTransform(t25, True)

        # Enter source pixel space (e.g., 512x440) anchored cleanly at head_pivot_norm!
        p.scale(hs, hs)
        p.translate(-ref.width() * px_norm, -ref.height() * py_norm)
        p.setRenderHint(QPainter.SmoothPixmapTransform, True)

        # Z-Depth Parallax Vectors (cohesive & zero temple/ear exposure even at 200% zoom!)
        back_dx = (-state.gaze_x * 2.8 + state.back_hair_sway * 2.0) * p_str
        back_dy = (-state.gaze_y * 1.8 + state.hair_sway_y * 1.2) * p_str
        back_rot = state.back_hair_sway * 1.0

        face_dx = (state.gaze_x * 9.0) * p_str
        face_dy = (state.gaze_y * 6.0) * p_str

        front_dx = (state.gaze_x * 2.0 + state.hair_sway_x * 2.8) * p_str
        front_dy = (state.gaze_y * 1.6 + state.hair_sway_y * 2.4) * p_str
        front_rot = state.hair_sway_x * 1.4

        hp_x, hp_y = self.l2d_cfg.get("hair_pivot", [ref.width() * 0.5, 74.0])
        ah_x, ah_y = self.l2d_cfg.get("ahoge_pivot", [184.0, 82.0])

        # ---- LAYER 1 (Z = -1.0): Back hair / twintails / nape tufts ----
        if self.l2d_back_hair is not None:
            p.save()
            bh_px, bh_py = self.l2d_cfg.get("back_hair_pivot", [ref.width() * 0.5, ref.height() * 0.72])
            bh_scale = float(self.l2d_cfg.get("back_hair_sway_scale", 1.0))
            p.translate(bh_px + back_dx * bh_scale, bh_py + back_dy * bh_scale)
            p.rotate(back_rot * bh_scale)
            p.translate(-bh_px, -bh_py)
            p.drawImage(0, 0, self.l2d_back_hair)
            p.restore()

        # ---- LAYER 2 (Z = 0.0): Clean face base & ears ----
        p.drawImage(0, 0, self.l2d_face_skin)

        # ---- LAYER 3 (Z = +0.55): Curved-surface features + live irises + moving bangs shadow ----
        feat_surface = self._compose_live2d_face_surface(state, face_dx, face_dy, front_dx, front_dy)
        p.drawImage(0, 0, feat_surface)

        # ---- LAYER 4 & 5 (Z = +1.0 / +1.1): Front silver bangs & front-growing bouncy crown ahoge ----
        p.save()
        p.translate(hp_x + front_dx, hp_y + front_dy)
        p.rotate(front_rot)
        p.translate(-hp_x, -hp_y)

        p.drawImage(0, 0, self.l2d_front_hair)

        # Optional outer eyelash flicks drawn cleanly OVER cheek hair locks (strictly when eyes are open/winking!)
        if self.l2d_lashes_over is not None or self.l2d_lashes_over_happy is not None:
            lid_t_l = max(state.blink, 1.0 if state.is_sleepy else 0.0)
            if (not state.is_sleepy) and (lid_t_l < 0.24):
                is_happy_l = (state.typing_energy > 0.45) and (self.l2d_feat_happy is not None)
                over_img = self.l2d_lashes_over_happy if (is_happy_l and self.l2d_lashes_over_happy is not None) else (
                    None if is_happy_l else self.l2d_lashes_over
                )
                if over_img is not None:
                    p.save()
                    if is_happy_l:
                        o_dy = face_dy - state.typing_bounce * 3.5
                        p.translate(face_dx - front_dx, o_dy - front_dy)
                    else:
                        eyes_meta_l = self.meta.get("eyes", {})
                        eye_cy_l = float(eyes_meta_l["left"]["iris_center"][1]) if ("left" in eyes_meta_l and "iris_center" in eyes_meta_l["left"]) else 324.0
                        eye_sy_l = 1.0 + state.eye_bounce * 0.055
                        p.translate(face_dx - front_dx, face_dy - front_dy)
                        p.translate(0.0, eye_cy_l)
                        p.scale(1.0, eye_sy_l)
                        p.translate(0.0, -eye_cy_l)
                    p.drawImage(0, 0, over_img)
                    p.restore()

        # Optional anime brows-over-bangs layer (delicate expressive eyebrows layered cleanly over bangs!)
        if self.l2d_brows_fg is not None:
            lid_t = max(state.blink, 1.0 if state.is_sleepy else 0.0)
            is_happy_b = (not state.is_sleepy) and (lid_t < 0.24) and (state.typing_energy > 0.45) and (self.l2d_feat_happy is not None)
            if lid_t >= 0.68 and self.l2d_brows_closed is not None:
                brow_img = self.l2d_brows_closed
                b_dy = face_dy
            elif is_happy_b and self.l2d_brows_happy is not None:
                brow_img = self.l2d_brows_happy
                b_dy = face_dy - state.typing_bounce * 3.5
            else:
                brow_img = self.l2d_brows_fg
                b_dy = face_dy + (2.5 if lid_t >= 0.24 else 0.0)
            p.save()
            # Keep brows aligned with the curved face surface (counteract front_hair offset smoothly!)
            p.translate(face_dx - front_dx, b_dy - front_dy)
            p.setOpacity(0.92)
            p.drawImage(0, 0, brow_img)
            p.restore()

        # Draw ahoge / head accessory ON TOP of front_hair so it grows naturally in front of the crown!
        if self.l2d_ahoge is not None:
            p.save()
            ah_rot_s = float(self.l2d_cfg.get("ahoge_rot_scale", 1.0))
            ah_b_s = float(self.l2d_cfg.get("ahoge_bounce_scale", 1.0))
            p.translate(ah_x, ah_y)
            p.rotate(state.ahoge_rot * ah_rot_s)
            ah_sy = 1.0 + state.typing_bounce * 0.08 * ah_b_s - (0.05 * ah_b_s if state.is_sleepy else 0.0)
            ah_sx = 1.0 - state.typing_bounce * 0.04 * ah_b_s
            p.scale(ah_sx, ah_sy)
            p.translate(-ah_x, -ah_y)
            p.drawImage(0, 0, self.l2d_ahoge)
            p.restore()

        p.restore()

        # Typing excitement sparkles around head (supports classic stars OR Y2K pixel hearts + cyan sparks!)
        if state.typing_energy > 0.48:
            sp_alpha = int(min(1.0, (state.typing_energy - 0.48) * 2.2) * 235)
            sp_hex = self.meta.get("sparkle_hex", "#FFDC7D")
            base_sp = QColor(sp_hex)
            sp_c = QColor(base_sp.red(), base_sp.green(), base_sp.blue(), sp_alpha)
            pulse = 0.75 + 0.35 * math.sin(state.time * 10.0)
            if self.meta.get("sparkle_style") == "pixel_heart":
                px_sz = (2.1 / hs) * (0.85 + 0.25 * math.sin(state.time * 8.0))
                draw_pixel_heart(p, ref.width() * 0.96, ref.height() * 0.28, px_sz, sp_c)
                cyan_c = QColor(56, 238, 255, sp_alpha)
                draw_sparkle(p, ref.width() * 0.05, ref.height() * 0.38, (7.0 / hs) * (1.15 - pulse * 0.25), cyan_c)
                draw_pixel_heart(p, ref.width() * 0.09, ref.height() * 0.20, px_sz * 0.72, sp_c)
            else:
                draw_sparkle(p, ref.width() * 0.96, ref.height() * 0.28, (8.2 / hs) * pulse, sp_c)
                draw_sparkle(p, ref.width() * 0.06, ref.height() * 0.40, (6.0 / hs) * (1.2 - pulse * 0.3), sp_c)

        p.restore()

        if state.is_sleepy:
            draw_sleepy_zzz(p, nx + 56.0, ny - 92.0, state.time, QColor("#231919"))

    def _compose_live_head(self, state: PetAnimState) -> QImage:
        """
        Composite bangs-preserved 3-stage eyes:
        - Open: live cursor-tracking irises clipped cleanly inside eye sockets
        - Half-blink: pre-baked bangs-preserved half-closed transition sprite
        - Closed / Sleep: pre-baked bangs-preserved calligraphic closed-eyelash sprite
        """
        buf = self._head_buf
        buf.fill(Qt.transparent)

        bp = QPainter(buf)
        bp.setRenderHint(QPainter.Antialiasing, True)
        bp.setRenderHint(QPainter.SmoothPixmapTransform, True)

        eyes_meta = self.meta["eyes"]
        blink_val = state.blink
        sleepy_lid = 1.0 if state.is_sleepy else 0.0
        lid_t = max(blink_val, sleepy_lid)

        if lid_t >= 0.68 and self.head_closed_img is not None:
            # Clean bangs-preserved closed / sleeping eyes (zero stray open-eye pixels, zero clipped bangs!)
            bp.drawImage(0, 0, self.head_closed_img)
        elif lid_t >= 0.24 and self.head_half_img is not None:
            # Smooth mid-blink frame with bangs cleanly in front!
            bp.drawImage(0, 0, self.head_half_img)
        else:
            # Open eyes with Live2D-style cursor-tracking irises clipped strictly inside eye sockets
            bp.drawImage(0, 0, self.sclera_img)
            for side, iris_img, sock_mask in (
                ("left", self.iris_left, self._sock_l_alpha),
                ("right", self.iris_right, self._sock_r_alpha),
            ):
                em = eyes_meta[side]
                rx, ry, _rw, _rh = em["iris_rect"]
                dx = state.gaze_x * float(em["max_dx"])
                dy = state.gaze_y * float(em["max_dy"])

                self._eye_buf.fill(Qt.transparent)
                ep = QPainter(self._eye_buf)
                ep.setRenderHint(QPainter.Antialiasing, True)
                ep.setRenderHint(QPainter.SmoothPixmapTransform, True)
                ep.drawImage(QPointF(rx + dx, ry + dy), iris_img)
                ep.setCompositionMode(QPainter.CompositionMode_DestinationIn)
                ep.drawImage(0, 0, sock_mask)
                ep.end()
                bp.drawImage(0, 0, self._eye_buf)

        # Cute soft anime blush when typing rapidly!
        if state.typing_energy > 0.35:
            blush_alpha = int(min(1.0, (state.typing_energy - 0.35) / 0.55) * 95)
            bp.setPen(Qt.NoPen)
            for side in ("left", "right"):
                sx, sy, sw, sh = eyes_meta[side]["socket_rect"]
                bcx = sx + sw * (0.35 if side == "left" else 0.65)
                bcy = sy + sh + 16.0
                grad = QRadialGradient(QPointF(bcx, bcy), 28.0)
                grad.setColorAt(0.0, QColor(255, 130, 155, blush_alpha))
                grad.setColorAt(1.0, QColor(255, 130, 155, 0))
                bp.setBrush(QBrush(grad))
                bp.drawEllipse(QPointF(bcx, bcy), 28.0, 16.0)

        bp.end()
        return buf

    def draw_head(self, p: QPainter, state: PetAnimState) -> None:
        if self.has_live2d:
            self._draw_live2d_head(p, state)
            return

        img = self._compose_live_head(state) if self.has_live_eyes else self.head_img
        if img is None or img.isNull():
            return

        hs = float(self.rig["head_scale"])
        hw = img.width() * hs
        hh = img.height() * hs
        px_norm, py_norm = self.rig["head_pivot_norm"]
        nx, ny = self.rig["neck_attach"]
        base_tilt = float(self.rig.get("base_tilt_deg", 0.0))

        # Subtle 2.5D head movement following the cursor
        breath_dy = state.breath * 2.2 - state.typing_bounce * 3.0
        p.save()
        p.translate(nx + state.head_dx, ny + state.head_dy + breath_dy)
        p.rotate(base_tilt + state.head_rot)

        # Gentle 2.5D perspective foreshortening & shear as head turns toward cursor
        yaw_squash_x = 1.0 - abs(state.gaze_x) * 0.042
        pitch_squash_y = 1.0 - abs(state.gaze_y) * 0.028
        shear_x = state.gaze_x * state.gaze_y * 0.035
        t25 = QTransform()
        t25.scale(yaw_squash_x, pitch_squash_y)
        t25.shear(shear_x, -state.gaze_x * 0.025)
        p.setTransform(t25, True)

        p.setRenderHint(QPainter.SmoothPixmapTransform, True)
        p.drawImage(QRectF(-hw * px_norm, -hh * py_norm, hw, hh), img)

        # Typing excitement sparkles around head!
        if state.typing_energy > 0.50:
            sp_alpha = int(min(1.0, (state.typing_energy - 0.50) * 2.2) * 230)
            sp_hex = self.meta.get("sparkle_hex", "#FFDC7D")
            base_sp = QColor(sp_hex)
            sp_c = QColor(base_sp.red(), base_sp.green(), base_sp.blue(), sp_alpha)
            pulse = 0.75 + 0.35 * math.sin(state.time * 10.0)
            draw_sparkle(p, hw * 0.48, -hh * 0.62, 8.0 * pulse, sp_c)
            draw_sparkle(p, -hw * 0.44, -hh * 0.48, 5.8 * (1.2 - pulse * 0.3), sp_c)

        p.restore()

        if state.is_sleepy:
            draw_sleepy_zzz(p, nx + 56.0, ny - 92.0, state.time, QColor("#231919"))

    def draw_arms(self, p: QPainter, state: PetAnimState) -> None:
        sr = QPointF(*self.rig["shoulder_r"]) + QPointF(state.gaze_x * 2.2, state.breath * 1.4)
        sl = QPointF(*self.rig["shoulder_l"]) + QPointF(state.gaze_x * 2.2, state.breath * 1.4)

        st = self._arm_style
        skin_c = QColor(self.meta.get("skin_hex", "#FFF3E9"))
        glove_c = QColor(st["glove"]) if st.get("glove") else None
        glove_acc = QColor(st["glove_accent"]) if st.get("glove_accent") else None

        # Viewer-left arm (Character's RIGHT arm -> mouse / right keys)
        draw_chibi_anime_arm(
            p,
            shoulder=sr,
            target=state.right_hand_pos,
            is_viewer_left=True,
            sleeve_color=QColor(st["sleeve"]),
            cuff_color=QColor(st["cuff"]),
            cuff_trim=QColor(st["cuff_trim"]),
            skin_color=skin_c,
            outline_color=QColor(st["outline"]),
            glove_color=glove_c,
            glove_accent=glove_acc,
            press_squash=state.right_hand_press,
        )
        # Viewer-right arm (Character's LEFT arm -> WASD / left keys)
        draw_chibi_anime_arm(
            p,
            shoulder=sl,
            target=state.left_hand_pos,
            is_viewer_left=False,
            sleeve_color=QColor(st["sleeve"]),
            cuff_color=QColor(st["cuff"]),
            cuff_trim=QColor(st["cuff_trim"]),
            skin_color=skin_c,
            outline_color=QColor(st["outline"]),
            glove_color=glove_c,
            glove_accent=glove_acc,
            press_squash=state.left_hand_press,
        )


class VectorAnimalSkin(BaseSkin):
    """
    Ultra-crisp 2.5D layered thick-outline cartoon animal skins with full parallax head turn,
    pupil tracking, ear twitching, blinking, breathing, and cute paws!
    """

    def __init__(self, animal_type: str) -> None:
        self.skin_id = animal_type
        self.category = "animal"
        self.animal_type = animal_type

        names = {
            "orange_cat": "胖橘貓",
            "shiba": "軟萌柴柴",
            "chick": "圓滾滾小雞",
            "white_cat": "奶油白貓",
            "capybara": "淡定水豚",
        }
        self.display_name = names.get(animal_type, animal_type)

    def desk_theme(self) -> DeskTheme:
        if self.animal_type == "orange_cat":
            return DeskTheme(
                style="tabby",
                frame_dark=QColor("#78421B"),
                frame_mid=QColor("#B5652A"),
                frame_trim=QColor("#FFD49E"),
                plate_color=QColor("#4C2912"),
                key_base=QColor("#FFF8EE"),
                key_accent=QColor("#FFD49E"),
                key_special=QColor("#F38D39"),
                key_pressed=QColor("#FF7A21"),
                led_color=QColor("#FFA94D"),
                knob_color=QColor("#F5C67E"),
                knob_accent=QColor("#FF8C3A"),
                cable_color=QColor("#EB8B38"),
                cable_accent=QColor("#FFE5C4"),
                pad_top=QColor("#5C4030"),
                pad_bottom=QColor("#422D21"),
                pad_stitch=QColor("#F5B87A"),
                pad_motif=QColor("#FFCF96"),
                mouse_body=QColor("#FFF9F0"),
                mouse_trim=QColor("#F8B672"),
                mouse_active=QColor("#FF8E3C"),
                mouse_right_active=QColor("#FF99AA"),
                win_title_l=QColor("#FFA552"),
                win_title_r=QColor("#FFD294"),
            )
        if self.animal_type == "shiba":
            return DeskTheme(
                style="shiba",
                frame_dark=QColor("#6E4826"),
                frame_mid=QColor("#A36E3C"),
                frame_trim=QColor("#F8DFB4"),
                plate_color=QColor("#472E19"),
                key_base=QColor("#FFFBF2"),
                key_accent=QColor("#F6D6A2"),
                key_special=QColor("#E39649"),
                key_pressed=QColor("#FF9E44"),
                led_color=QColor("#FFC266"),
                knob_color=QColor("#EED4A6"),
                knob_accent=QColor("#D9873B"),
                cable_color=QColor("#DE9952"),
                cable_accent=QColor("#F7E6C8"),
                pad_top=QColor("#574636"),
                pad_bottom=QColor("#3E3125"),
                pad_stitch=QColor("#EBC794"),
                pad_motif=QColor("#F8DCAC"),
                mouse_body=QColor("#FFFBF2"),
                mouse_trim=QColor("#EDC284"),
                mouse_active=QColor("#FF9E44"),
                mouse_right_active=QColor("#FF9CB2"),
                win_title_l=QColor("#F5B66E"),
                win_title_r=QColor("#FBD69D"),
            )
        if self.animal_type == "chick":
            return DeskTheme(
                style="chick",
                frame_dark=QColor("#8C6A1F"),
                frame_mid=QColor("#CC9E33"),
                frame_trim=QColor("#FFF4B8"),
                plate_color=QColor("#5C4616"),
                key_base=QColor("#FFFDF2"),
                key_accent=QColor("#FFED99"),
                key_special=QColor("#FFAE33"),
                key_pressed=QColor("#FF9F1C"),
                led_color=QColor("#FFE169"),
                knob_color=QColor("#FFE994"),
                knob_accent=QColor("#FF9F1C"),
                cable_color=QColor("#F2C446"),
                cable_accent=QColor("#FFF7CC"),
                pad_top=QColor("#585038"),
                pad_bottom=QColor("#3F3928"),
                pad_stitch=QColor("#F7DC7C"),
                pad_motif=QColor("#FFE885"),
                mouse_body=QColor("#FFFDF2"),
                mouse_trim=QColor("#FFE278"),
                mouse_active=QColor("#FFBC3B"),
                mouse_right_active=QColor("#FF99A8"),
                win_title_l=QColor("#FFD65A"),
                win_title_r=QColor("#FFEE99"),
            )
        if self.animal_type == "white_cat":
            return DeskTheme(
                style="white_cat",
                frame_dark=QColor("#6E4859"),
                frame_mid=QColor("#A37388"),
                frame_trim=QColor("#FFD6E4"),
                plate_color=QColor("#472E3A"),
                key_base=QColor("#FFFBFD"),
                key_accent=QColor("#FFD5E4"),
                key_special=QColor("#F26C95"),
                key_pressed=QColor("#FF78A8"),
                led_color=QColor("#FFA6C9"),
                knob_color=QColor("#F4C64E"),  # Golden collar bell knob!
                knob_accent=QColor("#FFE89E"),
                cable_color=QColor("#F292B3"),
                cable_accent=QColor("#F7D47A"),
                pad_top=QColor("#54434E"),
                pad_bottom=QColor("#3C2E38"),
                pad_stitch=QColor("#F5B5CC"),
                pad_motif=QColor("#FFCCE0"),
                mouse_body=QColor("#FFFFFF"),
                mouse_trim=QColor("#FFC2D8"),
                mouse_active=QColor("#FF85B3"),
                mouse_right_active=QColor("#FFAE70"),
                win_title_l=QColor("#FF9EC2"),
                win_title_r=QColor("#FFC8DC"),
            )
        if self.animal_type == "capybara":
            return DeskTheme(
                style="capybara",
                frame_dark=QColor("#5C3D24"),   # Warm walnut wood desk case!
                frame_mid=QColor("#8C623E"),
                frame_trim=QColor("#D8EAB2"),
                plate_color=QColor("#3B2818"),
                key_base=QColor("#FBF8EE"),
                key_accent=QColor("#CCE6A6"),   # Matcha sage modifiers!
                key_special=QColor("#FF9630"),  # Tangerine hero keys!
                key_pressed=QColor("#FF8C24"),
                led_color=QColor("#B6E378"),
                knob_color=QColor("#C89B6E"),
                knob_accent=QColor("#FF9630"),
                cable_color=QColor("#82B366"),
                cable_accent=QColor("#E3CFA8"),
                pad_top=QColor("#4F4739"),
                pad_bottom=QColor("#383227"),
                pad_stitch=QColor("#B7D48C"),
                pad_motif=QColor("#FFA84D"),
                mouse_body=QColor("#FAF5E8"),
                mouse_trim=QColor("#BDD996"),
                mouse_active=QColor("#FF9933"),
                mouse_right_active=QColor("#8DC96B"),
                win_title_l=QColor("#9BD47A"),
                win_title_r=QColor("#C8E8A7"),
            )
        return DeskTheme()

    def head_center(self) -> QPointF:
        return QPointF(274.0, 134.0)

    def _palette(self) -> dict:
        if self.animal_type == "orange_cat":
            return {
                "body": QColor("#F6A44B"),
                "shadow": QColor("#D47426"),
                "belly": QColor("#FFF8EC"),
                "ear_in": QColor("#FFB0B0"),
                "paw": QColor("#F6A44B"),
                "outline": QColor("#2B211A"),
                "blush": QColor("#FF8E7E"),
            }
        if self.animal_type == "shiba":
            return {
                "body": QColor("#E9A857"),
                "shadow": QColor("#CE8A38"),
                "belly": QColor("#FFF7E8"),
                "ear_in": QColor("#F5C7BA"),
                "paw": QColor("#E9A857"),
                "outline": QColor("#2B211A"),
                "blush": QColor("#FF9888"),
            }
        if self.animal_type == "chick":
            return {
                "body": QColor("#FFE359"),
                "shadow": QColor("#F4C834"),
                "belly": QColor("#FFF6BA"),
                "ear_in": QColor("#FF9838"),
                "paw": QColor("#FFE359"),
                "outline": QColor("#2A2218"),
                "blush": QColor("#FF9580"),
            }
        if self.animal_type == "white_cat":
            return {
                "body": QColor("#FFFDF8"),
                "shadow": QColor("#E9E4DC"),
                "belly": QColor("#FFFFFF"),
                "ear_in": QColor("#FFB9CC"),
                "paw": QColor("#FFFDF8"),
                "outline": QColor("#2A2528"),
                "blush": QColor("#FFA7C4"),
            }
        # capybara
        return {
            "body": QColor("#BA865C"),
            "shadow": QColor("#9C6B45"),
            "belly": QColor("#D6AA82"),
            "ear_in": QColor("#7B4F32"),
            "paw": QColor("#A8754E"),
            "outline": QColor("#2C1E16"),
            "blush": QColor("#F59684"),
        }

    def draw_back_and_body(self, p: QPainter, state: PetAnimState) -> None:
        pal = self._palette()
        outline = pal["outline"]
        cx = 274.0 + state.gaze_x * 2.5
        by = state.desk_y + 2.0
        breath_dy = state.breath * 1.8 - state.typing_bounce * 2.4

        p.save()
        p.setClipRect(QRectF(0.0, 0.0, 520.0, state.desk_y + 1.5))

        # Plump torso blob sitting snug right behind the desk
        p.translate(cx, by)
        p.rotate(state.gaze_x * 2.6)
        p.scale(1.0 - state.breath * 0.01, 1.0 + state.breath * 0.018 + state.typing_bounce * 0.02)

        body_rect = QRectF(-60.0, -76.0 + breath_dy, 120.0, 92.0)
        p.setBrush(pal["body"])
        p.setPen(QPen(outline, 3.6))
        p.drawRoundedRect(body_rect, 48.0, 44.0)

        # Cute white/cream belly oval
        p.setPen(Qt.NoPen)
        p.setBrush(pal["belly"])
        p.drawEllipse(QPointF(state.gaze_x * 4.0, -10.0 + breath_dy), 35.0, 26.0)

        # Caramel tabby side stripes for chunky orange cat
        if self.animal_type == "orange_cat":
            p.setPen(QPen(pal["shadow"], 4.4, Qt.SolidLine, Qt.RoundCap))
            for sy in (-40.0, -25.0):
                p.drawLine(QPointF(40.0, sy + breath_dy), QPointF(55.0, sy + 2.5 + breath_dy))
                p.drawLine(QPointF(-40.0, sy + breath_dy), QPointF(-55.0, sy + 2.5 + breath_dy))

        # Cute red collar & golden bell for white cat
        if self.animal_type == "white_cat":
            p.setPen(QPen(outline, 2.4))
            p.setBrush(QColor("#E95A6E"))
            p.drawRoundedRect(QRectF(-34.0, -52.0 + breath_dy, 68.0, 11.0), 5.0, 5.0)
            bell_x = state.gaze_x * 5.0 + math.sin(state.time * 14.0) * state.typing_energy * 2.5
            p.setBrush(QColor("#FFD34E"))
            p.drawEllipse(QPointF(bell_x, -40.0 + breath_dy), 7.5, 7.5)
            p.setPen(QPen(outline, 1.6))
            p.drawLine(QPointF(bell_x - 5.0, -40.0 + breath_dy), QPointF(bell_x + 5.0, -40.0 + breath_dy))

        p.restore()

    def draw_head(self, p: QPainter, state: PetAnimState) -> None:
        pal = self._palette()
        outline = pal["outline"]
        cx = 274.0 + state.head_dx * 0.9
        cy = 136.0 + state.head_dy * 0.8 + state.breath * 2.0 - state.typing_bounce * 3.0

        # 2.5D parallax shifts: back ears move slightly OPPOSITE to gaze; face features move WITH gaze!
        ear_px = -state.gaze_x * 4.5
        ear_py = -state.gaze_y * 2.5
        face_px = state.gaze_x * 9.5
        face_py = state.gaze_y * 6.0

        twitch = math.sin(state.time * 18.0) * 6.0 if (int(state.time * 0.6) % 5 == 0 and (state.time % 1.0) < 0.25) else 0.0

        p.save()
        p.translate(cx, cy)
        p.rotate(state.head_rot * 0.85)

        # ---- 1. EARS / HEAD ACCESSORIES (Back layer) ----
        if self.animal_type in ("orange_cat", "white_cat", "shiba"):
            for side in (-1, 1):
                p.save()
                ex = side * 34.0 + ear_px
                ey = -36.0 + ear_py
                p.translate(ex, ey)
                p.rotate(side * 16.0 + (twitch if side == 1 else 0.0) - state.gaze_x * 5.0)
                ear_poly = QPolygonF([QPointF(-15.0, 12.0), QPointF(0.0, -24.0), QPointF(16.0, 12.0)])
                ear_path = QPainterPath()
                ear_path.moveTo(-15.0, 12.0)
                ear_path.quadTo(-4.0, -26.0, 0.0, -24.0)
                ear_path.quadTo(6.0, -24.0, 16.0, 12.0)
                ear_path.closeSubpath()
                p.setBrush(pal["body"])
                p.setPen(QPen(outline, 3.6, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
                p.drawPath(ear_path)
                # Inner ear
                in_path = QPainterPath()
                in_path.moveTo(-8.0, 8.0)
                in_path.quadTo(0.0, -14.0, 8.0, 8.0)
                in_path.closeSubpath()
                p.setPen(Qt.NoPen)
                p.setBrush(pal["ear_in"])
                p.drawPath(in_path)
                p.restore()
        elif self.animal_type == "capybara":
            for side in (-1, 1):
                p.save()
                p.translate(side * 38.0 + ear_px, -30.0 + ear_py)
                p.rotate(side * 22.0 + (twitch * 0.7 if side == -1 else 0.0))
                p.setBrush(pal["shadow"])
                p.setPen(QPen(outline, 3.4))
                p.drawEllipse(QPointF(0.0, 0.0), 11.0, 14.0)
                p.setPen(Qt.NoPen)
                p.setBrush(pal["ear_in"])
                p.drawEllipse(QPointF(0.0, 2.0), 5.5, 7.5)
                p.restore()
        elif self.animal_type == "chick":
            # Cute bouncy feather tuft on top
            p.save()
            p.translate(ear_px, -46.0 + ear_py)
            p.rotate(-state.gaze_x * 10.0 + math.sin(state.time * 6.0) * 4.0)
            tuft = QPainterPath()
            tuft.moveTo(-8.0, 6.0)
            tuft.quadTo(-16.0, -14.0, -2.0, -8.0)
            tuft.quadTo(2.0, -22.0, 10.0, -6.0)
            tuft.quadTo(20.0, -12.0, 10.0, 6.0)
            tuft.closeSubpath()
            p.setBrush(pal["body"])
            p.setPen(QPen(outline, 3.2, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
            p.drawPath(tuft)
            p.restore()

        # ---- 2. HEAD SHAPE ----
        head_rx = 58.0 if self.animal_type != "capybara" else 62.0
        head_ry = 48.0 if self.animal_type != "capybara" else 46.0
        p.setBrush(pal["body"])
        p.setPen(QPen(outline, 3.8))
        p.drawEllipse(QPointF(0.0, 0.0), head_rx, head_ry)

        # Shiba cream cheek mask
        if self.animal_type == "shiba":
            p.save()
            clip_h = QPainterPath()
            clip_h.addEllipse(QPointF(0.0, 0.0), head_rx - 1.8, head_ry - 1.8)
            p.setClipPath(clip_h)
            p.setPen(Qt.NoPen)
            p.setBrush(pal["belly"])
            p.drawEllipse(QPointF(face_px * 0.7 - 24.0, 22.0 + face_py * 0.5), 34.0, 26.0)
            p.drawEllipse(QPointF(face_px * 0.7 + 24.0, 22.0 + face_py * 0.5), 34.0, 26.0)
            p.drawEllipse(QPointF(face_px * 0.7, 26.0 + face_py * 0.5), 34.0, 26.0)
            p.restore()

        # Capybara darker muzzle patch
        if self.animal_type == "capybara":
            p.setPen(QPen(outline, 2.6))
            p.setBrush(QColor("#78523A"))
            p.drawRoundedRect(QRectF(face_px - 22.0, face_py - 2.0, 44.0, 28.0), 14.0, 12.0)

        # Orange tabby classic forehead stripes + cheek tiger stripes + cream muzzle!
        if self.animal_type == "orange_cat":
            p.save()
            clip_oc = QPainterPath()
            clip_oc.addEllipse(QPointF(0.0, 0.0), head_rx - 1.8, head_ry - 1.8)
            p.setClipPath(clip_oc)
            # Soft cream chin/muzzle highlight
            p.setPen(Qt.NoPen)
            p.setBrush(pal["belly"])
            p.drawEllipse(QPointF(face_px * 0.85, 22.0 + face_py * 0.55), 28.0, 20.0)
            # Classic tabby forehead stripes (center slightly longer!)
            p.setPen(QPen(pal["shadow"], 4.2, Qt.SolidLine, Qt.RoundCap))
            p.drawLine(QPointF(face_px * 0.55, -44.0 + face_py * 0.35), QPointF(face_px * 0.55, -26.0 + face_py * 0.35))
            p.drawLine(QPointF(face_px * 0.55 - 12.0, -42.0 + face_py * 0.35), QPointF(face_px * 0.55 - 10.0, -29.0 + face_py * 0.35))
            p.drawLine(QPointF(face_px * 0.55 + 12.0, -42.0 + face_py * 0.35), QPointF(face_px * 0.55 + 10.0, -29.0 + face_py * 0.35))
            # Cute tabby cheek stripes on outer cheeks!
            for side in (-1, 1):
                p.drawLine(QPointF(side * 44.0, face_py + 2.0), QPointF(side * 58.0, face_py - 2.0))
                p.drawLine(QPointF(side * 43.0, face_py + 12.0), QPointF(side * 57.0, face_py + 10.0))
            p.restore()

        # ---- 3. FACIAL FEATURES (2.5D foreground parallax) ----
        # Blush cheeks
        blush_a = 115 + int(state.typing_energy * 85)
        bc = QColor(pal["blush"].red(), pal["blush"].green(), pal["blush"].blue(), blush_a)
        p.setPen(Qt.NoPen)
        p.setBrush(bc)
        p.drawEllipse(QPointF(face_px - 31.0, face_py + 12.0), 9.5, 5.5)
        p.drawEllipse(QPointF(face_px + 31.0, face_py + 12.0), 9.5, 5.5)

        # Shiba cute round cream eyebrows
        if self.animal_type == "shiba":
            p.setBrush(pal["belly"])
            p.drawEllipse(QPointF(face_px - 19.0, face_py - 17.0), 6.0, 4.2)
            p.drawEllipse(QPointF(face_px + 19.0, face_py - 17.0), 6.0, 4.2)

        # Eyes (with cursor pupil tracking + blink + happy typing eyes!)
        eye_y = face_py - 2.0
        eye_sep = 23.0 if self.animal_type != "capybara" else 28.0
        is_happy = state.typing_energy > 0.72 and self.animal_type != "capybara"
        closed = state.blink > 0.65

        for side in (-1, 1):
            ex = face_px + side * eye_sep
            if is_happy:
                # Joyful ^ ^ eyes
                p.setPen(QPen(outline, 3.6, Qt.SolidLine, Qt.RoundCap))
                p.setBrush(Qt.NoBrush)
                arc = QPainterPath()
                arc.moveTo(ex - 7.5, eye_y + 2.0)
                arc.quadTo(ex, eye_y - 8.5, ex + 7.5, eye_y + 2.0)
                p.drawPath(arc)
            elif closed or state.is_sleepy:
                # Calm closed / sleepy curve
                p.setPen(QPen(outline, 3.4, Qt.SolidLine, Qt.RoundCap))
                p.setBrush(Qt.NoBrush)
                arc = QPainterPath()
                arc.moveTo(ex - 7.5, eye_y)
                arc.quadTo(ex, eye_y + 5.0, ex + 7.5, eye_y)
                p.drawPath(arc)
            elif self.animal_type == "capybara":
                # Iconic chill half-lidded capybara eyes that still track gaze!
                p.setPen(QPen(outline, 3.0, Qt.SolidLine, Qt.RoundCap))
                p.setBrush(QColor("#261912"))
                p.drawEllipse(QPointF(ex + state.gaze_x * 2.5, eye_y + 1.5 + state.gaze_y * 1.5), 5.0, 4.2)
                # Zen horizontal upper lid
                p.setPen(QPen(outline, 3.6, Qt.SolidLine, Qt.RoundCap))
                p.drawLine(QPointF(ex - 9.0, eye_y - 2.0), QPointF(ex + 9.0, eye_y - 2.0))
                p.setPen(Qt.NoPen)
                p.setBrush(QColor("#FFFFFF"))
                p.drawEllipse(QPointF(ex + state.gaze_x * 3.0 - 1.5, eye_y + 0.5 + state.gaze_y * 1.2), 1.7, 1.7)
            else:
                # Glossy big cartoon eyes with smooth cursor-tracking pupil & star catchlight
                er = 8.2 if self.animal_type != "chick" else 7.2
                # Slight vertical blink squash
                sy_eye = max(0.15, 1.0 - state.blink * 0.9)
                p.save()
                p.translate(ex, eye_y)
                p.scale(1.0, sy_eye)
                p.setPen(Qt.NoPen)
                eye_fill = QColor("#3A2A24") if self.animal_type == "white_cat" else outline
                p.setBrush(eye_fill)
                p.drawEllipse(QPointF(0.0, 0.0), er, er * 1.08)

                # Colored iris ring for white cat
                if self.animal_type == "white_cat":
                    p.setBrush(QColor("#F3AE4E"))
                    p.drawEllipse(QPointF(state.gaze_x * 2.2, state.gaze_y * 2.0 + 1.5), er * 0.68, er * 0.65)
                    p.setBrush(QColor("#2A1D1B"))
                    p.drawEllipse(QPointF(state.gaze_x * 2.6, state.gaze_y * 2.2), er * 0.42, er * 0.45)

                # Bright tracking catchlight dot
                p.setBrush(QColor("#FFFFFF"))
                p.drawEllipse(QPointF(-2.2 + state.gaze_x * 2.8, -2.5 + state.gaze_y * 2.2), 2.8, 2.8)
                p.drawEllipse(QPointF(2.2 + state.gaze_x * 2.0, 2.6 + state.gaze_y * 1.8), 1.3, 1.3)
                p.restore()

        # Mouth / Beak / Snout
        if self.animal_type == "chick":
            # Cute orange diamond beak that opens happily when typing!
            open_y = state.typing_bounce * 3.5 + state.typing_energy * 2.0
            beak = QPolygonF([
                QPointF(face_px, face_py + 1.0),
                QPointF(face_px + 8.5, face_py + 7.0),
                QPointF(face_px, face_py + 13.5 + open_y),
                QPointF(face_px - 8.5, face_py + 7.0),
            ])
            p.setBrush(QColor("#FF9933"))
            p.setPen(QPen(outline, 2.6, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
            p.drawPolygon(beak)
        elif self.animal_type == "capybara":
            # Y-shaped zen capybara nose/mouth
            p.setPen(QPen(outline, 2.6, Qt.SolidLine, Qt.RoundCap))
            p.drawLine(QPointF(face_px - 7.0, face_py + 5.0), QPointF(face_px - 3.0, face_py + 8.0))
            p.drawLine(QPointF(face_px + 7.0, face_py + 5.0), QPointF(face_px + 3.0, face_py + 8.0))
            p.drawLine(QPointF(face_px, face_py + 10.0), QPointF(face_px, face_py + 17.0))
            p.drawLine(QPointF(face_px, face_py + 17.0), QPointF(face_px - 6.0, face_py + 20.0))
            p.drawLine(QPointF(face_px, face_py + 17.0), QPointF(face_px + 6.0, face_py + 20.0))
        else:
            # Cute ":3" w-mouth (with happy open mouth / tongue on fast typing!)
            if self.animal_type == "shiba":
                # Small dark dog nose
                p.setPen(Qt.NoPen)
                p.setBrush(outline)
                p.drawEllipse(QPointF(face_px, face_py + 4.5), 4.6, 3.4)
            elif self.animal_type == "orange_cat":
                # Cute tiny pink cat nose!
                p.setPen(Qt.NoPen)
                p.setBrush(QColor("#FF8594"))
                p.drawEllipse(QPointF(face_px, face_py + 4.2), 3.8, 2.8)
            my = face_py + (11.0 if self.animal_type in ("shiba", "orange_cat") else 7.5)
            if state.typing_energy > 0.55:
                # Cute happy open pink mouth / tongue
                p.setBrush(QColor("#FF7C92"))
                p.setPen(QPen(outline, 2.4))
                p.drawEllipse(QPointF(face_px, my + 4.5), 6.2, 5.5)
            m_path = QPainterPath()
            m_path.moveTo(face_px - 10.5, my)
            m_path.quadTo(face_px - 5.2, my + 6.5, face_px, my + 0.8)
            m_path.quadTo(face_px + 5.2, my + 6.5, face_px + 10.5, my)
            p.setPen(QPen(outline, 3.0, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
            p.setBrush(Qt.NoBrush)
            p.drawPath(m_path)

        # ---- 4. CAPYBARA BALANCING TANGERINE ON HEAD! ----
        if self.animal_type == "capybara":
            p.save()
            tx = -state.gaze_x * 6.0
            ty = -49.0 + math.sin(state.time * 3.5) * 1.2 - state.typing_bounce * 3.5
            p.translate(tx, ty)
            p.rotate(-state.head_rot * 0.45 + state.gaze_x * 8.0)
            p.setBrush(QColor("#FF9326"))
            p.setPen(QPen(outline, 2.8))
            p.drawEllipse(QPointF(0.0, 0.0), 15.0, 12.0)
            # Little green leaf
            leaf = QPainterPath()
            leaf.moveTo(0.0, -11.0)
            leaf.quadTo(9.0, -21.0, 14.0, -12.0)
            leaf.quadTo(7.0, -8.0, 0.0, -11.0)
            p.setBrush(QColor("#6AC44B"))
            p.setPen(QPen(outline, 2.2))
            p.drawPath(leaf)
            p.restore()

        p.restore()

        if state.is_sleepy:
            draw_sleepy_zzz(p, cx + 48.0, cy - 42.0, state.time, outline)

    def draw_body_overlay(self, p: QPainter, state: PetAnimState) -> None:
        """Softly blend animal chest/belly fill over the inner shoulder join so paws merge 100% into body."""
        pal = self._palette()
        cx = 274.0 + state.gaze_x * 2.5
        by = state.desk_y + 2.0
        breath_dy = state.breath * 1.8 - state.typing_bounce * 2.4

        p.save()
        p.setClipRect(QRectF(0.0, 0.0, 520.0, state.desk_y - 2.0))
        p.translate(cx, by)
        p.rotate(state.gaze_x * 2.6)
        p.scale(1.0 - state.breath * 0.01, 1.0 + state.breath * 0.018 + state.typing_bounce * 0.02)

        # Seamless inner body fill covering any arm-root overlap on the upper chest
        p.setPen(Qt.NoPen)
        p.setBrush(pal["body"])
        p.drawRoundedRect(QRectF(-44.0, -70.0 + breath_dy, 88.0, 62.0), 34.0, 30.0)
        p.setBrush(pal["belly"])
        p.drawEllipse(QPointF(state.gaze_x * 4.0, -10.0 + breath_dy), 33.0, 24.0)

        if self.animal_type == "white_cat":
            outline = pal["outline"]
            p.setPen(QPen(outline, 2.4))
            p.setBrush(QColor("#E95A6E"))
            p.drawRoundedRect(QRectF(-34.0, -52.0 + breath_dy, 68.0, 11.0), 5.0, 5.0)
            bell_x = state.gaze_x * 5.0 + math.sin(state.time * 14.0) * state.typing_energy * 2.5
            p.setBrush(QColor("#FFD34E"))
            p.drawEllipse(QPointF(bell_x, -40.0 + breath_dy), 7.5, 7.5)
            p.setPen(QPen(outline, 1.6))
            p.drawLine(QPointF(bell_x - 5.0, -40.0 + breath_dy), QPointF(bell_x + 5.0, -40.0 + breath_dy))
        p.restore()

    def draw_arms(self, p: QPainter, state: PetAnimState) -> None:
        pal = self._palette()
        is_wing = self.animal_type == "chick"
        sock_c = pal["belly"] if self.animal_type == "orange_cat" else None
        sr = QPointF(232.0 + state.gaze_x * 2.2, 202.0 + state.breath * 1.4)
        sl = QPointF(316.0 + state.gaze_x * 2.2, 202.0 + state.breath * 1.4)

        draw_chubby_animal_paw(
            p, sr, state.right_hand_pos, True,
            paw_color=pal["paw"], outline_color=pal["outline"],
            press_squash=state.right_hand_press, is_wing=is_wing, tip_color=sock_c,
        )
        draw_chubby_animal_paw(
            p, sl, state.left_hand_pos, False,
            paw_color=pal["paw"], outline_color=pal["outline"],
            press_squash=state.left_hand_press, is_wing=is_wing, tip_color=sock_c,
        )


def draw_parrot_wing_arm(
    p: QPainter,
    shoulder: QPointF,
    target: QPointF,
    is_viewer_left: bool,
    wing_gray: QColor,
    wing_blue: QColor,
    outline_color: QColor,
    press_squash: float = 0.0,
) -> None:
    """
    Draw an adorable plump chibi parrot wing (dove-gray covert feathers transitioning into
    cobalt-blue scalloped flight-feather tips) seamlessly emerging from the parrotlet's sides!
    """
    tip = QPointF(target.x(), target.y() + press_squash * 2.4)
    dx = tip.x() - shoulder.x()
    dy = tip.y() - shoulder.y()
    dist = max(1.0, math.hypot(dx, dy))

    # Gentle natural forward wing arc (no awkward outward splay)
    ctrl = QPointF(
        shoulder.x() + dx * 0.44 + (-1.0 if is_viewer_left else 1.0) * 5.0,
        shoulder.y() + dy * 0.56 + 2.0,
    )

    steps = 14
    pts: List[QPointF] = []
    for i in range(steps + 1):
        t = i / steps
        mt = 1.0 - t
        pts.append(QPointF(
            mt * mt * shoulder.x() + 2 * mt * t * ctrl.x() + t * t * tip.x(),
            mt * mt * shoulder.y() + 2 * mt * t * ctrl.y() + t * t * tip.y(),
        ))

    left_edge: List[QPointF] = []
    right_edge: List[QPointF] = []
    for i, pt in enumerate(pts):
        t = i / steps
        p_prev = pts[max(0, i - 1)]
        p_next = pts[min(steps, i + 1)]
        tx, ty = p_next.x() - p_prev.x(), p_next.y() - p_prev.y()
        tl = max(1e-4, math.hypot(tx, ty))
        nx, ny = -ty / tl, tx / tl
        # Plump teardrop wing profile: cozy shoulder -> softly fuller mid-wing -> rounded feather tip!
        half_w = 12.2 + 3.6 * math.sin(t * math.pi) - 1.6 * t + press_squash * 1.2 * t
        left_edge.append(QPointF(pt.x() + nx * half_w, pt.y() + ny * half_w))
        right_edge.append(QPointF(pt.x() - nx * half_w, pt.y() - ny * half_w))

    end_tan = pts[-1] - pts[-2]
    end_ang = math.atan2(end_tan.y(), end_tan.x())
    tip_r = 11.4 + press_squash * 1.2

    fill_path = QPainterPath()
    fill_path.moveTo(left_edge[0])
    for pt in left_edge[1:]:
        fill_path.lineTo(pt)
    for k in range(1, 9):
        a = end_ang + math.pi * 0.5 - (math.pi * k / 8.0)
        fill_path.lineTo(QPointF(tip.x() + math.cos(a) * tip_r, tip.y() + math.sin(a) * tip_r))
    for pt in reversed(right_edge):
        fill_path.lineTo(pt)
    fill_path.closeSubpath()

    # 1. Soft drop shadow beneath wing on keyboard/mouse
    p.setPen(Qt.NoPen)
    p.setBrush(QColor(15, 22, 36, 48))
    p.drawPath(fill_path.translated(0.0, 4.0))

    # 2. Base dove-gray wing fill
    p.setBrush(wing_gray)
    p.drawPath(fill_path)

    # 3. Clipped cobalt-blue flight-feather tip + subtle dove-gray feather scallops!
    p.save()
    p.setClipPath(fill_path)
    # Cobalt-blue primary feather tip gradient near the tapping end
    p.setPen(Qt.NoPen)
    p.setBrush(wing_blue)
    p.drawEllipse(tip, tip_r * 1.75, tip_r * 1.75)
    # Lighter sky-blue highlight sheen on wing tip
    p.setBrush(QColor(130, 185, 248, 95))
    p.drawEllipse(QPointF(tip.x() - math.cos(end_ang) * 4.0, tip.y() - math.sin(end_ang) * 4.0), tip_r * 0.85, tip_r * 0.65)
    # Subtle darker underside feather shading
    shade_c = QColor(wing_gray).darker(118)
    shade_c.setAlpha(125)
    shade_side = right_edge if is_viewer_left else left_edge
    sp = QPainterPath()
    sp.moveTo(shade_side[0])
    for pt in shade_side[1:]:
        sp.lineTo(pt)
    p.setPen(QPen(shade_c, 6.5, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
    p.setBrush(Qt.NoBrush)
    p.drawPath(sp)

    # Soft feather scallop line separating dove-gray coverts from cobalt flight feathers
    mid_pt = pts[int(steps * 0.52)]
    p.save()
    p.translate(mid_pt)
    p.rotate(math.degrees(end_ang))
    p.setPen(QPen(QColor("#5C6470"), 2.0, Qt.SolidLine, Qt.RoundCap))
    p.drawArc(QRectF(-7.0, -11.0, 12.0, 11.0), -60 * 16, 120 * 16)
    p.drawArc(QRectF(-7.0, 0.0, 12.0, 11.0), -60 * 16, 120 * 16)
    p.restore()
    p.restore()

    # 4. Crisp dark ink outline (open at shoulder root so wing melts seamlessly into body!)
    out_path = QPainterPath()
    out_path.moveTo(left_edge[1])
    for pt in left_edge[2:]:
        out_path.lineTo(pt)
    for k in range(1, 9):
        a = end_ang + math.pi * 0.5 - (math.pi * k / 8.0)
        out_path.lineTo(QPointF(tip.x() + math.cos(a) * tip_r, tip.y() + math.sin(a) * tip_r))
    for pt in reversed(right_edge[1:]):
        out_path.lineTo(pt)
    p.setBrush(Qt.NoBrush)
    p.setPen(QPen(outline_color, 3.3, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
    p.drawPath(out_path)

    # 5. Subtle cute feather tip notches at the very end of the wing
    p.save()
    p.translate(tip)
    p.rotate(math.degrees(end_ang))
    p.setPen(QPen(outline_color, 1.9, Qt.SolidLine, Qt.RoundCap))
    p.drawLine(QPointF(tip_r * 0.38, -3.6), QPointF(tip_r * 0.86, -3.2))
    p.drawLine(QPointF(tip_r * 0.38, 3.6), QPointF(tip_r * 0.86, 3.2))
    p.restore()


class ParrotSkin(BaseSkin):
    """
    Custom 2.5D Chibi Blue Pacific Parrotlet (藍太平洋鸚鵡) modeled directly after the user's pet bird:
    - Cornflower sky-blue face, crown & fluffy cheeks with deeper cobalt temple streaks
    - Dove-gray shoulders & animated wings with cobalt-blue flight-feather tips tapping keys & mouse!
    - Powder blue-gray plump belly
    - Curved creamy-pink parrot beak with cute waxy cere & signature freckle (chirps open on rapid typing!)
    - Glossy black bead eyes with delicate pale eye-ring & smooth cursor tracking
    """

    def __init__(self) -> None:
        self.skin_id = "parrot"
        self.display_name = "藍太平洋鸚鵡"
        self.category = "animal"

    def desk_theme(self) -> DeskTheme:
        return DeskTheme(
            style="parrot",
            frame_dark=QColor("#4B607D"),    # Soft dove-blue-gray retro case matching parrotlet body!
            frame_mid=QColor("#7892B5"),
            frame_trim=QColor("#F9C6D3"),    # Rosy pink beak/claw accent trim!
            plate_color=QColor("#2F3D52"),
            key_base=QColor("#FCFDFE"),
            key_accent=QColor("#BDD9FA"),    # Cornflower-blue feather modifiers!
            key_special=QColor("#F6AEBF"),   # Soft pink beak/claw hero keys!
            key_pressed=QColor("#5AA3F5"),
            led_color=QColor("#78BCFF"),
            knob_color=QColor("#F7C8D4"),
            knob_accent=QColor("#6DA9F2"),
            cable_color=QColor("#7AB3F5"),
            cable_accent=QColor("#F7C8D4"),
            pad_top=QColor("#4A5C75"),
            pad_bottom=QColor("#364559"),
            pad_stitch=QColor("#F7C2D0"),
            pad_motif=QColor("#9CC8FA"),
            mouse_body=QColor("#FCFDFE"),
            mouse_trim=QColor("#B6D5FA"),
            mouse_active=QColor("#5AA3F5"),
            mouse_right_active=QColor("#F59CB4"),
            win_title_l=QColor("#74AEF2"),
            win_title_r=QColor("#AECFF9"),
        )

    def head_center(self) -> QPointF:
        return QPointF(274.0, 134.0)

    def draw_back_and_body(self, p: QPainter, state: PetAnimState) -> None:
        outline = QColor("#252B38")
        cx = 274.0 + state.gaze_x * 2.5
        by = state.desk_y + 2.0
        breath_dy = state.breath * 1.8 - state.typing_bounce * 2.6

        p.save()
        p.setClipRect(QRectF(0.0, 0.0, 520.0, state.desk_y + 1.5))
        p.translate(cx, by)
        p.rotate(state.gaze_x * 2.4)
        p.scale(1.0 - state.breath * 0.01, 1.0 + state.breath * 0.018 + state.typing_bounce * 0.022)

        # 1. Little cobalt-blue tail feathers peeking playfully at back-right
        tail_wag = math.sin(state.time * 4.0) * 3.0 + state.typing_energy * math.sin(state.time * 18.0) * 6.0
        p.save()
        p.translate(46.0, -18.0 + breath_dy)
        p.rotate(-18.0 + tail_wag)
        tail = QPainterPath()
        tail.moveTo(0.0, -6.0)
        tail.quadTo(22.0, -14.0, 26.0, -2.0)
        tail.quadTo(22.0, 10.0, 0.0, 8.0)
        tail.closeSubpath()
        p.setBrush(QColor("#5488D4"))
        p.setPen(QPen(outline, 3.0, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
        p.drawPath(tail)
        p.restore()

        # 2. Plump silver-blue pear-shaped borb body
        body_path = QPainterPath()
        body_path.addRoundedRect(QRectF(-58.0, -82.0 + breath_dy, 116.0, 96.0), 50.0, 44.0)
        p.setBrush(QColor("#B6C5D6"))
        p.setPen(QPen(outline, 3.6))
        p.drawPath(body_path)

        # 3. Cute dove-gray folded wings hugging both sides (fluttering excitedly on rapid typing!)
        flutter = state.typing_energy * math.sin(state.time * 22.0) * 3.5
        for side in (-1, 1):
            p.save()
            p.translate(side * 46.0, -44.0 + breath_dy)
            p.rotate(side * (8.0 + flutter))
            wing = QPainterPath()
            wing.moveTo(-side * 12.0, -24.0)
            wing.cubicTo(side * 18.0, -20.0, side * 24.0, 14.0, side * 12.0, 42.0)
            wing.cubicTo(-side * 4.0, 44.0, -side * 18.0, 18.0, -side * 12.0, -24.0)
            wing.closeSubpath()
            p.setBrush(QColor("#858C95"))
            p.setPen(QPen(outline, 3.2, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
            p.drawPath(wing)

            p.save()
            p.setClipPath(wing)
            p.setPen(Qt.NoPen)
            p.setBrush(QColor("#4F82CE"))
            p.drawEllipse(QPointF(side * 6.0, 32.0), 14.0, 14.0)
            p.setPen(QPen(QColor("#69707A"), 2.0, Qt.SolidLine, Qt.RoundCap))
            p.setBrush(Qt.NoBrush)
            p.drawArc(QRectF(-10.0, -8.0, 20.0, 14.0), 200 * 16, 140 * 16)
            p.drawArc(QRectF(-10.0, 6.0, 20.0, 14.0), 200 * 16, 140 * 16)
            p.restore()
            p.restore()

        p.setPen(Qt.NoPen)
        p.setBrush(QColor("#CEDBE8"))
        p.drawEllipse(QPointF(state.gaze_x * 4.0, -14.0 + breath_dy), 34.0, 26.0)
        p.restore()

    def draw_body_overlay(self, p: QPainter, state: PetAnimState) -> None:
        # Soft fluffy belly blend right above the pink bird-leg hip tufts
        cx = 274.0 + state.gaze_x * 2.5
        by = state.desk_y + 2.0
        breath_dy = state.breath * 1.8 - state.typing_bounce * 2.6
        p.save()
        p.setClipRect(QRectF(0.0, 0.0, 520.0, state.desk_y - 4.0))
        p.translate(cx, by)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor("#C6D4E3"))
        p.drawEllipse(QPointF(state.gaze_x * 3.0, -28.0 + breath_dy), 32.0, 22.0)
        p.restore()

    def draw_head(self, p: QPainter, state: PetAnimState) -> None:
        outline = QColor("#252B38")
        cx = 274.0 + state.head_dx * 0.9
        cy = 136.0 + state.head_dy * 0.8 + state.breath * 2.0 - state.typing_bounce * 3.2

        face_px = state.gaze_x * 9.5
        face_py = state.gaze_y * 6.0

        p.save()
        p.translate(cx, cy)
        # Parrotlets love cute inquisitive head tilts when watching your cursor!
        p.rotate(state.head_rot * 1.05)

        # ---- 1. Round Cotton-Ball Parrotlet Head Silhouette (with fluffy puffed cheek fluffenchops!) ----
        head_path = QPainterPath()
        # Smooth plump dome narrowing slightly at crown and puffing softly at fluffy cheeks
        head_path.moveTo(0.0, -48.0)
        head_path.cubicTo(36.0, -48.0, 54.0, -24.0, 56.0, 4.0)
        head_path.cubicTo(60.0, 26.0, 44.0, 45.0, 0.0, 45.0)
        head_path.cubicTo(-44.0, 45.0, -60.0, 26.0, -56.0, 4.0)
        head_path.cubicTo(-54.0, -24.0, -36.0, -48.0, 0.0, -48.0)
        head_path.closeSubpath()

        # Fill base soft silvery-blue back of head
        p.setBrush(QColor("#A3B8D4"))
        p.setPen(Qt.NoPen)
        p.drawPath(head_path)

        # Clipped vivid cornflower-blue face & forehead mask + cobalt temple eye-streaks!
        p.save()
        p.setClipPath(head_path)

        # Soft dove-gray nape shading at very outer edges of head (like photo 1!)
        p.setBrush(QColor("#92A2B8"))
        p.drawEllipse(QPointF(-face_px * 0.6, -24.0), 66.0, 42.0)

        # Bright cornflower sky-blue front face, forehead & fluffy puffed cheeks!
        mask_grad = QRadialGradient(QPointF(face_px * 0.85, -4.0 + face_py * 0.6), 54.0)
        mask_grad.setColorAt(0.0, QColor("#8BC2FA"))   # luminous sky-blue forehead/face
        mask_grad.setColorAt(0.68, QColor("#71ABF0"))  # rich periwinkle-blue cheeks
        mask_grad.setColorAt(1.0, QColor("#8FAED4"))   # blends into soft silver-blue nape
        p.setBrush(QBrush(mask_grad))
        p.drawEllipse(QPointF(face_px * 0.85, 2.0 + face_py * 0.6), 50.0, 44.0)

        # Signature Pacific Parrotlet cobalt-blue streak behind each eye!
        p.setBrush(QColor(72, 126, 212, 165))
        p.drawEllipse(QPointF(face_px - 34.0, face_py + 2.0), 14.0, 9.5)
        p.drawEllipse(QPointF(face_px + 34.0, face_py + 2.0), 14.0, 9.5)

        # Soft fluffy cheek highlight & rosy typing blush
        blush_a = 55 + int(state.typing_energy * 110)
        p.setBrush(QColor(255, 165, 185, blush_a))
        p.drawEllipse(QPointF(face_px - 32.0, face_py + 16.0), 10.5, 6.5)
        p.drawEllipse(QPointF(face_px + 32.0, face_py + 16.0), 10.5, 6.5)

        # Cute subtle feather texture tufts at bottom fluffy cheek rim
        p.setPen(QPen(QColor(95, 145, 212, 110), 2.0, Qt.SolidLine, Qt.RoundCap))
        for dx_f in (-22.0, 0.0, 22.0):
            p.drawArc(QRectF(face_px + dx_f - 7.0, face_py + 28.0, 14.0, 9.0), 200 * 16, 140 * 16)
        p.restore()

        # Crisp dark ink head outline (plus cute tiny top head-feather fluff!)
        p.setBrush(Qt.NoBrush)
        p.setPen(QPen(outline, 3.7, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
        p.drawPath(head_path)

        # Tiny fluffy crown feather wisp on top
        p.save()
        p.translate(face_px * 0.25, -47.0)
        p.rotate(-state.gaze_x * 6.0 + math.sin(state.time * 5.0) * 3.0)
        tuft = QPainterPath()
        tuft.moveTo(-4.0, 2.0)
        tuft.quadTo(-2.0, -10.0, 6.0, -6.0)
        tuft.quadTo(2.0, -1.0, 5.0, 2.0)
        p.setBrush(QColor("#86BEFA"))
        p.setPen(QPen(outline, 2.6, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
        p.drawPath(tuft)
        p.restore()

        # ---- 2. Glossy Black Bead Eyes with Delicate Pale Parrot Eye-Ring! ----
        eye_y = face_py - 2.0
        eye_sep = 25.0
        is_happy = state.typing_energy > 0.72
        closed = state.blink > 0.65

        for side in (-1, 1):
            ex = face_px + side * eye_sep
            if is_happy:
                p.setPen(QPen(outline, 3.5, Qt.SolidLine, Qt.RoundCap))
                p.setBrush(Qt.NoBrush)
                arc = QPainterPath()
                arc.moveTo(ex - 7.5, eye_y + 2.0)
                arc.quadTo(ex, eye_y - 8.0, ex + 7.5, eye_y + 2.0)
                p.drawPath(arc)
            elif closed or state.is_sleepy:
                # Peaceful sleeping / blinking feathered eyelid curve
                p.setPen(QPen(outline, 3.3, Qt.SolidLine, Qt.RoundCap))
                p.setBrush(Qt.NoBrush)
                arc = QPainterPath()
                arc.moveTo(ex - 7.5, eye_y + 1.0)
                arc.quadTo(ex, eye_y + 6.0, ex + 7.5, eye_y + 1.0)
                p.drawPath(arc)
            else:
                sy_eye = max(0.15, 1.0 - state.blink * 0.9)
                p.save()
                p.translate(ex, eye_y)
                p.scale(1.0, sy_eye)
                # Subtle pale silvery-white parrot eye-ring (real parrotlet feature!)
                p.setPen(Qt.NoPen)
                p.setBrush(QColor(232, 240, 250, 210))
                p.drawEllipse(QPointF(0.0, 0.0), 9.4, 9.6)
                # Glossy jet-black bead eye
                p.setBrush(QColor("#171A22"))
                p.drawEllipse(QPointF(state.gaze_x * 1.4, state.gaze_y * 1.2), 7.6, 7.9)
                # Sparkling double catchlights tracking cursor!
                p.setBrush(QColor("#FFFFFF"))
                p.drawEllipse(QPointF(-2.2 + state.gaze_x * 2.6, -2.6 + state.gaze_y * 2.0), 2.7, 2.7)
                p.drawEllipse(QPointF(2.4 + state.gaze_x * 2.0, 2.4 + state.gaze_y * 1.6), 1.3, 1.3)
                p.restore()

        # ---- 3. Plump Curved Creamy-Pink Parrot Beak (with waxy cere & happy chirp open!) ----
        bx = face_px
        by_b = face_py + 6.0
        chirp_open = state.typing_bounce * 4.5 + (state.typing_energy * 2.8 if state.typing_energy > 0.45 else 0.0)

        # Lower mandible peeking cleanly when happily chirping / typing!
        if chirp_open > 0.6:
            p.setBrush(QColor("#C88E90"))
            p.setPen(QPen(outline, 2.2))
            p.drawEllipse(QPointF(bx, by_b + 9.0 + chirp_open * 0.55), 6.2, 4.5 + chirp_open * 0.35)
            p.setBrush(QColor("#E3A4A4"))
            p.setPen(Qt.NoPen)
            p.drawEllipse(QPointF(bx, by_b + 8.5 + chirp_open * 0.4), 3.6, 2.2)

        # Curved plump upper parrot beak (shield/heart-curved tip — unmistakably a parrot beak!)
        beak_path = QPainterPath()
        beak_path.moveTo(bx - 10.0, by_b - 1.0)
        beak_path.cubicTo(bx - 8.5, by_b - 7.5, bx + 8.5, by_b - 7.5, bx + 10.0, by_b - 1.0)
        beak_path.cubicTo(bx + 10.5, by_b + 7.5, bx + 4.5, by_b + 14.5, bx, by_b + 15.5)
        beak_path.cubicTo(bx - 4.5, by_b + 14.5, bx - 10.5, by_b + 7.5, bx - 10.0, by_b - 1.0)
        beak_path.closeSubpath()

        p.setBrush(QColor("#F3D2CE"))  # Creamy peach-pink parrotlet beak!
        p.setPen(QPen(outline, 2.5, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
        p.drawPath(beak_path)

        # Soft rosy-pink lower-beak shading + cute top waxy cere + 2 tiny nostrils + tiny signature beak freckle!
        p.save()
        p.setClipPath(beak_path)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor("#E0B2AD"))
        p.drawEllipse(QPointF(bx + 3.0, by_b + 10.0), 9.0, 8.0)
        # Soft glossy highlight on upper beak bridge
        p.setBrush(QColor(255, 250, 248, 170))
        p.drawEllipse(QPointF(bx - 2.5, by_b + 2.5), 3.6, 2.4)
        # Top waxy cere band
        p.setBrush(QColor("#EBC3BF"))
        p.drawEllipse(QPointF(bx, by_b - 4.5), 9.5, 4.2)
        # Two tiny nostril dots
        p.setBrush(QColor("#6E5052"))
        p.drawEllipse(QPointF(bx - 3.0, by_b - 3.2), 1.1, 1.1)
        p.drawEllipse(QPointF(bx + 3.0, by_b - 3.2), 1.1, 1.1)
        # Cute tiny signature freckle dot on the side of its beak (from user's photo 2!)
        p.setBrush(QColor("#9E7774"))
        p.drawEllipse(QPointF(bx + 3.6, by_b + 7.2), 1.3, 1.2)
        p.restore()

        # Re-stroke beak outline crisply
        p.setBrush(Qt.NoBrush)
        p.setPen(QPen(outline, 2.4, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
        p.drawPath(beak_path)

        p.restore()

        if state.is_sleepy:
            draw_sleepy_zzz(p, cx + 48.0, cy - 42.0, state.time, outline)

    def draw_arms(self, p: QPainter, state: PetAnimState) -> None:
        outline = QColor("#252B38")
        leg_c = QColor("#E4B6B2")    # Cute pinkish parrotlet legs & feet (雞爪!)
        claw_c = QColor("#3A2A2D")   # Tiny dark curved claws
        fluff_c = QColor("#B6C5D6")  # Soft silver-blue fluffy thigh feathers

        hr = QPointF(244.0 + state.gaze_x * 2.2, 212.0 + state.breath * 1.4)
        hl = QPointF(304.0 + state.gaze_x * 2.2, 212.0 + state.breath * 1.4)

        draw_bird_claw_arm(
            p, hr, state.right_hand_pos, True,
            leg_color=leg_c, claw_color=claw_c, fluff_color=fluff_c,
            outline_color=outline, press_squash=state.right_hand_press,
        )
        draw_bird_claw_arm(
            p, hl, state.left_hand_pos, False,
            leg_color=leg_c, claw_color=claw_c, fluff_color=fluff_c,
            outline_color=outline, press_squash=state.left_hand_press,
        )


class CustomImageSkin(BaseSkin):
    """Single-image custom skin imported by the user (supports transparent PNG or auto-cropped image)."""

    def __init__(self, skin_id: str, display_name: str, image_path: Path) -> None:
        self.skin_id = skin_id
        self.display_name = display_name
        self.category = "custom"
        self.image_path = image_path
        im = QImage(str(image_path))
        self.img = im.convertToFormat(QImage.Format_ARGB32_Premultiplied) if not im.isNull() else None

    def head_center(self) -> QPointF:
        return QPointF(274.0, 134.0)

    def draw_back_and_body(self, p: QPainter, state: PetAnimState) -> None:
        pass

    def draw_head(self, p: QPainter, state: PetAnimState) -> None:
        if self.img is None or self.img.isNull():
            return
        max_w, max_h = 190.0, 195.0
        scale = min(max_w / max(1, self.img.width()), max_h / max(1, self.img.height()))
        dw = self.img.width() * scale
        dh = self.img.height() * scale

        p.save()
        p.setClipRect(QRectF(0.0, 0.0, 520.0, state.desk_y + 1.5))
        pivot = QPointF(274.0 + state.head_dx * 0.85, state.desk_y + state.breath * 1.8 - state.typing_bounce * 3.0)
        p.translate(pivot)
        p.rotate(state.head_rot * 0.75)
        t25 = QTransform()
        t25.scale(1.0 - abs(state.gaze_x) * 0.04, 1.0 + state.breath * 0.015)
        p.setTransform(t25, True)
        p.setRenderHint(QPainter.SmoothPixmapTransform, True)
        p.drawImage(QRectF(-dw * 0.5, -dh + 10.0 + state.head_dy * 0.5, dw, dh), self.img)
        p.restore()

    def draw_arms(self, p: QPainter, state: PetAnimState) -> None:
        sr = QPointF(228.0 + state.gaze_x * 2.0, 206.0)
        sl = QPointF(320.0 + state.gaze_x * 2.0, 206.0)
        draw_chubby_animal_paw(
            p, sr, state.right_hand_pos, True,
            paw_color=QColor("#FFFFFF"), outline_color=QColor("#232630"),
            press_squash=state.right_hand_press,
        )
        draw_chubby_animal_paw(
            p, sl, state.left_hand_pos, False,
            paw_color=QColor("#FFFFFF"), outline_color=QColor("#232630"),
            press_squash=state.left_hand_press,
        )


def _theme_from_dict(raw: Optional[dict], skin_dir: Optional[Path] = None) -> DeskTheme:
    if not raw:
        return DeskTheme()
    kwargs: dict = {}
    for str_key in ("style", "win_style", "desk_buddy"):
        if str_key in raw and isinstance(raw[str_key], str):
            kwargs[str_key] = raw[str_key]
    color_keys = (
        "frame_dark", "frame_mid", "frame_trim", "plate_color", "outline",
        "key_base", "key_accent", "key_special", "key_space", "key_pressed", "key_shadow",
        "led_color", "led_color_2", "knob_color", "knob_accent", "cable_color", "cable_accent",
        "pad_top", "pad_bottom", "pad_stitch", "pad_motif",
        "mouse_body", "mouse_trim", "mouse_active", "mouse_right_active",
        "win_title_l", "win_title_r",
    )
    for key in color_keys:
        if key in raw:
            kwargs[key] = QColor(raw[key])
    if skin_dir is not None and isinstance(raw.get("spacebar_art"), str):
        art_path = skin_dir / raw["spacebar_art"]
        if art_path.exists():
            im = QImage(str(art_path))
            if not im.isNull():
                kwargs["spacebar_art"] = im.convertToFormat(QImage.Format_ARGB32_Premultiplied)
    return DeskTheme(**kwargs)


def load_all_skins(include_packs: bool = True) -> Dict[str, BaseSkin]:
    skins: Dict[str, BaseSkin] = {}

    # 1. Optional modular layered sprite skin packs (loaded dynamically from assets/skins/<id>/ or ./skins/<id>/)
    if include_packs:
        pack_entries: list[tuple[int, str, Path, dict]] = []
        seen_ids: set[str] = set()
        for root_dir in (SKINS_DIR, EXTERNAL_SKINS_DIR):
            if not root_dir.exists():
                continue
            for sub in sorted(root_dir.iterdir()):
                if not sub.is_dir() or sub.name.startswith("_") or sub.name == "custom":
                    continue
                if sub.name in seen_ids:
                    continue
                if (sub / "head.png").exists() and (sub / "meta.json").exists():
                    try:
                        meta = json.loads((sub / "meta.json").read_text(encoding="utf-8"))
                    except Exception:
                        meta = {}
                    seen_ids.add(sub.name)
                    pack_entries.append((int(meta.get("sort_order", 50)), sub.name, sub, meta))

        for _order, sid, sdir, meta in sorted(pack_entries, key=lambda x: (x[0], x[1])):
            arm_style = meta.get("arm_style", {
                "sleeve": "#F5F7FA",
                "cuff": "#294D8A",
                "cuff_trim": "#E2BF70",
                "glove": None,
                "glove_accent": None,
                "outline": "#231919",
            })
            skins[sid] = SpriteChibiSkin(
                skin_id=sid,
                display_name=str(meta.get("display_name", sid)),
                skin_dir=sdir,
                theme=_theme_from_dict(meta.get("theme"), skin_dir=sdir),
                arm_style=arm_style,
                category=str(meta.get("category", "anime")),
            )

    # 2. Built-in 100% original 2.5D vector animals (zero external assets, zero copyright issues!)
    skins["parrot"] = ParrotSkin()
    for animal_id in ("orange_cat", "shiba", "chick", "white_cat", "capybara"):
        skins[animal_id] = VectorAnimalSkin(animal_id)

    # 3. User custom imported skins (portable custom_skins/ or assets/skins/custom/)
    if CUSTOM_SKINS_DIR.exists():
        for fp in sorted(CUSTOM_SKINS_DIR.iterdir()):
            if fp.suffix.lower() in (".png", ".jpg", ".jpeg", ".webp"):
                cid = f"custom:{fp.stem}"
                skins[cid] = CustomImageSkin(cid, f"自訂：{fp.stem}", fp)

    return skins
