"""Tabul STS-uri (Pa4 și Pa5): alegi ritmul, apoi STS-ul, apoi performance-ul care intră în el."""
import wx
from comun import *
from comun import C
import pa5_lib as p5
from pagini import alege_sunet


def alege_performance(parinte, ed, titlu):
    """Pa5: calea performance-ului ales, din set."""
    L = ed.performance_uri()
    if not L:
        raise ValueError('Setul nu are performance-uri. Adu-le întâi din alt set.')
    return Alege(parinte, titlu, lambda t: [x for x in L if t.lower() in x[0].lower()]).cere()


class Sts(Pagina):
    def __init__(s, parinte, sec):
        super().__init__(parinte, sec)
        s.p5 = sec.fel == 'pa5'
        s.c = eticheta(s, s.b, 'Folderul:' if s.p5 else 'Banca:', lambda: wx.Choice(s))
        s.c.Bind(wx.EVT_CHOICE, lambda e: s.sigur(lambda: s.umple(0)))
        s.r = eticheta(s, s.b, 'Ritmuri:', lambda: Lista(s, [('Ritm', 420)], multi=False), 2)
        s.r.Bind(wx.EVT_LIST_ITEM_FOCUSED, s._alt_ritm)
        s.l = eticheta(s, s.b, 'STS-uri:', lambda: Lista(s, [('STS', 420)], multi=False), 1)
        s.comenzi(s.l, [('Pune un performance…', 'Enter', (0, wx.WXK_RETURN), s.pune),
                        ('Copiază', 'Ctrl+C', (C, ord('C')), s.copiaza),
                        ('Lipește', 'Ctrl+V', (C, ord('V')), s.lipeste)], ('Pune un performance…',))
        s.taste[s.r] = {(0, wx.WXK_RETURN): s.l.SetFocus}
        s.taste[s.l][(0, wx.WXK_ESCAPE)] = s.r.SetFocus
        s.B, s.R, s.gata = [], [], False

    def goleste(s):
        super().goleste()
        s.B, s.R, s.gata = [], [], False
        s.c.Clear()
        s.r.DeleteAllItems()
        s.l.DeleteAllItems()

    def reincarca(s):
        v = s.B[s.c.GetSelection()] if s.B and s.c.GetSelection() >= 0 else None
        if s.p5:
            L = [(f, '%s, %d' % (p5.nume_cale(f), n)) for f, n in s.ed.banci_aduse('style')]
        else:
            L = [x for x in s.ed.banci('style') if ' 0 ocupate' not in x[1]]
        s.B = [x[0] for x in L]
        s.c.Set([x[1] for x in L])
        if not L:
            s.r.DeleteAllItems()
            s.l.DeleteAllItems()
            spune('Setul nu are ritmuri.')
            return
        s.c.SetSelection(s.B.index(v) if v in s.B else 0)
        s.umple(None if v in s.B else 0)

    def umple(s, focus=None):
        b = s.B[s.c.GetSelection()]
        if s.p5:
            s.R = s.ed.fisiere('STYLE/' + b, '.STG')
            L = ['%d, %s' % (i + 1, p5.nume_cale(x.split('/')[-1])) for i, x in enumerate(s.R)]
        else:
            s.R = [i for i, r in enumerate(s.ed.randuri('style', b)) if r[1] != 'gol']
            L = ['%d, %s' % (i + 1, s.ed.nume('style', b, i)) for i in s.R]
        s.gata = False
        s.r.pune([(x,) for x in L], focus)
        s.gata = True
        s.arata_sts(0 if focus == 0 else None)

    def _alt_ritm(s, e):
        e.Skip()
        if s.gata and s.ed and not s.veche:
            s.arata_sts(0, e.GetIndex())

    def ritm(s, i=None):
        i = s.r.GetFocusedItem() if i is None else i
        if not 0 <= i < len(s.R):
            raise ValueError('Alege întâi un ritm.')
        return ('style', s.R[i]) if s.p5 else (s.B[s.c.GetSelection()], s.R[i])

    def arata_sts(s, focus=None, i=None):
        try:
            N = s.ed.sts(*s.ritm(i))
        except ValueError as e:
            N = [str(e)]
        s.l.pune([('%d, %s' % (k + 1, n) if len(N) == 4 else n,) for k, n in enumerate(N)], focus)

    def _n(s):
        n = s.l.GetFocusedItem()
        s.ed.sts(*s.ritm())             # spune ea ce e în neregulă
        if not 0 <= n < 4:
            raise ValueError('Alege întâi un STS.')
        return n

    def _pune(s, n, x):
        r = s.ritm()
        if s.p5:
            P = s.ed.piese_din(r[1])
            L = [r]
            if P:
                v = intreaba(s, 'Pun STS-ul și în %s din SongBook, făcut%s din ritmul acesta?' % ('piesa' if len(P) == 1 else 'cele %d piese' % len(P), 'ă' if len(P) == 1 else 'e'), 'Da', 'Doar în ritm', renunta=True)
                if v is None:
                    return
                if v:
                    L += [('piesa', p) for p in P]
            s.ed.pune_sts(None, L, n, x)
        else:
            s.ed.pune_sts(*r, n, x)
        s.sec.schimbat(s)
        s.arata_sts(n)
        spune('STS %d, %s' % (n + 1, s.ed.sts(*r)[n]))

    def pune(s):
        n = s._n()
        t = 'Performance pentru STS %d' % (n + 1)
        if s.p5:
            v = alege_performance(s, s.ed, t)
            x = s.ed.bucata_sts('perf', v) if v else None
        else:
            v = alege_sunet(s, s.ed, ('perf',), t)
            x = s.ed.bucata_sts(*v) if v else None
        if x:
            s._pune(n, x)

    def copiaza(s):
        n, r = s._n(), s.ritm()
        s.sec.clip = dict(fel='sts', ed=s.ed, x=s.ed.bucata_sts(*r, n) if s.p5 else s.ed.bucata_sts('style', *r, n))
        spune('STS %d, %s, copiat' % (n + 1, s.ed.sts(*r)[n]))

    def lipeste(s):
        c = s.sec.clip
        if not c or c.get('fel') != 'sts' or c['ed'] is not s.ed:
            raise ValueError('Nu ai copiat niciun STS.')
        s._pune(s._n(), c['x'])


