"""The packed same-photo lake demo, extended in azimuth beyond its measured ridge."""
import math
import numpy as np
import bpy
from unrender.core.projection import project
from scene.layout import CASE, PHOTO
from scene.lake import demo_common

def horizon_wings(scene,cfg):
    # Carry each exposed end column around the out-of-frame horizon. The shared back
    # column closes at -Y. Crest relief is inferred; the calibrated central strip is intact.
    ridge=scene.objects['Ridge and foothills']
    shore=scene.objects['Far shoreline']
    count=len(cfg['ridge'])
    bounds=cfg['uv_bounds']
    def extend(name,source,edge,other,side,is_town):
        ends=np.array(edge)
        angles=np.arctan2(ends[:,0],ends[:,1])
        other=np.array(other)
        verts=[];uvs=[];faces=[]
        rings=241
        for j in range(rings):
            t=j/(rings-1)
            smooth=t*t*(3-2*t)
            q=angles+side*(math.pi-side*angles)*t
            radii=np.hypot(ends[:,0],ends[:,1])*(1-smooth)+smooth*(
                np.hypot(ends[:,0],ends[:,1])+np.hypot(other[:,0],other[:,1]))/2
            z=ends[:,2]+smooth*(other[:,2]-ends[:,2])/2
            coords=project(PHOTO,ends)
            # Travel through the surveyed landscape texture as azimuth changes. The
            # central camera keeps its own exact UVs. Adjacent end strips share a seam.
            columns=np.asarray(cfg['ridge'])
            lo,hi=columns[0,0],columns[-1,0]
            travel=(hi-lo)*2.8*t
            u=coords[0,0]-side*travel
            u=lo+(hi-lo)-abs(((u-lo)%(2*(hi-lo)))-(hi-lo))
            # At the back both extensions meet on the same source column.
            join=np.clip((t-.86)/.14,0,1)
            join=join*join*(3-2*join)
            u=(1-join)*u+join*(lo+hi)/2
            if not is_town:
                newtop=np.interp(u,columns[:,0],columns[:,1])
                elev=(687-newtop)/(687-coords[0,1])
                relief=(1-.42*smooth)*(1+.20*np.sin(4*q)*np.sin(math.pi*t))
                z+=np.maximum(z,0)*(elev*relief-1)
                coords[:,1]+=(newtop-coords[0,1])*np.linspace(1,0,len(edge))
            coords[:,0]=u
            verts.extend(np.column_stack((radii*np.sin(q),radii*np.cos(q),z)).tolist())
            uvs.extend([((u+.5-bounds[0])/(bounds[2]-bounds[0]),1-(v+.5-bounds[1])/(bounds[3]-bounds[1])) for u,v in coords])
            if j:
                k=j*len(edge)
                for i in range(len(edge)-1):
                    faces.append((k+i-len(edge),k+i,k+i+1,k+i+1-len(edge)))
        mesh=bpy.data.meshes.new(name)
        mesh.from_pydata(verts,[],faces);mesh.update()
        uv=mesh.uv_layers.new()
        uv.data.foreach_set('uv',np.float32([uvs[l.vertex_index] for l in mesh.loops]).ravel())
        obj=bpy.data.objects.new(name,mesh);scene.collection.objects.link(obj)
        mesh.materials.append(source.data.materials[0])
    for side in (-1,1):
        i=0 if side<0 else count-1
        far_i=count-1-i
        edge=[ridge.data.vertices[j*count+i].co[:] for j in range(6)]
        other=[ridge.data.vertices[j*count+far_i].co[:] for j in range(6)]
        extend('Unsurveyed ridge '+str(side),ridge,edge,other,side,False)
        inds=[0,1] if side<0 else [3,2]
        other=[3,2] if side<0 else [0,1]
        extend('Unsurveyed shoreline '+str(side),shore,[shore.data.vertices[j].co[:] for j in inds],
               [shore.data.vertices[j].co[:] for j in other],side,True)

def build(ctx):
    scene=ctx.scene
    before=set(scene.objects)
    cfg=demo_common.environment(scene,CASE/'scene/lake',lake=True,
            sky_extension=CASE/'assets/lakeside-sky.jpg' if ctx.finished else None)
    # The reflection proxy in the demo was a stand-in for these now visible reed clumps.
    bpy.data.objects.remove(scene.objects['Low bank reflection'],do_unlink=True)
    horizon_wings(scene,cfg)
    objs=list(set(scene.objects)-before)
    for obj in objs:
        if obj.type=='MESH':
            for c in list(obj.users_collection):c.objects.unlink(obj)
            ctx['Lake'].objects.link(obj)
    return objs
