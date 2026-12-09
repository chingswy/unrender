"""Bent-ply lounge chair, fixed to the S1 swivel axis in local metres."""
import math

from mathutils import Vector
from unrender.geometry import soft
from scene.entities import seating as s


def blend_rows(rows, u):
    """Linear cage interpolation between successive sections of the bent blank."""
    for (a, *p), (b, *q) in zip(rows,rows[1:]):
        if u <= b:
            f=(u-a)/(b-a)
            return [x+(y-x)*f for x,y in zip(p,q)]
    return rows[-1][1:]


# Front to rear: centre Y and Z, outer half-width, wing edge Y and Z.
BUCKET=[
    (-1,   -.272,.253,.302,-.246,.363),
    (-.92, -.258,.238,.339,-.270,.362),
    (-.78, -.213,.208,.355,-.263,.359),
    (-.56, -.149,.175,.357,-.210,.345),
    (-.27, -.076,.155,.346,-.124,.326),
    (0,     .012,.150,.328,-.025,.309),
    (.28,   .100,.155,.309, .065,.304),
    (.50,   .165,.170,.300, .128,.337),
    (.66,   .225,.196,.291, .178,.370),
    (.80,   .250,.254,.283, .207,.384),
    (.94,   .277,.342,.260, .224,.389),
    (1,     .291,.369,.235, .240,.389),
]


def bowl_point(u,v):
    y,z,w,edge_y,side_lip=blend_rows(BUCKET,v)
    a=abs(u)
    # The front corners sweep back into padded wings. The rear turns up over
    # a broad, nearly level landing on the spindle flange.
    bow=max(0,-v)
    y-=.028*bow**3
    # At the nose, longitudinal stations stay ordered even at the rolled
    # wing. This avoids folding the blank back over itself at either corner.
    if v<=0:
        edge_y=-.039+.122*v-.012*v*v
        y+=.018*bow
    else:
        edge_y+=.038*v*v
    # Blend the short padded front wing into the full-depth apron.
    if 0<v<.28:
        edge_y=-.039+v/.28*(.065+.038*.28**2+.039)
    y+=.050*max(v,0)**.75
    z-=.006*(1-abs(v))
    x=u*w*(1-.105*bow)
    # Lower the side lip beneath the flat arm pad. The rear return climbs
    # independently, bringing the walnut face up under the back cushion.
    z+=.014*max(v,0)**5
    return Vector((x, y+(edge_y-y)*abs(x/.355)**2.4,
                   z+(side_lip-z)*a**(6-2.2*bow**2)))


def seat_blank(u,v):
    # The two slots sweep toward the rear under the seat. The rows follow the
    # bends in the blank, and the bridge between the slots carries the spindle.
    swept=v+.30*(1-v*v)*(1-u*u)
    return bowl_point(u,swept)


def back_point(u,v):
    # The forward sweep of the two edges reduces gently toward the crown.
    t=(v+1)/2
    x=u*(.292+.012*math.sin(math.pi*.82*t))*(1-.070*abs(v)**7)
    y=.341+.090*t+.007*t*t-(.062-.006*t)*u*u
    z=.417+.248*t-.024*abs(u)**7*v-.002*u*u
    return Vector((x,y,z))


def surface_normal(fn,u,v):
    d=.001
    a=fn(min(1,u+d),v)-fn(max(-1,u-d),v)
    b=fn(u,min(1,v+d))-fn(u,max(-1,v-d))
    return a.cross(b).normalized()


def laminate(ctx,name,fn,us,vs,mats,openings=()):
    walnut,birch,core=mats
    outer=[fn(u,v) for v in vs for u in us]
    inner=[p+.012*surface_normal(fn,u,v) for p,(u,v) in
           zip(outer,[(u,v) for v in vs for u in us])]
    # A single joined solid. Its rounded edge has alternating proud/recessed veneer bands.
    rims=[(.05,.0010,0),(.12,.0016,1),(.24,.0015,1),(.27,.0012,2),
          (.43,.00155,1),(.49,.0012,2),(.64,.00155,1),(.70,.0012,2),
          (.85,.00155,1),(.95,.0010,1)]
    return s.panel(ctx,name,outer,inner,len(us),len(vs),walnut,rims,(birch,core),openings=openings)


def tie_down(us,vs):
    # Equilibrium of a stretched cover on resilient foam, with two permanently tied buttons.
    # The asymmetric longitudinal stiffness gives each pull its longer fore/aft gather.
    pulls={(vs.index(-.22),i) for i,x in enumerate(us) if abs(abs(x)-.57)<.0001}
    h=[[0.0 for u in us] for v in vs]
    for _ in range(65):
        for j in range(1,len(vs)-1):
            for i in range(1,len(us)-1):
                if (j,i) in pulls:
                    h[j][i]=-.019
                else:
                    h[j][i]=(.35*(h[j][i-1]+h[j][i+1])+1.5*(h[j-1][i]+h[j+1][i]))/4.23
    return h


