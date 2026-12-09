from __future__ import annotations

import ctypes
import os
import shutil
import subprocess
import sys
import time
import winreg
from pathlib import Path


APP_NAME = "MaxMobille Kick Live Clipper"
VERSION = "0.2.1"


def message(text: str, title: str = APP_NAME, flags: int = 0x40) -> None:
    ctypes.windll.user32.MessageBoxW(None, text, title, flags)


def create_shortcut(path: Path, target: Path, workdir: Path) -> None:
    escaped_path = str(path).replace("'", "''")
    escaped_target = str(target).replace("'", "''")
    escaped_workdir = str(workdir).replace("'", "''")
    script = (
        "$w=New-Object -ComObject WScript.Shell;"
        f"$s=$w.CreateShortcut('{escaped_path}');"
        f"$s.TargetPath='{escaped_target}';$s.WorkingDirectory='{escaped_workdir}';$s.Save()"
    )
    subprocess.run(
        ["powershell.exe", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-Command", script],
        check=True,
        creationflags=0x08000000,
    )


def register_uninstall(app_dir: Path) -> None:
    key_path = r"Software\Microsoft\Windows\CurrentVersion\Uninstall\MaxMobilleKickClipper"
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, key_path) as key:
        winreg.SetValueEx(key, "DisplayName", 0, winreg.REG_SZ, APP_NAME)
        winreg.SetValueEx(key, "DisplayVersion", 0, winreg.REG_SZ, VERSION)
        winreg.SetValueEx(key, "Publisher", 0, winreg.REG_SZ, "MaxMobille")
        winreg.SetValueEx(key, "InstallLocation", 0, winreg.REG_SZ, str(app_dir))
        winreg.SetValueEx(key, "UninstallString", 0, winreg.REG_SZ, str(app_dir / "Uninstall.cmd"))
        winreg.SetValueEx(key, "NoModify", 0, winreg.REG_DWORD, 1)
        winreg.SetValueEx(key, "NoRepair", 0, winreg.REG_DWORD, 1)


def desktop_folder() -> Path:
    try:
        key_path = r"Software\Microsoft\Windows\CurrentVersion\Explorer\User Shell Folders"
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, key_path) as key:
            value, _ = winreg.QueryValueEx(key, "Desktop")
        return Path(os.path.expandvars(value))
    except OSError:
        return Path(os.environ.get("USERPROFILE", str(Path.home()))) / "Desktop"


def main() -> int:
    silent = "--silent" in sys.argv
    try:
        if "--update" in sys.argv:
            time.sleep(3)  # dopusti staroj verziji aplikacije da se potpuno ugasi
        bundle = Path(getattr(sys, "_MEIPASS", Path(__file__).parent))
        payload = bundle / "payload"
        if not payload.exists():
            raise RuntimeError("Installer payload nije pronađen.")
        local = Path(os.environ["LOCALAPPDATA"])
        app_dir = local / "Programs" / APP_NAME
        app_dir.mkdir(parents=True, exist_ok=True)
        shutil.copytree(payload, app_dir, dirs_exist_ok=True)
        shutil.copy2(bundle / "Uninstall.cmd", app_dir / "Uninstall.cmd")

        executable = app_dir / "MaxMobilleKickClipper.exe"
        desktop = desktop_folder() / f"{APP_NAME}.lnk"
        programs = Path(os.environ["APPDATA"]) / "Microsoft" / "Windows" / "Start Menu" / "Programs" / APP_NAME
        programs.mkdir(parents=True, exist_ok=True)
        warnings = []
        for shortcut in (desktop, programs / f"{APP_NAME}.lnk"):
            try:
                shortcut.parent.mkdir(parents=True, exist_ok=True)
                create_shortcut(shortcut, executable, app_dir)
            except Exception as exc:
                warnings.append(f"Prečac nije kreiran: {exc}")
        try:
            register_uninstall(app_dir)
        except OSError as exc:
            warnings.append(f"Deinstalacija nije registrirana: {exc}")
        if not silent:
            suffix = "\n\n" + "\n".join(warnings) if warnings else ""
            message("Instalacija je uspješno završena. Aplikacija će se sada pokrenuti." + suffix)
            subprocess.Popen([str(executable)], cwd=app_dir, creationflags=0x08000000)
        return 0
    except Exception as exc:
        if not silent:
            message(f"Instalacija nije uspjela:\n\n{exc}", "MaxMobille installer", 0x10)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())

