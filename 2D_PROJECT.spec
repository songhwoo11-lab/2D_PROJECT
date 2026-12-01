# -*- mode: python ; coding: utf-8 -*-

from pathlib import Path

from PyInstaller.utils.hooks import collect_all
from PyInstaller.utils.win32.versioninfo import (
    FixedFileInfo,
    StringFileInfo,
    StringStruct,
    StringTable,
    VarFileInfo,
    VarStruct,
    VSVersionInfo,
)


project_root = Path(SPECPATH)
app_version_info = VSVersionInfo(
    FixedFileInfo(filevers=(1, 0, 0, 0), prodvers=(1, 0, 0, 0)),
    [
        StringFileInfo(
            [
                StringTable(
                    "040904B0",
                    [
                        StringStruct("FileDescription", "Challenging Gunner"),
                        StringStruct("InternalName", "Challenging Gunner"),
                        StringStruct("OriginalFilename", "Challenging Gunner.exe"),
                        StringStruct("ProductName", "Challenging Gunner"),
                        StringStruct("ProductVersion", "1.0.0.0"),
                        StringStruct("FileVersion", "1.0.0.0"),
                    ],
                ),
            ]
        ),
        VarFileInfo([VarStruct("Translation", [1033, 1200])]),
    ],
)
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
    name="Challenging Gunner",
    icon=str(project_root / "image" / "gun.png"),
    version=app_version_info,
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
