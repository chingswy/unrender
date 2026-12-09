<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="assets/logo-dark.svg">
    <img src="assets/logo.svg" alt="Unrender" width="560">
  </picture>
</p>

# Unrender · Image to Blender Code

![Unrender converts an image to Blender code for photorealistic rendering.](assets/workflow.svg)

Unrender turns one or more photographs of an object, a street or an indoor scene into Blender Python code. The code rebuilds the scene, renders it photorealistically in Cycles at the photograph's camera, and renders new views: turntables, a camera orbit, a drive down a road.

It is an agent skill. A main agent plans and reviews; one Codex session per stage edits the code, renders, compares with the photograph and repeats. Rules: [references/rules.md](references/rules.md). Stages: [SKILL.md](SKILL.md), [references/stages.md](references/stages.md).

## How it works

The scene is rebuilt in layers, each checked against the photograph before the next:

| Layer | What is fixed |
|---|---|
| L0 camera | lens and pose, solved from lines and known sizes in the photo |
| L1 layout | where each object stands, as boxes |
| L2 geometry | the white model, part by part |
| L3–L4 materials and light | surfaces, sun, sky and lamps |
| L5 camera effects | the phone's exposure, tone, blur and noise |

Every check is a render at the photograph's camera, compared side by side, plus views the photograph never showed: these expose wrong depth and missing backs. Everything is plain Blender Python, so any object can be moved, edited or re-lit, and every frame can be rebuilt.

## Do

- Keep the scene code as the single source of truth. Every render builds the scene from code; a `.blend` file is only output.
- Model detail as geometry, every part with its real construction (quad topology, sewn soft goods, real contacts).
- Work in layers: camera and layout, white model, light, materials, camera effects. Accept each before the next.
- Judge geometry from views away from the photograph's camera.
- Use generated images for the sides the photograph does not show; record where they disagree.
- Use CC0 libraries (Poly Haven) or crops of the photograph for surface textures, never to hide wrong geometry.

## Don't

- Use reconstruction, depth, normal, segmentation or image-to-3D networks.
- Import models.
- Open or patch an earlier `.blend`.
- Publish full reference photographs, working renders or third-party test images.

## Install

```sh
curl -fsSL https://raw.githubusercontent.com/chingswy/unrender/main/scripts/install.sh | sh
```

The script clones this skill and [tmux-agent-team](https://github.com/chingswy/tmux-agent-team), which runs the stage sessions, into `~/.agents/skills` (Codex) and links them into `~/.claude/skills` (Claude Code). Running it again updates both. It reports missing tools but does not install them. Options go after `sh -s --`: `--codex` or `--claude` for one host only, `--venv` to install the Python requirements into a virtual environment.

To install by hand, clone both into your agent's skills folder:

```sh
git clone https://github.com/chingswy/unrender ~/.agents/skills/unrender
git clone https://github.com/chingswy/tmux-agent-team ~/.agents/skills/tmux-agent-team
```

Requirements:

- [Blender](https://www.blender.org/download/) 5.1 (examples verified with 5.1.2).
- Python 3.12 with `pip install -r requirements.txt`, and FFmpeg with FFprobe.
- tmux and the [Codex CLI](https://github.com/openai/codex). On the first run the main agent records the Blender and Python paths in `env` (not committed).

## Usage

```
/unrender road.jpg and render a video of driving
/unrender cake.png and render a turntable video of material, normal and wireframe
```

## Examples

Finished cases, each with scene code, texture assets and a README with the commands that render its stills and videos. Renders are not committed; the commands write them under `build/`. The original photographs stay private.

- [results/bedroom](results/bedroom/): a bedroom study with six furniture assemblies, a walk to the desk, furniture turntables and the 42-second editing showcase film ([showcase](results/bedroom/scene/showcase/)).
- [results/bridge](results/bridge/): a suspension bridge seen through a car's windshield, with two driving videos, a tower-top orbit and vehicle turntables.
- [results/gull](results/gull/): a gull on a lakeside railing, with a camera orbit, a water loop and studio turntables.
- [results/tunnel](results/tunnel/): a road tunnel through a car's windshield, with a driving video and truck views.

To run the examples, export `BLENDER` and `PYTHON` as the executables from Install.

## Layout

```
SKILL.md        entry point for the main agent
references/     stages/ (one document per stage), methods/ (topology, realism, view prompts),
                rules.md, stages.md, library.md (index of every tool)
unrender/       shared Python code, layered: core ← geometry, structures, placement, look,
                light, environment, camera ← shots, review, pipeline
scripts/        command-line tools: image/, fit/, blender/, video/, plus install and project setup
results/<name>/ finished examples
```

Each example follows the same shape. Only `README.md`, `scene/build.py` and `scene/cameras.json` are required; add the rest as the scene needs it.

```
README.md              what was built, rebuild commands with timings, texture sources
assets/                textures (kebab-case names)
scene/build.py         entry point: build.py --camera <name> --upto <layer> [--shot <name>] --out <file>
scene/cameras.json     every camera
scene/layout.*         L1 placement
scene/entities/        one module per entity
scene/materials.py, lights.py, post.py
scene/shots/           camera moves for videos
scene/checks/          scripted checks and their expected values
scene/data/            measured and fitted values as JSON
```

Renders are never committed; `build/` and `results/*/renders/` are ignored.

## Citation

```bibtex
@software{shuai_unrender,
  author = {Shuai, Qing},
  title  = {Unrender: Image to Blender Code},
  url    = {https://github.com/chingswy/unrender},
  year   = {2026}
}
```

## License

[MIT](LICENSE). Texture assets in `results/` record their source in each case README.