class StsPiesa(Fereastra):
    """STS-urile unei piese din Set List (Pa5)."""

    def __init__(s, parinte, ed, nume):
        super().__init__(parinte, 'STS-uri, %s' % nume, (460, 300))
        s.ed, s.nume, s.schimbat = ed, nume, False
        s.l = eticheta(s, s.b, 'STS-uri:', lambda: Lista(s, [('STS', 380)], multi=False), 1)
        s.butoane(('Pune un performance…', s.pune), ('Închide', None))
        s.Bind(wx.EVT_CHAR_HOOK, lambda e: s.pune() if e.GetKeyCode() in (wx.WXK_RETURN, wx.WXK_NUMPAD_ENTER) and wx.Window.FindFocus() is s.l else e.Skip())
        s.arata_sts(0)
        s.l.SetFocus()

    def arata_sts(s, focus):
        s.l.pune([('%d, %s' % (k + 1, n),) for k, n in enumerate(s.ed.sts('piesa', s.nume))], focus)

    def pune(s):
        try:
            n = max(0, s.l.GetFocusedItem())
            v = alege_performance(s, s.ed, 'Performance pentru STS %d' % (n + 1))
            if v:
                s.ed.pune_sts('piesa', [s.nume], n, s.ed.bucata_sts('perf', v))
                s.schimbat = True
                s.arata_sts(n)
                spune('STS %d, %s' % (n + 1, s.ed.sts('piesa', s.nume)[n]))
        except Exception as e:
            eroare(s, e)
        s.l.SetFocus()
