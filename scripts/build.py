"""Baut PAGER als eigenständige Anwendung mit PyInstaller.

* **Windows:** ``dist/PAGER/PAGER.exe`` (Ordner) und mit ``--onefile`` zusätzlich ``dist/onefile/PAGER.exe``
* **macOS:**   ``dist/PAGER.app``

Mit ``--package`` werden die Ergebnisse für ein GitHub-Release nach ``release/`` gepackt
(``PAGER-<version>-windows.zip``, ``PAGER-<version>-windows.exe``, ``PAGER-<version>-macos.zip``).

    uv run python scripts/build.py [--onefile] [--package]
"""

from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "src"
RESOURCES = SRC / "pager" / "resources"
BUILD = ROOT / "build"
DIST = ROOT / "dist"
RELEASE = ROOT / "release"
ONEFILE = DIST / "onefile"

sys.path.insert(0, str(SRC))
from pager import APP_NAME, __version__  # noqa: E402

BUNDLE_ID = "io.github.ynkblw.pager"


APP_ICON = RESOURCES / "app-icon.png"  # 1024 × 1024, abgerundete Ecken transparent
# macOS-Icons sitzen mit Rand im Raster (824 von 1024 px), sonst wirkt das Icon im Dock zu groß.
MAC_ICON_SCALE = 824 / 1024


def render_png(size: int, scale: float = 1.0) -> bytes:
    from PySide6.QtCore import QBuffer, QByteArray, QIODevice, QRect, Qt
    from PySide6.QtGui import QGuiApplication, QImage, QPainter

    _app = QGuiApplication.instance() or QGuiApplication(sys.argv[:1])
    source = QImage(str(APP_ICON))
    if source.isNull():
        raise SystemExit(f"App-Icon fehlt: {APP_ICON}")
    inner = round(size * scale)
    scaled = source.scaled(inner, inner, Qt.IgnoreAspectRatio, Qt.SmoothTransformation)
    image = QImage(size, size, QImage.Format_ARGB32)
    image.fill(Qt.transparent)
    painter = QPainter(image)
    offset = (size - inner) // 2
    painter.drawImage(QRect(offset, offset, inner, inner), scaled)
    painter.end()
    data = QByteArray()
    buffer = QBuffer(data)
    buffer.open(QIODevice.WriteOnly)
    image.save(buffer, "PNG")
    return bytes(data)


def write_ico(out: Path, sizes=(16, 24, 32, 48, 64, 128, 256)) -> None:
    """Windows-.ico mit mehreren Größen (PNG-komprimierte Einträge), damit Explorer und Taskleiste scharf bleiben."""
    import struct

    images = [render_png(s) for s in sizes]
    header = struct.pack("<HHH", 0, 1, len(sizes))
    offset = len(header) + 16 * len(sizes)
    entries = b""
    for size, data in zip(sizes, images):
        dim = 0 if size >= 256 else size  # 0 steht für 256
        entries += struct.pack("<BBBBHHII", dim, dim, 0, 0, 1, 32, len(data), offset)
        offset += len(data)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_bytes(header + entries + b"".join(images))


def make_icon() -> Path:
    if sys.platform == "win32":
        ico = BUILD / "pager.ico"
        write_ico(ico)
        return ico
    if sys.platform == "darwin":
        iconset = BUILD / "pager.iconset"
        shutil.rmtree(iconset, ignore_errors=True)
        iconset.mkdir(parents=True)
        for size in (16, 32, 128, 256, 512):
            (iconset / f"icon_{size}x{size}.png").write_bytes(render_png(size, MAC_ICON_SCALE))
            (iconset / f"icon_{size}x{size}@2x.png").write_bytes(render_png(size * 2, MAC_ICON_SCALE))
        icns = BUILD / "pager.icns"
        subprocess.run(["iconutil", "-c", "icns", str(iconset), "-o", str(icns)], check=True)
        return icns
    png = BUILD / "pager.png"
    png.parent.mkdir(parents=True, exist_ok=True)
    png.write_bytes(render_png(256))
    return png


def pyinstaller(icon: Path, onefile: bool, dist: Path = DIST) -> None:
    sep = ";" if sys.platform == "win32" else ":"
    cmd = [
        sys.executable, "-m", "PyInstaller", "--noconfirm", "--clean", "--windowed",
        "--name", APP_NAME, "--icon", str(icon), "--paths", str(SRC),
        "--add-data", f"{RESOURCES}{sep}pager/resources",
        "--distpath", str(dist), "--workpath", str(BUILD / ("onefile" if onefile else "pyinstaller")), "--specpath", str(BUILD),
    ]
    if sys.platform == "darwin":
        cmd += ["--osx-bundle-identifier", BUNDLE_ID]
    if onefile:
        cmd += ["--onefile"]
    cmd.append(str(SRC / "pager" / "__main__.py"))
    subprocess.run(cmd, check=True)


def patch_plist() -> None:
    import plistlib

    path = DIST / f"{APP_NAME}.app" / "Contents" / "Info.plist"
    with path.open("rb") as f:
        info = plistlib.load(f)
    info.update({
        "CFBundleDisplayName": APP_NAME,
        "CFBundleShortVersionString": __version__,
        "CFBundleVersion": __version__,
        "NSHighResolutionCapable": True,
        "LSMinimumSystemVersion": "12.0",
        "LSApplicationCategoryType": "public.app-category.productivity",
        "NSHumanReadableCopyright": "PAGER",
    })
    with path.open("wb") as f:
        plistlib.dump(info, f)
    # Nach dem Ändern der Info.plist neu (ad hoc) signieren, sonst gilt das Bundle als beschädigt.
    subprocess.run(["codesign", "--force", "--deep", "--sign", "-", str(path.parent.parent)], check=True)


def package() -> list[Path]:
    RELEASE.mkdir(exist_ok=True)
    out = []
    if sys.platform == "win32":
        z = RELEASE / f"{APP_NAME}-{__version__}-windows"
        shutil.make_archive(str(z), "zip", DIST, APP_NAME)  # Ordner PAGER/ mit PAGER.exe
        out.append(z.with_suffix(".zip"))
        single = ONEFILE / f"{APP_NAME}.exe"
        if single.is_file():
            target = RELEASE / f"{APP_NAME}-{__version__}-windows.exe"
            shutil.copy2(single, target)
            out.append(target)
    elif sys.platform == "darwin":
        z = RELEASE / f"{APP_NAME}-{__version__}-macos.zip"
        z.unlink(missing_ok=True)
        # ditto erhält Symlinks und Signatur des Bundles (anders als zip/shutil)
        subprocess.run(["ditto", "-c", "-k", "--sequesterRsrc", "--keepParent",
                        str(DIST / f"{APP_NAME}.app"), str(z)], check=True)
        out.append(z)
    return out


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--onefile", action="store_true",
                        help="Windows: zusätzlich eine einzelne PAGER.exe bauen")
    parser.add_argument("--package", action="store_true", help="Ergebnisse nach release/ packen")
    args = parser.parse_args()

    shutil.rmtree(DIST, ignore_errors=True)
    icon = make_icon()
    pyinstaller(icon, onefile=False)
    if sys.platform == "darwin":
        patch_plist()
        # Den Hilfsordner dist/PAGER braucht nur Windows; auf macOS zählt das .app-Bundle.
        shutil.rmtree(DIST / APP_NAME, ignore_errors=True)
    if args.onefile and sys.platform == "win32":
        pyinstaller(icon, onefile=True, dist=ONEFILE)
    for path in package() if args.package else []:
        print(f"Paket: {path}")
    print(f"Fertig: {DIST}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
