from pathlib import Path

root = Path(SPECPATH)
a = Analysis(
    ['installer/bootstrap.py'],
    pathex=[str(root)],
    binaries=[],
    datas=[('dist/MaxMobilleKickClipper', 'payload'), ('installer/Uninstall.cmd', '.')],
    hiddenimports=[],
    hookspath=[],
    runtime_hooks=[],
    excludes=['PySide6', 'streamlink', 'pytest'],
    noarchive=False,
)
pyz = PYZ(a.pure)
exe = EXE(
    pyz, a.scripts, a.binaries, a.datas,
    name='MaxMobilleKickClipper-Setup',
    debug=False, bootloader_ignore_signals=False, strip=False, upx=True,
    console=False, version='version_info.txt',
)

