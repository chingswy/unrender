"""Body stampings, glazing and wheel assemblies in wheelbase coordinates (+Y forward)."""
import math

import bpy
import numpy as np
from unrender.geometry import quad
from unrender.core.objects import mesh_object
from scene.layout import Batch


def wheel_mesh(col, mats, radius, commercial, simple):
    """Rounded tread shoulders, a recessed wheel barrel and a radial face on the outboard side."""
    width = .21 if commercial else .195
    tread = [(x * width, r * radius) for x, r in
             [(-.50,.69),(-.51,.83),(-.46,.94),(-.34,1),(.34,1),(.46,.94),(.51,.83),(.50,.69)]]
    if simple:
        tread=[(-width*.48,radius*.89),(-width*.32,radius),(width*.32,radius),(width*.48,radius*.89)]
    n = 32 if simple else 48
    rings = [[(x, r*math.sin(i*math.tau/n), r*math.cos(i*math.tau/n))
              for i in range(n)] for x,r in tread]
    tyre = quad.skin(col, 'Tyre', rings, loop=not simple, levels=0, material=mats['rubber'])
    tyre['tyre_radius'] = radius
    b = Batch()
    def disk(name, mat, x0, x1, r):
        b.rod(name, mat, (x0,0,0), (x1,0,0), r, 24)
    if simple:
        disk('Wheel face','steel',width*.46,width*.49,radius*.54)
        for obj in b.finish(col,mats):
            obj.parent=tyre
        return tyre
    disk('Wheel barrel','dark',-width*.48,width*.40,radius*.72)
    disk('Hub boss','steel',width*.39,width*.53,radius*.21)
    # The outer rim lip connects the spokes to the bead seat.
    lip=[]
    for xx,rr in ((.425,.655),(.448,.646),(.497,.677),(.484,.714),(.432,.717)):
        lip.append([(width*xx,radius*rr*math.sin(i*math.tau/n),radius*rr*math.cos(i*math.tau/n))
                    for i in range(n)])
    rim=quad.skin(col,'Rolled rim lip',lip,loop=True,levels=0,material=mats['steel'])
    rim.parent=tyre
    for j in range(6 if commercial else 10):
        angle=j*math.tau/(6 if commercial else 10)
        def point(r,a):
            return (radius*r*math.sin(a),radius*r*math.cos(a))
        yz=[point(.18,angle-.28),point(.69,angle+.03),point(.69,angle+.22),point(.18,angle+.28)]
        b.prism_x('Pressed wheel spokes' if commercial else 'Alloy spokes','steel',width*.40,width*.47,yz)
    for obj in b.finish(col,mats):
        obj.parent=tyre
    return tyre


def wheels(col,mats,rig,wheelbase,width,radius,commercial,simple):
    master=wheel_mesh(col,mats,radius,commercial,simple)
    hardware=list(master.children)
    for i,(side,axle) in enumerate((s,y) for s in (-1,1) for y in (-1,1)):
        tyre=master if i==0 else master.copy()
        if i:
            col.objects.link(tyre)
            for item in hardware:
                part=item.copy()
                col.objects.link(part)
                part.parent=tyre
        tyre.parent=rig
        tyre.location=(side*(width/2-(.183 if commercial else .103)),axle*wheelbase/2,radius)
        tyre.scale.x=side


