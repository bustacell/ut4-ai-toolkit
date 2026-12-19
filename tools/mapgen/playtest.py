"""First-person navigation lab for generated arenas. Independent of UE4."""
import argparse
from collections import deque
import json
import math
from pathlib import Path
import time

from check_layout import check, STEP, MAX_STEP


class Routes:
    def __init__(self,actors):
        self.walk={}
        self.report=check(actors,grid=self.walk)
        if self.report['issues']:
            raise ValueError(self.report['issues'])
        self.spawns=[a for a in actors if a['kind']=='spawn']
        self.items=[a for a in actors if a['kind'] in ('pickup','flag')]
        self.starts=[self.node(a) for a in self.spawns]
        self.goals=[self.node(a) for a in self.items]

    def node(self,actor):
        x,y,z=actor['loc']
        floor=z-dict(spawn=120,pickup=80,flag=0)[actor['kind']]
        xy=min(self.walk,key=lambda xy:(xy[0]-x)**2+(xy[1]-y)**2)
        return (*xy,min(self.walk[xy],key=lambda k:abs(k-floor)))

    def step(self,node,dx,dy):
        x,y,z=node
        xy=(x+dx*STEP,y+dy*STEP)
        levels=self.walk.get(xy,())
        if levels:
            h=min(levels,key=lambda k:abs(k-z))
            if abs(h-z)<=MAX_STEP:
                return (*xy,h)
        return node

    def search(self,start):
        parent={start:None}
        q=deque([start])
        while q:
            u=q.popleft()
            for dx,dy in ((1,0),(-1,0),(0,1),(0,-1)):
                v=self.step(u,dx,dy)
                if v not in parent:
                    parent[v]=u
                    q.append(v)
        return parent

    def verify(self):
        lengths=[]
        for start in self.starts:
            parent=self.search(start)
            for goal in self.goals:
                if goal not in parent:
                    raise ValueError((start,goal))
                p=goal
                steps=0
                while p!=start:
                    prev=parent[p]
                    if self.step(prev,(p[0]-prev[0])//STEP,(p[1]-prev[1])//STEP)!=p:
                        raise ValueError('Route replay failed')
                    p=prev
                    steps+=1
                lengths.append(steps)
        return dict(self.report,starts=len(self.starts),pickups=len(self.goals),
                    routes=len(lengths),steps=sum(lengths),longestSteps=max(lengths))

    def advance(self,pos,dx,dy):
        x,y,z=pos
        node=self.cell(x,y,z)
        if node is None:
            return pos
        for axis,d in enumerate((dx,dy)):
            a,b=(x+d,y) if axis==0 else (x,y+d)
            dest=self.cell(a,b,z)
            if dest is not None and abs(dest[2]-z)<=MAX_STEP:
                x,y,z=a,b,dest[2]
        return x,y,z

    def cell(self,x,y,z):
        x0,y0=next(iter(self.walk))
        xy=(x0+STEP*round((x-x0)/STEP),y0+STEP*round((y-y0)/STEP))
        levels=self.walk.get(xy,())
        return (*xy,min(levels,key=lambda k:abs(k-z))) if levels else None


def play(actors,name,smoke=False,logo=None):
    import pygame as pg
    from render3d import Renderer,gl
    routes=Routes(actors)
    pg.display.init()
    pg.display.gl_set_attribute(pg.GL_CONTEXT_MAJOR_VERSION,3)
    pg.display.gl_set_attribute(pg.GL_CONTEXT_MINOR_VERSION,3)
    pg.display.set_mode((1280,720),pg.OPENGL|pg.DOUBLEBUF)
    renderer=Renderer(gl.create_context(),actors,1280,720,logo=logo)
    pg.event.set_grab(not smoke)
    pg.mouse.set_visible(smoke)
    clock=pg.time.Clock()
    t0=time.monotonic()
    index=0
    pos=routes.starts[0]
    yaw=math.radians(routes.spawns[0]['rot'][1])
    pitch=.1
    visited=set()
    finish=None
    frames=0
    while True:
        dt=min(.05,clock.tick(75)/1000)
        t=time.monotonic()-t0
        for event in pg.event.get():
            if event.type==pg.QUIT or event.type==pg.KEYDOWN and event.key==pg.K_ESCAPE:
                pg.quit()
                return
            if event.type==pg.KEYDOWN and event.key in (pg.K_r,pg.K_TAB):
                index=(index+1)%len(routes.starts) if event.key==pg.K_TAB else index
                pos=routes.starts[index]
                yaw=math.radians(routes.spawns[index]['rot'][1])
                pitch=.1
                visited.clear()
                finish=None
                t0=time.monotonic()
        dx,dy=pg.mouse.get_rel()
        yaw-=dx*.0023
        pitch=max(-1.35,min(1.35,pitch-dy*.0023))
        keys=pg.key.get_pressed()
        f=keys[pg.K_w]-keys[pg.K_s]
        r=keys[pg.K_d]-keys[pg.K_a]
        step=dt*(1060 if keys[pg.K_LSHIFT] else 680)/max(1,math.hypot(f,r))
        c,s=math.cos(yaw),math.sin(yaw)
        for _ in range(4):
            pos=routes.advance(pos,step*(c*f+s*r)/4,step*(s*f-c*r)/4)
        x,y,z=pos
        eye=(x,y,z+164)
        for i,p in enumerate(routes.goals):
            if math.dist(p,pos)<105:
                visited.add(i)
        if len(visited)==len(routes.goals) and finish is None:
            finish=t
        pg.display.set_caption(f'{name}   /   Layout trial   /   {len(visited)} of {len(routes.goals)}   /   {finish or t:.1f} s   /   WASD  Shift  Tab  R  Esc')
        renderer.draw(eye,(x+c,y+s,eye[2]+math.tan(pitch)),t,screen=True)
        pg.display.flip()
        frames+=1
        if smoke and frames==12:
            print('OpenGL window test passed',frames,'frames at',renderer.size)
            pg.quit()
            return


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('layout',type=Path)
    p.add_argument('--test',action='store_true')
    p.add_argument('--smoke',action='store_true')
    args=p.parse_args()
    level=json.loads(args.layout.read_text())
    if args.test:
        result=Routes(level['actors']).verify()
        args.layout.with_suffix('.routes.json').write_text(json.dumps(result,indent=2))
        print(result)
    else:
        play(level['actors'],level['name'],args.smoke)
