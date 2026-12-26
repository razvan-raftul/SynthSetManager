"""Tabul Foldere (Pa5): folderele cu performance-uri, butoanele de pe orgă care le deschid și mutarea dintr-un folder în altul."""
import wx
from comun import *
from comun import A, C
import pa5_lib as p5


def cate(n):
    return 'un performance' if n == 1 else '%d performance-uri' % n


class Foldere5(Pagina):
    def __init__(s, parinte, sec):
        super().__init__(parinte, sec)
        s.f = eticheta(s, s.b, 'Foldere:', lambda: Lista(s, [('Folder', 420)], multi=False), 1)
        s.f.Bind(wx.EVT_LIST_ITEM_FOCUSED, s._alt_folder)
        s.comenzi(s.f, [('Pune folderele pe butoane', 'Ctrl+B', (C, ord('B')), lambda: s.pe_butoane(True)),
                        ('Scoate folderele de pe butoane', 'Delete', (0, wx.WXK_DELETE), lambda: s.pe_butoane(False)),
                        ('Mută pe butonul dinainte', 'Alt+Sus', (A, wx.WXK_UP), lambda: s.pas(-1)),
                        ('Mută pe butonul următor', 'Alt+Jos', (A, wx.WXK_DOWN), lambda: s.pas(1)),
                        ('Redenumește…', 'F2', (0, wx.WXK_F2), s.redenumeste)], ('Pune folderele pe butoane', 'Scoate folderele de pe butoane'))
        s.l = eticheta(s, s.b, 'Performance-uri:', lambda: Lista(s, [('Performance', 420)]), 2)
        s.comenzi(s.l, [('Mută în alt folder…', 'Enter', (0, wx.WXK_RETURN), s.muta), ('Cântă cu el', 'Ctrl+L', (C, ord('L')), s.canta)])
        s.taste[s.f][(0, wx.WXK_RETURN)] = s.l.SetFocus
        s.taste[s.l][(0, wx.WXK_ESCAPE)] = s.f.SetFocus
        s.F, s.gata = [], False

    def goleste(s):
        super().goleste()
        s.F, s.gata = [], False
        s.f.DeleteAllItems()
        s.l.DeleteAllItems()

    def reincarca(s):
        s.umple()
        if not s.F:
            spune('Setul nu are performance-uri.')

    def umple(s, focus=None):
        s.gata = False
        s.F = s.ed.foldere()
        s.f.pune([('%s, %s, %s' % (b or 'fără buton', n, cate(len(P))),) for b, n, P in s.F], focus)
        s.gata = True
        s.arata_perf(0 if focus is not None else None)

    def _alt_folder(s, e):
        e.Skip()
        if s.gata and s.ed and not s.veche:
            s.arata_perf(0, e.GetIndex())

    def arata_perf(s, focus=None, i=None):
        i = s.f.GetFocusedItem() if i is None else i
        s.P = s.F[i][2] if 0 <= i < len(s.F) else []
        s.l.pune([(p5.nume_cale(x.split('/')[2]),) for x in s.P], focus)

    def _foc(s):
        i = s.f.GetFocusedItem()
        if not 0 <= i < len(s.F):
            raise ValueError('Alege întâi un folder.')
        return i

    def _gata(s, focus):
        s.sec.schimbat(s)
        s.umple(focus)

    def pe_butoane(s, da):
        if not da and not s.ed.pe_butoane:
            raise ValueError('Folderele nu sunt pe butoane.')
        i = max(0, s.f.GetFocusedItem())
        s.ed.pune_pe_butoane(da)
        s._gata(min(i, len(s.F) - 1))
        spune('Folderele sunt pe butoane' if da else 'Folderele au iar numele lor')

    def pas(s, d):
        i = s._foc()
        if 0 <= i + d < len(s.F):
            s.ed.muta_folder(i, i + d)
            s._gata(i + d)

    def redenumeste(s):
        i = s._foc()
        t = cere_text(s, 'Numele folderului', s.F[i][1])
        if t and t != s.F[i][1]:
            s.ed.redenumeste_folder(i, t)
            s._gata(next(k for k, x in enumerate(s.ed.foldere()) if x[1].lower() == p5.nume_cale(' '.join(t.split()).rstrip('.')).lower()))

    def canta(s):
        import asculta as asc
        i = s.l.GetFocusedItem()
        if 0 <= i < len(s.P):
            asc.asculta_din_set(s, s.ed, s.P, i, 'perf')
            s.l.SetFocus()

    def muta(s):
        i = s._foc()
        P = [s.P[k] for k in s.l.alese()]
        if not P:
            raise ValueError('Alege întâi un performance.')
        O = [(n, k) for k, (_, n, _) in enumerate(s.F) if k != i] + [('Folder nou…', -1)]
        k = Alege(s, 'Mut %s în folderul' % cate(len(P)), lambda t: [x for x in O if t.lower() in x[0].lower() or x[1] == -1]).cere()
        if k is None:
            return
        if k == -1:
            t = cere_text(s, 'Numele folderului nou')
            if not t:
                return
            s.ed.muta_performance(P, nume=t)
        else:
            t = s.F[k][1]
            s.ed.muta_performance(P, k)
        s._gata(min(i, len(s.ed.foldere()) - 1))
        s.l.SetFocus()
        spune('Mutat în %s' % t)
