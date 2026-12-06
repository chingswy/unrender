"""Flood sky on the upright working grid, optionally producing a feathered RGBA projection plate."""
import argparse
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from unrender.environment import sky
from unrender.core.io import read_json, save_image
from unrender.core.reference import reference_rgb


def main():
    import cv2
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('photo')
    p.add_argument('--regions', type=read_json, required=True,
                   help='Working-pixel seeds, optional include/exclude polygons, thresholds and support polygon')
    p.add_argument('--out', required=True, help='Binary mask PNG')
    p.add_argument('--plate', help='Optional straight RGB + coverage PNG at the same registration')
    p.add_argument('--repair-px', type=float, default=16)
    p.add_argument('--feather-px', type=float, default=30)
    a = p.parse_args()
    rgb = np.asarray(reference_rgb(a.photo))
    regions = a.regions.copy()
    support = np.ones(rgb.shape[:2], dtype='uint8')
    outline = regions.pop('support_polygon', None)
    if outline is not None:
        support.fill(0)
        cv2.fillPoly(support, [np.int32(outline)], 1)
    mask = sky.sky_mask(rgb, limit=support, **regions)
    save_image(a.out, mask)
    if a.plate:
        save_image(a.plate, sky.prepare_plate(rgb, mask, support, feather_px=a.feather_px, repair_px=a.repair_px))


if __name__ == '__main__':
    main()
