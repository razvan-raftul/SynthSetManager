"""Pa4 și Pa3X: schimbarea unui ritm din set. Aceleași nume de funcții ca în pa5_ritm.py, ca tabul „Schimbă ritmul” să fie unul singur.

Cum e scris ritmul: vezi pa4_canta.py. Aflat în plus, pe 108 ritmuri (28 decembrie 2026):
  Clipurile sunt numerotate în ordinea în care apar prima dată în legături; elementele stau toate 15 (la formele vechi primele 11), cele goale nu au clipuri.
  Într-un CV: [câte, (felul clipului - 2, pista)…]; pornirea 09 7e 00 04 03 loc 00 00, oprirea 09 7e 00 02 04 loc; ce merge până la capăt nu are oprire.
  Evenimentele: timpul are bitul 7 pus pe toți octeții și lipsește când e 0; sfârșitul 09 2f 00 00.
  Clipul de tobe nu are coadă; celelalte au [acordul (locul din ORDINE), tonica]. Clipul de tobe nu se mută după acord, pe orice pistă ar sta.
  Octetul 27 din antetul elementului e legat de rol (3 la toate variațiunile), nu de lungime.
  KMP, sample de 16 biți neprelucrat: ff45 0000 0230 05, adresa de 9 ori, 00, adresa, adresa+n-1, adresa, adresa+n-1, 8 zerouri, numele 16, ID, fișierul, locul, rata, 3c.
  Trusa: 516 octeți, 128 de clape de 18, 80, 80+câte mostre în plus, mostrele de 30.
Scrierea NU e încercată pe o orgă adevărată.
"""
import base64, hashlib, struct, zlib
import numpy as np
import pa_lib as pl
from pa4_canta import _copii, _u16, evenimente, ORDINE
from pa5_ritm import ELEMENTE, TOBE, NOTE, MAX_MASURI, citeste_midi, citeste_wav, _intinde_rata, _masuri, PPQ, MASURA0

PISTE = ('Drum', 'Perc', 'Bass', 'Acc1', 'Acc2', 'Acc3', 'Acc4', 'Acc5')
_SF = b'\x09\x2f\0\0'
_CAP = zlib.decompress(base64.b64decode(
    'eNrNkDEKwkAQRd8iISAhS6JFIhbiCTTYCFHs9AQWtuspbJLaU4gHEUvvo73OuKSJXSo/Ozvz//7dGZaIFq4+VTA8J08udMXW8IB8coJN3e2J0PA/eMswtS4X3hZesn0CbNA4emv9thYzpqKSe1a1IwVTiBngqx/k0UtTopuTyEgKUuGjTKWVxDz1x546nGKs5li6WEp2VPvGIu1xSylm34lthBFHiXEcRLjDB6BpGKQ='))


# ----------------------------------------------------------------------------- octeți

def _timp(d):
    if not d:
        return b''
    o = [d & 0x7f | 0x80]
    d >>= 7
    while d:
        o.append(d & 0x7f | 0x80)
        d >>= 7
    return bytes(o[::-1])


def _scrie(lung, E, coada=b''):
    """(lungimea, [(timp, octeții)], coada) -> conținutul unui clip sau al unui CV"""
    o, u = bytearray(), 0
    for t, q in E:
        o += _timp(t - u) + q
        u = t
    o += _timp(lung - u) + _SF
    return struct.pack('>II', lung, len(o)) + bytes(o) + coada


def _bloc(t, c):
    return struct.pack('>II', t, len(c)) + c


