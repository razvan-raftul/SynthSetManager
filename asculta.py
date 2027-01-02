"""Tabul Ascultă și fereastra în care se cântă: ritmuri, paduri, performance-uri și sunete, din tastatură sau de pe o claviatură MIDI."""
import os, urllib.request
import wx
import comun
from comun import *
from comun import A, C, S
import pa5_lib as p5
import surse

GM = os.path.join(comun.DATE, 'sunete.sf2')         # GeneralUser GS, în locul sunetelor din fabrică; se descarcă o dată
GM_MARIME = 32319396
NOTE = ['Do', 'Do diez', 'Re', 'Mi bemol', 'Mi', 'Fa', 'Fa diez', 'Sol', 'La bemol', 'La', 'Si bemol', 'Si']
TREPTE = [0, 2, 4, 5, 7, 9, 11]
# rolul din ritm, numele, tasta spusă, (modificatori, cod)
ELEMENTE = [(0, 'Variațiunea 1', 'F1', (0, wx.WXK_F1)), (1, 'Variațiunea 2', 'F2', (0, wx.WXK_F2)), (2, 'Variațiunea 3', 'F3', (0, wx.WXK_F3)),
            (3, 'Variațiunea 4', 'F4', (0, wx.WXK_F4)), (6, 'Break 1', 'F5', (0, wx.WXK_F5)), (7, 'Break 2', 'F6', (0, wx.WXK_F6)),
            (13, 'Break 3', 'F7', (0, wx.WXK_F7)), (14, 'Break 4', 'F8', (0, wx.WXK_F8)), (10, 'Pauză', 'B', (0, ord('B'))),
            (4, 'Intro 1', 'I', (0, ord('I'))), (5, 'Intro 2', 'Shift+I', (S, ord('I'))), (11, 'Intro 3', 'Ctrl+I', (C, ord('I'))),
            (8, 'Ending 1', 'R', (0, ord('R'))), (9, 'Ending 2', 'Shift+R', (S, ord('R'))), (12, 'Ending 3', 'Ctrl+R', (C, ord('R')))]
CLAPE = {ord(c): i for i, c in enumerate('AWSEDFTGYHUJKOL')}        # Do pe A, Re pe S, Mi pe D…, negrele pe rândul de sus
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


def ia_gm(parinte):
    """Sunetele General MIDI; se descarcă o singură dată."""
    if not (os.path.exists(GM) and os.path.getsize(GM) == GM_MARIME):
        lucreaza(parinte, 'Descarc sunetele, doar prima dată', _descarca)
    return GM


def motor(parinte):
    import pa5_canta as pc
    ia_gm(parinte)
    if not _motor:
        x = pc.Sinteza(GM, 'mut' if os.environ.get('SSM_FARA_SUNET') else None)
        _motor.update(x=x, c=pc.Cantaret(x))
        _motor['v'] = pc.Claviatura(x, _motor['c'])
    return _motor['x'], _motor['c'], _motor['v']


def inchide_motorul():
    if _motor:
        if 'dezleaga' in _motor:
            _motor['dezleaga']()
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


ACORD = {'Maj': 'major', 'Min': 'minor', 'Dom7': 'major cu septimă', 'Min7': 'minor cu septimă', 'Maj7': 'major cu septimă mare', 'Minmaj7': 'minor cu septimă mare', 'Dim': 'micșorat',
         'Dim7': 'micșorat cu septimă', 'Min7b5': 'semimicșorat', 'Aug': 'mărit', 'Aug7': 'mărit cu septimă', 'Sus4': 'sus 4', 'Sus2': 'sus 2', 'Dom7sus4': 'septimă sus 4', 'Maj6': 'major cu sextă',
         'Min6': 'minor cu sextă', 'Dom7b5': 'septimă cu cvinta micșorată'}


