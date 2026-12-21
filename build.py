"""Build the revived Skylanders Battlegrounds from your own copy of the game.

    py -I build.py "Skylanders Battlegrounds 1.3.3.xapk"

What it does (nothing from the game is shipped with this project; everything comes from your XAPK):
  1. unpacks the game's APK and its OBB data file from the XAPK into _analysis\\xapk\\;
  2. applies the patches in _analysis\\patched\\patches.json to the game's x86 library and adds the
     portal bridge (_analysis\\portal\\bridge\\libportalbridge.so), giving the app its own package name
     (com.activision.skylanders.bgrnds.revive) so it installs next to the original;
  3. signs it with a key made on your PC the first time (_analysis\\patched\\bg-test.jks; keep it,
     updates must be signed with the same key);
  4. makes the Manager's figure pictures from the game's own portraits (_analysis\\portal\\icons\\).

Result: _analysis\\patched\\bg_v22.apk. Then start the Manager (Battlegrounds Manager.bat): it installs
the game and its data into BlueStacks the first time.

Needs: Python 3.10+ and a Java JDK (for keytool and jarsigner). Rebuilding the bridge itself
(portal\\bridge\\make_patches.py) also needs Zig and pyelftools; the build below does not.
"""
import os, secrets, shutil, subprocess, sys, zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
AN = os.path.join(HERE, '_analysis')
PKG = 'com.activision.skylanders.battlegrounds'
APK_NAME = PKG + '.apk'
OBB_NAME = 'Android/obb/%s/main.29.%s.obb' % (PKG, PKG)
XAPK_DIR = os.path.join(AN, 'xapk')
PATCHED = os.path.join(AN, 'patched')
OUT = os.path.join(PATCHED, 'bg_v22.apk')
KEY = os.path.join(PATCHED, 'bg-test.jks')
KEY_TXT = os.path.join(PATCHED, 'bg-test-key.txt')
ALIAS = 'bgtest'


def java_tool(name):
    exe = name + ('.exe' if os.name == 'nt' else '')
    found = shutil.which(name)
    if found:
        return found
    home = os.environ.get('JAVA_HOME')
    if home and os.path.exists(os.path.join(home, 'bin', exe)):
        return os.path.join(home, 'bin', exe)
    for root in (r'C:\Program Files\Microsoft', r'C:\Program Files\Java', r'C:\Program Files\Eclipse Adoptium'):
        if os.path.isdir(root):
            for d in sorted(os.listdir(root), reverse=True):
                p = os.path.join(root, d, 'bin', exe)
                if os.path.exists(p):
                    return p
    sys.exit('%s not found: install a Java JDK (for example Microsoft Build of OpenJDK) and try again.' % name)


def run(*args):
    shown = [os.path.basename(a) if i == 0 else '***' if args[i - 1] in ('-storepass', '-keypass') else a
             for i, a in enumerate(args)]
    print('>', ' '.join(shown))
    subprocess.run(args, check=True)


def unpack(xapk):
    z = zipfile.ZipFile(xapk)
    names = set(z.namelist())
    for need in (APK_NAME, OBB_NAME):
        if need not in names:
            sys.exit('%s is not the expected XAPK (Skylanders Battlegrounds 1.3.3): %s is missing.' % (xapk, need))
        dst = os.path.join(XAPK_DIR, *need.split('/'))
        if os.path.exists(dst) and os.path.getsize(dst) == z.getinfo(need).file_size:
            continue
        print('unpacking', need)
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        with z.open(need) as src, open(dst, 'wb') as out:
            shutil.copyfileobj(src, out, 1 << 22)


def password():
    if os.path.exists(KEY_TXT):
        for line in open(KEY_TXT, encoding='utf-8'):
            if line.startswith('storepass/keypass:'):
                return line.split(':', 1)[1].strip()
    if os.path.exists(KEY):
        sys.exit('%s exists but %s has no password line.' % (KEY, KEY_TXT))
    pw = secrets.token_urlsafe(18)
    run(java_tool('keytool'), '-genkeypair', '-keystore', KEY, '-alias', ALIAS, '-keyalg', 'RSA', '-keysize', '2048',
        '-validity', '10000', '-storepass', pw, '-keypass', pw, '-dname', 'CN=Battlegrounds Revival')
    with open(KEY_TXT, 'w', encoding='utf-8') as f:
        f.write('keystore: %s\nalias: %s\nstorepass/keypass: %s\n'
                '(signing key for your own revived Battlegrounds builds; keep it private, never publish it)\n'
                % (os.path.basename(KEY), ALIAS, pw))
    return pw


def main():
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    xapk = sys.argv[1]
    py = sys.executable
    tools = os.path.join(AN, 'tools')
    unpack(xapk)
    os.makedirs(PATCHED, exist_ok=True)
    tmp1, tmp2 = os.path.join(PATCHED, '_u.apk'), os.path.join(PATCHED, '_s.apk')
    run(py, '-I', os.path.join(tools, 'build_apk2.py'), os.path.join(XAPK_DIR, APK_NAME), tmp1,
        os.path.join(PATCHED, 'patches.json'),
        'lib/x86/libportalbridge.so=' + os.path.join(AN, 'portal', 'bridge', 'libportalbridge.so'))
    run(py, '-I', os.path.join(tools, 'rename_pkg.py'), tmp1, tmp2)
    os.remove(tmp1)
    pw = password()
    run(java_tool('jarsigner'), '-keystore', KEY, '-storepass', pw, '-keypass', pw,
        '-digestalg', 'SHA-256', '-sigalg', 'SHA256withRSA', tmp2, ALIAS)
    os.replace(tmp2, OUT)
    print('built', OUT)
    icons = os.path.join(AN, 'portal', 'icons')
    if not (os.path.isdir(icons) and len(os.listdir(icons)) >= 110):
        print('making the figure pictures (about a minute)')
        run(py, '-I', os.path.join(tools, 'make_icons.py'), os.path.join(XAPK_DIR, *OBB_NAME.split('/')), icons)
    print('\nDone. Put your figure dumps in the dumps folder and start "Battlegrounds Manager.bat".')


if __name__ == '__main__':
    main()
