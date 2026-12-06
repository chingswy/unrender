"""Create Blender mesh objects from indexed faces and link them into collections."""
import bpy


def mesh_object(collection, name, vertices, faces, *, smooth=False, mesh_name=None):
    """Create a mesh from indexed faces and optionally link it into a collection."""
    mesh = bpy.data.meshes.new(mesh_name or name)
    mesh.from_pydata(vertices, [], faces)
    mesh.update()
    if smooth:
        mesh.polygons.foreach_set('use_smooth', [True] * len(mesh.polygons))
    obj = bpy.data.objects.new(name, mesh)
    if collection is not None:
        collection.objects.link(obj)
    return obj
