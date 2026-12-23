"""Build the ARM (armeabi-v7a) bridge and patches_arm.json, for phones.

The same revival fixes as make_patches.py (x86), redone for the game's ARM libraries:
offline login, local server addresses, cloud save fixes, GLES 3, portal bridge, local figure
unlocks, Coming Soon, achievements and cheats. The x86-only FMOD fixes (v21/v22) are not needed:
the ARM build has its NEON mixers. classes.dex patches are the same as on x86.

Needs Zig (on PATH, or ZIG=path\\to\\zig.exe), pyelftools, and the game's APK, unpacked by build.py
into patcher\\work (or give its path with APK=...).

usage: py -I make_patches_arm.py
"""
import io, json, os, shutil, struct, subprocess, sys, zipfile
from elftools.elf.elffile import ELFFile

HERE = os.path.dirname(os.path.abspath(__file__))
PATCHER = os.path.dirname(HERE)
ZIG = os.environ.get('ZIG') or shutil.which('zig') or \
    os.path.join(PATCHER, '..', '_analysis', 'tools', 'zig', 'zig.exe')
APK = os.environ.get('APK') or os.path.join(PATCHER, 'work', 'com.activision.skylanders.battlegrounds.apk')
BG = 'lib/armeabi-v7a/libBattleGrounds.so'
BR = 'lib/armeabi-v7a/libbedrock.so'

CAVE = 0xecf9a0           # unused padding after the code segment (file offset == vaddr)
SLOT = 0xfe5120           # spare zeroed word after .bss
GOT_DLOPEN = 0xf7fcb8
GOT_DLSYM = 0xf7fc0c
BR_CAVE = 0x679aa0        # libbedrock.so: padding after its code segment
BR_FLAG = 0x6baad0        # libbedrock.so: spare zeroed byte after .bss (cloud save metadata loaded)


def run(*a):
    r = subprocess.run(a, cwd=HERE, capture_output=True, text=True)
    if r.returncode:
        sys.exit(r.stdout + r.stderr)


CLEAN = ['-g0', '-ffile-prefix-map=%s=.' % HERE, '-ffile-prefix-map=%s=zig' % os.path.dirname(ZIG)]
# soft-float calling convention like the game (armeabi-v7a), VFP instructions inside
ARM = ['-target', 'arm-linux-musleabi', '-mcpu=cortex_a8', '-mfloat-abi=softfp', '-marm']
run(sys.executable, '-I', 'make_il_patches.py')
os.makedirs(os.path.join(HERE, 'stubs', 'arm'), exist_ok=True)
for stub in ('libc', 'liblog'):
    run(ZIG, 'cc', *ARM, '-shared', '-nostdlib', '-s', *CLEAN,
        '-Wl,-soname,%s.so' % stub, '-o', 'stubs/arm/%s.so' % stub, 'stubs/%s_stub.c' % stub)
run(ZIG, 'cc', *ARM, '-shared', '-nostdlib', '-fPIC', '-O2', '-s', *CLEAN,
    '-fno-stack-protector', '-fvisibility=hidden', '-fno-unwind-tables', '-fno-asynchronous-unwind-tables',
    '-Wl,-soname,libportalbridge.so', '-Wl,--hash-style=both', '-Lstubs/arm', '-lc', '-llog',
    '-o', 'libportalbridge_arm.so', 'portalbridge.c')
run(ZIG, 'cc', *ARM, '-c', *CLEAN, '-o', 'loader_arm.o', 'loader_arm.S',
    '-DCAVE=%#x' % CAVE, '-DSLOT=%#x' % SLOT, '-DGOT_DLOPEN=%#x' % GOT_DLOPEN, '-DGOT_DLSYM=%#x' % GOT_DLSYM)

