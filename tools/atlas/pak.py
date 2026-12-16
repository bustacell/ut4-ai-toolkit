"""Read the unencrypted v3 pak format shipped with UT4."""
import hashlib
import io
import struct
import zlib
from pathlib import Path


def unpack(stream, fmt):
    fmt = '<' + fmt
    return struct.unpack(fmt, stream.read(struct.calcsize(fmt)))


def string(stream):
    n, = unpack(stream, 'i')
    return stream.read(abs(n) * (2 if n < 0 else 1)).decode(
        'utf-16le' if n < 0 else 'utf8').rstrip('\0')


def entry(stream):
    offset, size, raw, codec, sha = unpack(stream, 'qqqI20s')
    blocks = [unpack(stream, 'qq') for _ in range(unpack(stream, 'i')[0])] if codec else []
    encrypted, chunk = unpack(stream, 'BI')
    return offset, size, raw, codec, sha, blocks, encrypted


class Pak:
    def __init__(self, path):
        self.path = Path(path)
        with self.path.open('rb') as f:
            f.seek(-44, 2)
            magic, version, offset, size, sha = unpack(f, 'IIqq20s')
            if magic != 0x5a6f12e1 or version != 3:
                raise ValueError(f'Expected UT4 pak v3 in {path}')
            f.seek(offset)
            data = f.read(size)
        if hashlib.sha1(data).digest() != sha:
            raise ValueError('Bad pak index checksum')
        index = io.BytesIO(data)
        self.mount = string(index)
        self.maps = {}
        for _ in range(unpack(index, 'i')[0]):
            name = string(index)
            record = entry(index)
            if name.lower().endswith('.umap'):
                self.maps[name] = record

    def read(self, name):
        offset, size, raw, codec, sha, blocks, encrypted = self.maps[name]
        if encrypted or codec not in (0, 1):
            raise ValueError('Unsupported encryption or compression')
        with self.path.open('rb') as f:
            f.seek(offset)
            entry(f)
            data = f.read(size)
        if hashlib.sha1(data).digest() != sha:
            raise ValueError('Bad map checksum')
        if codec:
            base = blocks[0][0]
            data = b''.join(zlib.decompress(data[a-base:b-base]) for a,b in blocks)
        if len(data) != raw:
            raise ValueError('Map size mismatch')
        return data
