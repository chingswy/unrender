"""Road stations in metres, +Y travel, +X right, Z gravity-up."""
from pathlib import Path
import json
import bpy
import numpy as np
from unrender.geometry.solids import Batch

CASE = Path(__file__).resolve().parents[1]
def read(path):
    return json.loads((CASE/path).read_text())
P = read('scene/layout.json')
START = P['near'] - P['length']
END = P['near'] + 2*P['length']
def grade(x,y):
    return P['bank']*x + P['grade']*y + P['road_offset']

def ground_batch():
    return Batch(transform=lambda v: (v[0], v[1], v[2]+grade(*v[:2])))

def cable_x(side,y):
    return P[side] + P[side+'_spread']*min(1., max(0., (y-P['near'])/P['length']))

def collection(name,parent):
    c=bpy.data.collections.new(name)
    parent.children.link(c)
    return c

def material(name,color):
    m=bpy.data.materials.new(name)
    m.diffuse_color=(*color,1)
    m.use_nodes=True
    bs=m.node_tree.nodes['Principled BSDF']
    bs.inputs['Base Color'].default_value=(*color,1)
    bs.inputs['Roughness'].default_value=.8
    return m

class Context:
    def __init__(self,scene):
        self.scene=scene
        self.root=collection('Bridge drive',scene.collection)
        self.groups={k:collection(k,self.root) for k in ('Roadway','Suspension','Fixtures','Traffic','Environment')}
        palette={'asphalt':(.050,.045,.055),'concrete':(.29,.27,.26),'tower':(.22,.20,.19),
                 'red':(.26,.041,.039),'blade':(.014,.056,.058),'steel':(.22,.23,.23),
                 'jacket':(.064,.059,.074),'rod':(.039,.036,.043),'rubber':(.016,.017,.021),
                 'glass':(.045,.074,.085),'sedan':(.032,.034,.042),'suv':(.16,.16,.17),
                 'truck':(.42,.38,.33),'tarp':(.045,.12,.29),'dark':(.030,.032,.038),
                 'amber':(.37,.18,.033),'green':(.015,.12,.078),'sea':(.19,.25,.31),
                 'white':(.72,.69,.65),'shoulder':(.58,.42,.26),'plate':(.12,.30,.19)}
        self.mats={k:material(k,v) for k,v in palette.items()}

    def group(self,name,parent):
        return collection(name,self.groups[parent])

def rect(x,y,z,w,d):
    return [(x+sx*w/2,y+sy*d/2,z) for sx,sy in [(-1,-1),(1,-1),(1,1),(-1,1)]]

def face_image(col,name,points,uv,image):
    mesh=bpy.data.meshes.new(name)
    mesh.from_pydata(points,[],[tuple(range(len(points)))])
    mesh.update()
    texcoords=mesh.uv_layers.new()
    texcoords.data.foreach_set('uv',np.array(uv,dtype='f').ravel())
    m=material(name,(1,1,1))
    tree=m.node_tree
    tex=tree.nodes.new('ShaderNodeTexImage')
    tex.image=bpy.data.images.load(str(CASE/image),check_existing=True)
    bs=tree.nodes['Principled BSDF']
    tree.links.new(tex.outputs['Color'],bs.inputs['Base Color'])
    tree.links.new(tex.outputs['Color'],bs.inputs['Emission Color'])
    bs.inputs['Emission Strength'].default_value=.60
    tree.links.new(tex.outputs['Alpha'],bs.inputs['Alpha'])
    obj=bpy.data.objects.new(name,mesh)
    col.objects.link(obj)
    mesh.materials.append(m)
    return obj
