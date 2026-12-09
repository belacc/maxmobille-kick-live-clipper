from __future__ import annotations

import re
import statistics
import subprocess
import threading
import time
from collections import deque
from pathlib import Path
from typing import Callable

from .streaming import ClipExporter, StreamRecorder


class AutoClipEngine:
    """Local rule-based detector using relative audio energy and scene changes."""

    def __init__(
        self,
        username: str,
        recorder: StreamRecorder,
        exporter: ClipExporter,
        on_clip: Callable[[str, int, str, int, str], None],
        log: Callable[[str], None],
        sensitivity: int = 60,
        cooldown_seconds: int = 120,
    ):
        self.username = username
        self.recorder = recorder
        self.exporter = exporter
        self.on_clip = on_clip
        self.log = log
        self.sensitivity = max(20, min(95, sensitivity))
        self.cooldown_seconds = cooldown_seconds
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None
        self._processed: set[str] = set()
        self._history: deque[float] = deque(maxlen=20)
        self._last_clip = 0.0
        self._force = threading.Event()

    @property
    def running(self) -> bool:
        return bool(self._thread and self._thread.is_alive())

    def start(self) -> None:
        if self.running:
            return
        self._stop.clear()
        self._thread = threading.Thread(target=self._loop, daemon=True, name=f"auto-clip-{self.username}")
        self._thread.start()
        self.log(f"[AI] Auto detekcija aktivna za {self.username}.")

    def stop(self) -> None:
        self._stop.set()
        if self._thread and self._thread is not threading.current_thread():
            self._thread.join(timeout=5)

    def test_trigger(self) -> None:
        self._force.set()
        self.log(f"[AI] Testno okidanje zatraženo za {self.username}.")

    @staticmethod
    def analyze(path: Path) -> tuple[float, float, int]:
        command = [
            "ffmpeg", "-hide_banner", "-nostats", "-i", str(path),
            "-af", "volumedetect", "-vf", "select='gt(scene,0.35)',showinfo",
            "-f", "null", "NUL",
        ]
        try:
            result = subprocess.run(command, capture_output=True, text=True, timeout=25, creationflags=0x08000000)
            text = result.stderr
            mean_match = re.search(r"mean_volume:\s*(-?[\d.]+) dB", text)
            max_match = re.search(r"max_volume:\s*(-?[\d.]+) dB", text)
            scenes = text.count("Parsed_showinfo")
            return (
                float(mean_match.group(1)) if mean_match else -40.0,
                float(max_match.group(1)) if max_match else -20.0,
                scenes,
            )
        except (OSError, subprocess.TimeoutExpired, ValueError):
            return -40.0, -20.0, 0

    def _score(self, mean_db: float, max_db: float, scenes: int) -> tuple[int, str]:
        baseline = statistics.median(self._history) if self._history else mean_db
        jump = mean_db - baseline
        audio = max(0, min(55, int(22 + jump * 7 + max(0, max_db + 12) * 2)))
        visual = min(30, scenes * 10)
        context = 15 if len(self._history) >= 4 else 5
        score = max(0, min(100, audio + visual + context))
        return score, f"audio skok {jump:+.1f} dB, vrh {max_db:.1f} dB, promjene scena {scenes}"

    def _loop(self) -> None:
        while not self._stop.wait(3):
            files = sorted(self.recorder.cache_dir.glob("segment-*.ts"), key=lambda p: p.stat().st_mtime)
            candidates = [p for p in files[:-1] if p.name not in self._processed]
            if not candidates:
                continue
            if self._force.is_set() and self.recorder.buffer_seconds < 30:
                continue
            path = candidates[-1]
            self._processed.add(path.name)
            mean_db, max_db, scenes = self.analyze(path)
            score, reason = self._score(mean_db, max_db, scenes)
            self._history.append(mean_db)
            forced = self._force.is_set()
            threshold = self.sensitivity
            cooled_down = time.time() - self._last_clip >= self.cooldown_seconds
            if not forced and (len(self._history) < 5 or score < threshold or not cooled_down):
                continue
            self._force.clear()
            self.log(f"[AI] Detektovan trenutak za {self.username}: {score}/100 ({reason}).")
            if not forced and self._stop.wait(12):
                return
            duration = min(60, max(30, self.recorder.buffer_seconds - 2))
            try:
                output = self.exporter.export_last(
                    self.username,
                    self.recorder.cache_dir,
                    duration,
                    {"viral_score": score, "selection_reason": reason, "mode": "automatic"},
                )
                self._last_clip = time.time()
                self.on_clip(self.username, duration, str(output), score, reason)
            except Exception as exc:
                self.log(f"[ERROR] Auto klip za {self.username}: {exc}")
