"""Select visible meshes from a built scene and write world-space measurements as JSON."""
import json
from pathlib import Path

from mathutils.bvhtree import BVHTree
from unrender.pipeline import common
from unrender.pipeline.render import visible_objects


def parser(description, *, embedded=False):
    p = common.parser(description)
    p.add_argument('case', type=Path, nargs='?' if embedded else None, help='case root containing scene/build.py and scene/cameras.json')
    return p


def meshes(scene, collection=None):
    """Respect render-hidden collections, including nested or multiply linked meshes."""
    objects = [o for o in visible_objects(scene, collection) if o.type == 'MESH']
    if not objects:
        raise ValueError(f'No renderable meshes in {collection or scene.name!r}')
    return sorted(objects, key=lambda o: o.name)


def world_tree(obj, depsgraph):
    ev = obj.evaluated_get(depsgraph)
    return BVHTree.FromPolygons([ev.matrix_world @ v.co for v in ev.data.vertices],
                                [p.vertices[:] for p in ev.data.polygons])


def read(path):
    return json.loads(Path(path).read_text())


def write(path, data):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False, allow_nan=False) + '\n')
    return data
