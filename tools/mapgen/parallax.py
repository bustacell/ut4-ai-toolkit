"""DM-Parallax. A two-player orbital station with an open reactor crossing."""
import argparse
import math
from pathlib import Path
from t3d import Level

COOL = (80,182,255)
WARM = (255,148,60)


def badge(level, logo):
    """Trace light artwork as flush, non-colliding runs on the east pier."""
    from PIL import Image
    from itertools import groupby
    from hashlib import sha256
    n = 64
    with Image.open(logo) as source:
        pixels = source.convert('L').resize((n, n), Image.Resampling.BOX)
    yaw = -22
    c, s = math.cos(math.radians(yaw)), math.sin(math.radians(yaw))

    def tile(x, depth, z, width, thickness, height, material):
        loc = (1280+x*c+depth*s, 720+x*s-depth*c, 284+z)
        level.box(loc, (width, thickness, height), material, yaw,
                  solid=False, group='Badge')

    tile(0, 262, 0, 110, 5, 110, 'plate')
    tile(0, 265, 0, 100, 2, 100, 'red')
    level.actors[-1]['artworkHash'] = sha256(Path(logo).read_bytes()).hexdigest()
    step = 96 / n
    spans = {}
    for y in range(n+1):
        row = [] if y == n else [x for x in range(n) if pixels.getpixel((x,y)) >= 165]
        current = {}
        for _, run in groupby(enumerate(row), lambda pair: pair[1]-pair[0]):
            xs = [x for _, x in run]
            key = xs[0], xs[-1]+1
            current[key] = spans.pop(key, y)
        for (left, right), top in spans.items():
            tile((left+right-n)*step/2, 266.5, (n-top-y)*step/2,
                 (right-left)*step, 1, (y-top)*step, 'white')
        spans = current


