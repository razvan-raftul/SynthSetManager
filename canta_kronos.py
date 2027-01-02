"""Fereastra în care se cântă un program, un combi sau un set list de Kronos, cu motorul din kronos_motor.py.

Săgețile în lista Sunete schimbă sunetul pe loc; un fir pregătește dinainte sunetele vecine. Nimic de aici nu schimbă setul.
"""
import os, threading, time
import wx
import asculta as asc, live, surse
from comun import *
from comun import A, C, S

NUME_TIP = {'combi': 'combi', 'prog': 'program'}


class ScalaAici(live.Mica):
    """F5: coma și terța, ca în fereastra de pe Kronos, dar doar pentru ce cântă laptopul."""

    def __init__(s, f):
        super().__init__(f, 'Scala', 'Scala')
        s.f = f
        s.arata_stare(s.stare())

    def stare(s):
        f = s.f
        t = 'Comă pe ' + live.TONURI[f.ton] if f.coma else 'Fără comă'
        if f.sc and f.sc.tip == 'combi' and f.sc.terte:
            t += ', terță ' + ('pornită' if f.terta else 'oprită')
        return t

    def tasta(s, e):
        k, f = e.GetKeyCode(), s.f
        if ord('1') <= k <= ord('7') or wx.WXK_NUMPAD1 <= k <= wx.WXK_NUMPAD7:
            n = k - (ord('1') if k <= ord('7') else wx.WXK_NUMPAD1)
            f.pune_coma(f.coma, (live.NOTE[n] + bool(e.AltDown())) % 12)
            spune(live.TONURI[f.ton])
        elif k == ord('A'):
            spune(s.stare())
        elif k == ord('C') and not e.ControlDown():
            f.pune_coma(not f.coma, f.ton)
            spune('Comă pornită' if f.coma else 'Comă oprită')
        elif k == ord('T'):
            if not f.sc or not f.sc.terte:
                spune('Terța merge doar la combi-uri' if f.tip != 'combi' else 'Combi-ul nu are niciun timbru de terță')
            else:
                f.pune_terta(not f.terta)
                spune('Terță pornită' if f.terta else 'Terță oprită')
        else:
            return False
        return True


class TranspunereAici(live.Mica):
    """F6: plus sau minus și o cifră; săgețile din semiton în semiton; 0 = normal."""

    def __init__(s, f):
        super().__init__(f, 'Transpunere', 'Transpunere')
        s.f, s.semn, s.ultima = f, 1, (0, 0)
        spune(s.text())

    def text(s):
        n = s.f.transp
        return 'Normal' if not n else '%s %d' % ('plus' if n > 0 else 'minus', abs(n))

    def pune(s, n):
        s.f.pune_transpunerea(max(-12, min(12, n)))
        spune(s.text())

    def tasta(s, e):
        k = e.GetKeyCode()
        if k in (ord('-'), wx.WXK_NUMPAD_SUBTRACT):
            s.semn = -1
            spune('minus')
        elif k in (ord('+'), ord('='), wx.WXK_NUMPAD_ADD):
            s.semn = 1
            spune('plus')
        elif ord('0') <= k <= ord('9') or wx.WXK_NUMPAD0 <= k <= wx.WXK_NUMPAD9:
            c, acum = k - (ord('0') if k <= ord('9') else wx.WXK_NUMPAD0), time.monotonic()
            doi = acum - s.ultima[1] < .6 and s.ultima[0] == 1 and c <= 2
            s.pune(s.semn * (10 + c if doi else c))
            s.ultima = c, acum
        elif k in (wx.WXK_UP, wx.WXK_DOWN):
            s.pune(s.f.transp + (1 if k == wx.WXK_UP else -1))
        else:
            return False
        return True


