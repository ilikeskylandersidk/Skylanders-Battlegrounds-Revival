import sys, zipfile, json
# usage: build_apk2.py src.apk dst.apk patches.json [apkpath=localfile ...]
#   patches: [[lib, off_hex, old_hex, new_hex, note], ...]; extra args add files to the APK
#   (apkpath=localfile), or leave out every file under a folder (-lib/x86/)
src, dst, pj = sys.argv[1:4]
extra = dict(a.split('=', 1) for a in sys.argv[4:] if not a.startswith('-'))
drop = [a[1:] for a in sys.argv[4:] if a.startswith('-')]
patches = json.load(open(pj))
zin = zipfile.ZipFile(src)
libs = {}
for lib, off, old, new, note in patches:
    b = libs.setdefault(lib, bytearray(zin.read(lib)))
    off = int(off, 16); old = bytes.fromhex(old); new = bytes.fromhex(new)
    assert b[off:off+len(old)] == old, (note, b[off:off+len(old)].hex())
    b[off:off+len(new)] = new
    print('patched', lib, hex(off), note)
def fix_dex(b):
    import hashlib, zlib, struct
    b[12:32] = hashlib.sha1(bytes(b[32:])).digest()
    b[8:12] = struct.pack('<I', zlib.adler32(bytes(b[12:])) & 0xffffffff)
for lib in libs:
    if lib.endswith('.dex'):
        fix_dex(libs[lib]); print('fixed dex checksums', lib)
with zipfile.ZipFile(dst, 'w') as zout:
    for info in zin.infolist():
        if info.filename.startswith('META-INF/') or any(info.filename.startswith(d) for d in drop):
            continue
        data = bytes(libs[info.filename]) if info.filename in libs else zin.read(info)
        zi = zipfile.ZipInfo(info.filename, info.date_time)
        zi.compress_type = info.compress_type; zi.external_attr = info.external_attr
        zout.writestr(zi, data)
    names = set(zin.namelist())
    for apkpath, local in extra.items():
        assert apkpath not in names, apkpath + ' already in APK'
        zi = zipfile.ZipInfo(apkpath, (2020, 1, 1, 0, 0, 0))
        zi.compress_type = zipfile.ZIP_DEFLATED; zi.external_attr = 0o755 << 16
        zout.writestr(zi, open(local, 'rb').read()); print('added', apkpath)
