"""Fereastra Kronos Accessible Screen: ecranul Kronos-ului pe laptop, ca text pentru NVDA. O deschide Ctrl+R din Synth Set Manager."""
import base64, ctypes, json, os, queue, sys, threading, time
import wx
import comun
from comun import noteaza_eroarea
from . import legatura
from .ajutor import Ajutor
from .ecran import Ecran, fereastra

TITLU = 'Kronos Accessible Screen'
DATE = os.path.join(os.environ.get('APPDATA', os.path.expanduser('~')), 'KronosAccessibleScreen')
SETARI_F = os.path.join(DATE, 'setari.json')
WIN = sys.platform == 'win32'

MODURI = [('SETLIST', 'Set List', 'F1'), ('COMBI', 'Combi', 'F2'), ('PROGRAM', 'Program', 'F3'), ('SEQUENCER', 'Sequencer', 'F4'),
          ('SAMPLING', 'Sampling', 'F5'), ('GLOBAL', 'Global', 'F6'), ('DISK', 'Disk', 'F7')]
# toate butoanele de pe panou, după manualul Korg; cele fără loc aici sunt pe taste: modurile F1–F7, cifrele, plus, minus, punct
BANCI = [(x + y, x + '-' + y) for x in 'IU' for y in 'ABCDEFG'] + [('U' + y + y, 'U-' + y + y) for y in 'ABCDEFG']
PANOU = [('EXIT', 'Exit, tasta Escape'), ('ENTER', 'Enter, tasta Control Enter'), ('HELP', 'Help'), ('COMPARE', 'Compare'),
         ('START', 'Start, Stop'), ('REC', 'Rec, Write'), ('PAUSE', 'Pause'), ('REW', 'Rewind, înapoi'), ('FF', 'Fast Forward, înainte'), ('LOCATE', 'Locate'),
         ('TAP', 'Tap Tempo'), ('KARMA', 'KARMA On, Off'), ('LATCH', 'KARMA Latch'), ('KMODUL', 'KARMA Module Control'), ('DRUM', 'Drum Track On, Off'),
         ('SW1', 'SW1'), ('SW2', 'SW2'), ('SREC', 'Sampling Rec'), ('SSTART', 'Sampling Start, Stop'), ('RESET', 'Reset Controls'),
         ('MINUS', 'Linia dintre cifre')]
CONTROL = [('TIMBRE', 'Timbre, Track'), ('AUDIO', 'Audio'), ('EXT', 'External'), ('RTKNOBS', 'RT Knobs, KARMA'), ('TONE', 'Tone Adjust, EQ'),
           ('MIXKNOBS', 'Mixer Knobs'), ('SOLO', 'Solo')] + [('PLAY%d' % n, 'Play, Mute %d' % n) for n in range(1, 9)] + [('SELECT%d' % n, 'Select %d' % n) for n in range(1, 9)]
NUME = {k: n.split(', tasta')[0] for k, n in PANOU + CONTROL}
# pot să nu schimbe nimic pe ecran, deci spun că s-au apăsat
FARA_ECRAN = {k for k, _ in PANOU[4:-1] + CONTROL}


def _dpapi(d, inapoi):
    """Parola se păstrează criptată de Windows: numai utilizatorul acesta o poate citi."""
    class B(ctypes.Structure):
        _fields_ = [('n', ctypes.c_uint32), ('p', ctypes.POINTER(ctypes.c_char))]
    b = ctypes.create_string_buffer(d, len(d))
    i, o = B(len(d), ctypes.cast(b, ctypes.POINTER(ctypes.c_char))), B()
    f = ctypes.windll.crypt32.CryptUnprotectData if inapoi else ctypes.windll.crypt32.CryptProtectData
    if not f(ctypes.byref(i), None, None, None, None, 1, ctypes.byref(o)):
        raise OSError('parola')
    try:
        return ctypes.string_at(o.p, o.n)
    finally:
        ctypes.windll.kernel32.LocalFree(ctypes.cast(o.p, ctypes.c_void_p))


