"""Tabul Ascultă (Pa5) și fereastra în care se cântă un ritm sau un pad, din tastatură."""
import os, urllib.request
import wx
import comun
from comun import *
from comun import A, C, S
import pa5_lib as p5

GM = os.path.join(comun.DATE, 'sunete.sf2')         # GeneralUser GS, în locul sunetelor din fabrică; se descarcă o dată
GM_MARIME = 32319396
NOTE = ['Do', 'Do diez', 'Re', 'Mi bemol', 'Mi', 'Fa', 'Fa diez', 'Sol', 'La bemol', 'La', 'Si bemol', 'Si']
TREPTE = [0, 2, 4, 5, 7, 9, 11]
# rolul din ritm, numele, tasta spusă, (modificatori, cod)
ELEMENTE = [(0, 'Variațiunea 1', 'F1', (0, wx.WXK_F1)), (1, 'Variațiunea 2', 'F2', (0, wx.WXK_F2)), (2, 'Variațiunea 3', 'F3', (0, wx.WXK_F3)),
            (3, 'Variațiunea 4', 'F4', (0, wx.WXK_F4)), (6, 'Fill 1', 'F5', (0, wx.WXK_F5)), (7, 'Fill 2', 'F6', (0, wx.WXK_F6)),
            (13, 'Fill 3', 'F7', (0, wx.WXK_F7)), (14, 'Fill 4', 'F8', (0, wx.WXK_F8)), (10, 'Break', 'B', (0, ord('B'))),
            (4, 'Intro 1', 'I', (0, ord('I'))), (5, 'Intro 2', 'Shift+I', (S, ord('I'))), (11, 'Intro 3', 'Ctrl+I', (C, ord('I'))),
            (8, 'Ending 1', 'E', (0, ord('E'))), (9, 'Ending 2', 'Shift+E', (S, ord('E'))), (12, 'Ending 3', 'Ctrl+E', (C, ord('E')))]
_motor = {}


