"""Build libportalbridge.so and patches.json
(= v16 + portal bridge (v17) + local figure unlocks and Coming Soon fix (v18)
 + achievements, cheats switch, boss replay gems, no gem Skylander purchases (v19)
 + FMOD mixer fix (v21) + FMOD resampler fix (v22)).

Needs Zig (on PATH, or ZIG=path\\to\\zig.exe), pyelftools, and the game's APK, unpacked by build.py
into patcher\\work (or give its path with APK=...).

usage: py -I make_patches.py [--force-on]
  --force-on: TEST build that keeps the portal on during the tutorial
              (writes patches_forceon.json and libportalbridge_forceon.so)
"""
import io, json, os, shutil, struct, subprocess, sys, zipfile
from elftools.elf.elffile import ELFFile

FORCE = '--force-on' in sys.argv
HERE = os.path.dirname(os.path.abspath(__file__))
PATCHER = os.path.dirname(HERE)
ZIG = os.environ.get('ZIG') or shutil.which('zig') or \
    os.path.join(PATCHER, '..', '_analysis', 'tools', 'zig', 'zig.exe')
LIB = 'lib/x86/libBattleGrounds.so'
APK = os.environ.get('APK') or os.path.join(PATCHER, 'work', 'com.activision.skylanders.battlegrounds.apk')

CAVE = 0x1298070          # unused padding after the code segment (file offset == vaddr)
SLOT = 0x13c4b50          # spare zeroed word after .bss (same page, inside the RW mapping)
GOT_DLOPEN = 0x135743c
GOT_DLSYM = 0x1357394
STUBS = [0x6c4870, 0x6c4880, 0x6c4890, 0x6c48a0, 0x6c48b0,
         0x6c48c0, 0x6c48d0, 0x6c48e0, 0x6c48f0]
POSTINIT = 0x701dc0      # Component::performPostInitialize: 83ec1c 89742414
NAMES = ['portalInitialize', 'portalUpdate', 'portalShutdown', 'portalGetDriver',
         'portalGetTagUpdater', 'portalConnect', 'portalIsConnected', 'portalDisconnect',
         'portalSetVerbose']


def run(*a):
    r = subprocess.run(a, cwd=HERE, capture_output=True, text=True)
    if r.returncode:
        sys.exit(r.stdout + r.stderr)


# -ffile-prefix-map / -g0 / -s keep this PC's folder names out of the built files
CLEAN = ['-g0', '-ffile-prefix-map=%s=.' % HERE, '-ffile-prefix-map=%s=zig' % os.path.dirname(ZIG)]
run(sys.executable, '-I', 'make_il_patches.py')
for stub in ('libc', 'liblog'):      # link-time stand-ins for Android's libraries (only the names matter)
    run(ZIG, 'cc', '-target', 'x86-linux-musl', '-shared', '-nostdlib', '-s', *CLEAN,
        '-Wl,-soname,%s.so' % stub, '-o', 'stubs/%s.so' % stub, 'stubs/%s_stub.c' % stub)
run(ZIG, 'cc', '-target', 'x86-linux-musl', '-shared', '-nostdlib', '-fPIC', '-O2', '-s', *CLEAN,
    '-fno-stack-protector', '-mstackrealign', '-fvisibility=hidden',
    '-Wl,-soname,libportalbridge.so', '-Wl,--hash-style=both', '-Lstubs', '-lc', '-llog',
    *(['-DFORCE_PORTAL_ON'] if FORCE else []),
    '-o', 'libportalbridge_forceon.so' if FORCE else 'libportalbridge.so', 'portalbridge.c')
run(ZIG, 'cc', '-target', 'x86-linux-musl', '-c', *CLEAN, '-o', 'loader.o', 'loader.S',
    '-DCAVE=%#x' % CAVE, '-DSLOT=%#x' % SLOT,
    '-DGOT_DLOPEN=%#x' % GOT_DLOPEN, '-DGOT_DLSYM=%#x' % GOT_DLSYM,
    '-DPOSTINIT_RESUME=%#x' % (POSTINIT + 7))

with open(os.path.join(HERE, 'loader.o'), 'rb') as f:
    e = ELFFile(f)
    text = e.get_section_by_name('.text').data()
    assert not e.get_section_by_name('.rel.text'), 'loader must have no relocations'
    hook_off = [x['st_value'] for x in e.get_section_by_name('.symtab').iter_symbols() if x.name == 'hook_postinit'][0]

