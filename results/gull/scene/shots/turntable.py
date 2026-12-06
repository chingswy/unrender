"""Render the gull or installed railing bay using the repository's EEVEE turntable."""
import argparse
import os
from pathlib import Path
import subprocess
import sys
import tempfile

CASE = Path(__file__).resolve().parents[2]
LIB = next(p for p in (CASE, *CASE.parents) if (p/'unrender').is_dir())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('subject', choices=('gull', 'railing'))
    parser.add_argument('--out', required=True, type=Path)
    parser.add_argument('--frames', type=int, default=72)
    parser.add_argument('--res', type=int, default=1000)
    args = parser.parse_args()
    out = args.out.resolve()
    out.parent.mkdir(parents=True, exist_ok=True)
    collections = ['Gull'] if args.subject == 'gull' else ['Post', 'Rail bay']
    env = {**os.environ, 'UNRENDER_ENTITIES': args.subject}
    with tempfile.TemporaryDirectory(dir=out.parent) as work:
        folder = Path(work)
        panels = []
        for kind in ('rgb', 'normal', 'wire'):
            # The wire material shows actual cage edges. Render it through the
            # RGB pass so the EEVEE depth buffer handles feather occlusion.
            render_pass = 'rgb' if kind == 'wire' else kind
            pass_folder = folder/kind
            panels.append(pass_folder/render_pass)
            subprocess.run([
                os.environ['BLENDER'], '-b', '--python-exit-code', '1', '-P',
                str(LIB/'scripts/blender/turntable.py'), '--', str(CASE), '--collection', *collections,
                '--camera', 'gull_front' if args.subject == 'gull' else 'rail_front',
                '--engine', 'eevee', '--passes', render_pass, '--upto', 'camera',
                '--elevation', '12', '--lens', '70', '--samples', '12', '--fps', '24',
                '--res', str(args.res), '--frames', str(args.frames), '--out', str(pass_folder),
            ], env={**env, 'GULL_STUDIO_PASS': kind}, check=True)
        sys.path[:0] = [str(CASE), str(LIB)]
        from scene.post import studio_image
        for i in range(args.frames):
            base = panels[0]/f'{i:04d}'
            studio_image(base.with_suffix('.exr'), base.with_suffix('.png'),
                         .68053962 if args.subject == 'gull' else .02027, i)
        cmd = ['ffmpeg', '-y', '-loglevel', 'error']
        for panel in panels:
            cmd.extend(['-framerate', '24', '-i', str(panel/'%04d.png')])
        # Composite each straight-alpha panel on the same matte. Do the RGB to
        # 709 conversion once, after the full-resolution strip has been joined.
        cmd.extend(['-f', 'lavfi', '-i', f'color=c=0xd0d0d0:s={args.res}x{args.res}:r=24,format=rgb24'])
        chain = '[3:v]split=3[a][b][c];' + ';'.join(
            f'[{bg}][{i}:v]overlay=format=rgb:shortest=1[p{i}]' for i,bg in enumerate('abc'))
        chain += ';[p0][p1][p2]hstack=inputs=3,scale=out_color_matrix=bt709:out_range=tv,format=yuv420p'
        chain += ',setparams=range=limited:colorspace=bt709:color_primaries=bt709:color_trc=iec61966-2-1'
        pending = folder/'strip.mp4'
        subprocess.run([*cmd, '-filter_complex', chain, '-frames:v', str(args.frames),
                        '-c:v', 'libx264', '-crf', '20', '-color_range', 'tv',
                        '-color_primaries', 'bt709', '-colorspace', 'bt709',
                        '-color_trc', 'iec61966-2-1', '-movflags', '+faststart', str(pending)], check=True)
        pending.replace(out)


if __name__ == '__main__':
    main()
