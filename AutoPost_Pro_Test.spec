# -*- mode: python ; coding: utf-8 -*-

from PyInstaller.utils.hooks import collect_all


playwright_datas, playwright_binaries, playwright_hiddenimports = collect_all("playwright")
psycopg_datas, psycopg_binaries, psycopg_hiddenimports = collect_all("psycopg")
psycopg_binary_datas, psycopg_binary_binaries, psycopg_binary_hiddenimports = collect_all("psycopg_binary")

datas = [
    ("web", "web"),
    ("packaging/danh_sach_video.xlsx", "."),
    (".env.example", "."),
    ("alembic.ini", "."),
    ("migrations", "migrations"),
]
datas += playwright_datas + psycopg_datas + psycopg_binary_datas

binaries = playwright_binaries + psycopg_binaries + psycopg_binary_binaries
hiddenimports = (
    playwright_hiddenimports
    + psycopg_hiddenimports
    + psycopg_binary_hiddenimports
)

a = Analysis(
    ["main.py"],
    pathex=["."],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[
        "IPython",
        "PyQt5",
        "matplotlib",
        "notebook",
        "pytest",
        "scipy",
        "tkinter",
    ],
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
    name="AutoPost_Pro_Test",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    console=True,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon="NONE",
)
