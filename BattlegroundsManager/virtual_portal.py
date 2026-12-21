"""Virtual Skylanders portal for the Battlegrounds revival.

The game side (libportalbridge.so inside the patched APK) connects over TCP and
exchanges fixed 32-byte HID reports, exactly what a real portal sends and
receives. This script answers them like a portal with figure dumps on it.

Usage:
    py -I virtual_portal.py [--port 7777] [--place Bash] [--gui]

Console commands (type and press Enter):
    list                 show figure files and what is on the portal
    place NAME [SLOT]    put a figure (file name without .dump) on the portal
    remove SLOT|NAME     take a figure off
    quit

Figure files are 1024-byte dumps (64 blocks of 16 bytes, as read from the toy).
They are looked up, first match wins, in FIGURE_DIRS (the Manager sets it):
    figures/saved                    copies the game has written to
    figures (all subfolders)         drop-in dumps and figures/created (writable)
    Documents\\Skylanders\\Figures     (writable)
    extra folders from the settings  your own dump collection, READ-ONLY
When the game writes a block ('W') to a writable file, the file is updated and
the first write makes a one-time backup NAME.dump.orig next to it. A figure from
a read-only folder is never changed: its first write copies it to
figures/saved/NAME.dump and that copy is updated (and used from then on).

The Backend class is the only part that knows about figures. A future
RealPortalBackend (hidapi, USB portal) can replace it and pass reports through.
"""
import argparse
import os
import shutil
import socket
import struct
import sys
import threading
import time

REPORT = 32
SLOTS = 16
HERE = os.path.dirname(os.path.abspath(__file__))
SAVED_DIR = os.path.join(HERE, 'figures', 'saved')
# (folder, writable, search subfolders); the Manager sets this from its settings
FIGURE_DIRS = [
    (SAVED_DIR, True, False),
    (os.path.join(HERE, 'figures'), True, True),
    (os.path.join(os.path.expanduser('~'), 'Documents', 'Skylanders', 'Figures'), True, False),
]


def log(*a):
    print(time.strftime('%H:%M:%S'), *a, flush=True)


def find_figures():
    """name (lower case) -> (path, writable)"""
    out = {}
    for d, writable, recursive in FIGURE_DIRS:
        if not os.path.isdir(d):
            continue
        walk = os.walk(d) if recursive else [(d, [], os.listdir(d))]
        for root, dirs, files in walk:
            dirs.sort()
            for f in sorted(files):
                if f.lower().endswith(('.dump', '.sky', '.bin')):
                    out.setdefault(os.path.splitext(f)[0].lower(), (os.path.join(root, f), writable))
    return out


class Figure:
    def __init__(self, path, writable=True):
        self.path = path
        self.writable = writable
        self.name = os.path.splitext(os.path.basename(path))[0]
        with open(path, 'rb') as fh:
            data = fh.read()
        if len(data) < 1024:
            data += bytes(1024 - len(data))
        self.data = bytearray(data[:1024])
        # no backup for figures the Manager made itself (figures/created): there is nothing to keep
        self.backed_up = os.path.exists(path + '.orig') or \
            os.path.basename(os.path.dirname(os.path.abspath(path))).lower() == 'created'

    def block(self, n):
        return bytes(self.data[n * 16:(n + 1) * 16])

    def write_block(self, n, b):
        self.data[n * 16:(n + 1) * 16] = b
        if not self.writable:
            # read-only original: write the whole figure to a saved copy instead
            os.makedirs(SAVED_DIR, exist_ok=True)
            self.path = os.path.join(SAVED_DIR, self.name + '.dump')
            with open(self.path, 'wb') as fh:
                fh.write(self.data)
            self.writable = self.backed_up = True
            log('saved copy of', self.name, 'at', self.path)
            return
        if not self.backed_up:
            shutil.copy2(self.path, self.path + '.orig')
            self.backed_up = True
        with open(self.path, 'r+b') as fh:
            fh.seek(n * 16)
            fh.write(b)


