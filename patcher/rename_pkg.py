import sys, zipfile, struct

TARGET_SDK = 17   # lowest targetSdkVersion that stops Android 9's "built for an older version" warning.
# The manifest has no targetSdkVersion, so Android uses minSdkVersion (14); raise that instead.

def set_target_sdk(data, value):
    # binary XML: find the resource map, the string index of minSdkVersion (0x0101020c),
    # then the int attribute that uses that name
    o = 8; idx = None
    while o < len(data):
        typ, hsz, sz = struct.unpack_from('<HHI', data, o)
        if typ == 0x0180:
            ids = struct.unpack_from('<%dI' % ((sz - 8) // 4), data, o + 8)
            idx = ids.index(0x0101020c)
            break
        o += sz
    assert idx is not None
    n = 0
    for k in range(len(data) - 20):
        if struct.unpack_from('<I', data, k + 4)[0] == idx and data[k + 12:k + 16] == bytes([8, 0, 0, 0x10]):
            old = struct.unpack_from('<I', data, k + 16)[0]
            data = data[:k + 16] + struct.pack('<I', value) + data[k + 20:]
            print('minSdkVersion (so targetSdk) %d -> %d' % (old, value)); n += 1
    assert n == 1, n
    return data
src, dst = sys.argv[1], sys.argv[2]
OLD = 'com.activision.skylanders.battlegrounds'.encode('utf-16le')
NEW = 'com.activision.skylanders.bgrnds.revive'.encode('utf-16le')
assert len(OLD) == len(NEW)
zin = zipfile.ZipFile(src)
with zipfile.ZipFile(dst, 'w') as zout:
    for info in zin.infolist():
        data = zin.read(info)
        if info.filename.startswith('META-INF/'):
            continue
        if info.filename == 'AndroidManifest.xml':
            n = data.count(OLD); data = data.replace(OLD, NEW); print('manifest replacements', n); data = set_target_sdk(data, TARGET_SDK)
        zi = zipfile.ZipInfo(info.filename, info.date_time)
        zi.compress_type = info.compress_type; zi.external_attr = info.external_attr
        zout.writestr(zi, data)