def shell(col,mats,kind,L,w,h,wb,r,truck=False,simple=False):
    """A transverse grid returns inside each wheelhouse before closing across the floor."""
    ys = [-.5*L, -.482*L, -.45*L, -.40*L, -.22*L, 0, .20*L, .41*L, .46*L, .483*L,.5*L]
    if truck:
        ys=[.15*L,.16*L,.18*L,.445*L,.48*L,.5*L]
    opening=r+.07
    for axle in ((wb/2,) if truck else (-wb/2,wb/2)):
        for ang in np.linspace(0,math.pi,7 if simple else 13):
            ys.append(axle+opening*math.cos(ang))
        ys.extend([axle-opening-.035,axle+opening+.035])
    ys=sorted(set(round(y,6) for y in ys))
    rings=[]
    for y in ys:
        u=y/L
        breadth=np.interp(u,[-.50,-.48,-.42,-.27,.23,.38,.46,.5],[.84,.94,.98,1,1,.98,.95,.86])
        half=w*.5*breadth
        if truck:
            half=w*.48*np.interp(u,[.15,.17,.46,.5],[.92,1,1,.89])
        belt=(1.06 if truck else h*np.interp(u,[-.5,-.46,-.25,.15,.4,.5],
                    [.595,.625,.64,.604,.55,.485] if kind=='sedan' else [.635,.65,.65,.625,.59,.535]))
        if truck:
            belt=1.20
        sill=.22 if kind=='suv' else .19
        if truck:
            sill=.27
        dist=min(abs(y-wb/2),abs(y+wb/2))
        if dist<=opening+.000001:
            arch=r+math.sqrt(max(0,opening**2-dist**2))
        else:
            arch=sill
        # Outer quarter, rolled fender lip, wheel tub, and central underfloor.
        crown=belt+.025
        halfsection=[(0,crown),(half*.72,crown-.014),(half*.90,belt-.012),(half*.958,belt-.054),
                     (half,arch+.62*(belt-.055-arch)),(half*.995,arch+.033),
                     (half*.979,arch),(min(half*.95,w*.5-(.435 if truck else .34)),arch),
                     (min(half*.92,w*.5-(.455 if truck else .36)),sill-.025),(0,sill-.038)]
        ring=halfsection+[(-x,z) for x,z in halfsection[-2:0:-1]]
        # At the ends the quarter stamp curves forward around the corners.
        # Rear hatch waist, bumper shoulder and skirt have distinct depths.
        blend=np.clip((abs(u)-.39)/.11,0,1)
        def end_surface(x,z):
            if truck: return y
            side=-1 if y<0 else 1
            contour=np.interp(z,[.15,.24,.36,.49,.58,.73,.88,1.2],
                              [-.085,-.025,.040,.032,-.035,-.045,-.020,-.060])
            return y+side*blend*(contour-.17*abs(x/half)**3)
        rings.append([(x,end_surface(x,z),z) for x,z in ring])
    # Use a rectangular grid of transverse cap strips on each end.
    n=len(rings[0]); faces=[]
    for j in range(len(ys)-1):
        for i in range(n):
            a=j*n+i; k=j*n+(i+1)%n
            faces.append((a,k,k+n,a+n))
    for off in (0,(len(rings)-1)*n):
        # Each cap has a central upright. The top and floor tips are triangles.
        for i in range(n//2):
            loop=list(dict.fromkeys([off+i,off+i+1,off+(-(i+1))%n,off+(-i)%n]))
            faces.append(loop)
    return quad.cage(col,'Cab stamping' if truck else 'Pressed body with wheel tubs',
                     [p for ring in rings for p in ring],faces,levels=1,material=mats[kind])


def canopy(col,mats,kind,L,w,h,truck=False,simple=False):
    """A continuous painted upper shell carries inset, separately thickened window patches."""
    if truck:
        # (station, roof height, roof width, belt width). Flat backlight and raked windshield.
        stations=[(.151,.66,.85,.88),(.153,.72,.88,.91),(.156,.96,.85,.92),
                  (.165,.986,.85,.94),(.182,1,.84,.95),(.205,1,.84,.95),
                  (.366,.998,.84,.95),(.383,.988,.85,.95),(.465,.716,.89,.94),
                  (.475,.67,.89,.93),(.48,.61,.88,.92)]
        belt=lambda u:1.17
        sides=[(.182,.383)]; windshield=[(.153,.156),(.383,.465)]
    else:
        suv=kind=='suv'
        if suv:
            stations=[(-.475,.65,.83,.90),(-.47,.68,.86,.94),(-.414,.93,.80,.95),
                      (-.395,.97,.80,.95),(-.36,.985,.79,.95),(-.312,.995,.79,.95),
                      (-.16,1,.78,.95),(-.14,1,.78,.95),(-.032,1,.78,.95),
                      (-.011,1,.78,.95),(.105,.985,.78,.95),(.126,.964,.78,.95),
                      (.27,.685,.86,.94),(.287,.61,.88,.91)]
            sides=[(-.36,-.16),(-.14,-.032),(-.011,.126),(.126,.27)]
            windshield=[(-.47,-.414),(.126,.27)]
        else:
            stations=[(-.43,.622,.83,.90),(-.405,.665,.86,.94),(-.235,.91,.78,.94),
                      (-.188,.966,.76,.94),(-.164,.983,.76,.94),(-.07,1,.75,.94),
                      (-.031,1,.75,.94),(-.010,1,.75,.94),(.09,.98,.76,.94),
                      (.12,.95,.77,.94),(.285,.652,.89,.94),(.304,.582,.90,.90)]
            sides=[(-.235,-.031),(-.01,.12),(.12,.285)]
            windshield=[(-.405,-.188),(.12,.285)]
        belt=lambda u:h*np.interp(u,[-.5,-.46,-.25,.15,.4,.5],
                    [.595,.625,.64,.604,.55,.485] if kind=='sedan' else [.635,.65,.65,.625,.59,.535])
    verts=[]; faces=[]; window_faces=[]
    for j,(u,ht,upper,lower) in enumerate(stations):
        bottom=belt(u)-.018
        rise=max(.045,h*ht-bottom)
        a,b=w*.5*lower,w*.5*upper
        if not truck:
            a*=.916
            b*=.883 if kind=='sedan' else .908
        # From the floor centre, up the passenger side, over the crown, down the driver side.
        half=[(0,-.016),(a*.95,-.016),(a,.04),(a*.995,.13),
              (b+.015,.875),(b,.945),(b*.965,.977),(0,1)]
        section=half+[(-x,t) for x,t in half[-2:0:-1]]
        verts.extend((x,u*L,bottom+t*rise) for x,t in section)
        if j:
            n=len(section); mid=(u+stations[j-1][0])/2
            for i in range(n):
                p=(j-1)*n+i;q=(j-1)*n+(i+1)%n
                if (i in (3,10) and any(l<=mid<=r for l,r in sides)) or (
                        i in (6,7) and any(l<=mid<=r for l,r in windshield)):
                    window_faces.append(len(faces))
                faces.append((p,q,q+n,p+n))
    n=len(section)
    for off in (0,(len(stations)-1)*n):
        for i in range(n//2):
            faces.append(list(dict.fromkeys([off+i,off+i+1,off+(-(i+1))%n,off+(-i)%n])))
    obj=quad.cage(col,'Painted pillars and roof',verts,faces,levels=1 if simple else 2,material=mats[kind])
    # The subdivision interpolates the reveal around each aperture on the same tool surface.
    obj.data.materials.append(mats['glass'])
    for index in window_faces:
        obj.data.polygons[index].material_index=1
    if simple:
        return [obj]
    graph=bpy.context.evaluated_depsgraph_get()
    mesh=obj.evaluated_get(graph).data
    mapping={}; points=[]; panes=[]
    for poly in mesh.polygons:
        if poly.material_index!=1: continue
        loop=[]
        for idx in poly.vertices:
            if idx not in mapping:
                vertex=mesh.vertices[idx]
                mapping[idx]=len(points)
                points.append(vertex.co+.004*vertex.normal)
            loop.append(mapping[idx])
        panes.append(loop)
    glass=mesh_object(col,'Formed glazing',points,panes,smooth=True)
    glass.data.materials.append(mats['glass'])
    wall=glass.modifiers.new('Glass edge','SOLIDIFY');wall.thickness=.003
    return obj,glass


def trim(b,kind,L,w,h,truck=False):
    """Wrap rear lenses around both corners; place front lamps on the sloping nose."""
    for side in (-1,1):
        my=L*(.40 if truck else .19); mz=h*(.775 if truck else .685)
        xx=w*.5+(.12 if truck else .018)
        b.rod('Mirror brackets','dark',(side*w*.405,my+.034,mz-.065),(side*xx,my,mz+.009),.021,8)
        mx=side*xx; sw=.095 if truck else .073
        rings=[]
        ht=.224 if truck else .095
        for t,breadth in ((-.08,.63),(.08,.94),(.29,1),(.73,.94),(.97,.7),(1,.56)):
            rings.append([(mx+sw*breadth*math.cos(a*math.pi/6),my+.073*breadth*math.sin(a*math.pi/6),
                           mz+t*ht) for a in range(12)])
        b.loft('Mirror housings','dark',rings)


def stamp_trim(col,mats,body,kind,L,w,h):
    """Conform each applique and shut line to its supporting evaluated panel."""
    from mathutils import Vector
    from unrender.geometry.shapes import bead
    graph=bpy.context.evaluated_depsgraph_get()
    body=body.evaluated_get(graph)
    output=[]

    def hit(axis,side,along,z):
        origin=(side*(w+1),along,z) if axis==0 else (along,side*(L+1),z)
        ray=[0,0,0];ray[axis]=-side
        ok,pt,normal,_=body.ray_cast(origin,ray)
        return (pt,normal) if ok else (None,None)

    def panel(name,mat,side,stations):
        # (across-car coordinate, lower edge, upper edge), varying along the stamped face.
        # Subdivide across both directions so a straight chord never buries
        # the outside edge in a convex bumper corner or bridges a grille recess.
        columns=[]
        for left,right in zip(stations,stations[1:]):
            count=max(1,math.ceil(abs(right[0]-left[0])/.045))
            columns.extend([tuple(a+(b-a)*i/count for a,b in zip(left,right)) for i in range(count)])
        columns.append(stations[-1])
        rows=max(1,math.ceil(max(hi-lo for x,lo,hi in columns)/.045))+1
        pts=[];faces=[]
        for x,lo,hi in columns:
            for z in np.linspace(lo,hi,rows):
                p,n=hit(1,side,x,z)
                if p is None:return
                pts.append(p+Vector((0,side*.010,0)))
        for i in range(len(columns)-1):
            for j in range(rows-1):
                k=i*rows+j
                face=(k,k+rows,k+rows+1,k+1)
                faces.append(face if (side<0)==(columns[-1][0]>columns[0][0]) else face[::-1])
        obj=mesh_object(col,name,pts,faces,smooth=True)
        obj.data.materials.append(mats[mat])
        wall=obj.modifiers.new('Return to stamping','SOLIDIFY')
        wall.thickness=.014
        output.append(obj)

    truck=kind=='truck'; suv=kind=='suv'
    if truck:
        for s in (-1,1):
            panel('Front combination lamp','white',1,[(s*w*f,.76,.87) for f in (.305,.35,.39,.418)])
        return output
    for s in (-1,1):
        z=h*(.61 if suv else .565)
        panel('Rear quarter lens','red',-1,[(s*w*f,z+dz-.026,z+dz+.020) for f,dz in
              [(0.0,-.02),(.20,-.018),(.32,-.004),(.40,.014),(.45,.008)]])
        z=h*(.495 if suv else .456)
        panel('Swept headlight','white',1,[(s*w*f,z+dz-.02,z+dz+.018) for f,dz in
              [(.255,-.015),(.34,-.01),(.40,.001),(.455,.015)]])
        # Door edges follow the pressings and stop short of the wheel openings.
        for line in [[(-.038,.59),(-.043,.51),(-.057,.32),(-.064,.21)],
                     [(.240,.56),(.249,.485),(.226,.31),(.192,.21)],
                     [(-.262,.605),(-.264,.528),(-.248,.43),(-.225,.33),(-.19,.21)]]:
            pts=[]
            for u,v in line:
                pos,n=hit(0,s,L*u,h*v)
                if pos is not None: pts.append(pos+n*.0018)
            if len(pts)>=2:
                output.append(bead(col,'Door shut line',pts,.004,mats['dark'],sides=6))
        for u in (-.205,.009):
            pts=[]
            for dy in (-.067,-.055,.054,.067):
                p,n=hit(0,s,L*u+dy,h*.561)
                if p is not None:pts.append(p+n*.004)
            if len(pts)==4:output.append(bead(col,'Recessed pull',pts,.012,mats['dark'],sides=8))
    # Gate seam and bumper break follow the actual curved rear skin.
    for side in (-1,1):
        path=[]
        for xf,level in ((.408,.61),(.405,.55),(.387,.472),(.362,.446),(.29,.438),(.17,.437),(0,.437)):
            p,n=hit(1,-1,w*side*xf,h*level)
            if p is not None:path.append(p+Vector((0,-.002,0)))
        if len(path)>1:output.append(bead(col,'Tailgate shut line',path,.006,mats['dark'],sides=6))
        panel('Rear bumper reflector','red',-1,[(side*w*f,z-.012,z+.012) for f,z in
              ((.29,.36),(.334,.372),(.373,.38),(.394,.376))])
    if suv:
        panel('Recessed hatch apron','dark',-1,[(w*f,.237+v,.535+q) for f,v,q in
              ((-.38,.032,-.15),(-.32,0,-.104),(-.245,-.01,0),(-.18,-.012,.018),
               (0,-.014,.021),(.18,-.012,.018),(.245,-.01,0),(.32,0,-.104),(.38,.032,-.15))])
    z=.356 if suv else .563
    panel('Tailgate plate bezel','dark',-1,[(x,z-.015,z+.145) for x in (-.234,-.18,0,.18,.234)])
    panel('Lower grille','dark',1,[(w*u,.25+v,.39+v) for u,v in
          [(-.37,.03),(-.33,0),(-.22,-.009),(0,-.016),(.22,-.009),(.33,0),(.37,.03)]])
    panel('Rear bumper diffuser','dark',-1,[(w*u,.226+v,.337+v) for u,v in
          [(-.38,.025),(-.32,0),(-.22,-.014),(0,-.02),(.22,-.014),(.32,0),(.38,.025)]])
    # Locate a shallow blank plate directly on the central bezel.
    p,_=hit(1,-1,0,z+.07)
    if p is not None:
        b=Batch()
        b.box('Blank registration','plate',-.232,.232,p.y-.044,p.y-.012,z,z+.134)
        output.extend(b.finish(col,mats))
    return output
