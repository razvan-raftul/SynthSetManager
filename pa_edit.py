"""Seria Pa: modificarea unui set deschis. Se lucrează în memorie, cu anulare; pe disc se scrie doar la Salvează.

Când un sunet sau un pad își schimbă locul, la salvare se schimbă și referințele din performance-uri, style-uri și pad-uri.
"""
import collections, os, struct
from contextlib import contextmanager
import pa_lib as pl
import pa_ops as po
import pa_sunet, pa_verifica
from kronos_edit import ascii_nume, bloc, scrie_sigur

LUNG_NUME = 16
LOCURI = {'sunet': 128, 'perf': 40, 'style': 40, 'pad': 32}
POZ_NUME = {'sunet': 2, 'style': 17, 'pad': 17}      # unde mai stă numele, în datele elementului
BANCA = {'sunet': lambda b: pl.BANCI_SUNET[b][0], 'perf': pl.banca_perf, 'style': pl.banca_style, 'pad': pl.banca_pad}


_F4 = (0x03000000, 0x0a010000, 0x0f000008, 0x10000008, 0x11000008, 0x12000108, 0x13000008, 0x1d000008, 0x1d000008)
_P4 = (0x08000008,) * 4 + (0x15000108,) * 4
# STS-urile întâlnite în ritmurile de Pa4X; performance-urile au exact aceleași forme
FORME4 = {_F4 + (0x15000108,) * 4 + (0x09010108,) * 4 + (0x22000008,), _F4 + _P4 + (0x09010108,) * 4 + (0x22000008,), _F4 + (0x14000008,) + _P4 + (0x09010008,) * 4,
          (0x03000000, 0x0a000000, 0x0f000008, 0x10000008, 0x11000008, 0x12000108, 0x13000008) + (0x07000008,) * 4 + (0x14000008,) + (0x08000008,) * 4 + (0x15000008,) * 4 + (0x09000008,) * 4}


