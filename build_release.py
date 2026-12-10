"""
Build a slim, portable, 1-click Windows .exe distribution + GitHub Release .zip for ParrotDeskPet.

Usage:
    python build_release.py                  # Clean open-source build (6 original animals, zero third-party IP!)
    python build_release.py --include-local  # Optional private personal build including local assets/skins/*
"""
from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
APP_NAME = "ParrotDeskPet"
DIST_DIR = ROOT / "dist"
BUILD_DIR = ROOT / "build"
RELEASE_DIR = ROOT / "release"

# Exclude bloated unused PySide6 & stdlib modules (shrinks package from ~250MB down to ~50MB!)
EXCLUDED_MODULES = [
    "PySide6.QtWebEngine",
    "PySide6.QtWebEngineCore",
    "PySide6.QtWebEngineWidgets",
    "PySide6.QtWebEngineQuick",
    "PySide6.QtPdf",
    "PySide6.QtPdfWidgets",
    "PySide6.QtQuick",
    "PySide6.QtQuickWidgets",
    "PySide6.QtQuickControls2",
    "PySide6.QtQuick3D",
    "PySide6.QtQml",
    "PySide6.Qt3DCore",
    "PySide6.Qt3DRender",
    "PySide6.Qt3DInput",
    "PySide6.Qt3DExtras",
    "PySide6.Qt3DLogic",
    "PySide6.Qt3DAnimation",
    "PySide6.QtMultimedia",
    "PySide6.QtMultimediaWidgets",
    "PySide6.QtSpatialAudio",
    "PySide6.QtCharts",
    "PySide6.QtGraphs",
    "PySide6.QtGraphsWidgets",
    "PySide6.QtDataVisualization",
    "PySide6.QtDesigner",
    "PySide6.QtHelp",
    "PySide6.QtNetwork",
    "PySide6.QtNetworkAuth",
    "PySide6.QtNfc",
    "PySide6.QtOpenGL",
    "PySide6.QtOpenGLWidgets",
    "PySide6.QtPositioning",
    "PySide6.QtPrintSupport",
    "PySide6.QtRemoteObjects",
    "PySide6.QtScxml",
    "PySide6.QtSensors",
    "PySide6.QtSerialBus",
    "PySide6.QtSerialPort",
    "PySide6.QtSql",
    "PySide6.QtStateMachine",
    "PySide6.QtSvg",
    "PySide6.QtSvgWidgets",
    "PySide6.QtTest",
    "PySide6.QtTextToSpeech",
    "PySide6.QtUiTools",
    "PySide6.QtWebChannel",
    "PySide6.QtWebSockets",
    "PySide6.QtXml",
    "PySide6.QtBluetooth",
    "PySide6.QtDBus",
    "PySide6.QtHttpServer",
    "PySide6.QtLocation",
    "PySide6.QtConcurrent",
    "tkinter",
    "unittest",
    "pydoc",
    "doctest",
    "pytest",
    "setuptools",
]

# Remove unused Qt DLLs & translations that PyInstaller's PySide6 hook sometimes copies anyway
UNUSED_DLL_PREFIXES = (
    "qt6webengine",
    "qt6pdf",
    "qt6quick",
    "qt6qml",
    "qt6multimedia",
    "qt6network",
    "qt6opengl",
    "qt6sql",
    "qt6svg",
    "qt6virtualkeyboard",
    "qt6shadertools",
    "qt6designer",
    "qt6help",
    "qt6charts",
    "qt6graphs",
    "qt63d",
    "opengl32sw",
    "d3dcompiler",
)

QUICK_GUIDE_TEXT = """ParrotDeskPet 使用說明
========================

【快速啟動】
直接雙擊 ParrotDeskPet.exe 即可啟動桌寵（不需安裝 Python）。

【常用操作】
- 左鍵拖曳：移動桌寵位置（拉到螢幕底部會自動磁吸貼齊工作列）
- 滑鼠滾輪：調整桌寵大小
- 點擊右上角 ⚙ 圖標（或按右鍵）：開啟設定中心，可切換外觀、匯入自訂圖片、調整縮放與休眠時間
- 刪除自訂圖片：在設定中心對「自訂圖片」卡片按右鍵即可刪除
- 遊戲相容模式：內建 Windows Raw Input 與 Xbox / XInput 手把支援；若部分高權限 PC 遊戲無法偵測按鍵，可在設定中心點擊「🛡 以管理員重啟」
- 快速重載：右鍵選單、系統匣或設定中心皆提供「↻ 重新啟動桌寵」
- 點擊穿透模式：開啟後滑鼠可直接點到後方視窗；想關閉時，在桌面右下角系統匣雙擊或右鍵點鸚鵡圖示即可恢復

【隱私聲明】
本程式 100% 純本機離線執行，完全不聯網、不記錄輸入內容，僅於本機 data/stats.json 儲存今日累計按鍵數與點擊數。
"""


