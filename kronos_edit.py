"""Kronos: modificarea unui set deschis. Totul se face în memorie, cu anulare, și se scrie doar la Salvează.

Mutările țin legăturile: timbrele combi-urilor, programul de tobe (Drum Track) al fiecărui program și sloturile
din set list-uri arată mereu spre același sunet, oriunde ajunge el.
"""
import collections, io, math, os, re, struct, unicodedata, time, wave
from contextlib import contextmanager
import kronos_lib as kl

LUNG_NUME = 24
P_TOBE_NR, P_TOBE_BANCA = 2688, 2689        # programul de Drum Track (verificat pe setul de fabrică)
SLOT, SLOTURI = 542, 128
LISTA = LUNG_NUME + SLOT * SLOTURI + 16
SDB_LISTA, SDB_SLOT = 3612, 28
NUME_TIP = {'prog': 'program', 'combi': 'combi'}
NOTE = ['Do', 'Do diez', 'Re', 'Re diez', 'Mi', 'Fa', 'Fa diez', 'Sol', 'Sol diez', 'La', 'La diez', 'Si']


def nota(n):
    return '%s %d' % (NOTE[n % 12], n // 12 - 1)


def ascii_nume(t, lung):
    """Claviatura știe doar litere simple: ș devine s, ă devine a."""
    t = unicodedata.normalize('NFKD', t).encode('ascii', 'ignore').decode('ascii')
    return ''.join(c for c in t if 32 <= ord(c) < 127).strip()[:lung].strip()


def bloc(n, sel, poz):
    """Noua ordine (indici vechi) după ce elementele sel ajung împreună de la poziția poz."""
    sel = sorted(sel)
    rest = [i for i in range(n) if i not in set(sel)]
    poz = max(0, min(poz, len(rest)))
    return rest[:poz] + sel + rest[poz:]


# câmpurile unui timbru (Korg, CombiAndSongTimbreSet.txt): octetul, bitul, câți biți, cu semn, numărul parametrului (PID, cu TYP 4)
CAMPURI = {'banca': (1, 0, 8, False, 8), 'program': (0, 0, 8, False, 9), 'canal': (2, 0, 5, False, 10), 'stare': (2, 5, 3, False, 11),
           'volum': (5, 0, 8, False, 2), 'transpunere': (7, 0, 8, True, 22), 'acordaj': (8, 0, 16, True, 23), 'pan': (14, 0, 8, False, 1),
           'send1': (15, 0, 8, False, 3), 'send2': (16, 0, 8, False, 4), 'scala_prog': (34, 5, 1, False, 28), 'mut': (34, 7, 1, False, 14),
           'sus': (37, 0, 8, False, 29), 'jos': (38, 0, 8, False, 31), 'vsus': (40, 0, 8, False, 33), 'vjos': (41, 0, 8, False, 35),
           'ribbon': (32, 7, 1, False, 44)}


def _camp(r, k):
    o, sh, n, semn, _ = CAMPURI[k]
    x = r[o] << 8 | r[o + 1] if n == 16 else r[o] >> sh & (1 << n) - 1
    return x - (1 << n) if semn and x >> n - 1 else x


def _simplu(t):
    """Fără diacritice și fără litere mari, pentru căutare."""
    return ''.join(c for c in unicodedata.normalize('NFD', t.lower()) if not unicodedata.combining(c)).strip()


def _gaseste_global(d):
    o = 28              # după antet, bucățile stau una după alta: numele, lungimea, 4 octeți, datele
    while o + 12 <= len(d):
        n = int.from_bytes(d[o + 4:o + 8], 'big')
        if d[o:o + 4] == b'GLB1':
            return o + 12 if n == GLOBAL and o + 12 + n <= len(d) else None
        o += 12 + n
    return None


def timbru_diferente(a, b):
    """[(parametrul, valoarea)] ca timbrul a să devină b, sau None dacă diferă și ceva din afara câmpurilor știute."""
    x = bytearray(a)
    L = []
    for k, (o, sh, n, semn, pid) in CAMPURI.items():
        if _camp(a, k) != _camp(b, k):
            L.append((pid, _camp(b, k)))
            if n == 16:
                x[o:o + 2] = b[o:o + 2]
            else:
                m = ((1 << n) - 1) << sh
                x[o] = x[o] & ~m & 255 | b[o] & m
    return L if x == b else None


GLOBAL = 24708           # cât are bucata GLB1


class Editor:
    baza = 0
    glob = None         # unde încep setările din Global, dacă setul le are

    def __init__(s, sid, progres=None):
        progres = progres or (lambda p, m=None: None)
        progres(5)
        s.k = kl.KronosSet(sid)
        s.p = s.k.pcg
        s.d = s.p.d
        s.ss = s.k.ss
        s.id, s.folder, s.base = sid, s.k.folder, s.k.base
        s._istoric, s._refacut, s._tr, s._salvat = [], [], None, 0
        s._idx = s._ms = None
        s.stampila = os.path.getmtime(sid)
        s._gaseste_liste()
        s.glob = _gaseste_global(s.d)
        progres(30)
        n = max(len(s.ss.idx), 1)
        for k, i in enumerate(s.ss.idx):
            s.ss.size(i)
            progres(30 + k * 65 // n)
        progres(100)

    @classmethod
    def pe_date(cls, p):
        """Doar pentru set list-urile din octeții unui set care tocmai se scrie (la adus)."""
        e = cls.__new__(cls)
        e.p, e.d, e.glob = p, p.d, None
        e._istoric, e._refacut, e._tr, e._salvat, e._idx, e._ms = [], [], None, 0, None, None
        e._gaseste_liste()
        return e

    @property
    def nume_set(s):
        f = os.path.basename(s.folder)
        return f or s.base

    # ------------------------------------------------------------------ anulare
    @contextmanager
    def actiune(s, eticheta):
        if s._tr is not None:           # o acțiune în alta: rămâne o singură schimbare, a celei de afară
            yield
            return
        s._tr = []
        try:
            yield
        except Exception:
            for off, vechi, nou in reversed(s._tr):
                s.d[off:off + len(vechi)] = vechi
            s._tr = None
            s._uita()
            raise
        tr, s._tr = s._tr, None
        if tr:
            if s._salvat > len(s._istoric):
                s._salvat = -1
            s._istoric.append((eticheta, tr))
            s._refacut = []
            if len(s._istoric) > 200:
                s._istoric.pop(0)
                s._salvat -= 1
        s._uita()

    def _w(s, off, b):
        v = bytes(s.d[off:off + len(b)])
        b = bytes(b)
        if v != b:
            s._tr.append((off, v, b))
            s.d[off:off + len(b)] = b

    def _uita(s):
        s._idx = s._ms = None

    def anuleaza(s):
        if not s._istoric:
            return None
        e, tr = s._istoric.pop()
        for off, vechi, nou in reversed(tr):
            s.d[off:off + len(vechi)] = vechi
        s._refacut.append((e, tr))
        s._uita()
        return e

    def refa(s):
        if not s._refacut:
            return None
        e, tr = s._refacut.pop()
        for off, vechi, nou in tr:
            s.d[off:off + len(nou)] = nou
        s._istoric.append((e, tr))
        s._uita()
        return e

    @property
    def modificat(s):
        return s._salvat != len(s._istoric)

    # ------------------------------------------------------------------ bănci
    def _off(s, tip, b, i):
        return (s.p.prog if tip == 'prog' else s.p.combi)(b, i)

    def nume(s, tip, b, i):
        return kl.pname(s.d, s._off(tip, b, i)[0])

    def e_gol(s, tip, b, i):
        return s.nume(tip, b, i) in (kl.INIT_PROG if tip == 'prog' else kl.INIT_COMBI)

    def locuri(s, tip, b):
        return s.p.count(tip, b)

    def banci(s, tip):
        out = []
        for b in (s.p.prog_banks() if tip == 'prog' else s.p.combi_banks()):
            n = sum(not s.e_gol(tip, b, i) for i in range(s.locuri(tip, b)))
            out.append((b, '%s, %d ocupate%s' % (b, n, ', EXi' if tip == 'prog' and s.p.is_exi_bank(b) else '')))
        return out

    def poz(s, b, i):
        return '%s %03d' % (b, i)

    def randuri(s, tip, b):
        """[(poziția, numele, MB)] pentru toate locurile din bancă."""
        out = []
        for i in range(s.locuri(tip, b)):
            if s.e_gol(tip, b, i):
                out.append(('%03d' % i, 'gol', ''))
                continue
            n = sum(s.ss.size(m) for m in s.k.ms_element(tip, b, i)[0] if s.ss.has(m))
            out.append(('%03d' % i, s.nume(tip, b, i), kl.mb(n) if n else ''))
        return out

    def cauta_sloturi(s, text):
        """[(set list, slot, nume)] din toate set list-urile: întâi cele care încep cu textul."""
        text = _simplu(text)
        out = []
        for L in range(s.nr_liste):
            for i in range(SLOTURI):
                if not s.slot_gol(L, i):
                    n = s.slot_nume(L, i)
                    if text in _simplu(n):
                        out.append((L, i, n))
        return sorted(out, key=lambda x: not _simplu(x[2]).startswith(text))

    def cauta(s, text, tipuri=('combi', 'prog')):
        text = _simplu(text)
        out = []
        for tip in tipuri:
            for b in (s.p.prog_banks() if tip == 'prog' else s.p.combi_banks()):
                for i in range(s.locuri(tip, b)):
                    if not s.e_gol(tip, b, i) and text in _simplu(s.nume(tip, b, i)):
                        out.append((tip, b, i))
        return out

    # ------------------------------------------------------------------ legături
    def _indexuri(s):
        """Cine folosește fiecare program și combi."""
        if s._idx is None:
            c = collections.defaultdict(list)
            for cb in s.p.combi_banks():
                for ci in range(s.locuri('combi', cb)):
                    if s.e_gol('combi', cb, ci):
                        continue
                    o = s._off('combi', cb, ci)[0] + kl.TIMBRES
                    for t in range(16):
                        q = o + t * kl.TIMBRE_SIZE
                        if (s.d[q + 2] >> 5) & 7 in (1, 2):
                            c['prog', kl.ID_PB.get(s.d[q + 1]), s.d[q]].append(('timbru', cb, ci, t))
            for pb in s.p.prog_banks():
                for pi in range(s.locuri('prog', pb)):
                    if s.e_gol('prog', pb, pi):
                        continue
                    o = s._off('prog', pb, pi)[0]
                    c['prog', kl.ID_PB.get(s.d[o + P_TOBE_BANCA]), s.d[o + P_TOBE_NR]].append(('tobe', pb, pi, 0))
            for L in range(s.nr_liste):
                for i in range(SLOTURI):
                    if not s.slot_gol(L, i):
                        t = s.slot_tinta(L, i)
                        if t:
                            c[t].append(('slot', L, i, 0))
            s._idx = c
        return s._idx

    def in_liste(s, tip, b, i):
        """Set list-urile și sloturile în care e pus sunetul: [(set list, slot)]."""
        return sorted({(x, y) for ce, x, y, t in s._indexuri().get((tip, b, i), []) if ce == 'slot' and not s.slot_gol(x, y)})

    def folosiri(s, tip, b, i):
        out = []
        for ce, x, y, t in s._indexuri().get((tip, b, i), []):
            if ce == 'timbru':
                out.append('Combi %s %s, timbrul %d' % (s.poz(x, y), s.nume('combi', x, y), t + 1))
            elif ce == 'slot':
                out.append('%s, %s' % (s.spune_slot(x, y), s.slot_nume(x, y)))
            else:
                out.append('Drum Track la programul %s %s' % (s.poz(x, y), s.nume('prog', x, y)))
        return out

    def _permuta(s, tip, harta):
        harta = {a: b for a, b in harta.items() if a != b}
        if not harta:
            return
        assert set(harta) == set(harta.values())
        if tip == 'prog':
            for a, b in harta.items():
                if s.p.is_exi_bank(a[0]) != s.p.is_exi_bank(b[0]):
                    raise ValueError('%s și %s sunt bănci de feluri diferite (HD-1 și EXi), nu pot schimba programe.' % (a[0], b[0]))
        rec = {}
        for a in harta:
            o, sz = s._off(tip, *a)
            rec[a] = bytes(s.d[o:o + sz])
        for a, b in harta.items():
            s._w(s._off(tip, *b)[0], rec[a])
        if tip == 'prog':
            for cb in s.p.combi_banks():
                for ci in range(s.locuri('combi', cb)):
                    o = s._off('combi', cb, ci)[0] + kl.TIMBRES
                    for t in range(16):
                        q = o + t * kl.TIMBRE_SIZE
                        n = harta.get((kl.ID_PB.get(s.d[q + 1]), s.d[q]))
                        if n:
                            s._w(q, bytes((n[1], kl.PB_ID[n[0]])))
            for pb in s.p.prog_banks():
                for pi in range(s.locuri('prog', pb)):
                    o = s._off('prog', pb, pi)[0]
                    n = harta.get((kl.ID_PB.get(s.d[o + P_TOBE_BANCA]), s.d[o + P_TOBE_NR]))
                    if n:
                        s._w(o + P_TOBE_NR, bytes((n[1], kl.PB_ID[n[0]])))
        for L in range(s.nr_liste):
            for i in range(SLOTURI):
                t = s.slot_tinta(L, i)
                if t and t[0] == tip and t[1:] in harta:
                    s._pune_tinta(s._slot(L, i), tip, *harta[t[1:]])

    def muta_bloc(s, tip, b, sel, poz):
        """Mută în aceeași bancă; celelalte se dau la o parte."""
        n = s.locuri(tip, b)
        ordine = bloc(n, sel, poz)
        with s.actiune('mutarea'):
            s._permuta(tip, {(b, v): (b, k) for k, v in enumerate(ordine)})
        return [ordine.index(i) for i in sorted(sel)]

    def schimba(s, tip, A, B):
        """Schimbă locurile între ele, pereche cu pereche."""
        if set(A) & set(B):
            raise ValueError('Locurile se suprapun.')
        h = {}
        for a, b in zip(A, B):
            h[a] = b
            h[b] = a
        with s.actiune('mutarea'):
            s._permuta(tip, h)

    def strange(s, tip, b):
        n = s.locuri(tip, b)
        ordine = sorted(range(n), key=lambda i: s.e_gol(tip, b, i))
        with s.actiune('strângerea golurilor'):
            s._permuta(tip, {(b, v): (b, k) for k, v in enumerate(ordine)})

    def ordoneaza(s, tip, b):
        n = s.locuri(tip, b)
        ordine = sorted(range(n), key=lambda i: (s.e_gol(tip, b, i), s.nume(tip, b, i).lower(), i))
        with s.actiune('ordonarea'):
            s._permuta(tip, {(b, v): (b, k) for k, v in enumerate(ordine)})

    def _init(s, tip, b):
        for c in ([b] + (s.p.prog_banks() if tip == 'prog' else s.p.combi_banks())):
            if tip == 'prog' and s.p.is_exi_bank(c) != s.p.is_exi_bank(b):
                continue
            for i in range(s.locuri(tip, c)):
                if s.e_gol(tip, c, i):
                    o, sz = s._off(tip, c, i)
                    return bytes(s.d[o:o + sz])
        raise ValueError('Nu am în set niciun loc gol de unde să iau un sunet Init.')

    def sterge(s, tip, b, sel):
        g = s._init(tip, b)
        with s.actiune('ștergerea'):
            for i in sel:
                s._w(s._off(tip, b, i)[0], g)

    def duplica(s, tip, A, B):
        with s.actiune('copierea'):
            for a, b in zip(A, B):
                if not s.e_gol(tip, *b):
                    raise ValueError('%s e ocupat.' % s.poz(*b))
                if tip == 'prog' and s.p.is_exi_bank(a[0]) != s.p.is_exi_bank(b[0]):
                    raise ValueError('%s și %s sunt bănci de feluri diferite (HD-1 și EXi).' % (a[0], b[0]))
                o, sz = s._off(tip, *a)
                s._w(s._off(tip, *b)[0], s.d[o:o + sz])

    def _nume_bytes(s, off, t):
        pad = b' ' if s.d[off + LUNG_NUME - 1] == 32 else b'\0'
        return t.encode('ascii').ljust(LUNG_NUME, pad)

    def redenumeste(s, tip, b, i, t, si_sloturi=True):
        t = ascii_nume(t, LUNG_NUME)
        if not t:
            raise ValueError('Numele e gol.')
        o = s._off(tip, b, i)[0]
        vechi = s.nume(tip, b, i)
        sl = [(x, y) for ce, x, y, _ in s._indexuri().get((tip, b, i), []) if ce == 'slot'] if si_sloturi else []
        with s.actiune('redenumirea'):
            s._w(o, s._nume_bytes(o, t))
            for L, k in sl:
                if s.slot_nume(L, k) == vechi:
                    s._nume_slot(L, k, t)
        return t

    def sw_octava(s, tip, b, sel):
        with s.actiune('SW1 și SW2 pe octavă'):
            for i in sel:
                if not s.e_gol(tip, b, i):
                    s._w(s._off(tip, b, i)[0] + (kl.P_SW1 if tip == 'prog' else kl.C_SW1), b'\x03\x04')

    # ------------------------------------------------------------------ timbrele unui combi
    def timbre(s, b, i):
        o = s._off('combi', b, i)[0] + kl.TIMBRES
        out = []
        for t in range(16):
            q = o + t * kl.TIMBRE_SIZE
            if (s.d[q + 2] >> 5) & 7 in (1, 2):
                out.append((t, kl.ID_PB.get(s.d[q + 1]), s.d[q]))
        return out

    # ------------------------------------------------------------------ scala, terța, transpunerea
    def _tq(s, b, i, t):
        return s._off('combi', b, i)[0] + kl.TIMBRES + t * kl.TIMBRE_SIZE

    def scala(s, tip, b, i):
        """(tipul scalei, tonul): 12 = User Octave 01 (coma)."""
        o = s._off(tip, b, i)[0] + (4793 if tip == 'combi' else 2569)
        return s.d[o], s.d[o + 1]

    def pune_scala(s, tip, b, i, tipsc, ton):
        o = s._off(tip, b, i)[0] + (4793 if tip == 'combi' else 2569)
        with s.actiune('scala'):
            s._w(o, bytes((tipsc, ton)))

    def timbre_terta(s, b, i):
        """Timbrele care fac terța: programul are în nume TERT, sau ascultă de scala lui și ea e User Octave."""
        out = []
        for t in range(16):
            q = s._tq(b, i, t)
            pb = kl.ID_PB.get(s.d[q + 1])
            if pb not in s.p.pidx or s.e_gol('prog', pb, s.d[q]):
                continue
            nume = s.nume('prog', pb, s.d[q]).upper()
            po = s._off('prog', pb, s.d[q])[0]
            if 'TERT' in nume or 'TERȚ' in nume or ((s.d[q + 34] & 0x20) and s.d[po + 2569] >= 11 and (s.d[q + 2] >> 5) & 7):
                out.append(t)
        return out

    def timbru_pornit(s, b, i, t):
        return (s.d[s._tq(b, i, t) + 2] >> 5) & 7 != 0

    def porneste_timbre(s, b, i, L, pornit):
        with s.actiune('terța pornită' if pornit else 'terța oprită'):
            for t in L:
                q = s._tq(b, i, t)
                s._w(q + 2, bytes(((s.d[q + 2] & 0x1F) | ((1 if pornit else 0) << 5),)))

    def transpunere_timbre(s, b, i):
        return [s.d[s._tq(b, i, t) + 7] - (256 if s.d[s._tq(b, i, t) + 7] > 127 else 0) for t in range(16)]

    def transpune_combi(s, b, i, baza, n):
        """Fiecare timbru = transpunerea lui de bază + n semitonuri."""
        with s.actiune('transpunerea'):
            for t in range(16):
                v = max(-60, min(60, baza[t] + n))
                s._w(s._tq(b, i, t) + 7, bytes((v & 255,)))

    def copie_program(s, pb, pi, ce='programului'):
        """Copia programului în ultima bancă liberă de același fel. Întoarce (banca, locul)."""
        po, sz = s._off('prog', pb, pi)
        exi = s.p.is_exi_bank(pb)
        for bb in reversed(s.p.prog_banks()):
            if not bb.startswith('U-') or s.p.is_exi_bank(bb) != exi or s._off('prog', bb, 0)[1] != sz:
                continue
            for k in range(s.locuri('prog', bb) - 1, -1, -1):
                if s.e_gol('prog', bb, k):
                    s._w(s._off('prog', bb, k)[0], bytes(s.d[po:po + sz]))
                    return bb, k
        raise ValueError('Nu mai e loc liber pentru copia %s.' % ce)

    def ton_terta(s, b, i, ton):
        """Mută terța pe alt ton fără să atingă alte combi-uri: copie a programului de terță în ultima bancă liberă de același fel."""
        noi = []
        with s.actiune('tonul terței'):
            for t in s.timbre_terta(b, i):
                q = s._tq(b, i, t)
                pb, pi = kl.ID_PB.get(s.d[q + 1]), s.d[q]
                po, sz = s._off('prog', pb, pi)
                if s.d[po + 2570] == ton:
                    continue
                loc = s.copie_program(pb, pi, 'programului de terță')
                no = s._off('prog', *loc)[0]
                s._w(no + 2570, bytes((ton,)))
                TON = ['DO', 'DO#', 'RE', 'MIb', 'MI', 'FA', 'FA#', 'SOL', 'SOL#', 'LA', 'SIb', 'SI']
                vechi = s.nume('prog', pb, pi).split()
                for k, w in enumerate(vechi):           # TERTA LA MINOR -> TERTA RE MINOR
                    if w.upper().rstrip('#B') in ('DO', 'RE', 'MI', 'FA', 'SOL', 'LA', 'SI') and len(w) <= 4:
                        vechi[k] = TON[ton]
                        break
                else:
                    vechi.append(TON[ton])
                nume = ascii_nume(' '.join(vechi)[:LUNG_NUME], LUNG_NUME)
                s._w(no, s._nume_bytes(no, nume))
                s._w(q, bytes((loc[1], kl.PB_ID[loc[0]])))
                noi.append(loc)
        s._ms = None
        return noi

    def timbru_octeti(s, b, i, t):
        q = s._tq(b, i, t)
        return bytes(s.d[q:q + kl.TIMBRE_SIZE])

    def timbru(s, b, i, t):
        """Toate câmpurile unui timbru, pe nume (vezi CAMPURI)."""
        r = s.timbru_octeti(b, i, t)
        return {k: _camp(r, k) for k in CAMPURI}

    def pune_camp(s, b, i, t, eticheta, **v):
        q = s._tq(b, i, t)
        r = bytearray(s.d[q:q + kl.TIMBRE_SIZE])
        for k, x in v.items():
            o, sh, n, semn, _ = CAMPURI[k]
            if n == 16:
                r[o:o + 2] = (x & 0xFFFF).to_bytes(2, 'big')
            else:
                m = ((1 << n) - 1) << sh
                r[o] = r[o] & ~m & 255 | (x << sh) & m
        s.pune_octeti(eticheta, q, r, True)

    def pune_octeti(s, eticheta, q, r, contopeste=False):
        """Scrie r la q. contopeste: săgeata ținută apăsată face o singură anulare."""
        acum, cheie = time.monotonic(), (eticheta, q)
        I = s._istoric
        n0 = len(I)
        with s.actiune(eticheta):
            s._w(q, r)
        if contopeste and s._ult_camp[0] == cheie and acum - s._ult_camp[1] < 1.5 and len(I) == n0 + 1 and n0 and I[-2][0] == eticheta and s._ult_camp[2] is I[-2] and s._salvat != n0:
            vechi = I.pop(-2)
            I[-1] = (eticheta, vechi[1] + I[-1][1])
        s._ult_camp = cheie, acum, I[-1] if I else None

    _ult_camp = None, 0, None

    def schimba_timbre(s, b, i, t, u):
        """Două timbre fac schimb de locuri, cu tot ce țin de ele."""
        x, y = s.timbru_octeti(b, i, t), s.timbru_octeti(b, i, u)
        with s.actiune('mutarea timbrului'):
            s._w(s._tq(b, i, t), y)
            s._w(s._tq(b, i, u), x)

    def lipeste_timbru(s, b, i, t, octeti):
        with s.actiune('lipirea timbrului'):
            s._w(s._tq(b, i, t), octeti)

    def combi_nou(s, b, i, nume, P):
        """Combi făcut din programele P [(banca, numărul)], suprapuse pe toată claviatura. Efectele sunt ale primului program:
        el trece prin insert-urile lui, celelalte merg direct, cu trimiterile lor spre efectele master."""
        if not s.e_gol('combi', b, i):
            raise ValueError('%s e ocupat.' % s.poz(b, i))
        if not 1 <= len(P) <= 16:
            raise ValueError('Un combi are de la 1 la 16 timbre.')
        nume = ascii_nume(nume, LUNG_NUME)
        if not nume or nume in kl.INIT_COMBI:
            raise ValueError('Dă-i un nume.')
        c = bytearray(s._init('combi', b))
        for k, (pb, pi) in enumerate(P):
            o, z = s._off('prog', pb, pi)
            p = s.d[o:o + z]
            if not k:
                c[24:1190] = p[24:1190]
            q = kl.TIMBRES + k * kl.TIMBRE_SIZE
            s._program_in_timbru(c, k, pb, pi)
            c[q + 29] = c[q + 29] & 0xE0 | (p[2565] & 31 if not k else 0)
        for k in range(len(P), 16):
            c[kl.TIMBRES + k * kl.TIMBRE_SIZE + 2] &= 0x1F
        o = s._off('combi', b, i)[0]
        with s.actiune('combi-ul nou'):
            s._w(o, bytes(c))
            s._w(o, s._nume_bytes(o, nume))

    def combi_impartit(s, b, i, nume, stg, dr, n, canal=0):
        """Combi nou din două sunete (tip, banca, nr): stg cântă sub nota n, dr de la n în sus. Pornește de la sunetul din dreapta, cu
        efectele lui; insert-urile celui din stânga vin pe locurile libere. Întoarce True dacă au încăput."""
        import efecte as fx
        if not s.e_gol('combi', b, i):
            raise ValueError('%s e ocupat.' % s.poz(b, i))
        nume = ascii_nume(nume, LUNG_NUME)
        if not nume or nume in kl.INIT_COMBI:
            raise ValueError('Dă-i un nume.')
        Z = kl.TIMBRE_SIZE
        tq = lambda t: kl.TIMBRES + t * Z

        def ca_combi(v):
            """(octeții unui combi, timbrele care contează)"""
            tip, vb, vi = v
            o, z = s._off(tip, vb, vi)
            if tip == 'combi':
                c, terte = bytearray(s.d[o:o + z]), s.timbre_terta(vb, vi)
                return c, [t for t in range(16) if (c[tq(t) + 2] >> 5 in (1, 2) or t in terte) and c[tq(t) + 2] & 31 in (16, canal)]
            c = bytearray(s._init('combi', b))
            s._program_in_timbru(c, 0, vb, vi)
            c[24:1190] = s.d[o + 24:o + 1190]
            c[tq(0) + 29] = c[tq(0) + 29] & 0xE0 | s.d[o + 2565] & 31
            for t in range(1, 16):
                c[tq(t) + 2] &= 0x1F
            return c, [0]

        def lant(c, T):
            """Insert-urile prin care trec timbrele T."""
            out = set()
            for t in T:
                k = c[tq(t) + 29] & 31
                while 1 <= k <= 12 and k - 1 not in out:
                    out.add(k - 1)
                    h = fx.ANTET[k - 1]
                    k = c[h + 2] & 15 if c[h + 1] & 128 else 0
            return sorted(out)

        c, D = ca_combi(dr)
        a, L = ca_combi(stg)
        for x, T, camp, val in ((c, D, 'jos', n), (a, L, 'sus', n - 1)):
            o = CAMPURI[camp][0]
            for t in list(T):
                q = tq(t)
                x[q + o] = max(x[q + o], val) if camp == 'jos' else min(x[q + o], val)
                if x[q + CAMPURI['jos'][0]] > x[q + CAMPURI['sus'][0]]:         # timbrul cânta doar în partea cealaltă
                    x[q + 2] &= 0x1F
                    T.remove(t)
        if not D or not L:
            raise ValueError('Sunetul din %s nu cântă deloc în partea aceea a claviaturii. Alege altă clapă.' % ('dreapta' if not D else 'stânga'))
        def mut(x, t):
            q = tq(t)
            b_ = kl.ID_PB.get(x[q + 1])
            return bool(x[q + 34] & 128 or not x[q + 5] or b_ in s.p.pidx and s.e_gol('prog', b_, x[q]))
        L = [t for t in L if not mut(a, t)] or L
        locuri = [t for t in range(16) if t not in D and not c[tq(t) + 2] >> 5]
        for ce in (lambda t: mut(c, t), lambda t: not c[tq(t) + 2] >> 5):      # nu încap: întâi pleacă timbrele care oricum nu se aud
            for t in [t for t in D if ce(t)]:
                if len(locuri) < len(L) and len(D) > 1:
                    D.remove(t)
                    locuri.append(t)
        if len(locuri) < len(L):
            L = [t for t in L if a[tq(t) + 2] >> 5] or L
        if len(locuri) < len(L):
            raise ValueError('Împreună au %d timbre, iar un combi are loc doar de 16. Alege un sunet mai simplu într-o parte.' % (16 - len(locuri) + len(L)))
        I = lant(a, L)
        liber = [k for k in range(12) if not c[fx.ANTET[k]] and k not in lant(c, range(16))]
        incap = len(I) <= len(liber)
        H = {k: liber[j] for j, k in enumerate(I)} if incap else {}
        for k, j in H.items():
            x, y = fx.ANTET[k] - 64, fx.ANTET[j] - 64
            c[y:y + 74] = a[x:x + 74]
            if a[x + 65] & 128 and (a[x + 66] & 15) - 1 in H:
                c[y + 66] = c[y + 66] & 0xF0 | H[(a[x + 66] & 15) - 1] + 1
        for t, u in zip(L, locuri):
            r = bytearray(a[tq(t):tq(t) + Z])
            k = r[29] & 31
            if 1 <= k <= 12:
                if incap:
                    r[29] = r[29] & 0xE0 | H[k - 1] + 1
                else:
                    r[15], r[16] = (a[x] for x in fx.trimiteri(a, t))
                    r[29] &= 0xE0
            c[tq(u):tq(u) + Z] = r
        o = s._off('combi', b, i)[0]
        with s.actiune('combi-ul împărțit'):
            s._w(o, bytes(c))
            s._w(o, s._nume_bytes(o, nume))
        return incap

    def _program_in_timbru(s, c, t, pb, pi):
        """Pune un program pe timbrul t din octeții c ai unui combi: pornit, pe canalul global, cu trimiterile lui."""
        o, z = s._off('prog', pb, pi)
        p, exi, q = s.d[o:o + z], s.p.is_exi_bank(pb), kl.TIMBRES + t * kl.TIMBRE_SIZE
        c[q], c[q + 1] = pi, kl.PB_ID[pb]
        c[q + 2] = 1 << 5 | 16
        c[q + 5] = 100
        c[q + 15], c[q + 16] = p[2864:2866] if exi else p[3196:3198]

    def pune_timbru(s, b, i, t, pb, pi):
        q = s._off('combi', b, i)[0] + kl.TIMBRES + t * kl.TIMBRE_SIZE
        with s.actiune('schimbarea timbrului'):
            s._w(q, bytes((pi, kl.PB_ID[pb])))

    # ------------------------------------------------------------------ sample-uri
    def zone(s, b, i):
        """Zonele active ale unui program: ce sample folosește fiecare."""
        o = s._off('prog', b, i)[0]
        mode = s.d[o + kl.OSCMODE] & 7
        out = []
        if mode == 3:
            return out
        for osc in range(2):
            if osc and mode not in (1, 5):
                continue
            for z in range(8):
                q = o + kl.ZONE0 + osc * kl.OSC_STRIDE + z * kl.ZONE_STRIDE
                r = s.d[q:q + 22]
                if r[0] not in (1, 2) or (mode in (2, 5) and not r[0]):
                    continue
                num = r[18] | r[19] << 8
                e = dict(osc=osc, zona=z, ms=None)
                if mode in (2, 5):
                    e['text'] = 'set de tobe'
                    if z:
                        continue
                elif r[0] == 2:
                    e['text'] = 'wave sequence'
                elif (s.k.U and bytes(r[1:16]) == s.k.U[:15]) or (r[1:5] == b'KORG' and r[16] == 2):
                    e['ms'] = num
                    e['text'] = '%s, %s' % (s.ss.nume_ms(num), kl.mb(s.ss.size(num))) if s.ss.has(num) else 'sample lipsă, numărul %d' % num
                elif r[1:5] == b'KORG':
                    e['text'] = 'sample Korg, %s, numărul %d' % ('ROM' if r[16] == 0 else 'banca EXs %d' % r[16], num)
                else:
                    e['text'] = 'sample din alt set, lipsă'
                out.append(e)
        return out

    def leaga(s, b, i, osc, z, ms):
        """Pune multisample-ul ms din set pe o zonă activă a programului."""
        o = s._off('prog', b, i)[0]
        if (s.d[o + kl.OSCMODE] & 7) not in (0, 1):
            raise ValueError('Doar programele HD-1 obișnuite folosesc multisample-uri.')
        if not s.k.U:
            raise ValueError('Setul nu are sample-uri proprii.')
        q = o + kl.ZONE0 + osc * kl.OSC_STRIDE + z * kl.ZONE_STRIDE
        with s.actiune('legătura cu sample-ul'):
            s._w(q, bytes((1,)) + s.k.U + bytes((0, ms & 255, ms >> 8)))

    def folosiri_ms(s):
        """multisample -> programele care îl folosesc."""
        if s._ms is None:
            m = collections.defaultdict(list)
            for b in s.p.prog_banks():
                for i in range(s.locuri('prog', b)):
                    if not s.e_gol('prog', b, i):
                        for k in s.k.ms_program(b, i)[0]:
                            m[k].append((b, i))
            s._ms = m
        return s._ms

    def sampleuri(s):
        """[(id, nume, octeți, nr. programe)]"""
        f = s.folosiri_ms()
        return [(i, s.ss.nume_ms(i), s.ss.size(i), len(f.get(i, []))) for i in sorted(s.ss.idx)]

    def cine_sample(s, ms):
        return [t for t, _ in s.cine_sunete(ms)]

    def cine_sunete(s, ms):
        """Programele care folosesc sample-ul și combi-urile lor: [(text, (tip, bancă, număr))]."""
        out = []
        idx = s._indexuri()
        for b, i in s.folosiri_ms().get(ms, []):
            out.append(('Program %s %s' % (s.poz(b, i), s.nume('prog', b, i)), ('prog', b, i)))
            vazut = set()
            for ce, x, y, t in idx.get(('prog', b, i), []):
                if ce == 'timbru' and (x, y) not in vazut:
                    vazut.add((x, y))
                    out.append(('Combi %s %s, prin %s' % (s.poz(x, y), s.nume('combi', x, y), s.nume('prog', b, i)), ('combi', x, y)))
        return out

    def bucati(s, ms):
        """Sample-urile unui multisample: [(text, fișier sau None)]."""
        out = []
        try:
            b = open(s.ss.kmp_path(ms), 'rb').read()
        except OSError:
            return out
        jos = 0
        for n, o, l in kl.kchunks(b):
            if n != b'RLP1':
                continue
            for j in range(o + 8, o + 8 + l, 18):
                sus = b[j + 1] & 127
                fn = b[j + 6:j + 18].decode('latin1').strip('\0 ')
                cale = None
                nume = 'fără sample'
                if fn and fn != 'SKIPPEDSAMPL':
                    cale = os.path.join(s.ss.ksf_folder(ms), fn)
                    nume = nume_ksf(cale) or fn
                    if not os.path.exists(cale):
                        cale, nume = None, fn + ', lipsă'
                out.append(('%s până la %s, %s' % (nota(jos), nota(sus), nume), cale))
                jos = sus + 1
        return out

    # ------------------------------------------------------------------ ștergerea sample-urilor (direct pe disc, în copia de lucru)
    def sterge_ms(s, ms, la_cos):
        """Scoate multisample-ul din set: KMP-ul și folderul lui merg la coș, iar KSC-urile nu-l mai pomenesc.
        Programele care îl foloseau rămân fără sunetul lui."""
        ss = s.ss
        nume = ss.idx[ms]
        kmp, fold = ss.kmp_path(ms), ss.ksf_folder(ms)
        L = list(ss.ksc)
        for k, l in enumerate(L):
            if l.strip() == nume:
                del L[k]
                break
        U = [l for l in ss.ub if not re.match(r'#>>uuid:[0-9a-f-]+\.MS%d\.' % ms, l)]
        kl.wr_lines(os.path.join(ss.folder, ss.base + '.KSC'), L)
        if ss.ub:
            kl.wr_lines(os.path.join(ss.folder, ss.base + '_UserBank.KSC'), U)
        if os.path.exists(kmp):
            la_cos(kmp)
        if os.path.isdir(fold) and not any(os.path.splitext(x)[0] == os.path.splitext(nume)[0] for x in ss.kmps if x != nume):
            la_cos(fold)
        s._reia_sampleuri()

    def sterge_nota(s, ms, k, la_cos):
        """Scoate un sample (o notă) din multisample; zona de clape trece la sample-ul vecin."""
        p = s.ss.kmp_path(ms)
        b = bytearray(open(p, 'rb').read())
        ch = {n: (o, l) for n, o, l in kl.kchunks(bytes(b))}
        o, l = ch[b'RLP1']
        n = l // 18
        if n <= 1:
            raise ValueError('E singurul sample din el. Șterge tot multisample-ul.')
        fn = bytes(b[o + 8 + k * 18 + 6:o + 8 + k * 18 + 18]).decode('latin1').strip('\0 ')
        out = bytearray()
        for nume, oo, ll in kl.kchunks(bytes(b)):
            date = bytearray(b[oo + 8:oo + 8 + ll])
            pas = {b'RLP1': 18, b'RLP2': ll // n if ll % n == 0 else 0, b'RLP3': ll // n if ll % n == 0 else 0}.get(nume)
            if pas:
                del date[k * pas:(k + 1) * pas]
                if nume == b'RLP1' and k == n - 1:          # ultimul acoperă iar până sus
                    date[(n - 2) * 18 + 1] = (date[(n - 2) * 18 + 1] & 0x80) | 127
            if nume == b'MSP1' and len(date) > 16:
                date[16] = max(1, date[16] - 1)
            out += nume + struct.pack('>I', len(date)) + date
        open(p, 'wb').write(bytes(out))
        if fn and fn != 'SKIPPEDSAMPL':
            rest = [bytes(out[j + 6:j + 18]).decode('latin1').strip('\0 ') for nn, oo, ll in kl.kchunks(bytes(out)) if nn == b'RLP1' for j in range(oo + 8, oo + 8 + ll, 18)]
            f = os.path.join(s.ss.ksf_folder(ms), fn)
            if fn not in rest and os.path.exists(f):
                la_cos(f)
        s._reia_sampleuri()

    def _reia_sampleuri(s):
        s.k.ss = s.ss = kl.SampleSet(s.ss.folder, s.ss.base)
        s._ms = s.k._sigs = None

    def reia_setul(s):
        """După ce s-au adăugat sample-uri pe disc: și numele, și UUID-ul, și semnăturile."""
        import uuid
        s._reia_sampleuri()
        s.k.U = uuid.UUID(s.ss.uuid).bytes if s.ss.uuid else None

    def program_gol(s, b):
        """Un Init Program HD-1, din setul deschis."""
        r = s._init('prog', b)
        if r[kl.OSCMODE] & 7 or len(r) < kl.ZONE0 + 8 * kl.ZONE_STRIDE:
            raise ValueError('Nu am în set niciun program Init de unde să pornesc.')
        return r

    def wav(s, cale):
        return ksf_wav(cale)

    def prima(s, tip, b, i):
        """Primul sample user al unui program sau combi, pentru ascultare."""
        for pb, pi in ([(b, i)] if tip == 'prog' else [t[1:] for t in s.timbre(b, i)]):
            if pb in s.p.pidx:
                for z in s.zone(pb, pi):
                    if z['ms'] is not None and s.ss.has(z['ms']):
                        return z['ms']
        return None

    # ------------------------------------------------------------------ set list-uri
    def _gaseste_liste(s):
        s.sbk = s.sdb = None
        s.nr_liste = 0
        if b'SLS1' not in s.p.top:
            return
        o, l = s.p.top[b'SLS1']
        c = o + 12
        while c + 12 < o + 12 + l:
            n = s.p.gi(c + 4, 4)
            q = c + 12
            if s.d[q:q + 4] == b'SBK1' and s.p.gi(q + 16, 4) == LISTA:
                s.sbk = q
                s.nr_liste = s.p.gi(q + 12, 4)
            elif s.d[q:q + 4] == b'SDB1' and s.p.gi(q + 16, 4) == SDB_LISTA:
                s.sdb = q
            c += 12 + n
        if s.sbk is None:
            return
        # cum arată un slot gol în setul acesta (cel mai des întâlnit)
        c = collections.Counter(bytes(s.d[s._slot(L, i):s._slot(L, i) + SLOT]) for L in range(s.nr_liste) for i in range(SLOTURI))
        rec, n = c.most_common(1)[0]
        s.gol = rec if n > 500 else bytes(24) + bytes((1, 0, 0, 6, 127)) + bytes(SLOT - 29)

    def _lista(s, L):
        return s.sbk + 24 + L * LISTA

    def _slot(s, L, i):
        return s._lista(L) + LUNG_NUME + i * SLOT

    def lista_nume(s, L):
        return kl.pname(s.d, s._lista(L))

    def slot_nume(s, L, i):
        return kl.pname(s.d, s._slot(L, i))

    def slot_gol(s, L, i):
        o = s._slot(L, i)
        if s.d[o:o + 27] == s.gol[:27]:
            return True
        return not s.slot_nume(L, i) and not any(s.d[o + 25:o + 27])

    def slot_tinta(s, L, i):
        o = s._slot(L, i)
        t, b, n = s.d[o + 24] & 3, s.d[o + 25] & 31, s.d[o + 26]
        if t == 1 and b in kl.ID_PB:
            return 'prog', kl.ID_PB[b], n
        if t == 0 and b < len(kl.CB):
            return 'combi', kl.CB[b], n
        return None

    def ultimul(s, L):
        """Ultimul slot folosit, sau -1."""
        for i in range(SLOTURI - 1, -1, -1):
            if not s.slot_gol(L, i):
                return i
        return -1

    def liste(s):
        return [('%03d' % L, s.lista_nume(L) or 'fără nume', 'goală' if not (n := sum(not s.slot_gol(L, i) for i in range(SLOTURI))) else '1 sunet' if n == 1 else '%d sunete' % n)
                for L in range(s.nr_liste)]

    def sloturi(s, L):
        u = s.ultimul(L)
        out = []
        for i in range(SLOTURI):
            t = s.slot_tinta(L, i)
            if s.slot_gol(L, i) and (i > u or not s.slot_nume(L, i)):
                out.append(('%03d' % i, 'gol', '', ''))
            else:
                v = s.d[s._slot(L, i) + 28]
                out.append(('%03d' % i, s.slot_nume(L, i) or 'fără nume',
                            '%s %s' % (NUME_TIP[t[0]], s.poz(*t[1:])) if t else 'song', '' if v == 127 else 'volum %d' % v))
        return out

    def _sdb_nume(s, L, i=None):
        o = s.sdb + 24 + L * SDB_LISTA
        return o if i is None else o + LUNG_NUME + i * SDB_SLOT + 4

    def _nume_slot(s, L, i, t):
        o = s._slot(L, i)
        s._w(o, s._nume_bytes(o, t))
        if s.sdb:
            s._w(s._sdb_nume(L, i), t.encode('ascii').ljust(LUNG_NUME, b'\0'))

    def _pune_tinta(s, o, tip, b, n):
        idb = kl.PB_ID[b] if tip == 'prog' else kl.CB.index(b)
        s._w(o + 24, bytes(((s.d[o + 24] & 0xfc) | (1 if tip == 'prog' else 0), (s.d[o + 25] & 0xe0) | idb, n)))

    def _rescrie(s, L, recs):
        """Pune în lista L sloturile date (toate 128)."""
        for i, r in enumerate(recs):
            s._w(s._slot(L, i), r)
            if s.sdb:
                s._w(s._sdb_nume(L, i), r[:24].rstrip(b' \0').ljust(24, b'\0'))

    def slot_rec(s, L, i):
        o = s._slot(L, i)
        return bytes(s.d[o:o + SLOT])

    def _toate(s, L):
        return [s.slot_rec(L, i) for i in range(SLOTURI)]

    def muta_sloturi(s, L, sel, poz):
        R = s._toate(L)
        ordine = bloc(SLOTURI, sel, poz)
        with s.actiune('mutarea sloturilor'):
            s._rescrie(L, [R[i] for i in ordine])
        return [ordine.index(i) for i in sorted(sel)]

    def insereaza(s, L, poz, recs, eticheta='punerea în set list'):
        """Pune sloturi la poziția poz; ce era de acolo în jos se împinge."""
        R = s._toate(L)
        poz = min(poz, SLOTURI)
        while len(R) > poz and recs and s.slot_gol(L, len(R) - 1) and len(R) + len(recs) > SLOTURI:
            R.pop()
        N = R[:poz] + list(recs) + R[poz:]
        if len(N) > SLOTURI:
            raise ValueError('Nu mai încap în set list, are deja toate cele 128 de sloturi.')
        with s.actiune(eticheta):
            s._rescrie(L, N + [s.gol] * (SLOTURI - len(N)))

    def spune_slot(s, L, i):
        """AGD, set list 2, slotul 111"""
        return '%sset list %d, slotul %d' % ('' if s.lista_fara_nume(L) else s.lista_nume(L) + ', ', L, i)

    def lista_fara_nume(s, L):
        return re.fullmatch(r'(set ?list[ -]*\d*)?', s.lista_nume(L).strip(), re.I) is not None

    def incap_sloturi(s, L, n):
        if s.ultimul(L) + 1 + n > SLOTURI:
            raise ValueError('În set list-ul %03d mai încap %d sloturi, iar tu ai ales %d.' % (L, SLOTURI - 1 - s.ultimul(L), n))

    def pune_aduse(s, t, L, E, nume=None):
        """După un adus din alt set: sloturile E (înregistrarea, tip, bancă, număr din sursă) la sfârșitul listei L, cu volumul
        și celelalte setări ale lor, legate de locurile unde au ajuns sunetele. O listă goală, fără nume dat de el, ia numele celei aduse."""
        s.incap_sloturi(L, len(E))
        poz, R = s.ultimul(L) + 1, []
        for r, tip, b, n in E:
            r = bytearray(r)
            loc = {'prog': t.placed, 'combi': t.combi_puse}.get(tip, {}).get((b, n))
            if loc:
                r[25] = (r[25] & 0xe0) | (kl.PB_ID[loc[0]] if tip == 'prog' else kl.CB.index(loc[0]))
                r[26] = loc[1]
            R.append(bytes(r))
        with s.actiune('adusul din alt set'):
            if nume and not poz and s.lista_fara_nume(L):
                s.redenumeste_lista(L, nume)
            s.insereaza(L, poz, R)
        return 'Set list %03d %s: %d %s, de la slotul %03d.' % (L, s.lista_nume(L), len(R), 'slot pus' if len(R) == 1 else 'sloturi puse', poz)

    def elemente_lista(s, L, tinta):
        """Sloturile listei L ca elemente de adus în setul tinta (KronosSet): sunetul fiecăruia, cu tot cu cost."""
        out = []
        for i in range(SLOTURI):
            o = s._slot(L, i)
            if s.slot_gol(L, i) or s.d[o + 24] & 3 > 1:       # gol sau song
                continue
            x = s.slot_tinta(L, i)
            nume = s.slot_nume(L, i) or 'fără nume'
            e = dict(slot=(L, i), nume=nume, eticheta='slotul %03d %s' % (i, nume), cost=0, tip='fix', banca='', nr=i, note=['rămâne legat de același loc'])
            if x and x[1] in (s.p.prog_banks() if x[0] == 'prog' else s.p.combi_banks()) and x[2] < s.p.count(x[0], x[1]):
                ms, note = s.k.ms_element(*x)
                e.update(tip=x[0], banca=x[1], nr=x[2], note=['%s %s' % (NUME_TIP[x[0]], s.poz(*x[1:]))] + note, cost=kl.cost_in_tinta(s.k, ms, tinta))
            out.append(e)
        return out

    def muta_in_lista(s, L, sel, L2, poz):
        recs = [s.slot_rec(L, i) for i in sorted(sel)]
        s.insereaza(L2, poz, recs, 'mutarea sloturilor')
        e2 = s._istoric.pop()[1]
        R = [r for i, r in enumerate(s._toate(L)) if i not in set(sel)]
        with s.actiune('mutarea sloturilor'):
            s._tr.extend(e2)
            s._rescrie(L, R + [s.gol] * (SLOTURI - len(R)))

    def rec_pentru(s, tip, b, i):
        """Un slot nou pentru un program sau combi."""
        r = bytearray(SLOT)
        r[:24] = s.nume(tip, b, i).encode('latin1')[:24].ljust(24, b'\0')
        r[24] = 1 if tip == 'prog' else 0
        r[25] = kl.PB_ID[b] if tip == 'prog' else kl.CB.index(b)
        r[26], r[27], r[28] = i, 6, 127
        return bytes(r)

    def pune_in_slot(s, L, i, tip, b, n):
        with s.actiune('punerea în slot'):
            o = s._slot(L, i)
            if s.slot_gol(L, i):
                s._w(o, s.rec_pentru(tip, b, n))
            else:
                s._pune_tinta(o, tip, b, n)
            s._nume_slot(L, i, ascii_nume(s.nume(tip, b, n), 24))

    def goleste(s, L, sel):
        R = s._toate(L)
        for i in sel:
            R[i] = s.gol
        with s.actiune('golirea sloturilor'):
            s._rescrie(L, R)

    def scoate(s, L, sel):
        R = [r for i, r in enumerate(s._toate(L)) if i not in set(sel)]
        with s.actiune('scoaterea sloturilor'):
            s._rescrie(L, R + [s.gol] * (SLOTURI - len(R)))

    def redenumeste_slot(s, L, i, t):
        t = ascii_nume(t, LUNG_NUME)
        if not t:
            raise ValueError('Numele e gol.')
        with s.actiune('redenumirea slotului'):
            s._nume_slot(L, i, t)
        return t

    def volum(s, L, sel, v):
        with s.actiune('volumul'):
            for i in sel:
                s._w(s._slot(L, i) + 28, bytes((max(0, min(127, v)),)))

    def redenumeste_lista(s, L, t):
        t = ascii_nume(t, LUNG_NUME)
        with s.actiune('redenumirea set list-ului'):
            o = s._lista(L)
            s._w(o, s._nume_bytes(o, t))
            if s.sdb:
                s._w(s._sdb_nume(L), t.encode('ascii').ljust(24, b'\0'))
        return t

    def muta_lista(s, L, poz):
        ordine = bloc(s.nr_liste, [L], poz)
        a, z = min(L, ordine.index(L)), max(L, ordine.index(L))
        R = {i: bytes(s.d[s._lista(i):s._lista(i) + LISTA]) for i in range(a, z + 1)}
        Q = {i: bytes(s.d[s._sdb_nume(i):s._sdb_nume(i) + SDB_LISTA]) for i in range(a, z + 1)} if s.sdb else {}
        with s.actiune('mutarea set list-ului'):
            for k in range(a, z + 1):
                s._w(s._lista(k), R[ordine[k]])
                if Q:
                    s._w(s._sdb_nume(k), Q[ordine[k]])
        return ordine.index(L)

    def lista_bloc(s, L):
        return (bytes(s.d[s._lista(L):s._lista(L) + LISTA]), bytes(s.d[s._sdb_nume(L):s._sdb_nume(L) + SDB_LISTA]) if s.sdb else b'')

    def pune_lista(s, L, bloc, schimb_cu=None):
        """Pune set list-ul copiat pe locul L; cu schimb_cu, ce era pe L ajunge pe acel loc."""
        vechi = s.lista_bloc(L)
        with s.actiune('lipirea set list-ului'):
            s._w(s._lista(L), bloc[0])
            if s.sdb and bloc[1]:
                s._w(s._sdb_nume(L), bloc[1])
            if schimb_cu is not None and schimb_cu != L:
                s._w(s._lista(schimb_cu), vechi[0])
                if s.sdb and vechi[1]:
                    s._w(s._sdb_nume(schimb_cu), vechi[1])

    # ------------------------------------------------------------------ verificare
    def prea_tari(s):
        """[(cât de tare, tip, banca, nr, de ce)]: sunetele care pot distorsiona, din volume și din amplificarea efectelor finale.
        Volumul: suma timbrelor care cântă deodată pe canalul de pe clape; același program pus de mai multe ori se adună direct."""
        import efecte as ef
        out = []

        def g7(x, a, p):
            v = (x[a] | x[a + 1] << 8) >> p & 127
            return v - 128 if v > 63 else v
        for tip in ('combi', 'prog'):
            for b in (s.p.combi_banks() if tip == 'combi' else s.p.prog_banks()):
                for i in range(s.locuri(tip, b)):
                    if s.e_gol(tip, b, i):
                        continue
                    q = s._off(tip, b, i)[0]
                    x, de, db = s.d[q:q + 1190], [], 0
                    if tip == 'combi':
                        T = [t for t in (s.timbru(b, i, t) for t in range(16)) if t['stare'] in (1, 2) and not t['mut'] and t['canal'] in (0, 16) and t['volum']]
                        m, cate = 0, 0
                        for n in range(24, 103, 6):
                            for v in (60, 110):
                                P = collections.defaultdict(float)
                                k = 0
                                for t in T:
                                    if t['jos'] <= n <= t['sus'] and t['vjos'] <= v <= t['vsus']:
                                        P[t['banca'], t['program'], t['transpunere']] += (t['volum'] / 127) ** 2
                                        k += 1
                                z = sum(y * y for y in P.values()) ** .5
                                if z > m:
                                    m, cate = z, k
                        if m > 1:
                            db = 20 * math.log10(m)
                            if db >= 6:
                                de.append('%d timbre cântă deodată, prea tari împreună' % cate)
                    for k, ty, on, _ in ef.efecte(x):
                        if not on or k < 14:
                            continue
                        y, n = x[ef.ANTET[k] - 64:ef.ANTET[k]], ef.nume(ty)
                        g = g7(y, 11, 5) if n == 'Stereo Limiter' else g7(y, 12, 3) if n == 'Stereo Compressor' else (g7(y, 5, 3) + g7(y, 9, 7)) / 2 if n == 'Stereo Tube PreAmp Modeling' else 0
                        if 6 <= g <= 24:
                            db += g
                            de.append('%s la sfârșit mai ridică cu %d dB' % (n, g))
                    if de and db >= 12:
                        out.append((db, tip, b, i, ', '.join(de)))
        return sorted(out, key=lambda x: -x[0])

    def verifica(s):
        out = []
        idx = s._indexuri()
        for (tip, b, i), L in idx.items():
            L = [x for x in L if x[0] != 'tobe']
            if not L or b is None:
                continue
            banci = s.p.pidx if tip == 'prog' else s.p.cidx
            if tip == 'prog' and (b, i) == ('I-A', 0):      # locul de la care pornește un timbru gol
                L = [x for x in L if x[0] != 'timbru']
            gol = b not in banci or i >= s.locuri(tip, b) or s.e_gol(tip, b, i)
            if gol:
                for ce, x, y, t in L:
                    if ce == 'timbru':
                        out.append('Combi %s %s, timbrul %d cere %s, care e gol' % (s.poz(x, y), s.nume('combi', x, y), t + 1, s.poz(b, i)))
                    else:
                        out.append('Set list %s, slotul %d %s cere %s, care e gol' % (s.lista_nume(x), y, s.slot_nume(x, y), s.poz(b, i)))
        for b in s.p.prog_banks():
            for i in range(s.locuri('prog', b)):
                if s.e_gol('prog', b, i):
                    continue
                for z in s.zone(b, i):
                    if 'lipsă' in z['text']:
                        out.append('Program %s %s, oscilatorul %d, zona %d: %s' % (s.poz(b, i), s.nume('prog', b, i), z['osc'] + 1, z['zona'] + 1, z['text']))
        for m in sorted(s.ss.idx):
            if not os.path.exists(s.ss.kmp_path(m)):
                out.append('Lipsește fișierul multisample-ului %s' % s.ss.nume_ms(m))
                continue
            lipsa = [f for f in s.ss.kmp_ksfs(m) if not os.path.exists(os.path.join(s.ss.ksf_folder(m), f))]
            if lipsa:
                out.append('Multisample-ului %s îi lipsesc %d fișiere' % (s.ss.nume_ms(m), len(lipsa)))
        return out

    # ------------------------------------------------------------------ salvare
    def _sume(s):
        s.p.fix_checksums()
        if s.glob is not None:
            s.d[s.glob - 1] = sum(memoryview(s.d)[s.glob:s.glob + GLOBAL]) % 256
        for o in (s.sbk, s.sdb):
            if o:
                n = s.p.gi(o + 4, 4)
                s.d[o + 11] = sum(memoryview(s.d)[o + 12:o + 12 + n]) % 256

    def schimbat_pe_disc(s):
        try:
            return os.path.getmtime(s.id) != s.stampila
        except OSError:
            return True

    def salveaza(s, folder_nou=None, progres=None):
        progres = progres or (lambda p, m=None: None)
        s._sume()
        if folder_nou:
            if os.path.exists(folder_nou):
                raise ValueError('Există deja un folder cu numele %s.' % os.path.basename(folder_nou))
            try:
                kl.copiaza_folder(s.folder, folder_nou, lambda p: progres(p * 95 // 100))
            except Exception:
                import shutil
                shutil.rmtree(folder_nou, ignore_errors=True)
                raise
            cale = os.path.join(folder_nou, s.base + '.PCG')
        else:
            cale = s.id
        scrie_sigur(cale, s.d)
        progres(100)
        if folder_nou:
            return cale
        s.stampila = os.path.getmtime(cale)
        s._salvat = len(s._istoric)
        return cale


def scrie_sigur(cale, date):
    """Scrie întâi alături, apoi înlocuiește: dacă se întrerupe, fișierul vechi rămâne întreg."""
    tmp = cale + '.tmp'
    try:
        with open(tmp, 'wb') as f:
            f.write(date)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, cale)
    except BaseException:
        try:
            os.remove(tmp)
        except OSError:
            pass
        raise


def nume_ksf(cale):
    try:
        with open(cale, 'rb') as f:
            b = f.read(120)
    except OSError:
        return ''
    for n, o, l in kl.kchunks(b):
        if n == b'NAME':
            return re.sub(r'[^ -~]', '', b[o + 8:o + 32].decode('latin1')).strip()
    return b[8:24].decode('latin1').strip('\0 ')


def ksf_wav(cale):
    """Un sample KSF, ca WAV (octeți)."""
    b = open(cale, 'rb').read()
    for n, o, l in kl.kchunks(b):
        if n == b'SMD1':
            rata = struct.unpack('>I', b[o + 8:o + 12])[0]
            atr, _, canale, biti = b[o + 12:o + 16]
            if biti != 16 or atr & 0x10:
                break
            d = bytearray(b[o + 20:o + 8 + l])
            d = d[:len(d) // 2 * 2]
            d[0::2], d[1::2] = d[1::2], d[0::2]
            f = io.BytesIO()
            w = wave.open(f, 'wb')
            w.setnchannels(max(1, canale))
            w.setsampwidth(2)
            w.setframerate(rata or 48000)
            w.writeframes(bytes(d))
            w.close()
            return f.getvalue()
    raise ValueError('Sample-ul acesta nu poate fi ascultat.')
