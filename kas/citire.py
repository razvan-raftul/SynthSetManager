"""Citește exact scrisul de pe ecranul Kronos-ului: literele au mereu aceiași pixeli, deci se caută în tabel, nu se ghicesc."""
import json, os, re, sys
import numpy as np

AICI = os.path.join(sys._MEIPASS, 'kas') if hasattr(sys, '_MEIPASS') else os.path.dirname(os.path.abspath(__file__))
IMAX, WMAX = 24, 26             # mai mari de atât nu sunt litere


def bucati(M):
    """Componentele legate (8 vecini) din masca M: [x0, y0, x1, y1, [(y, xa, xb)...]], capetele incluse."""
    P = np.zeros((M.shape[0], M.shape[1] + 2), np.int8)
    P[:, 1:-1] = M
    D = np.diff(P, axis=1)
    ys, xa = np.nonzero(D == 1)
    xb = np.nonzero(D == -1)[1] - 1
    n = len(ys)
    tata = list(range(n))

    def rad(i):
        while tata[i] != i:
            tata[i] = tata[tata[i]]
            i = tata[i]
        return i
    ys, xa, xb = ys.tolist(), xa.tolist(), xb.tolist()
    j = 0
    for i in range(n):
        y = ys[i]
        while ys[j] < y - 1:
            j += 1
        k = j
        while k < i and ys[k] == y - 1:
            if xb[k] + 1 >= xa[i] and xa[k] - 1 <= xb[i]:
                a, b = rad(i), rad(k)
                if a != b:
                    tata[max(a, b)] = min(a, b)
            k += 1
        while j < i and ys[j] == y - 1 and xb[j] + 1 < xa[i]:
            j += 1
    C = {}
    for i in range(n):
        r = rad(i)
        c = C.get(r)
        if c is None:
            C[r] = [xa[i], ys[i], xb[i], ys[i], [(ys[i], xa[i], xb[i])]]
        else:
            c[0] = min(c[0], xa[i]); c[2] = max(c[2], xb[i]); c[3] = max(c[3], ys[i])
            c[4].append((ys[i], xa[i], xb[i]))
    return list(C.values())


def _uneste(a, b):
    return [min(a[0], b[0]), min(a[1], b[1]), max(a[2], b[2]), max(a[3], b[3]), a[4] + b[4]]


