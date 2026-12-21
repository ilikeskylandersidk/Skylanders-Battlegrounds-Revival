"""Battlegrounds Manager: one window that starts BlueStacks and the game, acts as the portal,
shows the game's achievements and holds the game's developer cheats (off unless switched on).

The window is a page (web/index.html) served on 127.0.0.1 and shown in a Microsoft Edge app
window (no browser frame). Closing that window closes the portal.

Started from the desktop shortcut "Battlegrounds Manager" (pythonw, so no console window).
Messages go to portal_app.log next to this file.

What it does:
  * opens the virtual portal on this PC (127.0.0.1:7777). The game inside BlueStacks
    reaches it at 10.0.2.2 by itself, so no adb command is needed;
  * starts BlueStacks (instance Pie64) and the revived game, if the box is ticked;
    installs the game first if it is missing (needs Android Debug Bridge on in BlueStacks);
  * shows every figure dump, grouped by game and element, with a search box.
    Click a figure to put it on the portal, click it again to take it off;
  * puts back whatever was on the portal last time;
  * uses a real USB Portal of Power instead, when one is plugged in (see real_portal.py).
    The window has a switch: Auto (real portal when plugged in), Real portal, Virtual portal;
  * Achievements tab: the game's 31 achievements. The game's bridge keeps their progress
    (Google Play Games, where they used to go, can't sign in) and sends it over the portal link
    ('Z' 'A' frames, see virtual_portal.Backend); a pop-up shows each one as it is earned;
  * Cheats tab: a switch (off at first) that lets the game's own developer cheats work, and a
    button per cheat that taps its code on the roster's element buttons (adb input tap).
    Achievements are paused while it is on, and what cheats gave never counts towards them
    (the game's bridge keeps an offset per achievement, see portalbridge.c).

Figure files are never changed in the dumps folder: see virtual_portal.Figure.
"""
import json
import os
import struct
import subprocess
import sys
import threading
import time
import traceback

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)          # -I leaves this folder out
import virtual_portal as vp       # noqa: E402
try:
    import real_portal as rp      # noqa: E402
except OSError:                   # not Windows
    rp = None

PORT = 7777
PACKAGE = 'com.activision.skylanders.bgrnds.revive'
INSTANCE = 'Pie64'
BLUESTACKS = r'C:\Program Files\BlueStacks_nxt'
PLAYER = os.path.join(BLUESTACKS, 'HD-Player.exe')
ADB = os.path.join(BLUESTACKS, 'HD-Adb.exe')
CONFIG = r'C:\ProgramData\BlueStacks_nxt\bluestacks.conf'
ANALYSIS = os.path.dirname(HERE)
APK = os.path.join(ANALYSIS, 'patched', 'bg_v22.apk')
OBB_SRC = os.path.join(ANALYSIS, 'xapk', 'Android', 'obb', 'com.activision.skylanders.battlegrounds',
                       'main.29.com.activision.skylanders.battlegrounds.obb')
OBB_DST = '/sdcard/Android/obb/%s/main.29.%s.obb' % (PACKAGE, PACKAGE)
DUMPS = os.path.normpath(os.path.join(ANALYSIS, '..', 'dumps'))
STATE = os.path.join(ANALYSIS, 'figures', 'portal_state.json')
TABLE = os.path.join(HERE, 'game_figures.json')
ACHIEVEMENTS = os.path.join(HERE, 'achievements.json')
QUIET = getattr(subprocess, 'CREATE_NO_WINDOW', 0)
MODES = ('auto', 'real', 'virtual')
MAX_SKYLANDERS = 2      # Scripts.PortalComponent.tooManyToys: more than 2 Skylanders is "too many"

ELEMENT_ORDER = ['Air', 'Earth', 'Fire', 'Water', 'Life', 'Undead', 'Magic', 'Tech']
COLORS = {'Air': '#7fc7e8', 'Earth': '#b08a5a', 'Fire': '#e8743b', 'Water': '#3b82c4',
          'Life': '#6cbf4a', 'Undead': '#8a8aa8', 'Magic': '#a35bc9', 'Tech': '#e0a526'}


# ----------------------------------------------------------------- figures

