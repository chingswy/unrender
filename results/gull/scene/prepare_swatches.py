"""Rebuild local granite and feather swatches from the native gull photo."""
import argparse
from pathlib import Path
import sys

import cv2
import numpy as np
from PIL import Image

CASE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(CASE.parents[1]))
from unrender.look.pigment import pigment
from unrender.review.image.rectify import quad_homography
from unrender.core.reference import reference_rgb


def prepare(source, destination):
    gray = np.asarray(reference_rgb(source, short_edge=None).convert('L'))
    if gray.shape != (5712, 4284):
        raise ValueError('Expected the upright gull photo at native size')
    destination.mkdir(parents=True, exist_ok=True)

    def save(name, swatch, sigma, strength):
        linear = (swatch.astype(np.float32) / 255) ** 2.2
        h, w = swatch.shape
        tile = pigment(linear, sigma, strength, overlap_xy=(round(w / 8), round(h / 8)))
        Image.fromarray(tile).save(destination / name, quality=94)

    # Both stone samples cover the same illuminated square on the surveyed pier face.
    plane = quad_homography([(755.63,4149.59), (1878.03,4485.45),
                             (1886.60,6477.58), (751.34,5705.07)], (700,705))
    for name, size, sigma, strength in [('granite-grain.jpg', 172, 20, .56),
                                        ('shaft-minerals.jpg', 430, 50, .59)]:
        y, x = np.indices((size, size), dtype=np.float32)
        step = 172 / size
        xy = np.dstack((252 + (x + .5) * step - .5, 119 + (y + .5) * step - .5))
        native = cv2.perspectiveTransform(xy, plane)
        swatch = cv2.remap(gray, native, None, cv2.INTER_CUBIC)
        save(name, swatch, sigma, strength)

    save('cheek-plumage.jpg', gray[2550:2587, 2284:2321], 5, .82)
    save('breast-plumage.jpg', gray[2834:2922, 2252:2340], 10, .82)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source', type=Path)
    parser.add_argument('--out', type=Path, default=CASE / 'assets')
    args = parser.parse_args()
    prepare(args.source, args.out)