class CV:
    def __init__(s, lung, E, locuri):
        s.lung, s.E, s.locuri = lung, E, locuri         # locuri: [[pista, clipul (tipul, octeții)]]

    def ferestre(s, k):
        """[(începutul, sfârșitul, clipul)] pe pista k"""
        out = []
        for loc, (p, c) in enumerate(s.locuri):
            if p == k:
                on = sorted(t for t, q in s.E if q[4:6] == bytes((3, loc)))
                off = sorted(t for t, q in s.E if q[4:6] == bytes((4, loc)))
                for i, a in enumerate(on):
                    b = min([t for t in off if t > a] + on[i + 1:i + 2] + [s.lung])
                    out.append((a, b, c))
        return sorted(out, key=lambda x: x[0])

    def pista(s, k):
        """Tot ce cântă pista, pus cap la cap: (tipul clipului, [(timp, octeții)], coada) sau None."""
        F = s.ferestre(k)
        if not F:
            return None
        E = []
        for i, (a, b, (t, c)) in enumerate(F):
            _, L, _ = evenimente(c)
            desc = {}
            for w, q in L:
                x = a + w
                if q[0] in (1, 0x0d) and x < b:
                    desc.setdefault((q[0] - 1, q[1]), []).append(q)
                elif q[0] in (0, 0x0c):
                    if not desc.get((q[0], q[1])):
                        continue
                    desc[(q[0], q[1])].pop()
                    x = min(x, b)
                elif x >= b:
                    continue
                E.append((x, i, q))
            E += [(b, i, bytes((f, n, 0xc0))) for (f, n), L in desc.items() for _ in L]
        E.sort(key=lambda e: (e[0], e[1]))              # sortarea ține ordinea din clip
        return F[0][2][0], [(t, q) for t, _, q in E], evenimente(F[0][2][1])[2]

    def scoate(s, k):
        harta, L = {}, []
        for loc, x in enumerate(s.locuri):
            if x[0] != k:
                harta[loc] = len(L)
                L.append(x)
        s.E = [(t, q[:5] + bytes((harta[q[5]],)) + q[6:] if q[4] in (3, 4) else q) for t, q in s.E if q[4] not in (3, 4) or q[5] in harta]
        s.locuri = L

    def pune(s, k, c):
        """Un singur clip pe pista k, de la capăt la capăt."""
        s.scoate(k)
        if len(s.locuri) > 126:
            raise ValueError('Elementul are prea multe bucăți.')
        i = next((i for i, (t, q) in enumerate(s.E) if t > 0), len(s.E))
        s.E.insert(i, (0, bytes((9, 0x7e, 0, 4, 3, len(s.locuri), 0, 0))))
        s.locuri.append([k, c])

    def intinde(s, lung, repeta):
        """Mai lung: o ia de la capăt sau rămâne liniște."""
        l0, E = s.lung, s.E
        merg = set()
        for t, q in E:
            (merg.add if q[4] == 3 else merg.discard)(q[5]) if q[4] in (3, 4) else None
        stop = lambda t: [(t, bytes((9, 0x7e, 0, 2, 4, l))) for l in sorted(merg)]
        out = list(E)
        if repeta and s.locuri:
            for a in range(l0, lung, l0):
                out += stop(a) + [(a + t, q) for t, q in E if a + t < lung]
        else:
            out += stop(l0)
        s.E, s.lung = out, lung


class Element:
    def __init__(s, c, legaturi, clipuri):
        C = _copii(c)
        s.t, s.info = C[0][0], bytearray(C[0][1])
        s.tsun, s.sun = C[1][0], bytearray(C[1][1])
        if s.tsun >> 24 != 2 or any(t != 0x03000008 for t, _ in C[2:]):
            raise ValueError('Ritmul are un format pe care nu îl știu.')
        s.cv, u = [], 0
        for _, x in C[2:]:
            lung, E, z = evenimente(x)
            n = z[0]
            s.cv.append(CV(lung, E, [[z[2 + 2 * i], clipuri[legaturi[u + i] - 1]] for i in range(n)]))
            u += n
        s.folosite = u

    @property
    def d(s):
        """De câte locuri se mută câmpurile din antet la forma veche."""
        return 1 if s.t >> 16 & 255 == 0 else 0

    @property
    def masura(s):
        m = s.info[1 + s.d]
        return (m >> 3) * MASURA0 >> (m & 7) or MASURA0

    def active(s):
        """CV-urile care cântă: cele cu ceva pe ele și cele cerute de tabelul de acorduri, dacă elementul e gol."""
        L = [c for c in s.cv if c.locuri]
        if not L:
            k = s.info[3 + s.d]
            L = [s.cv[k if k < len(s.cv) else 0]]
        return L

    @property
    def lung(s):
        return max([c.lung for c in s.cv if c.locuri] or [0])

    def octeti(s, numar, legaturi):
        o = _bloc(s.t, bytes(s.info)) + _bloc(s.tsun, bytes(s.sun))
        for c in s.cv:
            z = bytearray((len(c.locuri),))
            for k, x in c.locuri:
                z += bytes(((x[0] >> 24) - 2, k))
                legaturi.append(numar(x))
            o += _bloc(0x03000008, _scrie(c.lung, c.E, bytes(z)))
        return _bloc(0x03000000, o)

    def copie(s):
        e = Element.__new__(Element)
        e.t, e.info, e.tsun, e.sun, e.folosite = s.t, bytearray(s.info), s.tsun, bytearray(s.sun), 0
        e.cv = [CV(c.lung, list(c.E), [list(x) for x in c.locuri]) for c in s.cv]
        return e


