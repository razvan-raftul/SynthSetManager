"""F9: ce face ribbon-ul la un program sau la un combi de Kronos: înălțimea în semitonuri, filtrul, volumul; la combi, și pe ce timbre merge.

HD-1 (Korg, Prog_HD-1.txt), pe fiecare oscilator: semitonurile la 3028; filtrul și volumul au locuri de modulație (sursa, intensitatea), iar ribbon-ul e sursa 26.
Timbrul (CombiAndSongTimbreSet.txt): octetul 32, bitul 7. Programele EXi țin ribbon-ul altfel la fiecare motor, deci la ele se schimbă doar timbrul.
"""
import wx
import kronos_edit as ke, kronos_lib as kl
from comun import *
from comun import C

PAS, SURSA = 466, 26
INALT = 3028
FILTRE = ((3052, 3054), (3078, 3080))       # A și B, câte două locuri; intensitatea e octetul următor
VOLUM = 3143
TIP_FILTRU = 3036                           # 0 = un singur filtru
# octetul -> (SOC, SUB, PID) cu TYP 9 + oscilatorul
SYX = {INALT: (11, 0, 4), VOLUM: (15, 0, 3), VOLUM + 1: (15, 0, 4)}
for _f, _L in enumerate(FILTRE):
    for _j, _o in enumerate(_L):
        SYX[_o], SYX[_o + 1] = (13, _f + 1, 12 + 2 * _j), (13, _f + 1, 13 + 2 * _j)
CE = ('inalt', 'filtru', 'volum')
NUME = {'inalt': 'Înălțimea', 'filtru': 'Filtrul', 'volum': 'Volumul'}
LIMITA = {'inalt': 12, 'filtru': 99, 'volum': 99}
IMPLICIT = {'inalt': 2, 'filtru': 50, 'volum': 50}


def s8(v):
    return v - 256 if v > 127 else v


def osc(c):
    """De unde încep oscilatoarele pornite, față de primul."""
    return (0, PAS) if c[kl.OSCMODE] & 7 in (1, 5) else (0,)


def _locuri(c, d, ce):
    """Grupuri de locuri de modulație; în fiecare grup e nevoie de unul."""
    if ce == 'volum':
        return [(VOLUM + d,)]
    return [tuple(o + d for o in L) for L in FILTRE[:2 if c[TIP_FILTRU + d] & 3 else 1]]


def citeste(c, ce):
    """Cât face ribbon-ul: semitonuri, sau intensitatea -99 … 99. 0 = nu face."""
    for d in osc(c):
        if ce == 'inalt':
            v = s8(c[INALT + d])
        else:
            v = next((s8(c[o + 1]) for L in _locuri(c, d, ce) for o in L if c[o] == SURSA and c[o + 1]), 0)
        if v:
            return v
    return 0


def pune(c, ce, v):
    """Scrie în octeții programului. Ce e legat de altceva rămâne neatins; dacă nu e niciun loc liber, eroare."""
    puse = 0
    for d in osc(c):
        if ce == 'inalt':
            c[INALT + d] = v & 255
            puse += 1
            continue
        for L in _locuri(c, d, ce):
            ale = [o for o in L if c[o] == SURSA]
            liber = ale or [o for o in L if not c[o] or not c[o + 1]]
            if not v:
                for o in ale:
                    c[o] = c[o + 1] = 0
                puse += 1
            elif liber:
                for o in ale[1:]:
                    c[o] = c[o + 1] = 0
                c[liber[0]], c[liber[0] + 1] = SURSA, v & 255
                puse += 1
    if not puse:
        raise ValueError('%s acestui program e legat deja de altceva, de exemplu de cât de tare apeși. Nu pun ribbon-ul peste.' % NUME[ce])


def spus(ce, v):
    if not v:
        return '%s: %s' % (NUME[ce], 'oprită' if ce == 'inalt' else 'oprit')
    if ce == 'inalt':
        return 'Înălțimea: %s' % ('un semiton' if abs(v) == 1 else '%d semitonuri' % abs(v)) + (', invers' if v < 0 else '')
    return '%s: %d%s' % (NUME[ce], abs(v), ', invers' if v < 0 else '')


