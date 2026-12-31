"""Tabul Compară (Kronos): ce diferă între setul deschis și alt set, și ce iei din el.

Compararea se face pe locuri (U-A 012 cu U-A 012), deci are rost între două variante ale aceluiași set.
Ce iei se pune pe același loc. Sample-urile nu se copiază: dacă un program cere unul care nu e în setul deschis, trebuie adus din „Adu din alt set”."""
import collections, difflib
import wx
import efecte as ef, kronos_edit as ke, kronos_global as kg, kronos_lib as kl, kronos_trimite as kt
from comun import *
from comun import C

GRUPE = ['Tot', 'Set list-uri', 'Combi-uri', 'Programe', 'Global']
CE = {'lista': 1, 'combi': 2, 'prog': 3, 'global': 4}
SCALA = {'combi': 4793, 'prog': 2569}
SW = {'combi': kl.C_SW1, 'prog': kl.P_SW1}
FEL = {'combi': 'combi', 'prog': 'program'}


def obiect(ed, tip, b, i):
    """Octeții sunetului. La programele HD-1 doar cei folosiți: restul până la 4960 e umplutură și poate fi oricum."""
    o, z = ed._off(tip, b, i)
    return bytes(ed.d[o:o + (kt.HD1 if tip == 'prog' and not ed.p.is_exi_bank(b) else z)])


def deosebiri(ed, alt, tip, b, i, amanunte=False):
    """Pe scurt, sau cu valori (aici, acolo): ce diferă la un sunet care e în ambele seturi."""
    x, y = obiect(ed, tip, b, i), obiect(alt, tip, b, i)
    D = {j for j in range(len(x)) if x[j] != y[j]}
    out, stiute = [], set()

    def grup(nume, L, valori=None):
        L = set(L) & D
        if L:
            stiute.update(L)
            out.append(nume if not amanunte or valori is None else '%s: %s' % (nume, valori()))
    grup('numele', range(24), lambda: 'aici %s, acolo %s' % (ed.nume(tip, b, i), alt.nume(tip, b, i)))
    grup('butoanele SW1 și SW2', (SW[tip], SW[tip] + 1))
    grup('scala', (SCALA[tip], SCALA[tip] + 1))

    def efecte():
        a, c = ({k: ef.nume(t) + (' pornit ' if p else ' oprit ') + '%d' % n for k, t, p, n in ef.efecte(bytearray(r))} for r in (x, y))
        T = ['%s, aici %s, acolo %s' % (ef.LOC[k], a.get(k, 'nimic'), c.get(k, 'nimic')) for k in range(16) if a.get(k) != c.get(k)]
        return '; '.join(T) or 'alte setări în ele'
    grup('efectele', range(24, ef.SFARSIT), efecte)
    if tip == 'combi':
        Q = [kl.TIMBRES + t * kl.TIMBRE_SIZE for t in range(16)]
        T = [(ed.timbru(b, i, t), alt.timbru(b, i, t)) for t in range(16)]

        def camp(nume, chei, spune_v):
            grup(nume, [q + ke.CAMPURI[k][0] for q in Q for k in chei], lambda: ', '.join('timbrul %d, aici %s, acolo %s' % (t + 1, spune_v(ed, a), spune_v(alt, c)) for t, (a, c) in enumerate(T) if any(a[k] != c[k] for k in chei)) or 'mici diferențe')

        def prog(e, v):
            pb = kl.ID_PB.get(v['banca'])
            return e.nume('prog', pb, v['program']) if pb in e.p.pidx else 'GM %d' % v['program']
        camp('programele timbrelor', ('banca', 'program'), prog)
        camp('volumele timbrelor', ('volum',), lambda e, v: v['volum'])
        camp('transpunerea timbrelor', ('transpunere',), lambda e, v: v['transpunere'])
        camp('cât merge spre efecte', ('send1', 'send2'), lambda e, v: '%d și %d' % (v['send1'], v['send2']))
        camp('timbre pornite sau pe mut', ('stare', 'canal', 'mut', 'scala_prog'), lambda e, v: 'oprit' if not v['stare'] else 'mut' if v['mut'] else 'pornit')
    else:
        grup('sample-urile', range(kl.ZONE0, kl.ZONE0 + 2 * kl.OSC_STRIDE) if x[kl.OSCMODE] & 7 != 3 else ())
    if D - stiute:
        out.append('alte setări')
    return out


