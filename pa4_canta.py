"""Pa4X și Pa3X: ritmurile, padurile, performance-urile și sunetele din set, cântate cu motorul din pa5_canta.py.

Ritmul (.STY, tipul 2; padul are aceeași formă): 01000308 = numele; 02000000 = clipurile (01000008 = [câte clipuri, câte legături, legăturile, de la 1]);
apoi câte un 03000000 pe element, în ordinea rolurilor de la Pa5 (0-3 variațiuni, 4 5 11 intro, 6 7 13 14 fill, 10 break, 8 9 12 ending). În element:
  01010108 = [masca CV-urilor, măsura (numărătorul << 3 | log2 din numitor), 24, CV-ul fiecăruia din cele 24 de acorduri (ordinea din ACORDURI), numărul de măsuri - 1];
  02000308 = pe 8 piste [expresia, MSB, LSB, PC, clapa de jos, clapa de sus], la +72 NTT pe piste (3 = nu se schimbă după acord, 0x20 = nici după tonică);
  03000008, câte unul pe CV = când pornește și se oprește fiecare clip (09 7e 00 04 03 loc / 00 02 04 loc), apoi [câte, (felul, pista)…].
Clipul (02 tobe, 03 bas, 04 acompaniament, 05 chitară): [0, lungimea pe 3 octeți, numărul de octeți pe 4], evenimente, apoi acordul și tonica în care e scris.
  Evenimentul: timpul (octeți cu bitul 7 pus; lipsă = 0), codul (1 notă, 0 stinsă, 3 CC, 5 bend, 9 sfârșit), valorile; ultimul octet are bitul 7 pus.
Intrarea de tipul 7 a ritmului: 04000108 (tempoul la 70 de octeți de la capăt, wrap pe piste la 61), 09000008 pe piste (volumul la +16, panorama +17, octava în semitonuri +19) și cele 4 STS-uri.
"""
import struct
import pa_lib as pl
import pa5_canta as pc

ORDINE = list(pc.ACORDURI)


def _u16(b, p):
    return b[p] << 8 | b[p + 1]


def _copii(c):
    p, out = 0, []
    while p + 8 <= len(c):
        t, n = struct.unpack('>II', c[p:p + 8])
        out.append((t, c[p + 8:p + 8 + n]))
        p += 8 + n
    return out


def evenimente(c):
    """(lungimea, [(timp, octeții)], ce urmează după sfârșit)"""
    n = struct.unpack('>I', c[4:8])[0]
    q, p, t, L = c[8:8 + n], 0, 0, []
    while p < len(q):
        d = 0
        while p < len(q) and q[p] & 0x80:
            d = d << 7 | q[p] & 0x7f
            p += 1
        t += d
        if p >= len(q):
            break
        if q[p] == 9:
            if q[p + 1:p + 2] == b'\x2f':
                break
            k = 4 + _u16(q, p + 2)
            L.append((t, q[p:p + k]))
            p += k
            continue
        s = p
        while p < len(q) and not q[p] & 0x80:
            p += 1
        p += 1
        L.append((t, q[s:p]))
    return t, L, c[8 + n:]


def clip(c):
    """(lungimea, evenimente ca la Pista, acordul în care e scris)"""
    lung, E, z = evenimente(c)
    L, desc = [], {}
    for t, q in E:
        k = q[0]
        if k in (1, 0x0d) and len(q) == 3:
            n = [t, q[1], q[2] & 0x7f, 0]
            desc.setdefault(q[1], []).append(n)
            if n[2] and k == 1:                 # 0d = zgomotele sunetelor din fabrică (RX), nu le avem
                L.append((t, 0, n))
        elif k in (0, 0x0c) and len(q) == 3 and desc.get(q[1]):
            n = desc[q[1]].pop(0)
            n[3] = max(1, t - n[0])
        elif k == 3 and len(q) == 3 and q[1] in pc.TINE:
            L.append((t, 1, (q[1], q[2] & 0x7f)))
        elif k == 5 and len(q) == 2:
            L.append((t, 2, (q[1] & 0x7f) << 7))
    for q in desc.values():
        for n in q:
            n[3] = max(1, lung - n[0])
    return lung, L, (z[1] % 12, ORDINE[z[0]]) if len(z) >= 2 and z[0] < 24 else (0, 'Maj')


def _reglaje(c):
    """dintr-un 09000008: ([(cc, valoare)], transpoziția)"""
    s = c[19] - 256 if c[19] > 127 else c[19]
    return [(7, c[16] & 127), (10, c[17] & 127), (91, c[31] & 127)], max(-48, min(48, s))


