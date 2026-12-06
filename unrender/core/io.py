"""Read job specifications as JSON and write review images or finite-valued measurement JSON to paths."""

from contextlib import contextmanager
import json
import sys
from pathlib import Path

from PIL import Image


def read_json(path):
    return json.loads(Path(path).read_text())


def write_json(path, data):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, allow_nan=False) + "\n")


def save_image(path, image):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    if not isinstance(image, Image.Image):
        image = Image.fromarray(image)
    if path.suffix.lower() in (".jpg", ".jpeg"):
        image.save(path, quality=94, subsampling=0)
    else:
        image.save(path)


@contextmanager
def alignment_report(path):
    """Preserve the result format and record changed input grids next to the output file."""
    records = []
    yield records
    sidecar = Path(str(path) + ".alignment.json")
    if records or sidecar.exists():
        write_json(sidecar, {"resampled": records})
    for change in records:
        w, h = change["source_px"]
        x, y = change["target_px"]
        print(f"Resampled {change['input']} from {w}x{h} to {x}x{y} ({change['filter']})", file=sys.stderr)
