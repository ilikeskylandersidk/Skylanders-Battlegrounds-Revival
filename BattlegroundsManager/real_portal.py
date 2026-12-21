"""Real USB Portal of Power for the Battlegrounds revival (Windows, no extra packages).

The game's own portal driver (tfbPortalDriver_V2, inside the game) already speaks the real
portal's protocol: 32-byte HID reports such as R (reset), A (activate), S (status), Q (read a
block), W (write a block), C (colour). With a real portal plugged in, the PC side therefore only
relays those reports: game -> portal and portal -> game, unchanged. Nothing is ever written to a
toy unless the game itself sends a W command, exactly as with the portal on a console.

Supported: the USB portals that show up as a HID device, vendor 0x1430 (Activision) product
0x0150. That is the portal sold with the PS3, PS4, Wii, Wii U and PC/Mac versions of every
Skylanders game (Spyro's Adventure to Imaginators; the Traptanium portal too).
Not supported: the Xbox 360 and Xbox One portals. Windows does not treat them as HID devices
(the 360 one is an Xbox controller-type device), so they cannot be opened this way.

It uses Windows' own hid.dll and setupapi.dll through ctypes.
"""
import ctypes
import ctypes.wintypes as W
import queue
import struct
import threading

PORTAL_IDS = {(0x1430, 0x0150): 'Portal of Power (USB)'}
REPORT = 32

_setupapi = ctypes.WinDLL('setupapi', use_last_error=True)
_hid = ctypes.WinDLL('hid', use_last_error=True)
_k32 = ctypes.WinDLL('kernel32', use_last_error=True)
HANDLE = ctypes.c_void_p
INVALID = ctypes.c_void_p(-1).value


class GUID(ctypes.Structure):
    _fields_ = [('Data1', W.DWORD), ('Data2', W.WORD), ('Data3', W.WORD), ('Data4', ctypes.c_ubyte * 8)]


class SP_DEVICE_INTERFACE_DATA(ctypes.Structure):
    _fields_ = [('cbSize', W.DWORD), ('InterfaceClassGuid', GUID), ('Flags', W.DWORD),
                ('Reserved', ctypes.c_void_p)]


class HIDD_ATTRIBUTES(ctypes.Structure):
    _fields_ = [('Size', W.ULONG), ('VendorID', W.USHORT), ('ProductID', W.USHORT),
                ('VersionNumber', W.USHORT)]


class HIDP_CAPS(ctypes.Structure):
    _fields_ = [('Usage', W.USHORT), ('UsagePage', W.USHORT), ('InputReportByteLength', W.USHORT),
                ('OutputReportByteLength', W.USHORT), ('FeatureReportByteLength', W.USHORT),
                ('Reserved', W.USHORT * 17), ('Rest', W.USHORT * 10)]


class OVERLAPPED(ctypes.Structure):
    _fields_ = [('Internal', ctypes.c_size_t), ('InternalHigh', ctypes.c_size_t),
                ('Offset', W.DWORD), ('OffsetHigh', W.DWORD), ('hEvent', HANDLE)]


_setupapi.SetupDiGetClassDevsW.restype = HANDLE
_setupapi.SetupDiGetClassDevsW.argtypes = [ctypes.POINTER(GUID), W.LPCWSTR, W.HWND, W.DWORD]
_setupapi.SetupDiEnumDeviceInterfaces.argtypes = [HANDLE, ctypes.c_void_p, ctypes.POINTER(GUID), W.DWORD,
                                                  ctypes.POINTER(SP_DEVICE_INTERFACE_DATA)]
_setupapi.SetupDiGetDeviceInterfaceDetailW.argtypes = [HANDLE, ctypes.POINTER(SP_DEVICE_INTERFACE_DATA),
                                                       ctypes.c_void_p, W.DWORD, ctypes.POINTER(W.DWORD),
                                                       ctypes.c_void_p]