def scurt(c):
    L = [spus(k, v) for k in CE for v in (citeste(c, k),) if v]
    return ', '.join(x[0].lower() + x[1:] for x in L) or 'nu face nimic'


def parametri(a, b):
    """[(TYP, SOC, SUB, PID, valoarea)] ca programul a să devină b, sau None dacă diferă și altceva."""
    L, rest = [], bytearray(a)
    for n in (0, 1):
        for o, (soc, sub, pid) in SYX.items():
            q = o + n * PAS
            if a[q] != b[q]:
                L.append((9 + n, soc, sub, pid, s8(b[q])))      # sursele sunt sub 128, deci semnul nu le atinge
                rest[q] = b[q]
    return L if rest == b else None


def oprite(ed):
    """Programele HD-1 la care ribbon-ul nu schimbă înălțimea."""
    out = []
    for b in ed.p.prog_banks():
        if ed.p.is_exi_bank(b):
            continue
        for i in range(ed.locuri('prog', b)):
            if ed.e_gol('prog', b, i):
                continue
            o, n = ed._off('prog', b, i)
            c = ed.d[o:o + n]
            if c[kl.OSCMODE] & 7 in (0, 1) and not citeste(c, 'inalt') and not any(c[3016 + d] == SURSA and c[3017 + d] for d in osc(c)):
                out.append((b, i))
    return out


TASTE_F = [('Mai mult', 'Dreapta', (0, wx.WXK_RIGHT), lambda s: s.mai(1)),
           ('Mai puțin; sub zero merge invers', 'Stânga', (0, wx.WXK_LEFT), lambda s: s.mai(-1)),
           ('Mai mult cu 10', 'Ctrl+Dreapta', (C, wx.WXK_RIGHT), lambda s: s.mai(10)),
           ('Mai puțin cu 10', 'Ctrl+Stânga', (C, wx.WXK_LEFT), lambda s: s.mai(-10)),
           ('Oprește sau pornește', 'Spațiu', (0, wx.WXK_SPACE), lambda s: s.comuta()),
           ('Scrie numărul…', 'Enter', (0, wx.WXK_RETURN), lambda s: s.scrie()),
           ('Anulează', 'Ctrl+Z', (C, ord('Z')), lambda s: s.istoric(False)),
           ('Refă', 'Ctrl+Y', (C, ord('Y')), lambda s: s.istoric(True))]
TASTE_T = [('Ribbon-ul merge sau nu pe timbrul acesta', 'Spațiu', (0, wx.WXK_SPACE), lambda s: s.timbrul()),
           ('Doar pe timbrul acesta, pe celelalte nu', 'D', (0, ord('D')), lambda s: s.doar()),
           ('Pe toate timbrele', 'T', (0, ord('T')), lambda s: s.toate_timbrele()),
           ('Anulează', 'Ctrl+Z', (C, ord('Z')), lambda s: s.istoric(False)),
           ('Refă', 'Ctrl+Y', (C, ord('Y')), lambda s: s.istoric(True))]


