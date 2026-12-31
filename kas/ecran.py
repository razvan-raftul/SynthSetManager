"""Din textele de pe ecran face lucruri de citit cu NVDA: rânduri, file, bife, butoane, fiecare cu locul unde se atinge."""
import json, os, re
import numpy as np
from .citire import AICI, Text, bucati, texte

W, H = 800, 600
_B = None


def _butoane():
    global _B
    if _B is None:
        _B = {}
        for t, z in json.load(open(os.path.join(AICI, 'butoane.json'), encoding='utf-8')).items():
            z = np.array(z, float)
            z -= z.mean()
            _B[t] = z / np.sqrt((z * z).sum())
    return _B


class Lucru:
    """Un lucru de pe ecran. fel: text, camp, bifa, buton, fila."""

    def __init__(s, nume, x0, y0, x1, y1, fel='text', stare='', ales=False, stins=False):
        s.nume, s.x0, s.y0, s.x1, s.y1, s.fel, s.stare, s.ales, s.stins = nume, x0, y0, x1, y1, fel, stare, ales, stins
        s.ax, s.ay = (x0 + x1) // 2, (y0 + y1) // 2

    def spus(s):
        t = s.nume
        if s.fel == 'bifa':
            t += ', ' + s.stare
        elif s.fel == 'fila':
            t += ', fila deschisă' if s.ales else ', filă'
        elif s.fel == 'buton' and s.stare:
            t += ' ' + s.stare
        if s.ales and s.fel != 'fila':
            t += ', ales'
        if s.stins:
            t += ', indisponibil'
        return t.strip(', ')

    def __repr__(s):
        return s.spus()


def rgb(c):
    return c >> 16, c >> 8 & 255, c & 255


def lum(c):
    r, g, b = rgb(c)
    return .3 * r + .59 * g + .11 * b


def _ales(t):
    """Scris alb pe negru (paginile obișnuite) sau pe portocaliu (Set List, Quick Layer)."""
    if t.fond < 0 or t.y0 <= 22:
        return False
    r, g, b = rgb(t.fond)
    return lum(t.fond) < 25 and lum(t.cul) > 90 or r > 210 and 130 < g < 200 and b < 90 and lum(t.cul) < 90


def _leaga(T):
    """Cuvintele aceluiași rând, rupte la spațiile mari dintre ele."""
    T = sorted(T, key=lambda t: t.x0)
    out = []
    for t in T:
        for u in reversed(out):
            h = max(u.y1 - u.y0, t.y1 - t.y0) + 1
            if u.cul == t.cul and u.fond == t.fond and abs(u.y1 - t.y1) <= h // 3 and 0 < t.x0 - u.x1 <= (h if h >= 12 else 8) and not u.t.endswith(':'):
                u.t += ' ' + t.t
                u.x1, u.y0, u.y1 = t.x1, min(u.y0, t.y0), max(u.y1, t.y1)
                break
        else:
            out.append(t)
    return out


def rosu(c):
    r, g, b = rgb(c)
    return r > 110 and g < 60 and b < 70