with open(os.path.join(HERE, 'libportalbridge_arm.so'), 'rb') as f:
    e = ELFFile(f)
    assert e['e_machine'] == 'EM_ARM'
    undefined = {s.name for s in e.get_section_by_name('.dynsym').iter_symbols()
                 if s['st_shndx'] == 'SHN_UNDEF' and s.name}
    known = {'socket', 'connect', 'send', 'recv', 'close', 'usleep', '__errno', 'calloc', 'pthread_create',
             'setsockopt', 'open', 'read', 'write', '__android_log_print'}
    assert undefined <= known, 'bridge needs functions the stubs lack: %s' % (undefined - known)
with open(os.path.join(HERE, 'loader_arm.o'), 'rb') as f:
    e = ELFFile(f)
    text = e.get_section_by_name('.text').data()
    assert not e.get_section_by_name('.rel.text'), 'loader must have no relocations'
    TRAMPS = CAVE + [s['st_value'] for s in e.get_section_by_name('.symtab').iter_symbols() if s.name == 'tramps'][0]

z = zipfile.ZipFile(APK)
lib = {BG: z.read(BG), BR: z.read(BR)}


def u32(x): return struct.pack('<I', x & 0xffffffff)
def branch(at, to, link=False, cond=0xe):
    d = to - (at + 8)
    assert d % 4 == 0 and -(1 << 25) <= d < (1 << 25)
    return u32(cond << 28 | (0x0b000000 if link else 0x0a000000) | (d >> 2) & 0xffffff)
def tramp(i): return TRAMPS + 8 * i
NOP = u32(0xe320f000)
BX_LR = u32(0xe12fff1e)
def mov_r0(v): assert 0 <= v < 256; return u32(0xe3a00000 | v)


patches = []
def patch(f, at, old, new, note):
    data = lib[f]
    old = bytes.fromhex(old) if isinstance(old, str) else old
    if old is None:
        old = data[at:at + len(new)]
    assert data[at:at + len(old)] == old, (note, data[at:at + len(old)].hex(), old.hex())
    patches.append([f, '%x' % at, data[at:at + len(new)].hex(), new.hex(), note])


# ---- the same string and dex changes as on x86 (v3, v4, v8): find each string in the ARM files ----
base = json.load(open(os.path.join(PATCHER, 'patches_base.json')))
done = set()
for f, at, old, new, note in base:
    if f == 'classes.dex':
        patches.append([f, at, old, new, note])
        continue
    if not any(note.startswith(v) for v in ('v3', 'v4', 'v8')):
        continue
    arm = BG if f.endswith('libBattleGrounds.so') else BR
    xdata = z.read(f)
    o, ob, nb = int(at, 16), bytes.fromhex(old), bytes.fromhex(new)
    data = lib[arm]
    if data.count(ob) == 0:
        print('not in the ARM build (skipped):', note)
        continue
    # widen the match with the x86 file's neighbouring bytes until it is unique in the ARM file
    pre = post = 0
    while True:
        key = xdata[o - pre:o + len(ob) + post]
        hits, i = [], data.find(key)
        while i >= 0 and len(hits) < 9:
            hits.append(i); i = data.find(key, i + 1)
        hits = hits if len(hits) <= 8 else None
        if hits is not None and len(hits) == 1:
            break
        if hits is not None and len(hits) == 0:
            sys.exit('cannot place %s in the ARM file' % note)
        pre += 2; post += 2
    a = hits[0] + pre
    assert (arm, a) not in done
    done.add((arm, a))
    patches.append([arm, '%x' % a, ob.hex(), nb.hex(), note])

