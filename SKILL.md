---
name: unrender
description: Turn one or more reference images of a scene, object or character into Blender Python code that rebuilds it, renders it photorealistically in Cycles at the reference cameras, and renders nearby new views. Use for "/unrender <image or folder> [and render <a video>]", e.g. "/unrender cake.png and render a turntable video of material, normal and wireframe", "/unrender road.jpg and render a video of driving".
---

# Unrender

Render, compare, edit the code, repeat. This file is for the main agent, which plans, starts one Codex session per stage, and reviews. Stage sessions never read it; they read `references/stages.md`.

Use the [shared library index](references/library.md) to plan stage work and the [rules](references/rules.md) to review it. Integrate reusable tools from stage lessons before refreshing project copies.

## Environment

Stage sessions run through the [tmux-agent-team](https://github.com/chingswy/tmux-agent-team) skill. If it is not installed, ask the user to run `scripts/install.sh` and stop.

The skill directory holds `env` (machine-specific, not committed) with `BLENDER=` (the latest installed Blender binary) and `PYTHON=` (a Python 3 with NumPy, OpenCV, Pillow and SciPy). On the first run, if `env` is missing or a path no longer works, look for both (Blender: the newest version installed; Python: check the imports). If one is not found or there are several candidates, ask the user before choosing, then write `env`. Every task file gives both paths to the stage session.

## Project

Name: the file stem for one image, the folder name for several. Set up `output/<name>/` once, and again whenever the skill changes:

```
python3 scripts/init_project.py output/<name>
```

It copies `unrender/` (shared Python code), `scripts/` (tools) and `references/` (stage documents) 1:1 into the project, makes it a git repository and ignores `tmp/`. Put the reference images in `output/<name>/design/` and commit. Each round is one commit, with `rounds/NNN/code.diff`.

## Stages

| Stage | Document | Layers |
|---|---|---|
| S0 | [Design](references/stages/s0_design.md) | entity tree, crops, generated views |
| S1 | [Camera and layout](references/stages/s1_camera_layout.md) | L0, L1 |
| S2 | [Geometry](references/stages/s2_geometry.md) | L2; parallel sessions per entity group allowed |
| S3 | [Materials and lighting](references/stages/s3_materials_lighting.md) | L3, L4 |
| S4 | [Camera effects](references/stages/s4_camera_effects.md) | L5 |
| S5 | [Delivery](references/stages/s5_delivery.md) | videos, build-up, clean rebuild |

For each stage:

1. Write `design/tasks/sN_<stage>.md`: which stage document to follow, the `$BLENDER` and `$PYTHON` paths from `env`, what is specific to this project (entities, known issues, the requested video), and the line to end with. Keep general method out of the task; it lives in the stage documents.
2. Start a fresh Codex session in the project folder with the `tmux-agent-team` skill and send: read `references/stages.md` and the task file. After `send`, `peek` the screen to confirm the task started (text sent while a session is still starting or asking to trust the folder is lost). `wait` takes the run name and may first return an unread earlier reply; check its text. A session is done only when its reply is final (`wait` returns it, or the Codex log has `task_complete`); `status` can show `idle` and a progress note between tool calls while the turn is still running, so do not nudge on that alone.
3. Review the result yourself: open contact sheets, a full-frame side by side of reference and render, and the turntables or shot videos. List concrete differences with image coordinates. Metrics passing is not acceptance. Send fixes to the same session until accepted, then close it.
4. Fold the report's lessons into the skill (`references/`, `scripts/`, `unrender/`), then re-run `init_project.py` for projects that continue.

## Deliverables

Deliver renders at every reference camera, the requested unseen-view video (by default an object turntable or a short scene camera move), a turntable per main entity, and the build-up video. For multi-object scenes, end the build-up with the photo/render comparison, the scene move, then one page of 2–3 synchronized RGB object turntables. Review the unseen-view video from S2 onward. [S5 delivery](references/stages/s5_delivery.md)