class Vedere:
    """Pista k a unui element, pentru listă."""

    def __init__(s, el, k):
        s.el, s.k = el, k

    def date(s):
        """Varianta de acord cea mai lungă în care pista cântă."""
        L = [c for c in s.el.cv if any(p == s.k for p, _ in c.locuri)]
        return max(L, key=lambda c: c.lung)


class Ritm:
    """Ritmul (intrarea de tip 2) deschis pentru schimbat; d7 = intrarea de tip 7, doar pentru tempo."""

    def __init__(s, d, d7=None):
        R = _copii(d)
        s.t0, s.rest = R[0][0], d[8 + len(R[0][1]):]
        A = _copii(R[0][1])
        if A[1][0] != 0x02000000 or any(t != 0x03000000 for t, _ in A[2:]):
            raise ValueError('Ritmul are un format pe care nu îl știu.')
        s.nume = A[0]
        c = _copii(A[1][1])
        s.tleg = c[0][0]
        w = [_u16(c[0][1], k) for k in range(0, len(c[0][1]), 2)][2:]
        s.el = {}
        clipuri = [(t, x) for t, x in c[1:]]
        for rol, (_, x) in enumerate(A[2:]):
            e = Element(x, w, clipuri)
            w = w[e.folosite:]
            s.el[rol] = e
        s.tempo = 120
        if d7:
            B = _copii(_copii(_copii(d7)[0][1])[0][1])
            s.tempo = next(x for t, x in B if t >> 24 == 4 and t & 255 == 8)[-70] or 120

    def octeti(s):
        N, L, C = {}, [], []

        def numar(x):
            if id(x) not in N:
                C.append(x)
                N[id(x)] = len(C)
            return N[id(x)]
        E = b''.join(s.el[r].octeti(numar, L) for r in sorted(s.el))
        leg = struct.pack('>HH', len(C), len(L)) + b''.join(struct.pack('>H', x) for x in L)
        if len(C) > 0xffff or len(L) > 0xffff:
            raise ValueError('Ritmul are prea multe bucăți.')
        c = _bloc(0x02000000, _bloc(s.tleg, leg) + b''.join(_bloc(t, x) for t, x in C))
        return _bloc(s.t0, _bloc(*s.nume) + c + E) + s.rest

    def nod(s, rol):
        return s.el.get(rol)

    def cere(s, rol):
        if rol not in s.el:
            raise ValueError('Ritmul nu are %s.' % ELEMENTE[rol][0])
        return s.el[rol]

    def masura(s, rol):
        return s.cere(rol).masura

    def lung(s, rol):
        return s.cere(rol).lung

    def pdc(s, rol, pista):
        e, k = s.el.get(rol), PISTE.index(pista)
        return Vedere(e, k) if e and any(p == k for c in e.cv for p, _ in c.locuri) else None


# ----------------------------------------------------------------------------- citirea unei piste

def lungimea(v):
    return v.date().lung


def _note(E, lung):
    out, desc = [], {}
    for t, q in E:
        if q[0] == 1:
            n = [t, q[1], q[2] & 0x7f, 0]
            desc.setdefault(q[1], []).append(n)
            if n[2]:
                out.append(n)
        elif q[0] == 0 and desc.get(q[1]):
            n = desc[q[1]].pop(0)
            n[3] = max(1, t - n[0])
    for L in desc.values():
        for n in L:
            n[3] = max(1, lung - n[0])
    return out


def note(v):
    c = v.date()
    return _note(c.pista(v.k)[1], c.lung)


def sunetul(v):
    r = v.el.sun[6 * v.k:6 * v.k + 6]
    return r[1], r[2], r[3]


def e_toba(v):
    return v.date().ferestre(v.k)[0][2][0] >> 24 == 2


# ----------------------------------------------------------------------------- schimbări

