import numpy as np
from unrender.geometry import curves
from scene.entities.cables import centreline
from scene.layout import P, grade, Batch

def build(ctx):
    col=ctx.group('Hangers','Suspension')
    paths=[]
    hardware=Batch()
    for side in ('right','left'):
        for span in (-1,0,1):
            axis=centreline(side,span)
            for j in range(1,int(np.ceil((axis[-1,1]-axis[0,1])/11.2-1e-6))):
                station=axis[0,1]+j*11.2+(.12 if side=='left' else -.56)
                for dx in (-P['pair_pitch']/2,P['pair_pitch']/2):
                    for dy in (-.16,.16):
                        y=station+dy
                        x=dx+np.interp(y,axis[:,1],axis[:,0])
                        top=np.interp(y,axis[:,1],axis[:,2])
                        foot=grade(x,y)+.21
                        paths.append([(x,y,foot),(x,y,top)])
                    x=dx+np.interp(station,axis[:,1],axis[:,0])
                    top=np.interp(station,axis[:,1],axis[:,2])
                    def on_axis(dy):
                        yy=station+dy
                        return (dx+np.interp(yy,axis[:,1],axis[:,0]),yy,np.interp(yy,axis[:,1],axis[:,2]))
                    hardware.rod('Split hanger band','jacket',on_axis(-.225),on_axis(.225),.173,16)
                    for dy in (-.155,.155):
                        hardware.rod('Band edge beads','steel',on_axis(dy-.019),on_axis(dy+.019),.182,16)
                        xx,yy,zz=on_axis(dy)
                        hardware.box('Hanger clevis','rod',xx-.058,xx+.058,yy-.050,yy+.050,zz-.272,zz-.129)
                        hardware.rod('Clevis pin','steel',(xx-.07,yy,zz-.207),(xx+.07,yy,zz-.207),.028,8)
                x=np.interp(station,axis[:,1],axis[:,0])
                foot=grade(x,station)+.21
                for f in (.36,.72):
                    z=foot+(top-foot)*f
                    hardware.box('Rod spacers','rod',x-.20,x+.20,station-.19,station+.19,z-.037,z+.037)
    return [curves.tubes(col,'Four rods per station',paths,.032,ctx.mats['rod'],bevel_resolution=1),
            *hardware.finish(col,ctx.mats)]
