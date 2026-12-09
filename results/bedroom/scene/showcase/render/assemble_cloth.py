"""Bake Blender cloth on three neutral surfaces. Transport the registered cages before loft and shading."""
from pathlib import Path

import bpy
import numpy as np
from unrender.shots.cloth import animate_poses, guided_cloth, interpolate, surface_binding

from unrender.shots.motion import span
from assemble_garments import SewingPattern, smoothstep

COUNT = 100
SETTLE = (77, 90)
FLIGHTS = {'cardigan': (22, 39, (1.49, .11, -.32)),
           'overshirt': (40, 57, (1.57, .11, -.22))}
DUVET_CONTACT = 21
GARMENT_SETTLE = (69,83)
OBJECTS = {'duvet': 'Duvet with foot drop', 'cardigan': 'Long folded knit', 'overshirt': 'Jacket body'}
ACCESSORIES = {'duvet': 'Folded foot label', 'overshirt': 'Cuff button'}


def coords(obj):
    xyz = np.empty((len(obj.data.vertices), 3), np.float32)
    obj.data.vertices.foreach_get('co', xyz.ravel())
    return xyz


def world(obj, xyz):
    m = np.array(obj.matrix_world)
    return xyz @ m[:3, :3].T + m[:3, 3]


def local_delta(obj, delta):
    return delta @ np.array(obj.matrix_world.inverted().to_3x3()).T


def mesh_object(name, xyz, faces, collection):
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(xyz, [], faces)
    mesh.update()
    obj = bpy.data.objects.new(name, mesh)
    collection.objects.link(obj)
    return obj


def garment_proxy(obj, opened=None):
    """Collapse the single sewn ply, before thickness and subdivision, retaining peg weights."""
    copy = obj.copy()
    copy.data = obj.data.copy()
    obj.users_collection[0].objects.link(copy)
    copy.modifiers.clear()
    if opened is not None:
        copy.data.vertices.foreach_set('co',np.asarray(local_delta(obj,opened-np.array(obj.matrix_world.translation)),np.float32).ravel())
        copy.data.update()
    dec = copy.modifiers.new('Simplify neutral ply', 'DECIMATE')
    dec.ratio = .33
    dec.use_collapse_triangulate = True
    dg = bpy.context.evaluated_depsgraph_get()
    ev = copy.evaluated_get(dg)
    pts = world(ev, coords(ev))
    mesh = ev.data
    mesh.calc_loop_triangles()
    faces = np.array([t.vertices[:] for t in mesh.loop_triangles])
    peg = copy.vertex_groups['Peg contact'].index
    pins = np.array([any(g.group == peg and g.weight > .4 for g in v.groups) for v in mesh.vertices])
    if pins.sum() < 3:
        raise ValueError(f'{obj.name} lost its collar strip')
    data = copy.data
    bpy.data.objects.remove(copy, do_unlink=True)
    bpy.data.meshes.remove(data)
    return pts, faces, pins


def collision_set(scene, name, obstacles, gap):
    col = bpy.data.collections.new(name)
    scene.collection.children.link(col)
    for ob in obstacles:
        col.objects.link(ob)
        if not any(m.type == 'COLLISION' for m in ob.modifiers):
            ob.modifiers.new(name, 'COLLISION')
        ob.collision.thickness_outer = gap
    return col