def _semne(k):
    """Bifele, cerculețele și butoanele desenate."""
    bife, but = [], []
    val, cate = np.unique(k, return_counts=True)
    L = (.3 * (k >> 16) + .59 * (k >> 8 & 255) + .11 * (k & 255))
    for cul in val[cate >= 70].tolist():
        if cul in (0xffffff, 0):
            continue
        for x0, y0, x1, y1, R in bucati(k == cul):
            w, h = x1 - x0 + 1, y1 - y0 + 1
            if w == 11 and h == 11 and lum(cul) > 200:
                n = sum(b - a + 1 for _, a, b in R)
                if n == 121 or n == 72:
                    bife.append(Lucru('', x0, y0, x1, y1, 'bifa', 'bifat' if n == 72 else 'nebifat'))
            elif 10 <= w <= 12 and 10 <= h <= 12 and lum(cul) > 200:
                n = sum(b - a + 1 for _, a, b in R)
                if (60 if not rosu(int(k[(y0 + y1) // 2, (x0 + x1) // 2])) else 25) <= n <= 117 and L[y0, x0] < lum(cul) + 20 and R[0][2] - R[0][1] + 1 <= 8 and R[-1][2] - R[-1][1] + 1 <= 8:
                    m = int(k[(y0 + y1) // 2, (x0 + x1) // 2])
                    if x0 > 2 and x1 < W - 3 and (m == cul or rosu(m)):
                        bife.append(Lucru('', x0, y0, x1, y1, 'bifa', 'ales' if rosu(m) else 'neales'))
            elif 13 <= w <= 19 and w == h and lum(cul) > 90 and 3.2 * w <= sum(b - a + 1 for _, a, b in R) <= 4.6 * w and len(R) >= 2 * h - 4:
                z = k[y0 + 2:y1 - 1, x0 + 2:x1 - 1]           # pătrat gol pe fond închis (Quick Layer): roșu înăuntru = bifat
                n = sum(rosu(int(c)) or int(c) >> 16 > 200 and (int(c) >> 8 & 255) < 70 for c in z.ravel())
                if n or len(np.unique(z)) <= 2:
                    bife.append(Lucru('', x0, y0, x1, y1, 'bifa', 'bifat' if n > 12 else 'nebifat'))
            elif 27 <= w <= 30 and 11 <= h <= 13 and x0 < W - 30:
                z = L[y0:y0 + 12, x0:x0 + 28]
                cel = (0, None)
                for t, m in _butoane().items():
                    for dy in (0, 1, 2):
                        for dx in (2, 3, 4):
                            q = z[dy:dy + 10, dx:dx + 22]
                            if q.shape != (10, 22):
                                continue
                            q = q - q.mean()
                            s = np.sqrt((q * q).sum())
                            if s > 50:
                                cel = max(cel, (float((q * m).sum() / s), t), key=lambda v: v[0])
                if cel[0] > .85:
                    t = cel[1]
                    r, g, b = rgb(cul)
                    st = ''
                    if len(t) == 1:
                        st = 'aprins' if rosu(cul) else 'stins'
                    elif t in ('Solo', 'Rec'):
                        st = 'stins' if max(r, g, b) - min(r, g, b) < 25 else 'aprins'
                    but.append(Lucru(t, x0, y0, x1, y1, 'buton', st))
    return bife, but


def _aproape_y(a, b):
    c = (b.y0 + b.y1) / 2
    return a.y0 - 1 <= c <= a.y1 + 1 or b.y0 - 1 <= (a.y0 + a.y1) / 2 <= b.y1 + 1


def _uneste(L, sep=' '):
    t = sep.join(x.nume for x in L).replace(' /', '/').replace('/ ', '/').replace('- ', '-')
    r = Lucru(t, min(x.x0 for x in L), min(x.y0 for x in L), max(x.x1 for x in L), max(x.y1 for x in L), L[0].fel, '', any(x.ales for x in L), all(x.stins for x in L))
    r.fond, r.cul = L[0].fond, L[0].cul
    return r


def _file(L, setlist=False):
    """Filele de jos (două rânduri) și cele din stânga. Fila deschisă are fondul cel mai deschis."""
    rest, file = [], []
    for ya, yb in (((500, 548),) if not setlist else ()) + ((556, 599),):
        B = [t for t in L if t.y0 >= ya and t.y1 <= yb]
        if len(B) < 2:
            continue
        for t in B:
            L.remove(t)
        B.sort(key=lambda t: (t.y0 + t.y1, t.x0))
        G = []
        for t in B:
            for g in G:
                u = g[-1]
                if 0 < t.y0 - u.y0 <= 19 and min(t.x1, u.x1) - max(t.x0, u.x0) >= 0 and t.fond == u.fond:
                    g.append(t)
                    break
            else:
                G.append([t])
        G = [_uneste(g) for g in G]
        G.sort(key=lambda t: t.x0)
        file.append(G)
    S = [] if setlist else [t for t in L if t.x1 < 90 and t.y0 > 30 and re.match(r'^[A-Z/ 0-9.\-]+[12]?(/2)?$', t.nume.replace('EXi', 'EX')) and len(t.nume) > 1 and t.fond != 0xffffff]
    if len(S) >= 3 and all(t.y1 - t.y0 <= 11 for t in S):
        c = [(t.x0 + t.x1) / 2 for t in S]
        if max(c) - min(c) <= 14:
            for t in S:
                L.remove(t)
            file.append(S)
    for G in file:
        f = [lum(t.fond) for t in G]
        cel = max(f)
        if f.count(cel) != 1:                   # fila deschisă e singura altfel decât celelalte, ori are scrisul cel mai aprins
            u = [v for v in f if f.count(v) == 1]
            if len(u) == 1 and len(G) >= 3:
                cel = u[0]
            else:
                f = [lum(t.cul) for t in G]
                cel = max(f)
        for t, v in zip(G, f):
            t.fel, t.ales, t.stins = 'fila', v == cel and f.count(cel) == 1, False
        # nicio filă deosebită: poate sunt butoane, nu file
        if len(G) > 1 and f.count(cel) != 1:
            for t in G:
                t.fel = 'buton'
                t.stare = ''
    return file


def _sloturi(L):
    """În Set List, tot ce scrie pe butonul unui slot devine un singur lucru: Slot 0, numele, apoi restul."""
    for d in [t for t in L if t.nume.isdigit() and len(t.nume) <= 3 and 95 < t.y0 < 520]:
        G, u = [], d
        while True:
            V = [t for t in L if t not in G and abs(t.x0 - d.x0) <= 8 and 4 < t.y0 - u.y0 <= 60 and (not G or t.fond == G[0].fond)]
            if not V:
                break
            u = min(V, key=lambda t: t.y0)
            if u.nume.isdigit():
                break
            G.append(u)
        if len(G) < 2:
            continue
        for t in G:
            L.remove(t)
        d.nume = 'Slot %s, %s' % (d.nume, ', '.join([G[-1].nume] + [t.nume for t in G[:-1]]))
        d.fel, d.y1, d.x1 = 'slot', G[-1].y1, max(t.x1 for t in G)
        d.ax, d.ay = (d.x0 + d.x1) // 2, (d.y0 + d.y1) // 2
    return L


class Ecran:
    """titlu, pagina, randuri (liste de Lucru, de sus în jos), file."""

    def __init__(s, img, paleta, zona=None):
        p = paleta.astype(np.int64)
        k = ((p[:, 0] << 16) | (p[:, 1] << 8) | p[:, 2])[img]
        s.k = k
        T = _leaga(texte(k))
        bife, but = _semne(k)
        if zona:
            x0, y0, x1, y1 = zona
            inz = lambda t: x0 <= (t.x0 + t.x1) / 2 <= x1 and y0 <= (t.y0 + t.y1) / 2 <= y1
            T, bife, but = [t for t in T if inz(t)], [t for t in bife if inz(t)], [t for t in but if inz(t)]
        L = []
        for t in T:
            if any(b.x0 <= (t.x0 + t.x1) / 2 <= b.x1 and b.y0 <= (t.y0 + t.y1) / 2 <= b.y1 for b in but):
                continue
            r, g, b = rgb(t.cul)
            u = Lucru(t.t, t.x0, t.y0, t.x1, t.y1, ales=_ales(t),
                      stins=max(r, g, b) - min(r, g, b) < 12 and 150 <= r <= 225 and lum(t.fond) > 200)
            u.fond, u.cul = t.fond, t.cul
            L.append(u)
        s.titlu = s.pagina = ''
        if not zona:
            sus = sorted([t for t in L if t.y1 <= 27 and t.y0 <= 14], key=lambda t: t.x0)
            for t in sus:
                L.remove(t)
            st = [t.nume for t in sus if t.x0 < 400]
            dr = [t.nume for t in sus if t.x0 >= 400]
            s.titlu, s.pagina = ' '.join(st), ' '.join(dr)
            if not s.titlu:
                s.titlu, s.pagina = s.pagina, ''
        s.file = [] if zona else _file(L, s.titlu.startswith('Set List P0'))
        # fundal negru peste tot (Set List): alb pe negru nu înseamnă ales
        if sum(t.ales for t in L) > max(6, len(L) // 3) or s.titlu.startswith(('Set List', 'Quick ')):
            for t in L:
                t.ales = t.ales and lum(t.fond) > 100
        # bifele își iau numele de la textul din dreapta lor
        for b in sorted(bife, key=lambda b: b.x0):
            V = [t for t in L if t.fel == 'text' and _aproape_y(b, t) and 0 <= t.x0 - b.x1 <= 16]
            if V:
                t = min(V, key=lambda t: t.x0)
                L.remove(t)
                b.nume, b.stins = t.nume, t.stins
                b.x1 = t.x1
            else:
                b.nume = 'Bifă'
            b.fond = 0
            L.append(b)
        for b in but:
            b.fond = 0
        L += but
        if s.titlu.startswith('Set List P0') and not zona:
            L = _sloturi(L)
        # etichetă: valoare
        L.sort(key=lambda t: t.x0)
        for e in [t for t in L if t.fel == 'text' and t.nume.endswith(':') and len(t.nume) > 2]:
            if e not in L:
                continue
            V = [t for t in L if t is not e and _aproape_y(e, t) and 0 < t.x0 - e.x1 < 110]
            if V:
                v = min(V, key=lambda t: t.x0)
                if v.fel == 'text' and not v.nume.endswith(':'):
                    v.nume, v.fel, v.x0e = e.nume + ' ' + v.nume, 'camp', e.x0
                    v.ex = (e.x0, e.y0)
                    L.remove(e)
        s.randuri = s._randuri(L)
        for G in reversed(s.file):
            s.randuri.append(G)

    @staticmethod
    def _randuri(L):
        L = sorted(L, key=lambda t: (t.ay, t.x0))
        R = []
        for t in L:
            if R and abs(t.ay - R[-1][0].ay) <= 8:
                R[-1].append(t)
            else:
                R.append([t])
        for r in R:
            r.sort(key=lambda t: getattr(t, 'ex', (t.x0,))[0])
        # valorile de pe slidere stau la înălțimi diferite: le pun pe un singur rând
        num = lambda r: all(re.match(r'^[+-]?\d+(\.\d+)?$', t.nume) for t in r)
        i = 0
        while i + 1 < len(R):
            a, b = R[i], R[i + 1]
            if num(a) and num(b) and len(a) + len(b) >= 5 and max(t.ay for t in b) - min(t.ay for t in a) <= 60 and all(t.x1 < u.x0 or u.x1 < t.x0 for t in a for u in b):
                R[i:i + 2] = [sorted(a + b, key=lambda t: t.x0)]
            else:
                i += 1
        return R

    def coloana(s, r, t):
        """Numărul coloanei în paginile cu mixer: dintr-un rând de mai sus cu 1 2 3 4…"""
        for q in reversed(s.randuri[:r]):
            n = [x for x in q if x.nume.isdigit() and len(x.nume) <= 2]
            if len(n) >= 6 and sum(int(b.nume) == int(a.nume) + 1 for a, b in zip(n, n[1:])) >= len(n) - 2:
                c = min(n, key=lambda x: abs((x.x0 + x.x1) - (t.x0 + t.x1)))
                if abs((c.x0 + c.x1) - (t.x0 + t.x1)) < 50:
                    return int(c.nume)
        return None

    def toate(s):
        return [t for r in s.randuri for t in r]

    def linii(s):
        return ['. '.join(t.spus() for t in r) for r in s.randuri]


def fereastra(vechi, nou):
    """Dreptunghiul schimbat, dacă pare o fereastră mică deschisă peste pagină; altfel None."""
    D = vechi != nou
    n = int(D.sum())
    if n < 6000 or (vechi[:24] != nou[:24]).sum() > 400 and (vechi[4:20, :300] != nou[4:20, :300]).any():
        return None
    ys, xs = np.nonzero(D.sum(1) > 25)[0], np.nonzero(D.sum(0) > 25)[0]
    if not len(ys) or not len(xs):
        return None
    z = int(xs[0]), int(ys[0]), int(xs[-1]), int(ys[-1])
    w, h = z[2] - z[0] + 1, z[3] - z[1] + 1
    if w > 760 and h > 500 or w < 90 or h < 40 or n < .3 * w * h:
        return None
    return z
