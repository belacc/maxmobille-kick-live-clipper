from __future__ import annotations

import json
import os
import sys
import urllib.request
from dataclasses import dataclass
from pathlib import Path

from packaging.version import Version

from . import __version__

DEFAULT_REPOSITORY = "belacc/maxmobille-kick-live-clipper"


@dataclass(frozen=True)
class Release:
    version: str
    page_url: str
    installer_url: str | None


def repository(configured: str = "") -> str:
    return (configured or os.getenv("GITHUB_REPOSITORY", "") or DEFAULT_REPOSITORY).strip().strip("/")


def latest_release(repo: str, timeout: int = 8) -> Release | None:
    if not repo or repo.count("/") != 1:
        return None
    request = urllib.request.Request(
        f"https://api.github.com/repos/{repo}/releases/latest",
        headers={"Accept": "application/vnd.github+json", "User-Agent": "MaxMobille-Kick-Clipper"},
    )
    with urllib.request.urlopen(request, timeout=timeout) as response:
        data = json.load(response)
    tag = str(data.get("tag_name", "")).lstrip("v")
    assets = data.get("assets") or []
    installer = next((a.get("browser_download_url") for a in assets if str(a.get("name", "")).lower().endswith("setup.exe")), None)
    return Release(tag, str(data.get("html_url", "")), installer)


def update_available(release: Release) -> bool:
    try:
        return Version(release.version) > Version(__version__)
    except Exception:
        return False

