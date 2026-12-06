# View prompts

Prompts are English. Name every input image in order ("Input 1 is ...").

## Rules

- Describe the subject from the reference first: parts, colors, materials, text and where it appears.
- Say what must stay identical: proportions, counts, placement, colors.
- Name what is unseen and must be shown.
- Ask for a layout, never a pixel size. Keep the generator's native output; do not resize. Align views later by landmarks (base line, top, joints).
- **Objects and characters:** first a 2x2 sheet for consistency, cells shaped like the subject. Crop the cells. A sheet has a fixed pixel budget (about 1.5 MP), so each cell is small whatever the layout. For main entities, regenerate each view alone at full resolution with the sheet and the reference as inputs.
- **Scenes:** rectify visible planes from the photo with a homography (OpenCV) instead of generating them. Generate only what is hidden: sections, occluded sides, off-frame parts.

## Object sheet (2x2)

```
Input 1 is <what the reference shows>. <Subject: parts, colors, materials, text and where it is.>

Create a clean orthographic character sheet of exactly this <subject> as a 2x2 grid: top left front, top right left side (facing right of the image), bottom left back, bottom right right side (facing left of the image). Each view fills its cell at the same scale, centered, with the same margin; nothing crosses cell borders. Flat neutral light grey background, soft even studio light, no perspective, no cast shadows on the background. Keep <proportions, counts, placement, colors> identical to input 1. On the back view show <unseen parts>. No labels or text besides what is on the object.
```

## Single view (full resolution)

```
Input 1 is the accepted 2x2 sheet of <subject>. Input 2 is the original photo. Create only the <view> view from input 1 as a single clean orthographic image filling the frame, same design, proportions and details as that cell, with the surface detail and colors of input 2. Flat neutral light grey background, soft even studio light, no perspective. No labels.
```

## Close-up

```
Input 1 is a crop of <part> from input 2, the full reference. Create a clean, sharp <front|side|top> view of only this <part>, flat neutral light grey background, soft even light, no perspective. Keep shape, color and details identical to input 1. Show <unseen detail>. No labels.
```

## Scene section / elevation / plan

```
Input 1 is a photo of <scene>. <Structure: what repeats, spacing, materials.>

Create a clean orthographic <cross-section | elevation of one <module> | plan view> drawn as a photoreal render of the real construction (not a line drawing), viewed exactly <along the axis | perpendicular to the wall | from above>, no perspective. Show <hidden parts: e.g. the far curb, the full wall height, the ceiling fixtures>. Keep proportions and colors consistent with input 1. Neutral background outside the structure. No labels or dimensions.
```
