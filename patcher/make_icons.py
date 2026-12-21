"""Make the Manager's figure pictures (BattlegroundsManager/icons/<id>.png) from your own copy of the game.

The pictures are the game's own portrait textures, so they are not shipped with this project:
this script reads them from Game.iga (inside the game's OBB file) and writes 256x256 PNGs.

usage: py -I make_icons.py <the game's main.29...obb, or Game.iga> [outdir]
"""
import json, os, struct, sys, zlib

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from igaextract import Iga

PORTAL = os.path.normpath(os.path.join(HERE, '..', 'BattlegroundsManager'))


def png(wd, ht, rows):
    def chunk(t, b):
        return struct.pack('>I', len(b)) + t + b + struct.pack('>I', zlib.crc32(t + b) & 0xffffffff)
    raw = b''.join(b'\0' + r for r in rows)
    return (b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', wd, ht, 8, 6, 0, 0, 0)) +
            chunk(b'IDAT', zlib.compress(raw, 9)) + chunk(b'IEND', b''))


def decode(tex, size):
    """RGBA4444 texture of size x size (rows stored bottom first) -> 256x256 RGBA rows, top first."""
    px = tex[len(tex) - size * size * 2:]
    k = size // 256                      # box filter down to 256
    rows = []
    for y in range(255, -1, -1):
        r = bytearray()
        for x in range(256):
            acc = [0, 0, 0, 0]
            for dy in range(k):
                o = ((k * y + dy) * size + k * x) * 2
                for dx in range(0, 2 * k, 2):
                    v = px[o + dx] | px[o + dx + 1] << 8
                    acc[0] += v >> 12 & 15; acc[1] += v >> 8 & 15; acc[2] += v >> 4 & 15; acc[3] += v & 15
            r += bytes(c * 17 // (k * k) for c in acc)
        rows.append(bytes(r))
    return rows


def open_iga(path):
    """Game.iga itself, or the OBB, which is an outer IGA archive holding Game.iga uncompressed."""
    outer = Iga(path)
    k = next((i for i, n in enumerate(outer.names) if n.lower().endswith('game.iga')), None)
    if k is None:
        return outer, None
    off, _, size, mode = outer.infos[k]
    assert mode == 0xffffffff, 'Game.iga is expected to be stored uncompressed in the OBB'
    tmp = os.path.join(os.path.dirname(os.path.abspath(path)), '_Game.iga.tmp')
    with open(tmp, 'wb') as dst:
        outer.f.seek(off)
        while size:
            b = outer.f.read(min(size, 1 << 22))
            dst.write(b); size -= len(b)
    outer.f.close()
    return Iga(tmp), tmp


def main(src, out=os.path.join(PORTAL, 'icons')):
    table = json.load(open(os.path.join(PORTAL, 'icon_textures.json'), encoding='utf-8'))
    iga, tmp = open_iga(src)
    try:
        index = {n: i for i, n in enumerate(iga.names)}
        os.makedirs(out, exist_ok=True)
        for gid, name in table['textures'].items():
            tex = iga.read(index[table['prefix'] + name])
            size = 512 if len(tex) >= 512 * 512 * 2 and '!Portrait_' in name else 256
            with open(os.path.join(out, gid + '.png'), 'wb') as f:
                f.write(png(256, 256, decode(tex, size)))
        print('wrote %d pictures to %s' % (len(table['textures']), out))
    finally:
        if tmp:
            iga.f.close()
            try: os.remove(tmp)
            except OSError: pass


if __name__ == '__main__':
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    main(*sys.argv[1:3])
