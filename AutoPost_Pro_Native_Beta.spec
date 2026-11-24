# -*- mode: python ; coding: utf-8 -*-
# Native Beta preview: independent from AutoPost_Pro_Beta.spec (browser).
# Only approved empty sample workbook; no developer .env or browser profiles.
from PyInstaller.utils.hooks import collect_all

playwright_datas, playwright_bins, playwright_hidden = collect_all("playwright")
psycopg_datas, psycopg_bins, psycopg_hidden = collect_all("psycopg")
binary_datas, binary_bins, binary_hidden = collect_all("psycopg_binary")
webview_datas, webview_bins, webview_hidden = collect_all("webview")
language_datas, language_bins, language_hidden = collect_all("faster_whisper")
translate_datas, translate_bins, translate_hidden = collect_all("ctranslate2")
audio_datas, audio_bins, audio_hidden = collect_all("av")

datas = [
    ("web", "web"),
    ("packaging/danh_sach_video.xlsx", "."),
    ("packaging/beta_version.json", "."),
    (".env.example", "."),
    ("tools/whisperps_transcribe.ps1", "tools"),
    ("tools/whisperps_worker.ps1", "tools"),
    ("models/stt-language", "models/stt-language"),
]
datas += playwright_datas + psycopg_datas + binary_datas + webview_datas
datas += language_datas + translate_datas + audio_datas

a = Analysis(
    ["desktop_native.py"],
    pathex=["."],
    binaries=playwright_bins + psycopg_bins + binary_bins + webview_bins + language_bins + translate_bins + audio_bins,
    datas=datas,
    hiddenimports=(
        playwright_hidden + psycopg_hidden + binary_hidden + webview_hidden
        + language_hidden + translate_hidden + audio_hidden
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
