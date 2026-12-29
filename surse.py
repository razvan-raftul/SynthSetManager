"""Ce se poate cânta din fiecare fel de set, la fel pentru toate: tipurile, băncile cu ce e în ele, numele, pregătirea sunetului."""
import pa5_lib as p5


class Pa5:
    TIPURI = [('style', 'Ritmuri'), ('perf', 'Performance-uri'), ('sunet', 'Sunete'), ('pad', 'Paduri')]
    FOLDERE = {'style': ('STYLE', '.STG'), 'pad': ('PAD', '.PDC'), 'perf': ('KEYBOARDSET', '.KSC')}

    def __init__(s, ed):
        s.ed = ed

    def _sunete(s):
        import pa5_sunete as ps
        U = s.ed.sunete()
        for b in ps.BANCI:
            F = U.fis('SOUND/%s.PCG' % b)
            if F and F.intrari:
                yield b, sorted((e.loc[2], e.nume) for e in F.intrari)

    def grupe(s, tip):
        """[(numele băncii, [(numele, x)])]"""
        if tip == 'sunet':
            return [(b, [('%d, %s' % (k + 1, n), (b, k)) for k, n in L]) for b, L in s._sunete()]
        folder, ext = s.FOLDERE[tip]
        return [(s.ed.nume_folder(f) if tip == 'perf' else p5.nume_cale(f), [('%d, %s' % (i + 1, s.nume(tip, x)), x) for i, x in enumerate(s.ed.fisiere('%s/%s' % (folder, f), ext))])
                for f, _ in s.ed.banci_aduse(tip)]

    def nume(s, tip, x):
        if tip == 'sunet':
            return next(n for b, L in s._sunete() if b == x[0] for k, n in L if k == x[1])
        return p5.nume_cale(x.split('/')[-1])

    def sts(s, x):
        return s.ed.sts('style', x)

    def pregateste(s, tip, x, progres=lambda p: None):
        import pa5_canta as pc
        s.ed.sunete()
        return pc.pregateste(s.ed, x, tip, progres)


class Banci:
    """Pa4 și Kronos: bănci cu locuri, x = (banca, locul)."""

    def __init__(s, ed):
        s.ed = ed

    def grupe(s, tip):
        out = []
        for b, eticheta in s.ed.banci(tip):
            L = [(i, s.ed.nume(tip, b, i)) for i in range(s.ed.locuri(tip, b)) if not s.ed.e_gol(tip, b, i)]
            if L:
                out.append((eticheta.split(', ')[0] if 'Truse' not in eticheta else 'Truse de tobe', [('%s, %s' % (s.ed.poz(b, i), n), (b, i)) for i, n in L]))
        return out

    def nume(s, tip, x):
        return s.ed.nume(tip, *x)


class Pa4(Banci):
    TIPURI = [('style', 'Ritmuri'), ('perf', 'Performance-uri'), ('sunet', 'Sunete'), ('pad', 'Paduri')]

    def sts(s, x):
        return s.ed.sts(*x)

    def pregateste(s, tip, x, progres=lambda p: None):
        import pa4_canta as p4
        return p4.pregateste(s.ed, x, tip, progres)


class Kronos(Banci):
    TIPURI = [('combi', 'Combi-uri'), ('prog', 'Programe')]

    def pregateste(s, tip, x, progres=lambda p: None):
        import kronos_canta as kc
        return kc.pregateste(s.ed, x, tip, progres)


def sursa(ed):
    return {'kronos_edit': Kronos, 'kronos_live': Kronos, 'pa_edit': Pa4, 'pa5_edit': Pa5}[type(ed).__module__](ed)