def build(name='DM-Parallax', upper=480, radius=680, logo=None):
    if not 400<=upper<=600 or not 540<=radius<=840:
        raise ValueError('Use a deck height of 400–600 and a reactor radius of 540–840')
    m = Level(name)
    box = m.box

    def trim(loc,size,mat='cyan',yaw=0,pitch=0):
        box(loc,size,mat,yaw,pitch,solid=False,group='Trim')

    def ring(r,z,width,height,mat,count=24):
        for j in range(count):
            angle = j*360/count
            a = math.radians(angle)
            box((r*math.cos(a),r*math.sin(a),z),
                (width,2*r*math.tan(math.pi/count)+3,height),mat,angle,
                solid=False,group='Reactor')

    # Sealed chamber. Tile sizes keep the stock material patterns legible.
    for i in range(-3,3):
        for j in range(-2,2):
            box((1000*i+500,1100*j+550,-60),(1000,1100,120),'deck',group='Floor')
    box((0,0,2050),(6200,4600,100),'metal',group='Roof')
    for s in (-1,1):
        tint = 'cyan' if s<0 else 'amber'
        color = COOL if s<0 else WARM
        team = 'blue' if s<0 else 'red'
        for j in range(-2,2):
            y = j*1100+550
            box((s*3060,y,990),(120,1100,2040),'plate',group='Wall')
            box((s*2970,y,825),(60,820,1420),'rib',group='Wall')
            trim((s*2936,y,1010),(16,834,30),tint)
            for k in range(3):
                trim((s*2934,y-300+k*95,1200),(14,46,216),tint)
        for i in range(-3,3):
            x = i*1000+500
            box((x,s*2260,980),(1000,120,2080),'panel',group='Wall')
            box((x,s*2150,1400),(940,100,560),'rib',group='Wall')
            trim((x,s*2093,1140),(900,18,26),'white')
            trim((x,s*2093,1640),(900,18,18),'cyan' if x<0 else 'amber')
        # Side galleries and access ramps up to the north horseshoe.
        box((s*2380,1710,upper-60),(1240,980,120),'deck',group='Deck')
        m.ramp((s*2320,-300,0),(s*2320,1220,upper),840)
        for edge in (-1,1):
            trim((s*2320+edge*396,460,upper/2+2),
                 (math.hypot(1520,upper),17,4),tint,90,math.degrees(math.atan2(upper,1520)))
        # South ledge and paired ramps give the opposite route a different rhythm.
        m.ramp((s*2180,-1720,0),(s*880,-1720,384),740)
        box((s*1270,-1720,90),(240,340,180),'metal',group='Footing')
        # Independent piers break the diagonals and frame the central play space.
        for sign in (-1,1):
            x,y = s*1280,sign*720
            yaw = -s*sign*22
            box((x,y,574),(380,520,1148),'metal',yaw,group='Pier')
            box((x,y,90),(460,600,180),team,yaw,group='Pier')
            box((x,y,1080),(480,640,160),'plate',yaw,group='Pier')
            trim((x,y,976),(401,541,24),tint,yaw)
            for side in (-1,1):
                a = math.radians(yaw)
                trim((x+side*196*math.cos(a),y+side*196*math.sin(a),590),
                     (18,44,728),tint,yaw)
            box((x,y,1560),(155,155,900),'rib',yaw,group='Truss')
            m.light((s*1740,sign*890,775),color,7200,1530)
        # Angled corner buttresses and overhead conduits.
        for sign in (-1,1):
            box((s*2820,sign*2020,1000),(650,650,2000),'metal',45,group='Corner')
            for j in range(3):
                box((s*(1820+j*150),sign*1010,1820),(84,2140,84),'rib',group='Truss')
            trim((s*1620,sign*1030,1870),(42,1980,32),tint)
        m.light((s*2580,-1220,660),color,6600,1620)
        m.light((s*2220,1670,1050),(172,208,255),8100,1650)
        m.light((s*900,-1760,1090),(210,224,255),8400,1650)
        m.light((s*880,1580,1060),color,7000,1450)
        m.spawn(s*2450,-960,0,150 if s>0 else 30)
        m.spawn(s*2050,1760,upper,-135 if s>0 else -45)
        m.spawn(s*610,-1830,384,100 if s>0 else 80)
        m.pickup('health',s*1680,0,0)
        m.pickup('health',s*1320,1740,upper)
        m.pickup('flak' if s<0 else 'rockets',s*680,220,0)
        for j in range(3):
            m.pickup('vial',s*(1980+145*j),-740,0)
    box((0,1710,upper-60),(3520,980,120),'deck',group='Deck')
    box((0,-1770,324),(1760,860,120),'deck',group='Deck')
    for s in (-1,1):
        trim((s*1210,1215,upper-45),(2410,18,28),'cyan' if s<0 else 'amber')
        trim((s*435,-1335,342),(862,18,20),'white')
        box((s*803,1680,(upper-120)/2),(120,180,upper-120),'metal',group='Pier')
    # A segmented accelerator, seen from every lane.
    ring(radius,1250,160,278,'metal')
    ring(radius-85,1250,22,116,'cyan')
    ring(radius+85,1250,20,56,'white')
    ring(radius-22,1099,136,35,'amber')
    ring(radius*.64,1440,90,82,'white',16)
    ring(radius*.54,1520,90,50,'cyan',16)
    ring(radius*.43,1580,70,44,'amber',16)
    ring(radius,2,20,3,'cyan')
    ring(radius-62,2,8,3,'white')
    for i in range(8):
        a = i*math.pi/4
        x,y = (radius+115)*math.cos(a),(radius+115)*math.sin(a)
        box((x,y,1570),(130,145,856),'plate',45*i,group='Reactor')
        trim((x,y,1150),(158,158,68),'amber',45*i)
    m.light((0,0,890),(165,218,255),18000,2300)
    m.light((0,1800,232),COOL,2200,1000)
    m.light((0,-1800,172),WARM,1800,1000)
    m.pickup('chest',0,0,0)
    m.pickup('pads',0,1760,upper)
    m.pickup('sniper',0,-1690,384)
    m.bounds((0,0,750),(6650,5100,2200))
    if logo:
        badge(m, logo)
    return m


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--name', default='DM-Parallax')
    p.add_argument('--upper', type=int, default=480)
    p.add_argument('--radius', type=int, default=680)
    p.add_argument('--out', type=Path, default=Path('output/mapgen'))
    a=p.parse_args()
    level=build(a.name,a.upper,a.radius)
    print(level.write(a.out),len(level.actors),'actors')
