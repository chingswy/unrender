"""Extract visible bank pixels from the registered bridge photograph."""
import argparse
import json
from pathlib import Path
import sys

import numpy as np
from PIL import Image

CASE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(CASE.parents[1]))
from unrender.core.reference import reference_rgb


def prepare(source, destination):
    photo = np.asarray(reference_rgb(source))
    if photo.shape[:2] != (1000, 1333):
        raise ValueError('Expected the registered landscape bridge photograph')
    survey = json.loads((CASE / 'scene/data/environment.json').read_text())
    crest = dict(survey['ridge'])
    # Three stretches clear of the suspension, sign and foreground traffic.
    # Stop each column above the red parapet and below the hazy sky edge.
    coverage = np.zeros(photo.shape[:2], dtype=np.uint8)
    for left, right in [(937, 968), (993, 1107), (1147, 1333)]:
        for x in range(left, right):
            top, bottom = crest[x] + 1, 726
            rows = np.arange(top, bottom)
            # Ease into plain bank colour along the sides of each window.
            side_weight = min(1., (x-left+.5)/8, (right-x-.5)/8)
            weight = np.minimum(side_weight, (rows-top+.5)/3)
            coverage[rows, x] = np.rint(255 * weight * weight * (3-2*weight))
    y, x = np.nonzero(coverage)
    bounds = [int(x.min()), int(y.min()), int(x.max()) + 1, int(y.max()) + 1]
    x0, y0, x1, y1 = bounds
    alpha = coverage[y0:y1, x0:x1]
    rgba = np.dstack((photo[y0:y1, x0:x1], alpha))
    rgba[alpha == 0, :3] = 0
    # The material uses a single measured bank colour behind gaps and outside the field.
    bank_colour = np.median(photo[coverage == 255], axis=0).astype(int).tolist()
    texture = destination / 'assets/bridge/shoreline.png'
    mapping = destination / 'scene/data/shoreline.json'
    texture.parent.mkdir(parents=True, exist_ok=True)
    mapping.parent.mkdir(parents=True, exist_ok=True)
    Image.fromarray(rgba).save(texture, optimize=True)
    mapping.write_text(json.dumps(dict(bounds=bounds, uncovered_srgb=bank_colour), indent=2) + '\n')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source', type=Path)
    parser.add_argument('--out', type=Path, default=CASE, help='case directory for the texture and its mapping')
    args = parser.parse_args()
    prepare(args.source, args.out)
