"""Develop a lakeshore exposure or encode an ordered set of developed frames."""
import argparse
from pathlib import Path
import sys

SCENE = Path(__file__).resolve().parent
sys.path.insert(0, str(next(root for root in SCENE.parents if (root / 'unrender').is_dir())))

from PIL import Image
from tempfile import TemporaryDirectory
from unrender.camera.develop import develop, develop_still, encode_video, load_profile
import cv2
import numpy as np

PROFILE = SCENE / 'data/phone-response.json'


def studio_image(source, out, ev, frame=0):
    raw = cv2.imread(str(source), cv2.IMREAD_UNCHANGED)
    if raw is None or raw.shape[2] != 4:
        raise ValueError(f'Expected linear RGBA at {source}')
    alpha = raw[..., 3:4].clip(0, 1)
    # Blender saves associated linear colour. Develop the unassociated
    # surface radiance, retaining geometric coverage as alpha for the studio.
    rgb = np.divide(raw[..., 2::-1], alpha, out=np.full_like(raw[..., :3], .6), where=alpha > 1e-6)
    rgb *= 2**ev
    image = Image.fromarray(develop(rgb, load_profile(PROFILE), frame=frame))
    image.putalpha(Image.fromarray(np.uint8(np.rint(alpha[..., 0]*255))))
    image.save(out)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source', type=Path)
    parser.add_argument('out', type=Path)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--frame', type=int, default=0, help='Zero-based exposure index for sensor noise')
    mode.add_argument('--encode-frames', type=int, metavar='COUNT')
    parser.add_argument('--fps', type=float, default=12)
    parser.add_argument('--studio-ev', type=float)
    args = parser.parse_args()
    if args.studio_ev is not None:
        studio_image(args.source, args.out, args.studio_ev, args.frame)
        return
    if args.encode_frames is None:
        if args.out.suffix.lower() == '.jpg':
            with TemporaryDirectory(dir=args.out.parent) as work:
                png = Path(work) / 'developed.png'
                develop_still(args.source, png, PROFILE, frame=args.frame, short_edge=None)
                with Image.open(png) as image:
                    image.save(args.out, quality=90, icc_profile=image.info['icc_profile'])
        else:
            develop_still(args.source, args.out, PROFILE, frame=args.frame, short_edge=None)
    else:
        encode_video(args.source / '%06d.png', args.out, fps=args.fps,
                     frames=args.encode_frames, crf=20, pixel_format='yuv420p')


if __name__ == '__main__':
    main()
