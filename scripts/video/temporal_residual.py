"""Measure adjacent-frame RGB residuals and region luminance on registered pixel pairs."""
import argparse
import json
from pathlib import Path

import cv2
import numpy as np


def remap(image, xy):
    # OpenCV limits each output dimension to a signed short. Chunk sparse tracks.
    return np.concatenate([
        cv2.remap(image, chunk[:, 0][None, :], chunk[:, 1][None, :], cv2.INTER_LINEAR)[0]
        for chunk in np.array_split(xy, (len(xy)+15999)//16000)
    ])


def measure(before, after, *, samples=None, regions=(), max_gradient=None):
    """Compare developed BGR images in 8-bit levels using visible correspondences.

    Each sample gives current integer x/y then previous floating-point x/y, in
    top-left pixel-centre coordinates. Extra columns (e.g. object ID) are ignored.
    Without samples the camera and surfaces must already be registered.
    """
    if before.shape != after.shape or before.ndim != 3 or before.shape[2] != 3:
        raise ValueError('Expected two RGB frames of equal dimensions')
    h, w = before.shape[:2]
    grad = None
    if max_gradient is not None:
        gray = cv2.cvtColor(before, cv2.COLOR_BGR2GRAY).astype(np.float32)
        dx = cv2.Sobel(gray, -1, 1, 0, ksize=3, scale=.125)
        dy = cv2.Sobel(gray, -1, 0, 1, ksize=3, scale=.125)
        grad = cv2.magnitude(dx, dy)
    if samples is None:
        y, x = np.indices((h, w), dtype=np.int32).reshape(2, -1)
        old = before.reshape(-1, 3).astype(np.float32)
        if grad is not None:
            grad = grad.ravel()
    else:
        if samples.ndim != 2 or samples.shape[1] < 4:
            raise ValueError('Expected a sample-by-coordinate array with at least four columns')
        xy = samples[:, :4]
        valid = np.isfinite(xy).all(axis=1) & (xy >= 0).all(axis=1)
        valid &= (xy <= [w-1, h-1, w-1, h-1]).all(axis=1)
        xy = xy[valid]
        if not len(xy) or not np.array_equal(xy[:, :2], xy[:, :2].astype(int)):
            raise ValueError('Supply visible correspondences with integer current pixel coordinates')
        x, y = xy[:, :2].astype(int).T
        previous = xy[:, 2:].astype(np.float32)
        old = remap(before.astype(np.float32), previous)
        if grad is not None:
            grad = remap(grad, previous)
    current = after[y, x].astype(np.float32)
    error = np.abs(old-current).mean(axis=1)
    weights = np.float32([.0722, .7152, .2126])
    old_luma = old @ weights
    new_luma = current @ weights
    usable = np.ones(len(x), dtype=bool) if grad is None else grad < max_gradient
    result = {}
    for name, (x0, y0, x1, y1) in [('all', (0, 0, w, h)), *regions]:
        if name in result or not 0 <= x0 < x1 <= w or not 0 <= y0 < y1 <= h:
            raise ValueError(f'Invalid or duplicate region {name!r}')
        keep = usable & (x >= x0) & (x < x1) & (y >= y0) & (y < y1)
        n = int(keep.sum())
        result[name] = dict(samples=n, mean_abs_rgb=None, p95_abs_rgb=None,
                            previous_mean_luma=None, current_mean_luma=None)
        if n:
            result[name].update(mean_abs_rgb=float(error[keep].mean()), p95_abs_rgb=float(np.percentile(error[keep], 95)),
                                previous_mean_luma=float(old_luma[keep].mean()), current_mean_luma=float(new_luma[keep].mean()))
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('previous', type=Path)
    parser.add_argument('current', type=Path)
    parser.add_argument('--map', type=Path, help='NPZ with samples[N,4+] = current x/y, previous x/y, optional extra columns')
    parser.add_argument('--region', nargs=5, action='append', default=[], metavar=('NAME','X0','Y0','X1','Y1'),
                        help='Additional half-open rectangle in current-frame pixels (repeatable)')
    parser.add_argument('--max-gradient', type=float, help='Only include preceding-frame luma gradients below this level/pixel')
    parser.add_argument('--out', type=Path, help='Write JSON here (default: stdout)')
    args = parser.parse_args()
    frames = []
    for path in (args.previous, args.current):
        image = cv2.imread(str(path), cv2.IMREAD_COLOR)
        if image is None:
            parser.error(f'Could not decode {path}')
        frames.append(image)
    samples = None
    if args.map:
        with np.load(args.map) as data:
            samples = data['samples']
    try:
        regions = [(name, tuple(map(int, box))) for name, *box in args.region]
        result = measure(*frames, samples=samples, regions=regions, max_gradient=args.max_gradient)
    except ValueError as exc:
        parser.error(str(exc))
    report = json.dumps(result, indent=2, allow_nan=False)
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(report+'\n')
    else:
        print(report)


if __name__ == '__main__':
    main()
