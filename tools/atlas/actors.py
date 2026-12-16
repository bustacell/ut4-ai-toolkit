"""Cooked UT4 package tables and tagged object properties."""

import io
import math
import struct
from pak import string, unpack


def _read_ftext(raw):
    """Extract source text from a UE4 Base FText payload when present."""
    if not raw or len(raw) < 5:
        return ''
    try:
        f = io.BytesIO(raw)
        _, htype = unpack(f, 'IB')
        if htype == 0:
            string(f)
            string(f)
            return string(f).strip()
    except Exception:
        return ''
    return ''


def _rot_local_to_world(loc, rot_deg, local_vec, scale=(1.0, 1.0, 1.0)):
    """Transform an actor-local UE4 vector by FRotator(Pitch, Yaw, Roll), scale and location."""
    pitch, yaw, roll = (math.radians(a) for a in rot_deg)
    lx, ly, lz = local_vec[0] * scale[0], local_vec[1] * scale[1], local_vec[2] * scale[2]
    cp, sp = math.cos(pitch), math.sin(pitch)
    cy, sy = math.cos(yaw), math.sin(yaw)
    cr, sr = math.cos(roll), math.sin(roll)
    # UE rotators use nose-up pitch and clockwise roll about forward.
    y1, z1 = ly * cr + lz * sr, -ly * sr + lz * cr
    x2, z2 = lx * cp - z1 * sp, lx * sp + z1 * cp
    x3, y3 = x2 * cy - y1 * sy, x2 * sy + y1 * cy
    return (loc[0] + x3, loc[1] + y3, loc[2] + z2)