def diferente(ed, alt, progres=lambda p: None):
    """[dict(ce, text, ia)]. ia: ce se copiază din celălalt set; None dacă e doar aici."""
    out = []
    add = lambda ce, text, ia=None, **k: out.append(dict(ce=ce, text=text, ia=ia, **k))
    # set list-uri
    for L in range(min(ed.nr_liste, alt.nr_liste)):
        a, c = ed.lista_bloc(L)[0], alt.lista_bloc(L)[0]
        if a == c:
            continue
        nume = '%s' % (ed.lista_nume(L) or alt.lista_nume(L) or 'Set list-ul %d' % L)
        X, Y = ([None if e.slot_gol(L, i) else (e.slot_nume(L, i), e.slot_tinta(L, i)) for i in range(ke.SLOTURI)] for e in (ed, alt))
        if ed.lista_nume(L) != alt.lista_nume(L):
            add('lista', 'Set list-ul %d: numele aici e %s, acolo %s' % (L, ed.lista_nume(L) or 'gol', alt.lista_nume(L) or 'gol'), ('nume_lista', L))
        if not any(X) and any(Y):
            add('lista', '%s: aici e gol, acolo are %d sloturi' % (nume, sum(y is not None for y in Y)), ('lista', L))
            continue
        nx, ny = collections.Counter(filter(None, X)), collections.Counter(filter(None, Y))
        doar_y, doar_x = ny - nx, nx - ny
        for i, y in enumerate(Y):
            if y and doar_y[y] > 0:
                doar_y[y] -= 1
                add('lista', '%s: doar acolo, pe slotul %d, %s' % (nume, i, y[0]), ('slot', L, i))
        for i, x in enumerate(X):
            if x and doar_x[x] > 0:
                doar_x[x] -= 1
                add('lista', '%s: doar aici, pe slotul %d, %s' % (nume, i, x[0]))
        # ce e în ambele, dar în altă ordine
        comune = nx & ny

        def pastreaza(Z):
            r, out2 = collections.Counter(comune), []
            for i, z in enumerate(Z):
                if z and r[z] > 0:
                    r[z] -= 1
                    out2.append((z, i))
            return out2
        px, py = pastreaza(X), pastreaza(Y)
        if [z for z, _ in px] != [z for z, _ in py]:
            m = difflib.SequenceMatcher(None, [z for z, _ in px], [z for z, _ in py], False)
            loc = collections.defaultdict(list)
            for op, i1, i2, _, _ in m.get_opcodes():
                if op != 'equal':
                    for z, i in px[i1:i2]:
                        loc[z].append(i)
            mut = []
            for op, _, _, j1, j2 in m.get_opcodes():
                if op != 'equal':
                    mut += ['%s, aici pe %d, acolo pe %d' % (z[0], loc[z].pop(0), j) for z, j in py[j1:j2] if loc[z]]
            add('lista', '%s: altă ordine. %s%s' % (nume, '; '.join(mut[:3]), ' și încă %d' % (len(mut) - 3) if len(mut) > 3 else ''), ('lista', L), amanunte=mut)
        rx, ry = collections.defaultdict(list), collections.defaultdict(list)
        for z, i in px:
            rx[z].append(i)
        for z, i in py:
            ry[z].append(i)
        for z in rx:
            for i, j in zip(rx[z], ry[z]):
                if ed.slot_rec(L, i) != alt.slot_rec(L, j):
                    add('lista', '%s: %s, slotul %d, are alte setări de slot' % (nume, z[0], i), ('setari_slot', L, i, j))
    progres(30)
    # sunete
    for n, tip in enumerate(('combi', 'prog')):
        A = ed.p.combi_banks() if tip == 'combi' else ed.p.prog_banks()
        B = alt.p.combi_banks() if tip == 'combi' else alt.p.prog_banks()
        doar_sw = []
        for b in A:
            if b not in B:
                add(tip, 'Banca %s de %se e doar aici' % (b.replace('-', ''), FEL[tip] + ('-uri' if tip == 'combi' else '')))
                continue
            for i in range(min(ed.locuri(tip, b), alt.locuri(tip, b))):
                x, y = obiect(ed, tip, b, i), obiect(alt, tip, b, i)
                if x == y:
                    continue
                ga, gb = ed.e_gol(tip, b, i), alt.e_gol(tip, b, i)
                if ga and gb:
                    continue
                loc = '%s %03d' % (b.replace('-', ''), i)
                ia = 'sunet', [(tip, b, i)]
                if ga:
                    add(tip, 'Doar acolo, %s, %s' % (alt.nume(tip, b, i), loc), ia)
                elif gb:
                    add(tip, 'Doar aici, %s, %s' % (ed.nume(tip, b, i), loc))
                elif ed.nume(tip, b, i) != alt.nume(tip, b, i):
                    add(tip, '%s, aici %s, acolo %s' % (loc, ed.nume(tip, b, i), alt.nume(tip, b, i)), ia)
                else:
                    s = SW[tip]
                    if x[:s] == y[:s] and x[s + 2:] == y[s + 2:]:
                        doar_sw.append((tip, b, i))
                    else:
                        add(tip, '%s, %s, diferă %s' % (ed.nume(tip, b, i), loc, ', '.join(deosebiri(ed, alt, tip, b, i))), ia)
        if doar_sw:
            add(tip, 'La %d de %s diferă doar butoanele SW1 și SW2' % (len(doar_sw), 'combi-uri' if tip == 'combi' else 'programe'), ('sunet', doar_sw), amanunte=[ed.nume(*x) for x in doar_sw])
        progres(60 + 30 * n)
    if ed.glob is not None and alt.glob is not None:
        for k, c in kg.CAMP.items():
            x, y = kg.citeste(ed, k), kg.citeste(alt, k)
            if x != y:
                g = next(g for g, L in kg.GRUPE if any(z[0] == k for z in L))
                add('global', '%s, %s: aici %s, acolo %s' % (g, c[1], kg.spus(k, x), kg.spus(k, y)), ('global', k, y))
    progres(100)
    return out