class Setari(dict):
    def __init__(s):
        super().__init__(adresa='', nume='', parola='')
        s.parola = ''                       # în clar numai în memorie
        try:
            s.update(json.load(open(SETARI_F, encoding='utf-8')))
            if s['parola'] and WIN:
                s.parola = _dpapi(base64.b64decode(s['parola']), True).decode()
        except Exception:
            pass

    def scrie(s):
        s['parola'] = base64.b64encode(_dpapi(s.parola.encode(), False)).decode() if s.parola and WIN else ''
        os.makedirs(DATE, exist_ok=True)
        with open(SETARI_F, 'w', encoding='utf-8') as f:
            json.dump(s, f, ensure_ascii=False, indent=1)


def vorbeste(t, taie=True):
    if taie:
        comun.taci_nvda()
    comun.vorbeste(t)


def ce_s_a_schimbat(a, b):
    """Lucrurile al căror text s-a schimbat pe același loc, cele alese întâi."""
    V = {}
    for t in a.toate():
        V.setdefault(t.y0 // 6, []).append(t)
    L = []
    for t in b.toate():
        c = [u for d in (-1, 0, 1) for u in V.get(t.y0 // 6 + d, []) if u.x0 <= t.x1 and t.x0 <= u.x1 and abs(u.y0 - t.y0) <= 5]
        if not any(u.spus() == t.spus() for u in c):
            L.append(t)
    L.sort(key=lambda t: (not t.ales, not c_valoare(t)))
    return L


def c_valoare(t):
    return t.fel in ('camp', 'bifa', 'buton')


class Poza(wx.Window):
    """Ecranul Kronos-ului ca imagine, pentru cineva care vede. Nu ia focusul."""

    def __init__(s, parinte):
        super().__init__(parinte)
        s.SetBackgroundStyle(wx.BG_STYLE_PAINT)
        s.im = None
        s.Bind(wx.EVT_PAINT, s.deseneaza)
        s.Bind(wx.EVT_SIZE, lambda e: (s.Refresh(), e.Skip()))

    def AcceptsFocus(s):
        return False

    def AcceptsFocusFromKeyboard(s):
        return False

    def pune(s, rgb):
        s.im = wx.Image(rgb.shape[1], rgb.shape[0], rgb.tobytes()) if rgb is not None else None
        s.Refresh()

    def deseneaza(s, _):
        dc = wx.AutoBufferedPaintDC(s)
        dc.SetBackground(wx.Brush(wx.BLACK))
        dc.Clear()
        w, h = s.GetClientSize()
        if s.im and w > 8 and h > 6:
            z = min(w / s.im.GetWidth(), h / s.im.GetHeight())
            a, b = max(1, int(s.im.GetWidth() * z)), max(1, int(s.im.GetHeight() * z))
            dc.DrawBitmap(wx.Bitmap(s.im.Scale(a, b, wx.IMAGE_QUALITY_HIGH)), (w - a) // 2, (h - b) // 2)


class PaginaEcran(wx.Panel):
    def __init__(s, nb, cadru):
        super().__init__(nb)
        s.cadru = cadru
        b = wx.BoxSizer(wx.VERTICAL)
        b.Add(wx.StaticText(s, label='Ecranul Kronos:'), 0, wx.ALL, 4)
        s.l = wx.ListBox(s, style=wx.LB_SINGLE | wx.LB_HSCROLL)
        s.l.SetName('Ecranul Kronos')
        o = wx.BoxSizer(wx.HORIZONTAL)
        o.Add(s.l, 1, wx.EXPAND | wx.ALL, 4)
        s.poza = Poza(s)
        o.Add(s.poza, 1, wx.EXPAND | wx.ALL, 4)
        b.Add(o, 1, wx.EXPAND)
        s.SetSizer(b)
        s.R, s.col, s.e = [], 0, None
        s.l.Bind(wx.EVT_CHAR_HOOK, s.tasta)
        s.l.Bind(wx.EVT_CHAR, cadru.car_orga)
        s.l.Bind(wx.EVT_LISTBOX, lambda e: setattr(s, 'col', 0))
        s.l.Append('Nelegat. Apasă Control L ca să te legi de Kronos.')

    def arata(s, e, sus=False):
        s.e = e
        cap = [(e.titlu + (', ' + e.pagina if e.pagina else ''), [])] if e.titlu else []
        R = cap + [(t, r) for t, r in zip(e.linii(), e.randuri)]
        n = s.l.GetSelection()
        vechi = s.R[n][1][s.col].spus() if 0 <= n < len(s.R) and s.col < len(s.R[n][1]) else None
        s.R = R
        for i, (t, _) in enumerate(R):
            if i >= s.l.GetCount():
                s.l.Append(t)
            elif s.l.GetString(i) != t:
                s.l.SetString(i, t)
        while s.l.GetCount() > max(1, len(R)):
            s.l.Delete(s.l.GetCount() - 1)
        if not R:
            s.l.SetString(0, 'Nu văd niciun scris pe ecran.')
        n = 0 if sus or n < 0 else min(n, max(0, len(R) - 1))
        if s.l.GetSelection() != n:
            s.l.SetSelection(n)
        r = R[n][1] if R else []
        if sus or s.col >= len(r) or vechi is None:
            s.col = min(s.col, max(0, len(r) - 1)) if not sus else 0

    def lucru(s):
        n = s.l.GetSelection()
        r = s.R[n][1] if 0 <= n < len(s.R) else []
        return r[min(s.col, len(r) - 1)] if r else None

    def spune_lucru(s):
        t = s.lucru()
        if not t:
            return
        n = s.l.GetSelection()
        c = s.e.coloana(s.e.randuri.index(s.R[n][1]), t)
        s.cadru.spune(t.spus() + (', coloana %d' % c if c and t.nume != str(c) else ''))

    def tasta(s, e):
        k, c = e.GetKeyCode(), s.cadru
        if c.tasta_orga(e):
            return
        if e.GetModifiers() not in (0, wx.MOD_SHIFT):
            e.Skip()
        elif k in (wx.WXK_LEFT, wx.WXK_RIGHT):
            n = s.l.GetSelection()
            r = s.R[n][1] if 0 <= n < len(s.R) else []
            if r:
                s.col = max(0, min(len(r) - 1, s.col + (1 if k == wx.WXK_RIGHT else -1)))
                s.spune_lucru()
        elif k in (wx.WXK_RETURN, wx.WXK_NUMPAD_ENTER, wx.WXK_SPACE):
            t = s.lucru()
            if t:
                c.atinge(t.ax, t.ay)
        else:
            e.Skip()


class Cadru(wx.Frame):
    def __init__(s, inapoi):
        """inapoi() se cheamă la Ctrl+R sau la închidere: se vede iar Synth Set Manager."""
        super().__init__(None, title=TITLU, size=(1200, 700))
        s.inapoi = inapoi
        s.setari = Setari()
        s.k = None                              # legătura
        s.vad, s.img, s.fer, s.fundal = None, None, None, None
        s.nr, s.lucreaza, s.actiune, s.asteapta = 0, False, 0.0, False
        s.inchidere, s.leg, s.incercat, s.vreau = False, False, 0.0, False
        s.coada = queue.Queue()
        s.CreateStatusBar()
        s.nb = wx.Notebook(s)
        s.p = PaginaEcran(s.nb, s)
        s.nb.AddPage(s.p, 'Ecran')
        s.nb.AddPage(s._butoane(), 'Butoane')
        s.ajutor = Ajutor(s.nb, s)
        s.nb.AddPage(s.ajutor, 'Ajutor')
        s.nb.AddPage(s._setari(), 'Setări')
        s._meniu()
        s.Bind(wx.EVT_CLOSE, s.inchide)
        s.ceas = wx.Timer(s)
        s.Bind(wx.EVT_TIMER, s.tic, s.ceas)
        threading.Thread(target=s._muncitor, daemon=True).start()

    def intra(s):
        """Ctrl+R în Synth Set Manager."""
        s.ceas.Start(80)
        s.asteapta = False
        s.Show()
        s.Raise()
        if s.setari['nume']:
            s.fila(0)
        else:
            s.fila(3)
        wx.CallLater(350, s._salut)         # după ce NVDA citește fereastra, altfel o acoperă

    def _salut(s):
        if s.inchidere or not s.IsShown():
            return
        t = TITLU + ' enabled. '
        if not s.setari['nume']:
            s.spune(t + 'Scrie numele și parola de rețea din Kronos, apoi apasă Leagă.', False)
        elif s.k:
            s.spune(t + s.pagina(), False)
        elif s.leg or s.vreau:
            s.spune(t + 'Caut Kronos-ul', False)
        else:
            s.spune(t + 'Caut Kronos-ul', False)
            s.leaga(True, True)

    def iese(s):
        """Înapoi la Synth Set Manager. Legătura rămâne, ca la următorul Ctrl+R să fie gata."""
        s.ceas.Stop()
        s.Hide()
        s.inapoi()

    def opreste(s):
        """Se închide Synth Set Manager."""
        s.inchidere = True
        s.ceas.Stop()
        s.dezleaga()
        s.Destroy()

    # ------------------------------------------------------------------ fereastra

    def _butoane(s):
        p = wx.Panel(s.nb)
        b = wx.BoxSizer(wx.VERTICAL)

        def pune(c, L, et, cat):
            """Enter apasă butonul ales; cifrele, plus, minus, Escape și Control Enter merg ca în fila Ecran."""
            deschis = [False]

            def tasta(e):
                if deschis[0]:
                    e.Skip()
                elif s.tasta_orga(e):
                    pass
                elif e.GetKeyCode() in (wx.WXK_RETURN, wx.WXK_SPACE, wx.WXK_NUMPAD_ENTER) and not e.HasAnyModifiers() and c.GetSelection() >= 0:
                    s.apasa(L[c.GetSelection()][0])
                else:
                    e.Skip()
            c.SetName(et)
            c.SetSelection(0)
            c.Bind(wx.EVT_CHAR_HOOK, tasta)
            c.Bind(wx.EVT_CHAR, s.car_orga)
            if isinstance(c, wx.ComboBox):
                c.Bind(wx.EVT_COMBOBOX_DROPDOWN, lambda e: (deschis.__setitem__(0, True), e.Skip()))
                c.Bind(wx.EVT_COMBOBOX_CLOSEUP, lambda e: (deschis.__setitem__(0, False), e.Skip()))
            b.Add(c, cat, wx.EXPAND | wx.ALL, 4)
            return c

        def combo(et, L):
            b.Add(wx.StaticText(p, label=et + ':'), 0, wx.LEFT | wx.TOP, 4)
            return pune(wx.ComboBox(p, choices=[n for _, n in L], style=wx.CB_READONLY), L, et, 0)
        s.c_banci = combo('Bănci', BANCI)
        b.Add(wx.StaticText(p, label='Butoane:'), 0, wx.LEFT | wx.TOP, 4)
        s.l_but = pune(wx.ListBox(p, choices=[n for _, n in PANOU]), PANOU, 'Butoane', 1)
        s.c_control = combo('Butoanele de la potențiometre', CONTROL)
        p.SetSizer(b)
        return p

    def tasta_orga(s, e):
        """Tastele care apasă direct un buton de pe orgă, în Ecran și în Butoane. True dacă a fost una."""
        k, m = e.GetKeyCode(), e.GetModifiers()
        if k in (wx.WXK_RETURN, wx.WXK_NUMPAD_ENTER) and m == wx.MOD_CONTROL:
            s.apasa('ENTER')
        elif m:
            return False
        elif k == wx.WXK_ESCAPE:
            s.apasa('EXIT')
        elif k in (wx.WXK_NUMPAD_ADD, wx.WXK_NUMPAD_SUBTRACT):
            s.apasa('INC' if k == wx.WXK_NUMPAD_ADD else 'DEC')
        elif k == wx.WXK_NUMPAD_DECIMAL:
            s.apasa('PUNCT')
        elif wx.WXK_NUMPAD0 <= k <= wx.WXK_NUMPAD9:
            s.apasa(str(k - wx.WXK_NUMPAD0))
        else:
            return False
        return True

    def car_orga(s, e):
        k = e.GetUnicodeKey()
        t = chr(k) if k else ''
        if t and t in '0123456789':
            s.apasa(t)
        elif t in ('+', '=', '-'):
            s.apasa('DEC' if t == '-' else 'INC')
        elif t in ('.', ','):
            s.apasa('PUNCT')
        else:
            e.Skip()

    def _setari(s):
        p = wx.Panel(s.nb)
        b = wx.BoxSizer(wx.VERTICAL)

        def camp(et, val, stil=0):
            b.Add(wx.StaticText(p, label=et), 0, wx.LEFT | wx.TOP, 6)
            c = wx.TextCtrl(p, value=val, style=stil)
            c.SetName(et)
            b.Add(c, 0, wx.EXPAND | wx.ALL, 6)
            return c
        s.c_nume = camp('Numele de rețea din Kronos:', s.setari['nume'])
        s.c_parola = camp('Parola de rețea din Kronos:', s.setari.parola, wx.TE_PASSWORD)
        s.c_adresa = camp('Adresa Kronos-ului, gol înseamnă că o caut eu:', s.setari['adresa'])
        s.b_leaga = wx.Button(p, label='Leagă')
        s.b_leaga.Bind(wx.EVT_BUTTON, lambda e: s.salveaza_si_leaga())
        b.Add(s.b_leaga, 0, wx.ALL, 6)
        p.SetSizer(b)
        return p

    def _meniu(s):
        mb = wx.MenuBar()
        k = wx.Menu()

        def pune(m, et, f):
            i = m.Append(wx.ID_ANY, et)
            s.Bind(wx.EVT_MENU, lambda e: f(), i)
        pune(k, 'Înapoi la Synth Set Manager\tCtrl+R', s.iese)
        pune(k, 'Leagă sau dezleagă\tCtrl+L', s.comuta)
        pune(k, 'Meniul paginii\tCtrl+M', lambda: s.atinge(752, 12))
        pune(k, 'Alege o filă…\tCtrl+P', s.alege_fila)
        pune(k, 'Caută pe ecran…\tCtrl+F', s.cauta)
        pune(k, 'Spune pagina\tCtrl+T', s.spune_pagina)
        pune(k, 'Spune ce e ales\tCtrl+A', s.spune_ales)
        pune(k, 'Doar fereastra mică sau tot ecranul\tF9', s.comuta_fereastra)
        pune(k, 'Închide ecranul\tAlt+F4', s.iese)
        mb.Append(k, 'Kronos')
        m = wx.Menu()
        for c, n, t in MODURI:
            pune(m, '%s\t%s' % (n, t), lambda c=c: s.apasa(c))
        mb.Append(m, 'Mod')
        f = wx.Menu()
        for i, n in enumerate(('Ecran', 'Butoane', 'Ajutor', 'Setări')):
            pune(f, '%s\tCtrl+%d' % (n, i + 1), lambda i=i: s.fila(i))
        mb.Append(f, 'File')
        s.SetMenuBar(mb)

    def fila(s, i):
        s.nb.SetSelection(i)
        (s.p.l, s.c_banci, s.ajutor.l, s.c_nume)[i].SetFocus()

    def scrie(s, t):
        s.SetStatusText(t)

    def spune(s, t, taie=True):
        s.SetStatusText(t)
        vorbeste(t, taie)

    # ------------------------------------------------------------------ legătura

    def salveaza_si_leaga(s):
        s.setari.update(nume=s.c_nume.GetValue().strip(), adresa=s.c_adresa.GetValue().strip())
        s.setari.parola = s.c_parola.GetValue()
        try:
            s.setari.scrie()
        except OSError:
            noteaza_eroarea()
        s.dezleaga()
        s.leaga()
        s.fila(0)

    def comuta(s):
        if s.k or s.leg or s.vreau:
            s.dezleaga()
            s.spune('Dezlegat')
        else:
            s.leaga()

    def dezleaga(s):
        s.vreau = False
        if s.k:
            s.k.inchide()
        s.k = s.vad = s.img = s.fer = s.fundal = None
        s.p.poza.pune(None)

    def leaga(s, tacut=False, prima=False):
        """tacut: nu spune că n-a mers (reîncercările). prima: doar nu mai spune că îl caută."""
        if s.leg:
            return
        s.leg, s.vreau, s.incercat = True, True, time.time()
        a, n, p = s.setari['adresa'], s.setari['nume'], s.setari.parola
        if not tacut:
            s.spune('Caut Kronos-ul')

        def run():
            k = er = None
            try:
                g = (a, 7373, 7374) if a else legatura.cauta()
                if not g:
                    raise OSError('Nu găsesc Kronos-ul. Verifică să fie pornit și cablul de rețea pus.')
                k = legatura.Kronos(*g, n, p)
            except (OSError, ValueError) as e:
                er = str(e) if e.__class__ in (OSError, ValueError) and e.args and isinstance(e.args[0], str) else 'Nu mă pot lega de Kronos. Verifică să fie pornit și cablul de rețea pus.'
            except Exception:
                noteaza_eroarea()
                er = 'Nu mă pot lega de Kronos.'
            wx.CallAfter(gata, k, er)

        def gata(k, er):
            s.leg = False
            if s.inchidere or not s.vreau:
                k and k.inchide()
                return
            if er:
                if 'parola' in er or 'numele' in er:        # date greșite: nu are rost să mai încerc
                    s.vreau = False
                    s.spune(er)
                elif not tacut:                             # poate Kronos-ul nu e pornit încă: încerc mai departe, în tăcere
                    s.incercat = time.time()
                    s.spune(er + ' Încerc mai departe.')
                return
            s.k, s.nr, s.vad, s.img, s.actiune, s.asteapta = k, 0, None, None, 0.0, False
            s.IsShown() and s.spune('Legat de Kronos')
        if prima:
            tacut = False
        threading.Thread(target=run, daemon=True).start()

    # ------------------------------------------------------------------ comenzi

    def _muncitor(s):
        while True:
            k, f = s.coada.get()
            try:
                f(k)
            except Exception as e:
                if not isinstance(e, OSError):
                    noteaza_eroarea()
                wx.CallAfter(s.esuat, str(e))

    def esuat(s, t):
        s.asteapta = False
        s.spune(t)

    fara_ecran = False      # butonul apăsat poate să nu schimbe nimic pe ecran

    def comanda(s, f, fara_ecran=False):
        if not s.k:
            s.spune('Nu sunt legat de Kronos')
            return
        s.actiune, s.asteapta, s.fara_ecran = time.time(), True, fara_ecran
        s.coada.put((s.k, f))

    def atinge(s, x, y):
        s.comanda(lambda k: k.atinge(x, y))

    def apasa(s, nume):
        if s.k and nume in FARA_ECRAN and nume != 'TAP':        # la Tap Tempo vorba ar încurca ritmul
            s.spune(NUME[nume] + ', apăsat')
        s.comanda(lambda k: k.buton(nume), nume in FARA_ECRAN)

    # ------------------------------------------------------------------ ecranul

    def tic(s, _):
        if not s.k:
            if s.vreau and not s.leg and s.incercat and time.time() - s.incercat > 5:
                s.leaga(True)
            return
        if s.k.er:
            s.spune(s.k.er + ' Încerc din nou.')
            s.k.inchide()
            s.k, s.incercat, s.asteapta = None, time.time(), False
            return
        t = time.time()
        if s.k.nr != s.nr and not s.lucreaza and (t - s.k.ultima > .15 or t - getattr(s, 'facut', 0) > .8):
            s.lucreaza = True
            s.nr, img = s.k.ecran()
            threading.Thread(target=s._citeste, args=(s.k, img, s.img, s.fer, s.fundal, t - s.actiune < 4 and s.asteapta), daemon=True).start()
        elif s.asteapta and s.k.nr == s.nr and not s.lucreaza and t - s.actiune > 2.5 and s.coada.empty():
            s.asteapta = False
            if not s.fara_ecran:
                s.spune('Nu s-a schimbat nimic pe ecran')

    def _citeste(s, k, img, vechi, fer, fundal, dupa):
        try:
            inchisa = False
            if fer:                     # fereastra mică s-a închis când sub ea se vede iar pagina
                x0, y0, x1, y1 = fer
                if (img[y0:y1 + 1, x0:x1 + 1] == fundal[y0:y1 + 1, x0:x1 + 1]).mean() > .9 or (img[:24, :300] != fundal[:24, :300]).any():
                    fer, inchisa = None, True
            if not fer and vechi is not None and dupa:
                fer = fereastra(vechi, img)
                fundal = vechi
            e = Ecran(img, k.paleta, fer)
            if fer and len(e.randuri) < 2:
                fer = None
                e = Ecran(img, k.paleta)
            wx.CallAfter(s._gata, k, img, e, fer, fundal, inchisa)
        except Exception:
            noteaza_eroarea()
            s.lucreaza = False

    def _gata(s, k, img, e, fer, fundal, inchisa):
        s.lucreaza, s.facut = False, time.time()
        if k is not s.k:
            return
        a, s.vad, s.img = s.vad, e, img
        deschisa = fer and not s.fer
        s.fer, s.fundal = fer, fundal
        s.p.poza.pune(k.paleta[img])
        s.p.arata(e, sus=a is None or bool(deschisa) or inchisa or a.titlu != e.titlu and not fer)
        dupa = s.asteapta and time.time() - s.actiune < 5
        if a is None:
            if not e.titlu and len(e.toate()) < 5:
                s.spune('Sunt legat, dar nu pot citi scrisul. Pe Kronos, în Global, Basic, pune Text Anti-aliasing pe Off.', False)
            else:
                s.spune(s.pagina(), False)
        elif deschisa:
            s.spune('Fereastră. ' + '. '.join(e.linii()[:3]))
        elif not dupa:
            return
        elif inchisa:
            s.spune('Fereastra s-a închis. ' + s.pagina())
        elif (a.titlu, a.pagina) != (e.titlu, e.pagina) and not fer:
            s.spune(s.pagina())
        else:
            L = ce_s_a_schimbat(a, e)
            if not L:
                return                      # poate mai vine ceva
            s.spune('. '.join(t.spus() for t in L[:3]))
        s.asteapta = False

    def pagina(s):
        e = s.vad
        return ', '.join(x for x in (e.titlu, e.pagina) if x) or 'Pagină fără titlu' if e else 'Nu sunt legat de Kronos'

    def spune_pagina(s):
        s.spune(('Fereastră peste ' if s.fer else '') + s.pagina())

    def spune_ales(s):
        L = [t for t in s.vad.toate() if t.ales and t.fel != 'fila'] if s.vad else []
        s.spune('. '.join(t.spus() for t in L[:4]) or 'Nu văd nimic ales')

    def comuta_fereastra(s):
        if not s.k or s.img is None:
            return
        if s.fer:
            s.ultima_fer, s.fer = s.fer, None
            s.spune('Tot ecranul')
        elif getattr(s, 'ultima_fer', None):
            s.fer = s.ultima_fer
            s.spune('Doar fereastra')
        else:
            s.spune('Nu e nicio fereastră mică deschisă')
            return
        s.vad = Ecran(s.img, s.k.paleta, s.fer)
        s.p.arata(s.vad, True)

    def _alege(s, titlu, L):
        d = wx.SingleChoiceDialog(s, titlu + ':', titlu, L)
        r = d.GetSelection() if d.ShowModal() == wx.ID_OK else None
        d.Destroy()
        return r

    def alege_fila(s):
        F = [t for g in reversed(s.vad.file) for t in g] if s.vad else []
        if not F:
            s.spune('Nu văd nicio filă pe ecran')
            return
        r = s._alege('Filele paginii', [t.spus() for t in F])
        if r is not None:
            s.atinge(F[r].ax, F[r].ay)

    def cauta(s):
        d = wx.TextEntryDialog(s, 'Caută pe ecran:', TITLU, getattr(s, 'cautat', ''))
        t = d.GetValue().strip() if d.ShowModal() == wx.ID_OK else ''
        d.Destroy()
        if not t:
            return
        s.cautat = t
        n = s.p.l.GetSelection()
        for i in [*range(n + 1, len(s.p.R)), *range(0, n + 1)]:
            for c, u in enumerate(s.p.R[i][1]):
                if t.lower() in u.nume.lower():
                    s.fila(0)
                    s.p.l.SetSelection(i)
                    s.p.col = c
                    wx.CallLater(200, s.p.spune_lucru)
                    return
        s.spune('Nu găsesc ' + t)

    def inchide(s, e):
        if e.CanVeto() and not s.inchidere:
            e.Veto()
            s.iese()
        else:
            e.Skip()
