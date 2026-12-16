"""Small UT4 level authoring library. Positions and dimensions are in centimeters."""
from dataclasses import dataclass, field
import math
from pathlib import Path
import json
import re

SHELL = '/Game/RestrictedAssets/Environments/ShellResources/Materials/'
MATERIALS = {
    'deck': 'Tech/M_Shell_Sci_Floor_A',
    'metal': 'Industrial/M_Shell_Metal_IND_B',
    'plate': 'Tech/M_Shell_Sci_ShipWall_B',
    'panel': 'Tech/M_Shell_Sci_Wall_A',
    'rib': 'Industrial/M_Shell_IND_Ribbed',
    'cyan': 'Vortex/G_BlueGlow_Med',
    'amber': 'Vortex/G_OrangeGlow_light',
    'white': 'Misc/M_Shell_Emissive_A',
    'red': 'Industrial/M_Shell_PaintedMetal_IND_A_RED',
    'blue': 'Industrial/M_Shell_PaintedMetal_IND_A_BLUE',
}
PICKUPS = {
    'health': ('Pickups/Health/Health_Medium', None),
    'vial': ('Pickups/Health/Health_Small', None),
    'chest': ('Pickups/Armor/ArmorBase', 'Pickups/Armor/Armor_Chest'),
    'pads': ('Pickups/Armor/ArmorBase', 'Pickups/Armor/Armor_ThighPads'),
    'flak': ('Weapons/WeaponBase', 'Weapons/Flak/BP_FlakCannon'),
    'rockets': ('Weapons/WeaponBase', 'Weapons/RocketLauncher/BP_RocketLauncher'),
    'sniper': ('Weapons/WeaponBase', 'Weapons/Sniper/BP_Sniper'),
}


def asset(path):
    return path+'.'+path.split('/')[-1]


def vector(v):
    return '('+','.join(f'{axis}={value:.5f}' for axis,value in zip('XYZ',v))+')'


def transform(loc, rot):
    p,y,r = rot
    return ['RelativeLocation='+vector(loc),
            f'RelativeRotation=(Pitch={p:.5f},Yaw={y:.5f},Roll={r:.5f})']


def component(cls, name, props, declare=True):
    head = [f'Begin Object Class=/Script/Engine.{cls} Name="{name}"','End Object'] if declare else []
    return head+[f'Begin Object Name="{name}"']+['   '+s for s in props]+['End Object']


def brush(size):
    """Convex nav volume. Each face is wound outwards."""
    x,y,z = [v/2 for v in size]
    v = [(i,j,k) for k in (-z,z) for i,j in [(-x,-y),(x,-y),(x,y),(-x,y)]]
    lines = ['Begin Brush Name=Model_UT4Bounds','   Begin PolyList']
    for face in ('0321','4567','0154','1265','2376','3047'):
        lines.append('      Begin Polygon Flags=0')
        for idx in face:
            lines.append('         Vertex '+','.join(f'{a:+.6f}' for a in v[int(idx)]))
        lines.append('      End Polygon')
    return lines+['   End PolyList','End Brush',"Brush=Model'Model_UT4Bounds'"]


