# Bedroom study

An indoor scene with six furniture assemblies, a framed picture and a room cutaway. The 1333 × 1000 registered still uses 32 Cycles samples, a 5.96 mm phone lens at f/1.6 and a 2.7 m focus distance. The walk travels 3.33 m to the desk in eight seconds, at 1000 × 750 and 24 fps. The furniture turntables show colour, camera normals and wire in three 1000 × 1000 panels.

## Rebuild

Run the blocks in one POSIX shell from the repository root. Set `BLENDER` to the Blender 5.1 executable and `PYTHON` to a Python 3.12 interpreter with the pinned packages in the root requirements file. Put FFmpeg and FFprobe on PATH. Outputs go under `build/bedroom/`.

```sh
export BLENDER PYTHON
CASE=results/bedroom
OUT="$PWD/build/bedroom"
mkdir -p "$OUT"
build_room() { "$BLENDER" -b --python-exit-code 1 -P "$CASE/scene/build.py" -- "$@"; }

"$PYTHON" scripts/check_example.py bedroom --out "$OUT/check"
build_room --camera photo --upto camera --samples 32 --out "$OUT/photo.png"
build_room --walk --upto camera --res 1000 --samples 16 --out "$OUT/walk.mp4"
```

The checker compares the developed still and construction clay at 1428 × 1071 with the stored Blender renders. These commands build the 1028 × 771 material stages, registered front, back, left and right elevations, and all seven turntables.

```sh
for layer in wire clay base light gloss dirt; do
  build_room --camera photo --upto "$layer" --res 1028 --samples 24 --out "$OUT/layers/$layer.png"
done
for entity in bed cabinet lounge office desk rack; do
  "$BLENDER" -b --python-exit-code 1 -P "$CASE/scene/checks/elevations.py" -- "$entity" --samples 24 --long-edge 1000 --out "$OUT/views"
  build_room --turntable "$entity" --res 1000 --samples 8 --out "$OUT/turntables/$entity.mp4"
done
build_room --turntable envelope --res 1000 --samples 48 --out "$OUT/turntables/envelope.mp4"
```

For the visible furniture mask, entity IDs, lighting basis and camera-path clearances, run these commands.

```sh
"$BLENDER" -b --python-exit-code 1 -P scripts/render_pass.py -- "$CASE" mask --camera photo --collection desk office lounge rack cabinet bed --upto clay --scale 25 --samples 1 --out "$OUT/furniture.png"
"$BLENDER" -b --python-exit-code 1 -P scripts/render_pass.py -- "$CASE" ids --camera photo --upto clay --scale 25 --samples 1 --out "$OUT/entity-ids.exr"
"$BLENDER" -b --python-exit-code 1 -P scripts/render_basis.py -- "$CASE" --camera photo --upto light --samples 8 --out "$OUT/basis"
"$BLENDER" -b --python-exit-code 1 -P "$CASE/scene/checks/walk.py" -- --out "$OUT/clearance.json"
```

## Showcase film

The 42-second editing showcase (camera moves, drag and release, cloth, relighting, three styles, a code-synthesized score) is rebuilt from [scene/showcase](scene/showcase/README.md).

## Texture sources

The author’s bedroom photograph supplied the wood, upholstery, leather, paint wear and diffuser swatches. The diffuser is an RGB image. The grayscale wood and fabric swatches control material grain or relief. The duvet height was generated in sewing coordinates. The remaining yarn and material detail is procedural. All included maps and code use the repository’s MIT licence. [Licence](../../LICENSE)

The eight repeating swatches use one crop each. Opposing edges overlap in their original orientation. The material coordinates preserve the grain size in metres. With the original photograph available, rebuild them from the repository root with the [swatch preparation script](scene/prepare_swatches.py).

```sh
"$PYTHON" results/bedroom/scene/prepare_swatches.py examples/IMG_3282.JPG
```

### Texture files

The dimensions below are the stored width × height. Material names match the Blender scene.