_setupapi.SetupDiDestroyDeviceInfoList.argtypes = [HANDLE]
_k32.CreateFileW.restype = HANDLE
_k32.CreateFileW.argtypes = [W.LPCWSTR, W.DWORD, W.DWORD, ctypes.c_void_p, W.DWORD, W.DWORD, HANDLE]
_k32.CloseHandle.argtypes = [HANDLE]
_k32.ReadFile.argtypes = [HANDLE, ctypes.c_void_p, W.DWORD, ctypes.POINTER(W.DWORD), ctypes.POINTER(OVERLAPPED)]
_k32.WriteFile.argtypes = [HANDLE, ctypes.c_void_p, W.DWORD, ctypes.POINTER(W.DWORD), ctypes.c_void_p]
_k32.CreateEventW.restype = HANDLE
_k32.CreateEventW.argtypes = [ctypes.c_void_p, W.BOOL, W.BOOL, W.LPCWSTR]
_k32.WaitForSingleObject.argtypes = [HANDLE, W.DWORD]
_k32.GetOverlappedResult.argtypes = [HANDLE, ctypes.POINTER(OVERLAPPED), ctypes.POINTER(W.DWORD), W.BOOL]
_k32.CancelIo.argtypes = [HANDLE]
_hid.HidD_GetHidGuid.argtypes = [ctypes.POINTER(GUID)]
_hid.HidD_GetAttributes.argtypes = [HANDLE, ctypes.POINTER(HIDD_ATTRIBUTES)]
_hid.HidD_GetPreparsedData.argtypes = [HANDLE, ctypes.POINTER(ctypes.c_void_p)]
_hid.HidD_FreePreparsedData.argtypes = [ctypes.c_void_p]
_hid.HidP_GetCaps.argtypes = [ctypes.c_void_p, ctypes.POINTER(HIDP_CAPS)]
_hid.HidD_SetOutputReport.argtypes = [HANDLE, ctypes.c_void_p, W.ULONG]

GENERIC_RW = 0x80000000 | 0x40000000
SHARE_RW = 1 | 2
OPEN_EXISTING = 3
FLAG_OVERLAPPED = 0x40000000


def _open(path, access, flags=0):
    h = _k32.CreateFileW(path, access, SHARE_RW, None, OPEN_EXISTING, flags, None)
    if h is None or h == INVALID:
        raise OSError(ctypes.get_last_error(), 'cannot open the portal')
    return h


def find_portals():
    """[(device path, name)] of the real portals plugged in now."""
    guid = GUID()
    _hid.HidD_GetHidGuid(ctypes.byref(guid))
    info = _setupapi.SetupDiGetClassDevsW(ctypes.byref(guid), None, None, 0x12)  # PRESENT | DEVICEINTERFACE
    if info is None or info == INVALID:
        return []
    found = []
    try:
        i = 0
        while True:
            data = SP_DEVICE_INTERFACE_DATA(cbSize=ctypes.sizeof(SP_DEVICE_INTERFACE_DATA))
            if not _setupapi.SetupDiEnumDeviceInterfaces(info, None, ctypes.byref(guid), i, ctypes.byref(data)):
                break
            i += 1
            need = W.DWORD()
            _setupapi.SetupDiGetDeviceInterfaceDetailW(info, ctypes.byref(data), None, 0, ctypes.byref(need), None)
            buf = ctypes.create_string_buffer(need.value + 4)
            struct.pack_into('<I', buf, 0, 8 if ctypes.sizeof(ctypes.c_void_p) == 8 else 6)
            if not _setupapi.SetupDiGetDeviceInterfaceDetailW(info, ctypes.byref(data), buf, need.value + 4,
                                                              None, None):
                continue
            path = ctypes.wstring_at(ctypes.addressof(buf) + 4)
            try:
                h = _open(path, 0)          # attributes only: works even if another program has it open
            except OSError:
                continue
            try:
                a = HIDD_ATTRIBUTES(Size=ctypes.sizeof(HIDD_ATTRIBUTES))
                if _hid.HidD_GetAttributes(h, ctypes.byref(a)):
                    name = PORTAL_IDS.get((a.VendorID, a.ProductID))
                    if name:
                        found.append((path, name))
            finally:
                _k32.CloseHandle(h)
    finally:
        _setupapi.SetupDiDestroyDeviceInfoList(info)
    return found


def toy_name_id(toy, sub):
    """Same rule as Scripts.GlobalHelper.getSkylanderId."""
    if sub & 0x1000:
        if toy in (10, 15, 26, 100, 106, 110) and sub & 3 == 3:
            return 4000 + toy
        if toy == 18 and sub & 0xC00 == 0xC00:
            return 3018
    elif sub & 0x2000:
        if toy == 16 and sub & 0xC02 == 0xC02:
            return 28
        if toy == 26 and (sub & 0xC02 == 0xC02 or sub & 0x801 == 0x801):
            return 3019
    return toy


