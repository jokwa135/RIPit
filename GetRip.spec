# -*- mode: python ; coding: utf-8 -*-


from pathlib import Path

source_data = [(str(p), folder) for folder in ('core', 'ui', 'assets')
               for p in Path(folder).iterdir()
               if p.is_file() and (p.suffix == '.py' if folder != 'assets' else p.suffix in ('.ttf', '.png', '.ico'))]

a = Analysis(
    ['app.py'],
    pathex=['.'],
    binaries=[('../yt-dlp.exe', '.'), ('../ffmpeg.exe', '.'), ('../deno.exe', '.')],
    datas=source_data,
    hiddenimports=[],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
    optimize=0,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name='GetRip',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    upx_exclude=['yt-dlp.exe', 'ffmpeg.exe', 'deno.exe'],
    runtime_tmpdir=None,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon='assets/getrip-icon-polished.ico',
)