def _fa_ev(N, lung, rest=()):
    E = []
    for t, n, v, d in N:
        if 0 <= t < lung:
            E.append((t, 2, bytes((1, n, max(1, v) | 0x80))))
            E.append((min(lung, t + max(1, d)), 0, bytes((0, n, 0xc0))))
    E += [(t, 1, q) for t, q in rest if t < lung]
    E.sort(key=lambda e: e[:2])
    return [(t, q) for t, _, q in E]


def _clip(tip, lung, E, coada=b''):
    if tip not in (2, 3, 4, 5):
        raise ValueError('Fel de clip necunoscut.')
    c = _scrie(lung, E, b'' if tip == 2 else coada or b'\0\0')
    return (0x05010008 if tip == 5 else tip << 24 | 8), c


def pune_sunet(v, msb, lsb, pc):
    v.el.sun[6 * v.k + 1:6 * v.k + 4] = bytes((msb, lsb, pc))


def _model(R, rol, k):
    """Dacă pista nu mai cântă nimic în element, îi iau sunetul de unde cântă în ritm."""
    e = R.el[rol]
    if any(p == k for c in e.cv for p, _ in c.locuri):
        return
    m = next((R.el[r] for r in ELEMENTE if R.pdc(r, PISTE[k])), None)
    if m:
        e.sun[6 * k:6 * k + 6] = m.sun[6 * k:6 * k + 6]
    elif e.sun[6 * k + 1] not in (120, 121):
        e.sun[6 * k:6 * k + 6] = bytes((127, 120 if k < 2 else 121, 0, 0, 0, 127))


def _egaleaza(c, k, N, ln, m, rep):
    """Potrivește un CV cu notele noi: întoarce notele (repetate dacă trebuie) și lungimea."""
    alte = [x for x in c.locuri if x[0] != k]
    if alte:
        lung = max(c.lung, ln)
        if rep:
            lung = next((x for x in range(lung, MAX_MASURI * m + 1, m) if x % ln == 0 and x % c.lung == 0), lung)
    else:
        lung = ln
        c.scoate(k)
        c.lung, c.E = lung, []
    if lung > MAX_MASURI * m:
        raise ValueError('Un element poate avea cel mult %d măsuri.' % MAX_MASURI)
    if lung > c.lung:
        c.intinde(lung, rep)
    if rep and ln < lung:
        N = [[t + a, n, v, d] for a in range(0, lung, ln) for t, n, v, d in N]
    return N, lung


def pune_note(R, rol, pista, N, lung=None, toba=None, rad=0, minor=False, sunet=None, rest=(), tip=None):
    """Înlocuiește notele pistei, în toate variantele de acord. Întoarce numărul de măsuri al elementului."""
    if not N and lung is None:
        raise ValueError('Nu e nicio notă.')
    e, k = R.cere(rol), PISTE.index(pista)
    v = R.pdc(rol, pista)
    if toba is None:
        toba = e_toba(v) if v else k < 2
    _model(R, rol, k)
    m = e.masura
    ln = _masuri(lung or max(t + 1 for t, *_ in N), m) * m
    tip = 2 if toba else tip if tip in (3, 4) else 3 if k == 2 else 4
    coada = bytes((ORDINE.index('Min' if minor else 'Maj'), rad))
    gata = {}
    for c in e.active():
        M, l = _egaleaza(c, k, N, ln, m, rol < 4)
        if l not in gata:
            r = [(t + a, q) for a in range(0, l if rol < 4 else 1, ln) for t, q in rest]
            gata[l] = _clip(tip, l, _fa_ev(M, l, r), coada)
        c.pune(k, gata[l])
    if not toba and e.sun[72 + k] & 0x20 or not toba and e.sun[72 + k] & 15 == 3:
        e.sun[72 + k] = 1                               # înainte nu se muta după acord
    if sunet:
        e.sun[6 * k + 1:6 * k + 4] = bytes(sunet)
    if toba:
        e.sun[6 * k + 4:6 * k + 6] = bytes((0, 127))
    return e.lung // m


def goleste(R, rol, pista):
    for c in R.cere(rol).cv:
        c.scoate(PISTE.index(pista))


