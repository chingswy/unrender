"""Directional sky and two registered depths, adapted from demo_common.environment."""
import numpy as np
from unrender.environment import far
from scene import lights
from scene.layout import CASE, read, Batch

def build(ctx):
    scene=ctx.scene
    cfg=read('scene/data/environment.json')
    photo=read('scene/cameras.json')['photo']
    lights.weather(scene, cfg, photo, fitted=ctx.fitted_light)
    depth=cfg['depth']
    bank=read('scene/data/shoreline.json')
    srgb=np.array(bank['uncovered_srgb'])/255
    bank_color=np.where(srgb <= .04045, srgb/12.92, ((srgb+.055)/1.055)**2.4)
    surface=far.textured_material('Hazy bank',CASE/'assets/bridge/shoreline.png',
        air=(.38,.43,.53),extinction=cfg['haze']['beta'],capture_origin=np.array(photo['camera_to_world'])[:3,3],
        uncovered_color=bank_color)
    # The parapet hides the foot of the hill. Clamp the vertical lookup there
    # while preserving the photographed alpha windows along the horizon.
    tree=surface.node_tree
    tex=next(node for node in tree.nodes if node.type=='TEX_IMAGE')
    clamp=tree.nodes.new('ShaderNodeVectorMath')
    clamp.operation='MAXIMUM'
    clamp.inputs[1].default_value=(-1., .5/tex.image.size[1], 0.)
    tree.links.new(tree.nodes.new('ShaderNodeTexCoord').outputs['UV'], clamp.inputs[0])
    tree.links.new(clamp.outputs[0], tex.inputs['Vector'])
    uv=cfg['uv_bounds']
    hills=far.ridge(ctx.group('Hills','Environment'),'Ridge',photo,cfg['ridge'],depth,-92,
                    surface,foothill_m=depth*.08,rows=5,uv_bounds=bank['bounds'])
    shore=np.asarray(cfg['shore']).copy()
    shore[:,1]=np.maximum(shore[:,1],np.array(cfg['ridge'])[:,1]+2)
    city=far.plane(ctx.group('City','Environment'),'Shoreline and city',photo,
              [uv[0],min(shore[:,1]),uv[2],uv[3]-.5],depth*.87,surface,uv_bounds=bank['bounds'],top_edge=shore)
    sea=Batch()
    sea.box('Sea level','sea',-8000,8000,-7000,9500,-54,-52)
    return [hills,city,*sea.finish(ctx.group('Sea','Environment'),ctx.mats)]
