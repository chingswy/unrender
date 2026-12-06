# Stage sessions

**You are a stage session.** The main agent started you for one stage and reviews your result. Your task file names the stage; its stage document in [stages/](stages/) says what the stage is for, what to produce and how it is accepted. Read [rules.md](rules.md), this file and your stage document first.

- Do only your stage. Do not start other sessions or agents; generate images with your own built-in image tool.
- Work inside the project folder. `unrender/` (shared Python code), `scripts/` (tools) and `references/` (these documents) are copies of the skill: use the [library index](library.md) to choose a tool. When a capability is missing, extend the project copy of the closest tool. Include the general interface, patch and a verification command in the report’s lessons so the main agent can integrate it before refreshing the copies.
- Scratch files go to `tmp/` (ignored by git), not `/tmp`.
- End with the report described below and the line the task file asks for.

## Project

```
unrender/  scripts/  references/   copied from the skill by the main agent
design/      design.md, crops, generated views (one folder per generation)
scene/       build.py, entities/<entity>.py, cameras.json
rounds/NNN/  renders and comparisons
reports/     one report per stage
tmp/         scratch
```

## Scene code

```
scene/build.py              entry point
scene/cameras.json          every camera: name, type (persp|ortho), resolution, intrinsics or ortho scale, pose
scene/entities/<name>.py    one module per entity, build(ctx) -> objects
scene/materials.py, lights.py, post.py   from L3, L4, L5
scene/shots/<name>.py       camera paths for unseen-view videos
scene/checks/               scripted checks (clearance, rebuild) with their expected values
scene/data/                 measured and fitted values as JSON
```

- Put the project root first on `sys.path` for `scene` imports. Starting at the parent of `scene/`, walk up to the first directory containing `unrender/` and add that directory for shared imports. Resolve `scripts/blender/turntable.py` and `scripts/video/buildup.py` from the same directory. This finds the project copies during development and the repository tools in an exported case.
- Build a layer with `"$BLENDER" -b --python-exit-code 1 -P scene/build.py -- --camera photo --upto clay --samples 16 --out tmp/clay.png`. Register additional cameras in the case.
- Render independent inspection passes with `"$BLENDER" -b --python-exit-code 1 -P scripts/blender/render_pass.py -- . mask --camera photo --collection Subject --out tmp/visible.png`. The full scene occludes the selected subject. Choose `wire`, `depth` or `ids` for other diagnostics.
- Cycles on the Metal GPU. Render scene-linear EXR when L5 exists, then `post.py` turns it into the final PNG, the way a camera develops an image.
- Units are free; proportions must be right. Z up.

## Rounds

- A round is one batch of changes to the model: `rounds/NNN_<stage>/<view>/` with the renders, paired views and the measurements selected for this layer. Keep `rounds/log.md`: round, changes, metrics, verdict per change.
- Batch every change that does not touch the same pixels (different entities, regions or layers). Score each on its own crop, keep or revert each, and check the whole frame once. A shared parameter needs a crop for every region it affects.
- A round may render several images: variants of one change, or several views. Compare them side by side and keep the best.
- Fit coupled parameters jointly, not one per round: light powers, exposure, color and gloss of one surface. Render one basis image per light or parameter and solve with least squares.
- Try a change alone only when it is risky, or to find which change in a regressed batch caused it.
- Reviews, verification and final renders are not rounds; they do not change the model.
- Keep going while rounds improve the look; stop when a batch no longer improves the side by side or the crop scores.
- Each round is a commit in the project repository; `rounds/log.md` names it, and `rounds/NNN/code.diff` (`git diff` against the previous round) shows what the code changed without git. Renders come from `scene/build.py` on that commit, never from an earlier `.blend`. A patch script on top of a saved scene is a bug: move the change into the entity, material or light module.
- `rounds/log.md` and the reports are the memory. When a session's context gets long, start a new one from them.
- Parallel entities live in separate modules and collections; each session replaces only its own.

## Checks that metrics miss

Whole-frame IoU and MSE hide local errors. Add these by layer.

