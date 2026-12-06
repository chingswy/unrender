# S2 Geometry (L2)

**Purpose.** Replace the blocks with the real shape of each entity, including the sides the reference never shows.

**Input.** S1 scene; `design/` crops and generated views; your entity list in the task (entities may be split across parallel sessions, each owning its own modules and collections).

**Do**
1. Refine each entity against the photo and the generated views. Keep the layout cameras fixed for before-and-after comparisons. Inspect close crops of joints, faces and overlapping parts. Follow the [mesh rules](../methods/topology.md) and [realism methods](../methods/realism.md). Use `unrender/` helpers where they fit. Parallel sessions render through `scene/build.py` with an entity filter against the others' latest committed geometry.
2. Build supports before what rests on them and simulate soft goods in code. Check per-ID silhouettes with `scripts/image/silhouette.py`, geometry with `scripts/blender/mesh_audit.py`, and support samples with `scripts/blender/contacts.py`.
3. Render each main entity's turntable (`scripts/blender/turntable.py`) and, for scenes, the unseen-view shot from `scene/shots/`. Watch them and fix in code what breaks: gaps, floating or interpenetrating parts, implausible hidden sides.

Use or extend the appropriate [library tool](../library.md) for this stage. Record new general tools and their verification in the report’s lessons.

**Output.** Entity modules; per-round comparisons and turntables in `rounds/`; `reports/s2_geometry.md` with per-entity face counts and quad share.

**Accepted when** silhouettes and landmarks match the reference, the turntables show plausible closed shapes with readable wireframes, contacts hold from low inspection views, and soft goods read as the real construction (garments with volume and sleeves, covers with filling), not as sheets.
