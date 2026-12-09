"""Locate the case, shared library and configurable released footage tree."""
from pathlib import Path
import os
import sys

ROOT = Path(__file__).resolve().parents[3]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
from scene.paths import SHARED_ROOT
if str(SHARED_ROOT) not in sys.path:
    sys.path.insert(1, str(SHARED_ROOT))

INPUT_ROOT = Path(os.environ.get("SHOWCASE_INPUT_ROOT", SHARED_ROOT / "build/bedroom-showcase/inputs"))
