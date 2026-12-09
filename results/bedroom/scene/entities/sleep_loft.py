"""Deterministic fill creases on the continuous, simulated duvet cover."""
import bpy
import numpy as np


def foot_creases(level,x,y):
    """Tapered compression folds measured in the cover's flat pattern, in metres."""
    # Four Bezier controls trace each crest through the near shoulder or down the fall.
    # Width and rise describe the cross-section, independent of the cloth weave.
    folds = [
        ((-.76,-.10),(-.68,-.026),(-.55,-.108),(-.39,-.14), .009,.013),
        ((-.75,-.31),(-.68,-.28),(-.60,-.204),(-.46,-.18), .008,.011),
        ((-.74,-.50),(-.62,-.54),(-.54,-.37),(-.39,-.27), .010,.015),
        ((-.74,-.60),(-.65,-.55),(-.56,-.50),(-.44,-.43), .006,.009),
        ((-.65,-.67),(-.55,-.67),(-.51,-.52),(-.41,-.52), .007,.012),
        ((-.59,-.90),(-.59,-.72),(-.52,-.72),(-.50,-.55), .007,.010),
        ((-.54,-.91),(-.54,-.75),(-.48,-.69),(-.45,-.59), .008,.013),
        ((-.51,-.65),(-.44,-.60),(-.33,-.57),(-.25,-.57), .009,.013),
        ((-.43,-.35),(-.38,-.32),(-.27,-.26),(-.17,-.24), .009,.012),
        ((-.37,-.59),(-.26,-.59),(-.24,-.36),(-.10,-.27), .009,.014),
        ((-.29,-.60),(-.23,-.54),(-.20,-.42),(-.10,-.39), .007,.010),
        ((-.46,-.93),(-.44,-.84),(-.43,-.78),(-.40,-.72), .009,.010),
        ((-.37,-.99),(-.32,-.90),(-.35,-.82),(-.37,-.79), .008,.010),
        ((-.30,-.97),(-.30,-.91),(-.34,-.88),(-.33,-.85), .006,.008),
        ((-.15,-.99),(-.16,-.91),(-.19,-.81),(-.26,-.79), .010,.012),
    ]
    for *controls,width,height in folds:
        points=np.array(controls)
        pad=4*width
        ix=np.searchsorted(x[0],[points[:,0].min()-pad,points[:,0].max()+pad])
        iy=np.searchsorted(y[:,0],[points[:,1].min()-pad,points[:,1].max()+pad])
        region=np.s_[iy[0]:iy[1],ix[0]:ix[1]]
        xx,yy=x[region],y[region]
        ridge=np.zeros_like(xx)
        t=np.linspace(0,1,31)[:,None]
        a,b,c,d=points
        path=(1-t)**3*a+3*(1-t)**2*t*b+3*(1-t)*t*t*c+t**3*d
        for j,(start,end) in enumerate(zip(path,path[1:])):
            dx,dy=end-start
            u=np.clip(((xx-start[0])*dx+(yy-start[1])*dy)/(dx*dx+dy*dy),0,1)
            rx,ry=xx-start[0]-u*dx,yy-start[1]-u*dy
            weight=np.sin(np.pi*(j+u)/(len(path)-1))
            sigma=.80*width*(.48+.52*weight)*np.where(dx*ry-dy*rx>0,1.55,1)
            crest=1.32*height*weight*np.exp(-.5*(rx*rx+ry*ry)/(sigma*sigma))
            np.maximum(ridge,crest,out=ridge)
        level[region]+=ridge


