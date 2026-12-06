"""Develop a bridge exposure or an ordered drive using the shared phone pipeline."""
import argparse
from pathlib import Path
import sys

SCENE = Path(__file__).resolve().parent
sys.path.insert(0, str(next(root for root in SCENE.parents if (root/'unrender').is_dir())))

from unrender.camera.develop import develop_frames, develop_still, encode_video

PROFILE = SCENE / 'data/phone-response.json'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source', type=Path)
    parser.add_argument('out', type=Path)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--frame', type=int, default=0)
    mode.add_argument('--frames', type=int)
    mode.add_argument('--encode-frames', type=int, metavar='COUNT',
                      help='encode an existing sequence of six-digit developed PNGs')
    parser.add_argument('--crop', type=int, nargs=4, metavar=('LEFT','TOP','RIGHT','BOTTOM'))
    parser.add_argument('--fps', type=float, default=24)
    parser.add_argument('--crf', type=int, default=12, metavar='0-51',
                        help='H.264 constant rate factor for video output (default: 12)')
    args = parser.parse_args()
    if not 0 <= args.crf <= 51:
        parser.error('--crf must be in the range 0-51')
    if args.encode_frames is not None:
        if args.crop:
            parser.error('--crop requires a single exposure')
        encode_video(args.source/'%06d.png', args.out, fps=args.fps, frames=args.encode_frames,
                     crf=args.crf, pixel_format='yuv444p')
    elif args.frames is None:
        develop_still(args.source, args.out, PROFILE, frame=args.frame, short_edge=None, crop=args.crop)
    else:
        if args.crop:
            parser.error('--crop requires a single exposure')
        paths = [args.source / f'{n:04d}.exr' for n in range(args.frames)]
        count = develop_frames(paths, args.source, PROFILE, short_edge=None)
        encode_video(args.source/'%04d.png', args.out, fps=args.fps, frames=count,
                     crf=args.crf, pixel_format='yuv444p')


if __name__ == '__main__':
    main()
