from __future__ import annotations

import os
import subprocess
import threading
import webbrowser
from pathlib import Path

import psutil
from PySide6.QtCore import QObject, QTimer, Qt, Signal
from PySide6.QtGui import QAction, QCloseEvent, QIcon
from PySide6.QtWidgets import (
    QApplication, QCheckBox, QComboBox, QFileDialog, QFormLayout, QFrame, QHBoxLayout,
    QLabel, QLineEdit, QListWidget, QMainWindow, QMessageBox, QPlainTextEdit, QPushButton,
    QSpinBox, QStackedWidget, QSystemTrayIcon, QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget,
)

from ..db import Database
from ..doctor import checks
from ..paths import CACHE_DIR, DEFAULT_OUTPUT_DIR, ensure_dirs
from ..streaming import ClipExporter, StreamRecorder
from ..updater import latest_release, repository, update_available


STYLE = """
QWidget { background:#101411; color:#e8f1e9; font-family:'Segoe UI'; font-size:13px; }
QFrame#sidebar { background:#151b16; border-right:1px solid #263129; }
QPushButton { background:#1c261e; border:1px solid #314036; border-radius:7px; padding:9px 12px; text-align:left; }
QPushButton:hover { border-color:#53fc18; color:#53fc18; }
QPushButton#primary { background:#53fc18; color:#081006; font-weight:700; border:0; text-align:center; }
QLineEdit,QSpinBox,QComboBox,QPlainTextEdit,QTableWidget { background:#171d18; border:1px solid #303b32; border-radius:6px; padding:6px; }
QHeaderView::section { background:#202922; padding:7px; border:0; }
QLabel#title { font-size:24px; font-weight:700; color:#53fc18; }
QLabel#metric { font-size:20px; font-weight:700; }
"""


