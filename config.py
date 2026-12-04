from __future__ import annotations

import datetime
import json
import os
import sys
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

IS_FROZEN = bool(getattr(sys, "frozen", False))
APP_DIR = Path(sys.executable).resolve().parent if IS_FROZEN else Path(__file__).resolve().parent
BUNDLE_DIR = Path(getattr(sys, "_MEIPASS", APP_DIR))

ASSETS_DIR = BUNDLE_DIR / "assets"
SKINS_DIR = ASSETS_DIR / "skins"
EXTERNAL_SKINS_DIR = APP_DIR / "skins"


def _resolve_writable_dir() -> Path:
    """Use portable ./data beside the app when writable; fallback to %APPDATA%/ParrotDeskPet."""
    portable = APP_DIR / "data"
    try:
        portable.mkdir(parents=True, exist_ok=True)
        probe = portable / ".write_test"
        probe.write_text("ok", encoding="utf-8")
        probe.unlink(missing_ok=True)
        return portable
    except Exception:
        appdata = Path(os.environ.get("APPDATA", Path.home()))
        fallback = appdata / "ParrotDeskPet" / "data"
        fallback.mkdir(parents=True, exist_ok=True)
        return fallback


DATA_DIR = _resolve_writable_dir()
CUSTOM_SKINS_DIR = (APP_DIR / "custom_skins") if IS_FROZEN else (APP_DIR / "assets" / "skins" / "custom")
if IS_FROZEN:
    try:
        CUSTOM_SKINS_DIR.mkdir(parents=True, exist_ok=True)
    except Exception:
        CUSTOM_SKINS_DIR = DATA_DIR / "custom_skins"
        CUSTOM_SKINS_DIR.mkdir(parents=True, exist_ok=True)

SETTINGS_FILE = DATA_DIR / "settings.json"
STATS_FILE = DATA_DIR / "stats.json"


@dataclass
class PetSettings:
    skin_id: str = "parrot"
    scale: float = 1.0
    pos_x: int | None = None
    pos_y: int | None = None
    locked: bool = False
    click_through: bool = False
    show_status_window: bool = True
    head_tracking: bool = True
    always_on_top: bool = True
    sleep_timeout_sec: int = 35  # 0 = never sleep

    @classmethod
    def load(cls) -> "PetSettings":
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        if not SETTINGS_FILE.exists():
            return cls()
        try:
            raw: dict[str, Any] = json.loads(SETTINGS_FILE.read_text(encoding="utf-8"))
            valid_fields = {f.name for f in cls.__dataclass_fields__.values()}
            filtered = {k: v for k, v in raw.items() if k in valid_fields}
            return cls(**filtered)
        except Exception:
            return cls()

    def save(self) -> None:
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        try:
            SETTINGS_FILE.write_text(
                json.dumps(asdict(self), ensure_ascii=False, indent=2),
                encoding="utf-8",
            )
        except Exception:
            pass


@dataclass
class DailyStats:
    date: str = field(default_factory=lambda: datetime.date.today().isoformat())
    keys: int = 0
    clicks: int = 0

    def ensure_today(self) -> None:
        today = datetime.date.today().isoformat()
        if self.date != today:
            self.date = today
            self.keys = 0
            self.clicks = 0

    @classmethod
    def load(cls) -> "DailyStats":
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        if not STATS_FILE.exists():
            return cls()
        try:
            raw = json.loads(STATS_FILE.read_text(encoding="utf-8"))
            stats = cls(
                date=str(raw.get("date", datetime.date.today().isoformat())),
                keys=int(raw.get("keys", 0)),
                clicks=int(raw.get("clicks", 0)),
            )
            stats.ensure_today()
            return stats
        except Exception:
            return cls()

    def save(self) -> None:
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        try:
            STATS_FILE.write_text(
                json.dumps(asdict(self), ensure_ascii=False, indent=2),
                encoding="utf-8",
            )
        except Exception:
            pass
