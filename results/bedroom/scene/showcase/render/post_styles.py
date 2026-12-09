"""Finish the bedroom looks in display space. Golden hour starts with a Cycles beauty.

    python post_styles.py STYLE INPUT.png OUTPUT.png
    python post_styles.py STYLE INPUT_DIR OUTPUT_DIR
"""
import argparse
from pathlib import Path

import cv2
import numpy as np

import project_paths  # register the public package for host Python
from unrender.look.paint import GRADES, grade


def _print_layer(path):
    """Read the optional private PNG chunk without decoding or copying the beauty twice."""
    import struct
    with open(path,'rb') as f:
        if f.read(8) != b'\x89PNG\r\n\x1a\n':
            return None
        while header := f.read(8):
            length, kind = struct.unpack('>I4s',header)
            if kind == b'prNT':
                data = np.frombuffer(f.read(length),np.uint8)
                return cv2.imdecode(data,cv2.IMREAD_UNCHANGED)
            if kind == b'IEND':
                return None
            f.seek(length+4,1)


def process(style, src, dst):
    bgr = cv2.imread(str(src), cv2.IMREAD_COLOR)
    if bgr is None:
        raise ValueError(f'Could not read {src}')
    img = bgr[..., ::-1].astype(np.float32)/255
    out = grade(style, img)
    ink = _print_layer(src)
    if ink is not None:
        # The auxiliary render contains the antialiased, original sRGB ink over its
        # own paper. Composite it after the lens and pigment operations at native size.
        coverage = ink[...,3:4].astype(np.float32)/255
        rgb = ink[...,2::-1].astype(np.float32)/255
        out += (rgb-out)*coverage
    Path(dst).parent.mkdir(parents=True, exist_ok=True)
    pixels = (np.clip(out[..., ::-1], 0, 1)*255 + .5).astype(np.uint8)
    if not cv2.imwrite(str(dst), pixels):
        raise OSError(f'Could not write {dst}')


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('style', choices=sorted(GRADES))
    p.add_argument('src', type=Path)
    p.add_argument('dst', type=Path)
    a = p.parse_args()
    if a.src.is_dir():
        for f in sorted(a.src.glob('*.png')):
            process(a.style, f, a.dst/f.name)
    else:
        process(a.style, a.src, a.dst)


if __name__ == '__main__':
    main()
