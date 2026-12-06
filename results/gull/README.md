# Gull on a lakeside railing

A portrait outdoor scene of a gull perched on a half-metre granite cap. The camera circles the bird once in 20 seconds while the lake completes five wave cycles. On the return half of the orbit the camera passes the promenade, trees and benches behind the photographer. The four-second water study holds the original composition.

The studio turntables show surface colour, camera-space normals and the authored wire cage. Each makes one revolution in 72 frames. The installed railing bay includes both piers, all four tubes, their sockets and the welded stays. Renders are not in the repository; the commands below write them under `build/gull/`.

## Perched gull

The torso, neck and crown share a mirrored 528-quad cage. Two passes of volume-preserving Laplacian smoothing precede level-two Catmull–Clark subdivision, giving 8,448 torso quads. The neck measures 34 pixels across at row 625 of the registered 1000 × 1333 photograph. The full gull silhouette has an intersection-over-union of **0.9293** with the photo mask. Front and top inspection silhouettes match their reflections to within one pixel at 1000 × 1000. [Body and stance](scene/entities/gull.py)

Eight dark primaries on each folded wing lie over a shorter fan of twelve pale tail feathers. The shoulder and flank feathers overlap the grey coverts. The breast and throat carry 7,200 instanced contour feathers. A charcoal ear spot and faint grey crown pigment follow the head symmetrically in winter plumage. [Wing and tail](scene/entities/gull_margins.py) · [Plumage](scene/entities/gull_plumage.py) · [Face](scene/entities/gull_face.py)

## Rebuild

Run the blocks in one POSIX shell from the repository root. Set `BLENDER` to Blender 5.1 and `PYTHON` to a Python interpreter with the packages in the repository requirements file. Put FFmpeg and FFprobe on PATH. Fresh renders go under `build/gull/`.

```sh
export BLENDER PYTHON
CASE=results/gull
OUT="$PWD/build/gull"
mkdir -p "$OUT"
build_gull() { "$BLENDER" -b --python-exit-code 1 -P "$CASE/scene/build.py" -- "$@"; }

build_gull --camera photo --upto camera --samples 32 --out "$OUT/photo.jpg"
build_gull --camera photo --upto camera --shot orbit --samples 24 --out "$OUT/orbit.mp4"
build_gull --camera photo --upto camera --shot water-loop --samples 16 --out "$OUT/water-loop.mp4"
"$PYTHON" "$CASE/scene/shots/turntable.py" gull --out "$OUT/gull-turntable.mp4"
"$PYTHON" "$CASE/scene/shots/turntable.py" railing --out "$OUT/railing-turntable.mp4"
```

The 5.96 mm phone lens produces a 1000 × 1333 still. Cycles renders the lake, rail and gull to linear EXR. The phone profile develops every exposure. The 12 fps scene movies preserve the portrait raster with one additional bottom row for H.264 4:2:0. The studio panels are 1000 × 1000 at 24 fps. EEVEE supplies the three passes. The RGB panel uses the same phone response. The wire pass shows the structural cages and individual flight feathers with the dense surface groom hidden. [Phone profile](scene/data/phone-response.json) · [Camera path](scene/shots/orbit.py)

The following blocks reproduce the registered elevations, construction layers and path check. The gull has both the original orthographic registration and five cameras fitted to the generated studies. The construction sequence adds diffuse pigments, directional light, reflections, wetness and rubbed metal, followed by the developed photo.

```sh
for group in gull post railing reeds; do
  case "$group" in
    gull) set -- gull_front gull_back gull_side_left gull_side_right gull_top gull_study_front gull_study_back gull_study_side_left gull_study_side_right gull_study_top ;;
    post) set -- post_front post_back post_left post_right ;;
    railing) set -- rail_front rail_back rail_left rail_right ;;
    reeds) set -- reed_front reed_back reed_side reed_top ;;
  esac
  UNRENDER_ENTITIES="$group" "$BLENDER" -b --python-exit-code 1 -P scripts/blender/render_views.py -- "$CASE" --upto camera --samples 16 --names "$@" --out "$OUT/views"
done
for layer in wire clay base light gloss dirt; do
  build_gull --camera photo --upto "$layer" --samples 32 --out "$OUT/layers/$layer.png"
done
build_gull --camera photo --upto camera --samples 32 --out "$OUT/check/photo.png"
OPENBLAS_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 "$BLENDER" -b --python-exit-code 1 -P "$CASE/scene/checks/orbit_clearance.py" -- "$OUT/check/clearance.json"
```

