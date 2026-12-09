from __future__ import annotations

from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QVBoxLayout


class Card(QFrame):
    def __init__(self, parent=None, hero: bool = False):
        super().__init__(parent)
        self.setObjectName("heroCard" if hero else "card")


class StatCard(Card):
    def __init__(self, label: str, accent: str = "#53fc18", parent=None):
        super().__init__(parent)
        box = QVBoxLayout(self); box.setContentsMargins(17, 15, 17, 15)
        bar = QFrame(); bar.setFixedHeight(3); bar.setStyleSheet(f"background:{accent};border-radius:1px")
        self.value = QLabel("0", objectName="metricValue")
        box.addWidget(bar); box.addSpacing(8); box.addWidget(self.value); box.addWidget(QLabel(label, objectName="metricLabel"))


class StatusPill(QFrame):
    def __init__(self, text: str = "OFFLINE", online: bool = False, parent=None):
        super().__init__(parent); self.setFixedHeight(24)
        box = QHBoxLayout(self); box.setContentsMargins(9, 2, 9, 2); box.setSpacing(6)
        self.dot = QLabel("●"); self.label = QLabel(text); box.addWidget(self.dot); box.addWidget(self.label)
        self.set_status(text, online)

    def set_status(self, text: str, online: bool):
        self.setObjectName("pillOnline" if online else "pillOffline"); self.style().unpolish(self); self.style().polish(self)
        self.dot.setStyleSheet(f"color:{'#53fc18' if online else '#7a8780'}")
        self.label.setStyleSheet("font-size:11px;font-weight:700"); self.label.setText(text)

