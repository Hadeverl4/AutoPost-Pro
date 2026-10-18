# -*- mode: python ; coding: utf-8 -*-
# SAFE BETA DISTRIBUTION ONLY: never bundle the developer's working Excel.
# The exact packaging workbook must pass tools.beta_release_guard SHA-256 gate.
from PyInstaller.utils.hooks import collect_all

playwright_datas, playwright_bins, playwright_hidden = collect_all("playwright")
psycopg_datas, psycopg_bins, psycopg_hidden = collect_all("psycopg")
binary_datas, binary_bins, binary_hidden = collect_all("psycopg_binary")

datas = [
    ("web", "web"),
    ("packaging/danh_sach_video.xlsx", "."),
    ("packaging/beta_version.json", "."),
    (".env.example", "."),
]
datas += playwright_datas + psycopg_datas + binary_datas

a = Analysis(
    ["main.py"],
    pathex=["."],
    binaries=playwright_bins + psycopg_bins + binary_bins,
    datas=datas,
    hiddenimports=playwright_hidden + psycopg_hidden + binary_hidden,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=["IPython", "PyQt5", "matplotlib", "notebook", "pytest", "scipy", "tkinter"],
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
    name="AutoPost_Pro_Beta",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=True,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon="web/assets/autopost-icon.ico",
)