def add_fill(obj, body_end, turn_end, flat_uv):
    mesh = obj.data
    uv = mesh.uv_layers.new(name='Blanket pattern')
    for loop in mesh.loops:
        uv.data[loop.index].uv = flat_uv[loop.vertex_index]
    # Asymmetric ridges fan in from the hems. Each follows a curved line
    # across the cutting pattern and tapers at both ends like a compression fold.
    width,height = 480,560
    x,y = np.meshgrid(np.linspace(-.95,.95,width),np.linspace(-1.08,.92,height))
    level = np.zeros_like(x)
    rng=np.random.default_rng(3282)
    for flank in (-1,1):
        for anchor in np.linspace(-1,.80,20)+rng.uniform(-.044,.044,20):
            length=rng.uniform(.28,1.30)
            start=rng.uniform(-.95,-.65)
            p=(flank*x-start)/length
            span=np.sin(np.pi*np.clip(p,0,1))**.85
            slope=rng.uniform(-.45,.44)
            path=anchor+slope*(p-.4)+rng.uniform(-.15,.15)*np.sin(4*p+rng.uniform(0,6))
            offset=y-path
            sigma=rng.uniform(.010,.024)*(.45+.65*span)
            crest=np.exp(-.5*(offset/np.where(offset>0,sigma,1.75*sigma))**2)
            level += rng.uniform(.013,.029)*span*crest
    # Shorter ridges bunch where the dark turnback spills over the aisle-side edge.
    for anchor in np.linspace(.14,.78,11):
        length=rng.uniform(.25,.58)
        p=(x+.91)/length
        span=np.sin(np.pi*np.clip(p,0,1))
        path=anchor+rng.uniform(-.18,.15)*p+.029*np.sin(6*p+rng.uniform(0,6))
        level+=rng.uniform(.012,.025)*span*np.exp(-((y-path)/(.012+.013*span))**2)
    # One broader diagonal across the foot and a softer gathering at the head fold.
    level += .013*np.exp(-((y+.63+.28*x+.08*np.cos(4*x))/.051)**2)*np.exp(-((x+.23)/.63)**2)
    level *= 1-.85*np.clip((y-.48)/.13,0,1)*np.clip((.73-np.abs(x))/.22,0,1)
    foot_creases(level,x,y)
    # Fewer gathers cross the foot hem than the upper shoulder. Unequal
    # taper lengths keep areas of taut fabric between the folds.
    foot_rng=np.random.default_rng(904)
    for anchor in np.linspace(-.82,.83,14)+foot_rng.uniform(-.033,.033,14):
        length=foot_rng.uniform(.16,.37)
        t=(y+1.085)/length
        span=np.sin(np.pi*np.clip(t,0,1))
        path=anchor+foot_rng.uniform(-.14,.14)*t+.010*np.sin(6*t+foot_rng.uniform(0,6))
        d=x-path
        sigma=foot_rng.uniform(.007,.012)*(.65+.35*span)
        level+=foot_rng.uniform(.005,.013)*span*np.exp(-.5*(d/np.where(d<0,sigma,1.50*sigma))**2)
    rgba=np.ones((height,width,4),dtype=np.float32)
    rgba[:,:,:3]=np.minimum(level,.047)[:,:,None]/.050
    img=bpy.data.images.new('Duvet fill height in pattern space',width,height,float_buffer=True)
    img.colorspace_settings.name='Non-Color'
    img.pixels.foreach_set(rgba.ravel())
    img.pack()
    texture=bpy.data.textures.new('Duvet cover loft','IMAGE')
    texture.image=img
    texture.extension='EXTEND'
    for name,lo,hi,strength in [('Face loft',0,body_end,.050),('Turnback loft',turn_end,len(mesh.vertices),-.050)]:
        g=obj.vertex_groups.new(name=name)
        g.add(list(range(lo,hi)),1,'REPLACE')
        mod=obj.modifiers.new(name,'DISPLACE')
        mod.texture=texture
        mod.texture_coords='UV'
        mod.uv_layer=uv.name
        mod.vertex_group=g.name
        mod.mid_level=0
        mod.strength=strength


def support_lining(obj, mattress):
    """Seat the lower ticking on the evaluated mattress under the filled upper face."""
    group=bpy.data.node_groups.new('Duvet underside contact','GeometryNodeTree')
    for direction in ('INPUT','OUTPUT'):
        group.interface.new_socket(name='Geometry',in_out=direction,socket_type='NodeSocketGeometry')
    nodes,links=group.nodes,group.links
    before=nodes.new('NodeGroupInput')
    after=nodes.new('NodeGroupOutput')
    def connect(value,target):
        if isinstance(value,bpy.types.NodeSocket): links.new(value,target)
        else: target.default_value=value
    def scalar(op,a,b):
        node=nodes.new('ShaderNodeMath');node.operation=op
        connect(a,node.inputs[0]);connect(b,node.inputs[1])
        return node.outputs[0]
    def axis_z(vector):
        node=nodes.new('ShaderNodeSeparateXYZ');links.new(vector,node.inputs[0])
        return node.outputs['Z']
    info=nodes.new('GeometryNodeObjectInfo')
    info.transform_space='RELATIVE'
    info.inputs['Object'].default_value=mattress
    pos=nodes.new('GeometryNodeInputPosition').outputs[0]
    normal=nodes.new('GeometryNodeInputNormal').outputs[0]
    origin=nodes.new('ShaderNodeVectorMath')
    origin.operation='ADD';links.new(pos,origin.inputs[0]);origin.inputs[1].default_value=(0,0,.04)
    ray=nodes.new('GeometryNodeRaycast')
    links.new(info.outputs['Geometry'],ray.inputs['Target Geometry'])
    links.new(origin.outputs[0],ray.inputs['Source Position'])
    ray.inputs['Ray Direction'].default_value=(0,0,-1)
    ray.inputs['Ray Length'].default_value=.099
    weight=nodes.new('GeometryNodeInputNamedAttribute')
    weight.data_type='FLOAT';weight.inputs['Name'].default_value='Face loft'
    # Pin the underside over horizontal mattress areas. Release the constraint
    # smoothly as the cloth rolls over an edge and the surface normals rotate.
    slope=scalar('SUBTRACT',scalar('MULTIPLY',axis_z(normal),-1),.36)
    slope=scalar('MINIMUM',1,scalar('MAXIMUM',0,scalar('DIVIDE',slope,.50)))
    near=scalar('MULTIPLY',ray.outputs['Is Hit'],scalar('GREATER_THAN',axis_z(ray.outputs['Hit Normal']),.55))
    mix=scalar('MULTIPLY',near,scalar('MULTIPLY',slope,weight.outputs['Attribute']))
    dz=scalar('ADD',scalar('SUBTRACT',axis_z(ray.outputs['Hit Position']),axis_z(pos)),.0004)
    offset=nodes.new('ShaderNodeCombineXYZ')
    links.new(scalar('MULTIPLY',mix,dz),offset.inputs['Z'])
    move=nodes.new('GeometryNodeSetPosition')
    links.new(before.outputs['Geometry'],move.inputs['Geometry'])
    links.new(offset.outputs[0],move.inputs['Offset'])
    links.new(move.outputs['Geometry'],after.inputs['Geometry'])
    mod=obj.modifiers.new('Fit duvet lining to mattress','NODES')
    mod.node_group=group
