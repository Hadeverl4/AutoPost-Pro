"""Generate branded resources from the user-approved project-root PNG.
Windows-only: System.Drawing resizes to 256px; no Python package installs.
"""
import base64
import os
from pathlib import Path
import shutil
import struct
import subprocess

ROOT = Path(__file__).resolve().parents[1]
sources = [p for p in ROOT.iterdir() if p.is_file() and p.suffix.lower() == ".png" and p.name.startswith("Tivi cổ điển tải video giữa địa cầu")]
assets = ROOT / "web" / "assets"
assets.mkdir(exist_ok=True)
canonical_source = assets / "autopost-icon.png"
if len(sources) > 1:
    raise SystemExit("Expected at most one owner-approved icon PNG in the project root")
if sources:
    shutil.copyfile(sources[0], canonical_source)
source = canonical_source
s = str(source).replace("'", "''")
d = str(assets / "autopost-icon-256.png").replace("'", "''")
ps = f"""
Add-Type -AssemblyName System.Drawing
$source = [System.Drawing.Image]::FromFile('{s}')
try {{
  $bitmap = New-Object System.Drawing.Bitmap(256,256)
  try {{
    $canvas = [System.Drawing.Graphics]::FromImage($bitmap)
    try {{
      $canvas.CompositingQuality = [System.Drawing.Drawing2D.CompositingQuality]::HighQuality
      $canvas.InterpolationMode = [System.Drawing.Drawing2D.InterpolationMode]::HighQualityBicubic
      $canvas.SmoothingMode = [System.Drawing.Drawing2D.SmoothingMode]::HighQuality
      $canvas.Clear([System.Drawing.Color]::Transparent)
      $canvas.DrawImage($source, 0, 0, 256, 256)
    }} finally {{ $canvas.Dispose() }}
    $bitmap.Save('{d}', [System.Drawing.Imaging.ImageFormat]::Png)
  }} finally {{ $bitmap.Dispose() }}
}} finally {{ $source.Dispose() }}
"""
encoded = base64.b64encode(ps.encode("utf-16-le")).decode("ascii")
subprocess.run(["powershell.exe", "-NoProfile", "-NonInteractive", "-EncodedCommand", encoded], check=True)
png = (assets / "autopost-icon-256.png").read_bytes()
if not png.startswith(b"\x89PNG\r\n\x1a\n"):
    raise RuntimeError("Invalid generated icon PNG")
# ICO directory: 256x256, 32 bits RGBA, embedded PNG
ico = struct.pack("<HHH", 0, 1, 1)
ico += struct.pack("<BBBBHHII", 0, 0, 0, 0, 1, 32, len(png), 22)
(assets / "autopost-icon.ico").write_bytes(ico + png)
print("Generated branded PNG (source + 256px) and Windows ICO.")