class Backend:
    """Emulated portal: holds figures and builds the replies."""

    def __init__(self):
        self.lock = threading.Lock()
        self.slots = [None] * SLOTS      # Figure or None
        self.flags = [0] * SLOTS         # 0 none, 1 present, 3 added, 2 removed
        self.active = False
        self.connected = False           # a game is linked right now
        self.counter = 0
        self.color = (0, 0, 0)
        self.using = None                # 'virtual', 'real' or 'waiting' while a game is linked
        self.drop = False                # set to end the game's link (it reconnects in a second)
        # messages between the game's bridge and the PC app share the link: 32-byte frames that
        # start with 'Z' (the portal itself never sends or gets those)
        self.on_game_msg = None          # called with each 'Z' frame from the game
        self.cheats = False              # sent to the game: its developer cheats answer only when on
        self.outbox = []                 # 'Z' frames waiting to go to the game

    def app_hello(self):
        """Frames sent when a game links: ask for its achievements, tell it the cheats switch."""
        return [pad(b'ZH'), pad(b'ZC' + bytes([1 if self.cheats else 0]))]

    def set_cheats(self, on):
        self.cheats = bool(on)
        with self.lock:
            self.outbox.append(pad(b'ZC' + bytes([1 if self.cheats else 0])))

    def app_frame(self, rep):
        """True if rep was a 'Z' frame for the app (handled here, not portal traffic)."""
        if rep[:1] != b'Z':
            return False
        if self.on_game_msg:
            try:
                self.on_game_msg(rep)
            except Exception as e:
                log('app message error:', e)
        return True

    def take_outbox(self):
        with self.lock:
            out, self.outbox = self.outbox, []
        return out

    # ----- figure control -----
    def place(self, fig, slot=None):
        with self.lock:
            if slot is None:
                slot = next((i for i, s in enumerate(self.slots) if s is None), None)
            if slot is None:
                raise ValueError('portal is full')
            self.slots[slot] = fig
            self.flags[slot] = 3
            log('placed', fig.name, 'in slot', slot)
            return slot

    def remove(self, slot):
        with self.lock:
            if self.slots[slot] is not None:
                log('removed', self.slots[slot].name, 'from slot', slot)
                self.slots[slot] = None
                self.flags[slot] = 2

    # ----- protocol -----
    def status(self):
        with self.lock:
            bits = 0
            for i in range(SLOTS):
                bits |= (self.flags[i] & 3) << (2 * i)
                if self.flags[i] == 3:
                    self.flags[i] = 1
                elif self.flags[i] == 2:
                    self.flags[i] = 0
            self.counter = (self.counter + 1) & 0xFF
            return b'S' + struct.pack('<I', bits) + bytes([self.counter, 1 if self.active else 0])

    def command(self, buf):
        """Return the reply report (without padding) or None."""
        c = chr(buf[0]) if buf else ''
        if c == 'R':
            self.active = False
            return bytes([0x52, 0x02, 0x1B])
        if c == 'A':
            self.active = buf[1] == 1
            return bytes([0x41, buf[1], 0xFF, 0x77])
        if c == 'S':
            return self.status()
        if c == 'C':
            self.color = tuple(buf[1:4])
            return None
        if c == 'J':
            return bytes([0x4A])
        if c == 'L':
            return None
        if c == 'M':
            return bytes([0x4D, buf[1], 0x00, 0x19])
        if c == 'Q':
            slot, blk = buf[1] & 0x0F, buf[2]
            with self.lock:
                fig = self.slots[slot]
            if fig is None or blk >= 64:
                return bytes([0x51, 0x01, blk])
            return bytes([0x51, 0x10 | slot, blk]) + fig.block(blk)
        if c == 'W':
            slot, blk = buf[1] & 0x0F, buf[2]
            with self.lock:
                fig = self.slots[slot]
            if fig is None or blk >= 64:
                return bytes([0x57, 0x01, blk])
            fig.write_block(blk, bytes(buf[3:19]))
            log('game wrote block', blk, 'of', fig.name)
            return bytes([0x57, 0x10 | slot, blk])
        if c == 'V':
            return None
        log('unknown command', bytes(buf[:8]).hex())
        return None