- **L0/L1.** Test a measured line's position, not only its vanishing direction (the top and toe of a threshold share a vanishing point but not a plane). Register a swivel pedestal from its floor contacts before fitting the shell above; shell yaw and spoke phase are independent. After fitting a generated-view silhouette, constrain top, floor and frame margins: overlap can improve by cropping a lamp tip or a glide. Fit orthographic cameras for generated views from landmarks (base, top, widest point), then refine on the silhouette. On decorated rims fit corresponding points (all crests). Check edges by profiles along the edge normal and emitters by their centres; for repeated items also check the phase along the axis. Zoom into the image centre and frame edges, where too-short or open geometry shows first.
- **L2.** Report landmark residuals next to IoU. Score a small entity on its own region or with a holdout. Measure interior edges (where a drip ends on the surface below) and check contacts from an elevated view; after merging or widening a part, look for seams and cracks in the orbit at native resolution; a part can match its silhouette and still float. Measure a contact edge across its whole width, not by its lowest pixel. Check the orbit for shapes the reference cannot see (a footprint bent to fit one view, a uniform rim where the reference is irregular). At interior seams check which part a ray hits on each side: the outline can match while the wrong cushion or a gap between shells shows; take several sections and measure both edges of a dark band. Test every pair of separate items for intersection, not only each item against its support. Under filled items (pillows, covers, cushions) measure the contact patch area and underside clearance next to the minimum gap; a correct top outline can hide a gap. A small part (tab, terminal, pad end) is checked in its own crop, not by the whole-object mask. Whole-object IoU that barely moves from the L1 block says little; compare the photo crop side by side. In the wire pass, long diagonals across a flat face mean a fan or n-gon cap: rebuild it as a grid with support loops.
- **L3/L4.** Review full-frame side by side: dark regions barely move MSE but dominate the look. Fit base color and gloss separately. Fix the shape of grooves and seams before painting grime on them. Check light falloff along depth and across a wall together. Colored reflections must break per panel as in the photo. Fit a highlight from its reflected direction and its contrast against the pigment. Generated views have their own lighting: score them under one evaluation rig fitted jointly to all of them, with materials unchanged. Score hidden regions (not visible in the photo) separately; that is where generated views carry the information. When solving exposure and light powers together, fix one radiance gauge and check that the sum of the basis renders equals an actual combined render (denoising is not linear). Measure the top and bottom of both walls at a corner: equal averages can hide a reversed vertical gradient. Judge bump or displacement (cloth crinkle, grain) against a same-light render without it, and report the absolute fine contrast, not only a ratio. A surface seen in the photo can also appear in a generated view; reproject with an occlusion test before treating it as hidden.
- **L5.** Develop scene-linear EXR; clipped PNG values cannot be recovered. Fit noise on the final decoded image, on several empty regions, and edge widths per channel. Estimate motion blur from near seams, not from saturated lights. Extract lens/windshield dirt from dark areas after removing lights and their halos, and check in a moved camera that dirt and lights move separately. Check the dark gaps between small repeated lights: whole-frame error can drop while rows merge. Keep crop scores and frame margins next to whole-frame metrics. Accept small repeated lights and fine details at the working resolution (rules.md), not from a smaller preview. Convert the reference's embedded colour profile before measuring white balance or highlight headroom. Measure a recessed light twice: the outer band width belongs to the fitting (geometry), the trough-to-face transition to the camera. Sample quiet patches at several distances from the image centre: vignetting and noise can fall off differently. Estimate motion smear from non-emitting edges in several orientations.

- **Delivery.** Check a moving camera against the evaluated meshes, with a bound for travel between frames, and look at the final approach at its destination. Validate motion on decoded frames. A room orbit needs an interior cutaway (camera-side walls hidden); inspect its reverse half and the wire where the camera crosses each wall plane. For a small feature, use the same enlarged window on consecutive build-up layers.

## Report

End each stage with `reports/<stage>.md`, written in English:

1. What was built, with paths.
2. A metrics table per view. Next to IoU, report landmark residuals (top, base line, widest point): a large body can hide a small part that is off.
3. A contact sheet image: reference | render | overlay for each view.
4. Known issues.
5. **Lessons for the skill**: include every new general tool, its inputs and outputs, where you extended the library and how to verify it. Keep case-specific registrations in the scene.

## Review a round

Use the shared tool for each measurement. Extend it in the project copy when a new case needs a general operation. Keep the paired reference and render on the same grid. [Library index](library.md)

```sh
"$PYTHON" scripts/image/reference_rgb.py design/source.jpg --out tmp/ref.png
"$PYTHON" scripts/image/plate.py tmp/ref.png tmp/render.png --labels Reference Render --out tmp/pair.jpg
"$PYTHON" scripts/image/compare.py tmp/ref.png tmp/render.png --out tmp/whole
```

At layout and geometry stages, measure per-ID silhouettes, landmark offsets, frame margins and contacts. At material and camera stages, measure signed edge profiles, patch statistics and held-out residuals. Decode the shot for motion review and record frame count, timing and visible changes. Store the relevant evidence with the round.