class Pista(pc.Pista):
    def __init__(s, x, ntt, wrap, regl):
        s.fel, s.bucla = 'Accompaniment', True
        s.ntt, s.ntr, s.wrap = ntt & 15, 1 if ntt & 0x20 else 0, wrap
        s.cc0, s.cc32, s.pc = x[1], x[2], x[3]
        s.jos, s.sus = x[4], x[5]
        r, t = regl
        s.reglaje, s.rpn = r + [(11, x[0] & 127)], {0: 2, 1: 64, 2: 64 + t}
        s.cv, s.orig, s.tabel = [], {}, {}


def _element(c, legaturi, clipuri, wrap, regl):
    """Întoarce (Element, câte legături a folosit)."""
    C = _copii(c)
    t, info = C[0]
    if t >> 16 & 255 == 0:                      # forma mai veche: un octet în plus, 22 de acorduri
        info = info[:1] + info[2:]
    sun = next(x for t, x in C if t >> 24 == 2)
    P = [Pista(sun[6 * k:6 * k + 6], sun[72 + k], wrap[k], regl[k]) for k in range(8)]
    tabel = {a: b + 1 for a, b in zip(ORDINE, info[3:3 + info[2]])}
    u = 0
    lungimi = []
    for cv, x in enumerate([x for t, x in C if t == 0x03000008]):
        lung, E, z = evenimente(x)
        n = z[0] if z else 0
        L = [[] for _ in P]
        for loc in range(n):
            fel, k = z[1 + 2 * loc], z[2 + 2 * loc]
            if k >= 8:
                continue
            p = P[k]
            t_c, C_ = clipuri[legaturi[u + loc] - 1]
            p.fel = {2: 'Drum', 3: 'Bass', 5: 'Guitar'}.get(t_c, 'Accompaniment')
            lc, ev, orig = C_
            p.orig.setdefault(cv + 1, orig)
            on = [t for t, q in E if q[4:6] == bytes((3, loc))]
            off = sorted([t for t, q in E if q[4:6] == bytes((4, loc))] + [lung])
            for t0 in on:
                t1 = next(t for t in off if t > t0 or t == lung)
                for w, f, d in ev:
                    if t0 + w < t1:
                        L[k].append((t0 + w, f, [t0 + w, d[1], d[2], min(d[3], max(1, t1 - t0 - w))] if f == 0 else d))
        u += n
        for p, l in zip(P, L):
            l.sort(key=lambda e: (e[0], -e[1]))
            p.cv.append((lung if l else 0, l))
        lungimi.append(lung)
    e = pc.Element.__new__(pc.Element)
    e.piste = []
    for k, p in enumerate(P):
        if any(l for _, l in p.cv):
            p.tabel = tabel
            p.cv = [(b, l) for (a, l), b in zip(p.cv, lungimi)]
            e.piste.append((k, p))
    e.masura = (info[1] >> 3) * pc.MASURA0 >> (info[1] & 7) or pc.MASURA0         # 0x22 = 4/4, 0x12 = 2/4, 0x3b = 7/8
    e.lung = max(lungimi or [0]) or e.masura
    e.lung = -(-e.lung // e.masura) * e.masura
    return e, u


class Stil:
    def __init__(s, d, d7=None):
        A = _copii(_copii(d)[0][1])
        c = _copii(next(x for t, x in A if t == 0x02000000))
        w = [_u16(c[0][1], k) for k in range(0, len(c[0][1]) - 1, 2)]
        clipuri = [(t >> 24, clip(x)) for t, x in c[1:]]
        leg = w[2:]
        s.tempo, wrap, regl = 120, [8] * 8, [([(7, 100), (10, 64)], 0)] * 8
        if d7:
            B = _copii(_copii(_copii(d7)[0][1])[0][1])
            q = next(x for t, x in B if t >> 24 == 4 and t & 255 == 8)
            s.tempo, wrap = q[-70] or 120, list(q[-61:-53])
            R = [x for t, x in _copii(_copii(next(x for t, x in B if t == 0x02000000))[0][1]) if t >> 24 == 9]
            if len(R) >= 8:
                regl = [_reglaje(x) for x in R]
        s.el = {}
        for rol, x in enumerate([x for t, x in A if t == 0x03000000]):
            e, u = _element(x, leg, clipuri, wrap, regl)
            leg = leg[u:]
            if e.piste and rol < 15:
                s.el[rol] = e
        s.rest = len(leg)
        s.variatiune = next((v for v in range(4) if v in s.el), None)
        if not s.el:
            raise ValueError('E gol, nu are note.')


class Pad(Stil):
    def __init__(s, d):
        super().__init__(d)
        k = min(s.el)
        s.el, s.variatiune = {0: s.el[k]}, 0
        s.o_data = False


class Parte:
    def __init__(s, c, jos):
        s.jos = jos
        s.cc0, s.cc32, s.pc = c[12], c[13], c[15]
        r, t = _reglaje(c)
        s.reglaje, s.rpn = r, {0: 2, 1: 64, 2: 64 + t}
        s.mut, s.viteza, s.clape = bool(c[7] & 4), (c[8], c[9] or 127), (c[10], c[11] or 127)


def maini(bucata):
    """Un 03000000 din performance sau din STS."""
    m = pc.Maini.__new__(pc.Maini)
    A = _copii(_copii(_copii(bucata)[0][1])[0][1])
    q = next((x for t, x in A if t == 0x10000008), None)
    m.split = q[3] if q and q[3] else 60
    m.parti = [Parte(x, k == 0) for k, x in enumerate([x for t, x in A if t >> 24 == 9][:4])]
    return m


# ----------------------------------------------------------------------------- sunetele setului

def trusa(S, e):
    if e.ver > 2:                   # truse făcute pe Pa4X: ca la Pa5
        return pc.trusa(S, e)
    d = e.date()
    t, pas, m0, pm = 516, 18, 2822, 30
    if len(d) < m0 + 128 * pm or (len(d) - m0) % pm:
        return {}
    out, tot = {}, (len(d) - m0) // pm
    for k in range(128):
        p = t + pas * k
        i, jos = _u16(d, p), 1
        for x in range(max(1, min(d[p + 2], 8))):
            sus = d[p + 10 + x]
            if i + x >= tot or sus < jos:
                break
            q = m0 + pm * (i + x)
            z = S.did.get(d[q + 22:q + 30])
            if z is not None:
                out.setdefault(k, []).append((z, min(d[q + 4], 99) / 99, pc.s8(d[q + 5]), pc.s8(d[q + 6]), jos, min(sus, 127)))
            jos = sus + 1
    return out


class Sunete:
    """Ce îi trebuie lui Font din setul de Pa3X sau Pa4X."""

    def __init__(s, ed):
        s.ed, s.mid, s.did, s.k = ed, ed.mid, ed.did, ed.s.kmp
        s.k.zone = s.k.m_zone

    def sunet(s, b, slot):
        return next(iter(s.ed.intrari('sunet', 'USERDK' if b == 'USERDK01' else b, slot)), None)

    def _pcm(s, i):
        return s.ed.s.pcm().get(s.k.s_pcm(s.k.S[i]))

    def are_date(s, i):
        return s._pcm(i) is not None

    def sample(s, i):
        return bytes(8) + s._pcm(i)[3].chunk


class Font(pc.Font):
    _trusa = staticmethod(trusa)

    @staticmethod
    def _zona(q):
        r = pl.KMP.z_sample(q)
        return r[0] if r and r[1] else None, struct.unpack('>h', q[6:8])[0], max(0.0, 1 + pc.s8(q[8]) / 100), q[4]

    @staticmethod
    def _toba(D):
        return pl.KMP.d_samples(D)[:2]


def pregateste(ed, x, tip='style', progres=lambda p: None):
    """Ca pc.pregateste; x = (banca, locul)."""
    st, M = None, []
    if tip == 'sunet':
        M = [pc.Maini(sunet=('USERDK01' if x[0] == 'USERDK' else x[0], x[1]))]
    else:
        E = ed.intrari(tip, *x)
        if not E:
            raise ValueError('Locul e gol.')
        if tip == 'perf':
            M = [maini(ed.bucata_sts('perf', *x)[1])]
        elif tip == 'pad':
            try:
                st = Pad(E[0].date())
            except (StopIteration, IndexError, struct.error):
                raise ValueError('Padul acesta are un format pe care nu îl știu.')
        else:
            e2, e7 = (next((e for e in E if e.tip == t), None) for t in (2, 7))
            if not e2:
                raise ValueError('Setul are doar STS-urile acestui ritm, nu și ritmul.')
            st = Stil(e2.date(), e7.date() if e7 else None)
            M = [maini(ed.bucata_sts('style', x[0], x[1], n)[1]) for n in range(4)] if e7 else []
    nev = set()
    for e in st.el.values() if st else ():
        nev |= {pc.cheie(p) for _, p in e.piste if pc.cheie(p)}
    for m in M:
        nev |= m.nevoie()
    return (st, M) + pc.scrie_font(Font(Sunete(ed), nev, progres) if nev else None)