def game_id(toy, sub):
    """Scripts.GlobalHelper.getSkylanderId: toy ID + variant -> the game's character ID."""
    if sub & 0x1000:                                   # 2012 (Giants era) figures
        if toy in (10, 15, 26, 100, 106, 110) and sub & 3 == 3:
            return 4000 + toy                          # Legendary versions
        if toy == 18 and sub & 0xC00 == 0xC00:
            return 3018                                # Royal Double Trouble
    elif sub & 0x2000:                                 # 2013 (Swap Force era) figures
        if toy == 16 and sub & 0xC02 == 0xC02:
            return 28                                  # Dark Spyro
        if toy == 26 and (sub & 0xC02 == 0xC02 or sub & 0x801 == 0x801):
            return 3019                                # Ninja Stealth Elf
    return toy


# toy IDs that are their own toy but belong on another character's card
BASE_OF = {28: 16,          # Dark Spyro (2011 figure) -> Spyro
           404: 4, 416: 16, 419: 19, 430: 30}   # 2012 Legendary Bash/Spyro/Trigger Happy/Chop Chop


def base_toy(toy):
    """The base character a figure belongs to in the window: its toy ID (one card per character,
    all series and variants together). The game's own mapping (game_id) still decides what it counts as."""
    return BASE_OF.get(toy, toy)


def crown(e):
    """The crown the game gives for a figure (Scripts.GlobalHelper.isLightCore / is2012Character)."""
    if e.sub & 0x1000:
        giant = e.kind == 'giant' or 100 <= e.toy <= 115
        return 'orange + yellow' if (e.sub & 0x200 and not giant) else 'orange'
    return 'green'


class Entry:
    """One figure file as the window shows it."""

    def __init__(self, name, path, game, table):
        self.name, self.path, self.game = name, path, game
        with open(path, 'rb') as fh:
            head = fh.read(0x20)
        toy, sub = (struct.unpack_from('<H', head, 0x10)[0], struct.unpack_from('<H', head, 0x1C)[0]) \
            if len(head) >= 0x20 else (0xFFFF, 0)
        self.toy, self.sub = toy, sub
        self.gid = game_id(toy, sub)
        self.base = base_toy(toy)
        self.chase = 'chase' in os.path.relpath(path, DUMPS).lower()
        info = table.get(str(self.gid))
        self.supported = info is not None
        self.kind = info['kind'] if info else ''
        self.element = info['element'] if info else ''
        self.game_name = info['name'] if info else ''


def load_entries():
    with open(TABLE, encoding='utf-8') as fh:
        table = json.load(fh)['figures']
    found = vp.find_figures()                  # name -> (path, writable), saved copies first
    entries, seen = [], set()
    if os.path.isdir(DUMPS):
        for root, dirs, files in os.walk(DUMPS):
            dirs.sort()
            rel = os.path.relpath(root, DUMPS).split(os.sep)
            game = rel[0].split('. ', 1)[-1] if rel[0] != '.' else 'Other'
            for f in sorted(files):
                stem, ext = os.path.splitext(f)
                if ext.lower() in ('.dump', '.sky', '.bin') and stem.lower() not in seen:
                    seen.add(stem.lower())
                    path = found.get(stem.lower(), (os.path.join(root, f), False))[0]
                    entries.append(Entry(stem, path, game, table))
    for key, (path, _) in found.items():            # figures that are only in the other folders
        if key not in seen:
            seen.add(key)
            entries.append(Entry(os.path.splitext(os.path.basename(path))[0], path, 'Other', table))
    return entries


# ----------------------------------------------------------------- BlueStacks

def player_running():
    out = subprocess.run(['tasklist', '/FI', 'IMAGENAME eq HD-Player.exe'],
                         capture_output=True, text=True, creationflags=QUIET).stdout
    return 'HD-Player.exe' in out


def adb(*args, timeout=60):
    try:
        return subprocess.run([ADB, '-s', 'emulator-5554', *args], capture_output=True, text=True,
                              errors='replace', timeout=timeout, creationflags=QUIET)
    except (OSError, subprocess.TimeoutExpired) as e:
        return subprocess.CompletedProcess(args, 1, '', str(e))


def adb_ready():
    return adb('shell', 'getprop', 'sys.boot_completed', timeout=10).stdout.strip() == '1'


