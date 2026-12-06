# S1 Camera and layout (L0, L1)

**Purpose.** Put the reference camera(s) and a block for every entity in the right place, so later stages only refine shape.

**Input.** `design/design.md` and its camera notes.

**Do**
1. **L0 Camera.** One image: EXIF (for phones read the 35 mm equivalent focal length; the same lens may be cropped 1x/2x), checked by vanishing points; scale from a known size. Several images: given cameras, else COLMAP when dense, else OpenCV features with simple SfM, else adjust by render and compare. Write `scene/cameras.json`.
2. **L1 Layout.** `scene/build.py` and one module per entity in `scene/entities/`, each a box or simple block: position, proportion, contact with its support.
3. Use `scripts/fit/orientation.py` on measured lines and intrinsics. Render clay with `--upto clay` at every reference camera. For thin members, render antialiased coverage with occluders present. Measure both flanks and the gaps between members with `scripts/image/edge_profiles.py`. Check generated-view margins with `scripts/blender/frame_bounds.py` and subject framing at every pose of the planned move.

Use or extend the appropriate [library tool](../library.md) for this stage. Record new general tools and their verification in the report’s lessons.

**Output.** `scene/` that builds from scratch; `rounds/NNN_layout/` comparisons; `reports/s1_camera_layout.md`.

**Accepted when** structural edges (floor lines, wall corners, horizons) and block silhouettes line up with the reference, every block stands on its support, and the camera parameters are explained by evidence, not only fitted.