def pad(b):
    return (b + bytes(REPORT))[:REPORT]


def serve_client(conn, backend, verbose):
    conn.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
    conn.settimeout(0.02)
    buf = b''
    last_status = 0.0
    try:
        for f in backend.app_hello():
            conn.sendall(f)
        while not backend.drop:
            for f in backend.take_outbox():
                conn.sendall(f)
            try:
                chunk = conn.recv(4096)
                if not chunk:
                    break
                buf += chunk
            except socket.timeout:
                pass
            while len(buf) >= REPORT:
                rep, buf = buf[:REPORT], buf[REPORT:]
                if backend.app_frame(rep):
                    continue
                if verbose:
                    log('<-', rep[:20].hex())
                ans = backend.command(rep)
                if ans is not None:
                    if verbose:
                        log('->', ans[:20].hex())
                    conn.sendall(pad(ans))
            now = time.monotonic()
            if backend.active and now - last_status > 0.05:   # real portal: ~20 status reports/s
                conn.sendall(pad(backend.status()))
                last_status = now
    except OSError as e:
        log('connection error:', e)
    finally:
        conn.close()
        log('game disconnected')


# what every USB portal understands: reset, activate, status, colour, read, write
USB_COMMANDS = set(b'RASCQW')


def serve_real(conn, real, backend, verbose):
    """Relay reports between the game and a real portal (real_portal.RealPortal)."""
    conn.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
    conn.settimeout(0.005)
    buf = b''
    skipped = set()
    try:
        for f in backend.app_hello():
            conn.sendall(f)
        while not backend.drop and real.alive:
            for f in backend.take_outbox():
                conn.sendall(f)
            try:
                chunk = conn.recv(4096)
                if not chunk:
                    break
                buf += chunk
            except socket.timeout:
                pass
            while len(buf) >= REPORT:
                rep, buf = buf[:REPORT], buf[REPORT:]
                if backend.app_frame(rep):
                    continue
                if rep[0] == 0x41:
                    backend.active = rep[1] == 1
                elif rep[0] == 0x52:
                    backend.active = False
                elif rep[0] == 0x57:
                    log('game wrote block', rep[2], 'of the figure in slot', rep[1] & 0x0F, '(real portal)')
                if verbose:
                    log('<-', rep[:20].hex())
                if rep[0] not in USB_COMMANDS:
                    # The game was made for the tablet portal and also sends light and speaker
                    # commands (J, L, M, V). A USB portal that does not know one can crash and
                    # drop off USB, so those are answered here, as the virtual portal does.
                    if rep[0] not in skipped:
                        skipped.add(rep[0])
                        log('not sent to the real portal (answered here):', chr(rep[0]) if 32 < rep[0] < 127 else hex(rep[0]))
                    ans = Backend().command(rep)
                    if ans:
                        conn.sendall(pad(ans))
                    continue
                real.write(rep)
            while True:
                try:
                    ans = real.incoming.get_nowait()
                except Exception:
                    break
                if verbose and ans[0] != 0x53:
                    log('->', ans[:20].hex())
                conn.sendall(ans)
    except OSError as e:
        log('connection error:', e)
    finally:
        conn.close()
        log('game disconnected')


def serve_waiting(conn, backend):
    """Real portal chosen but none plugged in: keep the game linked, answer nothing."""
    conn.settimeout(0.2)
    buf = b''
    try:
        for f in backend.app_hello():
            conn.sendall(f)
        while not backend.drop:
            for f in backend.take_outbox():
                conn.sendall(f)
            try:
                chunk = conn.recv(4096)
                if not chunk:
                    break
                buf += chunk
            except socket.timeout:
                pass
            while len(buf) >= REPORT:
                rep, buf = buf[:REPORT], buf[REPORT:]
                backend.app_frame(rep)
    except OSError:
        pass
    finally:
        conn.close()


