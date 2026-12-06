#!/usr/bin/env python3
"""Rebuild the photo and construction clay, then compare decoded 8-bit RGB levels."""
import argparse
import json
import os
from pathlib import Path
from shutil import copyfile
import subprocess
import sys
from tempfile import TemporaryDirectory

import numpy as np
from PIL import Image


ROOT = Path(__file__).resolve().parents[1]
SETTINGS = {'tunnel': (34, 112, 112)}


def create_reference_if_missing(reference, candidate):
    if reference.exists():
        return False
    reference.parent.mkdir(parents=True, exist_ok=True)
    # Publish only a complete copy, even when two checks bootstrap the same pass.
    with TemporaryDirectory(dir=reference.parent) as scratch:
        staged = Path(scratch) / reference.name
        copyfile(candidate, staged)
        try:
            reference.hardlink_to(staged)
        except FileExistsError:
            return False
    print(f'Created local reference {reference}. The next run will compare it.', flush=True)
    return True


def compare(reference, candidate):
    with Image.open(reference) as ref, Image.open(candidate) as image:
        if ref.mode != 'RGB' or image.mode != 'RGB' or image.size != ref.size:
            raise ValueError(f'Expected {ref.size} RGB, got {image.size} {image.mode}')
        diff = np.abs(np.asarray(ref, dtype=np.int16) - np.asarray(image))
    return int(diff.max()), float(diff.mean())


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('example', nargs='?', default='tunnel', help='released example (default: tunnel)')
    p.add_argument('--blender', default=os.environ.get('BLENDER', 'blender'))
    p.add_argument('--out', type=Path, help='keep newly rendered stills and EXRs in this directory')
    args = p.parse_args()
    if args.example == 'bedroom':
        print('SKIP: bedroom is excluded from the release checks')
        return 0
    if args.example not in SETTINGS:
        p.error(f'Unknown example: {args.example}. Available: {", ".join(SETTINGS)}')
    references = ROOT / 'tests' / 'example_renders' / args.example
    limits = json.loads((references / 'limits.json').read_text())
    builder = ROOT / 'results' / args.example / 'scene' / 'build.py'
    scale, photo, clay = SETTINGS[args.example]
    passed = True
    with TemporaryDirectory() as scratch:
        dest = (args.out or Path(scratch)).resolve()
        for name, layer, samples in [('photo', 'camera', photo), ('clay', 'clay', clay)]:
            out = dest / name / (name + '.png')
            if references in out.parents:
                p.error('Choose an output directory outside the reference renders')
            out.parent.mkdir(parents=True, exist_ok=True)
            cmd = [args.blender, '-b', '--python-exit-code', '1', '-P', str(builder), '--',
                   '--camera', 'photo', '--upto', layer, '--scale', str(scale), '--samples',
                   str(samples), '--out', str(out)]
            subprocess.run(cmd, check=True, env={**os.environ, 'PYTHON': sys.executable})
            reference = references / out.name
            if create_reference_if_missing(reference, out):
                continue
            peak, mean = compare(reference, out)
            limit = limits[name]
            ok = peak <= limit['max'] and mean <= limit['mean']
            print(f'{args.example}/{name}: max {peak} / {limit["max"]}, '
                  f'mean {mean:.10f} / {limit["mean"]:.10f}  {"PASS" if ok else "FAIL"}', flush=True)
            passed &= ok
    return 0 if passed else 1


if __name__ == '__main__':
    sys.exit(main())
