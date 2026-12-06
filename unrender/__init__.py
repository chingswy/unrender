"""Shared code for unrender projects, imported by scene/build.py and entity modules.

Copied 1:1 into every project by scripts/init_project.py; edit it in the skill, not in a project.

core/         resolution profile, projection frames, labels, mesh objects, image/JSON I/O
geometry/     quad cages and sweeps, hard solids/curves/decals, soft, garment, feathers, creature
structures/   assembly Parts
placement/    vegetation scattering (rooted and floating)
look/         pigment swatches
light/        light-basis fitting
environment/  sky, far layers, water
camera/       intrinsics, orientation, develop (phone profile)
shots/        turntable
review/       image (Python), inspect (Blender), wire
pipeline/     build entries (common, object, indoor, outdoor) and render settings

Layers: core <- geometry <- structures; placement, look, light, environment and camera sit
beside geometry; shots, review and pipeline are on top. Lower layers never import upper ones.
"""