class Ribbon(Fereastra):
    sectiune_ajutor = 'k_ribbon'

    def __init__(s, parinte, cadru, ed, sunet, urmareste=False, timbru=None):
        super().__init__(parinte, 'Ribbon', (600, 520))
        s.cadru, s.ed, s.urmareste = cadru, ed, urmareste
        s.taste, s._ceas, s.fara_sunet, s.peste_tot, s.era = {}, None, False, set(), {}
        s.T = []
        f = lambda T: [(t, sc, k, (lambda x=x: x(s))) for t, sc, k, x in T]
        s.lt = None
        if sunet[0] == 'combi':
            s.lt = eticheta(s, s.b, 'Timbre:', lambda: ListaSimpla(s, multi=False), 1)
            s.comenzi(s.lt, f(TASTE_T), ('-',))
            s.lt.Bind(wx.EVT_CHAR, lambda e: s._litera(e, s.lt))
            s.lt.Bind(wx.EVT_LIST_ITEM_FOCUSED, lambda e: (e.Skip(), s.randuri()))
        s.lf = eticheta(s, s.b, 'Ce face ribbon-ul:', lambda: ListaSimpla(s, multi=False), 1)
        s.comenzi(s.lf, f(TASTE_F), ('-',))
        s.lf.Bind(wx.EVT_LIST_ITEM_FOCUSED, lambda e: (e.Skip(), s.randuri()))
        s.butoane(('Toate programele care îl au oprit, pe 2 semitonuri…', s.tot_setul), ('Închide', None))
        s.Bind(wx.EVT_CHAR_HOOK, s._tasta)
        s.incarca(sunet)
        if s.lt and timbru in s.T:
            s.randuri(s.T.index(timbru))
        s.leaga()
        (s.lt or s.lf).SetFocus()

    comenzi, cu_f1, sigur, _tasta = Pagina.comenzi, Pagina.cu_f1, Pagina.sigur, Pagina._tasta

    def _litera(s, e, l):
        k = e.GetUnicodeKey()
        f = s.taste[l].get((0, k - 32 if 97 <= k <= 122 else k)) if not e.ControlDown() and not e.AltDown() and chr(k).isalpha() else None
        s.sigur(f) if f else e.Skip()

    def titlu(s):
        s.cadru.titlu()

    def incarca(s, sunet):
        s.sunet, s.inceput = sunet, len(s.ed._istoric)
        s.o, s.z = s.ed._off(*sunet)
        s.SetTitle('Ribbon-ul din ' + s.ed.nume(*sunet))
        s.randuri(0)

    def arata(s):
        vechi, s.cadru.vie = s.cadru.vie, s
        try:
            s.ShowModal()
        finally:
            s.cadru.vie = vechi
            s.suna()
            s.ed.sunat = None
        s.Destroy()

    # --- ce se aude pe Kronos
    def leaga(s):
        k = s.cadru.cauta_kronos()
        try:
            s.canta = bool(k) and k.performanta() == s.sunet
            if s.canta:
                k.afla_modul()
        except Exception:
            s.canta = False
        s.trimis = s.octeti()

    def alt_sunet(s, v):
        """Ai schimbat sunetul pe Kronos cât fereastra e deschisă."""
        if s.urmareste and v != s.sunet and v[0] == s.sunet[0] and v[1] in (s.ed.p.pidx if v[0] == 'prog' else s.ed.p.cidx) and not s.ed.e_gol(*v):
            s.incarca(v)
        s.canta, s.fara_sunet, s.ed.sunat = v == s.sunet, False, None
        s.trimis = s.octeti()

    def octeti(s):
        return bytes(s.ed.d[s.o:s.o + s.z])

    def suna(s):
        if s._ceas:
            s._ceas.Stop()
            s._ceas = None
        k, nou = s.cadru.kronos, s.octeti()
        if not k or not s.canta or nou == s.trimis:
            s.trimis = nou
            return
        ok = False
        try:
            if s.sunet[0] == 'prog':
                L = parametri(s.trimis, nou)
            else:
                q = lambda c, t: c[kl.TIMBRES + t * kl.TIMBRE_SIZE:kl.TIMBRES + (t + 1) * kl.TIMBRE_SIZE]
                L = [(4, t, 0, pid, v) for t in range(16) for pid, v in ke.timbru_diferente(q(s.trimis, t), q(nou, t)) or ()]
                if any(ke.timbru_diferente(q(s.trimis, t), q(nou, t)) is None for t in range(16)) or any(pid in (8, 9) for _, _, _, pid, _ in L):
                    L = None
            if k.mod == s.sunet[0] and not k._slot and L is not None:
                with k._lacat:
                    for typ, soc, sub, pid, v in L:
                        k.param(typ, soc, sub, pid, 0, v)
                ok = True
            elif not s.fara_sunet:
                D = [j for j, (x, y) in enumerate(zip(s.trimis, nou)) if x != y]

                def f(c):
                    for j in D:
                        c[j] = nou[j]
                ok = k.pe_slot(*s.sunet, f, doar_tampon=True)
        except Exception as e:
            if not isinstance(e, ValueError):
                noteaza_eroarea()
        if ok:
            s.trimis = nou
            s.cadru.bip()
        else:
            s.fara_sunet, s.ed.sunat = True, None
            if getattr(s.ed, 'live', False):
                s.ed.reincarca_sunetul()

    def schimbat(s, text, tot=False):
        if s.canta and not s.fara_sunet and getattr(s.ed, 'live', False):
            s.ed.sunat = s.sunet
        s.cadru.set_schimbat()
        if s._ceas:
            s._ceas.Stop()
        s._ceas = wx.CallLater(80, s.suna)
        s.randuri(tot=tot)
        spune(text)

    def istoric(s, refa):
        if not refa and len(s.ed._istoric) <= s.inceput:
            return spune('Nimic de anulat aici')
        e = s.ed.refa() if refa else s.ed.anuleaza()
        if e:
            s.schimbat('%s: %s' % ('Refăcut' if refa else 'Anulat', e), True)
        else:
            spune('Nimic de refăcut')

    # --- listele
    def program(s, t=None):
        """(banca, numărul) programului la care se umblă, sau None."""
        if s.sunet[0] == 'prog':
            return s.sunet[1:]
        v = s.ed.timbru(*s.sunet[1:], s.t if t is None else t)
        b = kl.ID_PB.get(v['banca'])
        return (b, v['program']) if b in s.ed.p.pidx and not s.ed.e_gol('prog', b, v['program']) else None

    def octeti_p(s, p):
        o, n = s.ed._off('prog', *p)
        return bytearray(s.ed.d[o:o + n])

    @property
    def t(s):
        i = s.lt.GetFocusedItem() if s.lt else 0
        return s.T[max(0, min(i, len(s.T) - 1))] if s.T else 0

    def rand_t(s, t):
        v, p = s.ed.timbru(*s.sunet[1:], t), s.program(t)
        r = '%d, %s' % (t + 1, s.ed.nume('prog', *p) if p else 'program din afara setului')
        if not v['ribbon']:
            return r + ', fără ribbon'
        if p and s.ed.p.is_exi_bank(p[0]):
            return r + ', cu ribbon'
        return r + ', ' + (scurt(s.octeti_p(p)) if p else 'cu ribbon')

    def randuri(s, focus=None, tot=False):
        L = []
        if s.lt:
            b, i = s.sunet[1:]
            s.T = [t for t in range(16) if s.ed.timbru(b, i, t)['stare']]
            L.append((s.lt, [s.rand_t(t) for t in s.T] or ['Niciun timbru pornit']))
            if focus is not None:
                s.lt.pune([(r,) for r in L[0][1]], focus)
        p = s.program() if s.T or not s.lt else None
        if not p:
            F = ['Programul nu e în set']
        elif s.ed.p.is_exi_bank(p[0]):
            F = ['Program EXi: semitonurile se schimbă doar pe Kronos']
        else:
            F = [spus(k, citeste(s.octeti_p(p), k)) for k in CE]
        L.append((s.lf, F))
        for l, R in L:
            if l.GetItemCount() != len(R) or l is s.lf and focus is not None:
                l.pune([(r,) for r in R], 0 if focus is not None else min(max(0, l.GetFocusedItem()), len(R) - 1))
                continue
            for j, r in enumerate(R):
                if (tot or j != l.GetFocusedItem() or not l.HasFocus()) and l.GetString(j) != r:
                    l.SetString(j, r)

    # --- programul
    def _al_cui(s):
        """Programul de schimbat. La combi, dacă îl folosesc și alte combi-uri, întreabă: peste tot sau pe o copie."""
        p = s.program() if s.T or not s.lt else None
        if not p:
            raise ValueError('Programul nu e în set.')
        if s.ed.p.is_exi_bank(p[0]):
            raise ValueError('La programele EXi, ce face ribbon-ul se schimbă doar pe Kronos. De aici îl poți opri pe timbru, cu Spațiu în lista Timbre.')
        if not s.lt or p in s.peste_tot:
            return p, False
        alte = {(x[1], x[2]) for x in s.ed._indexuri().get(('prog',) + p, []) if x[0] == 'timbru'} - {tuple(s.sunet[1:])}
        if not alte:
            return p, False
        r = intreaba(s, 'Programul %s e folosit și în %s. Schimb programul peste tot, sau fac o copie doar pentru combi-ul acesta?' % (
            s.ed.nume('prog', *p), 'alt combi' if len(alte) == 1 else 'alte %d combi-uri' % len(alte)), 'Peste tot', 'Fac o copie', True)
        if r is None:
            return None, False
        if r:
            s.peste_tot.add(p)
        return p, not r

    def _pune(s, ce, v, contopeste=False):
        p, copie = s._al_cui()
        if not p:
            return
        c = s.octeti_p(p)
        pune(c, ce, v)
        et = 'ribbon-ul'
        if copie:
            with s.ed.actiune(et):
                n = s.ed.copie_program(*p)
                s.ed._w(s.ed._off('prog', *n)[0], bytes(c))
                b, i = s.sunet[1:]
                for t in range(16):             # același program pus pe mai multe timbre: toate trec pe copie
                    if s.program(t) == p and s.ed.timbru(b, i, t)['stare']:
                        s.ed._w(s.ed._tq(b, i, t), bytes((n[1], kl.PB_ID[n[0]])))
            s.ed._ms = None
            s.schimbat('%s. Copia e în %s' % (spus(ce, v), s.ed.poz(*n)), True)
            return
        s.ed.pune_octeti(et, s.ed._off('prog', *p)[0], bytes(c), contopeste)
        s.schimbat(spus(ce, v))

    def _ce(s):
        return CE[max(0, min(s.lf.GetFocusedItem(), 2))]

    def _acum(s):
        p = s.program() if s.T or not s.lt else None
        return citeste(s.octeti_p(p), s._ce()) if p and not s.ed.p.is_exi_bank(p[0]) else 0

    def mai(s, d):
        ce = s._ce()
        s._pune(ce, max(-LIMITA[ce], min(LIMITA[ce], s._acum() + d)), True)

    def comuta(s):
        ce, v, p = s._ce(), s._acum(), s.program() if s.T or not s.lt else None
        if v:
            s.era[p, ce] = v
        s._pune(ce, 0 if v else s.era.get((p, ce), IMPLICIT[ce]))

    def scrie(s):
        ce = s._ce()
        v = s._acum()
        n = cere_numar(s, 'Semitonuri' if ce == 'inalt' else 'Cât de mult schimbă ' + NUME[ce].lower(), abs(v), 0, LIMITA[ce])
        if n is not None:
            s._pune(ce, -n if v < 0 else n)

    # --- timbrele
    def _timbre(s, V, text):
        b, i = s.sunet[1:]
        with s.ed.actiune('ribbon-ul pe timbre'):
            for t, da in V.items():
                s.ed.pune_camp(b, i, t, 'ribbon-ul pe timbre', ribbon=int(da))
        s.schimbat(text, len(V) > 1)

    def _are(s):
        if not s.T:
            raise ValueError('Combi-ul nu are niciun timbru pornit.')

    def timbrul(s):
        s._are()
        da = not s.ed.timbru(*s.sunet[1:], s.t)['ribbon']
        s._timbre({s.t: da}, 'Cu ribbon' if da else 'Fără ribbon')

    def doar(s):
        s._are()
        s._timbre({t: t == s.t for t in s.T}, 'Doar pe timbrul %d' % (s.t + 1))

    def toate_timbrele(s):
        s._are()
        s._timbre({t: True for t in s.T}, 'Pe toate timbrele')

    # --- tot setul
    def tot_setul(s):
        L = oprite(s.ed)
        if not L:
            raise ValueError('Toate programele au deja semitonuri pe ribbon.')
        if not intreaba(s, '%s ribbon-ul oprit la înălțime. Îl pun pe 2 semitonuri? Control Z anulează tot.' % ('Un program are' if len(L) == 1 else '%d programe au' % len(L)), 'Pune', 'Renunță'):
            return
        with s.ed.actiune('ribbon-ul la toate programele'):
            for b, i in L:
                o, n = s.ed._off('prog', b, i)
                c = bytearray(s.ed.d[o:o + n])
                pune(c, 'inalt', 2)
                s.ed._w(o, bytes(c))
        s.schimbat('Un program schimbat' if len(L) == 1 else '%d programe schimbate' % len(L), True)
