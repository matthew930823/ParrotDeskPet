# 🐦 ParrotDeskPet

> 輕量級 Windows 互動鍵鼠桌寵（Python + PySide6）｜Lightweight Interactive Bongo-Style Desktop Pet for Windows

![ParrotDeskPet Banner](docs/banner_parrot.png)

一款以 **藍太平洋鸚鵡** 為預設主角、靈感來自 Bongo Cat 的輕量級透明置頂桌寵軟體。打字時小夥伴會即時用小爪子敲擊對應的 75% 機械鍵盤鍵帽、操作滑鼠時會同步移動並亮燈，還會歪頭轉動眼神盯著你的滑鼠游標！

---

## ✨ 功能特色

- **即時全域鍵鼠連動**：無論你在打字、寫程式或玩遊戲，桌寵雙手都會即時敲擊對應的 75% 鍵盤按鍵，操作滑鼠時同步滑動與左／右鍵高亮。
- **2.5D 眼神與頭部追蹤**：角色頭部與眼珠會平滑跟隨螢幕上的滑鼠游標轉動，並具備自然眨眼、快速連打開心表情（`^ ^`）與閒置自動打瞌睡（`Zzz`）。
- **復古 Win95 狀態小視窗**：即時切換「打字中／操作中」、立體按鍵顯示、近期按鍵紀錄與**今日累計按鍵數**（每日自動歸零）。
- **6 款 100% 原創內建動物外觀**：全部以純 2D 向量繪製、零外部版權爭議，且每款外觀都配有專屬鍵盤與狀態視窗配色。
- **自訂圖片外觀＆右鍵刪除**：內建視覺化設定中心，點一下即可匯入自己的 `.png` / `.jpg` 角色圖片，並可在外觀卡片上**按右鍵刪除**不需要的自訂圖片。
- **底工作列自動磁吸貼齊**：拖曳靠近 Windows 下方工作列時會自動精準貼齊在工作列上方（支援多螢幕與縮放保持貼齊）。
- **完整桌面體驗**：自由縮放（55%～185%）、鎖定位置防誤拖、**點擊穿透模式**（滑鼠直接點穿後方視窗，系統匣可隨時取消）。

---

## 🎨 內建 6 款原創外觀

![Built-in Original Skins](docs/skins_showcase.png)

1. **藍太平洋鸚鵡（預設主角）**：粉紅三趾小雞爪敲鍵盤、連打會張嘴啾啾叫、眼尾帶招牌鈷藍羽紋與粉紅小彎嘴。
2. **胖橘貓**：經典額頭與臉頰虎斑、粉紅小鼻頭與可愛奶油白襪子。
3. **軟萌柴柴**：圓點白眉毛、連打會開心張嘴吐小舌頭。
4. **圓滾滾小雞**：彈跳頭頂小呆毛、軟萌小翅膀拍鍵盤。
5. **奶油白貓**：紅色項圈配會跟著搖晃的小金鈴與琥珀大眼。
6. **淡定水豚**：禪意半瞇眼，頭頂還平衡著一顆會隨轉頭晃動的小橘子。

---

## ⚙️ 視覺化設定中心

點一下桌寵右上角浮現的 **`⚙`**（或復古小視窗右上角的 **`⚙`**）即可開啟設定面板，完全不必依賴右鍵選單：

<p align="center">
  <img src="docs/settings_preview.png" alt="Settings Center Preview" width="410">
</p>

---

## 🚀 一鍵使用方式（免安裝 Python）

1. 前往本專案的 [**Releases**](https://github.com/matthew930823/ParrotDeskPet/releases/latest) 頁面下載最新版的 `ParrotDeskPet-Windows-x64.zip`。
2. 解壓縮到任意資料夾後，直接雙擊 **`ParrotDeskPet.exe`** 即可啟動！
3. **基本操作**：
   - **左鍵拖曳**：移動桌寵位置（拉到螢幕底部會自動磁吸貼齊工作列）。
   - **滑鼠滾輪**：快速縮放大小。
   - **點擊 `⚙` 或按右鍵**：開啟設定中心、切換外觀、匯入自訂圖片、調整休眠時間或開啟「點擊穿透模式」。
   - **系統匣圖示（右下角）**：雙擊可喚回視窗或快速關閉點擊穿透模式。

> 💡 **Windows SmartScreen 提示說明**：本軟體為免費開源專案，未購買商業程式碼簽章憑證；首次啟動 `.exe` 若出現 Windows 保護提示，點擊「其他資訊 → 仍要執行」即可，或直接從下方原始碼自行執行／建置。

---

## 🔒 隱私與離線安全聲明

- **100% 純本機離線運作**：程式完全不包含任何網路請求、遙測或資料上傳程式碼。
- **不側錄輸入內容**：全域鍵盤監聽僅用於即時驅動桌寵動畫與鍵帽高亮；記憶體中僅短暫保留最近 5 個鍵名做畫面顯示，硬碟 `data/stats.json` **僅儲存「日期、今日總按鍵數、今日總點擊數」三個數字**，不記錄任何文字或密碼。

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

## 🧩 擴充自訂外觀包（進階）

除了透過設定中心一鍵匯入單張圖片外，也可以在程式同層建立 `skins/<外觀ID>/` 資料夾並放入 `head.png`、`body.png`（可選 `body_overlay.png`、`head_sclera.png`、`iris_left.png`、`iris_right.png`、`head_half.png`、`head_closed.png`）與 `meta.json`，重開桌寵就會自動載入為 2.5D 分層角色外觀！

---

## 📄 授權條款（License）

- 本專案原創程式碼與內建 6 款原創向量動物素材採用 **[MIT License](LICENSE)** 開源。
- 第三方相依套件授權（包含 `PySide6 (LGPLv3)`、`pynput (LGPLv3)`、`Pillow (MIT-CMU)`、`NumPy (BSD-3)`）詳見 **[THIRD_PARTY_LICENSES.txt](THIRD_PARTY_LICENSES.txt)**。發佈版採用動態連結資料夾模式（`--onedir`）以完整遵守 LGPLv3 條款。
