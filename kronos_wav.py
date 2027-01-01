"""Din WAV-uri în set: fac sample-uri Kronos (KSF), multisample (KMP), apoi programul sau combi-ul care le cântă.

Formatul e cel din seturile lui: KSF = SMP1, SNO1, NAME, SMD1 (16 biți, mono, big-endian); KMP = MSP1, MNO1, NAME, RLP1, RLP3, RLP2.
"""
import os, re, shutil, struct, uuid
import numpy as np
import kronos_lib as kl, kronos_edit as ke
from pa5_ritm import _intinde_rata, citeste_wav

CLASE = {'do': 0, 're': 2, 'mi': 4, 'fa': 5, 'sol': 7, 'la': 9, 'si': 11, 'c': 0, 'd': 2, 'e': 4, 'f': 5, 'g': 7, 'a': 9, 'b': 11, 'h': 11}
FELURI = ['Un program, cu WAV-urile împărțite pe clape', 'Un program de tobe sau efecte, fiecare WAV pe clapa lui', 'Câte un program din fiecare WAV', 'Un combi, cu câte un timbru din fiecare WAV']
PE_CLAPE, TOBE, PROGRAME, COMBI = range(4)


def nota_din_nume(t):
    """Nota scrisă în numele fișierului (C4, F#3, Sol 3, La diez 2), sau None."""
    r = None
    for m in re.finditer(r'(?<![a-z])(do|re|mi|fa|sol|la|si|[a-h])[ _-]?(#|diez|sharp|bemol|flat|b(?=[ _-]?-?\d))?[ _-]?(-1|\d)(?!\d)', t.lower()):
        n = CLASE[m.group(1)] + {None: 0, '#': 1, 'diez': 1, 'sharp': 1}.get(m.group(2), -1) + 12 * (int(m.group(3)) + 1)
        r = n if 0 < n < 128 else r
    return r


def nota_din_sunet(x, rata):
    """Înălțimea sunetului (YIN), ca notă întreagă, sau None dacă nu e limpede."""
    x = np.asarray(x, 'float64')
    if len(x) < 4096 or not np.abs(x).max():
        return None
    N, mic, mare = 8192 if rata > 24000 else 4096, max(2, int(rata / 2200)), int(rata / 27)
    N = max(N, 2 * mare)
    hop = N // 2
    E = [(np.square(x[a:a + N]).mean(), a) for a in range(0, max(1, len(x) - N), hop)]
    varf = max(e for e, _ in E)
    R = []
    for e, a in [q for q in E if q[0] > varf / 30][:40]:
        y = x[a:a + N]
        if len(y) < N:
            y = np.pad(y, (0, N - len(y)))
        W = N - mare
        y = y - y.mean()
        F = np.fft.rfft(y, 2 * N)
        G = np.fft.rfft(y[:W], 2 * N)
        c = np.fft.irfft(F * np.conj(G))[:mare]
        q = np.concatenate(([0], np.cumsum(y * y)))
        d = q[W] + (q[np.arange(mare) + W] - q[np.arange(mare)]) - 2 * c
        d[0] = 0
        m = d * np.arange(mare) / np.maximum(np.cumsum(d), 1e-9)
        bune = np.nonzero(m[mic:] < .15)[0]
        if not len(bune):
            continue
        k = bune[0] + mic
        while k + 1 < mare and m[k + 1] < m[k]:
            k += 1
        if 0 < k < mare - 1:
            s, t, u = m[k - 1:k + 2]
            k = k + (s - u) / (2 * (s - 2 * t + u)) if s - 2 * t + u else k
        R.append(69 + 12 * np.log2(rata / k / 440))
    if len(R) < 1:
        return None
    med = float(np.median(R))
    if np.mean(np.abs(np.array(R) - med) < .6) < .6:
        return None
    n = int(round(med))
    return n if 0 < n < 128 else None


def _smpl(d):
    """(nota, (începutul, sfârșitul buclei) sau None) din bucata smpl a unui WAV."""
    p = 12
    while p + 8 <= len(d):
        t, n = d[p:p + 4], struct.unpack('<I', d[p + 4:p + 8])[0]
        if t == b'smpl' and n >= 36 and p + 44 <= len(d):
            nota, cate = struct.unpack('<I', d[p + 20:p + 24])[0], struct.unpack('<I', d[p + 36:p + 40])[0]
            if cate and n >= 60 and p + 68 <= len(d):
                fel, a, b = struct.unpack('<III', d[p + 48:p + 60])
                return nota, (a, b) if fel == 0 and b > a else None
            return nota, None
        p += 8 + n + (n & 1)
    return None, None


