"""Five-caster upholstered desk chair, with a single joined return from arm to arm."""
import math
from mathutils import Vector
from unrender.geometry import soft
from scene.entities import seating as s


# One side running from the nose to the centre of the back. Top and bottom
# have independent stations, giving the rear its lean and the front its rolled corners.
SIDE=[
    # top X,Y,Z            bottom X,Y        section fullness
    (.227,-.267,.446,      .220,-.265, .55),
    (.227,-.261,.479,      .220,-.259, .86),
    (.228,-.247,.509,      .220,-.248, .97),
    (.232,-.223,.538,      .222,-.247, 1),
    (.236,-.187,.552,      .225,-.204, 1),
    (.239,-.122,.555,      .226,-.135, 1),
    (.239,-.046,.560,      .227,-.060, 1),
    (.238, .022,.566,      .228, .012, 1),
    (.233, .070,.581,      .227, .052, 1),
    (.223, .111,.611,      .225, .089, 1),
    (.211, .152,.659,      .221, .123, 1),
    (.196, .187,.699,      .216, .149, 1),
    (.181, .211,.720,      .203, .163, 1),
    (.160, .232,.737,      .179, .182, 1),
    (.129, .247,.745,      .145, .194, 1),
    (.082, .255,.748,      .093, .202, 1),
    (0,    .258,.749,       0,   .207, 1),
]

# A ring across the outer and inner upholstery, starting at the low inside face.
SECTION=[(-.018,.04),(-.012,.004),(.006,0),(.017,.023),(.024,.08),
         (.027,.23),(.027,.60),(.024,.86),(.021,.94),(.014,.985),
         (.003,1),(-.011,.992),(-.022,.95),(-.027,.87),(-.030,.68),
         (-.031,.39),(-.029,.25),(-.026,.16)]


def tub(ctx,fabric,welt):
    path=SIDE+[(-x,y,z,-bx,by,f) for x,y,z,bx,by,f in reversed(SIDE[:-1])]
    rings=[];piping=[]
    bottom=.359
    for i,(x,y,top,bx,by,full) in enumerate(path):
        top+=.021*max(0,1-max(y,0)/.18)
        p,q=path[max(0,i-1)],path[min(len(path)-1,i+1)]
        tangent=Vector((q[0]-p[0],q[1]-p[1],0)).normalized()
        outward=Vector((tangent.y,-tangent.x,0))
        ring=[]
        for d,t in SECTION:
            center=Vector((bx+(x-bx)*t,by+(y-by)*t,bottom+(top-bottom)*t))
            # Corners roll under; the welt sits just below the outer crown.
            ring.append(center+d*full*outward)
        rings.append(ring)
        piping.append(ring[8]+outward*.0006)
    obj=s.skin(ctx,'One-piece upholstered tub and arms',rings,fabric,2)
    # Rim ends taper down to the front boxing on both arms.
    s.welt(ctx,'Rim piping',piping,.00205,welt,False)
    # Use the evaluated surface for the flank stitch. Projecting each point keeps it
    # on the fabric even where the top leans behind the bottom of the tub.
    import bpy
    bpy.context.view_layer.update()
    tree=soft.surface_tree([obj])
    matrix=ctx.root.matrix_world
    inv=matrix.inverted()
    for sign in (-1,1):
        for index in (8,13):
            station=SIDE[index]
            points=[]
            limit=.94 if index==8 else .965
            for t in (.034,.055,.16,.36,.58,.78,.90,limit):
                x,y,z,bx,by,full=station
                pos=Vector((sign*.40,by+(y-by)*t,bottom+(z-bottom)*t))
                axis=Vector((-sign,0,0))
                hit,n,_,_=tree.ray_cast(matrix@pos,matrix.to_3x3()@axis)
                if hit is not None:
                    points.append(inv@(hit+n*.00045))
            if len(points)>3:
                s.welt(ctx,'Flank panel seam',points,.00095,welt,False)
    return obj


def seat(ctx,pan,cloth):
    axis=[-1,-.94,-.77,-.46,0,.46,.77,.94,1]
    low=[];high=[]
    for v in axis:
        for u in axis:
            x=.220*u*(1-.073*abs(v)**5)*(1-.13*max(v,0)**3)
            y=-.031+.231*v*(1-.077*abs(u)**6)
            # Shallow saddle, fuller at the rolled leading edge and at each side bolster.
            top=.449-.010*v-.029*abs(v)**5-.022*abs(u)**5+.005*(1-u*u)*(1-v*v)
            low.append(Vector((x*.99,y-.004*(1-v)/2,.349+.017*max(0,v)**2)))
            high.append(Vector((x,y,top)))
    pad=s.panel(ctx,'Inset upholstered seat pad',low,high,len(axis),len(axis),cloth,
                [(.05,.001,0),(.18,.005,0),(.65,.009,0),(.91,.006,0)])
    # This pad's weight settles on the hidden carrier between the arms.
    pad.location.z=.020
    soft.drop(pad,[pan])


def build(ctx):
    fabric=s.material('Seating · ivory upholstery',(.71,.66,.55),.82)
    piping=s.material('Seating · ivory binding',(.61,.56,.46),.76)
    white=s.material('Seating · ivory enamel',(.77,.73,.65),.36,.14)
    dark=s.material('Seating · piston and treads',(.025,.024,.023),.50)
    s.star(ctx,.280,19.5,True,white,white,dark)
    s.lathe(ctx,'Lift sleeve',[(.019,.120),(.021,.123),(.021,.283),(.021,.288),
            (.019,.291)],white,20)
    s.lathe(ctx,'Gas lift piston',[(.014,.282),(.015,.284),(.015,.332),
             (.025,.344),(.038,.347),(.038,.353)],dark,20)
    axis=[-1,-.93,-.66,0,.66,.93,1]
    low=[];high=[]
    for v in axis:
        for u in axis:
            x=.214*u*(1-.12*abs(v)**4)
            y=.005+.196*v*(1-.10*abs(u)**4)
            low.append((x,y,.350+.004*(u*u+v*v)))
            high.append((x,y,.362))
    start=len(ctx.objects)
    pan=s.panel(ctx,'Upholstered seat carrier',low,high,len(axis),len(axis),fabric,
                [(.13,.001,0),(.68,.003,0)])
    tub(ctx,fabric,piping)
    seat(ctx,pan,fabric)
    for obj in ctx.objects[start:]:
        obj.scale.x=.975
        obj.scale.y=.932
        obj.location.y=.009+obj.location.y*.932
    return ctx.objects
