# 🐦 ParrotDeskPet

> 輕量級 Windows 互動鍵鼠桌寵（Python + PySide6）｜Lightweight Interactive Bongo-Style Desktop Pet for Windows

![ParrotDeskPet Banner](docs/banner_parrot.png)

一款以 **藍太平洋鸚鵡** 為預設主角、靈感來自 Bongo Cat 的輕量級透明置頂桌寵軟體。打字時小夥伴會即時用小爪子敲擊專屬客製化 75% 機械鍵盤、操作滑鼠或遊戲手把時同步連動亮燈，還會歪頭轉動眼神盯著你的游標！

---

## ✨ 功能特色

- **🎮 遊戲相容全域輸入（Raw Input ＋ 手把支援）**：
  - 底層採用 Windows **Raw Input API（`WM_INPUT`）**，即使在 DirectInput、無邊框全螢幕或 FPS 鎖定滑鼠視角的遊戲內，也能順暢偵測鍵鼠操作與滑鼠相對位移，再也不會在玩遊戲時睡著！
  - 內建 **Xbox / XInput 遊戲手把支援**，推搖桿與按鍵一樣會驅動桌寵動畫。
  - 設定中心內建 **「🛡 以管理員重啟」** 按鈕，一鍵突破 Windows UIPI 權限隔離，支援以系統管理員身分執行的 PC 遊戲。
- **⌨️ 客製化 75% 機械鍵盤與專屬桌面主題**：
  - 每款角色皆配有專屬鋁框配色、可旋轉旋鈕（Rotary Knob）、前飾 LED 漸層燈條、鄰近鍵帽即時發光波紋、專屬客製鍵帽圖騰（鳥爪、貓爪魚乾、骨頭、小橘子等）與同色系縫線滑鼠墊。
  - 滑鼠手部動作採用平滑自然追蹤，支援左／右鍵點擊與滾輪亮燈回饋。
- **✨ 2.5D 眼神追蹤與 Live2D 分層物理引擎**：
  - 頭部與眼珠會平滑跟隨游標轉動，並具備自然眨眼、快速連打開心表情（`^ ^` / 俏皮單眼 Wink）與閒置自動打瞌睡（`Zzz`）。
  - 支援進階多圖層 Live2D 風格外觀包（前後髮視差、長髮／披風／呆毛阻尼彈簧物理、獨立眼白與眼珠追蹤、瀏海上層眉毛與跨側髮睫毛層）。
- **🐾 6 款 100% 原創內建動物外觀**：全部以純 2D 向量繪製、零外部版權爭議，每款都配有專屬客製化鍵盤與狀態小視窗配色。
- **🖼️ 自訂圖片外觀＆右鍵刪除**：內建視覺化設定中心，點一下即可匯入自己的 `.png` / `.jpg` 角色圖片，並可在外觀卡片上**按右鍵刪除**不需要的自訂圖片。
- **🧲 貼心桌面體驗**：底工作列自動磁吸貼齊（支援多螢幕與縮放保持貼齊）、自由縮放（55%～185%）、鎖定位置防誤拖、**點擊穿透模式**、以及右鍵／系統匣／設定中心**一鍵重新啟動桌寵（`↻`）**。

---

## 🎨 內建 6 款原創外觀與專屬客製鍵盤

![Built-in Original Skins](docs/skins_showcase.png)

1. **藍太平洋鸚鵡（預設主角）**：粉紅三趾小雞爪敲鍵盤、連打會張嘴啾啾叫、招牌鈷藍羽紋配天空藍鳥爪客製鍵盤與滑鼠墊。
2. **胖橘貓（白襪虎斑）**：經典額頭與臉頰虎斑、可愛奶油白襪子，搭配暖橘貓爪魚乾客製鍵盤。
3. **軟萌柴柴**：圓點白眉毛、連打會開心張嘴吐小舌頭，搭配暖金柴犬骨頭客製鍵盤。
4. **圓滾滾小雞**：彈跳頭頂小呆毛、軟萌小翅膀拍鍵盤，搭配奶油黃小雞客製鍵盤。
5. **奶油白貓**：紅色項圈配會跟著搖晃的小金鈴與琥珀大眼，搭配草莓粉白鈴鐺客製鍵盤。
6. **淡定水豚**：禪意半瞇眼，頭頂平衡著一顆會隨轉頭晃動的小橘子，搭配溫潤抹茶橘子客製鍵盤。

---

## ⚙️ 視覺化設定中心

點一下桌寵右上角浮現的 **`⚙`**（或狀態小視窗右上角的 **`⚙`**）即可開啟設定面板：

<p align="center">
  <img src="docs/settings_preview.png" alt="Settings Center Preview" width="430">
</p>

---

## 🚀 一鍵使用方式（免安裝 Python）

