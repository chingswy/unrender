# S5 Delivery

**Purpose.** Produce what the request asked for, from code, and check it once more in views the reference never showed.

**Input.** The finished scene.

**Do**
1. Renders at every reference camera.
2. The unseen-view video: turntable for objects (360°, 72 frames, RGB, normal and wireframe side by side, `scripts/blender/turntable.py`, EEVEE), a camera path in `scene/shots/<name>.py` for scenes (reference lens and L5 effects, within the modeled extent). Every separately modeled main entity also gets its own turntable.
3. Use up to ten reference-camera stills, one per step. Show input, wireframe, clay, base color, lighting, reflections, dirt and wear, camera effects, photo | render, then the unseen-view video. Render each layer with `build.py --upto <layer>`. For multi-object scenes, follow the scene move with 2–3 synchronized RGB turntables on one page. Use `scripts/video/buildup.py --turntables <rgb1> <rgb2> [<rgb3>] "Label"` with RGB videos or frame folders of equal loop length. Add `--rgb-panel` for three-pass strips. Check the crops across the full rotation.
4. Inspect every delivered texture against the [surface image rule](../rules.md). Crop the sky patch and its coverage to the bounds needed through the move. Preserve the camera rays when changing the crop. Clear unused colour outside coverage. Store only the upper hemisphere of the panorama and supply ground colour in the shader. Compare the sky edges, shore and reflections with the accepted frames after cropping.
5. Set a size budget for public textures and renders. Encode H.264 from numbered, developed frames in a fresh directory per scene revision. Tag sRGB transfer, BT.709 primaries and matrix, and limited range. Compare candidate encodes with the source frames for colour and fine detail. Repeat the [close-pass glyph check](s3_materials_lighting.md) on the release encode.
6. Export `scene/`, `assets/` and `README.md` to `results/<name>/` in the [example layout](../../README.md#layout). Renders are not published: `results/<name>/renders/` is ignored, and the README gives timed rebuild commands for every still and video. Keep the source photo, comparison plates and build-up in the stage project. List each texture's source, licence, dimensions and material in the README. Keep the shared library and tools at the repository root.
7. Replay the README commands in a clean copy of the publishable files. Compare the rebuilt still and representative moving frames with the accepted exposures before encoding. Decode each public clip with `scripts/video/video_check.py` to verify its dimensions, frame rate and count. Check the frame order and stream colour tags.
8. Check brightness flicker on the decoded release at delivery speed. Use the same grayscale conversion, measurement grid and fixed masks for both clips. Start with image thirds, then isolate the surface or glass layer that appears to flash. For each region, plot its per-frame mean `m` and the signed second difference `m[t+1] - 2*m[t] + m[t-1]`. Report the RMS over all interior frames in 8-bit grey levels. Inspect full-width native strips around the largest excursions to distinguish a light leaving the frame from a broad flash. Pair the moving trace with a locked-camera control using the same settings. [region_mean_flicker](../../unrender/review/image/flicker.py) · [Locked-camera controls](s4_camera_effects.md)
9. For local texture or reflection shimmer, align rigid surfaces using camera poses and depth or validated flow, and exclude occlusions. Compare mean absolute RGB change and heatmaps on a common scale. Record the region and valid coverage since reflections, windshield layers and moving shadows can change after alignment. [temporal_difference](../../unrender/review/image/flicker.py)

Use or extend the appropriate [library tool](../library.md) for this stage. Record new general tools and their verification in the report’s lessons.

**Output.** Videos and renders in `rounds/NNN_delivery/`; `README.md` at the project root linking them; `reports/s5_delivery.md`.

**Accepted when** the videos show nothing broken, each build-up step adds a visible change, and the clean rebuild matches.