class GarmentRig:
    def __init__(self,scene,groups):
        right = np.array(scene.camera.matrix_world.col[0][:3])
        right[2] = 0
        right /= np.linalg.norm(right)
        front = np.cross(right,[0,0,1])
        pieces,triangles,weights,guides = [],[],[],[]
        self.parts = []
        for key,flight in FLIGHTS.items():
            ob = scene.objects[OBJECTS[key]]
            pattern = SewingPattern(key,world(ob,coords(ob)),right,front)
            dense = np.array([pattern.guide(f,flight) for f in range(COUNT)])
            xyz,faces,peg = garment_proxy(ob,pattern.open)
            ob.data.calc_loop_triangles()
            source_tri = np.array([t.vertices[:] for t in ob.data.loop_triangles])
            proxy_to_dense = surface_binding(xyz,faces,pattern.open)
            dense_to_proxy = surface_binding(pattern.open,source_tri,xyz)
            # Transfer guide displacements on the opened pattern, where sleeves,
            # front bands and adjacent folds occupy distinct surfaces.
            goal = np.array([xyz+interpolate(points-pattern.open,dense_to_proxy) for points in dense])
            height = xyz[:,2]-pattern.pivot[2]
            w = .47+.36*smoothstep((height+.36)/.30)
            w[peg] = 1
            start = sum(len(v) for v in pieces)
            self.parts.append((ob,pattern,dense,proxy_to_dense,slice(start,start+len(xyz))))
            pieces.append(xyz)
            guides.append(goal)
            weights.extend(w)
            triangles.extend(faces+start)
            if key=='overshirt':
                self.button = scene.objects[ACCESSORIES[key]]
                # A rigid button is stitched to the distal cuff at a single triangle.
                cuff = set(pattern.rings[0][-4:].ravel())
                cuff_faces = np.array([face for face in source_tri if all(v in cuff for v in face)])
                self.button_rest = world(self.button,coords(self.button))
                self.button_tri,self.button_bary = surface_binding(pattern.registered,cuff_faces,
                                                                  self.button_rest.mean(axis=0,keepdims=True))
        self.guide = np.concatenate(guides,axis=1)
        self.obj = mesh_object('Garments / open sewn plies',np.vstack(pieces),triangles,scene.collection)
        animate_poses(self.obj,self.guide)
        rack = [o for o in groups['rack'].objects if o.name.startswith(('Peg','Pole','Socket','Weighted plinth'))]
        col = collision_set(scene,'Rack hardware contacts',rack,.002)
        guided_cloth(self.obj, weights, col, frames=COUNT, mass=.032, bend=18, air=7, gap=.0025,
                     quality=11, stretch=260, shear=135, bending_damping=8)

    def displacements(self,xyz,f):
        a,b = GARMENT_SETTLE
        blend = 1-span(f, a, b)
        residual = xyz-self.guide[f]
        result = {}
        for ob,pattern,dense,mapping,sl in self.parts:
            after = max(0,(f-FLIGHTS[pattern.key][1])/30)
            # Retain the fabric billow and sleeve lag. As the parked fabric settles,
            # dissipate the remaining collision deflection around the surveyed hang.
            decay = max(0,after-.22)*5.3
            delta = interpolate(residual[sl],mapping)*(.81*(1+decay)*np.exp(-decay))
            points = pattern.registered+(dense[f]+delta-pattern.registered)*blend
            pattern.limit_sleeves(points)
            result[ob.name] = local_delta(ob,points-pattern.registered)
            if pattern.key=='overshirt':
                tri = self.button_tri[0]
                def basis(v):
                    a = v[1]-v[0]
                    a /= np.linalg.norm(a)
                    n = np.cross(a,v[2]-v[0])
                    n /= np.linalg.norm(n)
                    return np.stack([a,np.cross(n,a),n])
                registered,now = pattern.registered[tri],points[tri]
                pivot = self.button_bary[0] @ registered
                center = self.button_bary[0] @ now
                moved = (self.button_rest-pivot) @ basis(registered).T @ basis(now)+center
                result[self.button.name] = local_delta(self.button,moved-self.button_rest)*float(blend>0)
        return result


