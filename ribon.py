"""Touchpad-ul laptopului ca ribbon de Kronos: poziția degetului, de la stânga la dreapta, spre motor.

Touchpad-urile „de precizie” dau poziția adevărată a degetului prin Raw Input (HID, pagina 0x0D, folosirea 0x05); mouse-ul o dă doar pe a săgeții.
Cât merge ribbon-ul, mișcările și clicurile mouse-ului se opresc, ca degetul să nu apese ceva pe ecran.
"""
import ctypes, threading, sys
from ctypes import wintypes as w

_U = lambda n: (getattr(ctypes.windll, n))


class RID(ctypes.Structure):
    _fields_ = [('pagina', w.USHORT), ('folosire', w.USHORT), ('flags', w.DWORD), ('hwnd', w.HWND)]


class LISTA(ctypes.Structure):
    _fields_ = [('h', w.HANDLE), ('tip', w.DWORD)]


class CAPS(ctypes.Structure):
    _fields_ = [('Usage', w.USHORT), ('UsagePage', w.USHORT), ('intrare', w.USHORT), ('iesire', w.USHORT), ('feature', w.USHORT), ('rez', w.USHORT * 17), ('noduri', w.USHORT),
                ('butoane', w.USHORT), ('valori', w.USHORT), ('rest', w.USHORT * 7)]


class VAL(ctypes.Structure):
    _fields_ = [('UsagePage', w.USHORT), ('ReportID', ctypes.c_ubyte), ('IsAlias', ctypes.c_ubyte), ('BitField', w.USHORT), ('LinkCollection', w.USHORT), ('LinkUsage', w.USHORT), ('LinkUsagePage', w.USHORT),
                ('IsRange', ctypes.c_ubyte), ('IsStringRange', ctypes.c_ubyte), ('IsDesignatorRange', ctypes.c_ubyte), ('IsAbsolute', ctypes.c_ubyte), ('HasNull', ctypes.c_ubyte), ('Reserved', ctypes.c_ubyte),
                ('BitSize', w.USHORT), ('ReportCount', w.USHORT), ('Reserved2', w.USHORT * 5), ('UnitsExp', w.ULONG), ('Units', w.ULONG), ('LogicalMin', w.LONG), ('LogicalMax', w.LONG),
                ('PhysicalMin', w.LONG), ('PhysicalMax', w.LONG), ('Usage', w.USHORT), ('UsageMax', w.USHORT), ('rest', w.USHORT * 6)]


def pozitie(x, jos, sus, cm_total, cm):
    """Poziția citită -> -1 … 1. cm = cât din touchpad e ribbon, în jurul mijlocului; 0 = tot."""
    v = 2 * (x - jos) / max(1, sus - jos) - 1
    if cm and cm_total:
        v *= cm_total / min(cm, cm_total)
    return max(-1., min(1., v))


def centimetri(val):
    """Lățimea touchpad-ului în centimetri, dacă o spune el; altfel 0."""
    e = val.UnitsExp & 15
    e = e - 16 if e > 7 else e
    n = (val.PhysicalMax - val.PhysicalMin) * 10. ** e * {0x11: 1, 0x13: 2.54}.get(val.Units & 0xFF, 0)
    return n if 4 <= n <= 30 else 0


