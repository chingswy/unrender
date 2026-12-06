import math
from unrender.geometry.solids import repeat
from scene.layout import START, END, P, ground_batch

# Individual centres on the near photo row. Beyond the survey use the measured median pitch.
SURVEY={-1:5.28,0:5.86,1:6.66,2:7.56,3:8.18,4:9.14}


def section(ctx,col,lo,hi,posts,blades):
    b=ground_batch(); x=-3.30
    for z,d,cx,dx in ((.437,.074,x+.043,.061),(.79,.13,x,.116)):
        b.box('Median red rails','red',cx-dx,cx+dx,lo,hi,z,z+d)
    for y in posts:
        b.box('Median stanchions','red',x-.081,x+.081,y-.116,y+.116,.225,.80)
        b.box('Median baseplates','red',x-.15,x+.15,y-.16,y+.16,.2,.225)
    # A flat blade is almost longitudinal here. Grade is applied to shoe and blade together.
    local_yaw={5.28:-7.5,5.86:-6.5,6.66:-3.0,7.56:-4.5,8.18:.2,9.14:.4}
    for y in blades:
        a=math.radians(local_yaw.get(y,-4.5))
        ring=[(x+u*math.sin(a)+v*math.cos(a),y+u*math.cos(a)-v*math.sin(a))
              for u,v in ((-.196,-.011),(-.196,.011),(.196,.011),(.196,-.011))]
        b.loft('Individual wind blades','blade',[[(xx,yy,z) for xx,yy in ring] for z in (.95,1.773)])
        b.box('Blade shoe','steel',x-.072,x+.072,y-.174,y+.174,.92,.95)
        for dy in (-.130,.130):
            b.box('Blade shoe bolts','steel',x+.027,x+.053,y+dy-.011,y+dy+.011,.95,.976)
    return b.finish(col,ctx.mats)


def build(ctx):
    master=ctx.group('Screen','Fixtures')
    rest=ctx.group('Median extension','Fixtures')
    step=P['blade_pitch']
    first=P['blade_phase']+24*step
    lo=first-.44
    hi=first+3*step+.44
    blades=[SURVEY.get(round((y-P['blade_phase'])/step),y) for y in repeat(P['blade_phase'],step,START,END)]
    posts=repeat(P['blade_phase'],step*3,START,END)
    objects=[]
    for c,a,b in ((rest,START,lo),(master,lo,hi),(rest,hi,END)):
        objects+=section(ctx,c,a,b,[y for y in posts if a<=y<b],[y for y in blades if a<=y<b])
    return objects
