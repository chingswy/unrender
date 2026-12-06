# Suspension bridge

A forward-facing phone looks through a windshield along a three-lane carriageway. At 14 m/s the camera passes the road markings 谨 and 慎, closes on a sedan and draws alongside a cab-over truck. The modeled main span is 896 m. The two cuts share the same opening six seconds. The longer cut covers 280 m in 20 seconds, with 279.42 m between its first and last exposure centres. The cars have blank plates.

Renders are not in the repository. The commands below write the phone still, the construction layers, the two drives, the tower-top orbit and the vehicle turntables under `build/bridge/`.

The public renders total 24.26 MB. The 20-second drive is 10.70 MB, the six-second drive is 3.83 MB, and the six construction JPEGs together are 1.13 MB. Sizes use decimal MB.

## Rebuild

Run these blocks in one POSIX shell from the repository root. Set `BLENDER` to Blender 5.1.2 and `PYTHON` to a Python 3.12 interpreter with the packages in the root requirements file. Put FFmpeg and FFprobe on PATH.

```sh
export BLENDER PYTHON
CASE=results/bridge
OUT="$PWD/build/bridge"
mkdir -p "$OUT"
bridge() { "$BLENDER" -b --python-exit-code 1 -P "$CASE/scene/build.py" -- --camera photo "$@"; }
bridge --upto camera --samples 32 --out "$OUT/photo.png"
```

The still and both drives use a 1333 × 1000 raster and scene-linear Cycles exposures. The calibrated phone response includes the aperture, windshield reflections, tone curve, sharpening and indexed sensor noise. The still shutter is 1/9091 s. The driving shutter is 1/1000 s at 24 fps. Each batch below writes one second of numbered, developed frames. Both public drives encode these PNGs at H.264 CRF 20 in 4:4:4 with sRGB transfer, BT.709 primaries and matrix, and limited range.

```sh
drive_frames() {
  shot=$1
  first=$2
  while [ "$first" -lt "$3" ]; do
    bridge --upto camera --samples 32 --shot "$shot" \
      --shot-frames "$first" "$((first + 23))" --out "$OUT/frames" || return 1
    first=$((first + 24))
  done
}
drive_frames drive 0 144
"$PYTHON" "$CASE/scene/post.py" "$OUT/frames" "$OUT/drive-6s.mp4" --encode-frames 144 --crf 20
drive_frames drive-long 144 480
"$PYTHON" "$CASE/scene/post.py" "$OUT/frames" "$OUT/drive-20s.mp4" --encode-frames 480 --crf 20
```

The vehicle turntables show colour, camera-space normals and the authored wire cage, each in a 1000 × 1000 panel. The tower camera makes one circuit around the far tower’s right cable bearing.

```sh
for vehicle in Sedan SUV Truck; do
  "$BLENDER" -b --python-exit-code 1 -P scripts/blender/turntable.py -- "$CASE" \
    --collection "$vehicle" --upto dirt --engine eevee --samples 8 \
    --frames 72 --fps 24 --elevation 14 --res 1000 --passes rgb,normal,wire \
    --out "$OUT/$vehicle.mp4"
done
bridge --upto dirt --shot summit --samples 16 --out "$OUT/tower-top.mp4"
```

Six photo-camera layers show the construction, from wireframe through wear. The views command below generates all 36 elevations in `build/bridge/elevations` with four orthographic cameras per subject. The clearance check measures the animated cameras against evaluated surfaces and bounds motion between frame centres.

```sh
for layer in wire clay base light gloss dirt; do
  bridge --upto "$layer" --samples 16 --out "$OUT/layers/$layer.png"
done
"$PYTHON" - "$OUT/layers" <<'PY'
from pathlib import Path
import sys
from PIL import Image

layers = Path(sys.argv[1])
for name in ("wire", "clay", "base", "light", "gloss", "dirt"):
    with Image.open(layers / f"{name}.png") as source:
        source.convert("RGB").save(layers / f"{name}.jpg", quality=90)
PY
"$BLENDER" -b --python-exit-code 1 -P scripts/blender/render_views.py -- "$CASE" \
  --upto dirt --samples 16 --views "$CASE/scene/data/elevations.json" --out "$OUT/elevations"
"$BLENDER" -b --python-exit-code 1 -P "$CASE/scene/checks/paths.py" -- "$OUT/paths.json"
for clip in drive-6s drive-20s Sedan SUV Truck tower-top; do
  "$PYTHON" scripts/video/video_check.py "$OUT/$clip.mp4" --out "$OUT/$clip-check.json"
done
```

## Texture sources

