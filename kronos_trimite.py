"""Trimite în Kronos, prin cablul USB, programe, combi-uri și set list-uri din setul deschis, fără modul Disk.

Mesajele (Korg, KRONOS MIDI SysEx): 72 cere un obiect, 73 obiectul, 76 scrie banca în memoria care rămâne, 24 răspunsul (0 = bine).
Obiectul e chiar bucata din PCG; doar programele HD-1 sunt mai scurte prin cablu (primii 3706 octeți din 4960).
Mersul: citește de pe Kronos fiecare loc, sare peste ce e deja la fel, salvează o copie, scrie, recitește, apoi oprește banca în memorie.
Până la ultimul pas nimic nu e definitiv: dacă se rupe legătura, oprirea și pornirea Kronos-ului aduce înapoi ce era.
Sample-urile, drum kiturile și wave sequence-urile nu trec pe aici.
"""
import glob, os, time
import kronos_lib as kl

OBJ = {'prog': 0, 'combi': 1, 'lista': 13}
OBJ_TOT = dict(OBJ, **{'global': 3})     # Global doar se trimite, Kronos Live nu-l ține
ORDINE = ('prog', 'combi', 'lista', 'global')     # întâi programele, apoi cine le folosește
HD1, EXI = 3706, 4960
VERSIUNE = {'prog': 5, 'combi': 3, 'lista': 0}
LISTA = 69416
GLOBAL = 24708
# Biții din Global care rămân cum sunt pe orgă, ca trimiterea să nu taie legătura cu laptopul: System Clock, canalul, Local, MIDI Clock,
# EXT.RTCommand, toate Enable-urile, Note Receive, protecția memoriei (Global.txt)
AL_ORGII = {7: 0x03, 24576: 0xFF, 24577: 0x8F, 24578: 0xFF, 24579: 0x03, 24580: 0xFF}
CODURI = {      # toate codurile din documentul Korg (KRONOS_MIDI_SysEx.txt, nota 6)
    1: 'modul în care e acum nu primește așa ceva, intră în Combi sau Program și încearcă din nou',
    2: 'nu cunoaște acest fel de date',
    3: 'datele n-au ajuns întregi, verifică cablul',
    4: 'locul nu există',
    5: 'nu mai are destule resurse acum, așteaptă puțin',
    6: 'o valoare din date e în afara limitelor',
    7: 'eroare internă a Kronos-ului',
    64: 'datele nu se potrivesc, de obicei banca e de alt fel, HD-1 față de EXi',
    65: 'memoria e protejată, scoate protecția din Global',
    66: 'memoria e plină'}


def _cod(r):
    return '%s, cod %d' % (CODURI[r], r) if r in CODURI else 'cod necunoscut, %d' % r


def in7(b):
    """8 biți -> 7 biți: la fiecare 7 octeți, unul în față cu biții de sus."""
    r = bytearray()
    for i in range(0, len(b), 7):
        g = b[i:i + 7]
        r.append(sum((x >> 7) << k for k, x in enumerate(g)))
        r += bytes(x & 127 for x in g)
    return bytes(r)


def din7(b):
    r = bytearray()
    for i in range(0, len(b), 8):
        m = b[i]
        r += bytes(x | (m >> k & 1) << 7 for k, x in enumerate(b[i + 1:i + 8]))
    return bytes(r)


def cod_banca(tip, banca):
    if tip in ('lista', 'global'):
        return 0
    if banca.startswith('I-'):
        return 'ABCDEFG'.index(banca[2])
    L = banca[2:]
    return 0x40 + 'ABCDEFG'.index(L[0]) + (7 if len(L) == 2 else 0)


BANCA_DIN_COD = {('prog', cod_banca('prog', b)): b for b in kl.PB}
BANCA_DIN_COD.update({('combi', cod_banca('combi', b)): b for b in kl.CB})
BANCA_DIN_COD[('lista', 0)] = ''
BANCA_TOT = {**BANCA_DIN_COD, ('global', 0): ''}


def cu_ale_orgii(nou, de_pe_orga):
    """Global-ul din set, cu legăturile MIDI și protecția lăsate cum sunt pe orgă."""
    c = bytearray(nou)
    for o, m in AL_ORGII.items():
        c[o] = c[o] & ~m & 255 | de_pe_orga[o] & m
    return bytes(c)


