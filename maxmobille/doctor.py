from __future__ import annotations

import importlib.util
import shutil
import subprocess


def _run(command: list[str]) -> tuple[bool, str]:
    try:
        result = subprocess.run(command, capture_output=True, text=True, timeout=15, creationflags=0x08000000)
        output = (result.stdout or result.stderr).strip()
        return result.returncode == 0, output
    except (OSError, subprocess.TimeoutExpired) as exc:
        return False, str(exc)


def checks() -> list[tuple[str, bool, str]]:
    results: list[tuple[str, bool, str]] = []
    ffmpeg = shutil.which("ffmpeg")
    results.append(("FFmpeg", bool(ffmpeg), ffmpeg or "Nije pronađen u PATH-u"))
    if ffmpeg:
        ok, encoders = _run([ffmpeg, "-hide_banner", "-encoders"])
        results.append(("NVIDIA NVENC", ok and "h264_nvenc" in encoders, "h264_nvenc" if "h264_nvenc" in encoders else "Nije dostupan"))
    streamlink = importlib.util.find_spec("streamlink")
    results.append(("Streamlink", bool(streamlink), "Python modul je dostupan" if streamlink else "Python modul nije instaliran"))
    nvidia = shutil.which("nvidia-smi")
    if nvidia:
        ok, output = _run([nvidia, "--query-gpu=name,memory.total,driver_version", "--format=csv,noheader"])
        results.append(("NVIDIA GPU", ok, output.splitlines()[0] if output else "Nije dostupan"))
    else:
        results.append(("NVIDIA GPU", False, "nvidia-smi nije pronađen"))
    return results


def run_doctor(verbose: bool = False) -> int:
    results = checks()
    if verbose:
        for name, ok, detail in results:
            print(f"[{'OK' if ok else 'NEDOSTAJE'}] {name}: {detail}")
    required = {name: ok for name, ok, _ in results}
    return 0 if required.get("FFmpeg") and required.get("Streamlink") else 1

