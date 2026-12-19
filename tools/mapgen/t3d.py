"""Small UT4 level authoring library. Positions and dimensions are in centimeters."""
import hashlib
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
    'belt': ('Pickups/Armor/ArmorBase', 'Pickups/Armor/Armor_ShieldBelt'),
    'chest': ('Pickups/Armor/ArmorBase', 'Pickups/Armor/Armor_Chest'),
    'pads': ('Pickups/Armor/ArmorBase', 'Pickups/Armor/Armor_ThighPads'),
    'flak': ('Weapons/WeaponBase', 'Weapons/Flak/BP_FlakCannon'),
    'rockets': ('Weapons/WeaponBase', 'Weapons/RocketLauncher/BP_RocketLauncher'),
    'sniper': ('Weapons/WeaponBase', 'Weapons/Sniper/BP_Sniper'),
    'shock': ('Weapons/WeaponBase', 'Weapons/ShockRifle/ShockRifle'),
    'link': ('Weapons/WeaponBase', 'Weapons/LinkGun/BP_LinkGun'),
    'minigun': ('Weapons/WeaponBase', 'Weapons/Minigun/BP_Minigun'),
    'flak_ammo': ('Weapons/Flak/FlakAmmoPickup', None),
    'rocket_ammo': ('Weapons/RocketLauncher/RocketAmmoPickup', None),
    'sniper_ammo': ('Weapons/Sniper/SniperAmmoPickup', None),
    'shock_ammo': ('Weapons/ShockRifle/ShockAmmoPickup', None),
    'link_ammo': ('Weapons/LinkGun/LinkAmmoPickup', None),
    'minigun_ammo': ('Weapons/Minigun/MinigunAmmoPickup', None),
}
FLAGS = ('UTRedFlagBase', 'UTBlueFlagBase')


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


def brush(size, name='Model_UT4Bounds'):
    """Box volume. Each face is wound outwards."""
    x,y,z = [v/2 for v in size]
    v = [(i,j,k) for k in (-z,z) for i,j in [(-x,-y),(x,-y),(x,y),(-x,y)]]
    lines = [f'Begin Brush Name={name}','   Begin PolyList']
    for face in ('0321','4567','0154','1265','2376','3047'):
        lines.append('      Begin Polygon Flags=0')
        for idx in face:
            lines.append('         Vertex '+','.join(f'{a:+.6f}' for a in v[int(idx)]))
        lines.append('      End Polygon')
    return lines+['   End PolyList','End Brush',f"Brush=Model'{name}'"]


def surface(material):
    """Material path: a name from MATERIALS, a path below RestrictedAssets/Environments, or a full /Game/ path."""
    if material in MATERIALS:
        return SHELL+MATERIALS[material]
    if material.startswith('/Game/'):
        return material
    if '/' in material:
        return '/Game/RestrictedAssets/Environments/'+material
    raise ValueError(material)


