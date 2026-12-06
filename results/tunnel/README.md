# Tunnel

A road tunnel viewed through a moving car’s windshield. The 1333 × 1000 still uses the registered phone at 1.192 m above the road and 112 Cycles samples. The three-second drive covers 24.42 m in 72 exposures at 1008 × 756, 24 fps, with a 1/28 s shutter. Four orthographic cameras show the box truck from the front, rear, left and right.

## Rebuild

Run these blocks in the same POSIX shell from the repository root. Set `BLENDER` to the Blender 5.1 executable and `PYTHON` to a Python 3.12 interpreter with the pinned packages in the root requirements file. Put FFmpeg and FFprobe on PATH. Fresh renders go under `build/tunnel/`. Renders are not in the repository.

```sh
export BLENDER PYTHON
CASE=results/tunnel
OUT="$PWD/build/tunnel"
mkdir -p "$OUT"
build_tunnel() { "$BLENDER" -b --python-exit-code 1 -P "$CASE/scene/build.py" -- "$@"; }

build_tunnel --camera photo --upto camera --samples 112 --out "$OUT/photo.png"
build_tunnel --shot drive --out "$OUT/drive/drive.mp4"
"$PYTHON" scripts/video/video_check.py "$OUT/drive/drive.mp4" --expect "$CASE/scene/checks/drive-video.json" --out "$OUT/drive/video.json"
```

The drive uses the Cycles light sampler with the Light Tree disabled. This keeps the moving headlights and receiver-linked fill lights from introducing brightness jumps on the upper wall. Each camera exposure uses up to 128 samples, a 0.005 adaptive noise threshold, a 1.5 px reconstruction filter and a fixed Cycles seed. Open Image Denoise uses colour, albedo and normals. The phone grain pattern stays fixed in sensor coordinates.

At each shutter exposure, Cycles first samples the light scattered toward the camera by the windshield deposits on a 32 × 24 grid at 4,096 samples per cell. A linear RGB field across the pane carries that lighting into the windshield shader, where the original dust mask controls local coverage. A 96 px margin around the frame captures lens scatter from fixtures just outside the picture before development crops to delivery size.

The photo and single-drive-frame commands also save the linear colour and depth exposures. The full drive develops each colour/depth pair in temporary storage and writes the MP4 and shot manifest. The six construction previews are 1008 × 756. The main photo is also the final developed stage. The following block also produces elevations, visible truck mask, RGB/normal/wire orbit and clearance measurements.

```sh
for stage in wire clay base light gloss dirt; do
  build_tunnel --camera photo --upto "$stage" --scale 25 --samples 64 --out "$OUT/stages/$stage.png"
done
"$BLENDER" -b --python-exit-code 1 -P scripts/blender/render_views.py -- "$CASE" --names truck_front truck_rear truck_left truck_right --samples 64 --out "$OUT/truck"
"$BLENDER" -b --python-exit-code 1 -P scripts/blender/render_pass.py -- "$CASE" mask --camera truck_front --collection truck --out "$OUT/truck/mask.png"
"$BLENDER" -b --python-exit-code 1 -P scripts/blender/turntable.py -- "$CASE" --camera truck_front --collection truck --engine cycles --samples 16 --frames 72 --fps 24 --res 1000 --out "$OUT/truck/orbit.mp4"
build_tunnel --drive-frame 71 --out "$OUT/last/render.png"
"$BLENDER" -b --python-exit-code 1 -P "$CASE/scene/checks/drive.py" -- --out "$OUT/drive/clearance.json"
```

## Surface textures

The tunnel walls use slightly bowed enamel sheets. Their seams follow the panel geometry, and their clearcoat reflects the overhead signals. On the road, rough aggregate and smoother bitumen share a surface. Wheel traffic polishes two tracks per lane, and a mineral-filled transverse repair crosses the foreground. The curb uses cast concrete with a noise-modulated splash line. The ceiling uses a dark sprayed mineral finish. The LED strips, arrow lenses, recessed curb lamps and vehicle headlights illuminate these materials in Cycles.

Each truck JPEG stores sRGB paint colour. The PNGs store linear masks in the local coordinates of the windshield or lens. To inspect a texture, open its file below. The included assets use the [repository licence](../../LICENSE).

| File | What it shows | Source | Material or reader |
|---|---|---|---|
| [cargo-left-blue.jpg](assets/cargo-left-blue.jpg) | Worn blue upper paint on the left side | Generated truck left elevation, local paint variation | Cargo sides blue |
| [cargo-left-brown.jpg](assets/cargo-left-brown.jpg) | Rust-brown lower paint on the left side | Generated truck left elevation, local paint variation | Cargo sides brown |
| [cargo-right-blue.jpg](assets/cargo-right-blue.jpg) | Worn blue upper paint on the right side | Generated truck right elevation, local paint variation | Cargo sides blue |
| [cargo-right-brown.jpg](assets/cargo-right-brown.jpg) | Rust-brown lower paint on the right side | Generated truck right elevation, local paint variation | Cargo sides brown |
| [rear-blue.jpg](assets/rear-blue.jpg) | Blue rear-door paint | Author’s photograph, crop inside the door grooves | Rear doors blue |
| [rear-brown.jpg](assets/rear-brown.jpg) | Brown rear-door paint | Author’s photograph, crop inside the door grooves | Rear doors brown |
| [arrow-lens-perimeter.png](assets/arrow-lens-perimeter.png) | Arrow-shaped opal aperture and its feathered rim | Outline and radial rim brightness measured on the three sign lenses | Green arrow / opal perimeter |
| [windshield-dust.png](assets/windshield-dust.png) | Dried droplets and dust in the wiper sweep | Procedural rings, specks and curved wipe on the glass | Windshield glazing and the phone’s light-scatter calculation |

The [scene data](scene/data) contains the surveyed panel fittings, curb profile, stripe edges, LED endpoints, arrow outlines, shutter timing and phone response. The [material definitions](scene/materials.py) use metres for surface detail. The [lighting rig](scene/lights.py) exposes both ceiling circuits to the repository’s light-basis renderer.

## Measured render times

Elapsed time on an Apple M1 Pro with Blender 5.1.2. The published drive took about 65 minutes across the two render passes on a shared Metal GPU. The 72-exposure timing runs through the last linear exposure and includes development of the preceding frames. Final development and H.264 encoding follow. The other scene outputs were timed during the clean replay.

| Output | Time |
|---|---:|
| 1333 × 1000 photograph camera | 2 min 39 s |
| Windshield scatter for all 72 exposures | 1 min 15 s |
| 72 full-resolution drive exposures | 64 min 05 s |
| Decode and check the published drive | 0.55 s |
| Six construction stages | 6 min 13 s |
| Four truck elevations | 1 min 00 s |
| Truck mask | 7.3 s |
| Truck orbit | 21 min 44 s |
| Single drive exposure including its scatter pass (frame 20, `--drive-frame 19`) | 1 min 54 s |
| Path clearance | 2.2 s |