def arm_top(p):
    # The plane rises toward the front and the outboard welt.
    return .351-.181*p.y+.315*(abs(p.x)-.21)


def seat_pad(ctx,leather,seam):
    pos=[0,.24,.47,.57,.63,.72,.84,.95,1]
    us=[-x for x in pos[:0:-1]]+pos
    vs=sorted(set([r[0] for r in BUCKET]+[-.43,-.36,-.29,-.22,-.18,.13,.39,.73,.86]))
    h=tie_down(us,vs)
    low=[];high=[];buttons=[]
    for j,v in enumerate(vs):
        for i,u in enumerate(us):
            # A broad centre cushion tucks under the inboard edge of each pad.
            # Behind the squared arm ends the cover widens to line the back of the bucket.
            width=blend_rows([(-1,.70),(.30,.70),(.48,.75),(.66,.90),
                              (.80,.89),(1,.88)],v)[0]
            station=v-(.075+.055*abs(u)**2)*max(v,0)**4
            p=bowl_point(u*width,station)
            n=surface_normal(bowl_point,u*width,station)
            base=p+n*.012
            middle=.316-.010*v+.029*max(-v,0)**2+.066*max(v,0)**3
            front=max(0,min(1,(.50-v)/.30))
            middle+=.012*front*(1-abs(u)**4)
            pad_base=arm_top(p)-.031
            middle+=max(0,pad_base-middle)*abs(u)**3*front
            thickness=max(.013,middle-base.z)
            crown=thickness*(1-.14*abs(u)**5)
            high.append(Vector((base.x,base.y,base.z+crown+h[j][i])))
            low.append(base)
            if v==-.22 and abs(abs(u)-.57)<.0001:buttons.append((u,v))
    welt_rows=[(.08,.001,0),(.26,.003,0),(.63,.004,0),(.69,.0035,0),
               (.74,.005,1),(.80,.006,1),(.85,.0047,1),(.91,.003,0),(.97,.001,0)]
    pad=s.panel(ctx,'Leather seat cushion',low,high,len(us),len(vs),leather,welt_rows,(seam,))
    # Project the button to the evaluated cover. Smoothing lifts the cage's tied vertex.
    import bpy
    bpy.context.view_layer.update()
    tree=soft.surface_tree([pad]);inv=ctx.root.matrix_world.inverted()
    for u,v in buttons:
        p=high[vs.index(v)*len(us)+us.index(u)]
        world=ctx.root.matrix_world@p
        hit=tree.ray_cast(world+Vector((0,0,.1)),Vector((0,0,-1)))[0]
        q=inv@hit
        cap=s.lathe(ctx,'Covered tie button',[(.004,-.002),(.008,-.001),(.009,.0005),
                    (.008,.0025),(.004,.0035)],leather,16)
        cap.location=q
        cap.rotation_euler.y=-u*.30


def arm_pad(ctx,side,leather,seam):
    # The outboard boxing lands on the ply. The inboard edge compresses the seat
    # cushion. Parallel edge rows preserve the squared end and the stitched welt.
    across=[0,.06,.19,.50,.81,.94,1]
    length=[0,.035,.12,.30,.55,.78,.91,.97,1]
    low=[];high=[]
    for t in length:
        for w in (across if side>0 else across[::-1]):
            v=-1+(1.19+.08*w)*t
            u=.61+.39*w
            p=bowl_point(side*u,v)
            # Gently crowned leather over one plane, including both squared ends.
            top=arm_top(p)
            top+=.004*math.sin(math.pi*w)*math.sin(math.pi*t)
            landing=p+.010*surface_normal(bowl_point,side*u,v)
            bottom=(top-.037)*(1-w**2)+landing.z*w**2
            low.append(Vector((landing.x,landing.y,bottom)))
            high.append(Vector((p.x,p.y,top)))
    s.panel(ctx,'Leather armrest pad',low,high,len(across),len(length),leather,
            [(.08,.002,0),(.25,.005,0),(.62,.006,0),(.74,.005,0),(.80,.0065,1),
             (.85,.007,1),(.90,.005,1),(.97,.002,0)],(seam,))