def corp(ed, tip, banca, nr):
    """Obiectul din setul deschis, cum pleacă prin cablu."""
    if tip == 'lista':
        o = ed._lista(nr)
        return bytes(ed.d[o:o + LISTA])
    if tip == 'global':
        return bytes(ed.d[ed.glob:ed.glob + GLOBAL])
    o, sz = (ed.p.prog if tip == 'prog' else ed.p.combi)(banca, nr)
    if tip == 'prog' and not ed.p.is_exi_bank(banca):
        sz = HD1
    return bytes(ed.d[o:o + sz])


def cu_ce_foloseste(ed, L):
    """Lista cerută plus combi-urile din set list-uri și programele din combi-uri (și cele de Drum Track), cât sunt în set."""
    out = dict.fromkeys(L)
    for tip, b, n in L:
        if tip == 'lista':
            for i in range(128):
                t = None if ed.slot_gol(n, i) else ed.slot_tinta(n, i)
                if t and t[1] in (ed.p.pidx if t[0] == 'prog' else ed.p.cidx) and t[2] < ed.p.count(t[0], t[1]):
                    out[t] = None
    for tip, b, n in list(out):
        if tip == 'combi':
            for pb, pi in ed.k.progs_combi(b, n):
                out[('prog', pb, pi)] = None
    for tip, b, n in list(out):
        if tip == 'prog':
            o = ed.p.prog(b, n)[0]
            pb = kl.ID_PB.get(ed.d[o + 2689])
            if ed.d[o + 1295] & 0x10 and pb in ed.p.pidx:
                out[('prog', pb, ed.d[o + 2688] & 127)] = None
    return sorted(out, key=lambda x: (ORDINE.index(x[0]), cod_banca(*x[:2]), x[2]))


def spus(L):
    """„12 programe, 3 combi-uri și un set list”"""
    N = {t: sum(x[0] == t for x in L) for t in ORDINE}
    F = {'prog': ('un program', 'programe'), 'combi': ('un combi', 'combi-uri'), 'lista': ('un set list', 'set list-uri'), 'global': ('setările din Global', '')}
    B = [F[t][0] if N[t] == 1 else '%d %s%s' % (N[t], 'de ' if N[t] % 100 == 0 or N[t] % 100 > 19 else '', F[t][1]) for t in ORDINE if N[t]]
    return ' și '.join([', '.join(B[:-1])] * (len(B) > 1) + B[-1:])


# ------------------------------------------------------------------------------------- vorba cu Kronos-ul

def _loc(tip, banca, nr):
    return ('Global' if tip == 'global' else '%03d' % nr if tip == 'lista' else '%s %03d' % (banca.replace('-', ''), nr))


def _nr(n):
    return [n >> 7 & 127, n & 127]


def citeste(k, tip, banca, nr):
    """(versiunea, obiectul) de pe Kronos. Încearcă de trei ori."""
    ob, bk = OBJ_TOT[tip], cod_banca(tip, banca)

    def bun(m):
        return m[4] == 0x73 and list(m[5:9]) == [ob, bk] + _nr(nr) or m[4] == 0x24 and m[5] != 0
    for _ in range(3):
        m = k.cere([0x72, ob, bk] + _nr(nr), bun, 40 if tip in ('lista', 'global') else 6)
        if m and m[4] == 0x24:
            raise ValueError('Kronos-ul nu dă locul %s: %s.' % (_loc(tip, banca, nr), _cod(m[5])))
        if m:
            b = din7(bytes(m[10:-1]))
            if len(b) in ((HD1, EXI) if tip == 'prog' else (7810,) if tip == 'combi' else (GLOBAL,) if tip == 'global' else (LISTA,)):
                return m[9], b
    raise ValueError('Kronos-ul nu răspunde. Verifică în el, la Global, MIDI, să fie bifat Enable Exclusive, și canalul să fie cel din Setări.')


def scrie(k, tip, banca, nr, ver, b):
    m = k.cere([0x73, OBJ_TOT[tip], cod_banca(tip, banca)] + _nr(nr) + [ver] + list(in7(b)), lambda m: m[4] == 0x24, 40 if tip in ('lista', 'global') else 8)
    return -1 if m is None else m[5]


def opreste_banca(k, tip, banca):
    m = k.cere([0x76, OBJ_TOT[tip], cod_banca(tip, banca)], lambda m: m[4] == 0x24, 40)
    return -1 if m is None else m[5]


# ------------------------------------------------------------------------------------- copia