class Wav:
    """Un WAV pregătit: mono, 16 biți, cu nota lui."""

    def __init__(s, cale):
        s.cale = cale
        s.nume = os.path.splitext(os.path.basename(cale))[0]
        with open(cale, 'rb') as f:
            d = f.read()
        rata, C = citeste_wav(d)
        s.stereo = len(C) > 1
        y = C[0] if not s.stereo else ((C[0].astype('int32') + C[1]) // 2).astype('int16')
        n0 = len(y)
        unitate, s.bucla = _smpl(d)
        s.rata, s.y = _intinde_rata(y, rata)
        if len(s.y) < 16:
            raise ValueError('%s e prea scurt.' % os.path.basename(cale))
        if s.bucla:
            a, b = (min(len(s.y) - 1, int(v * len(s.y) / n0)) for v in s.bucla)
            s.bucla = (a, b) if b - a > 8 else None
        scris, auzit = nota_din_nume(s.nume), nota_din_sunet(s.y[:s.rata * 4], s.rata)
        # octava scrisă în nume diferă de la un program la altul; dacă sunetul spune aceeași notă, a lui e octava
        s.nota = auzit if auzit and (scris is None or (scris - auzit) % 12 == 0) else scris or (unitate if unitate and unitate != 60 and unitate < 128 else None)
        s.sigur = s.nota is not None
        s.nota = s.nota or 60
        s.clapa = s.nota

    @property
    def octeti(s):
        return 92 + len(s.y) * 2

    def asculta(s):
        import io, wave
        f = io.BytesIO()
        w = wave.open(f, 'wb')
        w.setnchannels(1), w.setsampwidth(2), w.setframerate(s.rata)
        w.writeframes(s.y.astype('<i2').tobytes())
        w.close()
        return f.getvalue()


def _buc(n, d):
    return n + struct.pack('>I', len(d)) + d


def ksf(w, nr):
    nume, n = ke.ascii_nume(w.nume, 24) or 'Sample', len(w.y)
    a, b = w.bucla or (0, n - 1)
    return (_buc(b'SMP1', nume[:16].encode().ljust(16, b' ') + struct.pack('>IIII', 0, a, a, b)) + _buc(b'SNO1', struct.pack('>I', nr))
            + _buc(b'NAME', nume.encode().ljust(24, b' ')) + _buc(b'SMD1', struct.pack('>IBBBBI', w.rata, 0 if w.bucla else 0x80, 0, 1, 16, n) + w.y.astype('>i2').tobytes()))


def zone(W, tobe):
    """[(Wav, nota lui, ultima clapă)], de jos în sus."""
    L = sorted(W, key=lambda w: w.clapa)
    for a, b in zip(L, L[1:]):
        if a.clapa == b.clapa:
            raise ValueError('%s și %s au aceeași notă, %s. Schimbă una cu F2.' % (a.nume, b.nume, ke.nota(a.clapa)))
    return [(w, w.clapa, w.clapa if tobe else 127 if k == len(L) - 1 else (w.clapa + L[k + 1].clapa) // 2) for k, w in enumerate(L)]


def kmp(nume, nr, Z, tobe):
    """Z = [(nota sau None, ultima clapă, fișierul)]"""
    n = len(Z)
    r1 = b''.join(bytes(((nt or 0) | (0x80 if tobe and nt is not None else 0), sus, 0, 0, 64, 0)) + f.encode().ljust(12, b'\0') for nt, sus, f in Z)
    return (_buc(b'MSP1', nume[:16].encode().ljust(16, b' ') + bytes((n, 0))) + _buc(b'MNO1', struct.pack('>I', nr)) + _buc(b'NAME', nume.encode().ljust(24, b' '))
            + _buc(b'RLP1', r1) + _buc(b'RLP3', bytes(6 * n)) + _buc(b'RLP2', bytes(4 * n)))


def _ksc(ss, K, M, D, nms, nds):
    """Trece în cele două KSC-uri fișierele KMP K, numele multisample-urilor M și ale sample-urilor D."""
    A = ss.ksc[:] or ['#KORG Script Version 1.0', '#v2']
    if not any(l.startswith('#uuid:') for l in A):
        A.insert(next((k + 1 for k, l in reversed(list(enumerate(A))) if l.startswith(('#KORG', '#v2'))), 0), '#uuid:' + ss.uuid)
    li = max([i for i, l in enumerate(A) if l and not l.startswith('#') and l.upper().endswith('.KMP')] or [i for i, l in enumerate(A) if l.startswith('#uuid:')])
    A[li + 1:li + 1] = K
    us = [i for i, l in enumerate(A) if l.startswith('#>User.')]
    ui = us[-1] if us else li + len(K)
    A[ui + 1:ui + 1] = ['#>User.0.2.' + k for k in K]
    B = ss.ub[:] or ['#KORG Script Version 1.0', '#v2']
    if not ss.ms and ss.idx:                # fără nume de multisample-uri lista veche s-ar număra altfel
        M = ['#>>uuid:%s.MS%d.1.0.%s' % (ss.uuid, i, os.path.splitext(ss.idx[i])[0]) for i in sorted(ss.idx)] + M
    for fel, L in (('MS', M), ('DS', D)):
        p = [i for i, l in enumerate(B) if re.match(r'#>>uuid:.*\.%s\d+\.' % fel, l)] or [i for i, l in enumerate(B) if re.match(r'#>>uuid:.*\.MS\d+\.', l)] or [1]
        B[p[-1] + 1:p[-1] + 1] = L
    cap = '#>uuid:%s.%d.%d.%s' % (ss.uuid, nms, nds, ss.base)
    k = next((i for i, l in enumerate(B) if l.startswith('#>uuid:' + ss.uuid)), None)
    if k is None:
        B.append(cap)
    else:
        m = re.match(r'#>uuid:[0-9a-f-]+\.\d+\.\d+\.(.*)', B[k])
        B[k] = '#>uuid:%s.%d.%d.%s' % (ss.uuid, nms, nds, m.group(1) if m else ss.base)
    return A, B


def fa_multisample(ed, L):
    """L = [(nume, [Wav], tobe)]. Scrie fișierele în copia de lucru și întoarce numerele multisample-urilor."""
    ss = ed.ss
    if not ss.uuid:
        ss.uuid = str(uuid.uuid4())
    dir_, facute, K, M, D, out = os.path.join(ss.folder, ss.base), [], [], [], [], []
    di, ds = ss.next_index(), max(ss.ds, default=-1) + 1
    vechi = {p: open(p, 'rb').read() if os.path.exists(p) else None for p in (os.path.join(ss.folder, ss.base + x) for x in ('.KSC', '_UserBank.KSC'))}
    try:
        for nume, W, tobe in L:
            nume = ke.ascii_nume(nume, 24)
            nr = '%03d' % di
            pref = re.sub(r'[^A-Z0-9_]', '_', nume.upper())[:8 - len(nr)].ljust(8 - len(nr), '_')
            stem, k = pref + nr, 0
            while any(os.path.exists(os.path.join(dir_, stem + x)) for x in ('', '.KMP')):
                k += 1
                stem = ('N%d' % k + pref)[:len(pref)] + nr
            fold = os.path.join(dir_, stem)
            os.makedirs(fold)
            facute.append(fold)
            Z, jos = [], 0
            for j, (w, nt, sus) in enumerate(zone(W, tobe)):
                if tobe and nt > jos:           # clapele fără sunet
                    Z.append((None, nt - 1, 'SKIPPEDSAMPL'))
                f = 'MS%03d%03d.KSF' % (di % 1000, j)
                with open(os.path.join(fold, f), 'wb') as x:
                    x.write(ksf(w, ds))
                D.append('#>>uuid:%s.DS%d.1.0.%s' % (ss.uuid, ds, ke.ascii_nume(w.nume, 24)))
                Z.append((nt, sus, f))
                ds, jos = ds + 1, sus + 1
            if tobe and jos < 128:
                Z.append((None, 127, 'SKIPPEDSAMPL'))
            if len(Z) > 128:
                raise ValueError('Un multisample ține cel mult 128 de sample-uri.')
            facute.append(fold + '.KMP')
            with open(fold + '.KMP', 'wb') as x:
                x.write(kmp(nume, di, Z, tobe))
            K.append(stem + '.KMP')
            M.append('#>>uuid:%s.MS%d.1.0.%s' % (ss.uuid, di, nume))
            out.append(di)
            di += 1
        A, B = _ksc(ss, K, M, D, di, ds)
        kl.wr_lines(os.path.join(ss.folder, ss.base + '.KSC'), A)
        kl.wr_lines(os.path.join(ss.folder, ss.base + '_UserBank.KSC'), B)
        ed.reia_setul()
        if any(not ed.ss.has(k) for k in out):
            raise ValueError('Sample-urile nu s-au putut trece în set.')
    except Exception:
        for p in facute:
            shutil.rmtree(p, ignore_errors=True) if os.path.isdir(p) else os.path.exists(p) and os.remove(p)
        for p, d in vechi.items():
            if d is None:
                os.path.exists(p) and os.remove(p)
            else:
                open(p, 'wb').write(d)
        ed.reia_setul()
        raise
    return out


def _libere(ed, tip, banca, cate):
    """Primele locuri goale: întâi în banca aleasă, după ultimul ocupat, apoi în celelalte bănci user."""
    B = ed.p.prog_banks() if tip == 'prog' else ed.p.combi_banks()
    out = []
    for b in [banca] + [x for x in B if x != banca and x.startswith('U-')]:
        if b not in B or (tip == 'prog' and ed.p.is_exi_bank(b)):
            continue
        bun = [i for i in range(ed.locuri(tip, b)) if ed.e_gol(tip, b, i) and not ed.folosiri(tip, b, i)]
        u = max((i for i in range(ed.locuri(tip, b)) if not ed.e_gol(tip, b, i)), default=-1)
        out += [(b, i) for i in [x for x in bun if x > u] + [x for x in bun if x < u]]
        if len(out) >= cate:
            return out[:cate]
    raise ValueError('Nu mai sunt destule locuri goale de %s.' % ke.NUME_TIP[tip])


def banci_bune(ed):
    """Băncile în care se pot pune programe cu sample-uri."""
    return [b for b in ed.p.prog_banks() if b.startswith('U-') and not ed.p.is_exi_bank(b)]


def fa(ed, W, fel, nume, banca, model=None):
    """Întoarce (tip, bancă, număr) al sunetului făcut (primul, dacă sunt mai multe) și lista programelor."""
    if not W:
        raise ValueError('Nu ai pus niciun WAV.')
    nume = ke.ascii_nume(nume, 24)
    if not nume or nume in kl.INIT_PROG + kl.INIT_COMBI:
        raise ValueError('Dă-i un nume.')
    if fel == COMBI and len(W) > 16:
        raise ValueError('Un combi are cel mult 16 timbre, iar tu ai pus %d WAV-uri.' % len(W))
    unul = fel in (PE_CLAPE, TOBE)
    if unul:
        zone(W, fel == TOBE)
    P = [(nume, W, fel == TOBE)] if unul else [((ke.ascii_nume(w.nume, 24) or '%s %d' % (nume[:20], k + 1)), [w], False) for k, w in enumerate(W)]
    locuri = _libere(ed, 'prog', banca, len(P))
    lc = _libere(ed, 'combi', 'U-A', 1)[0] if fel == COMBI else None
    gol = ed.program_gol(locuri[0][0])
    rec = gol
    if model:
        o, z = ed._off(*model)
        rec = bytes(ed.d[o:o + z])
        if rec[kl.OSCMODE] & 7 not in (0, 1) or len(rec) != len(gol):
            raise ValueError('Ca model merge doar un program HD-1 obișnuit, fără tobe.')
    N = fa_multisample(ed, P)
    with ed.actiune('sunetul din WAV-uri'):
        for (n, _, _), (b, i), ms in zip(P, locuri, N):
            r = bytearray(rec)
            r[kl.OSCMODE] &= 0xF8                               # un singur oscilator
            q, t = kl.ZONE0, 8 * kl.ZONE_STRIDE
            r[q:q + t] = gol[q:q + t]                           # cu o singură zonă, pe toate vitezele
            o = ed._off('prog', b, i)[0]
            ed._w(o, r)
            ed.leaga(b, i, 0, 0, ms)
            ed._w(o, ed._nume_bytes(o, n))
        if lc:
            ed._uita()
            ed.combi_nou(*lc, nume, locuri)
    return (('combi',) + lc if lc else ('prog',) + locuri[0]), locuri
