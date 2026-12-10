from __future__ import annotations

from typing import TYPE_CHECKING, Dict

from PySide6.QtCore import QPoint, QSize, Qt, QTimer
from PySide6.QtGui import QAction, QColor, QIcon, QImage, QPainter, QPixmap
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QMenu,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QSlider,
    QVBoxLayout,
    QWidget,
)

from skins import BaseSkin, CustomImageSkin, PetAnimState

if TYPE_CHECKING:
    from pet_window import DesktopPetWindow


SLEEP_OPTIONS = [
    (15, "15 秒"),
    (35, "35 秒（預設）"),
    (60, "1 分鐘"),
    (180, "3 分鐘"),
    (0, "永不休眠"),
]


def render_skin_thumbnail(skin: BaseSkin, size: int = 72) -> QPixmap:
    """Render a crisp live square head thumbnail for the skin selector cards."""
    if isinstance(skin, CustomImageSkin) and skin.img is not None and not skin.img.isNull():
        pix = QPixmap.fromImage(skin.img)
        return pix.scaled(size, size, Qt.KeepAspectRatio, Qt.SmoothTransformation)

    img = QImage(QSize(size, size), QImage.Format_ARGB32_Premultiplied)
    img.fill(Qt.transparent)
    p = QPainter(img)
    p.setRenderHint(QPainter.Antialiasing, True)
    p.setRenderHint(QPainter.SmoothPixmapTransform, True)

    # Center on the skin's head center
    hc = skin.head_center()
    scale = size / 195.0
    p.translate(size * 0.5, size * 0.56)
    p.scale(scale, scale)
    p.translate(-hc.x(), -hc.y())
    skin.draw_head(p, PetAnimState())
    p.end()
    return QPixmap.fromImage(img)