class Launcher:
    """Starts BlueStacks and the game in the background and reports what it is doing."""

    def __init__(self):
        self.status = ''

    def say(self, text):
        self.status = text
        vp.log(text)

    def start(self, launch_game):
        threading.Thread(target=self._run, args=(launch_game,), daemon=True).start()

    def _run(self, launch_game):
        try:
            if not os.path.exists(PLAYER):
                self.say('BlueStacks is not installed')
                return
            was_running = player_running()
            if not was_running:
                self.say('Starting BlueStacks...')
                subprocess.Popen([PLAYER, '--instance', INSTANCE], creationflags=QUIET)
            # wait for Android to finish starting (adb), at most 4 minutes
            ready = False
            for _ in range(80):
                if adb_ready():
                    ready = True
                    break
                if not was_running and not player_running():
                    self.say('BlueStacks was closed')
                    return
                time.sleep(3)
            if ready:
                self._install_if_missing()
                adb('reverse', 'tcp:%d' % PORT, 'tcp:%d' % PORT)   # spare route; 10.0.2.2 works without it
            if launch_game:
                self.say('Starting the game...')
                if ready:
                    adb('shell', 'monkey', '-p', PACKAGE, '-c', 'android.intent.category.LAUNCHER', '1')
                else:   # adb is off in BlueStacks: ask BlueStacks itself
                    subprocess.Popen([PLAYER, '--instance', INSTANCE, '--cmd', 'launchApp',
                                      '--package', PACKAGE], creationflags=QUIET)
                self.say('Game started' if ready else 'Asked BlueStacks to start the game')
            else:
                self.say('BlueStacks is running')
        except Exception:
            vp.log(traceback.format_exc())
            self.say('Could not start BlueStacks (see portal_app.log)')

    def _install_if_missing(self):
        if PACKAGE not in adb('shell', 'pm', 'list', 'packages', PACKAGE).stdout:
            if not os.path.exists(APK):
                self.say('The game is not installed and %s is missing' % APK)
                return
            self.say('Installing the game (first time only)...')
            r = adb('install', '-r', APK, timeout=600)
            if 'Success' not in (r.stdout + r.stderr):
                self.say('Installing the game failed (see portal_app.log)')
                vp.log(r.stdout, r.stderr)
                return
        size = str(os.path.getsize(OBB_SRC)) if os.path.exists(OBB_SRC) else None
        if size and size not in adb('shell', 'ls', '-l', OBB_DST).stdout.split():
            self.say('Copying the game data, 650 MB (first time only)...')
            adb('shell', 'mkdir', '-p', OBB_DST.rsplit('/', 1)[0])
            r = adb('push', OBB_SRC, OBB_DST, timeout=1800)
            if r.returncode:
                vp.log(r.stdout, r.stderr)
                self.say('Copying the game data failed (see portal_app.log)')


# ----------------------------------------------------------------- state

def load_state():
    try:
        with open(STATE, encoding='utf-8') as fh:
            return json.load(fh)
    except (OSError, ValueError):
        return {}


def save_state(backend, launch_game, mode='auto', achievements=None, cheats=False):
    os.makedirs(os.path.dirname(STATE), exist_ok=True)
    with open(STATE, 'w', encoding='utf-8') as fh:
        json.dump({'on_portal': [f.name for f in backend.slots if f], 'start_game': launch_game,
                   'portal_mode': mode, 'cheats': bool(cheats), 'achievements': achievements or {}}, fh, indent=1)


# ----------------------------------------------------------------- cheats
# Scripts.RosterElementListCheatManager: on the roster screen, tapping the element buttons
# 1st, 8th, 2nd, 7th, 3rd, 6th, 4th, 5th and then the cheat's own button runs a cheat (only while
# the game's ShippedUpdateVersion is above 2: the bridge says 3 while the switch is on).
CHEAT_PREFIX = [0, 7, 1, 6, 2, 5, 3, 4]
CHEATS = [
    {'n': 0, 'title': 'Unlock every Skylander', 'what': 'Every Skylander becomes yours for good, as if bought. '
                                                      'Gems you paid for Skylanders are given back.'},
    {'n': 1, 'title': 'Unlock every level', 'what': 'Opens every battle on the map.'},
    {'n': 2, 'title': 'Lots of coins and gems', 'what': 'Multiplies your coins and gems by 10, then adds 1,000 of each.'},
    {'n': 3, 'title': 'Portal Master level +5', 'what': 'Raises your Portal Master level by 5.'},
    {'n': 4, 'title': 'Portal Master level -5', 'what': 'Lowers your Portal Master level by 5.'},
    {'n': 5, 'title': 'Skip battles on/off', 'what': 'Battles on the map are skipped until you run it again '
                                                   'or restart the game.'},
]
# where the 8 element buttons are on the roster screen (1600x900), in the game's own order
ELEMENT_TAPS = [(455, 835), (554, 835), (653, 835), (753, 835), (853, 835), (952, 835), (1052, 835), (1151, 835)]


