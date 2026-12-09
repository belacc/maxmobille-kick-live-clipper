from __future__ import annotations

import os
import subprocess
import sys
import threading
import time
import webbrowser
from pathlib import Path

import psutil
from PySide6.QtCore import QObject, QTimer, Qt, Signal
from PySide6.QtGui import QAction, QCloseEvent, QIcon
from PySide6.QtWidgets import (
    QAbstractItemView, QApplication, QCheckBox, QComboBox, QFileDialog, QFormLayout,
    QFrame, QGridLayout, QHBoxLayout, QHeaderView, QLabel, QLineEdit, QMainWindow,
    QMenu, QMessageBox, QPlainTextEdit, QProgressBar, QPushButton, QScrollArea,
    QSpinBox, QStackedWidget, QSystemTrayIcon, QTableWidget, QTableWidgetItem,
    QVBoxLayout, QWidget,
)

from ..auto_clipper import AutoClipEngine
from ..db import Database
from ..doctor import checks
from ..paths import CACHE_DIR, DATA_DIR, DEFAULT_OUTPUT_DIR, ensure_dirs
from ..streaming import ClipExporter, StreamRecorder
from ..updater import Release, download_installer, latest_release, repository, update_available
from .theme import APP_STYLE
from .widgets import Card, StatCard, StatusPill


def resource_path(relative: str) -> Path:
    base = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parents[2]))
    return base / relative