class SettingsDialog(QDialog):
    """Sleek visual settings panel for the desktop pet — no need to rely on right-click menus."""

    def __init__(self, pet: "DesktopPetWindow") -> None:
        super().__init__(None)
        self.pet = pet
        self._skin_buttons: Dict[str, QPushButton] = {}

        self.setWindowTitle("桌寵設定中心")
        self.setWindowFlags(Qt.Window | Qt.WindowStaysOnTopHint | Qt.WindowCloseButtonHint)
        self.setFixedWidth(442)
        self.setMaximumHeight(740)

        self.setStyleSheet("""
            QDialog {
                background-color: #1A1F2B;
                color: #EEF3FA;
                font-family: 'Microsoft JhengHei UI', 'Segoe UI';
                font-size: 9.5pt;
            }
            QLabel#SectionTitle {
                color: #9EC8F0;
                font-size: 9.5pt;
                font-weight: bold;
                padding-top: 4px;
            }
            QFrame#CardBox {
                background-color: #232A3A;
                border: 1px solid #323D54;
                border-radius: 10px;
            }
            QPushButton#SkinCard {
                background-color: #262E40;
                border: 2px solid #34405A;
                border-radius: 10px;
                color: #E7EEF8;
                padding: 6px 4px;
                font-size: 8.5pt;
                font-weight: bold;
            }
            QPushButton#SkinCard:hover {
                background-color: #2F3A52;
                border-color: #5DA9E9;
            }
            QPushButton#SkinCard[selected="true"] {
                background-color: #284263;
                border: 2px solid #59BDFF;
                color: #FFFFFF;
            }
            QPushButton#PrimaryBtn {
                background-color: #3894E6;
                border: none;
                border-radius: 7px;
                color: #FFFFFF;
                font-weight: bold;
                padding: 7px 14px;
            }
            QPushButton#PrimaryBtn:hover { background-color: #4CA5F5; }
            QPushButton#SecondaryBtn {
                background-color: #2C3548;
                border: 1px solid #3F4C68;
                border-radius: 7px;
                color: #E2EAF6;
                padding: 6px 12px;
            }
            QPushButton#SecondaryBtn:hover {
                background-color: #364159;
                border-color: #5C7299;
            }
            QPushButton#DangerBtn {
                background-color: #46262F;
                border: 1px solid #753A4A;
                border-radius: 7px;
                color: #FFC9D4;
                padding: 6px 12px;
            }
            QPushButton#DangerBtn:hover { background-color: #5E303D; }
            QCheckBox {
                spacing: 8px;
                color: #E8EFF8;
                padding: 3px 2px;
            }
            QCheckBox::indicator {
                width: 17px;
                height: 17px;
                border-radius: 4px;
                border: 1.5px solid #556687;
                background-color: #1B212E;
            }
            QCheckBox::indicator:checked {
                background-color: #45A6F5;
                border-color: #79C7FF;
            }
            QSlider::groove:horizontal {
                height: 6px;
                background: #171C26;
                border-radius: 3px;
            }
            QSlider::sub-page:horizontal {
                background: #4CAEFF;
                border-radius: 3px;
            }
            QSlider::handle:horizontal {
                width: 16px;
                height: 16px;
                margin: -5px 0;
                border-radius: 8px;
                background: #FFFFFF;
                border: 2px solid #4CAEFF;
            }
            QComboBox {
                background-color: #1B212E;
                color: #EEF3FA;
                border: 1px solid #404E6B;
                border-radius: 6px;
                padding: 4px 10px;
            }
            QComboBox QAbstractItemView {
                background-color: #222938;
                color: #EEF3FA;
                selection-background-color: #3888D6;
            }
            QScrollArea { border: none; background: transparent; }
        """)

        root = QVBoxLayout(self)
        root.setContentsMargins(14, 10, 14, 10)
        root.setSpacing(8)

        # ---- Header ----
        header = QHBoxLayout()
        title_lbl = QLabel("⚙ 桌寵外觀與互動設定")
        title_lbl.setStyleSheet("font-size: 12pt; font-weight: bold; color: #FFFFFF;")
        header.addWidget(title_lbl)
        header.addStretch()
        root.addLayout(header)

        # ---- 1. Skin Selector Grid ----
        lbl_skin = QLabel("選擇外觀（點擊切換，自訂圖片可右鍵刪除）")
        lbl_skin.setObjectName("SectionTitle")
        root.addWidget(lbl_skin)

        self._skin_scroll = QScrollArea()
        self._skin_scroll.setWidgetResizable(True)
        self._skin_scroll.setFixedHeight(192)
        self._skin_grid_host = QWidget()
        self._skin_grid_host.setStyleSheet("background: transparent;")
        self._skin_grid = QGridLayout(self._skin_grid_host)
        self._skin_grid.setContentsMargins(2, 2, 6, 2)
        self._skin_grid.setSpacing(8)
        self._skin_scroll.setWidget(self._skin_grid_host)
        root.addWidget(self._skin_scroll)

        imp_btn = QPushButton("＋ 匯入自訂角色圖片 (.png / .jpg)")
        imp_btn.setObjectName("SecondaryBtn")
        imp_btn.setCursor(Qt.PointingHandCursor)
        imp_btn.clicked.connect(self._on_import_clicked)
        root.addWidget(imp_btn)

        # ---- 2. Scale & Sleep Box ----
        size_box = QFrame()
        size_box.setObjectName("CardBox")
        sb_lay = QVBoxLayout(size_box)
        sb_lay.setContentsMargins(12, 10, 12, 10)
        sb_lay.setSpacing(8)

        scale_row = QHBoxLayout()
        scale_row.addWidget(QLabel("縮放大小"))
        scale_row.addStretch()
        self._scale_val_lbl = QLabel("100%")
        self._scale_val_lbl.setStyleSheet("color: #7AC8FF; font-weight: bold;")
        scale_row.addWidget(self._scale_val_lbl)
        sb_lay.addLayout(scale_row)

        self._scale_slider = QSlider(Qt.Horizontal)
        self._scale_slider.setRange(55, 185)
        self._scale_slider.setSingleStep(5)
        self._scale_slider.valueChanged.connect(self._on_scale_changed)
        sb_lay.addWidget(self._scale_slider)

        sleep_row = QHBoxLayout()
        sleep_row.addWidget(QLabel("閒置自動打瞌睡"))
        sleep_row.addStretch()
        self._sleep_combo = QComboBox()
        for sec, label in SLEEP_OPTIONS:
            self._sleep_combo.addItem(label, sec)
        self._sleep_combo.currentIndexChanged.connect(self._on_sleep_changed)
        sleep_row.addWidget(self._sleep_combo)
        sb_lay.addLayout(sleep_row)

        root.addWidget(size_box)

        # ---- 3. Toggles Box ----
        tog_box = QFrame()
        tog_box.setObjectName("CardBox")
        tb_lay = QVBoxLayout(tog_box)
        tb_lay.setContentsMargins(12, 8, 12, 8)
        tb_lay.setSpacing(3)

        self._chk_track = QCheckBox("頭部與眼睛即時跟隨滑鼠游標")
        self._chk_track.toggled.connect(self.pet._toggle_head_tracking)
        tb_lay.addWidget(self._chk_track)

        self._chk_status = QCheckBox("顯示復古狀態小視窗（打字中／今日按鍵）")
        self._chk_status.toggled.connect(self.pet._toggle_status_window)
        tb_lay.addWidget(self._chk_status)

        self._chk_top = QCheckBox("始終置頂顯示（浮在所有視窗上方）")
        self._chk_top.toggled.connect(self.pet.set_always_on_top)
        tb_lay.addWidget(self._chk_top)

        self._chk_lock = QCheckBox("鎖定位置（防止左鍵誤拖移動）")
        self._chk_lock.toggled.connect(self.pet._toggle_locked)
        tb_lay.addWidget(self._chk_lock)

        self._chk_ct = QCheckBox("點擊穿透模式（滑鼠點穿後方視窗；系統匣可取消）")
        self._chk_ct.toggled.connect(self.pet.set_click_through)
        tb_lay.addWidget(self._chk_ct)

        root.addWidget(tog_box)

        # ---- 3.5 Game Input Compatibility Box ----
        game_box = QFrame()
        game_box.setObjectName("CardBox")
        gm_lay = QHBoxLayout(game_box)
        gm_lay.setContentsMargins(12, 8, 12, 8)
        gm_lay.setSpacing(8)

        if self.pet.is_admin:
            admin_lbl = QLabel("✓ 管理員遊戲模式已啟用（Raw Input＋手把＋高權限遊戲）")
            admin_lbl.setStyleSheet("color: #7BE495; font-weight: bold; font-size: 8.6pt;")
            gm_lay.addWidget(admin_lbl)
        else:
            admin_lbl = QLabel("高權限遊戲無反應？（已支援 Raw Input＋手把）")
            admin_lbl.setStyleSheet("color: #BFD0E6; font-size: 8.5pt;")
            gm_lay.addWidget(admin_lbl)
            gm_lay.addStretch()
            admin_btn = QPushButton("🛡 以管理員重啟")
            admin_btn.setObjectName("SecondaryBtn")
            admin_btn.setCursor(Qt.PointingHandCursor)
            admin_btn.setToolTip(
                "部分 PC 遊戲以系統管理員權限執行時，\n"
                "Windows 會基於安全隔離（UIPI）阻擋一般程式讀取按鍵。\n"
                "點擊此按鈕以管理員身分重新啟動桌寵即可解決。"
            )
            admin_btn.clicked.connect(self.pet.relaunch_as_admin)
            gm_lay.addWidget(admin_btn)

        root.addWidget(game_box)

        # ---- 4. Live Daily Stats Box ----
        stat_box = QFrame()
        stat_box.setObjectName("CardBox")
        st_lay = QHBoxLayout(stat_box)
        st_lay.setContentsMargins(12, 8, 12, 8)

        self._stats_lbl = QLabel("今日：0 鍵  ·  0 次點擊")
        self._stats_lbl.setStyleSheet("color: #CFE6FF; font-weight: bold;")
        st_lay.addWidget(self._stats_lbl)
        st_lay.addStretch()

        reset_btn = QPushButton("重置計數")
        reset_btn.setObjectName("SecondaryBtn")
        reset_btn.setCursor(Qt.PointingHandCursor)
        reset_btn.clicked.connect(self._on_reset_stats)
        st_lay.addWidget(reset_btn)
        root.addWidget(stat_box)

        # ---- Footer Buttons ----
        foot = QHBoxLayout()
        hide_btn = QPushButton("隱藏桌寵")
        hide_btn.setObjectName("SecondaryBtn")
        hide_btn.setCursor(Qt.PointingHandCursor)
        hide_btn.clicked.connect(self.pet._toggle_visibility)
        foot.addWidget(hide_btn)

        restart_btn = QPushButton("↻ 重新啟動")
        restart_btn.setObjectName("SecondaryBtn")
        restart_btn.setCursor(Qt.PointingHandCursor)
        restart_btn.clicked.connect(self.pet.restart_app)
        foot.addWidget(restart_btn)

        quit_btn = QPushButton("結束桌寵")
        quit_btn.setObjectName("DangerBtn")
        quit_btn.setCursor(Qt.PointingHandCursor)
        quit_btn.clicked.connect(self.pet.quit_app)
        foot.addWidget(quit_btn)

        foot.addStretch()

        done_btn = QPushButton("完成")
        done_btn.setObjectName("PrimaryBtn")
        done_btn.setCursor(Qt.PointingHandCursor)
        done_btn.clicked.connect(self.hide)
        foot.addWidget(done_btn)
        root.addLayout(foot)

        # Refresh live stats every 400ms while visible
        self._stat_timer = QTimer(self)
        self._stat_timer.setInterval(400)
        self._stat_timer.timeout.connect(self._refresh_stats)
        self._stat_timer.start()

        self.rebuild_skin_grid()
        self.sync_from_pet()

    def rebuild_skin_grid(self) -> None:
        while self._skin_grid.count():
            item = self._skin_grid.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        self._skin_buttons.clear()

        ordered = []
        for cat in ("anime", "animal", "custom"):
            ordered.extend(s for s in self.pet.skins.values() if s.category == cat)

        cols = 4
        for idx, skin in enumerate(ordered):
            r, c = divmod(idx, cols)
            btn = QPushButton()
            btn.setObjectName("SkinCard")
            btn.setCursor(Qt.PointingHandCursor)
            btn.setFixedHeight(92)

            lay = QVBoxLayout(btn)
            lay.setContentsMargins(3, 5, 3, 5)
            lay.setSpacing(2)

            pic_lbl = QLabel()
            pic_lbl.setAlignment(Qt.AlignCenter)
            pic_lbl.setPixmap(render_skin_thumbnail(skin, 56))
            pic_lbl.setAttribute(Qt.WA_TransparentForMouseEvents, True)
            lay.addWidget(pic_lbl)

            short_name = skin.display_name.split(" (")[0]
            if skin.category == "custom":
                short_name = short_name.removeprefix("自訂：")
                if len(short_name) > 7:
                    short_name = short_name[:6] + "…"
                btn.setToolTip(f"{skin.display_name}\n左鍵切換外觀｜右鍵可刪除此自訂圖片")
                btn.setContextMenuPolicy(Qt.CustomContextMenu)
                btn.customContextMenuRequested.connect(
                    lambda pos, b=btn, sid=skin.skin_id, name=skin.display_name: self._show_custom_card_menu(b, sid, name, pos)
                )
            else:
                btn.setToolTip(skin.display_name)

            name_lbl = QLabel(short_name)
            name_lbl.setAlignment(Qt.AlignCenter)
            name_lbl.setStyleSheet("font-size: 8.2pt; color: #EFF5FF; background: transparent;")
            name_lbl.setAttribute(Qt.WA_TransparentForMouseEvents, True)
            lay.addWidget(name_lbl)

            btn.clicked.connect(lambda _c=False, sid=skin.skin_id: self._select_skin(sid))
            self._skin_grid.addWidget(btn, r, c)
            self._skin_buttons[skin.skin_id] = btn

        self._highlight_active_skin()

    def _show_custom_card_menu(self, btn: QPushButton, skin_id: str, display_name: str, pos: QPoint) -> None:
        menu = QMenu(self)
        menu.setStyleSheet(
            "QMenu { background-color: #1F2430; color: #F0F4FA; border: 1px solid #3D475C; "
            "border-radius: 8px; padding: 4px; font-family: 'Microsoft JhengHei UI'; font-size: 9pt; }"
            "QMenu::item { padding: 6px 18px 6px 12px; border-radius: 5px; }"
            "QMenu::item:selected { background-color: #3B82C4; color: #FFFFFF; }"
            "QMenu::separator { height: 1px; background: #364055; margin: 4px 8px; }"
        )
        use_act = QAction("套用此外觀", menu)
        use_act.triggered.connect(lambda: self._select_skin(skin_id))
        menu.addAction(use_act)

        menu.addSeparator()

        del_act = QAction("刪除自訂圖片", menu)
        del_act.triggered.connect(lambda: self._confirm_delete_custom_skin(skin_id, display_name))
        menu.addAction(del_act)

        menu.exec(btn.mapToGlobal(pos))

    def _confirm_delete_custom_skin(self, skin_id: str, display_name: str) -> None:
        clean_name = display_name.removeprefix("自訂：")
        box = QMessageBox(self)
        box.setWindowTitle("刪除自訂圖片")
        box.setText(f"確定要刪除自訂外觀「{clean_name}」嗎？")
        box.setIcon(QMessageBox.Question)
        yes_btn = box.addButton("刪除", QMessageBox.DestructiveRole)
        box.addButton("取消", QMessageBox.RejectRole)
        box.setStyleSheet(
            "QMessageBox { background-color: #1E2432; color: #EEF3FA; font-family: 'Microsoft JhengHei UI'; }"
            "QLabel { color: #EEF3FA; }"
            "QPushButton { background-color: #2D374B; color: #EEF3FA; border: 1px solid #445370; "
            "border-radius: 6px; padding: 5px 14px; min-width: 60px; }"
            "QPushButton:hover { background-color: #3B4963; }"
        )
        box.exec()
        if box.clickedButton() == yes_btn:
            if self.pet.delete_custom_skin(skin_id):
                self.rebuild_skin_grid()
                self.sync_from_pet()

    def _highlight_active_skin(self) -> None:
        active_id = self.pet.current_skin.skin_id
        for sid, btn in self._skin_buttons.items():
            btn.setProperty("selected", "true" if sid == active_id else "false")
            btn.style().unpolish(btn)
            btn.style().polish(btn)

    def sync_from_pet(self) -> None:
        s = self.pet.settings
        self._scale_slider.blockSignals(True)
        pct = int(round(s.scale * 100))
        self._scale_slider.setValue(pct)
        self._scale_val_lbl.setText(f"{pct}%")
        self._scale_slider.blockSignals(False)

        self._sleep_combo.blockSignals(True)
        idx = 1
        for i, (sec, _) in enumerate(SLEEP_OPTIONS):
            if sec == s.sleep_timeout_sec:
                idx = i
                break
        self._sleep_combo.setCurrentIndex(idx)
        self._sleep_combo.blockSignals(False)

        for chk, val in (
            (self._chk_track, s.head_tracking),
            (self._chk_status, s.show_status_window),
            (self._chk_top, s.always_on_top),
            (self._chk_lock, s.locked),
            (self._chk_ct, s.click_through),
        ):
            chk.blockSignals(True)
            chk.setChecked(val)
            chk.blockSignals(False)

        self._highlight_active_skin()
        self._refresh_stats(force=True)

    def _refresh_stats(self, force: bool = False) -> None:
        if not force and not self.isVisible():
            return
        self._stats_lbl.setText(f"今日：{self.pet.stats.keys:,} 鍵  ·  {self.pet.stats.clicks:,} 次點擊")

    def _select_skin(self, skin_id: str) -> None:
        self.pet.set_skin(skin_id)
        self._highlight_active_skin()

    def _on_import_clicked(self) -> None:
        self.pet._import_custom_skin()
        self.rebuild_skin_grid()
        self.sync_from_pet()

    def _on_scale_changed(self, value: int) -> None:
        self._scale_val_lbl.setText(f"{value}%")
        self.pet._apply_scale(value / 100.0, recenter=True)
        self.pet.settings.save()

    def _on_sleep_changed(self, index: int) -> None:
        sec = int(self._sleep_combo.itemData(index))
        self.pet.settings.sleep_timeout_sec = sec
        self.pet.settings.save()

    def _on_reset_stats(self) -> None:
        self.pet._reset_today_stats()
        self._refresh_stats()