# ----------------------------------------------------------------- window (web page)

UI_PORT = 7780
WEB = os.path.join(HERE, 'web')
ICONS = os.path.join(HERE, 'icons')
EDGE = [r'C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe',
        r'C:\Program Files\Microsoft\Edge\Application\msedge.exe']
TYPES = {'.html': 'text/html; charset=utf-8', '.png': 'image/png', '.ttf': 'font/ttf',
         '.ico': 'image/x-icon', '.json': 'application/json'}


def make_cards(entries, table=None):
    """One card per character as the game counts it (GlobalHelper.getSkylanderId): every dump that
    maps to that character, from any series or game, is a version in its drop-down. Versions the game
    counts as their own character (Legendary, Dark Spyro, Ninja Stealth Elf, Royal Double Trouble)
    get their own card."""
    by_base = {}
    for e in entries:
        if e.supported:
            by_base.setdefault(e.gid, []).append(e)
    cards = []
    for base, versions in by_base.items():
        plain = [v for v in versions if v.gid == base] or versions
        first = min(plain, key=lambda v: (v.chase, v.sub != 0, len(v.name)))
        gid = first.gid
        if first.kind.startswith('swap'):
            title = min((v.name for v in versions), key=len)      # e.g. "Boom Jet Top"
        else:
            title = first.game_name
        # the plain figure first, then by series, then the others by name
        versions.sort(key=lambda v: (v.name.lower() != title.lower(), v.gid != gid, v.chase, v.sub & 0x3000, v.name))
        # Hidden Treasure / Platinum Treasure Chest (toy 201): the one magic item Battlegrounds uses,
        # a coin bonus in battles while it is on the portal (ProgressionState._treasureChestActive)
        # Swap Force tops and bottoms get their own tab, Swappers; the Swap Force tab keeps the whole figures
        game = 'Magic items' if first.kind == 'magic item' else 'Swappers' if first.kind.startswith('swap') else first.game
        cards.append({'key': str(gid), 'gid': gid, 'title': title, 'game': game,
                      'element': first.element, 'kind': first.kind,
                      'half': first.game_name if first.kind.startswith('swap') else '',   # "Boom" (top), "Jet" (bottom)
                      'versions': [{'name': v.name, 'saved': os.path.dirname(v.path) == vp.SAVED_DIR,
                                    'note': version_note(v, gid)} for v in versions]})
    order = {g: i for i, g in enumerate(["Spyro's Adventure", 'Giants', 'Swap Force', 'Swappers', 'Magic items'])}
    cards.sort(key=lambda c: (order.get(c['game'], 9), c['kind'] == 'swap bottom', c['title'].lower()))
    return cards


def version_note(v, gid):
    if v.kind.startswith('swap') or v.kind == 'magic item':
        return 'colour variant' if v.chase else ''
    parts = []
    if v.gid != gid:
        parts.append('counts as %s in game' % v.game_name)
    elif v.chase:
        parts.append('colour variant')
    parts.append('%s crown' % crown(v))
    return ', '.join(parts)


