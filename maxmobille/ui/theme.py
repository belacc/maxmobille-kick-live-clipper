APP_STYLE = r"""
* { font-family: "Segoe UI Variable", "Segoe UI"; font-size: 13px; }
QMainWindow, QWidget#appRoot { background: #090d0b; color: #edf5ef; }
QScrollArea, QScrollArea QWidget#qt_scrollarea_viewport { background: #090d0b; border: 0; }
QFrame#sidebar { background: #0d1511; border-right: 1px solid #203128; }
QFrame#topbar { background: #0b100d; border-bottom: 1px solid #19251e; }
QLabel#brand { color: #ffffff; font-size: 18px; font-weight: 800; letter-spacing: 1px; }
QLabel#brandAccent { color: #53fc18; font-size: 11px; font-weight: 700; }
QLabel#pageTitle { color: #ffffff; font-size: 26px; font-weight: 750; }
QLabel#pageSubtitle { color: #829188; font-size: 13px; }
QLabel#sectionTitle { color: #ffffff; font-size: 16px; font-weight: 650; }
QLabel#muted { color: #829188; }
QLabel#heroTitle { color: #ffffff; font-size: 28px; font-weight: 800; }
QLabel#heroText { color: #a9b5ae; font-size: 14px; }
QLabel#metricValue { color: #ffffff; font-size: 25px; font-weight: 750; }
QLabel#metricLabel { color: #839088; font-size: 12px; }
QLabel#previewIcon { color: #53fc18; font-size: 46px; font-weight: 800; }
QFrame#card { background: #111814; border: 1px solid #223229; border-radius: 14px; }
QFrame#heroCard { background: #111b15; border: 1px solid #2b4936; border-radius: 18px; }
QFrame#preview { background: #080c0a; border: 1px solid #27372e; border-radius: 14px; }
QFrame#pillOnline { background: #17331f; border: 1px solid #2f7040; border-radius: 10px; }
QFrame#pillOffline { background: #282d2a; border: 1px solid #3a423d; border-radius: 10px; }
QPushButton { background: #152019; color: #eaf2ec; border: 1px solid #2a3c31; border-radius: 9px; padding: 9px 13px; }
QPushButton:hover { background: #1a2920; border-color: #53fc18; color: #ffffff; }
QPushButton:pressed { background: #213525; }
QPushButton:disabled { color: #536057; background: #111713; border-color: #202a23; }
QPushButton#primary { background: #53fc18; color: #071006; border: 0; font-weight: 750; padding: 11px 16px; }
QPushButton#primary:hover { background: #6cff38; }
QPushButton#danger { background: #251715; color: #ff8e7c; border-color: #563029; }
QPushButton#clipButton { background: #131d17; border: 1px solid #2c3d32; padding: 16px; font-size: 14px; font-weight: 650; text-align: left; }
QPushButton#clipButton:hover { background: #183020; border-color: #53fc18; }
QPushButton#navButton { background: transparent; border: 0; color: #91a097; text-align: left; padding: 11px 14px; border-radius: 8px; font-weight: 550; }
QPushButton#navButton:hover { color: #ffffff; background: #142019; border: 0; }
QPushButton#navButton:checked { color: #ffffff; background: #183020; border-left: 3px solid #53fc18; padding-left: 11px; }
QLineEdit, QSpinBox, QComboBox { background: #0d1410; color: #f1f6f2; border: 1px solid #2a3a30; border-radius: 9px; padding: 9px 11px; selection-background-color: #2e772f; }
QLineEdit:focus, QSpinBox:focus, QComboBox:focus { border-color: #53fc18; }
QComboBox::drop-down { border: 0; width: 28px; }
QComboBox QAbstractItemView { background: #111914; color: #ffffff; border: 1px solid #314239; selection-background-color: #234a2b; padding: 4px; }
QPlainTextEdit { background: #090e0b; color: #c5d1ca; border: 1px solid #24342b; border-radius: 12px; padding: 10px; font-family: "Cascadia Mono", Consolas; font-size: 12px; }
QTableWidget { background: #0d1310; alternate-background-color: #111914; color: #e9f0eb; border: 1px solid #223128; border-radius: 12px; gridline-color: transparent; selection-background-color: #1d3b25; }
QHeaderView::section { background: #121b16; color: #8f9c94; border: 0; border-bottom: 1px solid #27372e; padding: 11px; font-weight: 650; }
QTableWidget::item { padding: 9px; border-bottom: 1px solid #18231d; }
QProgressBar { background: #0b100d; border: 1px solid #25342b; border-radius: 6px; height: 10px; color: transparent; }
QProgressBar::chunk { background: #53fc18; border-radius: 5px; }
QScrollBar:vertical { background: #0c110e; width: 10px; margin: 0; }
QScrollBar::handle:vertical { background: #2b3930; min-height: 28px; border-radius: 5px; }
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0; }
QToolTip { background: #18231d; color: #ffffff; border: 1px solid #3c5545; padding: 6px; }
"""