# ---- v1: accept a GLES context version >= 2 (phones give 3) ----
patch(BG, 0xa42a7c, 'f0ffff1a', u32(0xbafffff0), 'v1: accept GLES context version >= 2')    # bne -> blt
# ---- v2: offline login ----
patch(BG, 0x700410, None, mov_r0(5) + BX_LR, 'v2: BedrockInterface::getUserConnectionStatus -> 5 (BR_LOGGED_IN_ANONYMOUSLY_OFFLINE)')
patch(BG, 0x6fe7d4, '61c9feea', branch(0x6fe7d4, 0x700410), 'v2: BedrockInterface::getUncachedUserConnectionStatus -> 5')
# ---- v6: no content deployment ----
patch(BG, 0x700020, '08402de9ec90ffeb', mov_r0(0) + BX_LR, 'v6: BedrockInterface::getContentDeploymentEnabled -> false')
# ---- v9/v12/v18: script bindings call even with a null this (the callees do not use it) ----
patch(BG, 0x7b12e4, '0b00000a', NOP, 'v9: getRemoteVariableAsInt_Internal: call even with null this (returns default, not 0)')
patch(BG, 0x7b1268, '0b00000a', NOP, 'v9: getRemoteVariableAsFloat_Internal: same')
patch(BG, 0x7b1500, '0100000a', NOP, 'v12: getCloudStorageConnectionStatus_Internal asks Bedrock even with a null this')
patch(BG, 0x7b204c, '1300000a', NOP, 'v18: listContentUnlocks_Internal: call even with null this')
# ---- v13/v15/v16: cloud save (libbedrock.so) ----
patch(BR, 0x2c83a4, '0300000a', NOP, 'v13: Bedrock cloud storage always reports offline (status 1), so it uses the local save copy')
patch(BR, 0x2d6b58, '00482de904b08de2', mov_r0(0) + BX_LR, 'v15: checkCloudStorageRequirements passes')
A = 0x2c8d64     # getCloudStorageConnectionStatus: 2 (connecting) until the flag is set, then 1 (offline)
code = [0xe59f301c,            # ldr r3, [pc, #0x1c]   (literal below)
        0xe08f3003,            # add r3, pc, r3        -> &flag
        0xe5d33000,            # ldrb r3, [r3]
        0xe3530000,            # cmp r3, #0
        0x13a03001,            # movne r3, #1
        0x15803008,            # strne r3, [r0, #8]    status = offline
        0x13a00001,            # movne r0, #1
        0x03a00002,            # moveq r0, #2
        0xe12fff1e]            # bx lr
new = b''.join(u32(c) for c in code) + u32(BR_FLAG - (A + 4 + 8))
patch(BR, A, lib[BR][A:A + len(new)], new, 'v16: getCloudStorageConnectionStatus returns 2 (connecting) until setCloudStorageCurrentUser has loaded the local save metadata, then 1 (offline)')
# setCloudStorageCurrentUser: where the metadata load's result was stored, set the flag instead
A = 0x2c8fb8
assert lib[BR][A - 4:A + 4] == bytes.fromhex('2255faeb' '24010be5')     # bl ... ; str r0, [fp, #-0x124]
cave = [0xe3a03001,            # mov r3, #1
        0xe59f2008,            # ldr r2, [pc, #8]
        0xe08f2002,            # add r2, pc, r2        -> &flag
        0xe5c23000]            # strb r3, [r2]
cave = b''.join(u32(c) for c in cave) + branch(BR_CAVE + 16, A + 4) + u32(BR_FLAG - (BR_CAVE + 8 + 8))
patch(BR, BR_CAVE, bytes(len(cave)), cave, 'v16: (code in padding) set the ready flag, then continue')
patch(BR, A, '24010be5', branch(A, BR_CAVE), 'v16: setCloudStorageCurrentUser sets a ready flag once the local save metadata is loaded')
ph = ELFFile(io.BytesIO(lib[BR]))
load0 = [s for s in ph.iter_segments() if s['p_type'] == 'PT_LOAD'][0]
assert lib[BR][0x54:0x58] == u32(1) and load0['p_filesz'] <= BR_CAVE   # program header 1 is the code PT_LOAD
end = BR_CAVE + len(cave)
assert end <= 0x67a000
patch(BR, 0x64, struct.pack('<II', load0['p_filesz'], load0['p_memsz']), struct.pack('<II', end, end),
      'v16: extend code segment over the padding code')