class Cantat(Fereastra):
    """L = căi din set, la 'sunet' (banca, slot); tip = 'style', 'pad', 'perf' sau 'sunet'."""

    def __init__(s, parinte, ed, L, i, tip):
        super().__init__(parinte, 'Ascultă', (560, 640))
        s.ed, s.L, s.i, s.tipuri = ed, L, i, tip if isinstance(tip, list) else [tip] * len(L)     # într-un set list tipurile sunt amestecate
        s.q = surse.sursa(ed)
        s.e_kronos = isinstance(s.q, surse.Kronos)
        s.x, s.c, s.v = motor(parinte)
        s.tinute, s.octava = {}, 60
        s._leaga()
        s.c.la_schimbare = lambda rol: wx.CallAfter(s._s_a_schimbat, rol)
        s.c.rad, s.c.tip = 0, 'Maj'
        s.l = wx.ListBox(s, style=wx.LB_SINGLE | wx.WANTS_CHARS)
        s.l.SetName('Comenzi')
        s.b.Add(s.l, 1, wx.EXPAND | wx.ALL, 8)
        s.Bind(wx.EVT_CHAR_HOOK, s._tasta)
        s.l.Bind(wx.EVT_CHAR, s._car)
        s.l.Bind(wx.EVT_KEY_UP, s._sus)
        s.l.Bind(wx.EVT_KILL_FOCUS, lambda e: (s._ridica(), e.Skip()))
        s.incarca()
        s.butoane(('Închide', None))
        s.l.SetFocus()

    @property
    def tip(s):
        return s.tipuri[s.i]

    # --- claviaturile
    def _leaga(s):
        import pa5_canta as pc
        s.kronos = next((w.kronos for w in wx.GetTopLevelWindows() if hasattr(w, 'cauta_kronos')), None)
        s.intrari = pc.Intrari(s.v.mesaj, s.kronos.nume_in if s.kronos and s.kronos.i else None)
        s.claviaturi = list(s.intrari.nume)
        if s.kronos and s.kronos.i:
            s.kronos.clape = s.v.mesaj
            s.claviaturi.insert(0, 'Kronos')
        _motor['dezleaga'] = s.dezleaga

    def dezleaga(s):
        if s.kronos:
            s.kronos.clape = None
        s.intrari.inchide()

    def spune_claviaturi(s):
        spune(', '.join(s.claviaturi) or 'Nicio claviatură legată')

    # --- ce cântă
    def incarca(s):
        x = s.L[s.i]
        s.c.opreste()
        s._ridica()
        s.v.pune(None, None)

        def f(p):
            p(20)
            return s.q.pregateste(s.tip, x, lambda v: p(20 + v * 8 // 10))
        s.stil, s.M, s.font, cale = lucreaza(s, 'Pregătesc', f)
        s.x.incarca(cale)
        if cale:
            try:
                os.remove(cale)
            except OSError:
                pass
        if s.stil:
            s.c.pune(s.stil, s.font)
        s.nume = s.q.nume(s.tip, x)
        s.SetTitle('%s, tempo %d' % (s.nume, s.c.tempo) if s.tip == 'style' else s.nume)
        s.com, s.taste = [], {}
        if s.stil:
            s.com = [('Pornește sau oprește, Spațiu', s.pornire)]
            s.taste = {(0, wx.WXK_SPACE): s.pornire}
        if s.tip == 'style':
            for rol, n, t, k in ELEMENTE:
                if rol in s.stil.el:
                    s.com.append(('%s, %s' % (n, t), lambda r=rol: s.element(r)))
                    s.taste[k] = s.com[-1][1]
        if s.stil:
            s.com += [('Acordul: 1 la 7 sunt Do, Re, Mi, Fa, Sol, La, Si; cu Alt, diez', s.spune_acord), ('Major sau minor, M', s.schimba_minor), ('Cu sau fără septimă, V', s.schimba_sapte),
                      ('Mai repede, plus', lambda: s.tempo(2)), ('Mai încet, minus', lambda: s.tempo(-2)),
                      ('Tempoul de la început, 0', lambda: s.tempo(0))]
            s.taste.update({(0, ord('M')): s.schimba_minor, (0, ord('V')): s.schimba_sapte})
        if s.tip == 'style':
            N = s.q.sts(x) if any(s.M) else []
            for k, m in enumerate(s.M):
                if m:
                    s.com.append(('STS %d, %s, Shift+F%d' % (k + 1, N[k], k + 1), lambda k=k, n=N[k]: s.sts(k, n)))
                    s.taste[(S, wx.WXK_F1 + k)] = s.com[-1][1]
        if any(s.M):
            s.com += [('Cânți pe literele A până la L, negrele pe rândul de sus', s.spune_claviaturi), ('O octavă mai sus, X', lambda: s.muta_octava(12)), ('O octavă mai jos, Z', lambda: s.muta_octava(-12)),
                      ('Claviatura legată: ' + (', '.join(s.claviaturi) or 'niciuna'), s.spune_claviaturi)]
            s.taste.update({(0, ord('X')): lambda: s.muta_octava(12), (0, ord('Z')): lambda: s.muta_octava(-12)})
            m = next(m for m in s.M if m)
            s.octava = 72 if s.tip == 'perf' and m.split and m.split > 60 else 60
            s.v.pune(m, s.font)
            if s.kronos and s.e_kronos:
                s.com.append(('Sunetul vine din calculator sau de pe Kronos, Q', s.schimba_iesirea))
                s.taste[(0, ord('Q'))] = s.schimba_iesirea
                s._spre_kronos()
        if s.font and s.font.lipsa:
            s.com.append(('Ia de pe %s sunetele din fabrică, lipsesc %d' % ('Kronos' if s.e_kronos else 'orgă', len(s.font.lipsa)), s.ia_fabrica))
        if len(s.L) > 1:
            s.com += [('Următorul, N', lambda: s.alt(1)), ('Cel dinainte, P', lambda: s.alt(-1))]
            s.taste.update({(0, ord('N')): lambda: s.alt(1), (0, ord('P')): lambda: s.alt(-1)})
        s.l.Set([t for t, _ in s.com])
        s.l.SetSelection(0)

    def _s_a_schimbat(s, rol):
        if s:
            s.SetTitle('%s, %s' % (s.nume, 'oprit' if rol is None or not s.c.merge else 'cântă'))

    # --- orga adevărată
    def schimba_iesirea(s):
        k = s.kronos
        s._ridica()
        s.v.afara = None if s.v.afara else lambda n, v: k.o.send_message([(0x90 if v else 0x80) | k.canal, n, v])
        s._spre_kronos()
        spune('Sunetul vine de pe Kronos' if s.v.afara else 'Sunetul vine din calculator')

    def _spre_kronos(s):
        if s.v.afara:
            s.kronos.trimite(s.tip, *s.L[s.i])

    def _lipsa(s):
        return s.font.lipsa

    def _programele(s):
        return {p.program.cheie: p.program for m in s.M for p in m.parti}

    def ia_fabrica(s):
        import fabrica as fa
        chei = [(k, False if s.e_kronos else fa.e_tobe(k)) for k in s._lipsa()]
        alege = None
        if s.e_kronos:
            if not s.kronos:
                raise ValueError('Nu găsesc Kronos-ul. Leagă-l și apasă Control+K în fereastra mare.')
            P = s._programele()
            chei = [(k, P[k].tobe) for k, _ in chei]
            alege = lambda k: s.kronos.trimite('prog', P[k].b, P[k].i)
        t = max(1, round(fa.durata(chei) / 60)) if not s.e_kronos else max(1, round(sum(74 if t else 57 for _, t in chei) / 60))
        if not intreaba(s, ('Pe Kronos trebuie să fie încărcat setul acesta. ' if s.e_kronos else '') + 'Leagă %s cu cablul USB și sunetul din ieșirea ei în intrarea calculatorului. Ține cam %s. Escape oprește.' % (
                'Kronos-ul' if s.e_kronos else 'orga', 'un minut' if t == 1 else '%d minute' % t), 'Începe', 'Renunță'):
            return
        s.c.opreste()
        s._ridica()
        stop = {}

        def f(p):
            L = [('Kronos', s.kronos.o)] if s.e_kronos else fa.iesiri()
            m = None
            try:
                m = fa.Microfoane()
                return fa.ia_toate(fa.Luare(L, m, alege, s.kronos.canal if s.e_kronos else 0, lambda: 'da' in stop), chei, p)
            finally:
                if m:
                    m.inchide()
                if not s.e_kronos:
                    for _, o in L:
                        o.close_port()
        n = lucreaza(s, 'Iau sunetele', f, stop)
        s.incarca()
        spune('Un sunet luat' if n == 1 else '%d sunete luate' % n)

    # --- cântatul din litere
    def sts(s, k, nume):
        s._ridica()
        s.v.pune(s.M[k], s.font)
        spune('STS %d, %s' % (k + 1, nume))

    def muta_octava(s, d):
        if 24 <= s.octava + d <= 96:
            s._ridica()
            s.octava += d
        spune('Octava %d' % (s.octava // 12 - 1))

    def _jos(s, k):
        if k not in s.tinute:
            s.tinute[k] = n = s.octava + CLAPE[k]
            s.v.nota(n, 100, -1, s.tip not in ('perf', 'combi'))

    def _lasa(s, k):
        n = s.tinute.pop(k, None)
        if n is not None:
            s.v.nota(n, 0, -1)

    def _ridica(s):
        for k in list(s.tinute):
            s._lasa(k)

    def _sus(s, e):
        s._lasa(e.GetKeyCode())
        e.Skip()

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
        return '%s %s' % (NOTE[s.c.rad], ACORD.get(s.c.tip, s.c.tip))

    def spune_acord(s):
        spune(s.nume_acord())

    def acord(s, rad=None, minor=None, sapte=None):
        m, q = s.c.tip in ('Min', 'Min7'), s.c.tip in ('Dom7', 'Min7')          # acordul poate veni și de pe claviatură
        minor, sapte = m if minor is None else not m, q if sapte is None else not q
        s.c.acord(s.c.rad if rad is None else rad % 12, ('Min' if minor else 'Maj') if not sapte else 'Min7' if minor else 'Dom7')
        s.spune_acord()

    def schimba_minor(s):
        s.acord(minor=True)

    def schimba_sapte(s):
        s.acord(sapte=True)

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
        if k in CLAPE and not m and any(s.M):
            if wx.Window.FindFocus() is not s.l:
                return False
            s._jos(k)
        elif not s.stil and k < 256 and chr(k) in '01234567+-=':
            return False
        elif ord('1') <= k <= ord('7') and m in (0, A):
            s.acord(TREPTE[k - ord('1')] + (1 if m else 0))
        elif k == ord('0') and not m:
            s.tempo(0)
        elif s.stil and k in (ord('+'), ord('='), wx.WXK_NUMPAD_ADD) and not m & (A | C):
            s.tempo(2)
        elif s.stil and k in (ord('-'), wx.WXK_NUMPAD_SUBTRACT) and not m & (A | C):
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
            elif t.upper() and ord(t.upper()) in s.tinute:        # literă trimisă ca text: nu mai vine și ridicarea ei
                wx.CallLater(400, s._lasa, ord(t.upper()))
        except Exception as x:
            eroare(s, x)

    def arata(s):
        try:
            return super().arata()
        finally:
            inchide_motorul()


def asculta_din_set(parinte, ed, L, i, tip, volum=None):
    """volum: la un set list, volumul fiecărui slot."""
    if isinstance(surse.sursa(ed), surse.Kronos):
        import canta_kronos
        canta_kronos.canta(parinte, ed, L, i, tip, volum)
        return
    try:
        d = Cantat(parinte, ed, L, i, tip)
    except BaseException:
        inchide_motorul()
        raise
    d.arata()


class Asculta(Pagina):
    """Alegi ce asculți, banca și sunetul; Enter deschide fereastra în care se cântă."""

    def __init__(s, parinte, sec):
        super().__init__(parinte, sec)
        s.T = {'kronos': surse.Kronos, 'pa': surse.Pa4, 'pa5': surse.Pa5}[sec.fel].TIPURI
        s.ce = eticheta(s, s.b, 'Ce ascult:', lambda: wx.Choice(s, choices=[n for _, n in s.T]))
        s.ce.SetSelection(0)
        s.ce.Bind(wx.EVT_CHOICE, lambda e: s.sigur(s.foldere))
        s.fo = eticheta(s, s.b, 'Folderul:' if sec.fel == 'pa5' else 'Banca:', lambda: wx.Choice(s))
        s.fo.Bind(wx.EVT_CHOICE, lambda e: s.sigur(lambda: s.umple(0)))
        s.l = eticheta(s, s.b, 'Listă:', lambda: Lista(s, [('Nume', 420)], multi=False), 1)
        s.comenzi(s.l, [('Ascultă', 'Enter', (0, wx.WXK_RETURN), s.canta)], ('Ascultă',))
        s.G = []

    def tip(s):
        return s.T[s.ce.GetSelection()][0]

    def goleste(s):
        super().goleste()
        s.G = []
        s.fo.Clear()
        s.l.DeleteAllItems()

    def reincarca(s):
        s.foldere()

    def foldere(s):
        v = s.G[s.fo.GetSelection()][0] if s.G and s.fo.GetSelection() >= 0 else None
        s.G = surse.sursa(s.ed).grupe(s.tip()) if s.ed else []
        s.fo.Set(['%s, %d' % (n, len(L)) for n, L in s.G])
        if not s.G:
            s.l.DeleteAllItems()
            spune('Setul nu are așa ceva.')
            return
        N = [n for n, _ in s.G]
        s.fo.SetSelection(N.index(v) if v in N else 0)
        s.umple(None if v in N else 0)

    def umple(s, focus=None):
        s.l.pune([(n,) for n, _ in s.G[s.fo.GetSelection()][1]], focus)

    def canta(s):
        i = s.l.GetFocusedItem()
        L = [x for _, x in s.G[s.fo.GetSelection()][1]] if s.G else []
        if not 0 <= i < len(L):
            raise ValueError('Alege întâi din listă.')
        asculta_din_set(s, s.ed, L, i, s.tip())
        s.l.SetFocus()
