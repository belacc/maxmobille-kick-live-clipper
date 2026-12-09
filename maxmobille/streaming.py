from __future__ import annotations

import os
import shutil
import subprocess
import threading
import time
from datetime import datetime
from pathlib import Path
from typing import Callable

from streamlink import Streamlink


class StreamRecorder:
    """Resolves a permitted Kick stream with Streamlink and records rotating TS segments."""

    def __init__(self, username: str, cache_root: Path, buffer_minutes: int = 10, log: Callable[[str], None] | None = None):
        self.username = username
        self.cache_dir = cache_root / username
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        self.buffer_minutes = max(2, min(60, buffer_minutes))
        self.log = log or (lambda _message: None)
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None
        self._process: subprocess.Popen | None = None
        self.online = False

    @property
    def running(self) -> bool:
        return bool(self._thread and self._thread.is_alive())

    def start(self) -> None:
        if self.running:
            return
        self._stop.clear()
        self._thread = threading.Thread(target=self._loop, daemon=True, name=f"recorder-{self.username}")
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()
        process = self._process
        if process and process.poll() is None:
            process.terminate()
            try:
                process.wait(5)
            except subprocess.TimeoutExpired:
                process.kill()
        if self._thread and self._thread is not threading.current_thread():
            self._thread.join(timeout=8)
        self.online = False

    def _resolve(self) -> str | None:
        try:
            session = Streamlink()
            streams = session.streams(f"https://kick.com/{self.username}")
            stream = streams.get("best")
            return stream.to_url() if stream else None
        except Exception:
            return None

    def _loop(self) -> None:
        backoff = 5
        while not self._stop.is_set():
            url = self._resolve()
            if not url:
                if self.online:
                    self.log(f"[LIVE] {self.username} više nije dostupan.")
                self.online = False
                self._stop.wait(min(backoff, 60))
                backoff = min(backoff * 2, 60)
                continue
            backoff = 5
            self.online = True
            self.log(f"[LIVE] {self.username} je online. [BUFFER] Snimanje aktivno.")
            pattern = str(self.cache_dir / "segment-%Y%m%d-%H%M%S.ts")
            command = [
                "ffmpeg", "-hide_banner", "-loglevel", "warning", "-i", url,
                "-map", "0", "-c", "copy", "-f", "segment", "-segment_time", "6",
                "-reset_timestamps", "1", "-strftime", "1", pattern,
            ]
            try:
                self._process = subprocess.Popen(command, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=0x08000000)
                while self._process.poll() is None and not self._stop.wait(3):
                    self.prune()
                if self._stop.is_set() and self._process.poll() is None:
                    self._process.terminate()
            except OSError as exc:
                self.log(f"[ERROR] FFmpeg za {self.username}: {exc}")
            finally:
                self._process = None
                self.online = False
            self._stop.wait(3)

    def prune(self) -> None:
        cutoff = time.time() - self.buffer_minutes * 60
        files = sorted(self.cache_dir.glob("segment-*.ts"))
        for path in files[:-2]:
            try:
                if path.stat().st_mtime < cutoff:
                    path.unlink()
            except OSError:
                pass


class ClipExporter:
    def __init__(self, output_root: Path):
        self.output_root = output_root

    def export_last(self, username: str, cache_dir: Path, seconds: int) -> Path:
        files = sorted(cache_dir.glob("segment-*.ts"), key=lambda p: p.stat().st_mtime)
        if not files:
            raise RuntimeError("Buffer još nema video segmenata.")
        cutoff = time.time() - seconds - 8
        selected = [p for p in files if p.stat().st_mtime >= cutoff]
        selected = selected or files[-1:]
        now = datetime.now()
        day_dir = self.output_root / username / now.strftime("%Y-%m-%d")
        day_dir.mkdir(parents=True, exist_ok=True)
        sequence = 1 + max([int(p.name) for p in day_dir.iterdir() if p.is_dir() and p.name.isdigit()] or [0])
        clip_dir = day_dir / f"{sequence:03d}"
        clip_dir.mkdir()
        concat = clip_dir / "segments.txt"
        concat.write_text("".join(f"file '{p.as_posix()}'\n" for p in selected), encoding="utf-8")
        output = clip_dir / "original.mp4"
        command = ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(concat), "-t", str(seconds), "-c", "copy", "-movflags", "+faststart", str(output)]
        result = subprocess.run(command, capture_output=True, text=True, timeout=max(60, seconds * 2), creationflags=0x08000000)
        concat.unlink(missing_ok=True)
        if result.returncode != 0:
            shutil.rmtree(clip_dir, ignore_errors=True)
            raise RuntimeError(result.stderr.strip() or "FFmpeg nije uspio napraviti klip.")
        (clip_dir / "metadata.json").write_text(
            '{\n  "streamer": "' + username + '",\n  "duration": ' + str(seconds) + ',\n  "status": "ready"\n}\n',
            encoding="utf-8",
        )
        return output