class Portal:
    """Everything the page can ask for."""

    def __init__(self, backend):
        self.backend = backend
        self.entries = load_entries()
        self.by_name = {e.name.lower(): e for e in self.entries}
        self.state = load_state()
        self.launch_game = self.state.get('start_game', True)
        self.launcher = Launcher()
        self.token = os.urandom(16).hex()
        self.last_seen = time.time()   # the page's last request
        self.mode = self.state.get('portal_mode', 'auto')
        if self.mode not in MODES:
            self.mode = 'auto'
        self.real_found = None         # name of the real portal plugged in, if any
        self.real = None               # the RealPortal the game is using now
        with open(TABLE, encoding='utf-8') as fh:
            self.table = json.load(fh)['figures']
        with open(ACHIEVEMENTS, encoding='utf-8') as fh:
            self.ach_defs = json.load(fh)['achievements']
        self.ach_key = {}
        for a in self.ach_defs:
            self.ach_key[a['id'].lower()] = self.ach_key[a['android_id'].lower()] = a['id']
        self.ach = self.state.get('achievements', {})      # id -> {'pct', 'done', 'when'}
        self.ach_events = []                               # [(seq, title)] earned while this window is open
        self.ach_seq = 0
        self.cheats = bool(self.state.get('cheats', False))
        self.cheat_busy = False
        backend.cheats = self.cheats
        backend.on_game_msg = self.on_game_msg
        self.lock = threading.Lock()

    def save(self):
        save_state(self.backend, self.launch_game, self.mode, self.ach, self.cheats)

    # ----- achievements (frames from the game's bridge) -----
    def on_game_msg(self, rep):
        if rep[1:2] != b'A' or self.cheats:      # achievements are paused while cheats are on
            return
        pct, done = min(rep[2], 100), rep[3] != 0
        key = self.ach_key.get(rep[4:].split(b'\0')[0].decode('ascii', 'replace').lower())
        if not key:
            return
        with self.lock:
            old = self.ach.get(key, {'pct': 0, 'done': False})
            if pct <= old['pct'] and done <= old['done']:
                return
            new = {'pct': max(pct, old['pct']), 'done': done or old['done'], 'when': old.get('when')}
            if new['done'] and not old['done']:
                new['when'] = time.strftime('%Y-%m-%d')
                self.ach_seq += 1
                title = next(a['title'] for a in self.ach_defs if a['id'] == key)
                self.ach_events = (self.ach_events + [(self.ach_seq, title)])[-10:]
                vp.log('achievement earned:', title)
            self.ach[key] = new
        self.save()

    def achievements(self):
        out = []
        for a in self.ach_defs:
            got = self.ach.get(a['id'], {})
            out.append(dict(a, pct=got.get('pct', 0), done=got.get('done', False), when=got.get('when')))
        return out

    # ----- cheats -----
    def set_cheats(self, on):
        self.cheats = bool(on)
        self.backend.set_cheats(self.cheats)
        self.save()

    def run_cheat(self, n):
        if not self.cheats:
            raise ValueError('Switch cheats on first.')
        if not any(c['n'] == n for c in CHEATS):
            raise ValueError('No such cheat')
        if not self.backend.connected:
            raise ValueError('Start the game first.')
        if self.cheat_busy:
            raise ValueError('A cheat is still being entered.')
        self.cheat_busy = True
        try:
            for i in CHEAT_PREFIX + [n]:
                x, y = ELEMENT_TAPS[i]
                r = adb('shell', 'input', 'tap', str(x), str(y), timeout=15)
                if r.returncode:
                    raise ValueError('Could not reach the game (is ADB on in BlueStacks?)')
                time.sleep(0.35)
        finally:
            self.cheat_busy = False

    # ----- real or virtual portal -----
    def wanted(self, found):
        if self.mode == 'virtual' or rp is None:
            return 'virtual'
        if found:
            return 'real'
        return 'waiting' if self.mode == 'real' else 'virtual'

    def choose(self):
        """Asked by the portal server each time the game links up."""
        found = rp.find_portals() if rp and self.mode != 'virtual' else []
        self.real_found = found[0][1] if found else None
        kind = self.wanted(found)
        if kind == 'real':
            real = rp.open_first(vp.log)
            if real:
                self.real = real
                return 'real', real
            vp.log('the real portal could not be opened (is another program using it?)')
            kind = 'waiting' if self.mode == 'real' else 'virtual'
        self.real = None
        return kind, None

    def watch(self):
        """Every 2 s: notice a real portal being plugged in or out, or the switch being changed."""
        while True:
            try:
                found = rp.find_portals() if rp else []
                self.real_found = found[0][1] if found else None
                b = self.backend
                if b.connected and b.using and b.using != self.wanted(found):
                    vp.log('switching to the', self.wanted(found), 'portal')
                    b.drop = True          # the game links up again in about a second
            except Exception:
                vp.log(traceback.format_exc())
            time.sleep(2)

    def set_mode(self, mode):
        if mode not in MODES:
            raise ValueError('unknown portal mode')
        self.mode = mode
        self.save()

    def on_portal(self):
        return {f.name.lower(): i for i, f in enumerate(self.backend.slots) if f}

    def skylanders(self, names):
        tops = bottoms = other = 0
        for n in names:
            kind = getattr(self.by_name.get(n), 'kind', '')
            tops += kind == 'swap top'
            bottoms += kind == 'swap bottom'
            other += kind not in ('swap top', 'swap bottom', 'magic item')   # the game allows one non-Skylander
        return other + max(tops, bottoms)

    def place(self, name):
        e = self.by_name.get(name.lower())
        if e is None:
            raise ValueError('No figure called %s' % name)
        if not e.supported:
            raise ValueError('%s is not used by Battlegrounds' % e.name)
        placed = self.on_portal()
        if name.lower() in placed:
            return
        for other in list(placed):       # one version of a character at a time
            o = self.by_name.get(other)
            if o and o.gid == e.gid:
                self.backend.remove(placed[other])
                placed.pop(other)
        if self.skylanders(list(placed) + [name.lower()]) > MAX_SKYLANDERS:
            raise ValueError('The game takes at most %d Skylanders at once. Take one off first.' % MAX_SKYLANDERS)
        path, writable = vp.find_figures().get(name.lower(), (e.path, False))
        self.backend.place(vp.Figure(path, writable))
        self.save()

    def remove(self, name):
        i = self.on_portal().get(name.lower())
        if i is not None:
            self.backend.remove(i)
        self.save()

    def place_swapper(self, top, bottom):
        """Put a top and a bottom on together. The game reads them as one Skylander, so any other
        halves come off first."""
        t, b = self.by_name.get(top.lower()), self.by_name.get(bottom.lower())
        if not (t and t.kind == 'swap top' and b and b.kind == 'swap bottom'):
            raise ValueError('Pick a top and a bottom')
        for name, i in self.on_portal().items():
            o = self.by_name.get(name)
            if o and o.kind.startswith('swap') and name not in (top.lower(), bottom.lower()):
                self.backend.remove(i)
        self.place(top)
        try:
            self.place(bottom)
        except ValueError:
            self.remove(top)
            raise

    def clear(self):
        for i, f in enumerate(self.backend.slots):
            if f:
                self.backend.remove(i)
        self.save()

    def real_figures(self):
        if not (self.real and self.backend.using == 'real'):
            return []
        out = []
        for slot, (toy, sub) in self.real.on_portal():
            gid = rp.toy_name_id(toy, sub)
            info = self.table.get(str(gid))
            out.append({'slot': slot, 'gid': gid if info else None,
                        'name': info['name'] if info else 'Figure %d (not in Battlegrounds)' % toy})
        return out

    def status(self):
        b = self.backend
        return {'connected': b.connected, 'active': b.active and b.connected, 'launcher': self.launcher.status,
                'start_game': self.launch_game, 'mode': self.mode, 'using': b.using,
                'real_found': self.real_found, 'real_supported': rp is not None,
                'real_figures': self.real_figures(),
                'cheats': self.cheats, 'ach_seq': self.ach_seq, 'ach_events': self.ach_events[-5:],
                'ach_earned': sum(1 for a in self.ach.values() if a.get('done')), 'ach_total': len(self.ach_defs),
                'on_portal': [{'name': f.name, 'slot': i,
                               'gid': getattr(self.by_name.get(f.name.lower()), 'gid', 0)}
                              for i, f in enumerate(b.slots) if f]}

    def restore(self):
        for n in self.state.get('on_portal', []):
            try:
                self.place(n)
            except (OSError, ValueError) as err:
                vp.log('could not put back', n, err)


