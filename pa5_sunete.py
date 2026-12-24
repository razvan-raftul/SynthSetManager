"""Pa5X: sunetele, multisample-urile și sample-urile unui set, și aducerea lor dintr-un set în altul.

Aflat pe 24 decembrie 2026 (verificat pe toate cele 8801 de sample-uri dintr-un set):
  Legătura din .stg/.pdc/.ksc: în prima pistă a fiecărui Main.mid stă un CC0, un CC32 și un Program Change.
  121/64-69 = SOUND\\USER01-06, 120/64-66 = SOUND\\USERDK01-03; programul e slotul. Restul sunt din fabrică.
  Sunetul (.PCG) ține ID-uri de 8 octeți: ale multisample-urilor sau ale sample-urilor de tobe din MULTISMP\\RAM.KMP.
  RAM.KMP: 01 03, apoi u32 numărul de S, D, Z, M; S = 106 octeți (nume la 75, ID la 91, fișierul PCM la 99, slotul la 100),
  D (tobe) = 118 (nume 24, 4 straturi a 20 de octeți cu câte 4 indici de sample u32, ID la 110),
  Z (zone) = 16 (indicele sample-ului u32), M = 168 (nume 24, prima zonă u32 la 24, numărul de zone la 158, ID la 160).
  RAMnn.PCM e fișierul nn-1. Fără adrese de memorie, spre deosebire de Pa3X.
  ATENȚIE: seturi diferite au multisample-uri și tobe cu același ID și alt conținut. De aceea se compară conținutul, iar ce diferă
  primește un ID nou (calculat din conținut, ca o a doua aducere să-l găsească), scris și în sunet.
"""
import hashlib, os, struct
import pa_lib as pl
import pa5_lib as p5
import pa5_piesa as pp

BANCI = {  # fișier -> (octetul de bancă din director, CC0, CC32)
    'USER01': (9, 121, 64), 'USER02': (10, 121, 65), 'USER03': (12, 121, 66), 'USER04': (13, 121, 67), 'USER05': (24, 121, 68), 'USER06': (25, 121, 69),
    'USERDK01': (11, 120, 64), 'USERDK02': (20, 120, 65), 'USERDK03': (26, 120, 66)}
DUPA_CC = {(v[1], v[2]): k for k, v in BANCI.items()}
LS, LD, LZ, LM = 106, 118, 16, 168
NIMIC = 0xffffffff
MAX_PCM = 4 << 20          # cât pun într-un fișier PCM nou (cele făcute de Korg au în jur de 4 MB)
MAX_MEM = 4 << 30


def u32(b, o):
    return struct.unpack('>I', b[o:o + 4])[0]


class Kmp:
    def __init__(s, d=None):
        s.S, s.D, s.Z, s.M = [], [], [], []
        s.cap = b'\1\3'
        if d is None:
            return
        s.cap = d[:2]
        p = 18
        for L, n, lung in zip((s.S, s.D, s.Z, s.M), struct.unpack('>IIII', d[2:18]), (LS, LD, LZ, LM)):
            L.extend(d[p + i * lung:p + (i + 1) * lung] for i in range(n))
            p += n * lung
        if p != len(d):
            raise ValueError('Nu înțeleg multisample-urile din set.')

    def octeti(s):
        return s.cap + struct.pack('>IIII', len(s.S), len(s.D), len(s.Z), len(s.M)) + b''.join(s.S + s.D + s.Z + s.M)

    @staticmethod
    def zone(m):
        z = u32(m, 24)
        return range(z, z + m[158])

    @staticmethod
    def locuri_toba(x):
        return [24 + 20 * k + 4 * j for k in range(4) for j in range(4)]

    def sample_ms(s, mi):
        return {u32(s.Z[z], 0) for z in s.zone(s.M[mi])} - {NIMIC}

    def sample_toba(s, di):
        return {u32(s.D[di], o) for o in s.locuri_toba(s.D[di])} - {NIMIC}


def antete_pcm(cale):
    """{(fișier, slot): (nume, mărime, id, funcția care citește sample-ul)}"""
    out, A, B = {}, [], []
    with open(cale, 'rb') as f:
        tot = os.fstat(f.fileno()).st_size
        p = 8
        while p + 8 <= tot:
            f.seek(p)
            t, n = struct.unpack('>II', f.read(8))
            if t in (p5.DIR_NOU, p5.DIR_VECHI):
                A = p5.Fisier.antete(t, f.read(n))
            elif t not in (pl.KORF_TYPE, pl.INDEX_TYPE):
                B.append((n, f.read(16), p + 8))
            p += 8 + n
    def citeste(o, n):
        with open(cale, 'rb') as f:
            f.seek(o)
            return f.read(n)
    for e, (n, b, o) in zip(A, B):
        out[e.loc[1:]] = (e.nume, n, b[8:16], lambda o=o, n=n: citeste(o, n))
    return out