The road and bridge surfaces use local swatches from the author's photograph. Each road character has a traced outline and its own paint-coverage mask. The registered cloud field and distant bank have independent coordinates. Beyond the field, a CC0 sky panorama covers the upper hemisphere. Its fitted linear gain is 1.62334. The shader supplies the ground colour, and the sun and diffuse fill retain their calibrated strengths. The three sky files total 387,640 bytes. The photograph-derived artwork and masks use the repository's MIT licence. [Repository licence](../../LICENSE) · [Poly Haven asset and authors](https://polyhaven.com/a/kloofendal_48d_partly_cloudy_puresky) · [Poly Haven licence](https://polyhaven.com/license)

| File | Pixels | Source and content | Licence | Material or reader |
|---|---:|---|---|---|
| [asphalt.jpg](assets/road/asphalt.jpg) | 384 × 512 | One rectified 2.60 × 3.45 m outside-lane crop, de-lit and blended along its edges into a 2.40 × 3.20 m repeat | MIT | asphalt and paint, via Asphalt in bridge metres |
| [jin-paint.png](assets/road/jin-paint.png) | 480 × 480 | Surviving paint measured inside the photographed 谨 | MIT | 谨 abraded thermoplastic |
| [shen-paint.png](assets/road/shen-paint.png) | 216 × 216 | Rectified paint coverage inside 慎, including its accepted stroke junctions | MIT | 慎 abraded thermoplastic |
| [rail-flakes.png](assets/bridge/rail-flakes.png) | 480 × 64 | Desaturated paint chips from one rectified rail-cap strip, joined by blending its ends and edges | MIT | red (outer rail enamel) |
| [shoreline.png](assets/bridge/shoreline.png) | 396 × 37 | Three unobstructed stretches of the photographed bank in their original positions. Alpha marks visible bank pixels. Both meshes use the measured bank colour beyond coverage | MIT | Hazy bank, on separate ridge and shoreline meshes |
| [warning.png](assets/signs/warning.png) | 468 × 402 | Masked triangular warning face and collision pictogram from the photograph | MIT | Warning registered face |
| [marker.png](assets/signs/marker.png) | 74 × 188 | Rectified green roadside marker from the photograph | MIT | Marker registered face |
| [clouds.jpg](assets/sky/clouds.jpg) | 1333 × 750 | Registered cloud field with narrow cable gaps inpainted from neighbouring sky and wider gaps filled with matching cloud patches. Pixels outside the skyline mask are black before JPEG encoding. 199,101 bytes | MIT | Outdoor sky, registered cloud colour |
| [coverage.png](assets/sky/coverage.png) | 1333 × 750 | Cloud footprint with a filtered edge at the distant bank, 4,011 bytes | MIT | Outdoor sky, direction-dependent blend |
| [kloofendal-sky.jpg](assets/sky/kloofendal-sky.jpg) | 2048 × 512 | Upper hemisphere of Greg Zaal’s Kloofendal panorama with sky edits by Jarod Guest, distributed by Poly Haven, 184,528 bytes | CC0 | Outdoor sky beyond the registered cloud field |

To rebuild the bank crop and its camera registration from the original photograph, run the [shoreline preparation script](scene/prepare_shoreline.py) from the repository root.

```sh
"$PYTHON" results/bridge/scene/prepare_shoreline.py path/to/original-photo.jpg
```

## Measured render times

Elapsed wall time on an Apple M1 Pro running Blender 5.1.2. Some independent renders shared the GPU during the replay. The drive timings below cover the numbered PNGs.

| Output | Time |
|---|---:|
| Photo-camera still | 17 s |
| First six seconds of developed drive frames | 26 min 48 s |
| Remaining fourteen seconds of developed drive frames | 1 h 04 min 30 s |
| Public CRF 20 encode, six seconds / twenty seconds | 2.6 s / 7.1 s |
| Sedan / three passes | 1 min 32 s |
| SUV / three passes | 2 min 23 s |
| Truck / three passes | 1 min 53 s |
| Tower-top RGB orbit | 4 min 33 s |
| Six construction stills | 1 min 31 s |
| Six quality-90 JPEG conversions | 0.4 s |
| 36 elevations | 2 min 16 s |
| Drive and orbit clearance | 5 s |
| Decode all six public clips | 11 s |

## Clean-copy replay

A clean copy reproduced both public MP4s and all six layer JPEGs byte for byte from the accepted developed PNGs. Both decodes keep all 13 strokes of 谨 at frame 0 and 慎 at frame 25. At the first sky-crop review, a separate clean Blender run rebuilt the still and drive frames 0, 25, 143, 240 and 479. The still differed from the accepted render by 0.442 levels on average in 8-bit RGB. The five drive frames differed by 0.442–0.447 levels. In each image, 99% of channel values were within two levels.

After the cloud, asphalt and rail-cap repairs, the full-frame appearance of the still and drive frames 0 and 25 matched the preceding clean render. Their mean absolute RGB differences were 1.62, 1.62 and 1.69 levels on the 0–255 scale. The published still uses the revised textures. Both drive files use the accepted encodes.
