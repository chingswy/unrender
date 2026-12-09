"""Rebuild the eight repeating bedroom swatches from the upright source photo."""
import argparse
from pathlib import Path
import sys

import cv2
import numpy as np
from PIL import Image, ImageOps

CASE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(CASE.parents[1]))
from unrender.look.pigment import pigment
from unrender.review.image.rectify import quad_homography, rectify


def prepare(source, destination):
    with Image.open(source) as image:
        photo = np.asarray(ImageOps.exif_transpose(image).convert('RGB'))
    if photo.shape[:2] != (4284, 5712):
        raise ValueError('Expected the upright bedroom photo at native size')
    destination.mkdir(parents=True, exist_ok=True)

    def save(filename, swatch, sigma, strength):
        gray = cv2.cvtColor(swatch, cv2.COLOR_RGB2GRAY)
        linear = (gray.astype(np.float32) / 255) ** 2.2
        h, w = gray.shape
        tile = pigment(linear, sigma, strength, overlap_xy=(round(w / 8), round(h / 8)))
        options = {'quality': 94} if filename.endswith('.jpg') else {'optimize': True}
        Image.fromarray(tile).save(destination / filename, **options)

    # Each veneer rectangle is ordered along and across the grain.
    boards = [
        ('walnut.png', [(1110,2850),(2040,2920),(2046,3125),(1158,3035)], (750,180), 55, .68),
        ('cabinet.png', [(4260,2590),(4680,2660),(4670,2730),(4257,2662)], (560,88), 37, .9),
        ('drawer.jpg', [(4235,2625),(4660,2705),(4656,2769),(4232,2688)], (448,72), 22, .46),
        ('lining.png', [(3985.32,2189.94),(3949.39,2702.33),(3345.25,2552.39),(3367.99,2098.14)],
         (330,500), 55, 1.0),
    ]
    for filename, quad, size, sigma, strength in boards:
        swatch, _ = rectify(photo, quad_homography(quad, size), size)
        save(filename, swatch, sigma, strength)

    save('boucle.png', photo[2410:2560, 2760:2900], 14, .52)
    save('upholstery.png', photo[2365:2505, 5310:5480], 16, .52)
    save('leather.png', photo[3080:3160, 2590:2680], 9, .8)
    save('work_cotton_grain.jpg', photo[1840:1968, 734:846], 8, 1.86)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source', type=Path)
    parser.add_argument('--out', type=Path, default=CASE / 'assets/surfaces')
    args = parser.parse_args()
    prepare(args.source, args.out)
