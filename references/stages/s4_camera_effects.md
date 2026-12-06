# S4 Camera effects (L5)

**Purpose.** Reproduce how the camera recorded the scene: everything between the light reaching the lens and the final file.

**Input.** S3 scene rendering scene-linear EXR and the reference at the [working resolution](../rules.md).

**Do**
1. Lens: distortion, vignette, depth of field, flare and glare; occluders in front of the lens (a dirty windshield) as real geometry.
2. Sensor and processing in `scene/post.py`: motion blur, noise, tone curve, sharpening, compression, the way the phone or camera develops the image.
3. Use `unrender.camera.develop` for EXR development. Fit tone on chips with `scripts/fit/response.py` and reserve separate regions to test it. Fit edge and flat-patch measurements with `scripts/fit/sensor.py`. Check distant photographic textures for blur already present in the source.
4. Develop stills and shot frames with the same profile. Test shutter smear on the closest moving detail. Follow thin lines and feather edges across consecutive decoded frames at working resolution. If they flicker, compare independent render seeds at a fixed pose before changing sharpening or compression.
5. For flicker, lock the camera rig and attached lights and render several consecutive frame numbers with the shot settings. Develop the same linear exposure twice, varying only the grain seed. If advancing grain causes shimmer, anchor the calibrated grain pattern to sensor coordinates with a fixed seed. Then hold grain fixed and vary only the Cycles seed to locate sampling noise.
6. For flicker seen through glass, repeat a short moving interval with only deposit scatter coverage set to zero. Retain the pane's transmission and reflections. Compare region-mean traces on deposits and adjacent clear glass. If rare scatter paths dominate, precompute the light scattered toward the camera for each shutter exposure. Trace the original scatter model with sufficient samples at unit coverage, then apply the authored deposit coverage in the shader. Check the spatial approximation against disjoint probe samples and inspect the lighting pulse as the camera passes fixtures.
7. In Cycles, the Light Tree can produce frame-to-frame jumps in direct diffuse light when moving lights are sampled alongside many small, receiver-linked fill lights. Inspect separate diffuse and glossy passes on the affected surface. Rerender the same poses with the Light Tree off, holding the shutter, seed, materials and lights fixed. Rendering the light groups separately can show which combination produces the jump.

Use or extend the appropriate [library tool](../library.md) for this stage. Record new general tools and their verification in the report’s lessons.

**Output.** `scene/post.py` and lens setup; comparisons in `rounds/`; `reports/s4_camera_effects.md`.

**Accepted when** at the working resolution the render's noise, sharpness, tone and lens artifacts are indistinguishable from the reference in side-by-side crops.
