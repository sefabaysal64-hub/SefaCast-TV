# -*- mode: python ; coding: utf-8 -*-


a = Analysis(
    ['C:/Users/sefad/Downloads/sefacast-tv-v2/sefacast-tv-v2/installer.py'],
    pathex=[],
    binaries=[],
    datas=[('C:/Users/sefad/Downloads/sefacast-tv-v2/sefacast-tv-v2/build/installer_payload', 'payload')],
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
    name='SefaCast-TV-Installer',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=['C:/Users/sefad/Downloads/sefacast-tv-v2/sefacast-tv-v2/assets/sefacast.ico'],
)