class RealPortal:
    """One opened portal. write() sends a report to it; replies arrive in .incoming (32 bytes each)."""

    def __init__(self, path, name, log=print):
        self.path, self.name, self.log = path, name, log
        self.rh = _open(path, GENERIC_RW, FLAG_OVERLAPPED)     # reads (can be stopped)
        try:
            self.wh = _open(path, GENERIC_RW)                  # writes
        except OSError:
            _k32.CloseHandle(self.rh)
            raise
        pre = ctypes.c_void_p()
        caps = HIDP_CAPS()
        if _hid.HidD_GetPreparsedData(self.rh, ctypes.byref(pre)):
            _hid.HidP_GetCaps(pre, ctypes.byref(caps))
            _hid.HidD_FreePreparsedData(pre)
        self.in_len = caps.InputReportByteLength or REPORT + 1
        self.out_len = caps.OutputReportByteLength or REPORT + 1
        self.incoming = queue.Queue()
        self.alive = True
        self.figures = {}        # slot -> (toy, variant) from the game's reads of block 1
        self.present = 0         # status bits from the last S report
        self.lock = threading.Lock()
        self.writes = 0
        self.thread = threading.Thread(target=self._reader, daemon=True)
        self.thread.start()
        log('real portal opened:', name, '(input %d, output %d bytes)' % (self.in_len, self.out_len))

    def _reader(self):
        ev = _k32.CreateEventW(None, True, False, None)
        buf = ctypes.create_string_buffer(self.in_len)
        try:
            while self.alive:
                ov = OVERLAPPED(hEvent=ev)
                n = W.DWORD()
                ok = _k32.ReadFile(self.rh, buf, self.in_len, ctypes.byref(n), ctypes.byref(ov))
                if not ok and ctypes.get_last_error() != 997:        # ERROR_IO_PENDING
                    raise OSError(ctypes.get_last_error(), 'read failed')
                while self.alive and _k32.WaitForSingleObject(ev, 200) == 0x102:   # WAIT_TIMEOUT
                    pass
                if not self.alive:
                    _k32.CancelIo(self.rh)
                    _k32.GetOverlappedResult(self.rh, ctypes.byref(ov), ctypes.byref(n), True)
                    break
                if not _k32.GetOverlappedResult(self.rh, ctypes.byref(ov), ctypes.byref(n), False):
                    raise OSError(ctypes.get_last_error(), 'read failed')
                rep = bytes(buf.raw[1:1 + REPORT]).ljust(REPORT, b'\0')    # drop the report ID byte
                self._watch(rep)
                self.incoming.put(rep)
        except OSError as e:
            if self.alive:
                self.log('real portal unplugged or stopped answering:', e)
        finally:
            self.alive = False
            _k32.CloseHandle(ev)

    def _watch(self, rep):
        """Keep track of the figures on it, for the window (read-only)."""
        with self.lock:
            if rep[0] == 0x53:                                   # S: 2 bits per slot
                self.present = struct.unpack_from('<I', rep, 1)[0]
                for slot in list(self.figures):
                    if not (self.present >> (2 * slot)) & 1:
                        del self.figures[slot]
            elif rep[0] == 0x51 and rep[1] & 0x10 and rep[2] == 1:   # Q reply for block 1
                d = rep[3:19]
                self.figures[rep[1] & 0x0F] = (d[0] | d[1] << 8, d[12] | d[13] << 8)

    def on_portal(self):
        with self.lock:
            return sorted(self.figures.items())

    def write(self, rep):
        if not self.alive:
            return False
        data = (b'\0' + bytes(rep[:REPORT])).ljust(self.out_len, b'\0')
        # Output report on the control pipe first: every portal takes it. A plain WriteFile can
        # wait forever on some portals (a SuperChargers portal does), so it is only the fallback,
        # and it may take at most half a second.
        if not _hid.HidD_SetOutputReport(self.wh, data, len(data)) and not self._write_timed(data):
            self.log('real portal: write failed', ctypes.get_last_error())
            self.alive = False
            return False
        if rep[0] == 0x57:
            self.writes += 1
        return True

    def _write_timed(self, data, ms=500):
        """WriteFile on the overlapped handle; gives up (and cancels) after ms."""
        ev = _k32.CreateEventW(None, True, False, None)
        try:
            ov = OVERLAPPED(hEvent=ev)
            n = W.DWORD()
            buf = ctypes.create_string_buffer(data, len(data))
            if _k32.WriteFile(self.rh, buf, len(data), ctypes.byref(n), ctypes.byref(ov)):
                return True
            if ctypes.get_last_error() != 997:                       # ERROR_IO_PENDING
                return False
            if _k32.WaitForSingleObject(ev, ms) != 0:
                _k32.CancelIoEx(self.rh, ctypes.byref(ov))
                _k32.GetOverlappedResult(self.rh, ctypes.byref(ov), ctypes.byref(n), True)
                return False
            return bool(_k32.GetOverlappedResult(self.rh, ctypes.byref(ov), ctypes.byref(n), False))
        finally:
            _k32.CloseHandle(ev)

    def close(self):
        if self.alive:
            self.write(b'A\x00'.ljust(REPORT, b'\0'))          # switch the portal (and its light) off
        self.alive = False
        self.thread.join(1.0)          # the reader cancels its own read within 0.2 s
        for h in (self.rh, self.wh):
            _k32.CloseHandle(h)


def open_first(log=print):
    for path, name in find_portals():
        try:
            return RealPortal(path, name, log)
        except OSError as e:
            log('could not open', name, e)
    return None


if __name__ == '__main__':
    print(find_portals() or 'no real portal plugged in')
