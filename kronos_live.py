"""Kronos Live: ce e acum în memoria Kronos-ului, deschis ca un set.

La intrare citește prin cablu programele, combi-urile și set list-urile (mesajul 72). Fiecare bancă are la Kronos o amprentă (39/3A);
băncile cu amprenta neschimbată se iau din APPDATA\\SynthSetManager\\Kronos Live, deci a doua oară merge repede.
Orice schimbare făcută în aplicație pleacă imediat (73), din alt fir: se compară setul cu ce știm că e pe Kronos și se trimit doar obiectele diferite.
Rămâne și după oprire doar la Salvează (76). La „Nu salva” pleacă înapoi ce era.
Sample-urile nu trec prin MIDI: se văd cele încărcate în Kronos (30/31), se pot lega la programe, dar nu se pot adăuga, muta sau șterge.
"""
import copy, hashlib, os, threading, uuid
import kronos_edit as ke, kronos_lib as kl, kronos_trimite as kt

GOL16 = bytes(16)


def _bucata(n, date):
    return n + len(date).to_bytes(4, 'big') + bytes(4) + date


def _id_banca(tip, b):
    L = kl.PB if tip == 'prog' else kl.CB
    k, interne = L.index(b), 6 if tip == 'prog' else 7
    return 0x20000 + k - interne if k >= interne else 0x8000 if k == 5 else k


def construieste(exi, date):
    """Un PCG doar cu programe, combi-uri și set list-uri. date: {(tip, banca): octeți}"""
    def banca(n, i, sz, d):
        return _bucata(n, (128).to_bytes(4, 'big') + sz.to_bytes(4, 'big') + i.to_bytes(4, 'big') + d)
    return b''.join((bytes(0x1c),
                     _bucata(b'SLS1', _bucata(b'STL1', banca(b'SBK1', 0, ke.LISTA, date['lista', '']))),
                     _bucata(b'PRG1', b''.join(banca(b'MBK1' if exi[b] else b'PBK1', _id_banca('prog', b), kt.EXI, date['prog', b]) for b in kl.PB)),
                     _bucata(b'CMB1', b''.join(banca(b'CBK1', _id_banca('combi', b), 7810, date['combi', b]) for b in kl.CB))))


# ------------------------------------------------------------------------------------- ce știe Kronos-ul despre el

