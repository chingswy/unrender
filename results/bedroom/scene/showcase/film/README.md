# Bedroom showcase film

`UnrenderShowcaseV3` is the 1,272-frame, 1920 × 1080 master at 30 fps. This project starts from seven released picture sets. The scene code that produces the sets is in [render](../render/).

## Rebuild

Run these commands from the repository root. Set `SHOWCASE_INPUT_ROOT` to the absolute path of the footage collection. On this checkout that collection is the directory containing the published `v2` and `v3` shot sets. The default is `build/bedroom-showcase/inputs/`. All generated files go to `build/bedroom-showcase/` at the repository root, or to `SHOWCASE_BUILD`: `data/` holds the generated tracks and cue sheet, and `public/` is the Remotion public directory with the staged frames, score, photo, font and cursors. Put the input root and the build directory on the same filesystem so staging can hardlink the frames. This folder keeps only code and the two approved editorial inputs in `data/`.

The font and cursors are not stored in the repository. `prepare.py` looks for Inter 4.1 (`InterVariable.woff2`, checked by SHA-256) in `UNRENDER_FONT_DIR`, the user and system font folders and `~/.cache/unrender/`. If none is found, it downloads the official Inter 4.1 release once into the cache. The open and closed hand cursors are rasterized from the macOS system cursor PDFs into the same cache. Set `UNRENDER_CACHE` to move the cache.

```sh
export SHOWCASE_INPUT_ROOT=/absolute/path/to/released-footage
cd results/bedroom/scene/showcase/film
npm ci
python3 prepare.py
python3 audio/build.py
npx tsc --noEmit
OUT="${SHOWCASE_BUILD:-$OLDPWD/build/bedroom-showcase}"
python3 render.py "$OUT/master.mp4"
python3 render.py --stills "$OUT/review/stills"
python3 qa.py "$OUT/master.mp4" --out "$OUT/review/qa" --stills "$OUT/review/stills"
```

The verified toolchain used Python 3.12.9, the repository's pinned NumPy, SciPy, Pillow and OpenCV, PyAV 19.0.2 and Matplotlib 3.9.0 for QA, Node 20.20.0, npm 10.8.2, and FFmpeg/ffprobe 7.1.1 with libx264, AAC and zscale. The lockfile pins Remotion 4.0.548. Remotion uses its bundled Chrome Headless Shell. Install from this directory so npm resolves the public UI package from the same checkout.

`render.py` takes the GPU lock for both the moving picture and the hold, as well as for still exports. Its default runner is `scripts/gpu_lock.py`. Set `UNRENDER_GPU_LOCK` to the shared lock file when running from another checkout. A deployment using the original Python wrapper can pass its path through `--gpu-runner` or `SHOWCASE_GPU_RUNNER`. Three Remotion workers share a single lock acquisition.

To compare a rebuild with a delivered MP4, append `--reference /path/to/published.mp4 --reference-wav /path/to/pre-encode.wav` to the QA command. The results include one row per decoded frame, integrated loudness and true peak, a loudness curve in PNG and CSV, a labelled contact sheet, and separate comparisons for display RGB, native BT.709 samples and stereo PCM.

## Released inputs and edit

`prepare.py` accepts either one `shots/{build,structure,addlamp,assemble,select,relight,finale}/` directory tree or the published layout below. Each shot folder contains its `DONE` marker. For an alternative copy of the original photograph, pass `--photo PATH`. The default source is the full-resolution photograph in the repository's `examples/` directory.

| Master frames, inclusive | Edit frames | Picture inputs in the published collection |
|---|---:|---|
| 0–154 | 155 | `v3/shots/assemble` has 100 exposures. The shutter lands at f98, followed by the registered photo and prompt. |
| 155–379 | 225 | `v2/shots/structure` has 400 native exposures. The edit uses 221 distinct exposures, with camera matrices, reveal events, anchors and ID masks. |
| 380–491 | 112 | `shots/build` supplies six material passes. |
| 492–604 | 113 | `v3/shots/select` supplies 75 native poses, projected boxes, grip points and grab/release events. |
| 605–688 | 84 | `v2/shots/addlamp` supplies 51 selected exposures from 100 and the lamp's projected box. |
| 689–885 | 197 | `v3/shots/relight` supplies 170 RGB exposures, matching ID masks and lamp anchors. |
| 886–1271 | 386 | `v3/shots/finale` supplies three finished style sequences, overlap windows and the printed-page hold. |

The clock generator maps beats to integer frames at 128 BPM and retimes the shot events. `data/labels.json` stores the approved collision-free desk label layout. `data/rack-grip.json` stores the approved, ray-tested lower rack grip. Preparation generates `clock.json`, `cut.json`, `conform.json` and `assembly-events.json` in the build `data/`, links the source pictures, cursors and font into the build `public/`, crops the source photo and draws the 15 switch outlines. A preparation run here took 4.3 s.

`audio/build.py` synthesizes the instruments and effects at 48 kHz. It masters the 128 BPM bed to 24-bit PCM against a trial AAC encode, scores the opening from assembly events, and crossfades into the bed on master frames 104–113. It writes the float stereo `public/score.wav` and 114 inclusive frame ranges to `data/sfx.json` in the build directory. The verified synthesis took 6.9 s.

The master export uses CRF 14 H.264 for f0–1219 and 52 identical intra-coded frames at QP 14 for f1220–1271. The mux applies the approved +0.10 dB gain and encodes 256 kb/s AAC. The delivery target is −14 LUFS integrated and at most −1 dBTP. The verified full export took about 59 s after a 29 s GPU queue wait on this machine.