orig = zipfile.ZipFile(APK).read(LIB)
ph = ELFFile(io.BytesIO(orig))
load0 = [s for s in ph.iter_segments() if s['p_type'] == 'PT_LOAD'][0]
end = CAVE + len(text)
assert load0['p_filesz'] <= CAVE and end <= 0x1298fe0
assert set(orig[CAVE:end]) == {0}

patches = json.load(open(os.path.join(PATCHER, 'patches_base.json')))     # v1-v16
patches.append([LIB, '%x' % CAVE, orig[CAVE:end].hex(), text.hex(),
                'v17: portal loader in code padding (dlopen libportalbridge.so)'])
# first PT_LOAD is program header 1: p_filesz at 0x64, p_memsz at 0x68
old = struct.pack('<II', load0['p_filesz'], load0['p_memsz'])
patches.append([LIB, '64', old.hex(), struct.pack('<II', end, end).hex(),
                'v17: extend code segment over the portal loader'])
for i, (a, n) in enumerate(zip(STUBS, NAMES)):
    new = bytes([0xb8, i, 0, 0, 0, 0xe9]) + struct.pack('<i', CAVE - (a + 10))
    patches.append([LIB, '%x' % a, orig[a:a + 10].hex(), new.hex(), 'v17: %s -> portal bridge' % n])
# v18: more functions handed to the bridge (index -> pb_dispatch case)
for a, i, n in [(0x6fe080, 10, 'BedrockManager::listContentUnlocks -> local figure unlocks'),
                (0x70e270, 11, 'BedrockInterface::getRemoteVariableAsInt -> "<Skylander>-Available" = 1')]:
    new = bytes([0xb8, i, 0, 0, 0, 0xe9]) + struct.pack('<i', CAVE - (a + 10))
    patches.append([LIB, '%x' % a, orig[a:a + 10].hex(), new.hex(), 'v18: ' + n])
# getUserConnectionStatus_Internal: v7 put "mov edx,5" here; now the bridge answers (5, or 4 during its unlock sync)
A = 0x7eb14f
v7 = bytes.fromhex('ba05000000') + b'\x90' * 11
new = bytes([0xb8, 12, 0, 0, 0, 0xe8]) + struct.pack('<i', CAVE - (A + 10)) + bytes.fromhex('89c2') + b'\x90' * 4
assert len(new) == len(v7)
patches.append([LIB, '%x' % A, v7.hex(), new.hex(), 'v18: getUserConnectionStatus_Internal asks the bridge (5; 4 during the unlock sync)'])
# listContentUnlocks_Internal skipped the call (and gave the scripts null) when its `this` was null, as the
# other Bedrock bindings did (see v9); the callee does not use `this`
assert orig[0x7ec1b1:0x7ec1b3] == bytes.fromhex('7475')
patches.append([LIB, '7ec1b1', '7475', '9090', 'v18: listContentUnlocks_Internal: call even with null this'])
# v19: achievements kept by the bridge instead of Google Play Games
for a, i, n in [(0x860170, 14, 'GameCenter::findAchievementInternal -> bridge achievement objects'),
                (0x8605c0, 15, 'GameCenter::submitAchievement -> bridge (saved, sent to the PC app)')]:
    new = bytes([0xb8, i, 0, 0, 0, 0xe9]) + struct.pack('<i', CAVE - (a + 10))
    patches.append([LIB, '%x' % a, orig[a:a + 10].hex(), new.hex(), 'v19: ' + n])
# the scripts (only) see Game Center as available and signed in; native code still sees Google Play as it is
assert orig[0x7e667a:0x7e667f] == b'\xe8' + struct.pack('<i', 0x8607a0 - 0x7e667f)
assert orig[0x7e661a:0x7e661f] == b'\xe8' + struct.pack('<i', 0x860770 - 0x7e661f)
for a, new, n in [(0x7e667a, 'b801000000', 'GameCenter.get_Available (scripts) -> true'),
                  (0x7e661a, 'b801000000', 'GameCenter.get_Authenticated (scripts) -> true'),
                  (0x860560, 'c3', 'GameCenter::showAchievements -> nothing (no Google Play)'),
                  (0x860590, 'c3', 'GameCenter::loadAchievements -> nothing (the bridge loads them)')]:
    new = bytes.fromhex(new)
    patches.append([LIB, '%x' % a, orig[a:a + len(new)].hex(), new.hex(), 'v19: ' + n])
