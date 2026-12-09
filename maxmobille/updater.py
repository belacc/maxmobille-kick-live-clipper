from __future__ import annotations

import json
import hashlib
import os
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
    installer_size: int = 0
    installer_digest: str = ""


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
    asset = next((a for a in assets if str(a.get("name", "")).lower().endswith("setup.exe")), None)
    return Release(
        tag,
        str(data.get("html_url", "")),
        str(asset.get("browser_download_url")) if asset else None,
        int(asset.get("size") or 0) if asset else 0,
        str(asset.get("digest") or "") if asset else "",
    )


def update_available(release: Release) -> bool:
    try:
        return Version(release.version) > Version(__version__)
    except Exception:
        return False


def download_installer(release: Release, destination: Path, progress=None, timeout: int = 30) -> Path:
    if not release.installer_url:
        raise RuntimeError("Release nema Setup.exe datoteku.")
    destination.parent.mkdir(parents=True, exist_ok=True)
    partial = destination.with_suffix(destination.suffix + ".part")
    request = urllib.request.Request(
        release.installer_url,
        headers={"Accept": "application/octet-stream", "User-Agent": "MaxMobille-Kick-Clipper"},
    )
    hasher = hashlib.sha256()
    downloaded = 0
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response, partial.open("wb") as output:
            total = int(response.headers.get("Content-Length") or release.installer_size or 0)
            while True:
                chunk = response.read(1024 * 1024)
                if not chunk:
                    break
                output.write(chunk); hasher.update(chunk); downloaded += len(chunk)
                if progress:
                    progress(downloaded, total)
        if release.installer_size and downloaded != release.installer_size:
            raise RuntimeError(f"Download nije potpun ({downloaded} od {release.installer_size} bajtova).")
        expected = release.installer_digest.removeprefix("sha256:").lower()
        actual = hasher.hexdigest().lower()
        if expected and actual != expected:
            raise RuntimeError("SHA-256 provjera instalera nije uspjela. Datoteka je obrisana.")
        partial.replace(destination)
        return destination
    except Exception:
        partial.unlink(missing_ok=True)
        raise