def _descarca(p):
    from actualizare import URL
    os.makedirs(comun.DATE, exist_ok=True)
    try:
        r = urllib.request.urlopen(URL + 'sunete.sf2', timeout=30)
        n = 0
        with open(GM + '.part', 'wb') as f:
            while b := r.read(256 * 1024):
                f.write(b)
                n += len(b)
                p(n * 100 // GM_MARIME)
    except OSError:
        raise ValueError('Nu pot descărca sunetele. Verifică internetul și mai încearcă o dată.')
    if n != GM_MARIME:
        raise ValueError('Descărcarea s-a întrerupt. Mai încearcă o dată.')
    os.replace(GM + '.part', GM)


def motor(parinte):
    import pa5_canta as pc
    if not (os.path.exists(GM) and os.path.getsize(GM) == GM_MARIME):
        lucreaza(parinte, 'Descarc sunetele, doar prima dată', _descarca)
    if not _motor:
        x = pc.Sinteza(GM, 'mut' if os.environ.get('SSM_FARA_SUNET') else None)
        _motor.update(x=x, c=pc.Cantaret(x))
    return _motor['x'], _motor['c']


def inchide_motorul():
    if _motor:
        _motor['c'].opreste()
        if _motor['c'].fir:
            _motor['c'].fir.join(1)
        _motor['x'].inchide()
        _motor.clear()


def cale_in_set(ed, tip, orga):
    """Calea de pe orgă (din piesă sau din Matrix) -> fișierul din set."""
    folder, ext = ('STYLE', '.STG') if tip == 'style' else ('PAD', '.PDC')
    x = next((x for x in ed.fisiere(folder, ext) if ed.cale_orga(x).lower() == orga.lower()), None)
    if not x:
        raise ValueError('%s e din fabrică, nu e în set. Nu îl pot cânta.' % p5.nume_cale(orga))
    return x


class Cantat(Fereastra):
    """L = căi din set; tip = 'style' sau 'pad'."""

    def __init__(s, parinte, ed, L, i, tip):
        super().__init__(parinte, 'Ascultă', (520, 520))
        s.ed, s.L, s.i, s.tip = ed, L, i, tip
        s.x, s.c = motor(parinte)
        s.c.la_schimbare = lambda rol: wx.CallAfter(s._s_a_schimbat, rol)
        s.rad, s.minor, s.sapte = 0, False, False
        s.c.rad, s.c.tip = 0, 'Maj'
        s.l = wx.ListBox(s, style=wx.LB_SINGLE | wx.WANTS_CHARS)
        s.l.SetName('Comenzi')
        s.b.Add(s.l, 1, wx.EXPAND | wx.ALL, 8)
        s.Bind(wx.EVT_CHAR_HOOK, s._tasta)
        s.l.Bind(wx.EVT_CHAR, s._car)
        s.incarca()
        s.butoane(('Închide', None))
        s.l.SetFocus()

    # --- ce cântă
    def incarca(s):
        import pa5_canta as pc
        x = s.L[s.i]
        s.c.opreste()

        def f(p):
            s.ed.sunete()
            p(30)
            return pc.pregateste(s.ed, x, s.tip, lambda v: p(30 + v * 7 // 10))
        s.stil, font, cale = lucreaza(s, 'Pregătesc', f)
        s.x.incarca(cale)
        if cale:
            try:
                os.remove(cale)
            except OSError:
                pass
        s.c.pune(s.stil, font)
        s.nume = p5.nume_cale(x.split('/')[-1])
        s.SetTitle('%s, tempo %d' % (s.nume, s.c.tempo) if s.tip == 'style' else s.nume)
        s.com = [('Pornește sau oprește, Spațiu', s.pornire)]
        s.taste = {(0, wx.WXK_SPACE): s.pornire}
        if s.tip == 'style':
            for rol, n, t, k in ELEMENTE:
                if rol in s.stil.el:
                    s.com.append(('%s, %s' % (n, t), lambda r=rol: s.element(r)))
                    s.taste[k] = s.com[-1][1]
        s.com += [('Acordul: 1 la 7 sunt Do, Re, Mi, Fa, Sol, La, Si; cu Alt, diez', s.spune_acord), ('Major sau minor, M', s.schimba_minor), ('Cu sau fără septimă, S', s.schimba_sapte),
                  ('Mai repede, plus', lambda: s.tempo(2)), ('Mai încet, minus', lambda: s.tempo(-2)), ('Tempoul de la început, 0', lambda: s.tempo(0))]
        if len(s.L) > 1:
            s.com += [('Următorul, N', lambda: s.alt(1)), ('Cel dinainte, P', lambda: s.alt(-1))]
        s.taste.update({(0, ord('M')): s.schimba_minor, (0, ord('S')): s.schimba_sapte, (0, ord('N')): lambda: s.alt(1), (0, ord('P')): lambda: s.alt(-1)})
        s.l.Set([t for t, _ in s.com])
        s.l.SetSelection(0)

    def _s_a_schimbat(s, rol):
        if s:
            s.SetTitle('%s, %s' % (s.nume, 'oprit' if rol is None or not s.c.merge else 'cântă'))

    # --- comenzile
    def pornire(s):
        if s.c.merge:
            s.c.opreste()
            s._s_a_schimbat(None)
        else:
            s.c.porneste()

    def element(s, rol):
        if s.c.merge:
            s.c.element(rol)
        else:
            s.c.porneste(rol)

    def nume_acord(s):
        return NOTE[s.rad] + (' minor' if s.minor else ' major') + (' cu septimă' if s.sapte else '')

    def spune_acord(s):
        spune(s.nume_acord())

    def acord(s, rad=None):
        if rad is not None:
            s.rad = rad % 12
        s.c.acord(s.rad, ('Min' if s.minor else 'Maj') if not s.sapte else 'Min7' if s.minor else 'Dom7')
        s.spune_acord()

    def schimba_minor(s):
        s.minor = not s.minor
        s.acord()

    def schimba_sapte(s):
        s.sapte = not s.sapte
        s.acord()

    def tempo(s, d):
        spune('Tempo %d' % s.c.pune_tempo(s.c.tempo + d if d else s.stil.tempo))

    def alt(s, d):
        if not 0 <= s.i + d < len(s.L):
            return
        mergea = s.c.merge
        s.i += d
        s.incarca()
        spune(s.nume)
        if mergea:
            s.c.porneste()

    def _tasta(s, e):
        k, m = e.GetKeyCode(), (C if e.ControlDown() else 0) | (S if e.ShiftDown() else 0) | (A if e.AltDown() else 0)
        try:
            if k == wx.WXK_ESCAPE:
                s.EndModal(wx.ID_CANCEL)
                return
            if k in (wx.WXK_RETURN, wx.WXK_NUMPAD_ENTER) and wx.Window.FindFocus() is s.l:
                if s.l.GetSelection() >= 0:
                    s.com[s.l.GetSelection()][1]()
                return
            if k in (0, wx.WXK_NONE):               # tastă trimisă ca text: vine apoi ca EVT_CHAR
                e.Skip()
                return
            if wx.WXK_NUMPAD0 <= k <= wx.WXK_NUMPAD9:
                k = ord('0') + k - wx.WXK_NUMPAD0
            if not s.aplica(k, m):
                e.Skip()
        except Exception as x:
            eroare(s, x)

    def aplica(s, k, m):
        if ord('1') <= k <= ord('7') and m in (0, A):
            s.acord(TREPTE[k - ord('1')] + (1 if m else 0))
        elif k == ord('0') and not m:
            s.tempo(0)
        elif k in (ord('+'), ord('='), wx.WXK_NUMPAD_ADD) and not m & (A | C):
            s.tempo(2)
        elif k in (ord('-'), wx.WXK_NUMPAD_SUBTRACT) and not m & (A | C):
            s.tempo(-2)
        elif (m, k) in s.taste:
            s.taste[(m, k)]()
        else:
            return False
        return True

    def _car(s, e):
        t = chr(e.GetUnicodeKey()) if e.GetUnicodeKey() else ''
        try:
            if not (t.isprintable() and t and s.aplica(ord(t.upper()), S if t.isalpha() and t.isupper() else 0)):
                e.Skip()
        except Exception as x:
            eroare(s, x)

    def arata(s):
        try:
            return super().arata()
        finally:
            inchide_motorul()


def asculta_din_set(parinte, ed, L, i, tip):
    try:
        d = Cantat(parinte, ed, L, i, tip)
    except BaseException:
        inchide_motorul()
        raise
    d.arata()


class Asculta5(Pagina):
    def __init__(s, parinte, sec):
        super().__init__(parinte, sec)
        s.ce = eticheta(s, s.b, 'Ce ascult:', lambda: wx.Choice(s, choices=['Ritmuri', 'Paduri']))
        s.ce.SetSelection(0)
        s.ce.Bind(wx.EVT_CHOICE, lambda e: s.sigur(s.foldere))
        s.fo = eticheta(s, s.b, 'Folderul:', lambda: wx.Choice(s))
        s.fo.Bind(wx.EVT_CHOICE, lambda e: s.sigur(lambda: s.umple(0)))
        s.l = eticheta(s, s.b, 'Listă:', lambda: Lista(s, [('Nume', 420)], multi=False), 1)
        s.comenzi(s.l, [('Ascultă', 'Enter', (0, wx.WXK_RETURN), s.canta)], ('Ascultă',))
        s.F, s.E = [], []

    def tip(s):
        return ('style', 'pad')[s.ce.GetSelection()]

    def goleste(s):
        super().goleste()
        s.F, s.E = [], []
        s.fo.Clear()
        s.l.DeleteAllItems()

    def reincarca(s):
        s.foldere()

    def foldere(s):
        v = s.F[s.fo.GetSelection()] if s.F and s.fo.GetSelection() >= 0 else None
        L = s.ed.banci_aduse(s.tip()) if s.ed else []
        s.F = [f for f, _ in L]
        s.fo.Set(['%s, %d' % (p5.nume_cale(f), n) for f, n in L])
        if not L:
            s.E = []
            s.l.DeleteAllItems()
            spune('Setul nu are așa ceva.')
            return
        s.fo.SetSelection(s.F.index(v) if v in s.F else 0)
        s.umple(None if v in s.F else 0)

    def umple(s, focus=None):
        folder, ext = ('STYLE', '.STG') if s.tip() == 'style' else ('PAD', '.PDC')
        s.E = s.ed.fisiere('%s/%s' % (folder, s.F[s.fo.GetSelection()]), ext)
        s.l.pune([('%d, %s' % (i + 1, p5.nume_cale(x.split('/')[-1])),) for i, x in enumerate(s.E)], focus)

    def canta(s):
        i = s.l.GetFocusedItem()
        if not 0 <= i < len(s.E):
            raise ValueError('Alege întâi din listă.')
        asculta_din_set(s, s.ed, s.E, i, s.tip())
        s.l.SetFocus()
