"""Disassemble Vicarious Visions .vvl scripts (CIL bodies). Usage: vvldis.py file.vvl <regex on Type::method> | --uses <regex on field/method/string>"""
import struct, sys, re
d = open(sys.argv[1], 'rb').read(); H = struct.unpack_from('<10I', d, 0)
strs = d[0x28:0x28 + H[2]]
def s(o):
    if 0 <= o < len(strs) and (o == 0 or strs[o - 1] == 0):
        e = strs.index(b'\0', o); return strs[o:e].decode('latin1')
T = 0x28 + H[2] + H[3]*0x54 + H[4]*0x30 + H[5]*0x18 + H[6]*0x10 + H[7]*0x14 + H[8]*4
SH = struct.unpack_from('<20I', d, T)
U = T + SH[2]; CODE = T + SH[4]
ext = [struct.unpack_from('<21I', d, 0x28 + H[2] + k * 0x54) for k in range(H[3])]
MI = T + SH[6]; nint = SH[7]
ints = [struct.unpack_from('<21I', d, MI + k * 0x54) for k in range(nint)]
FT = T + SH[15]; nF = SH[16]
def ustr(o):
    e = d.index(b'\0', U + o); return d[U + o:e].decode('latin1')
def tname(w):
    return s(w[1]) or 'type#%d' % w[1]
def mname(t):
    if t & 1:
        k = t >> 1
        if k < len(ext): w = ext[k]; return '%s::%s' % (tname(w), s(w[4]))
    else:
        k = t >> 1
        if k < len(ints): w = ints[k]; return '%s::%s' % (tname(w), s(w[4]))
    return 'method?%x' % t
def fname(t):
    if t < nF: return s(struct.unpack_from('<I', d, FT + 4 * t)[0]) or 'field?%x' % t
    return 'field?%x' % t
