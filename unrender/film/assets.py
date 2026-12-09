"""Locate third-party film assets on this machine, or fetch them into a user cache.

Fonts and system cursors are licensed separately, so projects never vendor them.
"""

import hashlib
import io
import os
import shutil
import subprocess
import sys
import tempfile
import urllib.request
import zipfile
from pathlib import Path

INTER_VERSION = "4.1"
INTER_SHA256 = "693b77d4f32ee9b8bfc995589b5fad5e99adf2832738661f5402f9978429a8e3"
INTER_URL = f"https://github.com/rsms/inter/releases/download/v{INTER_VERSION}/Inter-{INTER_VERSION}.zip"
MAC_CURSORS = Path(
    "/System/Library/Frameworks/ApplicationServices.framework/Versions/A/Frameworks/"
    "HIServices.framework/Versions/A/Resources/cursors"
)


def cache_dir():
    """Return the per-user asset cache (UNRENDER_CACHE, else ~/.cache/unrender)."""
    return Path(os.environ.get("UNRENDER_CACHE", Path.home() / ".cache/unrender")).expanduser()


def _sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _install(data, dest):
    dest.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=dest.parent, delete=False) as stream:
        stream.write(data)
    os.replace(stream.name, dest)
    return dest


def inter_font():
    """Return InterVariable.woff2 at the pinned release, downloading it once if needed.

    Searches UNRENDER_FONT_DIR, the user and system font folders and the cache.
    Only a byte-identical file is accepted, so text renders the same everywhere.
    """
    name = "InterVariable.woff2"
    folders = [os.environ.get("UNRENDER_FONT_DIR"), "~/Library/Fonts", "/Library/Fonts",
               "~/.local/share/fonts", "~/.fonts", "/usr/share/fonts", "/usr/local/share/fonts"]
    cached = cache_dir() / f"fonts/Inter-{INTER_VERSION}" / name
    candidates = [cached]
    for folder in filter(None, folders):
        root = Path(folder).expanduser()
        if root.is_dir():
            candidates += sorted(root.rglob(name))
    for path in candidates:
        if path.is_file() and _sha256(path) == INTER_SHA256:
            return path
    print(f"Downloading Inter {INTER_VERSION} into {cached.parent}", file=sys.stderr)
    with urllib.request.urlopen(INTER_URL, timeout=120) as response:
        archive = zipfile.ZipFile(io.BytesIO(response.read()))
    data = archive.read(f"web/{name}")
    if hashlib.sha256(data).hexdigest() != INTER_SHA256:
        raise RuntimeError(f"{INTER_URL} did not contain the expected {name}")
    return _install(data, cached)


def mac_cursor(name, size=256):
    """Rasterize a macOS system cursor (e.g. "openhand") to a square RGBA PNG in the cache.

    The cursors ship with macOS as vector PDFs and are rendered locally with sips.
    """
    dest = cache_dir() / f"cursors/{name}-{size}.png"
    if dest.is_file():
        return dest
    source = MAC_CURSORS / name / "cursor.pdf"
    if not source.is_file() or shutil.which("sips") is None:
        raise FileNotFoundError(f"The {name!r} system cursor needs macOS ({source})")
    dest.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=dest.parent) as temp:
        out = Path(temp) / "cursor.png"
        subprocess.run(["sips", "-s", "format", "png", "-Z", str(size), str(source), "--out", str(out)],
                       check=True, capture_output=True)
        os.replace(out, dest)
    return dest