def salveaza_copia(folder, V):
    """V: [(tip, banca, nr, versiune, corp)] într-un .syx obișnuit."""
    os.makedirs(folder, exist_ok=True)
    cale = os.path.join(folder, time.strftime('%Y-%m-%d %H.%M.%S') + '.syx')
    with open(cale + '.tmp', 'wb') as f:
        for tip, b, n, ver, c in V:
            f.write(bytes([0xF0, 0x42, 0x30, 0x68, 0x73, OBJ_TOT[tip], cod_banca(tip, b)] + _nr(n) + [ver]) + in7(c) + b'\xf7')
        f.flush()
        os.fsync(f.fileno())
    os.replace(cale + '.tmp', cale)
    for x in sorted(glob.glob(os.path.join(glob.escape(folder), '*.syx')))[:-20]:
        os.remove(x)
    return cale


def citeste_copia(cale):
    T = {v: t for t, v in OBJ_TOT.items()}
    out = []
    for m in open(cale, 'rb').read().split(b'\xf7'):
        if len(m) > 10:
            t = T[m[5]]
            out.append((t, BANCA_TOT[(t, m[6])], m[7] << 7 | m[8], m[9], din7(m[10:])))
    return out


# ------------------------------------------------------------------------------------- trimiterea

def trimite(k, CE, folder_copii, progres=lambda p: None, oprire=None):
    """CE: [(tip, banca, nr, corp)]. Întoarce (câte s-au schimbat, câte erau deja la fel)."""
    CE = sorted(CE, key=lambda x: (ORDINE.index(x[0]), cod_banca(*x[:2]), x[2]))
    n = max(1, len(CE))
    # 1. ce e acum pe Kronos; aici se poate opri oricând
    V, NOU, rele = [], [], []
    for i, (tip, b, nr, c) in enumerate(CE):
        if oprire and oprire.get('da'):
            raise ValueError('Oprit. Pe Kronos nu s-a schimbat nimic.')
        ver, vechi = citeste(k, tip, b, nr)
        if tip == 'global' and len(vechi) == len(c):
            c = cu_ale_orgii(c, vechi)
        if len(vechi) != len(c):
            if b not in rele:
                rele.append(b)
        elif vechi != c:
            V.append((tip, b, nr, ver, vechi))
            NOU.append((tip, b, nr, ver, c))
        progres(1 + 44 * (i + 1) // n)
    if rele:
        raise ValueError('Pe Kronos banca %s e de alt fel decât în set (HD-1 față de EXi). Nu am schimbat nimic. Încarcă o dată setul din Disk, apoi merge și prin cablu.' % ', '.join(x.replace('-', '') for x in rele))
    if not NOU:
        progres(100)
        return 0, len(CE)
    salveaza_copia(folder_copii, V)
    # 2. scrie și recitește
    n = len(NOU)
    for i, (tip, b, nr, ver, c) in enumerate(NOU):
        for proba in range(3):
            r = scrie(k, tip, b, nr, ver, c)
            if r == 0 or r == -1:
                a = citeste(k, tip, b, nr)[1]
                if sum(x != y for x, y in zip(a, c)) <= 16:       # Kronos-ul poate îndrepta singur câțiva octeți
                    break
        else:
            raise ValueError('Kronos-ul nu a primit locul %s%s. Nu am salvat nimic în el: oprește-l și pornește-l, și are iar ce avea.'
                             % (_loc(tip, b, nr), ': ' + _cod(r) if r > 0 else ''))
        progres(45 + 45 * (i + 1) // n)
    # 3. rămâne și după oprire
    B = list(dict.fromkeys(x[:2] for x in NOU))
    for i, (tip, b) in enumerate(B):
        r = opreste_banca(k, tip, b)
        if r:
            raise ValueError('Datele au ajuns în Kronos, dar %s (%s). La oprire se pierd. Încearcă din nou.'
                             % ('setările din Global nu s-au salvat' if tip == 'global' else 'banca %s nu s-a salvat' % (b.replace('-', '') or 'de set list-uri'), _cod(r) if r > 0 else 'nu a răspuns'))
        progres(90 + 10 * (i + 1) // len(B))
    return n, len(CE) - n


def altfel(k, ed, L, progres=lambda p: None, oprire=None):
    """Care din locurile L sunt pe Kronos altfel decât în set. Doar citește."""
    out = []
    for i, x in enumerate(L):
        if oprire and oprire.get('da'):
            raise ValueError('Oprit. Pe Kronos nu s-a schimbat nimic.')
        if citeste(k, *x)[1] != corp(ed, *x):
            out.append(x)
        progres(100 * (i + 1) // len(L))
    return out


def ultima_copie(folder):
    L = sorted(glob.glob(os.path.join(glob.escape(folder), '*.syx')))
    return L[-1] if L else None
