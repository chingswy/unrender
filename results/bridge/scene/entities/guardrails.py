from unrender.geometry.solids import repeat
from scene.layout import START, END, P, ground_batch


def section(ctx,col,x,lo,hi,posts,road_side):
    b=ground_batch()
    b.box('Rail plinth','concrete',x-.255,x+.255,lo,hi,0,.15)
    # Both free edges return vertically. The two narrow tubes attach to
    # the traffic face of the channel post; the water is visible behind it.
    cap=[(-.235,1.126),(-.228,1.273),(-.191,1.284),(.207,1.103),
         (.229,1.08),(.229,1.001),(.205,1.001),(.199,1.077),
         (-.190,1.252),(-.207,1.246),(-.211,1.126)]
    profile=[(x+road_side*u,z) for u,z in cap]
    area=sum(a*z-c*y for (a,y),(c,z) in zip(profile,profile[1:]+profile[:1]))
    b.span('Folded red cap','red',lo,hi,profile if area>0 else profile[::-1])
    for z in (.357,.661):
        xx=x+road_side*.153
        b.box('Lower red rails','red',xx-.044,xx+.044,lo,hi,z,z+.089)
    for y in posts:
        # Top of the upright matches the inclined inner surface of the cap.
        edge=lambda u:1.166-road_side*.448*u
        b.span('Parapet posts','red',y-.116,y+.116,
               [(x-.118,.183),(x+.118,.183),(x+.118,edge(.118)),(x-.118,edge(-.118))])
        b.box('Post shoes','steel',x-.178,x+.178,y-.171,y+.171,.15,.183)
        for s in (-1,1):
            b.box('Parapet shoe nuts','steel',x+s*.148-.014,x+s*.148+.014,y-.016,y+.016,.183,.204)
    return b.finish(col,ctx.mats)


def build(ctx):
    master=ctx.group('Rail','Fixtures')
    rest=ctx.group('Parapets','Fixtures')
    pitch=1.88
    phase=P['rail_phase']
    lo,hi=phase-.17,phase+3*pitch+.17
    stations=repeat(phase,pitch,START+.17,END-.17)
    objects=section(ctx,master,10.8,lo,hi,[y for y in stations if lo<y<hi],-1)
    for a,b in ((START,lo),(hi,END)):
        objects+=section(ctx,rest,10.8,a,b,[y for y in stations if a<y<b],-1)
    return objects+section(ctx,rest,-18.15,START,END,stations,1)
