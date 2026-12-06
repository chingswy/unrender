"""Score the native delivery against the photograph and the 95 surveyed wall and marking edges."""
import argparse
from collections import defaultdict
from pathlib import Path
import sys

import cv2 as cv
import numpy as np
from PIL import Image

CASE = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(next(p for p in CASE.parents if (p/'unrender').is_dir())))
from unrender.review.image.edges import edge_profiles
from unrender.core.io import read_json, write_json
from unrender.core.reference import reference_rgb


def traces_by_radius():
    groups = defaultdict(list)
    for name, spec in read_json(Path(__file__).with_name('edge-stations.json')).items():
        pts = np.asarray(spec['stations'])
        for a, b in zip(pts, pts[1:]):
            d = b-a
            normal = np.array([-d[1], d[0]])/np.linalg.norm(d)
            if normal[0 if name == 'step_lip' else 1] < 0:
                normal *= -1
            for t in (.32, .68):
                x, y = a+t*d
                if name == 'right_wall_top' and 587 < x < 607 and 311 < y < 340:
                    continue  # The sign obscures this station.
                radius = spec['radius']
                if spec['mode'] == 'ridge':
                    radius = min(radius, max(2.5, .052*(y-539)+1.5))
                # Stations and output offsets are at width 1008. Sample on the 2016 px survey image.
                groups[radius].append(dict(name=name, mode=spec['mode'], xy=[2*x-.5, 2*y-.5], normal=normal))
    return groups


def check(reference, render):
    ref = np.asarray(reference_rgb(reference, short_edge=None))
    image = np.asarray(Image.open(render).convert('RGB'))
    if image.shape != ref.shape or image.shape != (3024, 4032, 3):
        raise ValueError('The photographic delivery check requires 4032 × 3024 RGB')
    diff = ref.astype('float32')-image
    # The original edge survey uses OpenCV luminance before resizing, independently of ICC colour scoring.
    gray = [Image.fromarray(cv.resize(cv.imread(str(p), cv.IMREAD_GRAYSCALE), (2016, 1512),
                                      interpolation=cv.INTER_AREA)).convert('RGB') for p in (reference, render)]
    scans = []
    for radius, traces in traces_by_radius().items():
        t = 2*np.arange(-radius, radius+.01, .125)
        scans.extend(edge_profiles(*gray, traces, offsets_px=t, short_edge=None)['scans'])
    offsets = [abs(row['offset_px'])/2 for row in scans if row['offset_px'] is not None]
    mse = float(np.mean(diff*diff, dtype=np.float64)/65025)
    median = float(np.median(offsets))
    return dict(native_mse=mse, native_mae=float(np.mean(abs(diff), dtype=np.float64)/255),
                edge_profiles=len(scans), resolved=len(offsets), median_edge_1008=median,
                passed=mse <= .0012 and len(offsets) == 95 and median <= .5)


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('reference', type=Path)
    p.add_argument('render', type=Path)
    p.add_argument('--out', required=True, type=Path)
    args = p.parse_args()
    stats = check(args.reference, args.render)
    write_json(args.out, stats)
    raise SystemExit(0 if stats['passed'] else 1)
