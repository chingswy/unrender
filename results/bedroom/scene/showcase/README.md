# Bedroom showcase

This folder holds code only. Every render, staged frame, generated track and the score are written under `build/bedroom-showcase/` (override with `SHOWCASE_BUILD`). The font and cursors are fetched at staging time, never stored here.

The film uses the seven shot sets below. With released footage available, start at the film staging step.

## Rebuild the Blender sources

The original camera is P0. All shot indices are zero-based and inclusive. The sequence runs at 30 fps and 1920 × 1080. Use Blender 5.1.2, the host Python from the repository environment, ImageMagick for the clay handoff, and `rsvg-convert` or Chromium for the printed SVG.

| Set | Source frames | Production settings |
|---|---:|---|
| Assemble | 0–99 | Fixed P0, 64 Cycles samples, RGB + IDs, 100-frame cloth bake. The seven-frame cast-light filter runs when the sequence is complete. |
| Structure | 0–399 | EEVEE at 16 samples, RGB + IDs. The last 20 intervals dissolve into the Build clay plate. |
| Materials | 6 stills | Clay, base, light, gloss, dirt and photo, at 24 samples. Their original indices are 7–12. |
| Select | 0–74 | Cycles at 16 samples, chair and rack drags, boxes and grip points. |
| Add Lamp | 0–99 | Cycles at 16 samples. The reveal runs from frame 14 to 84. |
| Relight | 0–169 | Cycles ramps from 16 to 128 samples on frames 55–66, with fixed seed, guided OIDN and the phone developer. |
| Finale | 0–385 | Watercolour 0–109 and Painted 95–210 use 16 EEVEE samples. Golden 196–385 includes the lamp patch, sampling transition, cover turn and 52-frame hold. The overlaps require 416 styled exposures. |

Run the following in one shell from the repository root. Set `SHOWCASE_INPUT_ROOT` to the released footage collection if it lives elsewhere. Its default is `build/bedroom-showcase/inputs`. The collection supplies the production cloth in `v3/assemble/cache/production/` and the approved base finale in `v2/shots/finale/`. The commands write a separate set under `build/`. The GPU wrapper shares `build/gpu.lock` across commands in this checkout. To share a device between checkouts, set `UNRENDER_GPU_LOCK` to the same existing lock file in each environment.

```sh
set -e
set -a
. ./env
set +a
SHOW=results/bedroom/scene/showcase
export SHOWCASE_INPUT_ROOT="${SHOWCASE_INPUT_ROOT:-$PWD/build/bedroom-showcase/inputs}"
R="$SHOW/render"
DEST="$PWD/build/bedroom-showcase"
S="$DEST/shots"
mkdir -p "$S"
shot() {
    entry=$1
    shift
    python3 scripts/gpu_lock.py -- "$BLENDER" -b --python-exit-code 1 -P "$R/$entry.py" -- "$@"
}

# Build supplies the last Structure frame.
shot shots build --out "$S/build" --frames 7:12 --res 1920 --samples 24
shot structure --out "$S/structure" --clay-reference "$S/build/clay.png" --res 1920 --samples 16 --ids

# Reuse the published cloth. To bake from the sewn patterns, run the next two commented lines.
CACHE="$SHOWCASE_INPUT_ROOT/v3/assemble/cache/production/cloth.npz"
# CACHE="$DEST/cache/cloth.npz"
# shot assemble --out "$S/assemble" --cache "$CACHE" --bake-only
shot assemble --out "$S/assemble" --cache "$CACHE" --res 1920 --samples 64 --ids
shot shots select --out "$S/select" --res 1920 --samples 16 --ids
shot shots addlamp --out "$S/addlamp" --res 1920 --samples 16 --ids
shot shots relight --out "$S/relight" --res 1920 --ids

# The release reused the approved Watercolour, Painted and low-sample Golden takes.
BASE="$SHOWCASE_INPUT_ROOT/v2/shots/finale"
REFINED="$DEST/refined"
shot finale --style golden --out "$REFINED" --res 1920 --frames 270:385
shot finale --style golden --out "$REFINED" --res 1920 --frames 196:235 --lantern-crop
"$PYTHON" "$R/finish_finale.py" --base "$BASE" --refined "$REFINED" \
    --patches "$REFINED/lantern" --out "$S/finale"
for name in build structure assemble select addlamp relight finale; do touch "$S/$name/DONE"; done
```

For independent renders of the two inherited looks, run `shot finale --style watercolour --out "$DEST/looks" --res 1920` and `shot finale --style painted --out "$DEST/looks" --res 1920`. The final assembly reads the 12-sample room behind the 64-sample lamp crop and blends the 12- and 32-sample exposures at 25%, 50% and 75% on frames 270–272. It retains the ink coverage embedded in the raw PNGs.

After a fresh shot rebuild, use `"$PYTHON" "$SHOW/film/prepare.py" --input-root "$DEST"` for the film staging step. For an edit-only rebuild, stage from `SHOWCASE_INPUT_ROOT` directly. The original Structure frame work took 33 minutes for 400 beauty/mask pairs. The original finale medians were 2.30 s per Watercolour frame, 2.22 s per Painted frame and 24.76 s per 12-sample Golden frame. GPU queue waits and machine load add to elapsed time.

## Film

[Rebuild the 42.40-second showcase film](film/README.md) from the released footage, including the shot list, score synthesis, shared GPU export and delivery checks.
