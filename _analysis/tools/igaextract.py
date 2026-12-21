"""Extract files from a Vicarious Visions IGA v10 archive (Skylanders Battlegrounds).
Layout: header(0x38) | hashes u32[n] | file info {offset, ?, size, mode} u32x4[n] | block tables
u32[large] u16[medium] u8[small] | ... | name table at hdr[10].
mode 0xffffffff = stored; else block index = mode & 0xffffff into one of the block tables. A block entry
is (offset from the file start in 0x20-byte units) | top bit = LZ4-compressed chunk (u16 length prefix).
Each block holds 0x8000 bytes of output. Usage: igaextract.py archive.iga outdir [substring ...]"""
import struct, sys, os, zlib

def lz4_block(src):
    out = bytearray(); i = 0; n = len(src)
    while i < n:
        tok = src[i]; i += 1; lit = tok >> 4
        if lit == 15:
            while True:
                b = src[i]; i += 1; lit += b
                if b != 255: break
        out += src[i:i + lit]; i += lit
        if i >= n: break
        off = src[i] | (src[i + 1] << 8); i += 2; ml = tok & 15
        if ml == 15:
            while True:
                b = src[i]; i += 1; ml += b
                if b != 255: break
        ml += 4; st = len(out) - off
        if off == 0 or st < 0: raise IndexError('bad offset')
        if off >= ml: out += out[st:st + ml]
        else:
            for k in range(ml): out.append(out[st + k])
    return bytes(out)

class Iga:
    def __init__(self, path):
        f = self.f = open(path, 'rb')
        hdr = self.hdr = struct.unpack('<4s13I', f.read(0x38)); n = hdr[3]
        f.seek(0x38 + 4 * n); self.infos = [struct.unpack('<4I', f.read(16)) for _ in range(n)]
        self.tables = [
            ([x & 0x7fffffff for x in struct.unpack('<%dI' % hdr[7], f.read(4 * hdr[7]))],
             [x >> 31 for x in struct.unpack('<%dI' % hdr[7], b'') ] if False else None, 0x80000000),
        ]
        f.seek(0x38 + 20 * n)
        self.L = struct.unpack('<%dI' % hdr[7], f.read(4 * hdr[7]))
        self.M = struct.unpack('<%dH' % hdr[8], f.read(2 * hdr[8]))
        self.S = f.read(hdr[9])
        f.seek(hdr[10]); nt = f.read(hdr[12]); offs = struct.unpack_from('<%dI' % n, nt, 0)
        self.names = [nt[o:nt.index(b'\0', o)].decode('latin1') for o in offs]

    def _try(self, info, table, top):
        off, _, size, mode = info
        bi = mode & 0xffffff; nblk = (size + 0x7fff) // 0x8000
        if bi + nblk > len(table): return None
        out = bytearray(); prev = -1; self.stored = 0
        for k in range(nblk):
            e = table[bi + k]; want = min(0x8000, size - len(out))
            if (e & (top - 1)) <= prev: return None
            prev = e & (top - 1)
            self.f.seek(off + (e & (top - 1)) * 0x20)
            if e & top:
                clen = struct.unpack('<H', self.f.read(2))[0]
                comp = self.f.read(clen)
                try:
                    chunk = zlib.decompress(comp, -15) if (mode >> 28) == 1 else lz4_block(comp)
                except (IndexError, zlib.error): return None
            else:
                chunk = self.f.read(want); self.stored += 1
            if len(chunk) != want: return None
            out += chunk
        return (self.stored, bytes(out))

    def read(self, i):
        info = self.infos[i]
        if info[3] == 0xffffffff:
            self.f.seek(info[0]); return self.f.read(info[2])
        good = [d for d in (self._try(info, t, top) for t, top in ((self.S, 0x80), (self.M, 0x8000), (self.L, 0x80000000))) if d is not None]
        best = min(g[0] for g in good) if good else None
        outs = {g[1] for g in good if g[0] == best}
        if len(outs) != 1:
            raise ValueError('%d candidate decodings for %s' % (len(outs), self.names[i]))
        return outs.pop()

if __name__ == '__main__':
    arc, outdir = sys.argv[1], sys.argv[2]; keys = sys.argv[3:]
    a = Iga(arc)
    for i, name in enumerate(a.names):
        if keys and not any(k in name for k in keys): continue
        try:
            data = a.read(i)
        except (ValueError, IndexError, struct.error, zlib.error) as e:
            print('SKIPPED', name, '(%s)' % e)
            continue
        p = os.path.join(outdir, name.split('Output/', 1)[-1])
        os.makedirs(os.path.dirname(p), exist_ok=True)
        open(p, 'wb').write(data)
        print(len(data), name)