1. 前往本專案的 [**Releases**](https://github.com/matthew930823/ParrotDeskPet/releases/latest) 頁面下載最新版的 `ParrotDeskPet-Windows-x64.zip`。
2. 解壓縮到任意資料夾後，直接雙擊 **`ParrotDeskPet.exe`** 即可啟動！
3. **基本操作**：
   - **左鍵拖曳**：移動桌寵位置（拉到螢幕底部會自動磁吸貼齊工作列）。
   - **滑鼠滾輪**：快速縮放大小。
   - **點擊 `⚙` 或按右鍵**：開啟設定中心、切換外觀、匯入自訂圖片、調整休眠時間、一鍵重啟或開啟「點擊穿透模式」。
   - **高權限遊戲無反應時**：在設定中心點擊 **「🛡 以管理員重啟」** 即可完整偵測按鍵與滑鼠。
   - **系統匣圖示（右下角）**：雙擊可喚回視窗、快速重啟或關閉點擊穿透模式。

> 💡 **Windows SmartScreen 提示說明**：本軟體為免費開源專案，未購買商業程式碼簽章憑證；首次啟動 `.exe` 若出現 Windows 保護提示，點擊「其他資訊 → 仍要執行」即可，或直接從下方原始碼自行執行／建置。

---

## 🔒 隱私與離線安全聲明

- **100% 純本機離線運作**：程式完全不包含任何網路請求、遙測或資料上傳程式碼。
- **不側錄輸入內容**：全域鍵盤監聽（Raw Input / pynput）僅用於即時驅動桌寵動畫與鍵帽高亮；記憶體中僅短暫保留最近數個鍵名做畫面顯示，硬碟 `data/stats.json` **僅儲存「日期、今日總按鍵數、今日總點擊數」三個數字**，不記錄任何文字或密碼。

---

## 🛠️ 從原始碼執行與自行打包

需要 **Python 3.10+**（Windows 10 / 11）：

```powershell
# 1. 建立虛擬環境並安裝依賴
python -m venv .venv
.\.venv\Scripts\pip install -r requirements.txt

# 2. 直接啟動桌寵
.\.venv\Scripts\python main.py

# 3. 打包成 Windows 一鍵執行檔與發佈用 .zip（需要 PyInstaller）
.\.venv\Scripts\pip install pyinstaller
.\.venv\Scripts\python build_release.py
```

打包完成後會產出：
- `dist/ParrotDeskPet/ParrotDeskPet.exe`（免安裝資料夾版）
- `release/ParrotDeskPet-Windows-x64.zip`（可直接分享或上傳至 GitHub Releases）

---

## 🧩 擴充自訂 2.5D / Live2D 外觀包（進階）

除了透過設定中心一鍵匯入單張圖片外，也可以在程式同層建立 `skins/<外觀ID>/` 資料夾並放入 `head.png`、`body.png` 與 `meta.json`，重啟桌寵（`↻ 重新啟動`）就會自動載入為 2.5D 分層角色外觀：

- **標準分層貼圖**：`head.png`、`body.png`、`body_overlay.png`、`head_sclera.png`、`iris_left.png`、`iris_right.png`、`socket_left.png`、`socket_right.png`、`head_half.png`、`head_closed.png`、`spacebar_art.png`（空白鍵專屬熱昇華圖案）。
- **Live2D 多層物理資料夾（`live2d/`）**：支援 `long_back_hair.png`（桌後長髮／雙馬尾物理擺動）、`back_hair.png`、`face_skin.png`、`face_sclera_bg.png`、`face_lashes_fg.png`、`face_lashes_over.png`（跨側髮睫毛）、`face_features_happy.png`（支援 `wink_left` / `wink_right` 單眼眨眼）、`front_hair.png`、`front_hair_shadow.png`、`face_brows_fg.png`（瀏海上層眉毛）、`ahoge.png`（呆毛／頭飾物理彈跳）、`cape_back.png` 與 `body_core.png`。
- **桌面配件擴充（`meta.json`）**：可自訂 `theme.style`、雙色 LED 燈條 `led_color_2`、狀態小視窗樣式 `win_style`（`"classic"` / `"live_rabbit"`）與桌角加油立偶 `desk_buddy`。

---

## 📝 更新紀錄

- **v1.1.0**：
  - 🎮 新增 Windows **Raw Input API**（支援 DirectInput / FPS 鎖定游標遊戲）、**Xbox / XInput 手把支援**與一鍵 **「🛡 以管理員重啟」**。
  - ⌨️ 全面升級 75% 客製化機械鍵盤：鋁框倒角、旋鈕、LED 漸層燈條、鄰近鍵帽波紋發光、6 款動物專屬客製鍵帽圖騰與滑鼠墊浮水印。
  - ✨ 升級 **Live2D 風格 2.5D 多圖層物理引擎**（支援前後髮視差、長髮／披風／呆毛彈簧擺動、單眼 Wink、瀏海上層眉毛與跨側髮睫毛），並修正滑鼠手部抽搐問題。
  - 🔄 右鍵選單、系統匣與設定中心新增 **「↻ 重新啟動桌寵」** 一鍵重載功能。
- **v1.0.1**：修正滑鼠手部上下移動方向相反的問題。
- **v1.0.0**：首次公開發佈（藍太平洋鸚鵡預設主角、6 款 100% 原創向量外觀、一鍵 `.exe` 打包與磁吸工作列）。

---

## 📄 授權條款（License）

- 本專案原創程式碼與內建 6 款原創向量動物素材採用 **[MIT License](LICENSE)** 開源。
- 第三方相依套件授權（包含 `PySide6 (LGPLv3)`、`pynput (LGPLv3)`、`Pillow (MIT-CMU)`、`NumPy (BSD-3)`）詳見 **[THIRD_PARTY_LICENSES.txt](THIRD_PARTY_LICENSES.txt)**。發佈版採用動態連結資料夾模式（`--onedir`）以完整遵守 LGPLv3 條款。