def polygon(verts, material, tile):
    """One brush face. The texture lies flat in world space and repeats every `tile` cm. With tile = (right, down), two
    world directions, the texture covers the face exactly once, like a picture: on a floor seen while looking along +x,
    right is (0,1,0) and down is (-1,0,0)."""
    a,b,c = verts[:3]
    u,v = [q-p for p,q in zip(a,b)],[q-p for p,q in zip(a,c)]
    n = (u[1]*v[2]-u[2]*v[1],u[2]*v[0]-u[0]*v[2],u[0]*v[1]-u[1]*v[0])
    size = math.sqrt(sum(x*x for x in n))
    n = [x/size for x in n]
    origin = (0,0,0)
    if isinstance(tile,tuple):
        sides = []
        for d in tile:
            reach = [sum(x*y for x,y in zip(p,d)) for p in verts]
            sides.append(([x*100/(max(reach)-min(reach)) for x in d],min(reach)))
            origin = [o+x*min(reach) for o,x in zip(origin,d)]
        (tu,_),(tv,_),tile = *sides,100
    elif abs(n[2])>.7:
        tu,tv = (1,0,0),(0,1,0)
    else:
        flat = math.hypot(n[0],n[1])
        tu,tv = (-n[1]/flat,n[0]/flat,0),(0,0,-1)
    def row(v):
        return ','.join(f'{x:+013.6f}' for x in v)
    k = 100/tile                        # the engine repeats a brush texture every 100 / |TextureU| cm
    path = surface(material)
    return ['Begin Polygon Texture='+asset(path)+' Flags=0',
            '   Origin   '+row(origin),'   Normal   '+row(n),
            '   TextureU '+row([x*k for x in tu]),'   TextureV '+row([x*k for x in tv])
            ]+['   Vertex   '+row(v) for v in verts]+['End Polygon']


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

    def solid(self, faces, group='Structure', tile=256):
        """Convex brush from [(vertices, material)] or [(vertices, material, tile)]: any shape, exact texture scale."""
        points = [p for f in faces for p in f[0]]
        mid = [sum(p[i] for p in points)/len(points) for i in range(3)]
        out = []
        for face in faces:
            verts,material = [tuple(map(float,v)) for v in face[0]],face[1]
            surface(material)
            a,b,c = verts[:3]
            u,v = [q-p for p,q in zip(a,b)],[q-p for p,q in zip(a,c)]
            n = (u[1]*v[2]-u[2]*v[1],u[2]*v[0]-u[0]*v[2],u[0]*v[1]-u[1]*v[0])
            if sum(x*(p-m) for x,p,m in zip(n,a,mid))<0:
                verts.reverse()
            out.append((verts,material,face[2] if len(face)>2 else tile))
        self.add('brush',(0,0,0),faces=out,solid=True,group=group)

    def light(self, loc, rgb, intensity=6000, radius=1750, baked=False):
        """baked: static light with shadows, for maps whose lighting is built (editor.py build --light)."""
        self.add('light',loc,color=rgb,intensity=intensity,radius=radius,baked=baked)

    def mesh(self, path, loc, rot=(0,0,0), scale=1.0, solid=True):
        """Stock static mesh, path below /Game/."""
        self.add('prop',loc,rot,path=path if path.startswith('/Game/') else '/Game/'+path,scale=scale,solid=solid)

    def blueprint(self, path, loc, rot=(0,0,0), scale=1.0, root='DefaultSceneRoot', comp='SceneComponent', props=()):
        """Stock blueprint actor (fire, torch, banner), path below /Game/. root: the name of its root component."""
        self.add('blueprint',loc,rot,path=path if path.startswith('/Game/') else '/Game/'+path,
                 scale=scale,root=root,comp=comp,props=list(props))

    def banner(self, team, loc, yaw=0, scale=2.0):
        """Hanging team banner: team 0 red, 1 blue."""
        self.blueprint('RestrictedAssets/Environments/TeamDecos/Blueprints/BP_TeamDeco_Banner',loc,(0,yaw,0),scale,
                       'RootArrow','ArrowComponent',['Team=NewEnumerator1'] if team else [])

    def flag(self, team, x, y, floor, yaw=0):
        """Flag base of a CTF map: team 0 red, 1 blue."""
        self.add('flag',(x,y,floor),(0,yaw,0),team=team)

    def spawn(self, x, y, floor, yaw, team=None):
        self.add('spawn',(x,y,floor+120),(0,yaw,0),team=team)

    def pickup(self, item, x, y, floor):
        if item not in PICKUPS:
            raise ValueError(item)
        self.add('pickup',(x,y,floor+80),item=item)

    def bounds(self, loc, size):
        """Where bots may walk. The light build gets the same box."""
        self.add('bounds',loc,size=size)

    def reflection(self, loc, radius):
        """Reflection capture: without one, metal and polished stone stay black."""
        self.add('reflection',loc,radius=radius)

    def look(self, exposure=1.0, bloom=.6, occlusion=.6, tint=None, contrast=None, saturation=None):
        """Post processing of the whole map. A fixed exposure keeps screenshots and film takes comparable."""
        self.add('look',(0,0,0),exposure=exposure,bloom=bloom,occlusion=occlusion,tint=tint,contrast=contrast,
                 saturation=saturation)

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
        elif k=='prop':
            cls,comp,root = 'StaticMeshActor','StaticMeshComponent','StaticMeshComponent0'
            s = a['scale'] if isinstance(a['scale'],(tuple,list)) else (a['scale'],)*3
            t += [f"StaticMesh=StaticMesh'{asset(a['path'])}'",'RelativeScale3D='+vector(s),'Mobility=Static']
            if not a['solid']:
                t += ['BodyInstance=(CollisionProfileName="NoCollision",CollisionEnabled=NoCollision)',
                      'bCanEverAffectNavigation=False']
        elif k=='brush':
            cls,comp,root = 'Brush','BrushComponent','BrushComponent0'
            model = f'Model_AI{i}'
            t.append(f"Brush=Model'{model}'")
            extra = ['BrushType=Brush_Add',f'Begin Brush Name={model}','   Begin PolyList']
            for n,f in enumerate(a['faces']):
                extra += ['      '+s for s in polygon(*f)]
            extra += ['   End PolyList','End Brush',f"Brush=Model'{model}'",f'BrushComponent={root}']
        elif k=='flag':
            cls = asset('/Game/RestrictedAssets/Proto/UT3_Pickups/Flag/'+FLAGS[a['team']])+'_C'
            comp,root = 'SceneComponent','DummyRoot'
        elif k=='blueprint':
            cls,comp,root = asset(a['path'])+'_C',a['comp'],a['root']
            t.append('RelativeScale3D='+vector((a['scale'],)*3))
            extra = list(a['props'])
        elif k=='reflection':
            cls,comp,root = 'SphereReflectionCapture','SphereReflectionCaptureComponent','NewReflectionComponent'
            t.append(f'InfluenceRadius={a["radius"]:.3f}')
            extra = [f'CaptureComponent={root}']
        elif k=='look':
            cls,comp,root = 'PostProcessVolume','BrushComponent','BrushComponent0'
            s = dict(AutoExposureMinBrightness=a['exposure'],AutoExposureMaxBrightness=a['exposure'],
                     BloomIntensity=a['bloom'],AmbientOcclusionIntensity=a['occlusion'],AmbientOcclusionRadius=120,
                     VignetteIntensity=.35,SceneFringeIntensity=0,GrainIntensity=0,MotionBlurAmount=0,
                     LensFlareIntensity=0)
            pairs = [f'bOverride_{p}=True' for p in s]+[f'{p}={v:.4f}' for p,v in s.items()]
            for p,v in (('SceneColorTint',a['tint']),):
                if v:
                    pairs += [f'bOverride_{p}=True','%s=(R=%.4f,G=%.4f,B=%.4f,A=1.0)' % (p,*v)]
            for p,v in (('ColorContrast',a['contrast']),('ColorSaturation',a['saturation'])):
                if v:
                    pairs += [f'bOverride_{p}=True',f'{p}=(X={v:.4f},Y={v:.4f},Z={v:.4f},W=1.0)']
            extra = ['Settings=('+','.join(pairs)+')','bUnbound=True']+brush((200,200,200),f'Model_AI{i}')
        elif k=='spawn' and a.get('team') is not None:
            cls,comp,root = '/Script/UnrealTournament.UTTeamPlayerStart','CapsuleComponent','CollisionCapsule'
            extra = [f"TeamNum={a['team']}"]
        elif k=='spawn':
            cls,comp,root = 'PlayerStart','CapsuleComponent','CollisionCapsule'
        elif k=='light':
            cls,comp,root = 'PointLight','PointLightComponent','LightComponent0'
            r,g,b = a['color']
            t += ['Mobility=Static','SourceRadius=24.0'] if a.get('baked') else ['Mobility=Movable','CastShadows=False']
            t += [f'Intensity={a["intensity"]:.3f}',
                  f'AttenuationRadius={a["radius"]:.3f}',f'LightColor=(B={b},G={g},R={r},A=255)']
            # Baked light is filed under this id: without one the editor calls every surface unbuilt.
            t.append('LightGuid='+hashlib.md5(f'{self.name}/light/{i}'.encode()).hexdigest().upper())
            extra = [f"PointLightComponent=PointLightComponent'{root}'",f"LightComponent=PointLightComponent'{root}'"]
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
        body = component(comp,root,t,declare=k not in ('pickup','flag','blueprint'))+extra
        model = next((x for x in extra if x.startswith('Begin Brush Name=')),None)
        if model:
            # the component refers to the brush, so the engine must know its name first: else bots get no bounds
            body[2:2] = [model,'End Brush']
            if k!='brush':
                name = model.split('=')[1]
                body.insert(body.index(f'Begin Object Name="{root}"')+1,f"   Brush=Model'{name}'")
        body += [f"RootComponent={comp}'{root}'",f'ActorLabel="{label}"']
        return [f'Begin Actor Class={full} Name={label}']+['   '+s for s in body]+['End Actor']

    def write(self, folder):
        folder = Path(folder)
        folder.mkdir(parents=True,exist_ok=True)
        # UT4's importer renames the open package to the first Name= after Begin Map, even an actor's.
        lines = [f'Begin Map Name=/Game/Maps/AI/{self.name}','Begin Level']
        for i,a in enumerate(self.actors):
            lines.extend(self.serialize(i,a))
            if a['kind']=='bounds' and any(b.get('baked') for b in self.actors):
                box = [s.replace('NavMeshBoundsVolume','LightmassImportanceVolume').replace('AI_bounds','AI_lightbox')
                       .replace('Model_UT4Bounds','Model_UT4Light') for s in self.serialize(i,a)]
                lines.extend(box)
        lines.extend(['End Level','Begin Surface','End Surface','End Map',''])
        (folder/(self.name+'.t3d')).write_bytes('\r\n'.join(lines).encode('ascii'))
        (folder/(self.name+'.layout.json')).write_text(
            json.dumps(dict(name=self.name,actors=self.actors),indent=2),encoding='utf8')
        return folder/(self.name+'.t3d')