class Package:
    def __init__(self, data):
        f = io.BytesIO(data)
        if unpack(f, 'Ii') != (0x9e2a83c1, -7):
            raise ValueError('Expected UT4 cooked package')
        f.seek(24)
        self.header, = unpack(f, 'i')
        string(f)
        flags, nn, no, _, _, ne, eo, ni, io_start = unpack(f, '9I')
        f.seek(no)
        self.names = []
        for _ in range(nn):
            self.names.append(string(f))
            f.read(4)
        self.names_by_id = {0: 'None'}
        for i in range(ni):
            idx, = struct.unpack_from('<i', data, io_start + 28*i + 20)
            self.names_by_id[-1-i] = self.names[idx]
        self.exports = {}
        for i in range(1, ne+1):
            cls, _, _, outer, name, num, _, size, offset = struct.unpack_from(
                '<7iqq', data, eo + (i-1)*104)
            self.names_by_id[i] = self.names[name]
            self.exports[i] = cls, outer, offset, size
        self.data = data

    def cls(self, i):
        return self.names_by_id[self.exports[i][0]]

    def tags(self, f):
        """Read one None-terminated property list from a bounded object stream."""
        def fname():
            return self.names[unpack(f, 'ii')[0]]
        while True:
            key = fname()
            if key == 'None':
                break
            kind = fname()
            length, index = unpack(f, 'ii')
            if kind == 'StructProperty':
                kind = fname()
                f.read(16)
            elif kind in ('ByteProperty', 'EnumProperty', 'ArrayProperty', 'SetProperty'):
                fname()
            elif kind == 'MapProperty':
                fname()
                fname()
            elif kind == 'BoolProperty':
                f.read(1)
            if unpack(f, 'B')[0]:
                f.read(16)
            raw = f.read(length)
            if len(raw) != length:
                raise ValueError('Truncated property')
            yield key, kind, raw

    def stream(self, i):
        _, _, pos, size = self.exports[i]
        return io.BytesIO(self.data[pos:pos+size])

    def props(self, i):
        out = {}
        for key, kind, raw in self.tags(self.stream(i)):
            length = len(raw)
            if kind in ('Vector', 'Rotator') and length == 12:
                out[key] = struct.unpack('<3f', raw)
            elif length in (1, 4):
                out[key] = int.from_bytes(raw, 'little', signed=length==4)
        return out

    def _transform_translation(self, raw):
        f = io.BytesIO(raw)
        for key, kind, val in self.tags(f):
            if key == 'Translation' and kind == 'Vector' and len(val) == 12:
                return struct.unpack('<3f', val)
        return None

    def summary(self):
        """Extract UTLevelSummary metadata (Title, Author, Description, player counts)."""
        info = {}
        for i in self.exports:
            if self.cls(i) != 'UTLevelSummary':
                continue
            for key, kind, raw in self.tags(self.stream(i)):
                if kind == 'StrProperty' and raw:
                    info[key] = string(io.BytesIO(raw)).strip()
                elif kind == 'TextProperty':
                    txt = _read_ftext(raw)
                    if txt:
                        info[key] = txt
                elif kind == 'IntProperty' and len(raw) == 4:
                    info[key] = struct.unpack('<i', raw)[0]
            break
        return info

    def movers(self):
        """Extract UT4 vertical lifts (Generic_Lift_C, Lea_LiftNew_C) with travel vectors."""
        for i in self.exports:
            if self.cls(i) not in ('Generic_Lift_C', 'Lea_LiftNew_C'):
                continue
            tags = {k: (kind, raw) for k, kind, raw in self.tags(self.stream(i))}
            if 'RootComponent' not in tags or len(tags['RootComponent'][1]) != 4:
                continue
            root = struct.unpack('<i', tags['RootComponent'][1])[0]
            if root not in self.exports:
                continue
            tr = self.props(root)
            loc = tr.get('RelativeLocation')
            if not loc or tr.get('AttachParent'):
                continue
            rot = tr.get('RelativeRotation', (0.0, 0.0, 0.0))
            dest_raw = tags.get('Lift Destination', (None, b''))[1]
            dest = struct.unpack('<3f', dest_raw) if len(dest_raw) == 12 else (0.0, 0.0, 400.0)
            half = 84.0
            yaw = math.radians(rot[1])
            cy, sy = math.cos(yaw), math.sin(yaw)
            poly = [
                [round(loc[0] + sx * cy - sy0 * sy), round(loc[1] + sx * sy + sy0 * cy)]
                for sx, sy0 in ((-half, -half), (half, -half), (half, half), (-half, half))
            ]
            yield dict(poly=poly, z=float(loc[2]),
                       travel=[[float(dest[0]), float(dest[1]), float(dest[2])]],
                       lift=abs(dest[2]) >= 40.0)

    def things(self):
        rally_idx = 0
        for i in self.exports:
            cls = self.cls(i)
            c = cls.lower()

            if cls == 'UTBlitzFlagSpawner_C':
                props = self.props(i)
                root = props.get('RootComponent')
                if root in self.exports:
                    tr = self.props(root)
                    if 'RelativeLocation' in tr:
                        yield dict(cat='flag', cls='BlitzFlag', actor=cls,
                                   loc=tr['RelativeLocation'], yaw=0, team=0)
                continue

            if cls == 'UTBlitzDeliveryPoint_C':
                props = self.props(i)
                root = props.get('RootComponent')
                if root in self.exports:
                    tr = self.props(root)
                    if 'RelativeLocation' in tr:
                        yield dict(cat='goal', cls='BlitzDelivery', actor=cls,
                                   loc=tr['RelativeLocation'], yaw=0, team=1)
                continue

            if cls == 'BP_RallyPoint_C':
                props = self.props(i)
                root = props.get('RootComponent')
                if root in self.exports:
                    tr = self.props(root)
                    if 'RelativeLocation' in tr:
                        rally_idx += 1
                        yield dict(cat='controlpoint', cls='RallyPoint', actor=cls,
                                   loc=tr['RelativeLocation'], yaw=0, team=255,
                                   label=f'R{rally_idx}')
                continue

            categories = {'utplayerstart':'spawn', 'playerstart':'spawn', 'utteamplayerstart':'spawn',
                          'utredflagbase_c':'flag', 'utblueflagbase_c':'flag',
                          'weaponbase_c':'weapon', 'armorbase_c':'armor',
                          'powerupbase_c':'powerup', 'basejumppad_c':'jumppad',
                          'bp_ctfflagbase_c':'flag', 'bp_teleporter_new_c':'teleporter'}
            cat = categories.get(c)
            if c.startswith('health_'):
                cat = 'health'
            if c.startswith('basejumppad'):
                cat = 'jumppad'
            if 'ammopickup' in c:
                cat = 'ammo'
            if not cat:
                continue

            tags = {k: (kind, raw) for k, kind, raw in self.tags(self.stream(i))}
            props = self.props(i)
            root = props.get('RootComponent')
            if root not in self.exports:
                continue
            transform = self.props(root)
            if 'RelativeLocation' not in transform or transform.get('AttachParent'):
                continue
            loc = transform['RelativeLocation']
            rot = transform.get('RelativeRotation', (0.0, 0.0, 0.0))
            scale = transform.get('RelativeScale3D', (1.0, 1.0, 1.0))

            item = props.get('WeaponType') or props.get('InventoryType')
            label = self.names_by_id.get(item, cls).removeprefix('BP_').removesuffix('_C')
            llow = label.lower()
            if llow in ('jumpboots', 'udamage', 'invis', 'berserk'):
                cat = 'powerup'
            elif llow.startswith('armor_'):
                cat = 'armor'

            if c.startswith(('utred', 'utblue')):
                team = int('blue' in c)
            elif c == 'bp_ctfflagbase_c':
                team = props.get('TeamNum', 0)
            else:
                team = props.get('TeamNum', 0 if c == 'utteamplayerstart' else 255)

            entry = dict(cat=cat, cls=label, actor=cls, loc=loc,
                         yaw=round(rot[1] * 65536 / 360), team=team)

            if cat == 'teleporter' and 'TeleportTarget' in tags:
                t_loc = self._transform_translation(tags['TeleportTarget'][1])
                if t_loc:
                    entry['dest'] = _rot_local_to_world(loc, rot, t_loc, scale)
            elif cat == 'jumppad' and 'JumpTarget' in tags and len(tags['JumpTarget'][1]) == 12:
                jt = struct.unpack('<3f', tags['JumpTarget'][1])
                dst = _rot_local_to_world(loc, rot, jt, scale)
                entry['dest'] = dst
                entry['kick'] = (dst[0] - loc[0], dst[1] - loc[1], max(dst[2] - loc[2], 300.0))

            yield entry
