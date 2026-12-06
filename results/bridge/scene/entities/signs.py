from scene.layout import grade, Batch, face_image

def build(ctx):
    objects=[]
    sockets=ctx.group('Sign sockets','Fixtures')
    for name,x,y,w,bottom,h in [('Warning',-3.30,10,1.08,3.08,.93),('Marker',-3.23,42,.70,1.79,1.77)]:
        col=ctx.group(name,'Fixtures')
        b=Batch()
        z=grade(x,y)
        bottom+=z
        pole=.147 if name=='Warning' else .109
        exposed=1.36 if name=='Warning' else .54
        joint=bottom-exposed
        # A sleeved extension anchored in the median carries the removable sign.
        socket=Batch()
        socket.box(name+' mounting socket','dark',x-pole*.57,x+pole*.57,y+.046,y+.054+pole,z+.20,joint)
        socket.box(name+' socket flange','steel',x-pole*.77,x+pole*.77,y+.036,y+.067+pole,joint-.045,joint)
        objects.extend(socket.finish(sockets,ctx.mats))
        b.box(name+' upright','dark',x-pole/2,x+pole/2,y+.05,y+.05+pole,joint,bottom+h-.035)
        front=y-.010
        if name=='Warning':
            outline=[(-.5,0),(.5,0),(.5,.036),(.019,.99),(-.018,.99),(-.5,.036)]
            tex='assets/signs/warning.png'
            uv=[(u+.5,v) for u,v in outline]
            color='amber'
        else:
            outline=[(-.5,0),(.5,0),(.5,1),(-.5,1)]
            uv=[(0,0),(1,0),(1,1),(0,1)]
            tex='assets/signs/marker.png'
            color='green'
        profile=[(x+w*u,bottom+h*v) for u,v in outline]
        b.span(name+' substrate',color,front,y+.025,profile)
        for fraction in (.28,.70):
            zz=bottom+h*fraction
            clamp=w*min(.22,fraction*.42)
            b.box(name+' clamps','steel',x-clamp,x+clamp,y+.025,y+.061,zz-.030,zz+.030)
            b.box(name+' clamp saddle','steel',x-pole*.68,x+pole*.68,y+.052+pole,y+.086+pole,zz-.025,zz+.025)
            for side in (-1,1):
                xx=x+side*pole*.59
                b.rod(name+' clamp bolts','steel',(xx,y+.054,zz),(xx,y+.101+pole,zz),.011,8)
        objects+=b.finish(col,ctx.mats)
        objects.append(face_image(col,name+' registered face',[(xx,front-.001,zz) for xx,zz in profile],uv,tex))
    return objects