def antete_memorie(F):
    return {e.loc[1:]: (e.nume, len(e.bucata), e.bucata[8:16], lambda e=e: e.bucata) for e in F.intrari}


class Sunete:
    """Vederea asupra unui set. `fis(rel)` dă un Fisier sau None, `lista(folder)` numele fișierelor, `pcm` antetele."""

    def __init__(s, fis, lista, pcm):
        s.fis, s.lista, s.pcm = fis, lista, pcm
        F = fis('MULTISMP/RAM.KMP')
        s.k = Kmp(F.intrari[0].date() if F and F.intrari else None)
        s.mid, s.did, s.sid = {}, {}, {}
        for d, L, o in ((s.mid, s.k.M, 160), (s.did, s.k.D, 110)):
            for i, x in enumerate(L):
                d.setdefault(x[o:o + 8], i)
        for i, x in enumerate(s.k.S):
            s.sid.setdefault(x[91:99], i)
        s._refs, s._nevoie, s._acelasi, s._amp, s._marimi = {}, {}, {}, {}, None

    def sunet(s, b, slot):
        F = s.fis('SOUND/%s.PCG' % b)
        return next((e for e in F.intrari if e.loc[2] == slot), None) if F else None

    def refs(s, e):
        """(multisample-uri, tobe) folosite de un sunet, ca indici."""
        if id(e) not in s._refs:
            d, M, D = e.date(), set(), set()
            for i in range(len(d) - 7):
                w = d[i:i + 8]
                if w in s.mid:
                    M.add(s.mid[w])
                elif w in s.did:
                    D.add(s.did[w])
            s._refs[id(e)] = (e, M, D)
        return s._refs[id(e)][1:]

    def amprenta(s, i):
        if i not in s._amp:
            s._amp[i] = hashlib.sha1(s.sample(i)[16:]).digest()
        return s._amp[i]

    def cu_marimea(s, n):
        if s._marimi is None:
            s._marimi = {}
            for q in range(len(s.k.S)):
                s._marimi.setdefault(s.marime(q), []).append(q)
        return s._marimi.get(n, []) if n else []

    def canonic(s, i):
        """Primul sample din set cu același conținut (unele sunt de mai multe ori)."""
        L = s.cu_marimea(s.marime(i))
        return i if len(L) < 2 else next(q for q in L if q == i or s.amprenta(q) == s.amprenta(i))

    def acelasi(s, src, i):
        """Indicele sample-ului nostru care e același cu sample-ul i din src, sau None."""
        k = (id(src), i)
        if k not in s._acelasi:
            n = src.marime(i)
            j = s.sid.get(src.k.S[i][91:99])
            if j is None or s.marime(j) != n:
                j = next((q for q in s.cu_marimea(n) if s.amprenta(q) == src.amprenta(i)), None)
            s._acelasi[k] = (src, j)
        return s._acelasi[k][1]

    def sample_sunet(s, b, slot, tinta):
        """Indicii sample-urilor folosite de sunet și care îi lipsesc lui `tinta`."""
        k = (b, slot, id(tinta))
        if k not in s._nevoie:
            e, X = s.sunet(b, slot), set()
            if e:
                M, D = s.refs(e)
                for m in M:
                    X |= s.k.sample_ms(m)
                for d in D:
                    X |= s.k.sample_toba(d)
            s._nevoie[k] = (tinta, {s.canonic(i) for i in X if s.are_date(i) and tinta.acelasi(s, i) is None})
        return s._nevoie[k][1]

    def sample(s, i):
        return s.pcm[s.loc_pcm(i)][3]()

    def loc_pcm(s, i):
        return s.k.S[i][99], s.k.S[i][100]

    def are_date(s, i):
        v = s.pcm.get(s.loc_pcm(i))
        return bool(v) and v[2] == s.k.S[i][91:99]

    def marime(s, i):
        return s.pcm[s.loc_pcm(i)][1] if s.are_date(i) else 0

    def total(s):
        return sum(v[1] for v in s.pcm.values())


# ----------------------------------------------------------------------------- legăturile din .stg, .pdc, .ksc

def legaturi(A):
    """[(frunza, poziția valorii CC0, a CC32, a programului, banca, slotul)] pentru sunetele user"""
    out = []
    for r in A:
        for l in r.frunze():
            if not l.nume.endswith(b'.mid') or l.date[:4] != b'MThd':
                continue
            m = li = None
            for a, b in pp.piste(l.date)[:1]:
                for _, c, p, q in pp.evenimente(l.date, a, b):
                    if c >> 4 == 11 and l.date[p] == 0:
                        m = p + 1
                    elif c >> 4 == 11 and l.date[p] == 32:
                        li = p + 1
                    elif c >> 4 == 12 and m and li:
                        k = DUPA_CC.get((l.date[m], l.date[li]))
                        if k:
                            out.append((l, m, li, p, k, l.date[p]))
    return out


