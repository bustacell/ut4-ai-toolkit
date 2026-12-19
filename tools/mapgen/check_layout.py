"""Estimate walk connectivity from solid boxes before spending time in Unreal."""
import argparse
from collections import deque
import json
import math
from pathlib import Path
import numpy as np
from PIL import Image,ImageDraw

STEP = 40
RADIUS = 46
HEIGHT = 216
MAX_STEP = 48


def check(actors, preview=None, grid=None):
    """Sample upright boxes and single slope ramps. Ignore decoration."""
    bounds = next(a for a in actors if a['kind']=='bounds')
    x0,y0,_ = bounds['loc']
    w,h,_ = bounds['size']
    if not (0<w<=30000 and 0<h<=30000):
        raise ValueError('Preflight expects arena-scale bounds')
    xx = x0+np.arange(-int(w/2/STEP),int(w/2/STEP)+1)*STEP
    yy = y0+np.arange(-int(h/2/STEP),int(h/2/STEP)+1)*STEP
    X,Y = np.meshgrid(xx,yy)
    # Per-cell vertical intervals allow a bridge and its underpass to coexist.
    cells = {}
    for a in actors:
        if a['kind']=='brush':
            # a vertical line through a convex body enters at the highest lower face and leaves at the lowest upper one
            lo,hi = np.full(X.shape,-np.inf),np.full(X.shape,np.inf)
            near = np.ones(X.shape,bool)
            inside = np.ones(X.shape,bool)
            for verts,*_ in a['faces']:
                p,q,r = (np.array(v,float) for v in verts[:3])
                n = np.cross(q-p,r-p)
                n /= np.linalg.norm(n)
                side = (X-p[0])*n[0]+(Y-p[1])*n[1]
                if abs(n[2])<1e-6:
                    inside &= side<=.05
                    near &= side<=RADIUS
                elif n[2]>0:
                    hi = np.minimum(hi,p[2]-side/n[2])
                else:
                    lo = np.maximum(lo,p[2]-side/n[2])
            for iy,ix in np.argwhere(near&(hi>lo+.5)):
                cells.setdefault((int(ix),int(iy)),[]).append((float(lo[iy,ix]),float(hi[iy,ix]),inside[iy,ix]))
            continue
        if a['kind']!='mesh' or not a['solid']:
            continue
        x,y,z = a['loc']
        l,d,t = a['size']
        slope,yaw,roll = map(math.radians,a['rot'])
        if roll or abs(slope)>math.radians(35):
            raise ValueError('Unsupported solid rotation')
        u=(X-x)*math.cos(yaw)+(Y-y)*math.sin(yaw)
        v=-(X-x)*math.sin(yaw)+(Y-y)*math.cos(yaw)
        top=z+u*math.tan(slope)+t/(2*math.cos(slope))
        half=l*math.cos(slope)/2
        du=np.abs(u+t/2*math.sin(slope))-half
        dv=np.abs(v)-d/2
        inside=(du<=.05)&(dv<=.05)
        for iy,ix in np.argwhere((du<=RADIUS)&(dv<=RADIUS)):
            hi=float(top[iy,ix])
            cells.setdefault((int(ix),int(iy)),[]).append((hi-t/math.cos(slope),hi,inside[iy,ix]))
    walk={}
    for xy,intervals in cells.items():
        valid=set()
        for _,floor,inside in intervals:
            if inside and not any(b>floor+MAX_STEP and a<floor+HEIGHT for a,b,_ in intervals):
                valid.add(round(floor))
        if valid:
            # Prefer the upper contact where a ramp meets its base floor.
            walk[xy]={z for z in valid if not any(z<other<=z+MAX_STEP for other in valid)}
    labels={}
    counts=[]
    for (x,y),zs in walk.items():
        for z in zs:
            node=(x,y,z)
            if node in labels:
                continue
            index=len(counts)
            counts.append(0)
            q=deque([node])
            labels[node]=index
            while q:
                i,j,k=q.popleft()
                counts[index]+=1
                for xy in ((i-1,j),(i+1,j),(i,j-1),(i,j+1)):
                    for height in walk.get(xy,()):
                        target=(*xy,height)
                        if target not in labels and abs(k-height)<=MAX_STEP:
                            labels[target]=index
                            q.append(target)
    if not counts:
        raise ValueError('No walkable surfaces')
    # the floor with the most player starts counts, not the largest area: a closed hall has a bigger roof
    votes=[0]*len(counts)
    for m in actors:
        if m['kind']=='spawn':
            x,y,z=m['loc']
            i,j=int(np.argmin(abs(xx-x))),int(np.argmin(abs(yy-y)))
            for k in walk.get((i,j),()):
                if abs(k-z+120)<30:
                    votes[labels[i,j,k]]+=1
    main=max(range(len(counts)),key=lambda n:(votes[n],counts[n]))
    if grid is not None:
        for (i,j,z),label in labels.items():
            if label==main:
                grid.setdefault((int(xx[i]),int(yy[j])),set()).add(z)
    issues=[]
    marks=[a for a in actors if a['kind'] in ('spawn','pickup','flag')]
    if len([m for m in marks if m['kind']=='spawn'])<2:
        issues.append('At least two starts required for a duel')
    if preview:
        im=Image.new('RGB',(len(xx)*6,len(yy)*6),'#0a111d')
        draw=ImageDraw.Draw(im)
        for (x,y),zs in walk.items():
            owned=[z for z in zs if labels[x,y,z]==main]
            if owned:
                q=min(1,max(0,max(owned)/540))
                col=tuple(round(a*(1-q)+b*q) for a,b in zip((22,82,103),(246,177,89)))
                draw.rectangle((x*6,y*6,x*6+5,y*6+5),fill=col)
    for a in marks:
        x,y,z=a['loc']
        i,j=int(np.argmin(abs(xx-x))),int(np.argmin(abs(yy-y)))
        target=z-dict(spawn=120,pickup=80,flag=0)[a['kind']]
        found=any(abs(k-target)<30 and labels[i,j,k]==main for k in walk.get((i,j),()))
        if not found:
            issues.append(f"{a['kind']} disconnected at {x},{y},{z}")
        if preview:
            color=('#eef8ff' if a['kind']=='spawn' else '#59f0c3') if found else '#ff3e53'
            draw.ellipse((6*i-5,6*j-5,6*i+11,6*j+11),fill=color,outline='#060f1b',width=3)
    if preview:
        im.save(preview)
    return dict(sampleCm=STEP,mainSamples=counts[main],markers=len(marks),issues=issues)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('layout',type=Path)
    path=p.parse_args().layout
    result=check(json.loads(path.read_text())['actors'],path.with_suffix('.png'))
    print(json.dumps(result,indent=2))
    path.with_suffix('.check.json').write_text(json.dumps(result,indent=2))
    raise SystemExit(bool(result['issues']))
