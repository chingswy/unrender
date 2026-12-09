"""Open the original sewn patterns for the throw, and measure the four material sleeve paths."""
import numpy as np

# Course numbers in the authored 65-station cutting patterns.
CUTS = {
    'cardigan': (36, 24, 27, ((12,20),(44,52))),
    'overshirt': (31, 20, 22, ((14,20),(44,50))),
}


def smoothstep(x):
    x = np.clip(x,0,1)
    return x*x*(3-2*x)


def material_lengths(points, rings):
    """All longitudinal stitch paths plus the centreline, from armhole to cuff."""
    stations = points[rings]
    paths = np.concatenate([stations,stations.mean(axis=1,keepdims=True)],axis=1)
    return np.linalg.norm(np.diff(paths,axis=0),axis=2).sum(axis=0)


class SewingPattern:
    def __init__(self, key, registered, right, front):
        from scene.entities.work_garments import draft
        knit = key=='cardigan'
        pattern,pins,cuffs = draft(knit)
        used = sorted(set.union(*pattern.pieces.values()))
        remap = np.full(len(pattern.verts),-1,int)
        remap[used] = np.arange(len(used))
        if len(registered)!=len(used):
            raise ValueError(f'{key} cutting pattern does not match its registered cage')
        self.key = key
        self.registered = registered
        self.right,self.front = right,front
        self.pivot = registered[remap[pins]].mean(axis=0)
        rows,first,last,holes = CUTS[key]
        grid = np.arange(rows*65).reshape(rows,65)
        # The registered drafting grids have deliberately nonuniform courses.
        # Recover their vertical stations from the original front/back control cage.
        old = np.asarray(pattern.verts)
        course = old[grid][:,:,2].mean(axis=1)
        t = np.maximum.accumulate((course-course[0])/(course[-1]-course[0]))[:,None]
        u = np.linspace(0,1,65)[None,:]
        shoulder = smoothstep((t-.77)/.23)
        radius = (.235 if knit else .245)*(.96+.04*np.sin(np.pi*t))*(1-shoulder)+.081*shoulder
        gap = (.13 if knit else .036) + (.56 if knit else .22)*shoulder
        angle = gap+(2*np.pi-2*gap)*u
        x = radius*np.sin(angle)
        y = (.069+.026*np.sin(np.pi*t))*np.cos(angle)
        y += (.012*np.sin(4*angle+.9*t)+.007*np.cos(6*angle-4*t))*(1-.65*shoulder)
        # The dropped front neckline and two longer knitted fronts distinguish the cardigan.
        frontness = np.maximum(0,np.cos(angle))
        length = .81 if knit else .68
        z = -length*(1-t) - (.126 if knit else .056)*frontness*shoulder
        z += (1-t)**3*((-.040 if knit else .030)*frontness+.011*np.sin(3*angle+.4))
        p = np.full((len(old),3),np.nan)
        p[grid] = np.stack([x,y,z],axis=-1)
        # Unfold the short gathered armscyes into full-size oval seams. Distribute
        # the extra depth across nearby courses, keeping the shoulder and sleeve sewn.
        r = np.arange(rows)
        course_adjust = np.interp(r,[0,first-5,first,last,min(last+4,rows-1),rows-1],
                                 [0,0,-.066,.055,.018,0])
        for lo,hi in holes:
            distance = (np.arange(65)-(lo+hi)/2)/((hi-lo)/2)
            side = np.exp(-.36*distance**2)
            p[grid,2] += course_adjust[:,None]*side
            spread = np.exp(-.28*((r-(first+last)/2)/3)**2)[:,None]
            sign = 1 if lo<32 else -1
            p[grid,1] -= sign*.036*spread*side*np.clip(distance,-1,1)
        if not knit:
            # Turn the opposite front collar point towards the camera.
            leaf = np.maximum(0,1-np.abs(u-.085)/.105)*smoothstep((t-.93)/.07)
            p[grid,1] += .033*leaf
            p[grid,2] -= .049*leaf
        self.rings = []
        self.sleeve_lengths = []
        for arm,((lo,hi),side,cuff) in enumerate(zip(holes,('Right sleeve','Left sleeve'),cuffs)):
            border = ([(i,first) for i in range(lo,hi)]+[(hi,j) for j in range(first,last)]+
                      [(i,last) for i in range(hi,lo,-1)]+[(lo,j) for j in range(last,first,-1)])
            root = [grid[j,i] for i,j in border]
            rings = np.vstack([root,np.reshape(sorted(pattern.pieces[side]-set(root)),(-1,len(cuff)))])
            assert np.array_equal(rings[-1],cuff)
            ids = remap[rings]
            self.rings.append(ids)
            self.sleeve_lengths.append(material_lengths(registered,ids))
            original_axis = registered[ids].mean(axis=1)
            lengths = np.linalg.norm(np.diff(original_axis,axis=0),axis=1)
            travel = np.r_[0,np.cumsum(lengths)]
            fraction = travel/travel[-1]
            signed = 1 if arm==0 else -1
            # A sleeve cap leaves its armhole laterally, then turns at the elbow.
            # Use the sewn lengths to advance the centre of each course.
            tilt = (1.09 if knit else 1.02)-(.96 if arm==0 else .85)*smoothstep(fraction/.68)
            tilt -= .23*smoothstep((fraction-.72)/.26)
            elbow = -.28*np.sin(np.pi*fraction)+(.27 if arm==0 else -.35)*smoothstep((fraction-.48)/.4)
            direction = np.stack([signed*np.sin(tilt),elbow,-np.cos(tilt)],axis=1)
            direction /= np.linalg.norm(direction,axis=1)[:,None]
            centers = p[root].mean(axis=0)+np.vstack([np.zeros(3),np.cumsum(direction[1:]*lengths[:,None]*.91,axis=0)])
            alpha = np.array([np.arctan2((2*i-hi-lo)/(hi-lo),(2*j-last-first)/(last-first)) for i,j in border])
            offsets = p[root]-centers[0]
            for j,s in enumerate(fraction[1:],1):
                normal = np.array([signed*np.cos(tilt[j]),0,np.sin(tilt[j])])
                width = (.067 if knit else .077)*(1-.34*s)
                thick = (.042 if knit else .041)*(1-.25*s)
                # Bias creases bank around the elbow and gather above the cuff.
                fold = np.exp(-((s-.52-.105*np.cos(alpha))/.065)**2)
                cuff = np.exp(-((s-.82-.036*np.sin(2*alpha))/.034)**2)
                radius_wave = 1+.12*np.cos(3*alpha+5*s)+.23*fold+.16*cuff
                shell = ((width*np.cos(alpha)*radius_wave)[:,None]*normal -
                         (signed*thick*np.sin(alpha)*(1+.32*fold+.19*cuff))[:,None]*[0,1,0])
                mix = smoothstep(s/.14)
                p[rings[j]] = centers[j]+offsets*(1-mix)+shell*mix

        # Turned cardigan bindings are three extra columns joined to each open front.
        if knit:
            band = sorted(pattern.pieces['Collar and front bands']-set(grid.ravel()))
            per_side = len(band)//2
            for k,col in enumerate((0,64)):
                ids = np.array(band[k*per_side:(k+1)*per_side]).reshape(-1,3)
                for j,ring in enumerate(ids):
                    for idx,r in zip(ring,(.28,.60,1.)):
                        p[idx] = p[grid[j,col]] + [(1 if col else -1)*.012*r,.006*r,-.002*r]
        # Three sewn return courses close the inside of the neckline.
        cursor = max(max(cuff) for cuff in cuffs)+1
        prev = grid[-1]
        for scale in (.72,.70,.66):
            count = (len(prev)+1)//2
            ids = np.arange(cursor,cursor+count)
            p[ids] = p[prev[::2]]*scale + np.array([0,-.012,-.043])*(1-scale)
            cursor += count
            prev = ids
        p[cursor] = [0,-.012,-.040]
        cursor += 1
        if knit:
            # The knitted hood shares its side and crown seams with the back panel.
            for row in range(28,34):
                for col in range(9,44):
                    a = np.sin(np.pi*(col-8)/36)*(1-(row-28)/6)
                    p[cursor] = p[grid[row,col]]+[0,-.064*a,-.050*a]
                    cursor += 1
        else:
            arc = np.arange(36,65)
            for s in (.06,.15,.26,.40,.58,.77,.95,1):
                for i in arc:
                    a = (i-36)/28
                    point = p[grid[-1,i]]
                    p[cursor] = point+[s*(point[0]*.32-.009),s*(point[1]*.40+.012),
                                        -s*(.037+.075*a**3)]
                    cursor += 1
        if not np.isfinite(p[used]).all() or cursor!=len(old):
            raise ValueError(f'Incomplete open {key} pattern at vertex {cursor}/{len(old)}')
        # Make width and depth face the registered camera, retaining every UV and material seam.
        p = p[used]
        self.open = self.pivot+p[:,0,None]*right+p[:,1,None]*front+p[:,2,None]*[0,0,1]
        self.pins = remap[pins]
        self.open += self.pivot-self.open[self.pins].mean(axis=0)
        self.open = self.limit_sleeves(self.open)
        self.shoulder_ids = [ids[0] for ids in self.rings]

    def limit_sleeves(self, points):
        # Project the material-length constraint on the whole sleeve from its sewn
        # armhole. Including every longitudinal path also catches single-side stretch.
        for rings,rest in zip(self.rings,self.sleeve_lengths):
            ratio = np.max(material_lengths(points,rings)/rest)
            if ratio>1.045:
                root = points[rings[0]].copy()
                points[rings[1:]] = root+(points[rings[1:]]-root)*(1.045/ratio)
        return points

    def guide(self, frame, flight):
        start,catch,offset = flight
        t = np.clip((frame-start)/(catch-start),0,1)
        after = max(0,(frame-catch)/30)
        decay = (5.8 if self.key=='cardigan' else 7.1)*after
        spread = (1+decay)*np.exp(-decay)
        # Let the yoke take a shallow fold as its collar approaches the peg.
        # The ordinary hanging response takes over during the first swing.
        approach = smoothstep((frame-catch+5)/5)
        handoff = 1-smoothstep((frame-catch)/9)
        spread *= 1-.19*approach*handoff
        p = (self.registered-self.pivot)*(1-spread)+(self.open-self.pivot)*spread
        horizontal = p @ self.right
        depth = p @ self.front
        height = p[:,2].copy()
        free = np.clip(-height/.48,0,1)
        # The air caught between the fronts and back rounds the panels in the throw.
        depth += free*(.046*np.sin(7*horizontal+3.2*height-2.4*t) +
                       .017*np.sin(23*horizontal+4.5*height+2.8*t))*spread
        height += .018*free*np.cos(10*horizontal+3*height+4*t)*spread
        direction = 1 if self.key=='cardigan' else -1
        phase = direction*(.24-.37*t)*np.exp(-3.4*after)
        x = horizontal*np.cos(phase)-depth*np.sin(phase)
        y = horizontal*np.sin(phase)+depth*np.cos(phase)
        # A loose garment turns slightly around its collar at the catch. The first
        # swing follows the throw, then the peg and air dissipate its energy.
        initial,arrival = (.16,.38) if self.key=='cardigan' else (.10,.32)
        angle = initial+(arrival-initial)*t
        if after:
            damping,freq = 3.7,6.7
            velocity = (arrival-initial)*30/(catch-start)
            angle = np.exp(-damping*after)*(arrival*np.cos(freq*after) +
                                            (velocity+damping*arrival)/freq*np.sin(freq*after))
        swing_x = x*np.cos(angle)-height*np.sin(angle)
        swing_z = x*np.sin(angle)+height*np.cos(angle)
        motion = np.array(offset)*(1-t)
        # The collar travels around the room-facing side of the rack. The near
        # part of the throw exposes the panels in the open space beside the pole.
        arch = (-.67,.59,.14) if self.key=='cardigan' else (-.52,.55,.16)
        motion += np.sin(np.pi*t)*np.array(arch)
        target = self.pivot+swing_x[:,None]*self.right+y[:,None]*self.front+swing_z[:,None]*[0,0,1]
        return target+(self.pivot-target[self.pins].mean(axis=0))+motion