## Surface and sky textures

The photographic swatches come from the author's lakeshore photograph. Geometry carries the gull's contour, feather markings and the carved panel in the post. The mineral and plumage crops provide local pigment or relief. The water's measured wave spectrum drives both surface displacement and shader normals. The lake and granite reflect the same world sky. All eight textures use the repository's MIT licence. [Licence](../../LICENSE)

The stone and feather tiles each use a single crop. Their opposing edges blend in the original orientation. Run the [swatch preparation script](scene/prepare_swatches.py) from the repository root with the original photograph.

```sh
"$PYTHON" results/gull/scene/prepare_swatches.py path/to/original-photo.jpg
```

| File | Stored pixels | Source and content | Licence | Material or reader |
|---|---:|---|---|---|
| [lakeside-sky.jpg](assets/lakeside-sky.jpg) | 2048 × 512 | Generated upper-hemisphere cloud panorama, JPEG quality 90 | MIT | Outdoor sky, visible hemisphere and reflections |
| [sky.png](assets/sky.png) | 1000 × 575 | Masked cloud patch from the photograph, with its coverage in alpha | MIT | Outdoor sky, registered cloud patch |
| [distant.png](assets/distant.png) | 1000 × 171 | Photographed ridge, foothills and town, with the foreground gull removed from this strip | MIT | Atmospheric ridge, Town and shore |
| [granite-grain.jpg](assets/granite-grain.jpg) | 150 × 150 | One rectified, de-lit granite crop for the cap, edge-blended | MIT | Polished granite, colour and relief |
| [shaft-minerals.jpg](assets/shaft-minerals.jpg) | 376 × 376 | One native-detail crop of the illuminated granite shaft, rectified, de-lit and edge-blended | MIT | Layout stone, colour and relief |
| [cap-wetness.png](assets/cap-wetness.png) | 768 × 768 | Procedural cap-plan mask of pooled water, droplets and drying islands | MIT | Polished granite, pigment, roughness and water coat |
| [cheek-plumage.jpg](assets/cheek-plumage.jpg) | 32 × 32 | One de-lit cheek crop, blended across its edges along the original barb direction | MIT | Fine cheek vanes |
| [breast-plumage.jpg](assets/breast-plumage.jpg) | 77 × 77 | One de-lit breast crop, blended across its edges along the original barb direction | MIT | Auricular and body plumage, Barbed vane pigment |

The panorama spans 360° of azimuth and elevations from 0° to 90°. Below the horizon the world shader uses the mean horizon colour. The registered cloud patch and shore keep just the captured columns. The shader computes the cloud transition at the edge of the original view and the UVs for the outlying ridge geometry. [Sky and shore mapping](scene/lake/sky_mapping.py)

## Measured render times

Measured on an Apple M1 Pro with 32 GB unified memory and Blender 5.1.2. The still is timed through the Cycles exposure. Movie times include development and encoding. The orbit also includes a Metal restart after frame 42. The railing, studio stills and construction layers retain their original timings. Some jobs shared the machine.

| Output | Time |
|---|---:|
| Photo exposure | 1 min 11 s |
| 20-second orbit | 62 min 4 s |
| 4-second water loop | 16 min 20 s |
| Gull turntable | 6 min 58 s |
| Installed railing turntable | 1 min 52 s |
| 22 studio camera stills | 3 min 42 s |
| Six construction layers | 7 min 41 s |
| Camera path and subject margins | 33 s |