def lipsesc(ed, alt, D):
    """Sunetele de care e nevoie ca ce iei să cânte la fel și care aici sunt goale sau sunt altele."""
    iau, nevoie = set(), set()
    for x in D:
        ia = x['ia']
        if ia[0] == 'sunet':
            iau.update(ia[1])
        elif ia[0] in ('slot', 'lista'):
            for i in [ia[2]] if ia[0] == 'slot' else range(ke.SLOTURI):
                t = None if alt.slot_gol(ia[1], i) else alt.slot_tinta(ia[1], i)
                if t:
                    nevoie.add(t)
    bun = lambda t: t[1] in (alt.p.pidx if t[0] == 'prog' else alt.p.cidx) and t[2] < alt.locuri(*t[:2])
    toate = kt.cu_ce_foloseste(alt, [t for t in iau | nevoie if bun(t)])
    are = lambda t: t[1] in (ed.p.pidx if t[0] == 'prog' else ed.p.cidx) and t[2] < ed.locuri(*t[:2])
    return [t for t in toate if t not in iau and not alt.e_gol(*t) and (not are(t) or ed.nume(*t) != alt.nume(*t))]


def ia(ed, alt, D, in_plus=()):
    """Copiază din alt în ed, ca o singură schimbare. Întâi verifică tot, apoi scrie."""
    S = list(dict.fromkeys([t for x in D if x['ia'][0] == 'sunet' for t in x['ia'][1]] + list(in_plus)))
    for t in S:
        nume = alt.nume(*t)
        if t[1] not in (ed.p.pidx if t[0] == 'prog' else ed.p.cidx) or t[2] >= ed.locuri(*t[:2]) or t[0] == 'prog' and ed.p.is_exi_bank(t[1]) != alt.p.is_exi_bank(t[1]):
            raise ValueError('Banca %s e de alt fel în setul deschis, deci %s nu se poate pune pe același loc. Ia-l din Adu din alt set.' % (t[1].replace('-', ''), nume))
        if t[0] == 'prog':
            for m in alt.k.ms_program(t[1], t[2])[0]:
                if ed.k.U != alt.k.U or ed.ss.idx.get(m) != alt.ss.idx.get(m) or alt.ss.has(m) and not ed.ss.has(m):
                    raise ValueError('%s are sample-uri care nu sunt în setul deschis. Ia-l din tabul Adu din alt set, că acolo vin și sample-urile. Nu am schimbat nimic.' % nume)
    with ed.actiune('ce ai luat din alt set'):
        for t in S:
            ed._w(ed._off(*t)[0], obiect(alt, *t))
        for x in D:
            v = x['ia']
            if v[0] == 'lista':
                a, c = alt.lista_bloc(v[1])
                ed._w(ed._lista(v[1]), a)
                if ed.sdb:
                    ed._w(ed._sdb_nume(v[1]), c or b''.join(n.encode('latin1').ljust(24, b'\0') for n in [alt.lista_nume(v[1])] + [alt.slot_nume(v[1], i) for i in range(ke.SLOTURI)]))
            elif v[0] == 'nume_lista':
                n = alt.d[alt._lista(v[1]):alt._lista(v[1]) + 24]
                ed._w(ed._lista(v[1]), n)
                if ed.sdb:
                    ed._w(ed._sdb_nume(v[1]), n)
            elif v[0] == 'setari_slot':
                ed._w(ed._slot(v[1], v[2]), alt.slot_rec(v[1], v[3]))
            elif v[0] == 'global':
                _, _, o, bit, n, _ = kg.CAMP[v[1]]
                m = (1 << n) - 1
                ed._w(ed.glob + o, bytes((ed.d[ed.glob + o] & ~(m << bit) & 255 | (v[2] & m) << bit,)))
        intregi = {x['ia'][1] for x in D if x['ia'][0] == 'lista'}
        sloturi = collections.defaultdict(list)
        for x in D:
            if x['ia'][0] == 'slot' and x['ia'][1] not in intregi:
                sloturi[x['ia'][1]].append(x['ia'][2])
        for L, I in sloturi.items():
            R = ed._toate(L)
            for i in sorted(I):                     # pe locul lui; ce era acolo se împinge în jos
                r = alt.slot_rec(L, i)
                if ed_gol(ed, R[i]):
                    R[i] = r
                    continue
                k = next((j for j in range(i, len(R)) if ed_gol(ed, R[j])), None)
                if k is None:
                    raise ValueError('În %s nu mai e niciun slot liber.' % (ed.lista_nume(L) or 'set list'))
                R.pop(k)
                R.insert(i, r)
            ed._rescrie(L, R)
    return len(S)


