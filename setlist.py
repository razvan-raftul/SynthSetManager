"""Tabul Set list-uri (Kronos)."""
import wx
from comun import *
from comun import A, C, S
from pagini import alege_sunet
import kronos_edit as ke


class SetListuri(Pagina):
    def __init__(s, parinte, sec):
        super().__init__(parinte, sec)
        s.a = eticheta(s, s.b, 'Set list-uri:', lambda: Lista(s, [('Nr', 60), ('Nume', 300), ('Conține', 120)], multi=False), 1)
        s.comenzi(s.a, [('Redenumește set list-ul', 'F2', (0, wx.WXK_F2), s.nume_lista),
                        ('Mută set list-ul în sus', 'Alt+Sus', (A, wx.WXK_UP), lambda: s.pas_lista(-1)),
                        ('Mută set list-ul în jos', 'Alt+Jos', (A, wx.WXK_DOWN), lambda: s.pas_lista(1)),
                        ('Mută set list-ul la…', 'Ctrl+M', (C, ord('M')), s.lista_la)], ('Redenumește set list-ul', 'Mută set list-ul la…'))
        s.l = eticheta(s, s.b, 'Sloturi:', lambda: Lista(s, [('Slot', 60), ('Nume', 280), ('Sunet', 150), ('Volum', 90)]), 2)
        s.comenzi(s.l, [('Pune un sunet…', 'Enter', (0, wx.WXK_RETURN), s.pune),
                        ('Inserează un sunet…', 'Insert', (0, wx.WXK_INSERT), s.insereaza),
                        ('Redenumește', 'F2', (0, wx.WXK_F2), s.redenumeste),
                        ('Mută în sus', 'Alt+Sus', (A, wx.WXK_UP), lambda: s.pas(-1)),
                        ('Mută în jos', 'Alt+Jos', (A, wx.WXK_DOWN), lambda: s.pas(1)),
                        ('Mută la…', 'Ctrl+M', (C, ord('M')), s.muta_la),
                        ('Taie', 'Ctrl+X', (C, ord('X')), lambda: s.tine(True)),
                        ('Copiază', 'Ctrl+C', (C, ord('C')), lambda: s.tine(False)),
                        ('Lipește', 'Ctrl+V', (C, ord('V')), s.lipeste),
                        ('Volum…', '', None, s.volum),
                        ('Golește', 'Delete', (0, wx.WXK_DELETE), s.goleste_sel),
                        ('Scoate și strânge', 'Shift+Delete', (S, wx.WXK_DELETE), s.scoate),
                        ('Du-te la sunet', 'Ctrl+G', (C, ord('G')), s.du_te)],
                  ('Pune un sunet…', 'Redenumește', 'Mută la…', 'Volum…', 'Golește'))
        s.taste[s.l][(C, ord('A'))] = lambda: s.l.alege(range(s.l.GetItemCount()), s.l.GetFocusedItem())
        s.L = -1
        s.a.Bind(wx.EVT_LIST_ITEM_FOCUSED, s._alta)

    def _alta(s, e):
        if e.GetIndex() != s.L and s.ed and not s.veche:
            s.L = e.GetIndex()
            s.l.pune(s.ed.sloturi(s.L), 0)

    def goleste(s):
        super().goleste()
        s.L = -1
        s.a.DeleteAllItems()
        s.l.DeleteAllItems()

    def reincarca(s):
        if not s.ed.nr_liste:
            spune('Setul nu are set list-uri.')
            return
        s.L = max(0, min(s.L, s.ed.nr_liste - 1))
        s.a.pune(s.ed.liste(), s.L)
        s.l.pune(s.ed.sloturi(s.L))

    def schimbat(s, focus=None, sel=None):
        s.sec.schimbat(s)
        s.a.pune(s.ed.liste(), s.L)
        s.l.pune(s.ed.sloturi(s.L), focus, sel)

    # --- liste
    def nume_lista(s):
        t = cere_text(s, 'Numele set list-ului:', s.ed.lista_nume(s.L))
        if t is not None:
            s.ed.redenumeste_lista(s.L, t)
            s.schimbat()

    def _muta_lista(s, poz):
        if 0 <= poz < s.ed.nr_liste:
            s.L = s.ed.muta_lista(s.L, poz)
            s.schimbat()

    def pas_lista(s, d):
        s._muta_lista(s.L + d)

    def lista_la(s):
        n = cere_numar(s, 'Locul nou', s.L, 0, s.ed.nr_liste - 1)
        if n is not None:
            s._muta_lista(n)

    # --- sloturi
    def foc(s):
        return max(0, s.l.GetFocusedItem())

    def pline(s):
        L = [i for i in s.l.alese() if s.l.GetItemText(i, 1) != 'gol']
        if not L:
            raise ValueError('Slotul e gol.')
        return L

    def pune(s):
        i = s.foc()
        v = alege_sunet(s, s.ed, ('combi', 'prog'), 'Pune în slotul %d' % i)
        if v:
            s.ed.pune_in_slot(s.L, i, *v)
            s.schimbat(i)

    def insereaza(s):
        i = s.foc()
        v = alege_sunet(s, s.ed, ('combi', 'prog'), 'Inserează în slotul %d' % i)
        if v:
            s.ed.insereaza(s.L, i, [s.ed.rec_pentru(*v)])
            s.schimbat(i)

    def redenumeste(s):
        i = s.pline()[0]
        t = cere_text(s, 'Numele slotului:', s.ed.slot_nume(s.L, i))
        if t:
            s.ed.redenumeste_slot(s.L, i, t)
            s.schimbat(i)

    def _muta(s, L, poz):
        N = s.ed.muta_sloturi(s.L, L, poz)
        s.schimbat(N[0], N)

    def pas(s, d):
        L = s.l.alese()
        if L and L[0] + d >= 0 and L[-1] + d < ke.SLOTURI:
            s._muta(L, L[0] + d)

    def muta_la(s):
        L = s.l.alese()
        n = cere_numar(s, 'Slotul nou', L[0], 0, ke.SLOTURI - 1)
        if n is not None:
            s._muta(L, n)

    def tine(s, taie):
        L = s.pline()
        s.sec.clip = dict(fel='slot', taie=taie, lista=s.L, L=L, recs=[s.ed.slot_rec(s.L, i) for i in L], ed=s.ed, pas=len(s.ed._istoric))
        spune('%s %s' % ('Tăiat' if taie else 'Copiat', s.ed.slot_nume(s.L, L[0]) if len(L) == 1 else '%d sloturi' % len(L)))

    def lipeste(s):
        c = s.sec.clip
        if not c or c['ed'] is not s.ed or (c['fel'] == 'sunet' and c['tip'] not in ('prog', 'combi')):
            raise ValueError('Nu ai tăiat și nu ai copiat nimic.')
        i = s.foc()
        if c['fel'] == 'sunet':
            recs = [s.ed.rec_pentru(c['tip'], b, k) for b, k in c['L'] if not s.ed.e_gol(c['tip'], b, k)]
            s.ed.insereaza(s.L, i, recs)
        elif not c['taie']:
            recs = c['recs']
            s.ed.insereaza(s.L, i, recs)
        else:
            if any(s.ed.slot_rec(c['lista'], k) != r for k, r in zip(c['L'], c['recs'])):
                s.sec.clip = None
                raise ValueError('Sloturile tăiate s-au schimbat între timp. Taie-le din nou.')
            s.sec.clip = None
            if c['lista'] == s.L:
                s._muta(c['L'], i - sum(k < i for k in c['L']))
                return
            recs = c['recs']
            s.ed.muta_in_lista(c['lista'], c['L'], s.L, i)
        s.schimbat(i, list(range(i, i + len(recs))))

    def volum(s):
        L = s.pline()
        v = cere_numar(s, 'Volumul', s.ed.d[s.ed._slot(s.L, L[0]) + 28], 0, 127)
        if v is not None:
            s.ed.volum(s.L, L, v)
            s.schimbat()

    def goleste_sel(s):
        s.ed.goleste(s.L, s.pline())
        s.schimbat()
        spune('Golit')

    def scoate(s):
        L = s.l.alese()
        s.ed.scoate(s.L, L)
        s.schimbat(L[0])

    def du_te(s):
        t = s.ed.slot_tinta(s.L, s.pline()[0])
        if t:
            s.sec.du_te(*t)