class Bridge(QObject):
    log = Signal(str)
    refresh = Signal()
    clip_done = Signal(str, int, str, int, str)
    error = Signal(str)
    update = Signal(object)
    update_progress = Signal(int, str)
    update_ready = Signal(str)
    manual_progress = Signal(str, int, int, str)


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        ensure_dirs()
        self.db = Database()
        self.bridge = Bridge()
        self.bridge.log.connect(self.append_log)
        self.bridge.refresh.connect(self.refresh_all)
        self.bridge.clip_done.connect(self._clip_saved)
        self.bridge.error.connect(lambda text: QMessageBox.critical(self, "Klip nije napravljen", text))
        self.bridge.update.connect(self._show_update)
        self.bridge.update_progress.connect(self._update_progress)
        self.bridge.update_ready.connect(self._update_ready)
        self.bridge.manual_progress.connect(self._manual_progress)
        self.recorders: dict[str, StreamRecorder] = {}
        self.auto_engines: dict[str, AutoClipEngine] = {}
        self.pending_exports: set[str] = set()
        self.nav_buttons: list[QPushButton] = []
        self.log_history: list[str] = []

        self.setWindowTitle("MaxMobille Kick Live Clipper")
        self.setMinimumSize(1120, 720)
        self.resize(1380, 850)
        self.setWindowIcon(QIcon(str(resource_path("assets/logo.svg"))))
        self.setStyleSheet(APP_STYLE)
        self._build_ui()
        self._build_tray()
        self.refresh_all()
        self.metric_timer = QTimer(self)
        self.metric_timer.timeout.connect(self.refresh_runtime)
        self.metric_timer.start(1000)
        QTimer.singleShot(1500, self.check_updates)

    def _build_ui(self):
        root = QWidget(objectName="appRoot")
        root_box = QHBoxLayout(root); root_box.setContentsMargins(0, 0, 0, 0); root_box.setSpacing(0)
        sidebar = QFrame(objectName="sidebar"); sidebar.setFixedWidth(232)
        side = QVBoxLayout(sidebar); side.setContentsMargins(16, 20, 16, 16); side.setSpacing(5)
        brand_row = QHBoxLayout()
        mark = QLabel("K"); mark.setAlignment(Qt.AlignCenter); mark.setFixedSize(40, 40)
        mark.setStyleSheet("background:#53fc18;color:#071006;border-radius:10px;font-size:22px;font-weight:900")
        names = QVBoxLayout(); names.setSpacing(0); names.addWidget(QLabel("MAXMOBILLE", objectName="brand")); names.addWidget(QLabel("LIVE CLIPPER", objectName="brandAccent"))
        brand_row.addWidget(mark); brand_row.addLayout(names); brand_row.addStretch(); side.addLayout(brand_row); side.addSpacing(24)

        self.pages = QStackedWidget()
        definitions = [
            ("⌂   Dashboard", "Pregled sistema", self._dashboard_page),
            ("◉   Streameri", "Kanali i praćenje", self._streamers_page),
            ("●   Live Monitor", "Status i logovi", self._monitor_page),
            ("✂   Manual Clipper", "Brzi ručni klipovi", self._manual_page),
            ("✦   Auto Clipper", "Automatska detekcija", self._auto_page),
            ("▣   Gotovi klipovi", "Biblioteka", self._clips_page),
            ("⚙   Admin Panel", "Postavke", self._admin_page),
        ]
        for index, (label, subtitle, factory) in enumerate(definitions):
            button = QPushButton(label, objectName="navButton"); button.setCheckable(True)
            button.clicked.connect(lambda _=False, i=index, s=subtitle: self._switch_page(i, s))
            side.addWidget(button); self.nav_buttons.append(button); self.pages.addWidget(factory())
        self.nav_buttons[0].setChecked(True); side.addStretch()
        self.global_status = StatusPill("SISTEM SPREMAN", True); side.addWidget(self.global_status)
        stop = QPushButton("■  ZAUSTAVI SVE", objectName="danger"); stop.clicked.connect(self.stop_all); side.addWidget(stop)

        content = QWidget(); content_box = QVBoxLayout(content); content_box.setContentsMargins(0, 0, 0, 0); content_box.setSpacing(0)
        topbar = QFrame(objectName="topbar"); topbar.setFixedHeight(62)
        top = QHBoxLayout(topbar); top.setContentsMargins(26, 0, 26, 0)
        self.breadcrumb = QLabel("Pregled sistema", objectName="muted"); self.top_live = StatusPill("0 AKTIVNIH", False)
        top.addWidget(self.breadcrumb); top.addStretch(); top.addWidget(self.top_live)
        content_box.addWidget(topbar); content_box.addWidget(self.pages, 1)
        root_box.addWidget(sidebar); root_box.addWidget(content, 1); self.setCentralWidget(root)

    def _switch_page(self, index: int, subtitle: str):
        self.pages.setCurrentIndex(index); self.breadcrumb.setText(subtitle)
        for i, button in enumerate(self.nav_buttons): button.setChecked(i == index)

    def _scroll_page(self, title: str, subtitle: str):
        host = QWidget(); outer = QVBoxLayout(host); outer.setContentsMargins(0, 0, 0, 0)
        scroll = QScrollArea(); scroll.setWidgetResizable(True); scroll.setFrameShape(QFrame.NoFrame); scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        page = QWidget(); box = QVBoxLayout(page); box.setContentsMargins(30, 25, 30, 30); box.setSpacing(16)
        box.addWidget(QLabel(title, objectName="pageTitle")); box.addWidget(QLabel(subtitle, objectName="pageSubtitle"))
        scroll.setWidget(page); outer.addWidget(scroll); return host, box

    def _dashboard_page(self):
        page, box = self._scroll_page("Dashboard", "Sve što se događa s tvojim streamovima na jednom mjestu.")
        hero = Card(hero=True); hero_box = QHBoxLayout(hero); hero_box.setContentsMargins(24, 22, 24, 22)
        text = QVBoxLayout(); hero_title = QLabel("Pretvori live trenutke u klipove", objectName="heroTitle"); hero_title.setWordWrap(True); text.addWidget(hero_title)
        desc = QLabel("Pokreni rolling buffer i automatsku detekciju za sve odabrane streamere.", objectName="heroText"); desc.setWordWrap(True); text.addWidget(desc)
        self.auto_main_button = QPushButton("▶  POKRENI AUTO CLIP", objectName="primary"); self.auto_main_button.setFixedWidth(220); self.auto_main_button.clicked.connect(self.start_all)
        hero_box.addLayout(text, 1); hero_box.addWidget(self.auto_main_button); box.addWidget(hero)
        stats = QGridLayout(); stats.setSpacing(12)
        self.stat_active = StatCard("Aktivna snimanja"); self.stat_streamers = StatCard("Praćeni streameri", "#46a6ff"); self.stat_clips = StatCard("Gotovi klipovi", "#b66cff"); self.stat_system = StatCard("CPU / RAM", "#ffb44a")
        for col, card in enumerate((self.stat_active, self.stat_streamers, self.stat_clips, self.stat_system)): stats.addWidget(card, 0, col)
        box.addLayout(stats)
        lower = QHBoxLayout(); lower.setSpacing(12)
        activity = Card(); abox = QVBoxLayout(activity); abox.setContentsMargins(18, 16, 18, 16); abox.addWidget(QLabel("Nedavna aktivnost", objectName="sectionTitle")); self.activity_label = QLabel("Još nema aktivnosti.", objectName="muted"); self.activity_label.setWordWrap(True); abox.addWidget(self.activity_label); abox.addStretch()
        health = Card(); hbox = QVBoxLayout(health); hbox.setContentsMargins(18, 16, 18, 16); hbox.addWidget(QLabel("Status sistema", objectName="sectionTitle")); self.health_label = QLabel(objectName="muted"); self.health_label.setWordWrap(True); hbox.addWidget(self.health_label); hbox.addStretch()
        lower.addWidget(activity, 2); lower.addWidget(health, 1); box.addLayout(lower); box.addStretch(); return page

    def _streamers_page(self):
        page, box = self._scroll_page("Streameri", "Dodaj Kick kanal i odaberi koje streamere aplikacija treba pratiti.")
        card = Card(); cbox = QVBoxLayout(card); cbox.setContentsMargins(18, 16, 18, 18)
        row = QHBoxLayout(); self.streamer_input = QLineEdit(); self.streamer_input.setPlaceholderText("Korisničko ime ili https://kick.com/ime")
        add = QPushButton("＋  DODAJ STREAMERA", objectName="primary"); add.clicked.connect(self.add_streamer); self.streamer_input.returnPressed.connect(self.add_streamer)
        row.addWidget(self.streamer_input, 1); row.addWidget(add); cbox.addLayout(row)
        self.streamer_table = self._table(["STREAMER", "PRAĆENJE", "LIVE / BUFFER", "AKCIJA"]); cbox.addWidget(self.streamer_table); box.addWidget(card); return page

    def _monitor_page(self):
        page, box = self._scroll_page("Live Monitor", "Prati konekcije, buffer, detekciju i izvoz u realnom vremenu.")
        card = Card(); cbox = QVBoxLayout(card); cbox.setContentsMargins(16, 14, 16, 16)
        header = QHBoxLayout(); header.addWidget(QLabel("Dnevnik procesa", objectName="sectionTitle")); header.addStretch(); clear = QPushButton("Očisti prikaz"); clear.clicked.connect(lambda: self.log_view.clear()); header.addWidget(clear); cbox.addLayout(header)
        self.log_view = QPlainTextEdit(); self.log_view.setReadOnly(True); self.log_view.setMinimumHeight(500); cbox.addWidget(self.log_view); box.addWidget(card); return page

    def _manual_page(self):
        page, box = self._scroll_page("Manual Clipper", "Odaberi trajanje — aplikacija će sama pokrenuti i napuniti buffer ako je potrebno.")
        grid = QHBoxLayout(); grid.setSpacing(14)
        preview = QFrame(objectName="preview"); preview.setMinimumHeight(270); pbox = QVBoxLayout(preview); pbox.setAlignment(Qt.AlignCenter)
        self.manual_preview_dot = QLabel("●", objectName="previewIcon"); self.manual_preview_dot.setAlignment(Qt.AlignCenter)
        self.manual_preview_title = QLabel("BUFFER NIJE POKRENUT", objectName="sectionTitle"); self.manual_preview_title.setAlignment(Qt.AlignCenter)
        self.manual_preview_sub = QLabel("Odaberi streamer i klikni Pokreni buffer", objectName="muted"); self.manual_preview_sub.setAlignment(Qt.AlignCenter)
        pbox.addStretch(); pbox.addWidget(self.manual_preview_dot); pbox.addWidget(self.manual_preview_title); pbox.addWidget(self.manual_preview_sub); pbox.addStretch()
        controls = Card(); controls.setMinimumWidth(350); cbox = QVBoxLayout(controls); cbox.setContentsMargins(18, 18, 18, 18); cbox.setSpacing(12)
        cbox.addWidget(QLabel("Live izvor", objectName="sectionTitle")); self.clip_streamer = QComboBox(); self.clip_streamer.currentTextChanged.connect(self.refresh_manual_status); cbox.addWidget(self.clip_streamer)
        open_live = QPushButton("↗  Otvori Kick stream"); open_live.clicked.connect(lambda: webbrowser.open(f"https://kick.com/{self.clip_streamer.currentText()}") if self.clip_streamer.currentText() else None); cbox.addWidget(open_live)
        status_row = QHBoxLayout(); self.manual_pill = StatusPill("ZAUSTAVLJENO", False); self.manual_buffer_button = QPushButton("▶  Pokreni buffer", objectName="primary"); self.manual_buffer_button.clicked.connect(self.toggle_manual_buffer)
        status_row.addWidget(self.manual_pill); status_row.addStretch(); status_row.addWidget(self.manual_buffer_button); cbox.addLayout(status_row)
        self.manual_status = QLabel("Buffer: 0s", objectName="muted"); cbox.addWidget(self.manual_status)
        self.manual_progress_bar = QProgressBar(); self.manual_progress_bar.setRange(0, 120); cbox.addWidget(self.manual_progress_bar)
        hint = QLabel("Možeš odmah kliknuti trajanje klipa. Ako buffer nije spreman, zahtjev čeka i automatski se sprema.", objectName="muted"); hint.setWordWrap(True); cbox.addWidget(hint); cbox.addStretch()
        grid.addWidget(preview, 2); grid.addWidget(controls, 1); box.addLayout(grid)
        clips = Card(); clips_box = QVBoxLayout(clips); clips_box.setContentsMargins(18, 16, 18, 18); clips_box.addWidget(QLabel("Spremi posljednji trenutak", objectName="sectionTitle"))
        clip_grid = QGridLayout(); clip_grid.setSpacing(10)
        for index, seconds in enumerate((15, 30, 60, 90, 120)):
            button = QPushButton(f"✂  {seconds} SEKUNDI\n    Spremi posljednji trenutak", objectName="clipButton"); button.setMinimumHeight(68); button.clicked.connect(lambda _=False, s=seconds: self.save_clip(s)); clip_grid.addWidget(button, index // 3, index % 3)
        clips_box.addLayout(clip_grid); box.addWidget(clips); return page

    def _auto_page(self):
        page, box = self._scroll_page("Auto Clipper", "Lokalna detekcija prati audio skokove i promjene scena bez slanja videa u cloud.")
        hero = Card(hero=True); hbox = QHBoxLayout(hero); hbox.setContentsMargins(22, 20, 22, 20)
        left = QVBoxLayout(); left.addWidget(QLabel("Automatska detekcija trenutaka", objectName="heroTitle")); expl = QLabel("Sistem uči normalnu glasnoću streamera, traži nagle reakcije i vizualne promjene, zatim čuva kontekst prije i poslije događaja.", objectName="heroText"); expl.setWordWrap(True); left.addWidget(expl)
        start = QPushButton("✦  POKRENI ZA SVE", objectName="primary"); start.clicked.connect(self.start_all); hbox.addLayout(left, 1); hbox.addWidget(start); box.addWidget(hero)
        settings = Card(); form = QFormLayout(settings); form.setContentsMargins(20, 18, 20, 18); form.setSpacing(12)
        self.auto_sensitivity = QSpinBox(); self.auto_sensitivity.setRange(20, 95); self.auto_sensitivity.setSuffix(" / 100"); self.auto_sensitivity.setValue(int(self.db.setting("auto_sensitivity", "60"))); form.addRow("Prag detekcije", self.auto_sensitivity)
        self.auto_streamer = QComboBox(); form.addRow("Testni streamer", self.auto_streamer)
        test = QPushButton("⚡  TESTIRAJ AUTO KLIP (30s)"); test.clicked.connect(self.test_auto_clip); form.addRow(test)
        self.auto_status_label = QLabel("Auto Clipper nije pokrenut.", objectName="muted"); self.auto_status_label.setWordWrap(True); form.addRow("Status", self.auto_status_label)
        box.addWidget(settings); box.addStretch(); return page

    def _clips_page(self):
        page, box = self._scroll_page("Gotovi klipovi", "Svi ručni i automatski klipovi spremljeni na jednom mjestu.")
        card = Card(); cbox = QVBoxLayout(card); cbox.setContentsMargins(16, 14, 16, 16)
        row = QHBoxLayout(); row.addWidget(QLabel("Biblioteka klipova", objectName="sectionTitle")); row.addStretch(); open_button = QPushButton("Otvori output folder"); open_button.clicked.connect(lambda: os.startfile(self.output_dir())); row.addWidget(open_button); cbox.addLayout(row)
        self.clips_table = self._table(["STREAMER", "TRAJANJE", "VIRAL SCORE", "DATUM", "DATOTEKA"]); self.clips_table.doubleClicked.connect(self.open_selected_clip); cbox.addWidget(self.clips_table); box.addWidget(card); return page

    def _admin_page(self):
        page, box = self._scroll_page("Admin Panel", "Kontroliraj spremanje, buffer, automatsku detekciju i nadogradnje.")
        card = Card(); form = QFormLayout(card); form.setContentsMargins(20, 18, 20, 18); form.setSpacing(13)
        output_row = QHBoxLayout(); self.output_edit = QLineEdit(self.db.setting("output_dir", str(DEFAULT_OUTPUT_DIR))); choose = QPushButton("Odaberi"); choose.clicked.connect(self.choose_output); output_row.addWidget(self.output_edit); output_row.addWidget(choose); form.addRow("Output folder", output_row)
        self.buffer_spin = QSpinBox(); self.buffer_spin.setRange(2, 60); self.buffer_spin.setSuffix(" min"); self.buffer_spin.setValue(int(self.db.setting("buffer_minutes", "10"))); form.addRow("Rolling buffer", self.buffer_spin)
        self.repo_edit = QLineEdit(self.db.setting("github_repo", "belacc/maxmobille-kick-live-clipper")); form.addRow("GitHub updates", self.repo_edit)
        update_row = QHBoxLayout(); self.update_button = QPushButton("↻  PROVJERI NADOGRADNJE"); self.update_button.clicked.connect(lambda: self.check_updates(manual=True)); self.update_label = QLabel("Automatska provjera pri pokretanju", objectName="muted"); update_row.addWidget(self.update_button); update_row.addWidget(self.update_label, 1); form.addRow("Nadogradnja", update_row)
        self.update_bar = QProgressBar(); self.update_bar.setRange(0, 100); self.update_bar.setValue(0); self.update_bar.hide(); form.addRow("Download", self.update_bar)
        save = QPushButton("SAČUVAJ POSTAVKE", objectName="primary"); save.clicked.connect(self.save_settings); form.addRow(save); box.addWidget(card)
        diagnostic = Card(); dbox = QVBoxLayout(diagnostic); dbox.setContentsMargins(18, 16, 18, 18); dbox.addWidget(QLabel("Dijagnostika računala", objectName="sectionTitle")); self.doctor_label = QLabel("Pokreni provjeru za FFmpeg, NVENC, Streamlink i NVIDIA GPU.", objectName="muted"); self.doctor_label.setWordWrap(True); dbox.addWidget(self.doctor_label); doctor = QPushButton("Pokreni provjeru"); doctor.clicked.connect(self.run_doctor_ui); dbox.addWidget(doctor); box.addWidget(diagnostic); box.addStretch(); return page

    def _table(self, headers: list[str]) -> QTableWidget:
        table = QTableWidget(0, len(headers)); table.setHorizontalHeaderLabels(headers); table.verticalHeader().hide(); table.setShowGrid(False); table.setAlternatingRowColors(True); table.setSelectionBehavior(QAbstractItemView.SelectRows); table.setEditTriggers(QAbstractItemView.NoEditTriggers); table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch); table.setMinimumHeight(420); return table

    def _build_tray(self):
        self.tray = QSystemTrayIcon(self.windowIcon(), self); self.tray.setToolTip("MaxMobille Kick Live Clipper")
        menu = QMenu(); show = QAction("Prikaži aplikaciju", self); show.triggered.connect(self.showNormal); menu.addAction(show); menu.addSeparator(); quit_action = QAction("Izlaz", self); quit_action.triggered.connect(self.quit_app); menu.addAction(quit_action)
        self.tray.setContextMenu(menu); self.tray.activated.connect(lambda reason: self.showNormal() if reason == QSystemTrayIcon.Trigger else None); self.tray.show()

    def output_dir(self) -> Path:
        return Path(self.output_edit.text().strip() or DEFAULT_OUTPUT_DIR)

    def add_streamer(self):
        try:
            self.db.add_streamer(self.streamer_input.text()); self.streamer_input.clear(); self.refresh_all(); self.append_log("[STREAMER] Kanal je dodan.")
        except ValueError as exc: QMessageBox.warning(self, "Streamer", str(exc))

    def ensure_recorder(self, username: str) -> StreamRecorder:
        recorder = self.recorders.get(username)
        if recorder and recorder.running: return recorder
        recorder = StreamRecorder(username, CACHE_DIR, self.buffer_spin.value(), self.bridge.log.emit)
        self.recorders[username] = recorder; recorder.start(); self.bridge.log.emit(f"[BUFFER] Pokrećem buffer za {username}..."); return recorder

    def ensure_auto_engine(self, username: str) -> AutoClipEngine:
        engine = self.auto_engines.get(username)
        if engine and engine.running: return engine
        recorder = self.ensure_recorder(username)
        engine = AutoClipEngine(username, recorder, ClipExporter(self.output_dir()), self.bridge.clip_done.emit, self.bridge.log.emit, self.auto_sensitivity.value())
        self.auto_engines[username] = engine; engine.start(); return engine

    def refresh_all(self):
        streamers = self.db.list_streamers(); self.streamer_table.setRowCount(len(streamers))
        current_manual = self.clip_streamer.currentText(); current_auto = self.auto_streamer.currentText(); self.clip_streamer.blockSignals(True); self.clip_streamer.clear(); self.auto_streamer.clear()
        for row, item in enumerate(streamers):
            username = item["username"]; self.clip_streamer.addItem(username); self.auto_streamer.addItem(username)
            self.streamer_table.setItem(row, 0, QTableWidgetItem(username))
            enabled = QCheckBox("Uključeno"); enabled.setChecked(bool(item["enabled"])); enabled.toggled.connect(lambda state, sid=item["id"]: self.db.set_streamer_enabled(sid, state)); self.streamer_table.setCellWidget(row, 1, enabled)
            recorder = self.recorders.get(username); state = "● ONLINE" if recorder and recorder.online else ("◌ POVEZIVANJE" if recorder and recorder.running else "○ ZAUSTAVLJENO")
            self.streamer_table.setItem(row, 2, QTableWidgetItem(f"{state}  ·  {recorder.buffer_seconds if recorder else 0}s"))
            remove = QPushButton("Ukloni", objectName="danger"); remove.clicked.connect(lambda _=False, sid=item["id"], name=username: self.remove_streamer(sid, name)); self.streamer_table.setCellWidget(row, 3, remove)
        if current_manual: self.clip_streamer.setCurrentText(current_manual)
        if current_auto: self.auto_streamer.setCurrentText(current_auto)
        self.clip_streamer.blockSignals(False)
        clips = self.db.list_clips(); self.clips_table.setRowCount(len(clips))
        for row, clip in enumerate(clips):
            values = (clip["streamer"], f'{clip["duration"]}s', str(clip["viral_score"] if clip["viral_score"] is not None else "—"), clip["created_at"][:19].replace("T", " "), clip["path"])
            for column, value in enumerate(values): self.clips_table.setItem(row, column, QTableWidgetItem(value))
        self.refresh_runtime()

    def remove_streamer(self, sid: int, username: str):
        engine = self.auto_engines.pop(username, None); recorder = self.recorders.pop(username, None)
        if engine: engine.stop()
        if recorder: recorder.stop()
        self.db.remove_streamer(sid); self.refresh_all()

    def start_all(self):
        missing = [name for name, ok, _ in checks() if name in ("FFmpeg", "Streamlink") and not ok]
        if missing: QMessageBox.warning(self, "Nedostaju komponente", "Nedostaje: " + ", ".join(missing)); return
        selected = [item["username"] for item in self.db.list_streamers() if item["enabled"]]
        if not selected: QMessageBox.information(self, "Nema streamera", "Dodaj i uključi barem jednog streamera."); return
        for username in selected: self.ensure_auto_engine(username)
        self.append_log(f"[AUTO] Pokrenuto praćenje za {len(selected)} streamera."); self.auto_status_label.setText(f"Aktivno za: {', '.join(selected)}"); self.refresh_all()

    def stop_all(self):
        engines = list(self.auto_engines.values()); recorders = list(self.recorders.values()); self.auto_engines.clear(); self.recorders.clear()
        def work():
            for engine in engines: engine.stop()
            for recorder in recorders: recorder.stop()
            self.bridge.log.emit("[STOP] Svi procesi su sigurno zaustavljeni."); self.bridge.refresh.emit()
        threading.Thread(target=work, daemon=True).start()

    def toggle_manual_buffer(self):
        username = self.clip_streamer.currentText()
        if not username: QMessageBox.information(self, "Manual Clipper", "Prvo dodaj streamera."); return
        recorder = self.recorders.get(username)
        if recorder and recorder.running:
            engine = self.auto_engines.pop(username, None)
            if engine: engine.stop()
            self.recorders.pop(username, None); threading.Thread(target=lambda: (recorder.stop(), self.bridge.refresh.emit()), daemon=True).start()
        else: self.ensure_recorder(username)
        self.refresh_manual_status()

    def save_clip(self, seconds: int):
        username = self.clip_streamer.currentText()
        if not username: QMessageBox.information(self, "Manual Clipper", "Prvo dodaj streamera."); return
        key = f"{username}:{seconds}"
        if key in self.pending_exports: QMessageBox.information(self, "Zahtjev je aktivan", f"Već čekam {seconds}s klip za {username}."); return
        recorder = self.ensure_recorder(username); self.pending_exports.add(key); self.append_log(f"[CLIP] Zahtjev za posljednjih {seconds}s — {username}.")
        def work():
            deadline = time.time() + max(150, seconds + 60)
            try:
                while time.time() < deadline:
                    available = recorder.buffer_seconds; self.bridge.manual_progress.emit(username, available, seconds, "Punim buffer" if available < seconds else "Izvozim klip")
                    if available >= seconds:
                        path = ClipExporter(self.output_dir()).export_last(username, recorder.cache_dir, seconds, {"mode": "manual"})
                        self.bridge.clip_done.emit(username, seconds, str(path), -1, "Ručno spremljen klip"); return
                    if not recorder.running: raise RuntimeError("Snimanje je zaustavljeno prije nego što je buffer bio spreman.")
                    time.sleep(1)
                raise RuntimeError("Stream nije poslao dovoljno videa. Provjeri je li kanal uživo i pokušaj ponovno.")
            except Exception as exc: self.bridge.error.emit(str(exc))
            finally: self.pending_exports.discard(key)
        threading.Thread(target=work, daemon=True).start()

    def test_auto_clip(self):
        username = self.auto_streamer.currentText()
        if not username: QMessageBox.information(self, "Auto Clipper", "Prvo dodaj streamera."); return
        engine = self.ensure_auto_engine(username); engine.test_trigger(); self.auto_status_label.setText(f"Test za {username}: buffer se puni; klip će se spremiti automatski čim bude spreman.")

    def _clip_saved(self, username: str, seconds: int, path: str, score: int, reason: str):
        self.db.add_clip(username, Path(path), seconds, None if score < 0 else score)
        label = f" · score {score}/100" if score >= 0 else ""; self.append_log(f"[SAVED] {username}: {seconds}s{label} — {path}"); self.tray.showMessage("Klip je spreman", f"{username} · {seconds}s{label}"); self.refresh_all()

    def _manual_progress(self, username: str, current: int, target: int, state: str):
        if username != self.clip_streamer.currentText(): return
        self.manual_progress_bar.setMaximum(max(15, target)); self.manual_progress_bar.setValue(min(current, target)); self.manual_status.setText(f"{state}: {current}s / {target}s")

    def refresh_manual_status(self):
        username = self.clip_streamer.currentText(); recorder = self.recorders.get(username)
        if recorder and recorder.running:
            ready = recorder.buffer_seconds; online = recorder.online; self.manual_pill.set_status("LIVE" if online else "POVEZIVANJE", online)
            self.manual_buffer_button.setText("■  Zaustavi buffer"); self._restyle(self.manual_buffer_button, "danger")
            self.manual_preview_title.setText("LIVE BUFFER AKTIVAN" if online else "POVEZIVANJE NA STREAM"); self.manual_preview_sub.setText(f"{username} · {ready}s dostupno"); self.manual_status.setText(f"Buffer spreman: {ready}s" if online else (recorder.last_error or "Povezujem se...")); self.manual_progress_bar.setMaximum(120); self.manual_progress_bar.setValue(min(ready, 120))
        else:
            self.manual_pill.set_status("ZAUSTAVLJENO", False); self.manual_buffer_button.setText("▶  Pokreni buffer"); self._restyle(self.manual_buffer_button, "primary")
            self.manual_preview_title.setText("BUFFER NIJE POKRENUT"); self.manual_preview_sub.setText("Klik na trajanje automatski ga pokreće"); self.manual_status.setText("Buffer: 0s"); self.manual_progress_bar.setValue(0)

    @staticmethod
    def _restyle(widget, name: str):
        if widget.objectName() == name: return
        widget.setObjectName(name); widget.style().unpolish(widget); widget.style().polish(widget)

    def append_log(self, message: str):
        stamp = time.strftime("%H:%M:%S"); line = f"{stamp}  {message}"; self.log_history.append(line); self.log_history = self.log_history[-200:]
        self.log_view.appendPlainText(line); self.activity_label.setText("\n".join(self.log_history[-5:]))

    def refresh_runtime(self):
        active = sum(rec.running for rec in self.recorders.values()); online = sum(rec.online for rec in self.recorders.values()); streamers = len(self.db.list_streamers()); clips = len(self.db.list_clips()); cpu = psutil.cpu_percent(); ram = psutil.virtual_memory().percent
        self.stat_active.value.setText(str(active)); self.stat_streamers.value.setText(str(streamers)); self.stat_clips.value.setText(str(clips)); self.stat_system.value.setText(f"{cpu:.0f}% / {ram:.0f}%")
        self.top_live.set_status(f"{online} LIVE", online > 0); self.global_status.set_status("SNIMANJE AKTIVNO" if active else "SISTEM SPREMAN", True)
        self.health_label.setText(f"CPU  {cpu:.0f}%\nRAM  {ram:.0f}%\nAktivni bufferi  {active}\nAuto detektori  {sum(e.running for e in self.auto_engines.values())}")
        self.refresh_manual_status()
        if int(time.time()) % 4 == 0: self.refresh_streamer_states()

    def refresh_streamer_states(self):
        for row in range(self.streamer_table.rowCount()):
            item = self.streamer_table.item(row, 0)
            if not item: continue
            recorder = self.recorders.get(item.text()); state = "● ONLINE" if recorder and recorder.online else ("◌ POVEZIVANJE" if recorder and recorder.running else "○ ZAUSTAVLJENO")
            self.streamer_table.setItem(row, 2, QTableWidgetItem(f"{state}  ·  {recorder.buffer_seconds if recorder else 0}s"))

    def open_selected_clip(self):
        row = self.clips_table.currentRow()
        if row >= 0:
            path = Path(self.clips_table.item(row, 4).text())
            if path.exists(): os.startfile(path)

    def choose_output(self):
        chosen = QFileDialog.getExistingDirectory(self, "Odaberi output folder", str(self.output_dir()))
        if chosen: self.output_edit.setText(chosen)

    def save_settings(self):
        self.output_dir().mkdir(parents=True, exist_ok=True); self.db.set_setting("output_dir", self.output_edit.text()); self.db.set_setting("buffer_minutes", self.buffer_spin.value()); self.db.set_setting("github_repo", self.repo_edit.text().strip()); self.db.set_setting("auto_sensitivity", self.auto_sensitivity.value()); QMessageBox.information(self, "Postavke", "Postavke su sačuvane.")

    def run_doctor_ui(self):
        self.doctor_label.setText("\n".join(f"{'✓' if ok else '✗'}  {name}: {detail}" for name, ok, detail in checks()))

    def check_updates(self, manual: bool = False):
        repo = repository(self.db.setting("github_repo", ""))
        self.bridge.update_progress.emit(0, "Provjeravam GitHub Releases...")
        def work():
            try:
                release = latest_release(repo)
                if release and update_available(release):
                    self.bridge.update.emit(release)
                else:
                    self.bridge.update_progress.emit(100, "Aplikacija je ažurna.")
                    if manual: self.bridge.log.emit("[UPDATE] Koristiš najnoviju verziju.")
            except Exception as exc:
                self.bridge.update_progress.emit(0, f"Provjera nije uspjela: {exc}")
                self.bridge.log.emit(f"[UPDATE] Provjera nije uspjela: {exc}")
        threading.Thread(target=work, daemon=True).start()

    def _show_update(self, release: Release):
        self.update_label.setText(f"Dostupna verzija {release.version}")
        if QMessageBox.question(self, "Dostupna nadogradnja", f"Dostupna je verzija {release.version}. Preuzeti i instalirati sada?") != QMessageBox.Yes:
            return
        if not release.installer_url:
            webbrowser.open(release.page_url); return
        self.update_button.setEnabled(False); self.update_bar.show(); self.update_bar.setValue(0)
        destination = DATA_DIR / "updates" / f"MaxMobilleKickClipper-{release.version}-Setup.exe"
        def work():
            try:
                def report(done: int, total: int):
                    percent = int(done * 100 / total) if total else 0
                    self.bridge.update_progress.emit(percent, f"Preuzimam {done / 1048576:.1f} / {total / 1048576:.1f} MB" if total else f"Preuzimam {done / 1048576:.1f} MB")
                path = download_installer(release, destination, report)
                self.bridge.update_ready.emit(str(path))
            except Exception as exc:
                self.bridge.update_progress.emit(0, f"Download nije uspio: {exc}")
                self.bridge.error.emit(f"Nadogradnja nije preuzeta.\n\n{exc}")
        threading.Thread(target=work, daemon=True).start()

    def _update_progress(self, percent: int, text: str):
        self.update_label.setText(text); self.update_bar.setValue(max(0, min(100, percent)))
        if percent >= 100 and "ažurna" in text: self.update_bar.hide()

    def _update_ready(self, path: str):
        self.update_button.setEnabled(True); self.update_bar.setValue(100); self.update_label.setText("Download završen i SHA-256 potvrđen.")
        if QMessageBox.question(self, "Nadogradnja je spremna", "Installer je sigurno preuzet i provjeren. Instalirati sada? Aplikacija će se zatvoriti.") != QMessageBox.Yes:
            return
        try:
            subprocess.Popen([path, "--update"], creationflags=0x08000000)
            self.tray.hide(); QApplication.quit()
        except OSError as exc:
            QMessageBox.critical(self, "Installer se ne može pokrenuti", str(exc))

    def closeEvent(self, event: QCloseEvent):
        event.ignore(); self.hide(); self.tray.showMessage("MaxMobille Clipper", "Aplikacija nastavlja raditi u system trayu.")

    def quit_app(self):
        for engine in list(self.auto_engines.values()): engine.stop()
        for recorder in list(self.recorders.values()): recorder.stop()
        self.tray.hide(); QApplication.quit()
