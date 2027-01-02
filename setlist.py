"""Tabul Set list-uri (Kronos)."""
import time
import wx
from comun import *
from comun import A, C, S
from pagini import alege_sunet
import kronos_edit as ke


class SetListuri(Pagina):
    def __init__(s, parinte, sec):
        super().__init__(parinte, sec)
        s.a = eticheta(s, s.b, 'Set list-uri:', lambda: ListaSimpla(s, multi=False), 1)
        s.comenzi(s.a, [('Redenumește set list-ul', 'F2', (0, wx.WXK_F2), s.nume_lista),
                        ('Mută set list-ul în sus', 'Alt+Sus', (A, wx.WXK_UP), lambda: s.pas_lista(-1)),
                        ('Mută set list-ul în jos', 'Alt+Jos', (A, wx.WXK_DOWN), lambda: s.pas_lista(1)),
                        ('Mută set list-ul la…', 'Ctrl+M', (C, ord('M')), s.lista_la),
                        ('Copiază set list-ul', 'Ctrl+C', (C, ord('C')), s.copiaza_lista),
                        ('Lipește set list-ul', 'Ctrl+V', (C, ord('V')), s.lipeste_lista)], ('-',))
        s.l = eticheta(s, s.b, 'Sloturi:', lambda: ListaSimpla(s), 2)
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
                        ('Timbrele combi-ului sau oscilatoarele programului din slot', 'Ctrl+T', (C, ord('T')), s.timbre),
                        ('Ascultă și cântă', 'Ctrl+L', (C, ord('L')), s.canta),
                        ('Pune la Favorite…', 'Ctrl+D', (C, ord('D')), s.favorit),
                        ('Du-te la sunet', 'Ctrl+G', (C, ord('G')), s.du_te),
                        ('Spune din ce bancă e (de două ori: combi sau program)', 'F3', (0, wx.WXK_F3), s.f3),
                        ('Spune volumul (de două ori: îl schimbi)', 'F4', (0, wx.WXK_F4), s.f4),
                        ('Ia numele din bancă', 'Ctrl+B', (C, ord('B')), s.nume_din_banca)],
                  ('Pune un sunet…',))
        s.R, s._f3, s._f3t = [], None, 0
        # Enter pe set list duce la sloturi, Escape din sloturi te întoarce
        s.taste[s.a][(0, wx.WXK_RETURN)] = s.l.SetFocus
        s.taste[s.l][(0, wx.WXK_ESCAPE)] = s.a.SetFocus
        s.taste[s.l][(C, ord('A'))] = lambda: s.l.alege(range(s.l.GetItemCount()), s.l.GetFocusedItem())
        s.L = -1
        s.a.Bind(wx.EVT_LIST_ITEM_FOCUSED, s._alta)
        s.l.Bind(wx.EVT_LIST_ITEM_FOCUSED, lambda e: (e.Skip(), s.spre_kronos(e.GetIndex())))

    def spre_kronos(s, i=None):
        """Cu Kronos-ul legat, fiecare săgeată îl trece pe același set list și slot, în modul Set List."""
        if s.ed and s.L >= 0:
            i = s.foc() if i is None else i
            s.sec.cadru.la_kronos('lista', s.L, i, s.sunet_ales(i))

    def sunet_ales(s, i=None):
        if not s.ed or s.L < 0:
            return None
        i = s.foc() if i is None else i
        return s.ed.slot_tinta(s.L, i) if not s.ed.slot_gol(s.L, i) else None

    def _alta(s, e):
        if e.GetIndex() != s.L and s.ed and not s.veche:
            s.L = e.GetIndex()
            s.pune_sloturi(0)
            s.spre_kronos(0)        # slotul 0 era deja ales: lista nu mai anunță singură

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
        s.pune_liste()
        s.pune_sloturi()

    def pune_liste(s):
        s.a.pune([('%d, %s%s' % (int(n), nume, ', goală' if cate == 'goală' else ''),) for n, nume, cate in s.ed.liste()], s.L)

    def du_te_slot(s, L, i):
        """Din căutare: aplicația și Kronos-ul trec pe set list-ul și slotul găsit."""
        s.arata()
        s.L = L                 # întâi L: lista nu mai trimite și slotul 0 spre Kronos
        s.a.alege([L], L)
        s.pune_sloturi(i)
        s.l.SetFocus()
        s.spre_kronos(i)

    def urmeaza(s, L, i):
        """Cursorul merge pe slotul ales pe orgă. True dacă s-a mișcat."""
        s.arata()
        mutat = L != s.L or s.foc() != i
        if L != s.L:
            s.L = L
            s.a.alege([L], L)
            s.pune_sloturi(i)
        elif mutat:
            s.l.alege([i], i)
        return mutat

    def pune_sloturi(s, focus=None, sel=None):
        s.R = s.ed.sloturi(s.L)
        s.l.pune([('%d, %s' % (int(r[0]), r[1]),) for r in s.R], focus, sel)

    def schimbat(s, focus=None, sel=None):
        s.sec.schimbat(s)
        s.pune_liste()
        s.pune_sloturi(focus, sel)

    # --- liste
    def nume_lista(s):
        t = cere_text(s, 'Numele set list-ului:', s.ed.lista_nume(s.L))
        if t is not None:
            s.ed.redenumeste_lista(s.L, t)
            s.schimbat()

    def copiaza_lista(s):
        s.sec.clip = dict(fel='lista', L=s.L, bloc=s.ed.lista_bloc(s.L), ed=s.ed)
        spune('%s copiat' % (s.ed.lista_nume(s.L) or 'set list-ul %d' % s.L))

    def lipeste_lista(s):
        c = s.sec.clip
        if not c or c.get('fel') != 'lista' or c['ed'] is not s.ed:
            raise ValueError('Nu ai copiat niciun set list.')
        if c['L'] == s.L:
            raise ValueError('Ești chiar pe set list-ul copiat.')
        nume = s.ed.lista_nume(c['L']) or '%d' % c['L']
        gol = all(s.ed.slot_gol(s.L, i) for i in range(ke.SLOTURI))
        if gol:
            s.ed.pune_lista(s.L, c['bloc'])
            spune('%s lipit pe %d' % (nume, s.L))
        else:
            r = intreaba(s, 'Pe set list-ul %d, %s, sunt deja sunete. Ce fac cu %s?\n\nÎnlocuiește: ce era pe %d se pierde.\nSchimbă între ele: %s ajunge pe %d, iar ce era aici ajunge pe %d.'
                         % (s.L, s.ed.lista_nume(s.L) or 'fără nume', nume, s.L, nume, s.L, c['L']), 'Înlocuiește', 'Schimbă între ele', renunta=True)
            if r is None:
                return
            s.ed.pune_lista(s.L, c['bloc'], None if r else c['L'])
            spune('%s lipit pe %d' % (nume, s.L) if r else 'Schimbate între ele')
            c['bloc'] = s.ed.lista_bloc(s.L)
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
        L = [i for i in s.l.alese() if i < len(s.R) and s.R[i][1] != 'gol']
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
        tt = s.ed.slot_tinta(s.L, i)
        vol = s.ed.d[s.ed._slot(s.L, i) + 28]
        d = Fereastra(s, 'Slotul %d' % i, (460, 300))
        a = eticheta(d, d.b, 'Numele slotului din set list:', lambda: wx.TextCtrl(d, value=s.ed.slot_nume(s.L, i)))
        b = eticheta(d, d.b, 'Numele din bancă, %s %s:' % (ke.NUME_TIP[tt[0]], s.ed.poz(*tt[1:])) if tt else 'Numele din bancă:',
                     lambda: wx.TextCtrl(d, value=s.ed.nume(*tt) if tt else ''))
        b.Enable(bool(tt))
        v = eticheta(d, d.b, 'Volumul, de la 0 la 127:', lambda: wx.SpinCtrl(d, min=0, max=127, initial=vol))
        h = wx.StdDialogButtonSizer()
        ok = wx.Button(d, wx.ID_OK, 'Gata'); ok.SetDefault(); h.AddButton(ok)
        h.AddButton(wx.Button(d, wx.ID_CANCEL, 'Renunță')); h.Realize()
        d.b.Add(h, 0, wx.ALL | wx.ALIGN_RIGHT, 6)
        d.Layout(); d.CentreOnParent()
        a.SetFocus(); a.SelectAll()
        if d.ShowModal() != wx.ID_OK:
            d.Destroy()
            return
        n1, n2, nv = a.GetValue().strip(), b.GetValue().strip(), v.GetValue()
        d.Destroy()
        if n1 and n1 != s.ed.slot_nume(s.L, i):
            s.ed.redenumeste_slot(s.L, i, n1)
        if tt and n2 and n2 != s.ed.nume(*tt):
            s.ed.redenumeste(tt[0], tt[1], tt[2], n2, si_sloturi=False)
        if nv != vol:
            s.ed.volum(s.L, [i], nv)
        s.schimbat(i)

    def favorit(s):
        s.sec.cadru.favorit_nou(s, ('lista', s.L, s.pline()[0]))

    def timbre(s):
        v = s.sunet_ales()
        if not v or s.ed.e_gol(*v):
            raise ValueError('Slotul e gol.')
        from oscilatoare import Oscilatoare
        from timbre import Timbre
        (Timbre if v[0] == 'combi' else Oscilatoare)(s, s.sec.cadru, s.ed, *v[1:]).arata()
        s.sec.arata()

    def f3(s):
        acum = time.monotonic()
        if s._f3 and acum - s._f3t < 0.4:
            s._f3.Stop(); s._f3 = None
            tt = s.ed.slot_tinta(s.L, s.foc())
            spune('combi' if tt and tt[0] == 'combi' else 'program' if tt else 'song')
            return
        s._f3t = acum
        s._f3 = wx.CallLater(400, s._spune_banca, s.foc())

    def _spune_banca(s, i):
        s._f3 = None
        tt = s.ed.slot_tinta(s.L, i) if not s.ed.slot_gol(s.L, i) else None
        if not tt:
            spune('gol' if s.ed.slot_gol(s.L, i) else 'song')
            return
        spune('%s %03d, %s' % (tt[1].replace('-', ''), tt[2], s.ed.nume(*tt)))

    _f4 = 0, -1

    def f4(s):
        i, acum = s.foc(), time.monotonic()
        doua = acum - s._f4[0] < .5 and s._f4[1] == i and not s.ed.slot_gol(s.L, i)
        s._f4 = (0, -1) if doua else (acum, i)
        if doua:
            v = cere_numar(s, 'Volumul pentru ' + (s.ed.slot_nume(s.L, i) or 'slotul %d' % i), s.ed.d[s.ed._slot(s.L, i) + 28], 0, 127)
            if v is not None:
                s.ed.volum(s.L, [i], v)
                s.schimbat(i)
                spune('volum %d' % v)
            return
        spune('gol' if s.ed.slot_gol(s.L, i) else 'volum %d' % s.ed.d[s.ed._slot(s.L, i) + 28])

    def nume_din_banca(s):
        L = [i for i in s.pline() if s.ed.slot_tinta(s.L, i)]
        if not L:
            raise ValueError('Slotul nu are un combi sau un program.')
        with s.ed.actiune('numele luat din bancă'):
            for i in L:
                s.ed._nume_slot(s.L, i, ke.ascii_nume(s.ed.nume(*s.ed.slot_tinta(s.L, i)), ke.LUNG_NUME))
        s.schimbat(L[0], L)
        spune('%s, numele luat din bancă' % s.ed.slot_nume(s.L, L[0]) if len(L) == 1 else '%d sloturi au luat numele din bancă' % len(L))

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
        spune('%s %s' % (s.ed.slot_nume(s.L, L[0]) or 'fără nume' if len(L) == 1 else '%d sloturi' % len(L), 'tăiat' if taie else 'copiat'))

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
                p = i - sum(k < i for k in c['L'])
                s._muta(c['L'], p)
                spune('%s lipit pe poziția %d' % (s.ed.slot_nume(s.L, p) or 'fără nume', p) if len(c['L']) == 1 else '%d sloturi lipite de la poziția %d' % (len(c['L']), p))
                return
            recs = c['recs']
            s.ed.muta_in_lista(c['lista'], c['L'], s.L, i)
        s.schimbat(i, list(range(i, i + len(recs))))
        spune('%s lipit pe poziția %d' % (s.ed.slot_nume(s.L, i) or 'fără nume', i) if len(recs) == 1 else '%d sloturi lipite de la poziția %d' % (len(recs), i))

    def volum(s):
        L = s.pline()
        v = cere_numar(s, 'Volumul', s.ed.d[s.ed._slot(s.L, L[0]) + 28], 0, 127)
        if v is not None:
            s.ed.volum(s.L, L, v)
            s.schimbat()

    def goleste_sel(s):
        L = s.pline()
        if any(not s.ed.slot_gol(s.L, i) for i in range(max(L) + 1, ke.SLOTURI)):       # după ele mai e ceva de tras în spate
            r = intreaba(s, ('Golesc slotul %d, %s.' % (L[0], s.ed.slot_nume(s.L, L[0])) if len(L) == 1 else 'Golesc %d sloturi.' % len(L)) +
                         ' Rămâne loc gol, sau vin următoarele în locul lui?', 'Vin următoarele', 'Rămâne gol', True)
            if r is None:
                return
            if r:
                s.ed.scoate(s.L, L)
                s.schimbat(L[0])
                spune('Scos, următoarele au venit în față')
                return
        s.ed.goleste(s.L, L)
        s.schimbat()
        spune('Golit')

    def scoate(s):
        L = s.l.alese()
        s.ed.scoate(s.L, L)
        s.schimbat(L[0])

    def canta(s):
        """Ctrl+L: cânți cu sunetul din slot; N și P trec pe sloturile vecine."""
        import asculta as asc
        i = s.foc()
        T = {k: s.ed.slot_tinta(s.L, k) for k in range(ke.SLOTURI) if not s.ed.slot_gol(s.L, k)}
        K = [k for k, t in T.items() if t and not s.ed.e_gol(*t)]
        if i not in K:
            raise ValueError('Slotul e gol.' if i not in T else 'Sunetul din slot nu mai e în bancă, deci nu am ce să cânt.')
        asc.asculta_din_set(s, s.ed, [T[k][1:] for k in K], K.index(i), [T[k][0] for k in K], [s.ed.d[s.ed._slot(s.L, k) + 28] for k in K])
        s.l.SetFocus()

    def du_te(s):
        t = s.ed.slot_tinta(s.L, s.pline()[0])
        if t:
            s.sec.du_te(*t)
