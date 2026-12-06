"""Environment shared by the two maintenance proofs. Scene camera coordinates come from each survey."""
import json
import math
from pathlib import Path

import bpy
import numpy as np
from unrender.environment import sky, far, water
from unrender.geometry.solids import Batch
from scene.lake.sky_mapping import register_world, register_shore

TASK=Path(__file__).resolve().parent
FPS=12
PERIOD=4*FPS

def principled(name,color,rough=.7):
    mat=bpy.data.materials.new(name)
    mat.use_nodes=True
    bs=mat.node_tree.nodes.get('Principled BSDF')
    bs.inputs['Base Color'].default_value=(*color,1)
    bs.inputs['Roughness'].default_value=rough
    return mat

def environment(scene, folder, *, lake, upto=None, sky_extension=None):
    case=folder.parents[1]
    assets=case/'scene/data/lake'
    textures=case/'assets'
    spec=json.loads((case/'scene/cameras.json').read_text())['photo']
    cfg=json.loads((assets/'survey.json').read_text())
    scene.render.fps=FPS
    scene.frame_start,scene.frame_end=1,PERIOD
    scene.view_settings.view_transform='Standard'
    scene.cycles.use_denoising=True
    scene.cycles.max_bounces=4
    scene.cycles.diffuse_bounces=1
    scene.cycles.glossy_bounces=2
    scene.cycles.transmission_bounces=2
    scene.cycles.transparent_max_bounces=2
    scene.cycles.sample_clamp_indirect=3
    scene.render.film_transparent=False
    # A neutral diffuse fill and the soft sun are fitted independently of the visible panorama.
    fit=assets/'daylight.json'
    fill,sun=1.,1.
    if fit.exists():
        weights=json.loads(fit.read_text())
        gains=dict(zip(weights['names'],weights['effective_multipliers']))
        fill,sun=gains['fill'],gains['sun']
    sky_spec=sky.guarded_camera(spec,150)
    sky.world(scene,sky_spec,textures/'sky.png',sky_extension or textures/'lakeside-sky.jpg',
              tint=(1,1,1) if sky_extension else cfg['tint'],
              yaw=cfg['yaw'],fill=fill,extension_peak=1.35,fill_color=cfg['fill_color'])
    register_world(scene, 150)
    sky.sun(scene,cfg['sun'],cfg['angle'],sun)
    if upto=='base':
        return cfg
    d=cfg['depth']
    extinction=cfg['haze']['beta']
    ridge=far.textured_material('Atmospheric ridge',textures/'distant.png',air=(.38,.43,.53),
                                extinction=extinction,capture_origin=np.array(spec['camera_to_world'])[:3,3])
    register_shore(ridge, 1000, 340)
    foot=-4 if lake else -92
    far.ridge(scene.collection,'Ridge and foothills',spec,cfg['ridge'],d,foot,ridge,
              foothill_m=d*.08,rows=5,uv_bounds=cfg['uv_bounds'],preserve_columns=not lake)
    shore=far.textured_material('Town and shore',textures/'distant.png',air=(.38,.43,.53),
                                extinction=extinction,capture_origin=np.array(spec['camera_to_world'])[:3,3])
    register_shore(shore, 1000, 340)
    bounds=cfg['uv_bounds']
    top=min(p[1] for p in cfg['shore'])
    top_edge=None
    if not lake:
        top_edge=np.array(cfg['shore'])
        top_edge[:,1]=np.maximum(top_edge[:,1],np.array(cfg['ridge'])[:,1]+2)
    far.plane(scene.collection,'Far shoreline',spec,[bounds[0],top,bounds[2],bounds[3]-.5],
              d*.87,shore,uv_bounds=bounds,top_edge=top_edge)
    if upto=='light':
        return cfg
    wl=cfg['wave']['wavelength_m']; ang=cfg['wave']['direction_rad']
    broad=[water.wave(k,ang+da,a,n,off) for k,da,a,n,off in
           [(1.8,.1,.009,3,1.2),(2.6,1.0,.010,3,2.1),(1.25,-.69,.007,4,.3)]]
    z=0 if lake else -52
    if lake:
        import lake_water
        mat=lake_water.material(assets,PERIOD)
        lake_water.bank_reflection(scene.collection)
        lake_water.reflection_range(scene)
    else:
        ripples=[]
        for ratio,da,slope,phase in [(1,0,.021,.3),(.78,.36,.019,1.6),(1.32,-.62,.017,2.1),
                                      (1.85,.94,.017,3.2),(.48,-.9,.012,.6),(.63,1.4,.013,5.1),
                                      (2.7,-.72,.02,4.4)]:
            length=wl*ratio
            cycles=max(1,round(4*math.sqrt(9.81/(2*math.pi*length))))
            ripples.append(water.wave(length,ang+da,slope*length*.62,cycles,phase))
        mat=water.material('Wind chop',ripples,period_frames=PERIOD,near=cfg['near'],far=cfg['far'],
                           depth_length_m=20,transmission=.83,roughness=cfg['glint']['roughness'])
    def axis(lo,hi,step):
        return np.r_[-6000,-1000,-200,lo-12,np.arange(lo,hi,step),hi,hi+15,160,750,4500,8000]
    xs,ys=axis(-20,20,.25),axis(-7,36,.25)
    if lake:
        broad=lake_water.gravity_waves(assets)
        xs=np.r_[-6000,-600,-140,np.arange(-72,72.01,.36),140,600,6000]
        ys=np.r_[-6000,-160,-30,np.arange(-7,142,.28),165,225,750,4500,8000]
    water.surface(scene.collection,'Water surface',xs,ys,broad,mat,
                  period_frames=PERIOD,level=z,wave_coordinates=lake_water.wave_coordinates if lake else None)
    ground=Batch()
    bed=principled('Submerged bed',cfg['near'] if lake else (.05,.09,.14))
    ground.box('Bed','bed',-6200,6200,-6000,8100,z-3.8,z-3.4)
    ground.finish(scene.collection,{'bed':bed})
    return cfg

def light_sources(scene):
    fill=scene.world.node_tree.nodes['Sky fill'].inputs['Strength']
    sun=next(obj.data for obj in scene.objects if obj.type=='LIGHT' and obj.data.type=='SUN')
    return {'fill':(fill,1.),'sun':(sun,1.)}