def serve_page(portal):
    from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
    from urllib.parse import urlparse

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def send(self, code, body, ctype='application/json'):
            if isinstance(body, (dict, list)):
                body = json.dumps(body).encode()
            elif isinstance(body, str):
                body = body.encode()
            self.send_response(code)
            self.send_header('Content-Type', ctype)
            self.send_header('Content-Length', str(len(body)))
            self.send_header('Cache-Control', 'no-store')
            self.end_headers()
            self.wfile.write(body)

        def allowed(self):
            # only this PC's own page: right Host (no DNS rebinding) and the secret token
            host = self.headers.get('Host', '')
            return host in ('127.0.0.1:%d' % UI_PORT, 'localhost:%d' % UI_PORT)

        def do_GET(self):
            if not self.allowed():
                return self.send(403, 'no')
            path = urlparse(self.path).path
            if path.startswith('/api/'):
                if self.headers.get('X-Portal') != portal.token:
                    return self.send(403, 'no')
                if path == '/api/figures':
                    return self.send(200, {'cards': make_cards(portal.entries)})
                if path == '/api/achievements':
                    return self.send(200, {'achievements': portal.achievements()})
                if path == '/api/cheats':
                    return self.send(200, {'on': portal.cheats, 'cheats': CHEATS})
                if path == '/api/state':
                    portal.last_seen = time.time()
                    return self.send(200, portal.status())
                return self.send(404, 'no')
            if path in ('/', '/index.html'):
                file = os.path.join(WEB, 'index.html')
            elif path.startswith('/icons/'):
                file = os.path.join(ICONS, os.path.basename(path))
            elif path.startswith('/fonts/'):
                file = os.path.join(WEB, 'fonts', os.path.basename(path))
            elif path == '/portal_icon.png':
                file = os.path.join(WEB, 'portal_icon.png')
            elif path == '/favicon.ico':
                file = os.path.join(HERE, 'battlegrounds_portal.ico')
            else:
                return self.send(404, 'not found', 'text/plain')
            try:
                with open(file, 'rb') as fh:
                    data = fh.read()
            except OSError:
                return self.send(404, 'not found', 'text/plain')
            self.send(200, data, TYPES.get(os.path.splitext(file)[1], 'application/octet-stream'))

        def do_POST(self):
            if not self.allowed() or self.headers.get('X-Portal') != portal.token:
                return self.send(403, 'no')
            try:
                n = int(self.headers.get('Content-Length') or 0)
                body = json.loads(self.rfile.read(n) or b'{}')
                path = urlparse(self.path).path
                if path == '/api/place':
                    portal.place(str(body['name']))
                elif path == '/api/place_swapper':
                    portal.place_swapper(str(body['top']), str(body['bottom']))
                elif path == '/api/remove':
                    portal.remove(str(body['name']))
                elif path == '/api/clear':
                    portal.clear()
                elif path == '/api/start_game':
                    portal.launcher.start(True)
                elif path == '/api/cheats':
                    portal.set_cheats(bool(body.get('on')))
                elif path == '/api/cheat':
                    portal.run_cheat(int(body['n']))
                elif path == '/api/settings':
                    if 'start_game' in body:
                        portal.launch_game = bool(body.get('start_game'))
                    if 'portal_mode' in body:
                        portal.set_mode(str(body['portal_mode']))
                    portal.save()
                else:
                    return self.send(404, 'no')
                return self.send(200, portal.status())
            except (ValueError, KeyError, OSError) as err:
                return self.send(400, str(err).strip("'"), 'text/plain')

    httpd = ThreadingHTTPServer(('127.0.0.1', UI_PORT), Handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    return 'http://127.0.0.1:%d/?t=%s' % (UI_PORT, portal.token)


def open_window(url):
    """Show the page in an Edge app window; return the process to wait on (None: no Edge)."""
    edge = next((e for e in EDGE if os.path.exists(e)), None)
    if not edge:
        import webbrowser
        webbrowser.open(url)
        return None
    profile = os.path.join(os.environ.get('LOCALAPPDATA', HERE), 'BattlegroundsPortal', 'edge')
    return subprocess.Popen([edge, '--app=' + url, '--user-data-dir=' + profile, '--start-maximized',
                             '--no-first-run', '--no-default-browser-check', '--disable-features=Translate'],
                            creationflags=QUIET)


def run(backend, sock):
    portal = Portal(backend)
    portal.restore()
    threading.Thread(target=vp.server, args=(PORT, backend, False, sock, portal.choose), daemon=True).start()
    threading.Thread(target=portal.watch, daemon=True).start()
    url = serve_page(portal)
    vp.log('portal page:', url)
    portal.launcher.start(portal.launch_game)
    window = open_window(url)
    if window is None:          # no Edge: keep serving until the PC portal is closed some other way
        while True:
            time.sleep(3600)
    window.wait()
    # If Edge handed the page to a process that was already running, the one started here ends at
    # once: then the portal stays open as long as the page keeps asking for the state.
    while time.time() - portal.last_seen < 6:
        time.sleep(2)


def main():
    windowless = sys.stdout is None
    if windowless:
        sys.stdout = sys.stderr = open(os.path.join(HERE, 'portal_app.log'), 'w', buffering=1, encoding='utf-8')
    try:
        sock = vp.listen(PORT)
    except OSError:
        import ctypes
        ctypes.windll.user32.MessageBoxW(None, 'The Battlegrounds Manager is already open '
                                         '(or something else is using port %d).' % PORT,
                                         'Battlegrounds Manager', 0x40)
        return
    try:
        run(vp.Backend(), sock)
    except Exception:
        traceback.print_exc()
        raise
    finally:
        os._exit(0)


if __name__ == '__main__':
    main()