class CantatKronos(Fereastra):
    sectiune_ajutor = 'canta_k'
    TASTE = [('Cânți: literele de la A la L sunt clapele albe, rândul de sus cele negre', 'A'), ('O octavă mai sus', 'X'), ('O octavă mai jos', 'Z'), ('Ține notele, ca pedala, cât o apeși', 'Spațiu'),
             ('Sunetul următor', 'N'), ('Sunetul dinainte', 'P'), ('Scala: coma și terța', 'F5'), ('Transpunerea', 'F6'), ('SW1', 'F7'), ('SW2', 'F8'), ('Ce face ribbon-ul la sunetul acesta', 'F9'), ('Ribbon-ul pe touchpad, pornit sau oprit', 'R'),
             ('Câți centimetri are ribbon-ul', 'Shift+R'), ('Mai tare', 'plus'), ('Mai încet', 'minus'), ('Ce loc are sunetul', 'F3'), ('Ce claviatură e legată', 'F4'), ('Sunetul vine de pe Kronos sau din laptop', 'Q')]
    TASTE_T = [('Oprește sau pornește timbrul', 'Spațiu'), ('Timbrul mai tare', 'plus'), ('Timbrul mai încet', 'minus'), ('Volumul timbrului', 'F4'), ('Cântă doar timbrul acesta', 'M')]

    def __init__(s, parinte, ed, L, i, tip, volum=None):
        super().__init__(parinte, 'Cântă', (560, 640))
        import kronos_motor as km
        s.ed, s.L, s.i, s.tipuri, s.vol = ed, L, i, tip if isinstance(tip, list) else [tip] * len(L), volum
        s.q = surse.sursa(ed)
        s.sc, s.cere, s.merge, s.er = None, i, True, None
        s.tinute, s.octava, s.transp, s.sw = {}, 60, 0, [False, False]
        s.coma, s.ton, s.terta, s.comele = False, SETARI.get('kronos_ton', 2), False, {}
        s.solo, s.ribon, s.activa = None, None, True
        s.M = km.Motor(asc.ia_gm(parinte), 'mut' if os.environ.get('SSM_FARA_SUNET') else None)
        s.K = km.Claviatura(s.M)
        s._leaga()
        s.l = eticheta(s, s.b, 'Sunete:', lambda: wx.ListBox(s, choices=[s.q.nume(t, x) for t, x in zip(s.tipuri, L)], style=wx.LB_SINGLE | wx.WANTS_CHARS), 2)
        s.t = eticheta(s, s.b, 'Timbre:', lambda: wx.ListBox(s, style=wx.LB_SINGLE | wx.WANTS_CHARS), 1)
        s.l.SetSelection(i)
        for l in (s.l, s.t):
            l.Bind(wx.EVT_CHAR, s._car)
            l.Bind(wx.EVT_KEY_UP, s._sus)
            l.Bind(wx.EVT_KILL_FOCUS, lambda e: (s._ridica(), e.Skip()))
        s.l.Bind(wx.EVT_LISTBOX, lambda e: s.alege(s.l.GetSelection(), False))
        s.Bind(wx.EVT_CHAR_HOOK, s._tasta)
        s.Bind(wx.EVT_ACTIVATE, s._activ)
        s.b_fab = None
        s.butoane(('Ia de pe Kronos sunetele din fabrică…', s.ia_fabrica), ('Închide', None))
        s.nivel()
        s.semn = threading.Event()
        s.fir = threading.Thread(target=s._pregateste, daemon=True)
        s.fir.start()
        s.semn.set()
        if SETARI.get('ribon') and not os.environ.get('SSM_FARA_SUNET'):
            try:
                s._ribon_pornit()
            except ValueError:
                pass
        s.l.SetFocus()

    @property
    def tip(s):
        return s.tipuri[s.i]

    # --- pregătirea sunetelor, pe alt fir
    def _pregateste(s):
        n, facute = len(s.L), set()
        while s.merge:
            k = s.cere
            if k is not None:
                s.cere = None
                try:
                    sc = s.M.pregateste(s.ed, s.tipuri[k], *s.L[k])
                    facute.add(k)
                    er = None
                except Exception as e:
                    sc, er = None, e
                    if not isinstance(e, ValueError):
                        noteaza_eroarea()
                if s.cere is None and s.merge:
                    s.M.pune(None) if sc is None else s._pune(sc)
                    wx.CallAfter(s._s_a_pus, k, sc, er)
                continue
            # vecinii, de la cel mai apropiat
            v = next((j for d in range(1, 13) for j in (s.i + d, s.i - d) if 0 <= j < n and j not in facute), None)
            if v is None or s.M.octeti > .7 * s.M.max:
                s.semn.wait(.5)
                s.semn.clear()
                if len(facute) > 30:
                    facute = {j for j in facute if abs(j - s.i) < 13}
                continue
            facute.add(v)
            try:
                s.M.pregateste(s.ed, s.tipuri[v], *s.L[v])
            except Exception:
                pass
            time.sleep(.01)

    def _pune(s, sc):
        """Sunetul nou ia locul celui vechi; notele ținute se sting singure."""
        s.sc = sc
        x = sc.tip, sc.b, sc.i
        if x in s.comele:
            s.coma, s.ton = True, s.comele[x]
        elif SETARI.get('coma_mod') == 'toate' and s.coma:
            pass
        else:
            s.coma = sc.scala_lui[0] == live.COMA
            if s.coma:
                s.ton = sc.scala_lui[1]
        s._scala()
        s.terta = any(s._pornit(k) for k, t in enumerate(sc.timbre) if t['t'] in sc.terte)
        s.solo = None
        s.sw = [bool(v & 128) for v in s._sw()]
        s._transp()
        s.K.pune(sc)
        s.nivel()

    def _s_a_pus(s, k, sc, er):
        if not s or k != s.i:
            return
        s.SetTitle(s.l.GetString(k))
        s.t.Set([s._rand(j) for j in range(len(sc.timbre))] if sc and sc.tip == 'combi' else [])
        if s.t.GetCount():
            s.t.SetSelection(0)
        if er:
            spune(str(er) if isinstance(er, ValueError) else 'Sunetul acesta nu l-am putut pregăti.')
        elif s.K.afara:
            s._spre_kronos()

    def alege(s, k, zi=True):
        if not 0 <= k < len(s.L):
            return
        s._ridica()
        s.i = s.cere = k
        s.semn.set()
        if s.l.GetSelection() != k:
            s.l.SetSelection(k)
        if zi:
            spune(s.l.GetString(k))

    # --- claviaturile
    def _leaga(s):
        import pa5_canta as pc
        s.kronos = next((w.kronos for w in wx.GetTopLevelWindows() if hasattr(w, 'cauta_kronos')), None)
        s.intrari = pc.Intrari(s.K.mesaj, s.kronos.nume_in if s.kronos and s.kronos.i else None)
        s.claviaturi = list(s.intrari.nume)
        if s.kronos and s.kronos.i:
            s.kronos.clape = s.K.mesaj
            s.claviaturi.insert(0, 'Kronos')

    def inchide(s):
        s.merge = False
        s.semn.set()
        s.fir.join(5)
        if s.ribon:
            s.ribon.inchide()
        if s.kronos:
            s.kronos.clape = None
        s.intrari.inchide()
        s.M.inchide()

    def schimba_iesirea(s):
        k = s.kronos
        if not k:
            raise ValueError('Kronos-ul nu e legat cu cablul.')
        s._ridica()
        s.K.afara = None if s.K.afara else lambda n, v: k.o.send_message([(0x90 if v else 0x80) | k.canal, n, v])
        s._spre_kronos()
        spune('Sunetul vine de pe Kronos' if s.K.afara else 'Sunetul vine din laptop')

    def _spre_kronos(s):
        if s.K.afara:
            s.kronos.trimite(s.tip, *s.L[s.i])

    # --- reglajele care se schimbă din mers
    def nivel(s):
        v = s.vol[s.i] / 127 if s.vol else 1
        s.M.nivel(v * v * 10 ** (SETARI.get('canta_db', 0) / 20))

    def volum(s, d):
        SETARI['canta_db'] = max(-30, min(12, SETARI.get('canta_db', 0) + d))
        s.nivel()
        v = SETARI['canta_db']
        spune('Normal' if not v else '%s %d decibeli' % ('plus' if v > 0 else 'minus', abs(v)))

    def _scala(s):
        sc = s.sc
        sc.pune_scala(*((live.COMA, s.ton) if s.coma else sc.scala_lui if sc.scala_lui[0] != live.COMA else (live.EGAL, 0)))

    def pune_coma(s, coma, ton):
        s.coma, s.ton = coma, ton
        SETARI['kronos_ton'] = ton
        if not s.sc:
            return
        x = s.sc.tip, s.sc.b, s.sc.i
        if coma:
            s.comele[x] = ton
        else:
            s.comele.pop(x, None)
        if s.terta:
            s.sc.ton_t = ton
        s._scala()

    def pune_terta(s, da):
        s.terta = da
        for k, t in enumerate(s.sc.timbre):
            if t['t'] in s.sc.terte:
                s._porneste(k, da)
        s._randuri()

    def pune_transpunerea(s, n):
        s.transp = n
        s._transp()

    def _transp(s):
        """Transpunerea, plus octava de pe SW1 și SW2."""
        o = sum({3: -12, 4: 12}.get(v & 127, 0) for v, da in zip(s._sw(), s.sw) if da)
        if s.K.transp != s.transp + o:
            s.K.transpune(s.transp + o)
        s.M.ev(2, 65, 0, float(any(da and v & 127 == 2 for v, da in zip(s._sw(), s.sw))))

    def _sw(s):
        q = 4796 if s.sc.tip == 'combi' else 2572
        return s.sc.r[q], s.sc.r[q + 1]

    def comutator(s, k):
        if not s.sc:
            return
        s.sw[k] = not s.sw[k]
        a, b = [v & 127 | (128 if da else 0) for v, da in zip(s._sw(), s.sw)]
        s.M.l.km_comutatoare(s.sc.p, a, b)
        s._transp()
        spune('SW%d %s' % (k + 1, 'pornit' if s.sw[k] else 'oprit'))

    # --- ribbon-ul
    def _ribon_pornit(s):
        import ribon
        s.ribon = ribon.porneste(s.K.ribon, SETARI.get('ribon_cm', 0), lambda: s.activa)

    def schimba_ribon(s):
        if s.ribon:
            s.ribon.inchide()
            s.ribon = None
        else:
            s._ribon_pornit()
        SETARI['ribon'] = bool(s.ribon)
        scrie_setari()
        spune('Ribbon pornit' if s.ribon else 'Ribbon oprit')

    def ce_face_ribon(s):
        """F9: fereastra care schimbă ribbon-ul în set; la închidere, sunetul se pregătește din nou."""
        cadru = next((w for w in wx.GetTopLevelWindows() if hasattr(w, 'cauta_kronos')), None)
        if not cadru or cadru.ed_kronos() is not s.ed:
            raise ValueError('Sunetul e din alt set. Ribbon-ul se schimbă doar în setul deschis.')
        from ribon_sunet import Ribbon
        s._ridica()
        Ribbon(s, cadru, s.ed, (s.tip, *s.L[s.i])).arata()
        s.alege(s.i, False)

    def centimetri(s):
        lat = s.ribon.latime if s.ribon else 0
        d = wx.TextEntryDialog(s, 'Câți centimetri are ribbon-ul, în jurul mijlocului. 0 înseamnă tot touchpad-ul.' + (' Touchpad-ul tău are %s centimetri.' % (('%.1f' % lat).replace('.', ',')) if lat else ''),
                               'Ribbon', ('%g' % SETARI.get('ribon_cm', 0)).replace('.', ','))
        try:
            if d.ShowModal() != wx.ID_OK:
                return
            try:
                v = float(d.GetValue().replace(',', '.'))
                if not 0 <= v <= 30:
                    raise ValueError
            except ValueError:
                raise ValueError('Scrie un număr de la 0 la 30.')
        finally:
            d.Destroy()
        SETARI['ribon_cm'] = v
        scrie_setari()
        if s.ribon:
            s.ribon.cm = v
        spune('Tot touchpad-ul' if not v else '%s centimetri' % ('%g' % v).replace('.', ','))

    def _activ(s, e):
        s.activa = e.GetActive()
        e.Skip()

    # --- timbrele
    def _pornit(s, k):
        t = s.sc.timbre[k]['oct']
        return not t or t[2] >> 5 == 1 and not t[34] & 128

    def _porneste(s, k, da):
        s.sc.octet(k, 2, s.sc.timbre[k]['oct'][2] & 0x1F | (0x20 if da else 0))

    def _rand(s, k):
        t = s.sc.timbre[k]
        return '%d, %s, volum %d%s' % (t['t'] + 1, t['nume'], t['oct'][5], '' if s._pornit(k) else ', oprit')

    def _randuri(s):
        for k in range(s.t.GetCount()):
            if s.t.GetString(k) != s._rand(k):
                s.t.SetString(k, s._rand(k))

    def timbru(s, ce, d=0):
        k = s.t.GetSelection()
        if k < 0 or not s.sc:
            return
        t = s.sc.timbre[k]
        if ce == 'pornit':
            s._porneste(k, not s._pornit(k))
            spune('Pornit' if s._pornit(k) else 'Oprit')
        elif ce == 'solo':
            if s.solo is None:
                s.solo = [s._pornit(j) for j in range(len(s.sc.timbre))]
                for j in range(len(s.solo)):
                    s._porneste(j, j == k)
                spune('Doar ' + t['nume'])
            else:
                for j, da in enumerate(s.solo):
                    s._porneste(j, da)
                s.solo = None
                spune('Toate timbrele')
        else:
            if d:
                s.sc.octet(k, 5, max(0, min(127, t['oct'][5] + d)))
            spune('Volum %d' % t['oct'][5])
        if d or ce != 'volum':
            s._randuri()

    # --- sunetele din fabrică
    def _lipsa(s):
        return list(dict.fromkeys(s.sc.lipsa)) if s.sc else []

    def _programele(s):
        return {x['P'].cheie: x['P'] for x in s.sc.timbre}

    def ia_fabrica(s):
        import fabrica as fa
        L = s._lipsa()
        if not L:
            raise ValueError('Sunetul acesta nu are sunete din fabrică de luat.')
        if not s.kronos:
            raise ValueError('Nu găsesc Kronos-ul. Leagă-l și apasă Control+K în fereastra mare.')
        P = s._programele()
        chei = [(k, P[k].tobe) for k in L]
        t = max(1, round(sum(74 if t else 57 for _, t in chei) / 60))
        if not intreaba(s, 'Pe Kronos trebuie să fie încărcat setul acesta. Leagă Kronos-ul cu cablul USB și sunetul din ieșirea lui în intrarea calculatorului. Ține cam %s. Escape oprește.' % (
                'un minut' if t == 1 else '%d minute' % t), 'Începe', 'Renunță'):
            return
        s._ridica()
        stop = {}

        def f(p):
            m = None
            try:
                m = fa.Microfoane()
                return fa.ia_toate(fa.Luare([('Kronos', s.kronos.o)], m, lambda k: s.kronos.trimite('prog', P[k].b, P[k].i), s.kronos.canal, lambda: 'da' in stop), chei, p)
            finally:
                if m:
                    m.inchide()
        n = lucreaza(s, 'Iau sunetele', f, stop)
        s.M.uita()
        s.alege(s.i, False)
        spune('Un sunet luat' if n == 1 else '%d sunete luate' % n)

    # --- literele
    def muta_octava(s, d):
        if 24 <= s.octava + d <= 96:
            s._ridica()
            s.octava += d
        spune('Octava %d' % (s.octava // 12 - 1))

    def _jos(s, k):
        if k not in s.tinute:
            s.tinute[k] = n = s.octava + asc.CLAPE[k]
            s.K.nota(n, 100, -1)

    def _lasa(s, k):
        n = s.tinute.pop(k, None)
        if n == 'pedala':
            s.M.ev(2, 64, 0, 0.)
        elif n is not None:
            s.K.nota(n, 0, -1)

    def _ridica(s):
        for k in list(s.tinute):
            s._lasa(k)

    def _sus(s, e):
        s._lasa(e.GetKeyCode())
        e.Skip()

    # --- tastele
    def _tasta(s, e):
        k, m = e.GetKeyCode(), (C if e.ControlDown() else 0) | (S if e.ShiftDown() else 0) | (A if e.AltDown() else 0)
        try:
            if k == wx.WXK_ESCAPE:
                s.EndModal(wx.ID_CANCEL)
            elif k in (0, wx.WXK_NONE) or not s.aplica(k, m):        # tastă trimisă ca text: vine apoi ca EVT_CHAR
                e.Skip()
        except Exception as x:
            eroare(s, x)

    def aplica(s, k, m):
        f = wx.Window.FindFocus()
        if f is not s.l and f is not s.t:
            return False
        t = f is s.t
        plus, minus = k in (ord('+'), ord('='), wx.WXK_NUMPAD_ADD), k in (ord('-'), wx.WXK_NUMPAD_SUBTRACT)
        if (plus or minus) and not m & (A | C):
            d = 1 if plus else -1
            s.timbru('volum', 5 * d) if t else s.volum(2 * d)
        elif m & (A | C):
            return False
        elif m == S:
            if k != ord('R'):
                return False
            s.centimetri()
        elif k in asc.CLAPE:
            s._jos(k)
        elif k == wx.WXK_SPACE:
            if t:
                s.timbru('pornit')
            elif k not in s.tinute:
                s.tinute[k] = 'pedala'
                s.M.ev(2, 64, 0, 1.)
        elif t and k == ord('M'):
            s.timbru('solo')
        elif t and k == wx.WXK_F4:
            s.timbru('volum')
        elif k == wx.WXK_F1:
            import ajutor
            ajutor.ajutorul_listei(s, 'Timbre' if t else 'Sunete', s.TASTE_T if t else s.TASTE)
        elif k == wx.WXK_F3:
            b, i = s.L[s.i]
            spune('%s, %s' % (NUME_TIP[s.tip], s.ed.poz(b, i)))
        elif k == wx.WXK_F4:
            spune(', '.join(s.claviaturi) or 'Nicio claviatură legată')
        elif k == wx.WXK_F5:
            if s.sc:
                ScalaAici(s).cere()
                s._randuri()
        elif k == wx.WXK_F6:
            TranspunereAici(s).cere()
        elif k in (wx.WXK_F7, wx.WXK_F8):
            s.comutator(k - wx.WXK_F7)
        elif k == wx.WXK_F9:
            s.ce_face_ribon()
        elif k in (ord('X'), ord('Z')):
            s.muta_octava(12 if k == ord('X') else -12)
        elif k in (ord('N'), ord('P')):
            s.alege(s.i + (1 if k == ord('N') else -1))
        elif k == ord('R'):
            s.schimba_ribon()
        elif k == ord('Q'):
            s.schimba_iesirea()
        else:
            return k < 256 and chr(k).isalnum()          # literele fără rost să nu sară prin listă
        return True

    def _car(s, e):
        t = chr(e.GetUnicodeKey()) if e.GetUnicodeKey() else ''
        try:
            if not (t and t.isprintable() and s.aplica(ord(t.upper()), S if t.isalpha() and t.isupper() else 0)):
                e.Skip()
            elif ord(t.upper()) in s.tinute:        # literă trimisă ca text: nu mai vine și ridicarea ei
                wx.CallLater(400, s._lasa, ord(t.upper()))
        except Exception as x:
            eroare(s, x)


def canta(parinte, ed, L, i, tip, volum=None):
    d = CantatKronos(parinte, ed, L, i, tip, volum)
    try:
        d.ShowModal()
    finally:
        d.inchide()
        d.Destroy()
        scrie_setari()
