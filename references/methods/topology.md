# Topology

Geometry is judged by its shape and by its mesh. A mesh that matches every view but is a dense triangle soup is not done.

## Rules

- **Quads.** Model simple, man-made and stylized objects as native quad meshes: primitives, extrusions, spins, loop cuts, bevels. Triangles only where a surface truly ends in a point; no n-gons on curved surfaces.
- **Light cage + subdivision.** Keep the base mesh light and add a Subdivision Surface modifier for smoothness. Control sharpness with supporting loops, bevels or creases, not with density.
- **Density follows need.** Add a loop only where it changes the silhouette or the shading at the largest render size. Flat or evenly curved areas get few faces; rims, folds and joints get more. Repeated parts (berries, dollops, lights, panels) are one mesh instanced or arrayed.
- **Loops follow form.** Edge loops run along the main directions of the shape: around a cylinder, along a scarf or a rim, around eyes, beak and mouth of a character. Poles (vertices with 3 or 5+ edges) sit on flat areas, not on highlights.
- **One part, one closed mesh.** A band, a scarf or a rim is one continuous mesh with a constant cross-section unless the reference shows otherwise, not pieces fitted per view.
- **Generated meshes are the exception.** Procedural surfaces (displacement, remesh, metaballs, booleans) are allowed for organic detail (cream, rock, foliage) only, then decimated or retopologized to the same density rules.
- **Scenes.** Structure is extruded sections and arrayed modules; texture carries the fine detail.

## Bilateral animals

Model the torso in its own anatomical frame. Place the section centres on the sagittal plane, author one half, and share the seam vertices with its reflection. Carry the same construction through both end caps, including the bill. A symmetric rim can still pinch unevenly under subdivision when the cap's interior edges differ across the plane. Use [sagittal_shell and sagittal_rings](../../unrender/geometry/creature.py) for centred sections and custom profiles.

Measure left and right silhouette coordinates at several named rows of the registered photo mask. Fit the cage to the absolute widths and centres through transitions such as the jaw, neck and breast. Relax a fitted quad cage with a volume-preserving Laplacian pass before Catmull–Clark subdivision. Remeasure the evaluated silhouette at the same rows, since smoothing can move both edges.

Attach paired eyes, limbs and feather tracts in that rest frame, then place the animal on its support. Inspect orthographic front and overhead silhouettes centred on the anatomical plane. Compare each outline with its reflection and measure evaluated geometry in local metres. Include instanced detail and check the control cage and subdivided surface for open edges, inconsistent winding and self-intersections.

## Check

- Render the turntable wireframe ([blender/turntable.py](../../scripts/blender/turntable.py)). Lines must be readable on every part; a part that reads as solid grey is too dense.
- Report per entity: faces of the base mesh, faces after subdivision, and the share of quads.
- Look at the normal pass for pinches, ripples and faceting.
