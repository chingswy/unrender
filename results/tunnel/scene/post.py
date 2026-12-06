"""Develop a tunnel exposure or the numbered exposures of a drive."""
import argparse
import sys
from pathlib import Path

SCENE = Path(__file__).resolve().parent
sys.path.insert(0, str(next(p for p in SCENE.parents if (p/'unrender').is_dir())))

from unrender.camera.develop import develop_still, encode_video

PROFILE = SCENE/'data/phone-response.json'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source', type=Path)
    parser.add_argument('out', type=Path)
    parser.add_argument('--depth', type=Path)
    parser.add_argument('--frame', type=int, default=0)
    parser.add_argument('--frames', type=int, help='Develop a drive directory and encode its MP4')
    parser.add_argument('--encode-only', type=int, help='Encode this many developed drive frames')
    parser.add_argument('--guard', type=int, default=0, help='Cropped optical guard band in rendered pixels')
    parser.add_argument('--fps', type=int, default=24)
    args = parser.parse_args()
    if args.encode_only is not None:
        return encode_video(args.source/'%04d.png',args.out,fps=args.fps,frames=args.encode_only,start=1,crf=16)
    if args.guard:
        from shots.optics import develop_guard
        return develop_guard(args.source,args.out,args.depth,PROFILE,args.guard)
    if args.frames is None:
        develop_still(args.source, args.out, PROFILE, frame=args.frame, depth=args.depth, short_edge=None)
    else:
        for index in range(args.frames):
            stem = f'{index+1:04d}'
            exposure = args.source/stem
            # Keep the calibrated grain pattern registered to the sensor throughout the shot.
            develop_still(exposure/'linear.exr', args.source/(stem+'.png'), PROFILE, frame=0,
                          depth=exposure/'depth.exr', short_edge=None)
        encode_video(args.source/'%04d.png', args.out, fps=args.fps, frames=args.frames, start=1, crf=16)


if __name__ == '__main__':
    main()