class Editor:
    baza = 1

    def __init__(s, cale, progres=None):
        progres = progres or (lambda p, m=None: None)
        s.id = s.cale = cale
        s.s = pl.Set(cale)
        s._ist, s._ref, s._salvat = [], [], True
        s.tipuri = po.tipuri(s.s)
        s.harta = {'sunet': {}, 'pad': {}}     # locul de la ultima salvare -> locul de acum
        s._cache = {}
        s._refs = {}
        progres(10)
        L = s.s.lista('PCM', '.PCM')
        for k, f in enumerate(L):
            s.s.fisier('PCM/' + f)
            progres(10 + k * 70 // max(len(L), 1))
        for tip, (folder, ext, _) in s.tipuri.items():
            for f in s.s.lista(folder, ext):
                F = s.s.fisier('%s/%s' % (folder, f))
                s.s.sabloane_korf.setdefault(folder, F.korf)
        progres(85)
        s.reindexeaza()
        progres(100)

    def reindexeaza(s):
        k = s.s.kmp
        s.mid, s.did = s.s.indexuri()
        pcm = s.s.pcm()
        s.marime = {}
        for i, x in enumerate(k.S):
            v = pcm.get(k.s_pcm(x))
            s.marime[i] = v[1] if v and v[2] == k.s_id(x) else 0

    @property
    def nume_set(s):
        n = os.path.basename(s.cale.rstrip('/\\'))
        return n[:-4] if n.upper().endswith('.SET') else n

    @property
    def modificat(s):
        return not s._salvat

    # ------------------------------------------------------------------ anulare
    def _poza(s):
        f = {rel: [(e, e.nume, e.banca, e.slot, e.chunk) for e in F.intrari]
             for rel, F in s.s.fisiere.items() if not rel.startswith('PCM/')}
        k = s.s.kmp
        sm = ({rel: list(F.intrari) for rel, F in s.s.fisiere.items() if rel.startswith('PCM/')}, dict(s.s.pcm()), [list(x) for x in (k.S, k.D, k.Z, k.M)])
        return f, {k: dict(v) for k, v in s.harta.items()}, set(s.s.modificate), s._salvat, sm

    def _pune_poza(s, p):
        f, h, m, sv, (pcm, loc, K) = p
        for rel, F in s.s.fisiere.items():
            if rel.startswith('PCM/'):
                F.intrari = list(pcm.get(rel, []))
                continue
            F.intrari = []
            for e, e.nume, e.banca, e.slot, e.chunk in f.get(rel, []):
                F.intrari.append(e)
        s.harta = {k: dict(v) for k, v in h.items()}
        s.s.modificate = set(m)
        s._salvat = sv
        k = s.s.kmp
        if [len(x) for x in K] != [len(x) for x in (k.S, k.D, k.Z, k.M)]:
            k.S, k.D, k.Z, k.M = [list(x) for x in K]
            s.s._pcm = dict(loc)
            s.reindexeaza()

    @contextmanager
    def actiune(s, eticheta):
        p = s._poza()
        try:
            yield
        except Exception:
            s._pune_poza(p)
            raise
        s._ist.append((eticheta, p))
        if len(s._ist) > 60:
            s._ist.pop(0)
        s._ref = []
        s._salvat = False

    def anuleaza(s):
        if not s._ist:
            return None
        e, p = s._ist.pop()
        s._ref.append((e, s._poza()))
        s._pune_poza(p)
        return e

    def refa(s):
        if not s._ref:
            return None
        e, p = s._ref.pop()
        s._ist.append((e, s._poza()))
        s._pune_poza(p)
        return e

    # ------------------------------------------------------------------ bănci
    def _rel(s, tip, b):
        folder, ext, _ = s.tipuri[tip]
        return '%s/%s%s' % (folder, b, ext)

    def _f(s, tip, b, creeaza=False):
        return s.s.fisier(s._rel(tip, b), creeaza)

    def intrari(s, tip, b, i):
        F = s._f(tip, b)
        return [e for e in F.intrari if e.slot == i] if F else []

    def intrari_banca(s, b, tip='sunet'):
        F = s._f(tip, b)
        return F.intrari if F else []

    def nume(s, tip, b, i):
        return next((e.nume for e in s.intrari(tip, b, i) if e.nume), '').strip()

    def e_gol(s, tip, b, i):
        return not s.intrari(tip, b, i)

    def locuri(s, tip, b):
        F = s._f(tip, b)
        return max([LOCURI[tip]] + [e.slot + 1 for e in (F.intrari if F else [])])

    def banci(s, tip):
        out = []
        for b in s.tipuri[tip][2]:
            F = s._f(tip, b)
            n = len({e.slot for e in F.intrari}) if F else 0
            out.append((b, '%s, %d ocupate' % ('Truse de tobe, ' + po.nume_banca(s.s, b) if b.startswith('USERDK') else b, n)))
        return out

    def poz(s, b, i):
        return '%s %d' % (po.nume_banca(s.s, b), i + 1)

    def randuri(s, tip, b):
        F = s._f(tip, b)
        pe = collections.defaultdict(list)
        for e in (F.intrari if F else []):
            pe[e.slot].append(e)
        out = []
        for i in range(s.locuri(tip, b)):
            es = pe.get(i)
            if not es:
                out.append(('%d' % (i + 1), 'gol', ''))
                continue
            info = ''
            if tip == 'sunet':
                n = s.octeti(s.sample_sunet(es[0]))
                info = pl.mb(n) if n else ''
            out.append(('%d' % (i + 1), next((e.nume for e in es if e.nume), '').strip() or 'fără nume', info))
        return out

    def cauta(s, text, tipuri=('sunet',)):
        text = text.lower()
        out = []
        for tip in tipuri:
            for b in s.tipuri[tip][2]:
                F = s._f(tip, b)
                for e in sorted(F.intrari if F else [], key=lambda e: e.slot):
                    if e.nume and text in e.nume.lower():
                        out.append((tip, b, e.slot))
        return out

    def _permuta(s, tip, harta):
        harta = {a: b for a, b in harta.items() if a != b}
        if not harta:
            return
        if tip == 'sunet' and any(a[0].startswith('USERDK') != b[0].startswith('USERDK') for a, b in harta.items()):
            raise ValueError('Trusele de tobe stau doar în USERDK, iar sunetele doar în USER.')
        muta = []
        for b in {a[0] for a in harta}:
            F = s._f(tip, b)
            if F:
                for e in list(F.intrari):
                    n = harta.get((b, e.slot))
                    if n:
                        F.intrari.remove(e)
                        muta.append((e, n))
                s.s.modificate.add(s._rel(tip, b))
        for e, (b, i) in muta:
            F = s._f(tip, b, True)
            e.banca, e.slot = BANCA[tip](b), i
            F.intrari.append(e)
            s.s.modificate.add(s._rel(tip, b))
        for b in {b for _, (b, i) in muta}:
            s._f(tip, b).intrari.sort(key=lambda e: (e.slot, e.tip))
        if tip in s.harta:
            h = s.harta[tip]
            s.harta[tip] = {k: v for k in set(h) | set(harta) if (v := harta.get(h.get(k, k), h.get(k, k))) != k}

    def muta_bloc(s, tip, b, sel, poz):
        ordine = bloc(s.locuri(tip, b), sel, poz)
        with s.actiune('mutarea'):
            s._permuta(tip, {(b, v): (b, k) for k, v in enumerate(ordine)})
        return [ordine.index(i) for i in sorted(sel)]

    def schimba(s, tip, A, B):
        if set(A) & set(B):
            raise ValueError('Locurile se suprapun.')
        h = {}
        for a, b in zip(A, B):
            h[a], h[b] = b, a
        with s.actiune('mutarea'):
            s._permuta(tip, h)

    def strange(s, tip, b):
        ordine = sorted(range(s.locuri(tip, b)), key=lambda i: s.e_gol(tip, b, i))
        with s.actiune('strângerea golurilor'):
            s._permuta(tip, {(b, v): (b, k) for k, v in enumerate(ordine)})

    def ordoneaza(s, tip, b):
        ordine = sorted(range(s.locuri(tip, b)), key=lambda i: (s.e_gol(tip, b, i), s.nume(tip, b, i).lower(), i))
        with s.actiune('ordonarea'):
            s._permuta(tip, {(b, v): (b, k) for k, v in enumerate(ordine)})

    def sterge(s, tip, b, sel):
        with s.actiune('ștergerea'):
            F = s._f(tip, b)
            F.intrari = [e for e in F.intrari if e.slot not in set(sel)]
            s.s.modificate.add(s._rel(tip, b))

    def duplica(s, tip, A, B):
        with s.actiune('copierea'):
            for a, b in zip(A, B):
                if not s.e_gol(tip, *b):
                    raise ValueError('%s e ocupat.' % s.poz(*b))
                if tip == 'sunet' and a[0].startswith('USERDK') != b[0].startswith('USERDK'):
                    raise ValueError('Trusele de tobe stau doar în USERDK.')
                F = s._f(tip, b[0], True)
                for e in s.intrari(tip, *a):
                    n = e.copie()
                    n.banca, n.slot = BANCA[tip](b[0]), b[1]
                    F.intrari.append(n)
                F.intrari.sort(key=lambda e: (e.slot, e.tip))
                s.s.modificate.add(s._rel(tip, b[0]))

    def redenumeste(s, tip, b, i, t, si_sloturi=True):
        t = ascii_nume(t, LUNG_NUME)
        if not t:
            raise ValueError('Numele e gol.')
        e = next((e for e in s.intrari(tip, b, i) if e.nume), None)
        if e is None:
            raise ValueError('Locul e gol.')
        with s.actiune('redenumirea'):
            p = POZ_NUME.get(tip)
            if p is not None:
                d = bytearray(e.date())
                v = e.nume.encode('latin1')
                if d[p:p + len(v)] == v:
                    d[p:p + LUNG_NUME] = t.encode('ascii').ljust(LUNG_NUME, b'\0')
                    e.pune_date(bytes(d))
            e.nume = t
            s.s.modificate.add(s._rel(tip, b))
        return t

    # ------------------------------------------------------------------ ritmul pe dinăuntru
    def ritm(s, b, i):
        import pa4_ritm
        E = s.intrari('style', b, i)
        d, d7 = (next((e.date() for e in E if e.tip == t), None) for t in (2, 7))
        if not d:
            raise ValueError('Setul are doar STS-urile acestui ritm, nu și ritmul.' if E else 'Locul e gol.')
        return pa4_ritm.Ritm(d, d7)

    def pune_ritm(s, x, R, eticheta, pregateste=None):
        """Scrie în memorie ritmul schimbat; îl citește înapoi înainte. pregateste() = ce mai e de pus în set (sample-uri), întoarce ritmul gata."""
        import pa4_canta
        with s.actiune(eticheta):
            if pregateste:
                pregateste()
            d = R.octeti()
            try:
                pa4_canta.Stil(d)
            except ValueError:                          # rămas fără nicio notă: e voie
                pass
            next(e for e in s.intrari('style', *x) if e.tip == 2).pune_date(d)
            s.s.modificate.add(s._rel('style', x[0]))

    def copie_ritm(s, x, nume, loc):
        """Același ritm pe un loc gol, cu alt nume."""
        s.duplica('style', [x], [loc])
        s.redenumeste('style', loc[0], loc[1], nume)
        _, p = s._ist[-2]                               # copia și numele sunt un singur pas
        s._ist[-2:] = [('copia ritmului', p)]

    def cheia(s, b, i):
        """Cum se scrie într-un ritm sunetul de pe locul (b, i): în date stau locurile de la ultima salvare."""
        h = s.harta['sunet']
        k = next((k for k, v in h.items() if v == (b, i)), None)
        if k is None:
            if (b, i) in h:
                raise ValueError('Sunetul e pus pe un loc de unde ai mutat altul. Salvează întâi setul.')
            k = (b, i)
        return pl.BANCI_SUNET[k[0]][1:] + (k[1],)

    def acum(s, msb, lsb, pc):
        """Invers: (banca, locul) de acum, sau None dacă sunetul e din fabrică."""
        b = pl.DUPA_MSB_LSB.get((msb, lsb))
        return s._acum('sunet', (b, pc)) if b else None

    # ------------------------------------------------------------------ STS
    # Un ritm are lângă el o intrare de tip 7: 00000000 > 01000000 > antetul, setările ritmului (02000000) și patru bucăți 03000000, câte un STS.
    # Performance-ul (tip 1) are la fel, dar o singură bucată 03000000, cu aceeași structură. În ea, 0f000008 = numărul (0-3; 4 la performance) și numele.
    @staticmethod
    def _bucati_sts(d):
        if len(d) < 24 or d[:4] != bytes(4) or d[8:12] != b'\1\0\0\0':
            raise ValueError('Nu înțeleg STS-urile acestui ritm.')
        p, end, out = 16, 16 + struct.unpack('>I', d[12:16])[0], []
        while p + 8 <= end:
            n = struct.unpack('>I', d[p + 4:p + 8])[0]
            if d[p:p + 4] == b'\3\0\0\0':
                out.append((p, p + 8 + n))
            p += 8 + n
        return out

    @staticmethod
    def _forma_sts(b):
        return [t for _, t, _, _ in pl.arbore(b)]

    def _sts(s, b, i):
        e = next((e for e in s.intrari('style', b, i) if e.tip == 7), None)
        if not e:
            raise ValueError('Locul e gol.' if s.e_gol('style', b, i) else 'Ritmul nu are STS-uri în set.')
        return e

    def sts(s, b, i):
        """Numele celor patru STS-uri."""
        d = s._sts(b, i).date()
        return [d[p + 28:q].split(b'\0')[0].decode('latin1').strip() or 'fără nume' for p, q in s._bucati_sts(d)]

    def bucata_sts(s, tip, b, i, n=0):
        """(numele, octeții) unui STS (tip 'style') sau ai unui performance (tip 'perf'), de pus în alt STS."""
        e = s._sts(b, i) if tip == 'style' else next(iter(s.intrari('perf', b, i)), None)
        if not e:
            raise ValueError('Locul e gol.')
        d = e.date()
        p, q = s._bucati_sts(d)[n]
        return (s.sts(b, i)[n] if tip == 'style' else s.nume('perf', b, i)), d[p:q]

    def pune_sts(s, b, i, n, bucata):
        nume, x = bucata
        e = s._sts(b, i)
        d = e.date()
        p, q = s._bucati_sts(d)[n]
        fx, fd = tuple(s._forma_sts(x)), tuple(s._forma_sts(d[p:q]))
        if not (fx == fd or s.s.pa4x and {fx, fd} <= FORME4) or x[16:20] != b'\x0f\0\0\x08':
            raise ValueError('Performance-ul are alt format decât ritmul.')
        x = bytearray(x)
        cap = struct.unpack('>I', x[20:24])[0]
        x[24:24 + cap] = struct.pack('>I', n) + ascii_nume(nume, LUNG_NUME).encode('ascii').ljust(cap - 4, b'\0')
        d = bytearray(d[:p] + bytes(x) + d[q:])
        for o in (4, 12):
            d[o:o + 4] = struct.pack('>I', struct.unpack('>I', d[o:o + 4])[0] + len(x) - (q - p))
        with s.actiune('STS-ul'):
            e.pune_date(bytes(d))
            s.s.modificate.add(s._rel('style', b))

    # ------------------------------------------------------------------ legături
    def _refs_de(s, e):
        """Sunetele și pad-urile user cerute de un element, cu locurile de la ultima salvare."""
        k = e.chunk
        if k not in s._refs:
            d = e.date()
            S = {(pl.DUPA_MSB_LSB[(m, l)], pc) for _, m, l, pc in pl.refs_sunete(d)}
            P = {('USER%02d' % (b - 0x13), sl) for _, b, sl in pl.refs_paduri(d) if 0x14 <= b <= 0x1d}
            s._refs[k] = (S, P)
        return s._refs[k]

    def _acum(s, tip, k):
        return s.harta[tip].get(k, k)

    def _toate(s, progres=None):
        L = [(tip, b) for tip in ('perf', 'style', 'pad') for b in s.tipuri[tip][2] if s._f(tip, b)]
        for k, (tip, b) in enumerate(L):
            if progres:
                progres(k * 100 // len(L))
            for e in s._f(tip, b).intrari:
                yield tip, b, e

    def folosiri(s, tip, b, i, progres=None):
        if tip not in ('sunet', 'pad'):
            return None
        out = []
        for t, x, e in s._toate(progres):
            S, P = s._refs_de(e)
            if (b, i) in {s._acum(tip, k) for k in (S if tip == 'sunet' else P)}:
                r = '%s %s %s' % ({'perf': 'Performance', 'style': 'Style', 'pad': 'Pad'}[t], s.poz(x, e.slot), s.nume(t, x, e.slot))
                if r not in out:
                    out.append(r)
        return out

    def sunete_de(s, tip, b, i):
        """Sunetele user folosite de un performance, style sau pad."""
        S = set()
        for e in s.intrari(tip, b, i):
            S |= s._refs_de(e)[0]
        return sorted(s._acum('sunet', k) for k in S)

    # ------------------------------------------------------------------ sample-uri
    def legaturi(s, e):
        if e.chunk not in s._cache:
            s._cache[e.chunk] = s.s.ref_sunet(e, s.mid, s.did)
        return s._cache[e.chunk]

    def sample_sunet(s, e):
        return s.s.samples_sunet(*s.legaturi(e))

    def octeti(s, sm):
        return sum(s.marime.get(i, 0) for i in sm)

    def octeti_ms(s, fel, i):
        k = s.s.kmp
        return s.octeti(set(k.samples_ms(i) if fel == 'ms' else k.d_samples(k.D[i])))

    def nume_ms(s, fel, i):
        k = s.s.kmp
        return (k.m_nume(k.M[i]) if fel == 'ms' else k.d_nume(k.D[i])).strip() or 'fără nume'

    def zone(s, b, i):
        """Multisample-urile și sample-urile de tobe ale unui sunet."""
        es = s.intrari('sunet', b, i)
        if not es:
            return []
        ms, dr = s.legaturi(es[0])
        return [dict(fel=f, ms=x, text='%s, %s%s' % (s.nume_ms(f, x), pl.mb(s.octeti_ms(f, x)), ', tobe' if f == 'tobe' else ''))
                for f, L in (('ms', ms), ('tobe', dr)) for x in L]

    def leaga(s, b, i, fel, vechi, nou):
        k = s.s.kmp
        a, z = (k.m_id(k.M[vechi]), k.m_id(k.M[nou])) if fel == 'ms' else (k.d_id(k.D[vechi]), k.d_id(k.D[nou]))
        e = s.intrari('sunet', b, i)[0]
        with s.actiune('legătura cu sample-ul'):
            e.pune_date(e.date().replace(a, z))
            s.s.modificate.add(s._rel('sunet', b))

    def _folosite(s):
        m = collections.defaultdict(list)
        for b in s.tipuri['sunet'][2]:
            F = s._f('sunet', b)
            for e in (F.intrari if F else []):
                ms, dr = s.legaturi(e)
                for x in ms:
                    m['ms', x].append((b, e.slot))
                for x in dr:
                    m['tobe', x].append((b, e.slot))
        return m

    def sampleuri(s):
        f = s._folosite()
        k = s.s.kmp
        return [((fel, i), s.nume_ms(fel, i) + (', tobe' if fel == 'tobe' else ''), s.octeti_ms(fel, i), len(f.get((fel, i), [])))
                for fel, n in (('ms', len(k.M)), ('tobe', len(k.D))) for i in range(n)]

    def cine_sample(s, key):
        return [t for t, _ in s.cine_sunete(key)]

    def cine_sunete(s, key):
        return [('%s %s %s' % ('Trusa de tobe' if b.startswith('USERDK') else 'Sunetul', s.poz(b, i), s.nume('sunet', b, i)), ('sunet', b, i)) for b, i in s._folosite().get(tuple(key), [])]

    def bucati(s, key):
        """Sample-urile unui multisample sau ale unei tobe: [(text, locul în PCM sau None)]."""
        fel, i = key
        k = s.s.kmp
        out = []
        for x in (k.samples_ms(i) if fel == 'ms' else k.d_samples(k.D[i])):
            if x >= len(k.S):
                continue
            are = s.marime.get(x, 0)
            out.append(('%s, %s' % (k.s_nume(k.S[x]).strip() or 'fără nume', pl.mb(are) if are else 'lipsă'), k.s_pcm(k.S[x]) if are else None))
        return out

    def wav(s, loc):
        return pa_sunet.wav(s.s.pcm()[loc][3].chunk)

    def prima(s, tip, b, i):
        """Primul sample al unui sunet, pentru ascultare."""
        z = s.zone(b, i) if tip == 'sunet' else []
        return (z[0]['fel'], z[0]['ms']) if z else None

    def verifica(s):
        return pa_verifica.verifica(s.cale)

    # ------------------------------------------------------------------ salvare
    def sampleuri_de_scris(s):
        """Fișierele cu sample-uri pe care salvarea le rescrie (copia de dinainte trebuie să le păstreze)."""
        return [s.s.pe_disc(x) for x in s.s.modificate if x.startswith('PCM/')]

    def salveaza(s, cale_noua=None, progres=None):
        progres = progres or (lambda p, m=None: None)
        dest = cale_noua or s.cale
        if cale_noua:
            if os.path.exists(cale_noua):
                raise ValueError('Există deja un set cu numele %s.' % os.path.basename(cale_noua))
        gata = {}
        hs, hp = s.harta['sunet'], s.harta['pad']
        if hs or hp:
            for tip, b, e in s._toate(lambda p: progres(p * 60 // 100)):
                S, P = s._refs_de(e)
                if not (S & set(hs) or P & set(hp)):
                    continue
                d = bytearray(e.date())
                for off, m, l, pc, opc in pl.refs_sunete_poz(bytes(d)):
                    n = hs.get((pl.DUPA_MSB_LSB[(m, l)], pc))
                    if n:
                        _, d[off], d[off + 1] = pl.BANCI_SUNET[n[0]]
                        d[opc] = n[1]
                for off, x, sl in pl.refs_paduri(bytes(d)):
                    n = hp.get(('USER%02d' % (x - 0x13), sl)) if 0x14 <= x <= 0x1d else None
                    if n:
                        pl.muta_pad(d, off, pl.banca_pad(n[0]), n[1])
                gata[id(e)] = (e, e.chunk, bytes(d))
        mod = set(s.s.modificate)
        vechi = []
        try:
            for tip, b, e in s._toate():
                if id(e) in gata:
                    vechi.append((e, e.chunk))
                    e.pune_date(gata[id(e)][2])
                    mod.add(s._rel(tip, b))
            if cale_noua:
                from kronos_lib import copiaza_folder
                copiaza_folder(s.cale, cale_noua, lambda p: progres(60 + p * 35 // 100))
            for rel in sorted(mod):
                c = os.path.join(dest, *s.s.pe_disc(rel).split('/'))
                tmp = c + '.nou'
                s.s.fisiere[rel].scrie(tmp)
                with open(tmp, 'rb') as f:
                    date = f.read()
                os.remove(tmp)
                scrie_sigur(c, date)
                if not cale_noua and rel.startswith('PCM/'):
                    s.s.fisiere[rel].recitite(c)
        except BaseException:
            for e, c in vechi:
                e.chunk = c
            raise
        if cale_noua:
            for e, c in vechi:
                e.chunk = c
        else:
            s.harta = {'sunet': {}, 'pad': {}}
            s.s.modificate = set()
            s._ist, s._ref, s._salvat = [], [], True
        progres(100)
        return dest
