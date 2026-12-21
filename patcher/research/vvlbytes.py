"""Raw bytes of .vvl method bodies: vvlbytes.py file.vvl <regex>  -> file offset, size, hex."""
import sys, re
sys.argv = [sys.argv[0], sys.argv[1], '--none'] + sys.argv[2:]
src = open(__file__.replace('vvlbytes.py', 'vvldis.py')).read().split("if __name__ == '__main__':")[0]
exec(src)
pat = re.compile(sys.argv[3])
for k, w in enumerate(ints):
    if pat.search(full(k)):
        b = body_of(w); off = CODE + w[18]
        print('==== %s  off=0x%x size=%d' % (full(k), off, len(b)))
        print(b.hex())
        print('count in file:', d.count(b))
