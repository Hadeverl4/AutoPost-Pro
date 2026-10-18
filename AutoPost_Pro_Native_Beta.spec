# -*- mode: python ; coding: utf-8 -*-
# Native Beta preview: independent from AutoPost_Pro_Beta.spec (browser).
# Only approved empty sample workbook; no developer .env or browser profiles.
from PyInstaller.utils.hooks import collect_all

playwright_datas, playwright_bins, playwright_hidden = collect_all("playwright")
psycopg_datas, psycopg_bins, psycopg_hidden = collect_all("psycopg")
binary_datas, binary_bins, binary_hidden = collect_all("psycopg_binary")
webview_datas, webview_bins, webview_hidden = collect_all("webview")

datas = [
    ("web", "web"),
    ("packaging/danh_sach_video.xlsx", "."),
    ("packaging/beta_version.json", "."),
    (".env.example", "."),
]
datas += playwright_datas + psycopg_datas + binary_datas + webview_datas

a = Analysis(
    ["desktop_native.py"],
    pathex=["."],
    binaries=playwright_bins + psycopg_bins + binary_bins + webview_bins,
    datas=datas,
    hiddenimports=(
        playwright_hidden + psycopg_hidden + binary_hidden + webview_hidden
        + ["clr", "webview.platforms.winforms", "webview.platforms.edgechromium"]
    ),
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
    name="AutoPost_Pro_Native_Beta",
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
    icon="web/assets/autopost-icon.ico",
)
