# S3 Materials and lighting (L3, L4)

**Purpose.** Make surfaces and light match the reference image, so the render reads as the same photo.

**Input.** S2 scene; the reference; [realism.md](../methods/realism.md).

**Do**
1. **L3 Materials.** Base color, roughness, normal and wear per material, from texture projection, reference crops or the texture library (`scripts/fetch_textures.py`), with UVs in metres.
2. **L4 Lighting.** Emitters, windows, world and bounce. Fit coupled parameters jointly (light powers, exposure, color and gloss of one surface): use `scripts/blender/render_basis.py` to capture dark, combined and individual lights. Fit bounded gains with `scripts/fit/basis.py` and score held-out chips with `scripts/image/patch_stats.py`.
3. Review the full frame and crops of dark regions, highlights and reflections. Run the relight test once. For sky crops, mask foreground silhouettes tightly. Inpaint thin obstructions from neighbouring sky. Fill wider gaps with matching cloud patches. Check for doubled cables, streaks and halos with the foreground hidden.
4. Render worn lettering face-on with its final material. Rectify the closest complete view of each character in the decoded shot. Check stroke continuity, junctions and enclosed spaces against the approved glyph.

Use or extend the appropriate [library tool](../library.md) for this stage. Record new general tools and their verification in the report’s lessons.

**Output.** `scene/materials.py`, `scene/lights.py`, textures in `assets/`; comparisons in `rounds/`; `reports/s3_materials_lighting.md`.

**Accepted when** the full-frame side by side reads as the same scene in color, contrast, falloff and reflections, crop scores improve, and materials hold under the relight test.