def listen(port):
    """Open the portal's port on this PC only (127.0.0.1).

    The game reaches it from BlueStacks at 10.0.2.2, which BlueStacks maps to the
    PC's 127.0.0.1, or at 127.0.0.1 through `adb reverse`. Nothing outside this PC
    can connect, and Windows asks for no firewall permission.
    """
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    s.bind(('127.0.0.1', port))     # no SO_REUSEADDR: a second copy must fail here
    s.listen(1)
    log('virtual portal listening on port', port)
    return s


def server(port, backend, verbose, sock=None, chooser=None):
    """chooser() -> ('virtual', None) | ('real', RealPortal) | ('waiting', None), asked per game link."""
    s = sock or listen(port)
    while True:
        conn, addr = s.accept()
        backend.drop = False
        kind, real = chooser() if chooser else ('virtual', None)
        log('game connected from', addr[0], '- using the', kind, 'portal')
        backend.active = False
        backend.connected = True
        backend.using = kind
        try:
            if kind == 'real':
                try:
                    serve_real(conn, real, backend, verbose)
                finally:
                    real.close()
            elif kind == 'waiting':
                serve_waiting(conn, backend)
            else:
                serve_client(conn, backend, verbose)
        finally:
            backend.connected = backend.active = False
            backend.using = None


def console(backend):
    figs = find_figures()
    for line in sys.stdin:
        p = line.split()
        if not p:
            continue
        cmd = p[0].lower()
        try:
            if cmd == 'list':
                figs = find_figures()
                print('figures:', ', '.join(figs) or '(none)')
                for i, f in enumerate(backend.slots):
                    if f:
                        print(' slot', i, f.name)
            elif cmd == 'place':
                figs = find_figures()
                path = figs[p[1].lower()]
                backend.place(Figure(*path), int(p[2]) if len(p) > 2 else None)
            elif cmd == 'remove':
                if p[1].isdigit():
                    backend.remove(int(p[1]))
                else:
                    for i, f in enumerate(backend.slots):
                        if f and f.name.lower() == p[1].lower():
                            backend.remove(i)
            elif cmd in ('quit', 'exit'):
                os._exit(0)
            else:
                print('commands: list, place NAME [SLOT], remove SLOT|NAME, quit')
        except (KeyError, IndexError, ValueError) as e:
            print('error:', e)


def gui(backend):
    import tkinter as tk
    root = tk.Tk()
    root.title('Virtual portal')
    lb = tk.Listbox(root, width=30, height=24)
    lb.pack(side='left', fill='y')
    for n in find_figures():
        lb.insert('end', n)
    right = tk.Frame(root)
    right.pack(side='left', fill='both', padx=6)
    on = tk.Listbox(right, width=30, height=8)
    on.pack()

    def refresh():
        on.delete(0, 'end')
        for i, f in enumerate(backend.slots):
            if f:
                on.insert('end', '%d: %s' % (i, f.name))
        root.after(500, refresh)

    def place():
        sel = lb.curselection()
        if sel:
            backend.place(Figure(*find_figures()[lb.get(sel[0])]))

    def remove():
        sel = on.curselection()
        if sel:
            backend.remove(int(on.get(sel[0]).split(':')[0]))

    tk.Button(right, text='Place on portal', command=place).pack(fill='x')
    tk.Button(right, text='Remove', command=remove).pack(fill='x')
    refresh()
    root.mainloop()
    os._exit(0)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--port', type=int, default=7777)
    ap.add_argument('--place', action='append', default=[], help='figure to put on at start')
    ap.add_argument('--gui', action='store_true')
    ap.add_argument('-v', '--verbose', action='store_true')
    a = ap.parse_args()
    backend = Backend()
    figs = find_figures()
    for n in a.place:
        backend.place(Figure(*figs[n.lower()]))
    threading.Thread(target=server, args=(a.port, backend, a.verbose), daemon=True).start()
    if a.gui:
        gui(backend)
    else:
        console(backend)


if __name__ == '__main__':
    main()
