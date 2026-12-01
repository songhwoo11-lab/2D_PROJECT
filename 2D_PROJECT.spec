# -*- mode: python ; coding: utf-8 -*-

from pathlib import Path

from PyInstaller.utils.hooks import collect_all


project_root = Path(SPECPATH)
pico2d_datas, pico2d_binaries, pico2d_hiddenimports = collect_all("pico2d")
sdl2_datas, sdl2_binaries, sdl2_hiddenimports = collect_all("sdl2")
sdl2dll_datas, sdl2dll_binaries, sdl2dll_hiddenimports = collect_all("sdl2dll")

analysis = Analysis(
    [str(project_root / "src" / "main.py")],
    pathex=[str(project_root / "src")],
    binaries=pico2d_binaries + sdl2_binaries + sdl2dll_binaries,
    datas=[
        (str(project_root / "image"), "image"),
        (str(project_root / "sound"), "sound"),
    ]
    + pico2d_datas
    + sdl2_datas
    + sdl2dll_datas,
    hiddenimports=(
        pico2d_hiddenimports + sdl2_hiddenimports + sdl2dll_hiddenimports
    ),
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
    optimize=0,
)

pyz = PYZ(analysis.pure)

exe = EXE(
    pyz,
    analysis.scripts,
    analysis.binaries,
    analysis.datas,
    [],
    name="2D_PROJECT",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)
