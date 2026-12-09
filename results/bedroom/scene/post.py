"""Develop the registered phone exposure with the case's measured profile."""
import argparse
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scene.paths import SHARED_ROOT
sys.path.insert(1, str(SHARED_ROOT))
from unrender.camera.develop import develop_frames, develop_still, encode_video

if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('source', type=Path)
    p.add_argument('output', type=Path)
    p.add_argument('--profile', type=Path, default=Path(__file__).with_name('phone_profile.json'))
    p.add_argument('--crop', type=int, nargs=4)
    a = p.parse_args()
    if a.source.is_dir() and a.output.suffix.lower() == '.mp4':
        a.output.parent.mkdir(parents=True, exist_ok=True)
        with TemporaryDirectory(dir=a.output.parent) as tmp:
            count = develop_frames(sorted(a.source.glob('*.exr')), tmp, a.profile, short_edge=None)
            encode_video(Path(tmp)/'%04d.png', a.output, fps=24, frames=count)
    elif a.source.is_dir():
        develop_frames(sorted(a.source.glob('*.exr')), a.output, a.profile, short_edge=None)
    else:
        develop_still(a.source, a.output, a.profile, crop=a.crop, short_edge=None)