def sunete_folosite(d):
    return {(b, sl) for _, _, _, _, b, sl in legaturi(pp.arbore(d))}


def id_nou(vechi, continut):
    return hashlib.sha1(vechi + continut).digest()[:8]


class Transfer:
    """Pregătește în memorie tot ce trebuie scris: `scrie` = {cale relativă: Fisier}."""

    def __init__(t, src, dst):
        t.src, t.dst = src, dst
        t.scrie, t.harta, t.fara_date, t.nr_sunete, t.adus = {}, {}, set(), 0, 0
        t.k, t.k_schimbat = Kmp(), False         # copie: al setului rămâne cum e, pentru anulare
        t.k.cap, t.k.S, t.k.D, t.k.Z, t.k.M = dst.k.cap, list(dst.k.S), list(dst.k.D), list(dst.k.Z), list(dst.k.M)
        t.pcg, t._ant, t.continut = {}, {}, {}
        t.M, t.D = dict(dst.mid), dict(dst.did)
        t.ids = set(dst.sid)
        t.h_s, t.h_m, t.h_d = {}, {}, {}         # indice din sursă -> indice de sample / ID de multisample / ID de tobă la noi
        t.noi = {}                              # numărul fișierului PCM nou -> [(antetul, octeții)]
        t.ocupate = {f for f, _ in dst.pcm}
        t.la_fel = {}
        for b in BANCI:
            F = dst.fis('SOUND/%s.PCG' % b)
            for e in F.intrari if F else []:
                t.la_fel.setdefault((e.nume, bytes(e.bucata)), (b, e.loc[2]))

    # --- sample-uri
    def _sample(t, i, antete):
        if i in t.h_s:
            return t.h_s[i]
        x = t.src.k.S[i]
        if not t.src.are_date(i):
            t.fara_date.add(p5.text(x[75:91].split(b'\0')[0]).strip())
            j = NIMIC
        else:
            j = t.dst.acelasi(t.src, i)
            if j is None:
                j = t._sample_nou(i, x, antete)
        t.h_s[i] = j
        return j

    def _sample_nou(t, i, x, antete):
        d, sid = t.src.sample(i), x[91:99]
        h = t.src.amprenta(i)
        if h in t.continut:                     # același sample, de două ori în sursă
            return t.continut[h]
        if sid in t.ids:                        # alt sample are deja ID-ul ăsta
            sid = id_nou(sid, d[16:])
            d = d[:8] + sid + d[16:]
        n = len(d)
        g = next((g for g, L in t.noi.items() if len(L) < 200 and sum(len(q.bucata) for q in L) + n <= MAX_PCM), None)
        if g is None:
            g = next((g for g in range(256) if g not in t.ocupate), None)
            if g is None:
                raise ValueError('Setul are deja numărul maxim de fișiere cu sample-uri.')
            t.ocupate.add(g)
            t.noi[g] = []
        sl = len(t.noi[g])
        e = antete(t.src.loc_pcm(i)).copie(slot=sl, banca=g)
        e.bucata = d
        t.noi[g].append(e)
        t.k.S.append(x[:91] + sid + bytes((g, sl)) + x[101:])
        t.ids.add(sid)
        t.adus += n
        t.k_schimbat = True
        t.continut[h] = len(t.k.S) - 1
        return t.continut[h]

    def _ms(t, mi, antete):
        """Întoarce ID-ul multisample-ului la noi."""
        if mi in t.h_m:
            return t.h_m[mi]
        m, Z = t.src.k.M[mi], []
        for z in t.src.k.zone(m):
            z = t.src.k.Z[z]
            i = u32(z, 0)
            Z.append((struct.pack('>I', t._sample(i, antete)) if i != NIMIC else z[:4]) + z[4:])
        fel, mid = (m[28:160], Z), m[160:168]
        for _ in range(2):
            j = t.M.get(mid)
            if j is None:
                t.k.M.append(m[:24] + struct.pack('>I', len(t.k.Z)) + m[28:160] + mid)
                t.k.Z.extend(Z)
                t.M[mid] = len(t.k.M) - 1
                t.k_schimbat = True
                break
            y = t.k.M[j]
            if (y[28:160], [t.k.Z[q] for q in t.k.zone(y)]) == fel:
                break
            mid = id_nou(m[160:168], t._semn([u32(z, 0) for z in Z]) + m[28:160] + b''.join(z[4:] for z in Z))
        t.h_m[mi] = mid
        return mid

    def _semn(t, I):
        return b''.join(t.k.S[i][91:99] if i != NIMIC else b'-' * 8 for i in I)

    def _toba(t, di, antete):
        if di in t.h_d:
            return t.h_d[di]
        x = t.src.k.D[di]
        y, I = bytearray(x), []
        for o in Kmp.locuri_toba(x):
            i = u32(x, o)
            I.append(t._sample(i, antete) if i != NIMIC else NIMIC)
            y[o:o + 4] = struct.pack('>I', I[-1])
        did = x[110:118]
        for _ in range(2):
            j = t.D.get(did)
            if j is None:
                t.k.D.append(bytes(y[:110]) + did)
                t.D[did] = len(t.k.D) - 1
                t.k_schimbat = True
                break
            if t.k.D[j][24:110] == y[24:110]:           # numele poate să difere
                break
            did = id_nou(x[110:118], t._semn(I) + bytes(y[24:110]))
        t.h_d[di] = did
        return did

    # --- sunete
    def _banca(t, b):
        if b not in t.pcg:
            F = t.dst.fis('SOUND/%s.PCG' % b)
            t.pcg[b] = [F, list(F.intrari) if F else []]
        return t.pcg[b][1]

    def sunet(t, b, slot):
        """Aduce sunetul (dacă nu e deja) și întoarce (banca, slotul) din setul nostru."""
        if (b, slot) in t.harta:
            return t.harta[(b, slot)]
        e = t.src.sunet(b, slot)
        if not e:
            return None                         # lipsește și în sursă
        M, D = t.src.refs(e)
        S = {t.src.k.M[m][160:168]: t._ms(m, t.antete) for m in sorted(M)}
        S.update({t.src.k.D[d][110:118]: t._toba(d, t.antete) for d in sorted(D)})
        S = {a: n for a, n in S.items() if a != n}
        ne = e.copie()
        if S:
            d, i = bytearray(e.date()), 0
            while i < len(d) - 7:
                n = S.get(bytes(d[i:i + 8]))
                if n:
                    d[i:i + 8] = n
                    i += 7
                i += 1
            ne.pune_date(d)
        k = (e.nume, bytes(ne.bucata))
        loc = t.la_fel.get(k)
        if not loc:
            fel = [x for x in BANCI if ('DK' in x) == ('DK' in b)]
            for x in [b] + [x for x in fel if x != b]:
                ocupate = {q.loc[2] for q in t._banca(x)}
                l = slot if slot not in ocupate else next((q for q in range(128) if q not in ocupate), None)
                if l is not None:
                    loc = (x, l)
                    break
            else:
                raise ValueError('Nu mai e loc pentru %s.' % ('truse de tobe' if 'DK' in b else 'sunete'))
            t._banca(loc[0]).append(ne.copie(slot=loc[1], banca=BANCI[loc[0]][0]))
            t.la_fel[k] = loc
            t.nr_sunete += 1
        t.harta[(b, slot)] = loc
        return loc

    def antete(t, loc):
        """Antetul din director al unui sample din sursă."""
        f = loc[0]
        if f not in t._ant:
            F = t.src.fis('PCM/RAM%02d.PCM' % (f + 1))
            t._ant[f] = {e.loc[1:]: p5.Intrare(e.antet, e.tb, b'', e.nou) for e in F.intrari}
        return t._ant[f][loc]

    def rescrie(t, d):
        """Octeții unui .stg/.pdc/.ksc, cu sunetele aduse și legăturile puse pe locurile lor noi."""
        A = pp.arbore(d)
        for l, m, li, p, b, sl in legaturi(A):
            n = t.sunet(b, sl)
            if n and n != (b, sl):
                x = bytearray(l.date)
                _, x[m], x[li] = BANCI[n[0]]
                x[p] = n[1]
                l.date = bytes(x)
        return b''.join(x.octeti() for x in A)

    def gata(t, model_pcm, model_pcg):
        for b, (F, L) in t.pcg.items():
            if F is None and L or F is not None and len(L) != len(F.intrari):
                t.scrie['SOUND/%s.PCG' % b] = p5.fisier_nou(F or model_pcg, L)
        for g, L in t.noi.items():
            t.scrie['PCM/RAM%02d.PCM' % (g + 1)] = p5.fisier_nou(model_pcm, L)
        if t.k_schimbat:
            F = t.dst.fis('MULTISMP/RAM.KMP') or t.src.fis('MULTISMP/RAM.KMP')
            e = F.intrari[0].copie()
            e.tb, e.bucata = e.tb & ~0x20, t.k.octeti()          # Korg îl ține necomprimat
            t.scrie['MULTISMP/RAM.KMP'] = p5.fisier_nou(F, [e])
        return t.scrie