@dataclass
class Level:
    name: str
    actors: list = field(default_factory=list)

    def __post_init__(self):
        if not re.fullmatch(r'(?:DM|CTF|FR)-[A-Za-z0-9_]{1,42}',self.name):
            raise ValueError('Use a short UT4 map name with a mode prefix')

    def add(self, kind, loc, rot=(0,0,0), **params):
        if len(loc)!=3 or len(rot)!=3 or not all(math.isfinite(x) for x in (*loc,*rot)):
            raise ValueError('Invalid transform')
        self.actors.append(dict(kind=kind,loc=loc,rot=rot,**params))

    def box(self, loc, size, material='metal', yaw=0, pitch=0, roll=0, solid=True, group='Structure'):
        if material not in MATERIALS or len(size)!=3 or not all(0<x<100000 for x in size):
            raise ValueError((material,size))
        self.add('mesh',loc,(pitch,yaw,roll),size=size,material=material,solid=solid,group=group)

    def ramp(self, start, end, width, material='deck', thickness=48):
        """Centerline endpoints lie on the top surface, even on reversed slopes."""
        x,y,z = (b-a for a,b in zip(start,end))
        yaw = math.atan2(y,x)
        angle = math.atan2(z,math.hypot(x,y))
        if abs(math.degrees(angle))>32:
            raise ValueError('Ramp too steep for this layout')
        normal = (-math.sin(angle)*math.cos(yaw),-math.sin(angle)*math.sin(yaw),math.cos(angle))
        center = [(a+b-thickness*n)/2 for a,b,n in zip(start,end,normal)]
        self.box(center,(math.dist(start,end),width,thickness),material,math.degrees(yaw),
                 math.degrees(angle),group='Ramp')

    def light(self, loc, rgb, intensity=6000, radius=1750):
        self.add('light',loc,color=rgb,intensity=intensity,radius=radius)

    def spawn(self, x, y, floor, yaw):
        self.add('spawn',(x,y,floor+120),(0,yaw,0))

    def pickup(self, item, x, y, floor):
        if item not in PICKUPS:
            raise ValueError(item)
        self.add('pickup',(x,y,floor+80),item=item)

    def bounds(self, loc, size):
        self.add('bounds',loc,size=size)

    def serialize(self, i, a):
        k = a['kind']
        label = f"AI_{a.get('group',k)}_{i:04d}"
        t = transform(a['loc'],a['rot'])
        extra = []
        if k=='mesh':
            cls,comp,root = 'StaticMeshActor','StaticMeshComponent','StaticMeshComponent0'
            surface = asset(SHELL+MATERIALS[a['material']])
            t += ["StaticMesh=StaticMesh'/Engine/BasicShapes/Cube.Cube'",
                  'RelativeScale3D='+vector([v/100 for v in a['size']]),
                  f"OverrideMaterials(0)=MaterialInterface'{surface}'",
                  'Mobility=Static','CastShadow=False']
            if not a['solid']:
                t += ['BodyInstance=(CollisionProfileName="NoCollision",CollisionEnabled=NoCollision)',
                      'bCanEverAffectNavigation=False']
        elif k=='spawn':
            cls,comp,root = 'PlayerStart','CapsuleComponent','CollisionCapsule'
        elif k=='light':
            cls,comp,root = 'PointLight','PointLightComponent','LightComponent0'
            r,g,b = a['color']
            t += ['Mobility=Movable','CastShadows=False',f'Intensity={a["intensity"]:.3f}',
                  f'AttenuationRadius={a["radius"]:.3f}',f'LightColor=(B={b},G={g},R={r},A=255)']
            extra = [f"LightComponent=PointLightComponent'{root}'"]
        elif k=='bounds':
            cls,comp,root = 'NavMeshBoundsVolume','BrushComponent','BrushComponent0'
            extra = brush(a['size'])
        elif k=='pickup':
            base,item = PICKUPS[a['item']]
            path = '/Game/RestrictedAssets/'
            cls = asset(path+base)+'_C'
            comp,root = 'CapsuleComponent','Capsule'
            if item:
                prop = 'WeaponType' if base.startswith('Weapons') else 'InventoryType'
                extra.append(f"{prop}=BlueprintGeneratedClass'{asset(path+item)}_C'")
        else:
            raise ValueError(k)
        full = cls if cls.startswith('/') else '/Script/Engine.'+cls
        body = component(comp,root,t,declare=k!='pickup')+extra
        body += [f"RootComponent={comp}'{root}'",f'ActorLabel="{label}"']
        return [f'Begin Actor Class={full} Name={label}']+['   '+s for s in body]+['End Actor']

    def write(self, folder):
        folder = Path(folder)
        folder.mkdir(parents=True,exist_ok=True)
        lines = ['Begin Map','Begin Level']
        for i,a in enumerate(self.actors):
            lines.extend(self.serialize(i,a))
        lines.extend(['End Level','Begin Surface','End Surface','End Map',''])
        (folder/(self.name+'.t3d')).write_bytes('\r\n'.join(lines).encode('ascii'))
        (folder/(self.name+'.layout.json')).write_text(
            json.dumps(dict(name=self.name,actors=self.actors),indent=2),encoding='utf8')
        return folder/(self.name+'.t3d')