def bracket(ctx,x,walnut_mount,metal):
    u=x/.300
    anchor=back_point(u,-.34)
    # Axis points out of the shell, normal to the reclined board.
    axis=-surface_normal(back_point,u,-.34)
    def puck(name,center,direction,r,thickness):
        obj=s.lathe(ctx,name,[(r*.83,-.002),(r,-.001),(r,.002),
                (r*.98,thickness-.002),(r*.83,thickness)],walnut_mount,20)
        obj.location=center
        obj.rotation_euler=direction.to_track_quat('Z','Y').to_euler()
    puck('Back shock mount',anchor-axis*.002,axis,.023,.019)
    center=anchor+axis*.020
    # The lower mount contacts the outer rear quadrant of the bucket.
    lower=bowl_point(x/.284,.80)
    lower_axis=-surface_normal(bowl_point,x/.284,.80)
    puck('Bucket shock mount',lower-lower_axis*.004,lower_axis,.021,.016)
    foot=lower+lower_axis*.017
    path=[foot,foot.lerp(center,.025),foot.lerp(center,.28)+Vector((0,.009,0)),
          foot.lerp(center,.55)+Vector((0,.021,0)),center.lerp(foot,.05),center]
    rings=[]
    for i,p in enumerate(path):
        tangent=(path[min(i+1,len(path)-1)]-path[max(0,i-1)]).normalized()
        across=Vector((1,0,0));out=tangent.cross(across).normalized()
        rings.append([p+across*a+out*b for a,b in s.round_section(.011,.006)])
    obj=s.skin(ctx,'Bent mounting strap',rings,walnut_mount)
    obj.data.materials.append(metal)
    for f in obj.data.polygons[:8*(len(path)-1)]:
        if f.index%8 in (3,4):f.material_index=1


def build(ctx):
    wood=s.material('Seating · walnut veneer',(.135,.051,.019))
    pale=s.material('Seating · ply end grain',(.62,.36,.155))
    core=s.material('Seating · dark ply',(.22,.095,.040))
    leather=s.material('Seating · black leather',(.019,.018,.020),.43)
    stitch=s.material('Seating · leather welt',(.013,.012,.014),.42)
    black=s.material('Seating · black casting',(.019,.018,.019),.35,.45)
    metal=s.material('Seating · brushed edge',(.50,.46,.43),.32,.72)
    s.star(ctx,.2852,128.64,False,black,metal,black)
    s.lathe(ctx,'Swivel bush and flange',[(.026,.065),(.028,.067),(.028,.139),
             (.036,.143),(.065,.146),(.065,.154)],black)
    grid=[-1,-.96,-.82,-.60,-.57,-.32,0,.32,.57,.60,.82,.96,1]
    stations=sorted([r[0] for r in BUCKET]+[-.225,-.170,-.105,-.045])
    slot=stations.index(-.170)
    openings={(i,slot) for i in range(len(grid)-1)
              if abs((grid[i]+grid[i+1])/2)>.57}
    laminate(ctx,'Walnut seat shell',seat_blank,grid,stations,(wood,pale,core),openings)
    for x in [-.131,.131]:bracket(ctx,x,black,metal)
    back_grid=[-1,-.96,-.87,-.72,-.55,-.35,0,.35,.55,.72,.87,.96,1]
    laminate(ctx,'Walnut back shell',back_point,back_grid,back_grid,(wood,pale,core))
    seat_pad(ctx,leather,stitch)
    for side in (-1,1):arm_pad(ctx,side,leather,stitch)
    low=[];high=[]
    for v in back_grid:
        for u in back_grid:
            p=back_point(u*.990,v*.984)
            n=surface_normal(back_point,u*.990,v*.984)
            # The bottom boxing wraps below the back blank and over the top
            # of the rear seat lip. Its bent return is visible between the woods.
            roll=max(0,-v)**8
            drop=(.047+.009*abs(u)**3-.027*abs(u)**10)*roll
            p.x+=.008*u**3*roll
            low.append(p+.0105*n+Vector((0,-.008*roll,-drop)))
            crown=.030+.053*(1-abs(u)**3)*(1-abs(v)**4)+.016*(1-v)/2
            crown-=.004*math.cos(u*math.pi*5/(1.07+.12*v))*(1-u*u)*math.exp(-((v+.62)/.47)**2)
            high.append(p+(crown+.009)*n+Vector((0,0,.002-drop)))
    s.panel(ctx,'Leather back cushion',low,high,len(back_grid),len(back_grid),leather,
            [(.08,.001,0),(.34,.004,0),(.67,.005,0),(.73,.005,0),
             (.77,.0066,1),(.81,.0076,1),(.85,.0068,1),(.89,.0045,0),(.96,.002,0)],(stitch,))
    return ctx.objects
