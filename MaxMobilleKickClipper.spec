from pathlib import Path

root = Path(SPECPATH)
a = Analysis(['main.py'], pathex=[str(root)], binaries=[], datas=[('VERSION', '.'), ('assets', 'assets')], hiddenimports=[], hookspath=[], runtime_hooks=[], excludes=['PySide6.QtWebEngineCore', 'PySide6.QtWebEngineWidgets'], noarchive=False)
pyz = PYZ(a.pure)
exe = EXE(pyz, a.scripts, [], exclude_binaries=True, name='MaxMobilleKickClipper', debug=False, bootloader_ignore_signals=False, strip=False, upx=True, console=False, version='version_info.txt')
coll = COLLECT(exe, a.binaries, a.datas, strip=False, upx=True, name='MaxMobilleKickClipper')

