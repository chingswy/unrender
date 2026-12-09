"""Assemble the three approved looks, including the native lamp crop and sampling transition."""
import argparse
import json
from pathlib import Path
import struct
from tempfile import TemporaryDirectory
import zlib

import cv2
import numpy as np

from frames import link_frame
from post_styles import process


def chunks(png):
    offset = 8
    while offset < len(png):
        size = struct.unpack_from('>I', png, offset)[0]
        yield png[offset+4:offset+8], png[offset:offset+12+size]
        offset += 12+size


def write_pixels(source, path, pixels, key, metadata):
    """Preserve the source colour metadata and print AOV in a newly encoded beauty."""
    ok, encoded = cv2.imencode('.png', pixels)
    if not ok:
        raise OSError(f'Could not encode {path}')
    data = (chunk for kind, chunk in chunks(encoded.tobytes()) if kind == b'IDAT')
    label = b'tEXt' + key.encode() + b'\0' + json.dumps(metadata, separators=(',', ':')).encode()
    receipt = struct.pack('>I', len(label)-4) + label + struct.pack('>I', zlib.crc32(label))
    with path.open('wb') as out:
        out.write(b'\x89PNG\r\n\x1a\n')
        for kind, chunk in chunks(source.read_bytes()):
            if kind == b'IDAT':
                out.writelines(data)
            else:
                if kind == b'IEND':
                    out.write(receipt)
                out.write(chunk)


def lamp_frame(base, patch, rect):
    before = cv2.imread(str(base))
    crop = cv2.imread(str(patch))
    x0, y0, x1, y1 = rect
    if before is None or crop is None or crop.shape[:2] != (y1-y0, x1-x0):
        raise ValueError(f'Missing or mismatched crop {patch}')
    height, width = before.shape[:2]
    roi = before[y0:y1, x0:x1]
    if cv2.absdiff(roi, crop).mean() >= 8:
        raise ValueError(f'Crop is misregistered at {patch}')
    yy, xx = np.mgrid[y0:y1, x0:x1]
    alpha = np.ones(xx.shape, np.float32)
    for margin, distance in ((x0, xx-x0), (width-x1, x1-1-xx), (y0, yy-y0), (height-y1, y1-1-yy)):
        if margin > 0:
            alpha = np.minimum(alpha, np.maximum(0, distance / (24*width/1920)))
    alpha = (alpha*alpha*(3-2*alpha))[..., None]
    roi[:] = np.rint(roi*(1-alpha) + crop*alpha).astype(np.uint8)
    return before


def finish(base, refined, patches, out):
    if out.resolve() in (base.resolve(), refined.resolve()):
        raise ValueError('Use a separate output directory to preserve both input exposures')
    out.mkdir(parents=True, exist_ok=True)
    windows = json.loads((refined/'windows.json').read_text())
    for style, (first, last) in windows.items():
        target = out/'styles'/style
        for folder in ('rgb', 'post'):
            (target/folder).mkdir(parents=True, exist_ok=True)
        for frame in range(first, last+1):
            name = f'{frame:04d}.png'
            early = base/'styles'/style
            late = refined/'styles'/style
            if style != 'golden' or frame >= 273 or 236 <= frame < 270:
                take = late if style == 'golden' and frame >= 273 else early
                for folder in ('rgb', 'post'):
                    link_frame(take/folder/name, target/folder/name)
                continue
            if frame < 236:
                source = early/'rgb'/name
                meta = json.loads((patches/name).with_suffix('.json').read_text())
                pixels = lamp_frame(source, patches/name, meta['rect'])
                key = 'finale.LanternPatch'
            else:
                source = late/'rgb'/name
                weight = (frame-269)*.25
                pixels = cv2.addWeighted(cv2.imread(str(source)), weight,
                                         cv2.imread(str(early/'rgb'/name)), 1-weight, 0)
                meta = {'weight_32': weight, 'weight_12': 1-weight}
                key = 'finale.SamplingTransition'
            with TemporaryDirectory(dir=target) as tmp:
                raw, post = Path(tmp)/'raw.png', Path(tmp)/'post.png'
                write_pixels(source, raw, pixels, key, meta)
                process(style, raw, post)
                raw.replace(target/'rgb'/name)
                post.replace(target/'post'/name)
    for name in ('camera.json', 'windows.json', 'events.json'):
        link_frame(refined/name, out/name)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--base', required=True, type=Path, help='Original complete three-look shot with 12-sample Golden')
    parser.add_argument('--refined', required=True, type=Path, help='New 32-sample Golden shot, including unblended frames 270–272')
    parser.add_argument('--patches', required=True, type=Path, help='Directory of registered lamp crops and rectangles, frames 196–235')
    parser.add_argument('--out', required=True, type=Path, help='Destination shot directory')
    args = parser.parse_args()
    finish(args.base, args.refined, args.patches, args.out)


if __name__ == '__main__':
    main()