def bate(R, rol, pista, nota, pasi, pas):
    """Pune bătăile unei singure tobe; restul pistei rămâne."""
    e, k = R.cere(rol), PISTE.index(pista)
    v = R.pdc(rol, pista)
    if not v:
        return pune_note(R, rol, pista, [[i * pas, nota, x, pas // 2] for i, x in pasi.items()], e.lung or e.masura, toba=True)
    gata = {}
    for c in e.cv:
        p = c.pista(k)
        if not p:
            continue
        if p[0] >> 24 != 2:
            raise ValueError('Pe pista aceasta sunt note care se mută după acord.')
        cheie = (c.lung, tuple(p[1]))
        if cheie not in gata:
            E = [(t, 0 if q[0] in (0, 0x0c) else 1, i, q) for i, (t, q) in enumerate(p[1]) if not (q[0] in (0, 1) and q[1] == nota)]
            for i, x in pasi.items():
                if i * pas < c.lung:
                    E += [(i * pas, 1, 1 << 20, bytes((1, nota, x | 0x80))), (min(c.lung, i * pas + pas // 2), 0, 1 << 20, bytes((0, nota, 0xc0)))]
            E.sort(key=lambda x: x[:3])
            gata[cheie] = _clip(2, c.lung, [(t, q) for t, _, _, q in E])
        c.pune(k, gata[cheie])


def pasii(R, rol, pista, nota, pas):
    v = R.pdc(rol, pista)
    lung = (lungimea(v) if v else 0) or R.lung(rol) or R.masura(rol)
    out, afara = {}, 0
    for t, n, x, _ in note(v) if v else []:
        if n == nota:
            k = round(t / pas)
            if abs(t - k * pas) > pas // 4:
                afara += 1
            if 0 <= k * pas < lung:
                out[k] = max(out.get(k, 0), x)
    return out, afara, -(-lung // pas)


def ia_pista(v):
    """Pista, de pus în altă parte (lipirea)."""
    c = v.date()
    tip, E, coada = c.pista(v.k)
    return dict(N=_note(E, c.lung), rest=[(t, q) for t, q in E if q[0] not in (0, 1)], lung=c.lung, tip=tip >> 24, coada=coada, sun=bytes(v.el.sun[6 * v.k:6 * v.k + 6]), ntt=v.el.sun[72 + v.k])


def lipeste(R, rol, pista, x):
    z = x['coada'] or b'\0\0'
    k = PISTE.index(pista)
    e = R.cere(rol)
    pune_note(R, rol, pista, x['N'], x['lung'], toba=x['tip'] == 2, rest=x['rest'], tip=x['tip'])
    if x['tip'] != 2:                                   # acordul în care e scrisă, chiar dacă nu e major sau minor; chitara rămâne chitară
        gata = {}
        for c in e.cv:
            for q in c.locuri:
                if q[0] == k:
                    if id(q[1]) not in gata:
                        l, E, _ = evenimente(q[1][1])
                        gata[id(q[1])] = q[1], _clip(x['tip'], l, E, z)
                    q[1] = gata[id(q[1])][1]
    e.sun[6 * k:6 * k + 6] = x['sun']
    e.sun[72 + k] = x['ntt']


def pune_element(R, rol, nod):
    """O copie a unui element (din orice ritm al setului) pe rolul dat."""
    n, v = nod.copie(), R.cere(rol)
    n.info[27 + n.d] = v.info[27 + v.d]
    R.el[rol] = n


# ----------------------------------------------------------------------------- WAV -> sample, tobă, trusă

def adauga_wav(ed, nume, wav):
    """Pune WAV-ul în setul deschis (se cheamă dintr-o acțiune a editorului): sample, tobă și o trusă în care toate clapele îl cântă.
    Întoarce ((MSB, LSB, program), secunde)."""
    rata, Y = citeste_wav(wav)
    X = [_intinde_rata(y, rata) for y in Y]
    rata, Y = X[0][0], [y for _, y in X]
    if len(Y[0]) < 16:
        raise ValueError('Fișierul WAV e gol.')
    if len(Y) == 2 and np.array_equal(Y[0], Y[1]):
        Y = Y[:1]
    S = ed.s
    k, pcm = S.kmp, S.pcm()
    FK = S.fisier('MULTISMP/RAM.KMP')
    if not FK or not FK.intrari:
        raise ValueError('Setul nu are niciun sunet propriu, nu am după ce să fac unul nou. Adu întâi un sunet din alt set.')
    nou = sum(66 + 2 * len(y) for y in Y)
    if S.marime_pcm() + nou > pl.MAX_RAM and not S.pa4x:
        raise ValueError('Nu încape: setul ar trece de memoria orgii.')
    for banca in ('USERDK03', 'USERDK02', 'USERDK') if S.pa4x else ('USERDK',):
        oprite = {e.slot for e in ed.intrari_banca(banca)} | {i for x in ed.harta['sunet'].items() for b, i in x if b == banca}
        loc = next((q for q in range(127, -1, -1) if q not in oprite), None)
        if loc is not None:
            break
    else:
        raise ValueError('Nu mai e loc pentru truse de tobe în set.')
    scurt = nume.encode('ascii', 'replace')[:16]
    ids, I = {k.s_id(x) for x in k.S}, []
    baza = max([k.s_baza(x) + (pcm[k.s_pcm(x)][1] if k.s_pcm(x) in pcm else 0) for x in k.S] or [0])
    pe = {}
    for f, sl in pcm:
        pe.setdefault(f, []).append(sl)
    f = next((f for f in range(99) if f not in pe), None)
    if f is None:
        f = min((f for f in pe if max(pe[f]) + len(Y) < 256), key=lambda f: sum(pcm[(f, q)][1] for q in pe[f]), default=None)
    if f is None:
        raise ValueError('Setul are deja numărul maxim de fișiere cu sample-uri.')
    rel = 'PCM/RAM%02d.PCM' % (f + 1)
    F = S.fisier(rel, True)
    for i, y in enumerate(Y):
        date, n = y.astype('>i2').tobytes(), len(y)
        sid = hashlib.sha1(b'ssm%d' % i + struct.pack('>I', rata) + date).digest()[:8]
        while sid in ids:
            sid = hashlib.sha1(sid + b'x').digest()[:8]
        ids.add(sid)
        c = sid + b'\1\x10' + struct.pack('>II', rata, n) + bytes(36) + struct.pack('>III', n - 1, 0, n - 1) + date
        sl = max(pe.get(f, [-1])) + 1
        pe.setdefault(f, []).append(sl)
        e = pl.Intrare(scurt.decode(), 6, f, sl, 0, 0, 0, 0x12000018, c)
        F.intrari.append(e)
        pcm[(f, sl)] = (e.nume, len(c), sid, e)
        a = (baza + 63) // 64 * 64
        baza = a + len(c)
        A, Z = struct.pack('>I', a), struct.pack('>I', a + n - 1)
        I.append(len(k.S))
        adr = b'\x01' + b'\xff' * 53 + bytes(12) + b'\xff' * 4 + bytes(4) if S.pa4x else b'\x05' + A * 9 + b'\0' + A + Z + A + Z + bytes(8)
        k.S.append(bytearray(bytes.fromhex('ff4500000230') + adr + scurt.ljust(16) + sid + bytes((f, sl)) + struct.pack('>I', rata) + b'\x3c'))
    did = hashlib.sha1(b'toba' + b''.join(k.s_id(k.S[i]) for i in I)).digest()[:8]
    while did in ed.did:
        did = hashlib.sha1(did + b'x').digest()[:8]
    nr = len(k.D)
    k.D.append(bytearray(struct.pack('>4H', I[0], I[1] if len(I) > 1 else 0xffff, 0xffff, 0xffff) + b'\x81\xff\0\0' + scurt.ljust(16) + bytes(12) + did))
    kit = bytearray(_CAP)
    kit[2:18] = scurt.ljust(16)
    for c in range(128):
        kit += struct.pack('>H', c) + bytes.fromhex('01400000006000057f7f7f7f7f7f7f7f')
    kit += b'\x80\x80' + (b'\1\0' + struct.pack('>H', nr) + bytes.fromhex('630000003f0000b40a0163005a0000000f00') + did) * 128
    G = S.fisier('SOUND/%s.PCG' % banca, True)
    G.intrari.append(pl.Intrare(scurt.decode(), 4, pl.BANCI_SUNET[banca][0], loc, 2, 0, 0, 0x10020038, pl.oc31_pack(bytes(kit))))
    G.intrari.sort(key=lambda e: e.slot)
    S.pune_kmp()
    S.modificate |= {rel, 'SOUND/%s.PCG' % banca, 'MULTISMP/RAM.KMP'}
    ed.reindexeaza()
    return pl.BANCI_SUNET[banca][1:] + (loc,), len(Y[0]) / rata