class Bridge(QObject):
    log = Signal(str)
    refresh = Signal()
    clip_done = Signal(str, int, str)
    error = Signal(str)
    update = Signal(str, str)


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        ensure_dirs()
        self.db = Database()
        self.bridge = Bridge()
        self.bridge.log.connect(self.append_log)
        self.bridge.refresh.connect(self.refresh_all)
        self.bridge.clip_done.connect(self._clip_saved)
        self.bridge.error.connect(lambda message: QMessageBox.critical(self, "Greška", message))
        self.bridge.update.connect(self._show_update)
        self.recorders: dict[str, StreamRecorder] = {}
        self.setWindowTitle("MaxMobille Kick Live Clipper")
        self.resize(1240, 780)
        self.setStyleSheet(STYLE)
        self._build_ui()
        self._build_tray()
        self.refresh_all()
        self.metric_timer = QTimer(self)
        self.metric_timer.timeout.connect(self.refresh_metrics)
        self.metric_timer.start(2500)
        QTimer.singleShot(1200, self.check_updates)

    def _build_ui(self):
        root = QWidget()
        layout = QHBoxLayout(root); layout.setContentsMargins(0, 0, 0, 0); layout.setSpacing(0)
        side = QFrame(objectName="sidebar"); side.setFixedWidth(220)
        side_layout = QVBoxLayout(side)
        brand = QLabel("MAXMOBILLE\nCLIPPER", objectName="title"); side_layout.addWidget(brand)
        self.pages = QStackedWidget()
        definitions = [
            ("Dashboard", self._dashboard_page), ("Streameri", self._streamers_page),
            ("Live Monitor", self._monitor_page), ("Manual Clipper", self._manual_page),
            ("Gotovi klipovi", self._clips_page), ("Admin Panel", self._admin_page),
        ]
        for index, (name, factory) in enumerate(definitions):
            button = QPushButton(name); button.clicked.connect(lambda _=False, i=index: self.pages.setCurrentIndex(i))
            side_layout.addWidget(button); self.pages.addWidget(factory())
        side_layout.addStretch()
        stop = QPushButton("STOP ALL"); stop.clicked.connect(self.stop_all); side_layout.addWidget(stop)
        layout.addWidget(side); layout.addWidget(self.pages, 1)
        self.setCentralWidget(root)

    def _page(self, title: str):
        widget = QWidget(); layout = QVBoxLayout(widget); layout.setContentsMargins(28, 24, 28, 24)
        layout.addWidget(QLabel(title, objectName="title")); return widget, layout

    def _dashboard_page(self):
        page, box = self._page("Dashboard")
        self.metrics = QLabel(objectName="metric"); self.metrics.setWordWrap(True); box.addWidget(self.metrics)
        auto = QPushButton("AUTO CLIP – 1 KLIK", objectName="primary"); auto.clicked.connect(self.start_all); box.addWidget(auto)
        box.addWidget(QLabel("Stabilna v1: live provjera, rolling buffer i ručni klipovi. AI rangiranje i automatski vertikalni render dolaze u sljedećoj fazi."))
        box.addStretch(); return page

    def _streamers_page(self):
        page, box = self._page("Streameri")
        row = QHBoxLayout(); self.streamer_input = QLineEdit(); self.streamer_input.setPlaceholderText("korisničko ime ili https://kick.com/ime")
        add = QPushButton("Dodaj"); add.clicked.connect(self.add_streamer); row.addWidget(self.streamer_input, 1); row.addWidget(add); box.addLayout(row)
        self.streamer_table = QTableWidget(0, 4); self.streamer_table.setHorizontalHeaderLabels(["Streamer", "Praćenje", "Snimanje", "Akcija"]); self.streamer_table.horizontalHeader().setStretchLastSection(True)
        box.addWidget(self.streamer_table); return page

    def _monitor_page(self):
        page, box = self._page("Live Monitor")
        self.log_view = QPlainTextEdit(); self.log_view.setReadOnly(True); box.addWidget(self.log_view)
        return page

    def _manual_page(self):
        page, box = self._page("Manual Clipper")
        self.clip_streamer = QComboBox(); box.addWidget(self.clip_streamer)
        row = QHBoxLayout()
        for seconds in (15, 30, 60, 90, 120):
            button = QPushButton(f"Posljednjih {seconds}s"); button.clicked.connect(lambda _=False, s=seconds: self.save_clip(s)); row.addWidget(button)
        box.addLayout(row); box.addWidget(QLabel("Streamer mora imati aktivan rolling buffer. Klip se izvozi bez zaustavljanja snimanja.")); box.addStretch(); return page

    def _clips_page(self):
        page, box = self._page("Gotovi klipovi")
        self.clips_table = QTableWidget(0, 4); self.clips_table.setHorizontalHeaderLabels(["Streamer", "Trajanje", "Datum", "Datoteka"]); self.clips_table.horizontalHeader().setStretchLastSection(True); box.addWidget(self.clips_table)
        open_button = QPushButton("Otvori output folder"); open_button.clicked.connect(lambda: os.startfile(self.output_dir())); box.addWidget(open_button); return page

    def _admin_page(self):
        page, box = self._page("Admin Panel"); form = QFormLayout()
        output_row = QHBoxLayout(); self.output_edit = QLineEdit(self.db.setting("output_dir", str(DEFAULT_OUTPUT_DIR))); choose = QPushButton("Odaberi"); choose.clicked.connect(self.choose_output); output_row.addWidget(self.output_edit); output_row.addWidget(choose); form.addRow("Output folder", output_row)
        self.buffer_spin = QSpinBox(); self.buffer_spin.setRange(2, 60); self.buffer_spin.setValue(int(self.db.setting("buffer_minutes", "10"))); form.addRow("Rolling buffer (min)", self.buffer_spin)
        self.repo_edit = QLineEdit(self.db.setting("github_repo", "belacc/maxmobille-kick-live-clipper")); self.repo_edit.setPlaceholderText("owner/repository"); form.addRow("GitHub repository", self.repo_edit)
        save = QPushButton("Sačuvaj postavke", objectName="primary"); save.clicked.connect(self.save_settings); form.addRow(save)
        box.addLayout(form)
        self.doctor_label = QLabel(); self.doctor_label.setTextInteractionFlags(Qt.TextSelectableByMouse); box.addWidget(self.doctor_label)
        doctor = QPushButton("Provjeri komponente"); doctor.clicked.connect(self.run_doctor_ui); box.addWidget(doctor); box.addStretch(); return page

    def _build_tray(self):
        self.tray = QSystemTrayIcon(self); self.tray.setToolTip("MaxMobille Kick Live Clipper")
        menu = self.tray.contextMenu() or __import__('PySide6.QtWidgets', fromlist=['QMenu']).QMenu()
        show = QAction("Prikaži", self); show.triggered.connect(self.showNormal); menu.addAction(show)
        quit_action = QAction("Izlaz", self); quit_action.triggered.connect(self.quit_app); menu.addAction(quit_action)
        self.tray.setContextMenu(menu); self.tray.activated.connect(lambda reason: self.showNormal() if reason == QSystemTrayIcon.Trigger else None); self.tray.show()

    def output_dir(self) -> Path:
        return Path(self.output_edit.text().strip() or DEFAULT_OUTPUT_DIR)

    def add_streamer(self):
        try:
            self.db.add_streamer(self.streamer_input.text()); self.streamer_input.clear(); self.refresh_all()
        except ValueError as exc: QMessageBox.warning(self, "Streamer", str(exc))

    def refresh_all(self):
        streamers = self.db.list_streamers(); self.streamer_table.setRowCount(len(streamers)); self.clip_streamer.clear()
        for row, item in enumerate(streamers):
            username = item["username"]; self.clip_streamer.addItem(username)
            self.streamer_table.setItem(row, 0, QTableWidgetItem(username))
            enabled = QCheckBox(); enabled.setChecked(bool(item["enabled"])); enabled.toggled.connect(lambda state, sid=item["id"]: self.db.set_streamer_enabled(sid, state)); self.streamer_table.setCellWidget(row, 1, enabled)
            self.streamer_table.setItem(row, 2, QTableWidgetItem("Aktivno" if username in self.recorders and self.recorders[username].running else "Zaustavljeno"))
            remove = QPushButton("Ukloni"); remove.clicked.connect(lambda _=False, sid=item["id"], name=username: self.remove_streamer(sid, name)); self.streamer_table.setCellWidget(row, 3, remove)
        clips = self.db.list_clips(); self.clips_table.setRowCount(len(clips))
        for row, clip in enumerate(clips):
            for column, value in enumerate((clip["streamer"], f'{clip["duration"]}s', clip["created_at"][:19], clip["path"])): self.clips_table.setItem(row, column, QTableWidgetItem(str(value)))
        self.refresh_metrics()

    def remove_streamer(self, sid: int, username: str):
        recorder = self.recorders.pop(username, None)
        if recorder: recorder.stop()
        self.db.remove_streamer(sid); self.refresh_all()

    def start_all(self):
        if not all(ok for name, ok, _ in checks() if name in ("FFmpeg", "Streamlink")):
            QMessageBox.warning(self, "Nedostaju komponente", "Pokreni provjeru u Admin Panelu."); return
        for item in self.db.list_streamers():
            if item["enabled"] and item["username"] not in self.recorders:
                recorder = StreamRecorder(item["username"], CACHE_DIR, self.buffer_spin.value(), self.bridge.log.emit)
                self.recorders[item["username"]] = recorder; recorder.start()
        self.append_log("[BUFFER] AUTO CLIP praćenje je pokrenuto."); self.refresh_all()

    def stop_all(self):
        recorders = list(self.recorders.values()); self.recorders.clear()
        threading.Thread(target=lambda: ([r.stop() for r in recorders], self.bridge.log.emit("[BUFFER] Svi procesi su zaustavljeni."), self.bridge.refresh.emit()), daemon=True).start()

    def save_clip(self, seconds: int):
        username = self.clip_streamer.currentText()
        if not username: return
        def work():
            try:
                path = ClipExporter(self.output_dir()).export_last(username, CACHE_DIR / username, seconds)
                self.bridge.clip_done.emit(username, seconds, str(path))
            except Exception as exc: self.bridge.error.emit(str(exc))
        threading.Thread(target=work, daemon=True).start(); self.append_log(f"[CLIP] Izvoz posljednjih {seconds}s za {username}...")

    def _clip_saved(self, username: str, seconds: int, path: str):
        self.db.add_clip(username, Path(path), seconds); self.append_log(f"[SAVED] Klip sačuvan: {path}"); self.refresh_all()

    def append_log(self, message: str): self.log_view.appendPlainText(message)

    def refresh_metrics(self):
        clips = len(self.db.list_clips()); active = sum(r.running for r in self.recorders.values())
        self.metrics.setText(f"Aktivna snimanja: {active}    Praćeni streameri: {len(self.db.list_streamers())}    Klipovi: {clips}\nCPU: {psutil.cpu_percent():.0f}%    RAM: {psutil.virtual_memory().percent:.0f}%    Disk: {psutil.disk_usage(str(self.output_dir().anchor or 'C:')).percent:.0f}%")

    def choose_output(self):
        chosen = QFileDialog.getExistingDirectory(self, "Odaberi output folder", str(self.output_dir()))
        if chosen: self.output_edit.setText(chosen)

    def save_settings(self):
        self.output_dir().mkdir(parents=True, exist_ok=True)
        self.db.set_setting("output_dir", self.output_edit.text()); self.db.set_setting("buffer_minutes", self.buffer_spin.value()); self.db.set_setting("github_repo", self.repo_edit.text().strip())
        QMessageBox.information(self, "Postavke", "Postavke su sačuvane.")

    def run_doctor_ui(self):
        self.doctor_label.setText("\n".join(f"{'✓' if ok else '✗'} {name}: {detail}" for name, ok, detail in checks()))

    def check_updates(self):
        repo = repository(self.db.setting("github_repo", ""))
        if not repo: return
        def work():
            try:
                release = latest_release(repo)
                if release and update_available(release): self.bridge.update.emit(release.version, release.installer_url or release.page_url)
            except Exception as exc: self.bridge.log.emit(f"[UPDATE] Provjera nije uspjela: {exc}")
        threading.Thread(target=work, daemon=True).start()

    def _show_update(self, version: str, url: str):
        if QMessageBox.question(self, "Dostupna nadogradnja", f"Dostupna je verzija {version}. Otvoriti preuzimanje?") == QMessageBox.Yes: webbrowser.open(url)

    def closeEvent(self, event: QCloseEvent):
        event.ignore(); self.hide(); self.tray.showMessage("MaxMobille Clipper", "Aplikacija nastavlja raditi u system trayu.")

    def quit_app(self):
        for recorder in list(self.recorders.values()): recorder.stop()
        self.tray.hide(); QApplication.quit()