def prune_unused_qt_files(app_folder: Path) -> None:
    internal = app_folder / "_internal" / "PySide6"
    if not internal.exists():
        return

    # Remove unneeded Qt translation/qml/plugins bloat
    for sub in ("translations", "qml", "resources", "typesystems", "include"):
        target = internal / sub
        if target.exists():
            shutil.rmtree(target, ignore_errors=True)

    plugins_dir = internal / "plugins"
    if plugins_dir.exists():
        keep_plugins = {"platforms", "styles", "imageformats"}
        for pdir in list(plugins_dir.iterdir()):
            if pdir.is_dir() and pdir.name not in keep_plugins:
                shutil.rmtree(pdir, ignore_errors=True)

    for fp in list(internal.rglob("*.dll")) + list(internal.rglob("*.pyd")):
        low = fp.name.lower()
        if any(low.startswith(pref) for pref in UNUSED_DLL_PREFIXES):
            try:
                fp.unlink()
            except Exception:
                pass


def zip_directory(src_dir: Path, zip_path: Path) -> None:
    zip_path.parent.mkdir(parents=True, exist_ok=True)
    if zip_path.exists():
        zip_path.unlink()
    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as zf:
        for fp in sorted(src_dir.rglob("*")):
            if fp.is_file():
                rel = fp.relative_to(src_dir.parent)
                zf.write(fp, rel)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--include-local", action="store_true", help="Bundle local assets/skins/* for personal use")
    args = parser.parse_args()

    out_name = f"{APP_NAME}_Personal" if args.include_local else APP_NAME
    target_dist = DIST_DIR / out_name
    if target_dist.exists():
        shutil.rmtree(target_dist, ignore_errors=True)

    ico_path = ROOT / "assets" / "app_icon.ico"
    cmd = [
        sys.executable, "-m", "PyInstaller",
        "--noconfirm",
        "--clean",
        "--onedir",
        "--windowed",
        "--name", out_name,
        "--distpath", str(DIST_DIR),
        "--workpath", str(BUILD_DIR),
        "--specpath", str(BUILD_DIR),
        "--hidden-import", "pynput.keyboard._win32",
        "--hidden-import", "pynput.mouse._win32",
    ]
    if ico_path.exists():
        cmd += ["--icon", str(ico_path), "--add-data", f"{ico_path};assets"]

    if args.include_local:
        local_skins = ROOT / "assets" / "skins"
        if local_skins.exists():
            for sub in sorted(local_skins.iterdir()):
                if sub.is_dir() and not sub.name.startswith("_") and sub.name != "custom":
                    cmd += ["--add-data", f"{sub};assets/skins/{sub.name}"]

    for mod in EXCLUDED_MODULES:
        cmd += ["--exclude-module", mod]

    cmd.append(str(ROOT / "main.py"))

    print("Running PyInstaller...")
    res = subprocess.run(cmd, cwd=str(ROOT))
    if res.returncode != 0:
        return res.returncode

    prune_unused_qt_files(target_dist)

    # Include license notices & quick guide right beside the .exe
    for fname in ("LICENSE", "THIRD_PARTY_LICENSES.txt"):
        src = ROOT / fname
        if src.exists():
            shutil.copy2(src, target_dist / fname)
    (target_dist / "使用說明.txt").write_text(QUICK_GUIDE_TEXT, encoding="utf-8")

    # Create empty portable custom_skins/ folder so users know they can drop images right there
    (target_dist / "custom_skins").mkdir(exist_ok=True)

    # Package cleanly into a ready-to-share GitHub Release .zip
    zip_name = f"{out_name}-Windows-x64.zip"
    zip_path = RELEASE_DIR / zip_name
    zip_directory(target_dist, zip_path)

    total_dir_mb = sum(f.stat().st_size for f in target_dist.rglob("*") if f.is_file()) / (1024 * 1024)
    zip_mb = zip_path.stat().st_size / (1024 * 1024)
    print(f"\nBuild complete!")
    print(f"  Folder: {target_dist} ({total_dir_mb:.1f} MB)")
    print(f"  Zip:    {zip_path} ({zip_mb:.1f} MB)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
