"""Generate DM-Switchyard as editable UE4 clipboard actors and a dimensioned OBJ."""
from pathlib import Path
import math
from PIL import Image, ImageDraw, ImageFont

# Centers and dimensions in UE4 centimeters. Ramp endpoints specify walking height.
blocks = []
starts = []


def block(label, x, y, z, w, d, h, pitch=0):
    blocks.append((label, (x,y,z), (w,d,h), pitch))


def ramp(x1, x2, y, depth, rise):
    angle = math.atan(rise / (x2-x1))
    block('Ramp',(x1+x2)/2 + 16*math.sin(angle),y,rise/2 - 16*math.cos(angle),
          math.hypot(x2-x1,rise),depth,32,math.degrees(angle))


def layout():
    blocks.clear()
    starts.clear()
    block('Floor',0,0,-48,4800,3200,96)
    for sign in (-1,1):
        block('End',sign*2448,0,500,96,3392,1000)
        block('Side',0,sign*1648,500,4800,96,1000)
        block('Gallery',0,sign*1320,352,2240,560,64)
        ramp(-2080,-1120,sign*1320,560,384)
        ramp(2080,1120,sign*1320,560,384)
        for side in (-1,1):
            block('Pier',sign*1040,side*640,260,320,400,520)
            starts.append((sign*1970,side*700,120,180 if sign>0 else 0))
        starts.append((sign*650,sign*1320,504,-90*sign))
    block('Bridge',0,0,352,480,2080,64)


def vector(v):
    return '('+','.join(f'{axis}={value:.6f}' for axis,value in zip('XYZ',v))+')'


def actor(label, number, loc, scale=None, pitch=0, yaw=0):
    cls,component,root = ('StaticMeshActor','StaticMeshComponent','StaticMeshComponent0') if scale else (
        'PlayerStart','CapsuleComponent','CollisionCapsule')
    lines = [f'Begin Actor Class=/Script/Engine.{cls} Name=SY_{label}_{number}',
             f'   Begin Object Class=/Script/Engine.{component} Name="{root}"',
             '   End Object',f'   Begin Object Name="{root}"']
    if scale:
        lines += ['      StaticMesh=StaticMesh\'/Engine/BasicShapes/Cube.Cube\'',
                  '      RelativeScale3D='+vector([v/100 for v in scale])]
    lines += ['      RelativeLocation='+vector(loc),
              f'      RelativeRotation=(Pitch={pitch:.6f},Yaw={yaw:.6f},Roll=0.000000)',
              '   End Object',f"   {component}={component}'{root}'",
              f"   RootComponent={component}'{root}'",f'   ActorLabel="SY {label} {number}"','End Actor']
    return '\n'.join(lines)


def export(out):
    layout()
    out.mkdir(parents=True,exist_ok=True)
    actors = ['Begin Map','Begin Level']
    obj = ['# DM-Switchyard | centimeters | Z up']
    im = Image.new('RGB',(1400,1050),'#0c1320')
    draw = ImageDraw.Draw(im)
    font = ImageFont.truetype('arial.ttf',24)
    draw.text((64,32),'DM–SWITCHYARD    /    48 × 32 m',fill='white',font=font)
    draw.text((64,982),'6 starts   /   Gold deck +3.84 m   /   Teal ramps   /   3.20 m underpass',font=font,fill='#aad7dc')
    for i,(label,loc,scale,pitch) in enumerate(blocks):
        actors.append(actor(label,i,loc,scale,pitch))
        obj.append(f'o {label}_{i}')
        a = math.radians(pitch)
        x,y,z = loc
        w,d,h = scale
        for up in (-h/2,h/2):
            for u,v in ((-w/2,-d/2),(w/2,-d/2),(w/2,d/2),(-w/2,d/2)):
                obj.append(f'v {x+u*math.cos(a)-up*math.sin(a):.4f} {y+v:.4f} {z+up*math.cos(a)+u*math.sin(a):.4f}')
        for face in ('4321','5678','1265','2376','3487','4158'):
            obj.append('f '+' '.join(str(i*8+int(k)) for k in face))
        w *= abs(math.cos(a))
        color = {'Floor':'#224059','Gallery':'#e0b276','Ramp':'#4aa39c','Bridge':'#e0b276'}.get(label,'#8495ac')
        draw.rectangle((700+x/4-w/8,524+y/4-d/8,700+x/4+w/8,524+y/4+d/8),fill=color,outline='#0c1320',width=2)
    for i,(x,y,z,yaw) in enumerate(starts):
        actors.append(actor('Start',i,(x,y,z),yaw=yaw))
        cx,cy = 700+x/4,524+y/4
        draw.ellipse((cx-14,cy-14,cx+14,cy+14),fill='white',outline='#0c1320',width=3)
    actors.extend(['End Level','Begin Surface','End Surface','End Map'])
    (out/'DM-Switchyard.t3d').write_text('\n'.join(actors)+'\n',encoding='ascii')
    (out/'DM-Switchyard.obj').write_text('\n'.join(obj)+'\n',encoding='ascii')
    im.save(out/'DM-Switchyard.png')


if __name__ == '__main__':
    export(Path('output/arena'))