def setup_duvet(scene, groups):
    ob = scene.objects[OBJECTS['duvet']]
    original = coords(ob)
    lattice = original.reshape(73,57,3)
    # Preserve the four courses around the U-turn, where a coarse stride could
    # otherwise join opposite faces of the fold or put its reverse on the wrong ply.
    rows = np.r_[np.arange(0,52,2), np.arange(52,57), np.arange(58,73,2)]
    cols = np.arange(0,57,2)
    local = lattice[rows[:,None], cols].reshape(-1,3)
    pts = world(ob,local)
    n = len(cols)
    faces = [(j*n+i,j*n+i+1,(j+1)*n+i+1,(j+1)*n+i)
             for j in range(len(rows)-1) for i in range(n-1)]
    obj = mesh_object('Duvet / folded neutral ply', pts, faces, scene.collection)
    # The UVs store the dimensions of the flat cutting pattern before the authored drape.
    uv = np.empty((len(ob.data.loops),2),np.float32)
    ob.data.uv_layers['Blanket pattern'].data.foreach_get('uv',uv.ravel())
    loop_ids = np.empty(len(uv),np.int32)
    ob.data.loops.foreach_get('vertex_index',loop_ids)
    flat = np.zeros((len(original),2))
    flat[loop_ids] = uv*[1.90,2.0]-[.95,1.08]
    x,y = flat.reshape(73,57,2)[rows[:,None],cols].reshape(-1,2).T
    # Only the head seam under the pillows is tucked. Route the raised fold
    # around the far (camera-right) side of the bed, so the visible leading edge
    # is overhead while the tether stays below the cushions.
    run = np.clip((.70-y)/1.47,0,1)
    top = smoothstep(run)
    flap = np.broadcast_to(rows[:,None]>54,(len(rows),n)).ravel()
    lift = local.copy()
    lift[:,2] += top*(1.46+.10*np.sin(3*x+y)+.065*x+(.38-local[:,2])*.9)
    lift[:,1] += .52*top
    lift[:,0] += (.52+.37*(1-x))*np.sin(np.pi*run)**.7
    # Fold the outer corner under the near pillow; retain its original tucked seam.
    near = (1-smoothstep((.62-y)/.34))*smoothstep((-.31-x)/.40)
    lift[:,0] += near*.66
    lift[:,1] += near*.04
    lift[:,2] += .028*flap*np.sin(np.pi*run)
    release = lift-local
    # Quadratic drag approaches terminal velocity. The centre keeps its air
    # pocket slightly longer than the nearest edge, sending contact across the bed.
    edge = np.clip(np.abs(x)/.90,0,1)
    landing = DUVET_CONTACT+.8*np.sin(2*x)-1.6*edge
    def fall(t):
        return t-0.37*(1-np.exp(-t/.37))
    guides = []
    for f in range(COUNT):
        q = np.clip(fall(f/30)/fall(landing/30),0,1)
        air = 1-q
        pose = local+release*air[:,None]
        # The bridge to the tucked seam stays outside the right edge as the
        # airborne foot comes into view; it spreads into the bed on approach.
        pose[:,0] += near*.66*(q-smoothstep((f-12)/16))
        pose[:,0] += .22*np.sin(np.pi*q)*np.sin(np.pi*run)
        pose[:,2] += (.11*(1-edge**2)*np.sin(np.pi*q) +
                      .042*edge*np.sin(5*x-5*y+f*.44)*np.sin(np.pi*q))*top
        age = f-landing-2.5*(y+.75)-2.2*(x+.45)
        ripple = np.maximum(0,age)
        pose[:,2] += .067*top*np.sin(.62*ripple)*np.exp(-.16*ripple)
        guides.append(world(ob,pose))
    animate_poses(obj,guides)
    tuck = smoothstep((y-.48)/.15)*smoothstep((.63-np.abs(x))/.15)
    weights = .53+.47*tuck
    col = collision_set(scene,'Bed contacts',[o for o in groups['bed'].objects if
                        o.name.startswith(('Mattress','Pillow','Headboard','Upholstered rails'))],.003)
    guided_cloth(obj, weights, col, frames=COUNT, mass=.048, bend=2.3, air=8, gap=.0045,
                 quality=11, stretch=85, shear=40, bending_damping=3.5)
    # Bind by course and wale, ensuring both sides of the folded end stay distinct.
    jj,ii = np.indices((73,57))
    j = np.clip(np.searchsorted(rows,jj,side='right')-1,0,len(rows)-2)
    i = np.minimum(ii//2,n-2)
    u,v = (ii-cols[i])/2, (jj-rows[j])/(rows[j+1]-rows[j])
    ids = np.stack([j*n+i,j*n+i+1,(j+1)*n+i,(j+1)*n+i+1],axis=-1)
    bary = np.stack([(1-u)*(1-v),u*(1-v),(1-u)*v,u*v],axis=-1)
    tab = scene.objects[ACCESSORIES['duvet']]
    # The tag is stitched to the first course at 5/48 and 5.76/48 across the bed.
    t = np.array([5,5.76,5.76,5])/48*(n-1)
    indices = np.stack([t.astype(int),t.astype(int)+1],axis=1)
    fraction = t%1
    maps = {ob.name:(ids.reshape(-1,4),bary.reshape(-1,4)),
            tab.name:(indices,np.stack([1-fraction,fraction],axis=1))}
    print('Duvet proxy vertex count',len(pts),flush=True)
    return obj,pts,maps


def bake(scene, groups, path):
    path = Path(path)
    path.parent.mkdir(parents=True,exist_ok=True)
    coats = GarmentRig(scene,groups)
    quilt,quilt_rest,bindings = setup_duvet(scene,groups)
    cache = {}
    proxies = {coats.obj.name:[],quilt.name:[]}
    for f in range(COUNT):
        scene.frame_set(f+1)
        dg = bpy.context.evaluated_depsgraph_get()
        cloth_xyz = coords(coats.obj.evaluated_get(dg))
        quilt_xyz = coords(quilt.evaluated_get(dg))
        for ob,xyz in ((coats.obj,cloth_xyz),(quilt,quilt_xyz)):
            if not np.isfinite(xyz).all() or np.max(np.abs(xyz))>10:
                raise RuntimeError(f'Unstable simulation on {ob.name} at {f}')
            proxies[ob.name].append(xyz)
        blend = 1-span(f, *SETTLE)
        displacements = coats.displacements(cloth_xyz,f)
        age = max(0.,(f-DUVET_CONTACT-4)/30)*3.
        net = (quilt_xyz-quilt_rest)*((1+age)*np.exp(-age)*blend)
        for name,binding in bindings.items():
            displacements[name] = local_delta(scene.objects[name],interpolate(net,binding))
        for name,delta in displacements.items():
            cache.setdefault(name,[]).append(delta)
        if f%10==0:
            print(f'Baked frame {f}',flush=True)
    for output,data in [(path.with_name('proxies.npz'),proxies),(path,cache)]:
        tmp = output.with_suffix('.tmp.npz')
        np.savez_compressed(tmp,**{k:np.asarray(v,np.float32) for k,v in data.items()})
        tmp.replace(output)