def randuri(M, gol=9):
    """Grupurile de litere aflate pe același rând; fiecare e lista lui de bucăți."""
    C = [c for c in bucati(M) if c[3] - c[1] < IMAX and c[2] - c[0] < WMAX]
    C.sort(key=lambda c: c[0])
    # punctele de la i, j, : ; ! ? merg la bucata lor
    mici = [c for c in C if c[3] - c[1] <= 2 and c[2] - c[0] <= 3]
    mari = [c for c in C if not (c[3] - c[1] <= 2 and c[2] - c[0] <= 3)]
    raman = []
    for p in mici:
        cel, dm = None, 4
        for k, m in enumerate(mari):
            if m[0] <= p[2] and p[0] <= m[2]:
                d = m[1] - p[3]
                if 0 < d < dm:
                    cel, dm = k, d
                d = p[1] - m[3]
                if 0 < d < dm and m[2] - m[0] <= 8:
                    cel, dm = k, d
        if cel is None:
            raman.append(p)
        else:
            mari[cel] = _uneste(mari[cel], p)
    C = sorted(mari + raman, key=lambda c: c[0])
    tata = list(range(len(C)))

    def rad(i):
        while tata[i] != i:
            i = tata[i]
        return i
    for i, a in enumerate(C):
        for j in range(i + 1, len(C)):
            b = C[j]
            if b[0] > a[2] + gol + WMAX:
                break
            if b[0] - a[2] <= max(gol, min(a[3] - a[1], b[3] - b[1]) * 3 // 4) and min(a[3], b[3]) >= max(a[1], b[1]):
                tata[rad(j)] = rad(i)
    G = {}
    for i, c in enumerate(C):
        G.setdefault(rad(i), []).append(c)
    return list(G.values())


def litere(g):
    """Taie un grup pe coloanele goale: [(x0, x1, y_sus, y_jos, formă)]; forma = lățimea și rândurile ca numere."""
    g = sorted(g, key=lambda c: c[0])
    out = []
    for c in g:
        if out and c[0] <= out[-1][2]:
            out[-1] = _uneste(out[-1], c)
        else:
            out.append(c)
    R = []
    for x0, y0, x1, y1, L in out:
        r = [0] * (y1 - y0 + 1)
        for y, a, b in L:
            r[y - y0] |= ((1 << (b - a + 1)) - 1) << (x1 - b)
        R.append((x0, x1, y0, y1, '%d:%s' % (x1 - x0 + 1, ','.join('%x' % v for v in r))))
    return R


_T = None


def tabel():
    global _T
    if _T is None:
        _T = json.load(open(os.path.join(AICI, 'litere.json'), encoding='utf-8'))
    return _T


def _curata(w, r):
    """Forma fără rândurile și coloanele goale de pe margini."""
    while r and not r[0]:
        r = r[1:]
    while r and not r[-1]:
        r = r[:-1]
    if not r:
        return None
    o = 0
    for v in r:
        o |= v
    z = 0
    while not o >> z & 1:
        z += 1
    return '%d:%s' % (o.bit_length() - z, ','.join('%x' % (v >> z) for v in r))


_banca, _apr = None, {}


def _mat(f):
    w, r = f.split(':')
    w = int(w)
    return np.array([[int(h, 16) >> (w - 1 - b) & 1 for b in range(w)] for h in r.split(',')], np.int8)


def aproape(f):
    """Litera cea mai apropiată, pentru forme care nu sunt în tabel (scrisul mare din Set List). None dacă nu seamănă destul."""
    global _banca
    if f in _apr:
        return _apr[f]
    if _banca is None:
        _banca = {}
        L = dict(json.load(open(os.path.join(AICI, 'banca.json'), encoding='utf-8')))
        L.update(tabel())
        for g, c in L.items():
            w, h = int(g.split(':')[0]), g.count(',') + 1
            if h >= 5 and c.strip('.,-_:\'') and len(c) == 1:
                _banca.setdefault((w, h), []).append((_mat(g), c))
    m = _mat(f)
    h, w = m.shape
    A = np.zeros((h + 2, w + 2), np.int8)
    A[1:-1, 1:-1] = m
    cel = {}
    for dw in (-1, 0, 1):
        for dh in (-1, 0, 1):
            for b, c in _banca.get((w + dw, h + dh), ()):
                for ox in ((1,) if dw == 0 else (1, 1 - dw) if dw < 0 else (0, 1)):
                    for oy in ((1,) if dh == 0 else (1, 1 - dh) if dh < 0 else (0, 1)):
                        B = np.zeros_like(A)
                        B[oy:oy + h + dh, ox:ox + w + dw] = b
                        d = int((A != B).sum()) + abs(dw) + abs(dh)
                        if d < cel.get(c, 999):
                            cel[c] = d
    o = sorted(cel.items(), key=lambda x: x[1])
    n = int(m.sum())
    _apr[f] = o[0][0] if o and (o[0][1] <= (.3 if h >= 11 else .2) * n and (len(o) < 2 or o[1][1] > o[0][1]) or h >= 12 and o[0][1] <= .4 * n and (len(o) < 2 or o[1][1] > 1.15 * o[0][1])) else None
    return _apr[f]


_taiate = {}


def spune_forma(f):
    """Litera, sau două-trei litere lipite (ff, tt, rf), sau None."""
    T = tabel()
    if f in T:
        return T[f]
    if f not in _taiate:
        rez = None
        w, r = f.split(':')
        w, r = int(w), [int(x, 16) for x in r.split(',')]
        if 5 <= w <= WMAX and 5 <= len(r) <= 18:
            for c in range(w - 2, 1, -1):          # c = câte coloane rămân în dreapta
                a, b = _curata(w - c, [v >> c for v in r]), _curata(c, [v & ((1 << c) - 1) for v in r])
                x = T.get(a) if a else None
                if x and len(x) == 1 and (x.isalnum() or x == '\x01') and b:
                    y = T.get(b) or (spune_forma(b) if c < w - 2 and c >= 5 else None)
                    if y and (y[0].isalnum() or y[0] == '\x01'):
                        rez = x + y
                        break
        _taiate[f] = rez
    return _taiate[f]


_L = re.compile(r'\b(Se|Ctr|Contro|Interva|Leve|Pane|Voca|Norma|Manua|Initia|Tota|Genera|Globa|Loca|Seria|Dia|Rea|Fina|Peda|Bel|Vo|Seque|Cance|Fil|Fu|Ce|Al|Interna|Externa|Origina|Decima|Vertica|Critica|Digita|Specia|Orchestra|Meta|Crysta|Nylo)1(?=$|[^\w])')


def _l_sau_I(t):
    t = re.sub(r'(?<=[a-z])1(?=[a-z])', 'l', t)
    t = _L.sub(r'\1l', t)
    if '\x01' not in t:
        return t
    L = list(t)
    for i, c in enumerate(L):
        if c == '\x01':
            a = L[i - 1] if i else ' '
            b = L[i + 1] if i + 1 < len(L) else ' '
            if a.islower() or (a == '\x01' and i and L[i - 1] == 'l'):
                L[i] = 'l'
            elif a.isupper():
                L[i] = 'I' if b.isupper() or not b.isalpha() else 'l'
            elif b.isupper() or b.isdigit() or b in 'nmsdfrcpvt':
                L[i] = 'I'
            else:
                L[i] = 'l' if b.isalpha() else 'I'
    return ''.join(L)


class Text:
    __slots__ = ('x0', 'y0', 'x1', 'y1', 't', 'cul', 'fond')

    def __init__(s, *a):
        s.x0, s.y0, s.x1, s.y1, s.t, s.cul, s.fond = a

    def __repr__(s):
        return '%s@%d,%d' % (s.t, s.x0, s.y0)


def _din_grup(L, spatiu, k=None):
    """Textele dintr-un grup de litere; se rupe la forme necunoscute și unde trece o linie despărțitoare printre litere."""
    ys, yj = min(x[2] for x in L), max(x[3] for x in L)
    out, cur = [], []

    def gata():
        if cur:
            out.append(list(cur))
            cur.clear()
    S = [spune_forma(l[4]) for l in L]
    st = sum(c is not None and len(c.strip('.,-')) > 0 for c in S)
    if None in S and len(S) >= 3:
        mari = [l for l in L if l[3] - l[2] >= 10 and 1 <= l[1] - l[0] <= 25]
        for i, l in enumerate(L):
            h, w = l[3] - l[2] + 1, l[1] - l[0] + 1
            if S[i] is None and 6 <= h <= 22 and 2 <= w <= 26 and (st >= .5 * len(S) or len(mari) >= .5 * len(L)):
                S[i] = aproape(l[4])
    # c/C, o/O, s/S… au aceeași formă: hotărăște înălțimea față de literele înalte din același rând
    I = sorted(l[3] - l[2] + 1 for l, c in zip(L, S) if c and c[-1] in 'ABDEFGHIJKLMNPRTUY123456789bdhkl\x01')
    H = I[len(I) // 2] if I else 0
    for i, l in enumerate(L):
        c, h, w = S[i], l[3] - l[2] + 1, l[1] - l[0] + 1
        if H and c and len(c) == 1 and c in 'cosvwxzCOSVWXZ':
            S[i] = c.upper() if h >= .87 * H else c.lower()
        elif c is None and H >= 6:
            if h <= H / 3 and w >= 1.3 * h and w <= H and L[i][2] > ys + H * .25 and l[3] < ys + H * .8:
                S[i] = '-'
            elif w <= 4 and h >= .5 * H and h <= H and w >= 2:
                r = [int(v, 16) for v in l[4].split(':')[1].split(',')]
                p = (1 << w) - 1
                if r[0] == p and r[-1] == p and all(v in (0, p) for v in r) and r.count(0) >= 3:
                    S[i] = ':'
    for i, (x0, x1, y0, y1, f) in enumerate(L):
        c = S[i]
        if c is None:
            # o literă pe care n-o știu, prinsă între litere știute: rămâne în text ca semn de întrebare
            if cur and i + 1 < len(L) and x1 - x0 < max(12, H + 8) and 4 < y1 - y0 < max(14, H + 6) and x0 - cur[-1][1] < 6 and L[i + 1][0] - x1 < 6 and S[i + 1]:
                c = '?'
            else:
                gata()
                continue
        if cur and k is not None and x0 - cur[-1][1] >= 3:
            z = k[ys:yj + 1, cur[-1][1] + 1:x0]
            if (z == z[0, 0]).sum() < z.size and (z != z[0, 0]).all(axis=0).any() or (z[:, 1:] != z[:, :-1]).all(axis=0).any():
                gata()
        cur.append((x0, x1, y0, y1, c))
    gata()
    R = []
    for g in out:
        t = ''
        for i, (x0, x1, y0, y1, c) in enumerate(g):
            a = g[i - 1][4][-1] if i else ' '
            ingust = a in '1:.' and (c[0].isdigit() or c[0] in ':.') or c[0] in '1:.' and a.isdigit()      # cifrele au toate aceeași lățime
            if i and x0 - g[i - 1][1] - 1 >= spatiu + (3 if ingust else 0):
                t += ' '
            t += c
        R.append((g[0][0], min(x[2] for x in g), g[-1][1], max(x[3] for x in g), t))
    return R


def _are_sens(t, x0, y0, x1, y1):
    n = sum(c.isalnum() or c == '\x01' for c in t)
    if n == 0:
        return False
    if y1 - y0 < 4:
        return False
    if len(t) == 1:
        return t != '\x01' and (x1 - x0 >= 2 or t == '1' and y1 - y0 >= 5)
    return n * 2 >= len(t.replace(' ', '')) and (n >= 2 or t[0] in '+-<>' or t[-1] in ':+-)') and t.strip('\x01/ ') != ''


def texte(k):
    """Toate textele de pe ecran. k: imaginea ca numere întregi, câte unul pentru fiecare culoare."""
    out = []
    val, cate = np.unique(k, return_counts=True)
    for cul in val[cate >= 8].tolist():
        M = k == cul
        for g in randuri(M):
            if len(g) == 1 and sum(b - a + 1 for _, a, b in g[0][4]) < 6:
                continue
            L = litere(g)
            h = max(x[3] for x in L) - min(x[2] for x in L) + 1
            for x0, y0, x1, y1, t in _din_grup(L, 4 if h < 14 else 5 if h < 20 else 6, k):
                if not _are_sens(t, x0, y0, x1, y1):
                    continue
                z = k[max(0, y0 - 1):y1 + 2, max(0, x0 - 2):x1 + 3]
                v, n = np.unique(z[z != cul], return_counts=True)
                fond = int(v[n.argmax()]) if len(v) else -1
                if len(v) and n.max() < 0.5 * n.sum() and len(t) < 3:
                    continue                      # pe un desen, nu pe un fond curat
                out.append(Text(x0, y0, x1, y1, _l_sau_I(t), cul, fond))
    out.sort(key=lambda t: (t.y0 + t.y1, t.x0))
    return out