# ---- v17: portal bridge ----
ph = ELFFile(io.BytesIO(lib[BG]))
load0 = [s for s in ph.iter_segments() if s['p_type'] == 'PT_LOAD'][0]
end = CAVE + len(text)
assert load0['p_filesz'] <= CAVE and end <= 0xed0000 and lib[BG][0x54:0x58] == u32(1)
patch(BG, CAVE, bytes(len(text)), text, 'v17: portal loader in code padding (dlopen libportalbridge.so)')
patch(BG, 0x64, struct.pack('<II', load0['p_filesz'], load0['p_memsz']), struct.pack('<II', end, end),
      'v17: extend code segment over the portal loader')
for i, (a, n) in enumerate([(0x6c2b38, 'portalInitialize'), (0x6c2b3c, 'portalUpdate'), (0x6c2b40, 'portalShutdown'),
                            (0x6c2b44, 'portalGetDriver'), (0x6c2b4c, 'portalGetTagUpdater'), (0x6c2b54, 'portalConnect'),
                            (0x6c2b58, 'portalIsConnected'), (0x6c2b60, 'portalDisconnect'), (0x6c2b64, 'portalSetVerbose')]):
    patch(BG, a, None, branch(a, tramp(i)), 'v17: %s -> portal bridge' % n)
# ---- v18: local figure unlocks, Coming Soon ----
patch(BG, 0x6f0f50, '10402de9', branch(0x6f0f50, tramp(10)), 'v18: BedrockManager::listContentUnlocks -> local figure unlocks')
patch(BG, 0x6fe94c, None, branch(0x6fe94c, tramp(11)), 'v18: BedrockInterface::getRemoteVariableAsInt -> "<Skylander>-Available" = 1')
patch(BG, 0x7b154c, '0100000a', NOP, 'v18: getUserConnectionStatus_Internal: ask even with a null this')
patch(BG, 0x7b1550, branch(0x7b1550, 0x700410, True), branch(0x7b1550, tramp(12), True),
      'v18: getUserConnectionStatus_Internal asks the bridge (5; 4 during the unlock sync)')
# ---- v19: achievements kept by the bridge instead of Google Play Games ----
patch(BG, 0x809ad8, 'f0412de9', branch(0x809ad8, tramp(14)), 'v19: GameCenter::findAchievementInternal -> bridge achievement objects')
patch(BG, 0x809e1c, 'f8402de9', branch(0x809e1c, tramp(15)), 'v19: GameCenter::submitAchievement -> bridge (saved, sent to the PC app)')
patch(BG, 0x7ae268, branch(0x7ae268, 0x809f2c, True), mov_r0(1), 'v19: GameCenter.get_Available (scripts) -> true')
patch(BG, 0x7ae22c, branch(0x7ae22c, 0x809f1c, True), mov_r0(1), 'v19: GameCenter.get_Authenticated (scripts) -> true')
patch(BG, 0x809dfc, '08402de9', BX_LR, 'v19: GameCenter::showAchievements -> nothing (no Google Play)')
patch(BG, 0x809e0c, '08402de9', BX_LR, 'v19: GameCenter::loadAchievements -> nothing (the bridge loads them)')
A = 0x809dd4     # getAchievementIdentifierFromName(sret, name): the achievement's own name
code = [u32(0xe92d4010), u32(0xe1a04000), u32(0xe3a03000), u32(0xe5803000)]   # push {r4,lr}; mov r4,r0; mov r3,#0; str r3,[r0]
code += [branch(A + 16, 0x9336a4, True), u32(0xe1a00004), u32(0xe8bd8010)]      # bl igStringRef::operator=; mov r0,r4; pop {r4,pc}
patch(BG, A, '38402de90040a0e1', b''.join(code), 'v19: achievement ids are their names (igStringRef = name)')

json.dump(patches, open(os.path.join(PATCHER, 'patches_arm.json'), 'w'), indent=1)
print('loader', len(text), 'bytes;', len(patches), 'patches; wrote patches_arm.json and libportalbridge_arm.so')