| File | Surface and coordinates | Pixels | Source | Material or reader |
|---|---|---:|---|---|
| [surfaces/boucle.png](assets/surfaces/boucle.png) | Looped upholstery grain on chair panels, tiled in local metres | 122 × 131 | One office-chair fabric crop, edge-blended | Seating · ivory binding, Seating · ivory upholstery |
| [surfaces/cabinet.png](assets/surfaces/cabinet.png) | Honey veneer and edge-band grain, u along grain and v across the board | 490 × 77 | One rectified honey veneer crop, edge-blended | Cabinet edge band, Foundation timber, Honey cabinet veneer, Seating · ply end grain, Study / Tray walnut, Wooden drawer interior |
| [surfaces/drawer.jpg](assets/surfaces/drawer.jpg) | Drawer-front veneer, u along grain and v across the front | 392 × 63 | One rectified drawer-front crop, edge-blended | Drawer walnut veneer |
| [surfaces/duvet_crinkle.jpg](assets/surfaces/duvet_crinkle.jpg) | Continuous duvet relief in the blanket sewing pattern | 973 × 1024 | Procedural height from the blanket sewing pattern | Charcoal duvet reverse, Smoke duvet face |
| [surfaces/floor_marks.jpg](assets/surfaces/floor_marks.jpg) | Floor wear registered across its untiled surface | 2166 × 1991 | Rectified marks from the photographed floor | Warm grey floor |
| [surfaces/leather.png](assets/surfaces/leather.png) | Leather grain in 28.1 × 25.4 mm tiles on the cushion and welt | 79 × 70 | One lounge-chair leather crop, edge-blended | Seating · black leather, Seating · leather welt |
| [surfaces/lining.png](assets/surfaces/lining.png) | Walnut wall lining, u along the local grain and v across the panel | 289 × 438 | One rectified wall-panel crop aligned to the grain, edge-blended | Walnut lining |
| [surfaces/opal.jpg](assets/surfaces/opal.jpg) | RGB emission across the wall diffuser, sampled in its face UV | 350 × 652 | Colour sampled across the photographed blue diffuser | Blue opal diffuser |
| [surfaces/plinth_scuff.jpg](assets/surfaces/plinth_scuff.jpg) | Abrasion on the rack plinth in the lacquer UV layer | 204 × 102 | Coat-stand base crop | Rack plinth walnut |
| [surfaces/upholstery.png](assets/surfaces/upholstery.png) | Woven upholstery grain, scaled in local metres for bedding and linen | 149 × 122 | One headboard fabric crop, edge-blended | Charcoal duvet reverse, Charcoal pillow ticking, Fitted sheet, Oat upholstered linen, Smoke duvet face, Study / Ivory linen |
| [surfaces/walnut.png](assets/surfaces/walnut.png) | Walnut veneer grain, u along grain and v across the board | 656 × 158 | One rectified walnut grain crop, edge-blended | Rack plinth walnut, Seating · dark ply, Seating · walnut veneer, Study / Desktop walnut, Study / Oiled walnut, Study / Smoked oak |
| [surfaces/work_cotton_grain.jpg](assets/surfaces/work_cotton_grain.jpg) | Cotton weave variation in garment-panel UV | 98 × 112 | One overshirt weave crop, edge-blended | Study / Cream overshirt, Study / Felled yoke seam, Study / Folded cotton bands |

The regression checker compares a new render with the reviewed release on the same sampling grid. Its limits come from three independent original-code repeats on this device.

## Measured render times

Elapsed time with system sleep excluded on an Apple M1 Pro with 32 GB of unified memory, Blender 5.1.2 and FFmpeg 7.1.1. Times include scene setup, development and encoding where applicable. The main camera time comes from the 1333 × 1000 verification. Other timings come from the first full clean run. Groups show the sum of their commands.

| Output | Time |
|---|---:|
| Photo and clay regression | 36 s |
| 1333 × 1000 photograph camera | 42 s |
| 192-frame walk | 16 min 55 s |
| Six construction stages | 1 min 23 s |
| 24 furniture elevations | 4 min 43 s |
| Six furniture orbits | 9 min 12 s |
| Room cutaway orbit | 2 min 10 s |
| Furniture mask | 1 min 21 s |
| Entity IDs | 7 s |
| Seven-source lighting basis | 45 s |
| Path clearance | 7 s |
