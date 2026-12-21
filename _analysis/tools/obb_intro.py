"""Build an OBB whose Game.iga carries the real intro videos (taken from the iOS app).

The Android OBB is an IGA archive holding Game.iga (stored). Android shipped 467-byte text stand-ins
for movies/Battlegrounds_Intro_100.bik and _50.bik; the iOS files are the same Bink format (BIKi) the
Android player already plays for the Alchemy logo. This appends the iOS videos to the end of Game.iga,
points their entries at them (as uncompressed blocks), and rewrites the outer OBB with every later
file shifted.

Usage: obb_intro.py <original obb> <Game.iga from it> <intro_100.bik> <intro_50.bik> <output obb>"""
import struct, sys, os, shutil

ALIGN = 0x200
CHUNK = 1 << 22


def up(x, a=ALIGN):
    return (x + a - 1) // a * a


def read_dir(f):
    f.seek(0)
    hdr = list(struct.unpack('<4s13I', f.read(0x38)))
    n = hdr[3]
    f.seek(0x38 + 4 * n)
    infos = [list(struct.unpack('<4I', f.read(16))) for _ in range(n)]
    f.seek(hdr[10])
    nt = f.read(hdr[12])
    offs = struct.unpack_from('<%dI' % n, nt, 0)
    names = [nt[o:nt.index(b'\0', o)].decode('latin1') for o in offs]
    return hdr, infos, names


def copy(src, dst, start, size):
    src.seek(start)
    while size:
        b = src.read(min(CHUNK, size))
        dst.write(b)
        size -= len(b)


def build_inner(game, videos, out):
    """Write a new Game.iga: the videos are added as uncompressed 0x8000-byte blocks through new
    entries at the end of the large (u32) block table, which the engine uses for files over 1 MB.
    The directory grows, so every file moves down by the same amount (block offsets are relative
    to each file's start and do not change)."""
    g = open(game, 'rb')
    hdr, infos, names = read_dir(g)
    n = hdr[3]
    nL, nM, nS = hdr[7], hdr[8], hdr[9]
    g.seek(0x38 + 20 * n)
    L = list(struct.unpack('<%dI' % nL, g.read(4 * nL)))
    rest_dir = g.read(2 * nM + nS)                      # M and S tables, unchanged
    old_dir_end = 0x38 + 20 * n + 4 * nL + 2 * nM + nS
    first = min(x[0] for x in infos)
    gsize = os.path.getsize(game)
    adds = []
    for path, suffix in videos:
        idx = [i for i, nm in enumerate(names) if nm.endswith('/movies/' + suffix)]
        assert len(idx) == 1, suffix
        size = os.path.getsize(path)
        assert size > 0x100000
        nblk = (size + 0x7fff) // 0x8000
        adds.append((idx[0], path, size, len(L)))
        L += [k * (0x8000 // 0x20) for k in range(nblk)]   # top bit clear: stored block
    grow = 4 * (len(L) - nL)
    delta = up(old_dir_end + grow - first, 0x800) if old_dir_end + grow > first else 0
    for x in infos:
        x[0] += delta
    data_end = gsize + delta
    pos = up(data_end, 0x800)
    for i, path, size, bi in adds:
        print('%s: %d -> %d bytes, %d stored blocks' % (names[i], infos[i][2], size, (size + 0x7fff) // 0x8000))
        infos[i][0] = pos
        infos[i][2] = size
        infos[i][3] = 0x10000000 | bi
        pos = up(pos + size, 0x800)
    hdr[2] += grow
    hdr[7] = len(L)
    hdr[10] += delta                                    # name table (stays where it was, moved)
    with open(out, 'wb') as w:
        w.write(struct.pack('<4s13I', *hdr))
        g.seek(0x38)
        w.write(g.read(4 * n))                          # name hashes
        for x in infos:
            w.write(struct.pack('<4I', *x))
        w.write(struct.pack('<%dI' % len(L), *L))
        w.write(rest_dir)
        g.seek(old_dir_end)
        w.write(g.read(first - old_dir_end))            # whatever sits between directory and data
        w.write(b'\0' * (first + delta - w.tell()))
        copy(g, w, first, gsize - first)                # all files and the name table
        for i, path, size, bi in adds:
            w.write(b'\0' * (infos[i][0] - w.tell()))
            with open(path, 'rb') as v:
                shutil.copyfileobj(v, w, CHUNK)
    return os.path.getsize(out)


def build_outer(obb, game_old_size, new_game, out):
    o = open(obb, 'rb')
    ohdr, oinfos, onames = read_dir(o)
    gi = [i for i, nm in enumerate(onames) if nm.endswith('\\archives\\Game.iga')]
    assert len(gi) == 1
    gi = gi[0]
    assert oinfos[gi][2] == game_old_size and oinfos[gi][3] == 0xffffffff, 'Game.iga does not match the OBB'
    gstart = oinfos[gi][0]
    new_gsize = os.path.getsize(new_game)
    delta = up(new_gsize - game_old_size)
    for x in oinfos:
        if x[0] > gstart:
            x[0] += delta
    oinfos[gi][2] = new_gsize
    ohdr[10] += delta
    n = ohdr[3]
    osize = os.path.getsize(obb)
    with open(out, 'wb') as w:
        w.write(struct.pack('<4s13I', *ohdr))
        o.seek(0x38)
        w.write(o.read(4 * n))
        for x in oinfos:
            w.write(struct.pack('<4I', *x))
        d_end = 0x38 + 20 * n
        copy(o, w, d_end, gstart - d_end)
        with open(new_game, 'rb') as gg:
            shutil.copyfileobj(gg, w, CHUNK)
        old_rest = gstart + game_old_size
        w.write(b'\0' * (old_rest + delta - w.tell()))
        copy(o, w, old_rest, osize - old_rest)
    print('Game.iga %d -> %d bytes; OBB %d -> %d bytes' % (game_old_size, new_gsize, osize, os.path.getsize(out)))


def main(obb, game, v100, v50, out):
    tmp = out + '.Game.iga.tmp'
    build_inner(game, [(v100, 'Battlegrounds_Intro_100.bik'), (v50, 'Battlegrounds_Intro_50.bik')], tmp)
    build_outer(obb, os.path.getsize(game), tmp, out)
    os.remove(tmp)


if __name__ == '__main__':
    main(*sys.argv[1:6])
