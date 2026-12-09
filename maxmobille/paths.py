from __future__ import annotations

from pathlib import Path
from platformdirs import user_cache_dir, user_data_dir, user_videos_dir

APP_NAME = "MaxMobilleKickClipper"
APP_AUTHOR = "MaxMobille"
DATA_DIR = Path(user_data_dir(APP_NAME, APP_AUTHOR))
CACHE_DIR = Path(user_cache_dir(APP_NAME, APP_AUTHOR))
DEFAULT_OUTPUT_DIR = Path(user_videos_dir()) / "MaxMobille Clips"


def ensure_dirs() -> None:
    for path in (DATA_DIR, CACHE_DIR, DEFAULT_OUTPUT_DIR):
        path.mkdir(parents=True, exist_ok=True)