class Ribon:
    """la_pozitie(v): -1 … 1 cât ții degetul; 0 când îl ridici."""

    def __init__(s, la_pozitie, cm=0, activ=lambda: True):
        s.la, s.cm, s.activ = la_pozitie, cm, activ
        s.latime, s.gasit, s.hwnd = 0, False, None
        s.disp, s.jos = {}, False
        s.contact = None
        s.gata = threading.Event()
        s.fir = threading.Thread(target=s._ruleaza, daemon=True)
        s.fir.start()
        s.gata.wait(2)

    def inchide(s):
        if s.hwnd:
            ctypes.windll.user32.PostMessageW(w.HWND(s.hwnd), 0x10, 0, 0)
            s.fir.join(1)
        s.la(0)

    def _touchpaduri(s):
        u = ctypes.windll.user32
        n = w.UINT(0)
        u.GetRawInputDeviceList(None, ctypes.byref(n), ctypes.sizeof(LISTA))
        L = (LISTA * max(1, n.value))()
        k = u.GetRawInputDeviceList(L, ctypes.byref(n), ctypes.sizeof(LISTA))
        for x in L[:max(0, k)]:
            if x.tip == 2:
                d = s._dispozitiv(x.h)
                if d:
                    s.gasit = True
                    s.latime = s.latime or centimetri(d['x'][0])

    def _dispozitiv(s, h):
        """Datele de citire ale unui dispozitiv, sau None dacă nu e touchpad."""
        if h in s.disp:
            return s.disp[h]
        s.disp[h] = None
        u, hid = ctypes.windll.user32, ctypes.windll.hid
        n = w.UINT(0)
        u.GetRawInputDeviceInfoW(w.HANDLE(h), 0x20000005, None, ctypes.byref(n))
        if not n.value:
            return None
        pre = ctypes.create_string_buffer(n.value)
        u.GetRawInputDeviceInfoW(w.HANDLE(h), 0x20000005, pre, ctypes.byref(n))
        c = CAPS()
        if hid.HidP_GetCaps(pre, ctypes.byref(c)) != 0x110000 or (c.UsagePage, c.Usage) != (0x0D, 0x05):
            return None
        m = w.USHORT(c.valori)
        V = (VAL * max(1, c.valori))()
        hid.HidP_GetValueCaps(0, V, ctypes.byref(m), pre)
        X = [v for v in V[:m.value] if v.UsagePage == 1 and v.Usage == 0x30 and not v.IsRange]
        if X:
            s.disp[h] = dict(pre=pre, x=X)
        return s.disp[h]

    def _raport(s, d, buf, n):
        """Primul deget care atinge: poziția lui, sau None."""
        hid = ctypes.windll.hid
        gasite, citit = {}, False
        for v in d['x']:
            k = w.ULONG(16)
            F = (w.USHORT * 16)()
            if hid.HidP_GetUsages(0, w.USHORT(0x0D), v.LinkCollection, F, ctypes.byref(k), d['pre'], buf, n) != 0x110000:
                continue
            q, e = w.ULONG(0), w.ULONG(0)
            hid.HidP_GetUsageValue(0, w.USHORT(0x0D), v.LinkCollection, w.USHORT(0x51), ctypes.byref(e), d['pre'], buf, n)
            if hid.HidP_GetUsageValue(0, w.USHORT(1), v.LinkCollection, w.USHORT(0x30), ctypes.byref(q), d['pre'], buf, n) != 0x110000:
                continue
            citit = True
            if 0x42 in F[:k.value]:
                gasite[e.value] = q.value, v
        if not citit:
            return
        if not gasite:
            s.contact = None
            if s.jos:
                s.jos = False
                s.la(0)
            return
        if s.contact not in gasite:
            s.contact = next(iter(gasite))
        x, v = gasite[s.contact]
        s.jos = True
        s.la(pozitie(x, v.LogicalMin, v.LogicalMax, centimetri(v), s.cm))

    def _intrare(s, lp):
        u = ctypes.windll.user32
        ant = 24 if ctypes.sizeof(ctypes.c_void_p) == 8 else 16
        n = w.UINT(0)
        u.GetRawInputData(w.HANDLE(lp), 0x10000003, None, ctypes.byref(n), ant)
        b = ctypes.create_string_buffer(n.value)
        if u.GetRawInputData(w.HANDLE(lp), 0x10000003, b, ctypes.byref(n), ant) != n.value or n.value < ant + 8:
            return
        if int.from_bytes(b.raw[:4], 'little') != 2:
            return
        d = s._dispozitiv(int.from_bytes(b.raw[8:8 + ctypes.sizeof(ctypes.c_void_p)], 'little'))
        if not d:
            return
        marime, cate = int.from_bytes(b.raw[ant:ant + 4], 'little'), int.from_bytes(b.raw[ant + 4:ant + 8], 'little')
        for k in range(cate):
            r = ctypes.create_string_buffer(b.raw[ant + 8 + k * marime:ant + 8 + (k + 1) * marime], marime)
            if s.activ():
                s._raport(d, r, marime)
            elif s.jos:
                s.jos, s.contact = False, None
                s.la(0)

    def _ruleaza(s):
        u, k32 = ctypes.windll.user32, ctypes.windll.kernel32
        LR = ctypes.c_ssize_t
        FER = ctypes.WINFUNCTYPE(LR, w.HWND, w.UINT, w.WPARAM, w.LPARAM)
        CARLIG = ctypes.WINFUNCTYPE(LR, ctypes.c_int, w.WPARAM, w.LPARAM)
        u.DefWindowProcW.restype, u.DefWindowProcW.argtypes = LR, [w.HWND, w.UINT, w.WPARAM, w.LPARAM]
        u.CreateWindowExW.restype = w.HWND
        u.CreateWindowExW.argtypes = [w.DWORD, w.LPCWSTR, w.LPCWSTR, w.DWORD] + [ctypes.c_int] * 4 + [w.HWND, w.HMENU, w.HINSTANCE, w.LPVOID]
        u.SetWindowsHookExW.restype, u.SetWindowsHookExW.argtypes = w.HHOOK, [ctypes.c_int, CARLIG, w.HINSTANCE, w.DWORD]
        u.CallNextHookEx.restype, u.CallNextHookEx.argtypes = LR, [w.HHOOK, ctypes.c_int, w.WPARAM, w.LPARAM]
        u.UnhookWindowsHookEx.argtypes = [w.HHOOK]
        k32.GetModuleHandleW.restype, k32.GetModuleHandleW.argtypes = w.HMODULE, [w.LPCWSTR]

        class CLASA(ctypes.Structure):
            _fields_ = [('style', w.UINT), ('proc', FER), ('a', ctypes.c_int), ('b', ctypes.c_int), ('inst', w.HINSTANCE), ('ic', w.HICON), ('cur', w.HANDLE), ('br', w.HBRUSH), ('meniu', w.LPCWSTR), ('nume', w.LPCWSTR)]

        def proc(h, m, wp, lp):
            try:
                if m == 0xFF:
                    s._intrare(lp)
                elif m == 0x10:
                    u.DestroyWindow(w.HWND(h))
                    return 0
                elif m == 2:
                    u.PostQuitMessage(0)
                    return 0
            except Exception:
                pass
            return u.DefWindowProcW(h, m, wp, lp)
        carlig = [None]

        def soarece(c, wp, lp):
            if c >= 0 and s.activ():
                return 1
            return u.CallNextHookEx(carlig[0], c, wp, lp)
        s._tine = P = FER(proc), CARLIG(soarece)
        nume = 'SSMRibon%x' % id(s)
        inst = k32.GetModuleHandleW(None)
        c = CLASA(0, P[0], 0, 0, inst, None, None, None, None, nume)
        try:
            u.RegisterClassW(ctypes.byref(c))
            s.hwnd = u.CreateWindowExW(0, nume, nume, 0, 0, 0, 0, 0, w.HWND(-3), None, inst, None)
            s._touchpaduri()
            r = RID(0x0D, 0x05, 0x100, s.hwnd)
            if s.gasit and s.hwnd and u.RegisterRawInputDevices(ctypes.byref(r), 1, ctypes.sizeof(RID)):
                carlig[0] = u.SetWindowsHookExW(14, P[1], inst, 0)
            else:
                s.gasit = False
        finally:
            s.gata.set()
        if not s.gasit:
            return
        m = w.MSG()
        while u.GetMessageW(ctypes.byref(m), None, 0, 0) > 0:
            u.DispatchMessageW(ctypes.byref(m))
        if carlig[0]:
            u.UnhookWindowsHookEx(carlig[0])
        r = RID(0x0D, 0x05, 1, None)
        u.RegisterRawInputDevices(ctypes.byref(r), 1, ctypes.sizeof(RID))
        u.UnregisterClassW(nume, w.HINSTANCE(inst))


def porneste(la_pozitie, cm, activ):
    """Un Ribon pornit, sau eroare spusă pe înțeles."""
    if sys.platform != 'win32':
        raise ValueError('Ribbon-ul merge doar pe Windows.')
    r = Ribon(la_pozitie, cm, activ)
    if not r.gasit:
        r.inchide()
        raise ValueError('Laptopul nu are un touchpad care să-mi spună unde e degetul.')
    return r
