"""Lake material calibration and the reflected silhouette of the bank beside the near-water sample."""
import json,math
import bpy
import numpy as np
from unrender.environment import water

def material(assets,period):
    survey=json.loads((assets/'water-spectrum.json').read_text())
    cells=survey['cells']+[c for c in survey['mid_cells'] if c['band_m'][0]<1.25]
    rng=np.random.default_rng(311)
    ripples=[]
    # Render-to-photo PSD residual, measured after reprojection at working resolution.
    transfer={.03:1.16,.062:.90,.115:.93,.215:1.26,.36:1.36}
    for cell in cells:
        length=cell['wavelength_m']
        angle=cell['direction_rad']
        # The still determines the normal axis. Pick travel predominantly into +Y.
        cycles=max(1,round(4*math.sqrt(9.81/(math.tau*length))))
        group_slope=.32 if cell in survey['cells'] else .15
        slope=group_slope*math.sqrt(2*cell['power'])*transfer.get(cell['band_m'][0],1)
        ripples.append(water.wave(length,angle,slope*length/math.tau,cycles,rng.uniform(0,math.tau)))
    return water.material('Lake wind chop',ripples,period_frames=period,
                          near=(.067,.069,.025),far=(.26,.299,.335),
                          shore_xy=(0,6.1),depth_length_m=32,
                          tint_stops=[(.26,(.226,.245,.222))],
                          transmission=.54,roughness=.095,roughness_range=(.052,.155),gust_scale_m=.86,phase_warp_m=.39)

def bank_reflection(collection):
    # Low vegetation just beyond the surveyed near patch. Its reflection breaks up the sky
    # on downwind facets. The moving camera sees only the outdoor environment study.
    rng=np.random.default_rng(891)
    xs=np.linspace(.65,12,240)
    verts=[];faces=[]
    for i,x in enumerate(xs):
        y=6.92+.26*math.sin(x*1.56)
        edge=min(1,(x-.65)*1.45)
        top=(.565+.13*math.sin(x*3.1)+.09*math.sin(x*7.2)+.095*rng.random())*edge
        verts.extend([(x,y,-.16),(x,y,top)])
        if i:faces.append((2*i-2,2*i,2*i+1,2*i-1))
    mesh=bpy.data.meshes.new('Low bank reflection')
    mesh.from_pydata(verts,[],faces)
    obj=bpy.data.objects.new('Low bank reflection',mesh)
    collection.objects.link(obj)
    obj.visible_camera=False
    obj.visible_diffuse=False
    obj.visible_shadow=False
    obj.visible_transmission=False
    mat=bpy.data.materials.new('Bank reflection olive')
    mat.use_nodes=True
    p=mat.node_tree.nodes['Principled BSDF']
    p.inputs['Base Color'].default_value=(.009,.012,.005,1)
    p.inputs['Roughness'].default_value=.91
    tree=mat.node_tree
    path=tree.nodes.new('ShaderNodeLightPath')
    fade=tree.nodes.new('ShaderNodeMapRange')
    fade.interpolation_type='SMOOTHERSTEP'
    fade.inputs['From Min'].default_value=.10
    fade.inputs['From Max'].default_value=2.2
    tree.links.new(path.outputs['Ray Length'],fade.inputs['Value'])
    split=tree.nodes.new('ShaderNodeMixShader')
    clear=tree.nodes.new('ShaderNodeBsdfTransparent')
    tree.links.new(fade.outputs[0],split.inputs[0])
    tree.links.new(clear.outputs[0],split.inputs[1])
    tree.links.new(p.outputs[0],split.inputs[2])
    tree.links.new(split.outputs[0],tree.nodes['Material Output'].inputs[0])
    mesh.materials.append(mat)


def reflection_range(scene):
    # The display-referred phone sky clips the radiance of sunlit cloud highlights.
    # Retain its photographed background while recovering this shoulder in glossy rays.
    tree=scene.world.node_tree
    world=tree.nodes['Visible sky']
    sky=world.inputs['Color'].links[0].from_socket
    grey=tree.nodes.new('ShaderNodeRGBToBW')
    tree.links.new(sky,grey.inputs[0])
    shoulder=tree.nodes.new('ShaderNodeMapRange')
    shoulder.interpolation_type='SMOOTHSTEP'
    shoulder.inputs['From Min'].default_value=.44
    shoulder.inputs['From Max'].default_value=.93
    shoulder.inputs['To Max'].default_value=4.6
    tree.links.new(grey.outputs[0],shoulder.inputs[0])
    amount=tree.nodes.new('ShaderNodeMath')
    amount.operation='MULTIPLY_ADD'
    amount.inputs[2].default_value=1
    path=tree.nodes.new('ShaderNodeLightPath')
    tree.links.new(path.outputs['Is Glossy Ray'],amount.inputs[0])
    tree.links.new(shoulder.outputs[0],amount.inputs[1])
    tree.links.new(amount.outputs[0],world.inputs['Strength'])

def gravity_waves(assets):
    """Resolve the longest measured middle-water directions on the mesh for grazing reflections."""
    cells=json.loads((assets/'water-spectrum.json').read_text())['mid_cells']
    modes=[c for c in cells if c['band_m'][0]>=1.25]
    total=sum(c['power'] for c in modes)
    return [water.wave(c['wavelength_m'],c['direction_rad'],
                       .095*math.sqrt(2*c['power']/total)*c['wavelength_m']/math.tau,
                       round(4*math.sqrt(9.81/(math.tau*c['wavelength_m']))),i*2.39996)
            for i,c in enumerate(modes)]

def wave_coordinates(x,y):
    """Smoothly bend gravity-wave fronts over several independent fetch patches in world metres."""
    def field(x,y,seed):
        ix,iy=np.floor(x),np.floor(y)
        u,v=x-ix,y-iy
        u=u*u*(3-2*u)
        v=v*v*(3-2*v)
        def value(dx,dy):
            t=np.sin((ix+dx)*127.1+(iy+dy)*311.7+seed)*43758.5453
            return t-np.floor(t)-.5
        return (1-v)*((1-u)*value(0,0)+u*value(1,0))+v*((1-u)*value(0,1)+u*value(1,1))
    return (x+2.2*field(x/3.6,y/3.6,11)+2.9*field(x/9,y/9,80),
            y+2.2*field(x/3.6,y/3.6,79)+2.9*field(x/9,y/9,21))