def feluri(k):
    """{banca de programe: e EXi?}"""
    m = k.cere([0x60], lambda m: m[4] == 0x61, 4)
    if m:
        d = m[6:-1]
        return {b: bool(d[(j + 1) // 7] >> (j + 1) % 7 & 1) for j, b in enumerate(kl.PB)}
    return {b: len(kt.citeste(k, 'prog', b, 0)[1]) == kt.EXI for b in kl.PB}


def amprente(k):
    """{(tip, banca): 20 de octeți}; gol dacă nu răspunde."""
    m = k.cere([0x39], lambda m: m[4] == 0x3A, 20)
    if not m:
        return {}
    d, out, T = kt.din7(bytes(m[7:-1])), {}, {v: t for t, v in kt.OBJ.items()}
    for j in range(0, len(d) - 21, 22):
        c = T.get(d[j]), d[j + 1]
        if c in kt.BANCA_DIN_COD:
            out[c[0], kt.BANCA_DIN_COD[c]] = d[j + 2:j + 22]
    return out


ALTE = {b'DBK1': (4, 38424), b'WBK1': (5, 2216)}        # trusele de tobe și wave sequence-urile: obiectul din mesajul 72 și mărimea


def _bancile_alte(d):
    """Băncile de truse și wave sequence dintr-un PCG: [(obiectul, banca din mesaj, unde încep datele, câte sunt, mărimea)]"""
    out, o = [], 28
    u = lambda q: int.from_bytes(d[q:q + 4], 'big')
    while o + 12 <= len(d):
        n = u(o + 4)
        if d[o:o + 4] in (b'DKT1', b'WSQ1'):
            q = o + 12
            while q + 24 <= o + 12 + n:
                x = ALTE.get(bytes(d[q:q + 4]))
                cate, sz, i = u(q + 12), u(q + 16), u(q + 20)
                if x and sz == x[1] and (i == 0 or 0x20000 <= i < 0x2000E):
                    out.append((x[0], 0x40 + i - 0x20000 if i else 0, q + 24, cate, sz))
                q += 12 + u(q + 4)
        o += 12 + n
    return out


def ia_alte(k, e, progres=lambda p: None):
    """Trusele și wave sequence-urile de pe Kronos, puse în setul deschis e. Băncile cu aceeași amprentă nu se mai citesc. Întoarce False dacă nu le-a dat pe toate."""
    m = k.cere([0x39], lambda m: m[4] == 0x3A, 20)
    d = kt.din7(bytes(m[7:-1])) if m else b''
    D = {(d[j], d[j + 1]): d[j + 2:j + 22] for j in range(0, len(d) - 21, 22)}
    L = [x for x in _bancile_alte(e.d) if D.get(x[:2]) != hashlib.sha1(bytes(e.d[x[2]:x[2] + x[3] * x[4]])).digest()]
    tot, n = sum(x[3] * x[4] for x in L), 0
    for ob, bk, o, cate, sz in L:
        for i in range(cate):
            r = None
            for _ in range(2):
                m = k.cere([0x72, ob, bk, i >> 7, i & 127], lambda m: m[4] == 0x73 and list(m[5:9]) == [ob, bk, i >> 7, i & 127] or m[4] == 0x24 and m[5] != 0, 12)
                if m and m[4] == 0x24:
                    return False
                r = kt.din7(bytes(m[10:-1])) if m else None
                if r and len(r) == sz:
                    break
            if not r or len(r) != sz:
                return False
            e._w(o + i * sz, r)
            n += sz
            progres(100 * n // tot)
    return True


def banci_altfel(k, ed):
    """Băncile setului care pe Kronos sunt altfel: [(tip, banca)], sau None dacă nu se poate ști. Doar amprente, nu citește băncile."""
    D = amprente(k)
    CH = [('prog', b) for b in ed.p.prog_banks()] + [('combi', b) for b in ed.p.combi_banks()] + ([('lista', '')] if ed.nr_liste >= 128 else [])
    CH = [c for c in CH if c in D and (c[0] == 'lista' or ed.p.count(*c) == 128)]
    if not CH:
        return None

    def suma(tip, b):
        o, pas = (ed._lista(0), ke.LISTA) if tip == 'lista' else ed._off(tip, b, 0)
        n = kt.HD1 if tip == 'prog' and not ed.p.is_exi_bank(b) else pas
        with memoryview(ed.d) as m:
            h = hashlib.sha1()
            for i in range(128):
                h.update(m[o + i * pas:o + i * pas + n])
        return h.digest()
    L = [c for c in CH if suma(*c) != D[c]]
    if len(L) == len(CH):               # toate altfel: chiar e alt set, sau amprenta orgii se face altfel decât scrie Korg
        c = CH[0]
        if all(kt.citeste(k, *c, i)[1] == kt.corp(ed, *c, i) for i in (0, 1, 2, 64, 127)):
            return None
    return L


def amprenta(k, tip, b):
    o, c = kt.OBJ[tip], kt.cod_banca(tip, b)
    m = k.cere([0x37, o, c], lambda m: m[4] == 0x38 and m[5] == o and m[6] == c, 6)
    return kt.din7(bytes(m[7:-1]))[:20] if m else None


def info_sample(k, fel, banca=GOL16):
    m = k.cere([0x30, fel] + list(kt.in7(banca)), lambda m: m[4] == 0x24 or m[4] == 0x31 and m[5] == fel, 10)
    return kt.din7(bytes(m[29:-1])) if m and m[4] == 0x31 else b''


class SampleKronos(kl.SampleSet):
    """Doar numele sample-urilor încărcate în Kronos, când setul lor nu e pe laptop."""

    def __init__(s, U=None, nume=None):
        super().__init__('', '')
        s.uuid = str(uuid.UUID(bytes=U)) if U else None
        s.idx = dict(nume or {})
        s.ms = dict(s.idx)

    def kmp_path(s, i):
        return ''

    def kmp_ksfs(s, i):
        return []


class Live(ke.Editor):
    live = True

    def __init__(s, leaga, cache, copii, seturi=(), progres=None, oprire=None, la_ui=None, anunt=None):
        """leaga(din_nou) -> legătura MIDI sau None. la_ui(f): rulează f în firul ferestrei. anunt(text, schimbat): ceva de spus."""
        s.leaga, s.cache, s.copii = leaga, cache, copii
        s.la_ui, s.anunt = la_ui or (lambda f: f()), anunt or (lambda t, schimbat=False: None)
        s.oprire = oprire if oprire is not None else {}
        progres = progres or (lambda p, m=None: None)
        k = s._leg = leaga(False)
        if not k:
            raise ValueError('Nu găsesc Kronos-ul. Verifică cablul USB și că e pornit.')
        os.makedirs(cache, exist_ok=True)
        s.exi = feluri(k)
        progres(1)
        s.dig = amprente(k)
        progres(2)
        s.ver, s.sha = {}, None
        CH = [('prog', b) for b in kl.PB] + [('combi', b) for b in kl.CB] + [('lista', '')]      # set list-urile la urmă: un mesaj are 80 KB
        cat = {c: 128 * (ke.LISTA if c[0] == 'lista' else 7810 if c[0] == 'combi' else kt.EXI) for c in CH}
        tot, facut, date = sum(cat.values()), 0, {}
        for c in CH:
            d = s._din_cache(*c, cat[c])
            if d is None:
                d = s._citeste_banca(*c, lambda i: progres(2 + 90 * (facut + cat[c] * i // 128) // tot))
                s._in_cache(*c, d)
            date[c] = d
            facut += cat[c]
            progres(2 + 90 * facut // tot)
        x = kl.Pcg.__new__(kl.Pcg)
        x.citeste(construieste(s.exi, date))
        s.k = kl.KronosSet.__new__(kl.KronosSet)
        s.k.id = s.id = os.path.join(cache, 'Kronos Live.PCG')
        s.k.folder = s.folder = cache
        s.k.base = s.base = 'Kronos Live'
        s.k.pcg = s.p = x
        s.k._sigs = None
        s.d = x.d
        s._istoric, s._refacut, s._tr, s._salvat = [], [], None, 0
        s._idx = s._ms = None
        s._gaseste_liste()
        s.trimis, s.salvat = bytearray(s.d), bytearray(s.d)      # ce are Kronos-ul în memorie, ce rămâne după oprire
        s.verificate, s.de_recitit, s.rupt, s.er = set(), set(), False, None
        s.de_dus = {}           # ce s-a salvat în Kronos și încă nu e în setul de pe laptop: {(tip, banca, nr): ce era înainte}
        progres(93)
        s._sampleuri_kronos(seturi)
        progres(100)
        s.lacat, s.semn, s.gata = threading.RLock(), threading.Event(), False
        k.anunt = s._anunt_midi
        threading.Thread(target=s._muncitor, daemon=True).start()

    nume_set = 'Kronos Live'
    bip = None          # se cheamă când schimbările au ajuns pe Kronos

    # ------------------------------------------------------------------ citirea băncilor
    def _fisier(s, tip, b):
        return os.path.join(s.cache, ('%s %s.bin' % (tip, b)).replace(' .', '.'))

    def _marime(s, tip, b):
        """(cât ocupă un obiect în set, cât pleacă prin cablu)"""
        return (ke.LISTA,) * 2 if tip == 'lista' else (7810,) * 2 if tip == 'combi' else (kt.EXI, kt.EXI if s.exi[b] else kt.HD1)

    def _suma(s, tip, b, d):
        """Amprenta așa cum o descrie Korg: SHA-1 pe obiectele băncii, în ordine, cum pleacă prin cablu."""
        z, l = s._marime(tip, b)
        return hashlib.sha1(d if z == l else b''.join(d[i * z:i * z + l] for i in range(128))).digest()

    def _din_cache(s, tip, b, n):
        a = s.dig.get((tip, b))
        try:
            d = open(s._fisier(tip, b), 'rb').read()
        except OSError:
            return None
        if not a or len(d) != 22 + n or d[:20] != a or d[21] != s._marime(tip, b)[1] % 251:
            return None
        s.ver[tip, b] = d[20]
        if not s.sha:
            s.sha = s._suma(tip, b, d[22:]) == a
        return d[22:]

    def _in_cache(s, tip, b, d):
        a = s.dig.get((tip, b))
        if a and s.sha and s._suma(tip, b, d) != a:        # în memorie e ceva nesalvat: amprenta e a celei salvate
            a = None
        try:
            if a:
                ke.scrie_sigur(s._fisier(tip, b), a + bytes((s.ver[tip, b], s._marime(tip, b)[1] % 251)) + d)
            elif os.path.exists(s._fisier(tip, b)):
                os.remove(s._fisier(tip, b))
        except OSError:
            pass

    def _citeste_banca(s, tip, b, pas=lambda i: None):
        z, l = s._marime(tip, b)
        out = bytearray()
        for i in range(128):
            if s.oprire.get('da'):
                raise ValueError('Oprit.')
            v, c = kt.citeste(s._leg, tip, b, i)
            if len(c) != l:
                raise ValueError('Kronos-ul a trimis alt fel de date pentru %s %03d.' % (b, i))
            s.ver[tip, b] = v
            out += c.ljust(z, b'\0')
            pas(i + 1)
        a = s.dig.get((tip, b))
        if a:
            s.sha = s._suma(tip, b, out) == a or bool(s.sha)
        return bytes(out)

    # ------------------------------------------------------------------ sample-urile încărcate în Kronos
    def _sampleuri_kronos(s, seturi):
        L = info_sample(s._leg, 0)
        B = [bytes(L[j:j + 16]) for j in range(0, len(L) - 176, 177) if L[j + 16] == 3]         # băncile User
        folosit = dict.fromkeys(B, 0)
        for b in kl.PB:
            for i in range(128):
                o = s._off('prog', b, i)[0]
                if s.d[o + kl.OSCMODE] & 7 in (0, 1):
                    for z in range(16):
                        q = o + kl.ZONE0 + (z >> 3) * kl.OSC_STRIDE + (z & 7) * kl.ZONE_STRIDE
                        if s.d[q] == 1:
                            for u in B:
                                if s.d[q + 1:q + 16] == u[:15]:
                                    folosit[u] += 1
        U = max(B, key=lambda u: folosit[u]) if B else None
        nume = {}
        for fel in (1, 2) if U else ():
            d = info_sample(s._leg, fel, U)
            for j in range(0, len(d) - 26, 27):
                nume[d[j] << 8 | d[j + 1]] = kl.pname(d, j + 2)
        s.k.ss, s.incarcate = None, set(nume)
        for sid in seturi if U else ():
            f, baza = kl.din_id(sid)
            u = next((l[6:].strip() for l in kl.rd_lines(os.path.join(f, baza + '.KSC'))[:20] if l.startswith('#uuid:')), None)
            try:
                if u and uuid.UUID(u).bytes[:15] == U[:15]:
                    s.k.ss = kl.SampleSet(f, baza)
                    break
            except ValueError:
                pass
        s.k.ss = s.ss = s.k.ss or SampleKronos(U, nume)
        s.k.U = uuid.UUID(s.ss.uuid).bytes if s.ss.uuid else None

    def sampleuri(s):
        """Doar ce e încărcat în Kronos (jumătățile stereo -L și -R rămân mereu)."""
        L = super().sampleuri()
        return [x for x in L if not s.incarcate or x[0] in s.incarcate or x[1][-2:] in ('-L', '-R')]

    def sterge_ms(s, *a):
        raise ValueError('În Kronos Live sample-urile nu se pot șterge, Kronos-ul nu primește asta prin cablu. Le ștergi în set și îl încarci din Disk.')
    sterge_nota = sterge_ms

    def verifica(s):
        return [x for x in super().verifica() if not x.startswith(('Lipsește fișierul', 'Multisample-ului '))]

    # ------------------------------------------------------------------ ce s-a schimbat
    def _banci_toate(s):
        return [('prog', b) for b in kl.PB] + [('combi', b) for b in kl.CB] + [('lista', '')]

    def _inceput(s, tip, b):
        return s._lista(0) if tip == 'lista' else s._off(tip, b, 0)[0]

    def murdare(s, a, b_, doar=None):
        """Obiectele diferite între două stări ale memoriei."""
        out = []
        for tip, b in doar or s._banci_toate():
            o, (z, l) = s._inceput(tip, b), s._marime(tip, b)
            if a[o:o + 128 * z] != b_[o:o + 128 * z]:
                out += [(tip, b, i) for i in range(128) if a[o + i * z:o + i * z + l] != b_[o + i * z:o + i * z + l]]
        return out

    @property
    def modificat(s):
        return s.d != s.salvat

    def _loc(s, tip, b, i):
        z, l = s._marime(tip, b)
        o = s._inceput(tip, b) + i * z
        return o, o + l

    # ------------------------------------------------------------------ trimiterea
    def schimbat(s):
        s.semn.set()

    def _muncitor(s):
        while True:
            s.semn.wait()
            if s.gata:
                return
            s.semn.clear()
            try:
                with s.lacat:
                    for c in list(s.de_recitit):
                        s.de_recitit.discard(c)
                        if s.dig.get(c) != amprenta(s._k(), *c):
                            s._reciteste(*c)
                    s.pompeaza()
                s.er = None
            except Exception as e:
                if not isinstance(e, ValueError):
                    s.rupt = True
                t = str(e) if isinstance(e, ValueError) else 'S-a rupt legătura cu Kronos-ul. Verifică cablul.'
                if t != s.er:
                    s.er = t
                    s.anunt(t)

    def _k(s):
        k = s.leaga(s.rupt)
        if not k:
            s.rupt = True
            raise ValueError('Nu găsesc Kronos-ul. Verifică cablul USB și că e pornit.')
        if k is not s._leg or s.rupt:           # legătură nouă: poate a fost oprit, deci are doar ce era salvat
            s._leg, s.rupt = k, False
            k.anunt = s._anunt_midi
            s.trimis[:] = s.salvat
            s.verificate.clear()
        return k

    def pompeaza(s, progres=lambda p: None):
        """Trimite tot ce e diferit, până nu mai e nimic."""
        trimise, k = [], None
        while True:
            L = s.murdare(s.d, s.trimis)
            if not L:
                break
            k = s._k()
            for n, (tip, b, i) in enumerate(L):
                if (tip, b) not in s.verificate:
                    a = amprenta(k, tip, b)
                    if not a and s.dig:
                        s.rupt = True
                        raise ValueError('Kronos-ul nu răspunde. Verifică cablul și că e pornit.')
                    if a and s.dig.get((tip, b)) and a != s.dig[tip, b]:       # s-a scris ceva pe Kronos între timp
                        s._reciteste(tip, b)
                    s.verificate.add((tip, b))
                x, y = s._loc(tip, b, i)
                c = bytes(s.d[x:y])
                if c != s.trimis[x:y]:
                    s._trimite_unul(k, tip, b, i, c)
                    s.trimis[x:y] = c
                    trimise.append((tip, b, i))
                progres(100 * (n + 1) // len(L))
        if trimise and s.bip:
            s.la_ui(s.bip)
        if k and trimise and all(x == s.sunat for x in trimise):
            return                      # schimbarea din fereastra Timbre se aude deja
        if k and (k._ultim in trimise or k._slot and ('lista', '', k._slot[0]) in trimise):
            k.reaplica()                # sunetul care cântă acum se reîncarcă, ca să se audă schimbarea

    sunat = None        # combi-ul la care schimbările se aud deja, trimise din fereastra Timbre

    def reincarca_sunetul(s):
        def f():
            try:
                with s.lacat:
                    s.pompeaza()
                    s._k().reaplica()
            except Exception:
                s.semn.set()            # muncitorul încearcă din nou și spune ce nu merge
        threading.Thread(target=f, daemon=True).start()

    def _trimite_unul(s, k, tip, b, i, c):
        for proba in range(3):
            r = kt.scrie(k, tip, b, i, s.ver.get((tip, b), kt.VERSIUNE[tip]), c)
            if r == 0:
                return
            if r == -1:
                try:
                    a = kt.citeste(k, tip, b, i)[1]
                except ValueError:
                    s.rupt = True
                    raise
                if len(a) == len(c) and sum(x != y for x, y in zip(a, c)) <= 16:
                    return
            elif r > 7:
                break
        raise ValueError('Kronos-ul nu a primit locul %s%s.' % (kt._loc(tip, b, i), ': ' + kt._cod(r) if r > 0 else ''))

    def _reciteste(s, tip, b):
        """Banca s-a schimbat pe Kronos: o citesc din nou. Ce ai schimbat tu și nu a plecat încă rămâne."""
        a = amprenta(s._k(), tip, b)
        nou = s._citeste_banca(tip, b)
        if a:
            s.dig[tip, b] = a
        ev, z = threading.Event(), s._marime(tip, b)[0]

        def pune():
            try:
                n = 0
                for i in range(128):
                    x, y = s._loc(tip, b, i)
                    c = nou[i * z:i * z + y - x]
                    if c != s.trimis[x:y]:
                        if s.d[x:y] == s.trimis[x:y]:
                            s.d[x:y] = c
                        s.trimis[x:y] = s.salvat[x:y] = c
                        n += 1
                if n:
                    s._istoric, s._refacut = [], []         # pașii vechi nu se mai potrivesc
                    s._uita()
                    s.anunt('Pe Kronos s-a schimbat ceva, am recitit %s' % ('set list-urile' if tip == 'lista' else 'banca ' + b.replace('-', '')), True)
            finally:
                ev.set()
        s.la_ui(pune)
        ev.wait(30)
        o = s._inceput(tip, b)
        s._in_cache(tip, b, bytes(s.salvat[o:o + 128 * z]))

    def _anunt_midi(s, m):
        """Kronos-ul spune singur când se scrie ceva din panoul lui."""
        c = kt.BANCA_DIN_COD.get(({v: t for t, v in kt.OBJ.items()}.get(m[5]), m[6]))
        tip = {v: t for t, v in kt.OBJ.items()}.get(m[5])
        if c is None or s.dig.get((tip, c)) == kt.din7(bytes(m[7:-1]))[:20]:
            return
        if tip == 'lista':          # sunt 10 MB: le recitesc abia când schimbi ceva în ele
            s.verificate.discard((tip, c))
            return
        s.de_recitit.add((tip, c))
        s.semn.set()

    def reia(s, tip, b, i):
        """După Write pe Kronos: locul acela se ia din nou de pe el, iar banca e deja salvată."""
        with s.lacat:
            k = s._k()
            c = kt.citeste(k, tip, b, i)[1]
            x, y = s._loc(tip, b, i)
            if c != s.salvat[x:y]:
                s.de_dus.setdefault((tip, b, i), bytes(s.salvat[x:y]))
            s.d[x:y] = s.trimis[x:y] = c
            s._dupa_salvare([(tip, b)])
            s._istoric, s._refacut = [], []
            s._uita()

    def _dupa_salvare(s, B):
        for tip, b in B:
            o, z = s._inceput(tip, b), s._marime(tip, b)[0]
            s.salvat[o:o + 128 * z] = s.trimis[o:o + 128 * z]
            a = amprenta(s._leg, tip, b)
            if a:
                s.dig[tip, b] = a
            else:
                s.dig.pop((tip, b), None)
            s._in_cache(tip, b, bytes(s.salvat[o:o + 128 * z]))
            s.verificate.discard((tip, b))

    # ------------------------------------------------------------------ salvarea în Kronos
    def schimbat_pe_disc(s):
        return False

    def salveaza(s, folder_nou=None, progres=None, ce=None):
        """ce: ce se aduce într-un set nou, din TOT; None = tot."""
        progres = progres or (lambda p, m=None: None)
        if folder_nou:
            return s._ca_set(folder_nou, progres, s.TOT if ce is None else ce)
        with s.lacat:
            s.pompeaza(lambda p: progres(p // 2))
            k = s._k()
            k.pune_la_loc()             # coma pusă doar pentru cântat nu se salvează
            s.pompeaza()                # dacă legătura e nouă, ce nu era salvat pleacă din nou
            L = s.murdare(s.trimis, s.salvat)
            if not L:
                s._istoric_salvat()
                return None
            kt.salveaza_copia(s.copii, [(t, b, i, s.ver.get((t, b), kt.VERSIUNE[t]), bytes(s.salvat[slice(*s._loc(t, b, i))])) for t, b, i in L])
            B = list(dict.fromkeys(x[:2] for x in L))
            for n, (tip, b) in enumerate(B):
                r = kt.opreste_banca(k, tip, b)
                if r:
                    raise ValueError('Kronos-ul nu a salvat %s: %s. Schimbările se aud, dar la oprire se pierd. Încearcă din nou.'
                                     % ('banca ' + b.replace('-', '') if b else 'set list-urile', kt._cod(r) if r > 0 else 'nu a răspuns'))
                progres(50 + 25 * (n + 1) // len(B))
            # verificarea: amprenta, sau recitirea locurilor schimbate
            for n, (tip, b) in enumerate(B):
                o, z = s._inceput(tip, b), s._marime(tip, b)[0]
                if not s.sha or amprenta(k, tip, b) != s._suma(tip, b, bytes(s.trimis[o:o + 128 * z])):
                    for t, b2, i in [x for x in L if x[:2] == (tip, b)]:
                        x, y = s._loc(t, b2, i)
                        a = kt.citeste(k, t, b2, i)[1]
                        if len(a) != y - x or sum(p != q for p, q in zip(a, s.trimis[x:y])) > 16:
                            raise ValueError('Locul %s nu s-a scris bine în Kronos. Încearcă din nou să salvezi.' % kt._loc(t, b2, i))
                        s.d[x:y] = s.trimis[x:y] = a        # Kronos-ul poate îndrepta singur câțiva octeți
                progres(75 + 24 * (n + 1) // len(B))
            for x in L:
                s.de_dus.setdefault(x, bytes(s.salvat[slice(*s._loc(*x))]))
            s._dupa_salvare(B)
            s._istoric_salvat()
            progres(100)

    def _istoric_salvat(s):
        s._salvat = len(s._istoric)

    def renunta(s, progres=lambda p: None):
        """Nu salva: Kronos-ul primește înapoi ce era."""
        with s.lacat:
            s.d[:] = s.salvat
            s._istoric, s._refacut = [], []
            s._uita()
            s.pompeaza(progres)

    def inchide(s):
        s.gata = True
        s.semn.set()
        if s._leg:
            s._leg.anunt = None

    # ------------------------------------------------------------------ schimbările salvate, duse și în setul de pe laptop
    def de_dus_acum(s):
        """Locurile salvate în Kronos care chiar sunt altfel decât înainte."""
        with s.lacat:
            s.de_dus = {c: v for c, v in s.de_dus.items() if s.salvat[slice(*s._loc(*c))] != v}
            return sorted(s.de_dus, key=lambda x: (kt.ORDINE.index(x[0]), kt.cod_banca(*x[:2]), x[2]))

    def pregateste_ducerea(s, sid, progres=None):
        """Deschide setul și compară: (setul, locurile de scris, cele unde setul avea altceva decât Kronos-ul, cele care nu încap)."""
        e = ke.Editor(sid, progres)
        if s.k.U and e.k.U and s.k.U[:15] != e.k.U[:15]:
            raise ValueError('Setul %s are alte sample-uri decât cele încărcate în Kronos, așa că nu am pus schimbările în el. În Kronos sunt salvate.' % e.nume_set)
        bune, altfel, nu = [], [], []
        for c in s.de_dus_acum():
            tip, b, i = c
            if not (i < min(128, e.nr_liste) if tip == 'lista' else b in (e.p.pidx if tip == 'prog' else e.p.cidx) and i < e.p.count(tip, b)
                    and (tip == 'combi' or e.p.is_exi_bank(b) == s.exi[b])):
                nu.append(c)
                continue
            o, n = e._lista(i) if tip == 'lista' else e._off(tip, b, i)[0], len(s.de_dus[c])
            acum = e.d[o:o + n]
            if acum != s.salvat[slice(*s._loc(*c))]:
                (bune if acum == s.de_dus[c] else altfel).append(c)
        return e, bune, altfel, nu

    def du_in_set(s, e, L):
        """Scrie locurile L în setul deschis e și îl salvează."""
        if e.schimbat_pe_disc():
            raise ValueError('Setul s-a schimbat pe disc între timp. Încearcă din nou, cu Ctrl+S.')
        with e.actiune('din Kronos Live'):
            for tip, b, i in L:
                e._w(e._lista(i) if tip == 'lista' else e._off(tip, b, i)[0], s.salvat[slice(*s._loc(tip, b, i))])
                if tip == 'lista' and e.sdb:
                    s._nume_in_sdb(e, i)
        e.salveaza()

    @staticmethod
    def _nume_in_sdb(e, L):
        for i in [None] + list(range(ke.SLOTURI)):
            e._w(e._sdb_nume(L, i), (e.lista_nume(L) if i is None else e.slot_nume(L, i)).encode('latin1').ljust(24, b'\0'))

    # ------------------------------------------------------------------ memoria Kronos-ului ca set pe laptop
    TOT = ('prog', 'combi', 'lista', 'truse', 'global', 'sample')
    cu_global = cu_truse = False

    def _ca_set(s, folder_nou, progres, ce):
        """Copia setului de pe laptop, cu ce e în `ce` luat din Kronos; restul rămâne cum era în el."""
        if isinstance(s.ss, SampleKronos):
            raise ValueError('Ca să fac un set îmi trebuie pe laptop setul din care ai încărcat Kronos-ul, pentru sample-uri. Deschide-l o dată în aplicație.')
        if os.path.exists(folder_nou):
            raise ValueError('Există deja un folder cu numele %s.' % os.path.basename(folder_nou))
        import shutil
        try:
            kl.copiaza_folder(s.ss.folder, folder_nou, lambda p: progres(p * 60 // 100), 'sample' in ce)
            e = ke.Editor(os.path.join(folder_nou, s.ss.base + '.PCG'))
            with e.actiune('din Kronos'):
                for tip, b in s._banci_toate()[:-1]:
                    if tip not in ce:
                        continue
                    if b not in (e.p.pidx if tip == 'prog' else e.p.cidx) or tip == 'prog' and e.p.is_exi_bank(b) != s.exi[b]:
                        raise ValueError('Banca %s de pe Kronos nu se potrivește cu setul de pe laptop.' % b.replace('-', ''))
                    for i in range(128):
                        x, y = s._loc(tip, b, i)
                        e._w(e._off(tip, b, i)[0], s.d[x:y])
                for L in range(min(128, e.nr_liste)) if 'lista' in ce else ():
                    e._w(e._lista(L), s.d[slice(*s._loc('lista', '', L))])
                    if e.sdb:
                        s._nume_in_sdb(e, L)
                s.cu_global = False
                progres(65)
                s.cu_truse = 'truse' in ce and ia_alte(s._k(), e, lambda p: progres(65 + p * 30 // 100))
                if e.glob is not None and 'global' in ce:
                    try:
                        g = bytearray(kt.citeste(s._k(), 'global', '', 0)[1])
                        g[24580] = e.d[e.glob + 24580]          # protecția memoriei nu ține de set
                        e._w(e.glob, bytes(g))
                        s.cu_global = True
                    except ValueError:
                        pass                                    # rămâne Global-ul setului de pe laptop
            e.salveaza()
        except Exception:
            shutil.rmtree(folder_nou, ignore_errors=True)
            raise
        progres(100)
        return e.id

    # ------------------------------------------------------------------ adusul din alt set
    def adu(s, src_id, opt, elemente, progres=None):
        t = _Adu(s, src_id, opt, progres)
        J = t._ruleaza(elemente)
        with s.actiune('adusul din alt set'):
            for tip, b, i in t.scrise:
                x, y = s._loc(tip, b, i)
                s._w(x, t.D.d[x:y])
            if opt.get('sloturi'):
                J.append(s.pune_aduse(t, *opt['sloturi']))
        return [x for x in J if not x.startswith(('Setul este în', 'Sample-uri aduse', 'Verificare:'))]


class _Adu(kl.Transfer):
    """Transferul obișnuit, dar în memoria Kronos-ului: merge doar cu sample-uri care sunt deja încărcate acolo."""

    def __init__(t, ed, src_id, opt, progres):
        t.opt, t.log = opt, []
        t.progres = progres or (lambda p, m=None: None)
        t.src, t.dst = kl.SampleSet(*kl.din_id(src_id)), ed.ss
        t.S, t.D = kl.Pcg(src_id), copy.copy(ed.p)
        t.D.d = bytearray(ed.d)
        t.out, t.dbase = ed.ss.folder, ed.ss.base
        t.SU = uuid.UUID(t.src.uuid).bytes if t.src.uuid else b'\xff' * 16
        t.DU = ed.k.U or t.SU
        t.aliases, t.ms_map, t.new_kmp, t.placed, t.combi_puse, t.taken, t.scrise, t.adus = set(), {}, [], {}, {}, set(), [], 0
        bune = {x[0] for x in ed.sampleuri()}
        t.dst_sigs = {k: v for k, v in ed.k.semnaturi().items() if v in bune}
        t.used_by_combi = {(kl.ID_PB[t.D.d[o + 1]], t.D.d[o]) for cb in ed.p.combi_banks() for ci in range(ed.p.count('combi', cb)) if not ed.e_gol('combi', cb, ci)
                           for o in range(ed._off('combi', cb, ci)[0] + kl.TIMBRES, ed._off('combi', cb, ci)[0] + kl.TIMBRES + 16 * kl.TIMBRE_SIZE, kl.TIMBRE_SIZE) if t.D.d[o + 1] in kl.ID_PB}

    def need_ms(t, si):
        try:
            lipsa = si not in t.ms_map and t.src.has(si) and os.path.exists(t.src.kmp_path(si)) and t.src.signature(si)[1] and t.src.signature(si) not in t.dst_sigs
        except OSError:
            raise ValueError('Sample-ul %s din celălalt set are fișiere lipsă.' % t.src.nume_ms(si))
        if lipsa:
            raise ValueError('Cere sample-ul %s, de %s, care nu e încărcat în Kronos. Sample-uri noi intră doar din Disk: adu-l într-un set și încarcă setul.' % (t.src.nume_ms(si), kl.mb(t.src.size(si))))
        return super().need_ms(si)

    def scrie(t):
        pass

    def verifica(t):
        return 0