# getAchievementIdentifierFromName(sret, name): the achievement's own name instead of a Google Play id
A = 0x86052a
old = orig[A:0x860543]
assert old == bytes.fromhex('e8e1030000' '8b542424' '893424' '89542408' '89442404' 'e85d520800'), old.hex()
call = lambda at, to: b'\xe8' + struct.pack('<i', to - (at + 5))
new = bytes.fromhex('c70600000000' '8b542424' '893424' '89542404') + call(A + 17, 0x996560) + bytes.fromhex('83c404')   # the caller expects ret 4
assert len(new) == len(old)
patches.append([LIB, '%x' % A, old.hex(), new.hex(), 'v19: achievement ids are their names (igStringRef = name)'])
# v21: game sound. FMOD's "SIMD" stereo mixers were built for ARM NEON; in this x86 build the NEON
# block is compiled out and only the leftover-frames loop is left (len & 3 stereo, len & 7 mono), so
# every channel mixed into a group came out silent. Jump straight to the plain loop with all frames.
A = 0xdf6e39   # FMOD_DSP_Connection_MixStereoToStereo_SIMD: in edx, out eax, count ecx, levels xmm2/xmm1
old = orig[A:A + 19]
assert old == bytes.fromhex('83e103' 'f30f104d18' '890c24' '0f84ac000000' '89ce'), old.hex()
new = bytes.fromhex('f30f104d18' '85c9') + b'\x0f\x84' + struct.pack('<i', 0xdf6ef6 - (A + 13)) + b'\xe9' + struct.pack('<i', 0xdf6ec8 - (A + 18))
patches.append([LIB, '%x' % A, old[:len(new)].hex(), new.hex(), 'v21: FMOD stereo->stereo mix: mix every frame (the NEON part is missing on x86)'])
A = 0xdf6cf9   # FMOD_DSP_Connection_MixMonoToStereo_SIMD: count in edi for its plain loop, levels xmm1/xmm2
old = orig[A:A + 20]
assert old == bytes.fromhex('83e107' 'f30f105518' '894c2404' '0f84fa000000' 'c1e9'), old.hex()
new = bytes.fromhex('f30f105518' '89cf' '85ff') + b'\x0f\x84' + struct.pack('<i', 0xdf6e05 - (A + 15)) + b'\xe9' + struct.pack('<i', 0xdf6dd8 - (A + 20))
patches.append([LIB, '%x' % A, old.hex(), new.hex(), 'v21: FMOD mono->stereo mix: mix every frame (the NEON part is missing on x86)'])
# v22: the same NEON stripping in FMOD's linear resampler: its mono and stereo special cases for
# 8- and 16-bit sources kept only the leftover-frames loop (len & 7 mono, len & 3 stereo), so most
# resampled frames stayed empty and sounds came out as buzz. Let that plain loop run for every frame.
for A, reg in [(0xe130ea, 'c9'), (0xe13198, 'c9'), (0xe13248, 'f6'), (0xe13327, 'f6')]:
    old = orig[A:A + 3]
    assert old[:2] == bytes.fromhex('83e1' if reg == 'c9' else '83e6') and old[2] in (3, 7), old.hex()
    patches.append([LIB, '%x' % A, old.hex(), '85' + reg + '90', 'v22: FMOD linear resampler (%s, %s): resample every frame' %
                    ('mono' if old[2] == 7 else 'stereo', '16-bit' if A in (0xe130ea, 0xe13327) else '8-bit')])
hook = CAVE + hook_off
assert orig[POSTINIT:POSTINIT + 7] == bytes.fromhex('83ec1c89742414')
if FORCE: patches.append([LIB, '%x' % POSTINIT, orig[POSTINIT:POSTINIT + 7].hex(),
                (b'\xe9' + struct.pack('<i', hook - (POSTINIT + 5)) + b'\x90\x90').hex(),
                'v17 TEST: Component::performPostInitialize -> bridge (keeps PortalComponent on)'])
out = os.path.join(PATCHER, 'patches_forceon.json' if FORCE else 'patches.json')
json.dump(patches, open(out, 'w'), indent=1)
print('loader', len(text), 'bytes; wrote', out)