OP1 = {0x00:'nop',0x01:'break',0x02:'ldarg.0',0x03:'ldarg.1',0x04:'ldarg.2',0x05:'ldarg.3',0x06:'ldloc.0',0x07:'ldloc.1',0x08:'ldloc.2',0x09:'ldloc.3',0x0a:'stloc.0',0x0b:'stloc.1',0x0c:'stloc.2',0x0d:'stloc.3',0x14:'ldnull',0x15:'ldc.i4.m1',0x16:'ldc.i4.0',0x17:'ldc.i4.1',0x18:'ldc.i4.2',0x19:'ldc.i4.3',0x1a:'ldc.i4.4',0x1b:'ldc.i4.5',0x1c:'ldc.i4.6',0x1d:'ldc.i4.7',0x1e:'ldc.i4.8',0x25:'dup',0x26:'pop',0x2a:'ret',0x46:'ldind.i1',0x4a:'ldind.i4',0x58:'add',0x59:'sub',0x5a:'mul',0x5b:'div',0x5d:'rem',0x5f:'and',0x60:'or',0x61:'xor',0x62:'shl',0x63:'shr',0x65:'neg',0x66:'not',0x67:'conv.i1',0x68:'conv.i2',0x69:'conv.i4',0x6a:'conv.i8',0x6b:'conv.r4',0x6c:'conv.r8',0x6d:'conv.u4',0x6e:'conv.u8',0x76:'conv.r.un',0x7a:'throw',0x8e:'ldlen',0x9a:'ldelem.ref',0xa2:'stelem.ref',0xd1:'conv.u2',0xd2:'conv.u1',0xdc:'endfinally',0x94:'ldelem.i4',0x9e:'stelem.i4',0x97:'ldelem.r4',0xa0:'stelem.r4',0x91:'ldelem.u1',0x9c:'stelem.i1'}
SH8 = {0x0e:'ldarg.s',0x10:'starg.s',0x11:'ldloc.s',0x12:'ldloca.s',0x13:'stloc.s',0x1f:'ldc.i4.s',0x0f:'ldarga.s'}
BR8 = {0x2b:'br.s',0x2c:'brfalse.s',0x2d:'brtrue.s',0x2e:'beq.s',0x2f:'bge.s',0x30:'bgt.s',0x31:'ble.s',0x32:'blt.s',0x33:'bne.un.s',0x34:'bge.un.s',0x35:'bgt.un.s',0x36:'ble.un.s',0x37:'blt.un.s',0xde:'leave.s'}
BR32 = {0x38:'br',0x39:'brfalse',0x3a:'brtrue',0x3b:'beq',0x3c:'bge',0x3d:'bgt',0x3e:'ble',0x3f:'blt',0x40:'bne.un',0x41:'bge.un',0x42:'bgt.un',0x43:'ble.un',0x44:'blt.un',0xdd:'leave'}
TOKM = {0x28:'call',0x6f:'callvirt',0x73:'newobj'}
TOKF = {0x7b:'ldfld',0x7c:'ldflda',0x7d:'stfld',0x7e:'ldsfld',0x7f:'ldsflda',0x80:'stsfld'}
TOKT = {0x74:'castclass',0x75:'isinst',0x8c:'box',0x8d:'newarr',0xa5:'unbox.any',0x79:'unbox',0x8f:'ldelema',0xa3:'ldelem',0xa4:'stelem',0xd0:'ldtoken',0xfe15:'initobj',0x71:'ldobj',0x81:'stobj'}
FE = {0x01:'ceq',0x02:'cgt',0x03:'cgt.un',0x04:'clt',0x05:'clt.un',0x06:'ldftn',0x07:'ldvirtftn',0x09:'ldarg',0x0c:'ldloc',0x0e:'stloc',0x15:'initobj',0x16:'constrained.',0x1c:'sizeof'}
def dis(body):
    out = []; i = 0; n = len(body)
    while i < n:
        a = i; op = body[i]; i += 1
        if op == 0xfe:
            op2 = body[i]; i += 1; nm = FE.get(op2, 'fe%02x' % op2)
            if op2 in (0x06, 0x07):
                t = struct.unpack_from('<I', body, i)[0]; i += 4; out.append((a, '%s %s' % (nm, mname(t)))); continue
            if op2 in (0x15, 0x16, 0x1c):
                t = struct.unpack_from('<I', body, i)[0]; i += 4; out.append((a, '%s t%x' % (nm, t))); continue
            if op2 in (0x09, 0x0c, 0x0e):
                v = struct.unpack_from('<H', body, i)[0]; i += 2; out.append((a, '%s %d' % (nm, v))); continue
            out.append((a, nm)); continue
        if op in OP1: out.append((a, OP1[op])); continue
        if op in SH8: out.append((a, '%s %d' % (SH8[op], body[i]))); i += 1; continue
        if op in BR8:
            o = struct.unpack_from('<b', body, i)[0]; i += 1; out.append((a, '%s L%04x' % (BR8[op], i + o))); continue
        if op in BR32:
            o = struct.unpack_from('<i', body, i)[0]; i += 4; out.append((a, '%s L%04x' % (BR32[op], i + o))); continue
        if op == 0x20: out.append((a, 'ldc.i4 %d' % struct.unpack_from('<i', body, i)[0])); i += 4; continue
        if op == 0x21: out.append((a, 'ldc.i8 %d' % struct.unpack_from('<q', body, i)[0])); i += 8; continue
        if op == 0x22: out.append((a, 'ldc.r4 %g' % struct.unpack_from('<f', body, i)[0])); i += 4; continue
        if op == 0x23: out.append((a, 'ldc.r8 %g' % struct.unpack_from('<d', body, i)[0])); i += 8; continue
        if op == 0x72: out.append((a, 'ldstr "%s"' % ustr(struct.unpack_from('<I', body, i)[0]))); i += 4; continue
        if op in TOKM: out.append((a, '%s %s' % (TOKM[op], mname(struct.unpack_from('<I', body, i)[0])))); i += 4; continue
        if op in TOKF:
            t = struct.unpack_from('<I', body, i)[0]; i += 4
            out.append((a, '%s %s' % (TOKF[op], fname(t) if op in (0x7b, 0x7c, 0x7d) else 'sfld#%x(%s?)' % (t, fname(t))))); continue
        if op in TOKT: out.append((a, '%s t%x' % (TOKT[op], struct.unpack_from('<I', body, i)[0]))); i += 4; continue
        if op == 0x45:
            c = struct.unpack_from('<I', body, i)[0]; i += 4
            tg = struct.unpack_from('<%di' % c, body, i); i += 4 * c
            out.append((a, 'switch ' + ','.join('L%04x' % (i + x) for x in tg))); continue
        out.append((a, 'op%02x' % op))
    return out
def body_of(w): return d[CODE + w[18]:CODE + w[18] + w[19]]
def full(k):
    w = ints[k]; return '%s::%s' % (tname(w), s(w[4]))
if __name__ == '__main__':
    if sys.argv[2] == '--uses':
        pat = re.compile(sys.argv[3])
        for k, w in enumerate(ints):
            if w[19] == 0 or w[19] > 0x100000: continue
            try: ins = dis(body_of(w))
            except Exception: continue
            hits = [t for _, t in ins if pat.search(t)]
            if hits: print(full(k), '|', '; '.join(sorted(set(hits)))[:300])
    else:
        pat = re.compile(sys.argv[2])
        for k, w in enumerate(ints):
            if pat.search(full(k)):
                print('==== %s  (#%d, %d bytes)' % (full(k), k, w[19]))
                try:
                    for a, t in dis(body_of(w)): print('  L%04x: %s' % (a, t))
                except Exception as e: print('  !!', e)