def ed_gol(ed, r):
    return r == ed.gol or not r[:24].strip(b' \0')


ORGA = '__kronos__'


class Compara(Pagina):
    def __init__(s, parinte, sec):
        super().__init__(parinte, sec)
        s.alt, s.D, s.V = None, [], []
        s.din = eticheta(s, s.b, 'Compar cu setul:', lambda: wx.Choice(s))
        s.din.Bind(wx.EVT_CHOICE, lambda e: s.uita())
        h = wx.BoxSizer(wx.HORIZONTAL)
        for t, f in (('Compară', s.compara), ('Alt set de pe calculator…', s.de_pe_disc)):
            x = wx.Button(s, label=t)
            x.Bind(wx.EVT_BUTTON, lambda e, f=f: s.sigur(f))
            h.Add(x, 0, wx.ALL, 4)
        s.b.Add(h)
        s.g = eticheta(s, s.b, 'Arată:', lambda: wx.Choice(s, choices=GRUPE))
        s.g.SetSelection(0)
        s.g.Bind(wx.EVT_CHOICE, lambda e: s.umple())
        s.l = eticheta(s, s.b, 'Diferențe:', lambda: ListaSimpla(s), 1)
        s.comenzi(s.l, [('Spune amănunte', 'Enter', (0, wx.WXK_RETURN), s.amanunte),
                        ('Ia în setul deschis ce e ales', 'Ctrl+I', (C, ord('I')), s.ia),
                        ('Ascultă pe cel din celălalt set', 'Ctrl+L', (C, ord('L')), s.asculta)], ('Ia în setul deschis ce e ales',))
        s.taste[s.l][(C, ord('A'))] = lambda: s.l.alege(range(s.l.GetItemCount()), s.l.GetFocusedItem())
        s.in_plus = []

    def goleste(s):
        super().goleste()
        s.uita()

    def uita(s):
        s.alt, s.D, s.V = None, [], []
        s.l.DeleteAllItems()

    def reincarca(s):
        """Când setul s-a schimbat, compar din nou, dacă aveam cu ce."""
        s.S = ([] if s.sec.live else [dict(id=ORGA, nume='Ce e acum în Kronos')]) + [x for x in s.sec.seturi() + s.in_plus if not same(x['id'], s.ed.id)]
        v = s.din.GetStringSelection()
        s.din.Set([x['nume'] for x in s.S])
        if v and s.din.FindString(v) >= 0:
            s.din.SetStringSelection(v)
            if s.alt:
                s._arata_diferente(s.l.GetFocusedItem())
        elif s.S:
            s.din.SetSelection(0)
            s.uita()

    def de_pe_disc(s):
        d = wx.FileDialog(s, 'Alege fișierul PCG al setului', wildcard='Set Kronos (*.PCG)|*.PCG;*.pcg', style=wx.FD_OPEN | wx.FD_FILE_MUST_EXIST)
        p = d.GetPath() if d.ShowModal() == wx.ID_OK else None
        d.Destroy()
        if not p:
            return
        if same(p, s.ed.id):
            raise ValueError('Acesta e chiar setul deschis.')
        s.in_plus = [x for x in s.in_plus if not same(x['id'], p)] + [dict(id=p, nume='%s, din %s' % (os.path.splitext(os.path.basename(p))[0], os.path.basename(os.path.dirname(p))))]
        s.reincarca()
        s.din.SetSelection(next(i for i, x in enumerate(s.S) if same(x['id'], p)))
        s.compara()

    def compara(s):
        if s.din.GetSelection() < 0:
            raise ValueError('Nu am alt set cu care să compar. Apasă Alt set de pe calculator.')
        s.uita()
        sid = s.S[s.din.GetSelection()]['id']
        s.alt = s.sec.citeste_orga() if sid == ORGA else lucreaza(s, 'Deschid celălalt set', lambda p: s.sec.Editor(sid, p))
        if not s.alt:
            return
        s._arata_diferente()
        s.l.SetFocus()
        n = {k: sum(x['ce'] == k for x in s.D) for k in CE}
        spune('Nicio diferență' if not s.D else '%d rânduri: %s' % (len(s.D), ', '.join('%d la %s' % (v, GRUPE[CE[k]]) for k, v in n.items() if v)))

    def _arata_diferente(s, focus=0):
        s.D = lucreaza(s, 'Compar', lambda p: diferente(s.ed, s.alt, p))
        s.umple(focus)

    def umple(s, focus=0):
        g = s.g.GetSelection()
        s.V = [x for x in s.D if not g or CE[x['ce']] == g]
        if not s.alt:
            return
        s.l.pune([(x['text'],) for x in s.V] or [('Nicio diferență',)], max(0, min(focus, len(s.V) - 1)))

    def alesi(s):
        if not s.alt:
            raise ValueError('Întâi apasă Compară.')
        L = [s.V[i] for i in s.l.alese() if i < len(s.V)]
        if not L:
            raise ValueError('Nu e nicio diferență aici.')
        return L

    def amanunte(s):
        x = s.alesi()[0]
        if x.get('amanunte'):
            arata_lista(s, 'Amănunte', x['amanunte'])
            return
        if x['ia'] and x['ia'][0] == 'sunet':
            t = x['ia'][1][0]
            if not s.ed.e_gol(*t) and s.ed.nume(*t) == s.alt.nume(*t):
                arata_lista(s, 'Amănunte', deosebiri(s.ed, s.alt, *t, amanunte=True))
                return
        spune(x['text'])

    def asculta(s):
        from pagini import asculta_sunet
        x = s.alesi()[0]
        if not x['ia'] or x['ia'][0] not in ('sunet', 'slot'):
            raise ValueError('Aici nu am ce asculta din celălalt set.')
        t = x['ia'][1][0] if x['ia'][0] == 'sunet' else s.alt.slot_tinta(*x['ia'][1:])
        asculta_sunet(s, s.alt, *t)

    def ia(s):
        L = s.alesi()
        D = [x for x in L if x['ia']]
        if not D:
            raise ValueError('Asta e doar în setul deschis, nu am ce lua din celălalt.')
        plus = []
        N = lipsesc(s.ed, s.alt, D)
        if N:
            peste = [x for x in N if x[1] in (s.ed.p.pidx if x[0] == 'prog' else s.ed.p.cidx) and x[2] < s.ed.locuri(*x[:2]) and not s.ed.e_gol(*x)]
            t = 'Ce iei folosește încă %s, care aici lipsesc sau sunt altele: %s%s.' % (kt.spus(N), ', '.join(s.alt.nume(*x) for x in N[:4]), ' și altele' if len(N) > 4 else '')
            if peste:
                t += ' Pe locurile lor aici sunt %s%s, care s-ar pierde.' % (', '.join(s.ed.nume(*x) for x in peste[:4]), ' și altele' if len(peste) > 4 else '')
            r = intreaba(s, t + ' Le iau și pe ele?', 'Da, ia-le', 'Nu, doar ce am ales', True)
            if r is None:
                return
            plus = N if r else []
        i = s.l.GetFocusedItem()
        ia(s.ed, s.alt, D, plus)
        s.sec.schimbat(s)
        s._arata_diferente(i)
        spune('%s%s. Control Z anulează' % ('Luat' if len(D) == 1 else 'Luate %d' % len(D), ', %d erau doar aici' % (len(L) - len(D)) if len(L) > len(D) else ''))


def same(a, b):
    return os.path.normcase(os.path.abspath(a)) == os.path.normcase(os.path.abspath(b))
