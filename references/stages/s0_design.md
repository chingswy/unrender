# S0 Design

**Purpose.** Decide what will be built and collect every reference the later stages need. Nothing is modeled yet.

**Input.** `design/source.*` (one or more reference images) and the request (which unseen-view video).

**Do**
1. Decompose into an entity tree: objects split by parts and hidden sides; scenes split into structure, repeating modules and objects. Main entities in detail, others coarse but in proportion. A simple object may be one entity. Mark which entities get their own turntable (every separately modeled main entity).
2. Crop each entity and detail with `scripts/image/crop.py` into `design/crops/`, recording boxes in source pixels.
3. Generate views of what the reference does not show, following [view_prompts.md](../methods/view_prompts.md): 2x2 sheets, then full-resolution singles for the hidden sides that matter; cut sheets with `scripts/image/split_views.py`. Keep native resolution. Use `scripts/image/reference_rgb.py` for upright colour, `scripts/image/grid.py` for landmarks and `scripts/image/rectify.py` to save each measured plane and its transform.
4. Measure each sheet divider before cutting. Compare each single with its matching cell for direction, proportions and construction, and with the photo crop for visible details. If a generation shows the wrong side, give it the isolated cell and regenerate. Keep rejected files as `*_v1.png`.
5. Record the camera evidence: EXIF focal length, vanishing lines, a known size for scale.

Use or extend the appropriate [library tool](../library.md) for this stage. Record new general tools and their verification in the report’s lessons.

**Output.** `design/design.md`: decomposition logic; entity tree with parts, pixel boxes and the reference image for each; what is visible and what is generated; how soft goods hang or rest; camera notes; decisions where sources disagree, decided by plausibility (see [rules.md](../rules.md)). `design/report.md`: files, native sizes, attempts, open questions.

**Accepted when** every main entity has references for every side its turntable will show, every part in the tree has a crop or a generated view, and each disagreement has a written decision.
