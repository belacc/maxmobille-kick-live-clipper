from __future__ import annotations

import argparse
import sys

from .doctor import run_doctor


def main() -> int:
    parser = argparse.ArgumentParser(prog="MaxMobille Kick Live Clipper")
    parser.add_argument("--doctor", action="store_true", help="Provjeri FFmpeg, NVENC, CUDA i Streamlink")
    args = parser.parse_args()
    if args.doctor:
        return run_doctor(verbose=True)

    from PySide6.QtWidgets import QApplication
    from .ui.main_window import MainWindow

    app = QApplication(sys.argv)
    app.setApplicationName("MaxMobille Kick Live Clipper")
    app.setOrganizationName("MaxMobille")
    window = MainWindow()
    window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())

