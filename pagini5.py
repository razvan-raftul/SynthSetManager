"""Taburile din Pa5: Set List-uri, Matrix, Preferate, Verificare."""
import wx
from comun import *
from comun import A, C
import pa5_lib as p5


class SetListuri5(Pagina):
    tip = 'piesa'

    def __init__(s, parinte, sec):
        super().__init__(parinte, sec)
        s.a = eticheta(s, s.b, 'Set List-uri:', lambda: Lista(s, [('Set List', 420)], multi=False), 1)
        s.comenzi(s.a, [('Set List nou…', 'Ctrl+N', (C, ord('N')), s.lista_noua),
                        ('Redenumește Set List-ul', 'F2', (0, wx.WXK_F2), s.nume_lista),
                        ('Mută Set List-ul în sus', 'Alt+Sus', (A, wx.WXK_UP), lambda: s.pas_lista(-1)),
                        ('Mută Set List-ul în jos', 'Alt+Jos', (A, wx.WXK_DOWN), lambda: s.pas_lista(1)),
                        ('Șterge Set List-ul', 'Delete', (0, wx.WXK_DELETE), s.sterge_lista)], ('Set List nou…',))
        s.l = eticheta(s, s.b, 'Piese:', lambda: Lista(s, [('Piesă', 420)]), 2)
        s.comenzi(s.l, [('Înlocuiește…', 'Enter', (0, wx.WXK_RETURN), s.inlocuieste),
                        ('Adaugă la sfârșit…', 'Ctrl+N', (C, ord('N')), s.adauga),
                        ('Inserează aici…', 'Insert', (0, wx.WXK_INSERT), s.insereaza),
                        ('Mută în sus', 'Alt+Sus', (A, wx.WXK_UP), lambda: s.pas(-1)),
                        ('Mută în jos', 'Alt+Jos', (A, wx.WXK_DOWN), lambda: s.pas(1)),
                        ('Mută la…', 'Ctrl+M', (C, ord('M')), s.muta_la),
                        ('Taie', 'Ctrl+X', (C, ord('X')), lambda: s.tine(True)),
                        ('Copiază', 'Ctrl+C', (C, ord('C')), lambda: s.tine(False)),
                        ('Lipește', 'Ctrl+V', (C, ord('V')), s.lipeste),
                        ('Scoate din listă', 'Delete', (0, wx.WXK_DELETE), s.scoate),
                        ('Spune pagina și butonul', 'F3', (0, wx.WXK_F3), lambda: s.R and spune(s.ed.buton(s.foc()))),
                        ('Spune ritmul și tempoul', 'F4', (0, wx.WXK_F4), lambda: s.R and spune(s.ed.info(s.R[s.foc()])))],
                  ('Adaugă la sfârșit…',))
        s.taste[s.a][(0, wx.WXK_RETURN)] = s.l.SetFocus
        s.taste[s.l][(0, wx.WXK_ESCAPE)] = s.a.SetFocus
        s.taste[s.l][(C, ord('A'))] = lambda: s.l.alege(range(s.l.GetItemCount()), s.l.GetFocusedItem())
        s.R, s.L = [], -1
        s.a.Bind(wx.EVT_LIST_ITEM_FOCUSED, s._alta)

    def _alta(s, e):
        if e.GetIndex() != s.L and s.ed and not s.veche:
            s.L = e.GetIndex()
            s.pune_piese(0)

    def goleste(s):
        super().goleste()
        s.R, s.L = [], -1
        s.a.DeleteAllItems()
        s.l.DeleteAllItems()

    def reincarca(s):
        n = len(s.ed.liste())
        if not n:
            s.goleste()
            s.veche = False
            spune('Setul nu are Set List-uri.')
            return
        s.L = max(0, min(s.L, n - 1))
        s.pune_liste()
        s.pune_piese()

    def pune_liste(s):
        s.a.pune([('%d, %s, %s' % (k + 1, n, 'o piesă' if m == 1 else '%d piese' % m),) for k, (n, m) in enumerate(s.ed.liste())], s.L)

    def pune_piese(s, focus=None, sel=None):
        s.R = s.ed.lista(s.L)
        s.l.pune([('%d, %s' % (i + 1, n),) for i, n in enumerate(s.R)], focus, sel)

    def schimbat(s, focus=None, sel=None):
        s.sec.schimbat(s)
        s.pune_liste()
        s.pune_piese(focus, sel)

    def du_te(s, L, i):
        s.arata()
        s.L = L
        s.pune_liste()
        s.pune_piese(i)
        s.l.SetFocus()

    def foc(s):
        return max(0, s.l.GetFocusedItem())

    def alege_piesa(s, titlu):
        def optiuni(t):
            t = t.lower()
            out = []
            for n in sorted(s.ed.piese, key=str.lower):
                x = '%s, %s' % (n, s.ed.info(n))
                if t in x.lower():
                    out.append((x, n))
            return out
        if not s.ed.piese:
            raise ValueError('Setul nu are nicio piesă în SongBook.')
        return Alege(s, titlu, optiuni).cere()

    def _are(s):
        if s.L < 0:
            raise ValueError('Setul nu are Set List-uri.')

    # --- liste
    def lista_noua(s):
        t = cere_text(s, 'Numele Set List-ului nou:')
        if not t:
            return
        t = s.ed._nume_ok(t)
        v = s.alege_piesa('Prima piesă din %s' % t)
        if v:
            s.L = s.ed.lista_noua(t, [v])
            s.schimbat(0)
            s.l.SetFocus()

    def nume_lista(s):
        s._are()
        t = cere_text(s, 'Numele Set List-ului:', s.ed.liste()[s.L][0])
        if t:
            s.ed.redenumeste_lista(s.L, t)
            s.schimbat()

    def sterge_lista(s):
        s._are()
        n = s.ed.liste()[s.L][0]
        s.ed.sterge_lista(s.L)
        s.L = min(s.L, len(s.ed.liste()) - 1)
        s.schimbat(0)
        spune('%s șters' % n)

    def pas_lista(s, d):
        if 0 <= s.L + d < len(s.ed.liste()):
            s.L = s.ed.muta_lista(s.L, s.L + d)
            s.schimbat()

    # --- piese
    def inlocuieste(s):
        s._are()
        i = s.foc()
        v = s.alege_piesa('Pune pe %s' % s.ed.buton(i))
        if v:
            s.ed.inlocuieste(s.L, i, v)
            s.schimbat(i)

    def adauga(s):
        s._are()
        i = len(s.R)
        v = s.alege_piesa('Adaugă pe %s' % s.ed.buton(i))
        if v:
            s.ed.insereaza(s.L, i, [s.ed.rec(v)])
            s.schimbat(i)
            s.l.SetFocus()
            spune('%s, %s' % (v, s.ed.buton(i)))

    def insereaza(s):
        s._are()
        i = s.foc()
        v = s.alege_piesa('Inserează pe %s' % s.ed.buton(i))
        if v:
            s.ed.insereaza(s.L, i, [s.ed.rec(v)])
            s.schimbat(i)

    def _muta(s, I, poz):
        N = s.ed.muta(s.L, I, poz)
        s.schimbat(N[0], N)

    def pas(s, d):
        I = s.l.alese()
        if I and I[0] + d >= 0 and I[-1] + d < len(s.R):
            s._muta(I, I[0] + d)

    def muta_la(s):
        I = s.l.alese()
        if I:
            n = cere_numar(s, 'Locul nou', I[0] + 1, 1, len(s.R))
            if n is not None:
                s._muta(I, n - 1)

    def tine(s, taie):
        I = s.l.alese()
        if I:
            s.sec.clip = dict(fel='piesa', taie=taie, L=s.L, I=I, nume=[s.R[i] for i in I], ed=s.ed)
            spune('%s %s' % (s.R[I[0]] if len(I) == 1 else '%d piese' % len(I), 'tăiat' if taie else 'copiat'))

    def lipeste(s):
        s._are()
        c = s.sec.clip
        if not c or c['ed'] is not s.ed or c['fel'] != 'piesa':
            raise ValueError('Nu ai tăiat și nu ai copiat nimic.')
        i = s.foc()
        if c['taie']:
            if c['L'] >= len(s.ed.liste()) or [n for k, n in enumerate(s.ed.lista(c['L'])) if k in c['I']] != c['nume']:
                s.sec.clip = None
                raise ValueError('Piesele tăiate s-au schimbat între timp. Taie-le din nou.')
            if c['L'] == s.L:
                s.sec.clip = None
                i -= sum(k < i for k in c['I'])
                s._muta(c['I'], i)
                spune('Lipit pe %s' % s.ed.buton(i))
                return
            s.ed.scoate(c['L'], c['I'])
            s.sec.clip = None
        s.ed.insereaza(s.L, i, [s.ed.rec(n) for n in c['nume']], 'lipirea')
        s.schimbat(i, list(range(i, i + len(c['nume']))))
        spune('Lipit pe %s' % s.ed.buton(i))

    def scoate(s):
        I = s.l.alese()
        if I:
            s.ed.scoate(s.L, I)
            s.schimbat(I[0])
            spune('Scos')


class Butoane(Pagina):
    """Butoane care țin câte ceva: Matrix (paduri) sau cele 11 performance-uri preferate."""

    def __init__(s, parinte, sec, tip):
        super().__init__(parinte, sec)
        s.tb = tip
        s.ce = 'pad' if tip == 'pad' else 'performance'
        s.g = 0
        s.c = None
        if tip == 'pad':
            s.c = eticheta(s, s.b, 'Setul de paduri:', lambda: wx.Choice(s))
            s.c.Bind(wx.EVT_CHOICE, lambda e: s.alt_grup(e.GetSelection()))
        s.l = eticheta(s, s.b, 'Butoanele Matrix:' if tip == 'pad' else 'Butoanele preferate:', lambda: Lista(s, [('Buton', 420)]), 1)
        s.comenzi(s.l, [('Alege %s…' % ('padul' if tip == 'pad' else 'performance-ul'), 'Enter', (0, wx.WXK_RETURN), s.alege),
                        ('Schimbă cu butonul dinainte', 'Alt+Sus', (A, wx.WXK_UP), lambda: s.pas(-1)),
                        ('Schimbă cu butonul următor', 'Alt+Jos', (A, wx.WXK_DOWN), lambda: s.pas(1)),
                        ('Copiază', 'Ctrl+C', (C, ord('C')), s.copiaza),
                        ('Lipește', 'Ctrl+V', (C, ord('V')), s.lipeste),
                        ('Golește', 'Delete', (0, wx.WXK_DELETE), s.goleste_sel)], ('Alege padul…', 'Alege performance-ul…'))

    def goleste(s):
        super().goleste()
        s.l.DeleteAllItems()
        if s.c:
            s.c.Clear()

    def reincarca(s):
        G = s.ed.grupuri(s.tb)
        if not G:
            s.goleste()
            s.veche = False
            spune('Setul nu are așa ceva.')
            return
        s.g = max(0, min(s.g, len(G) - 1))
        if s.c:
            if s.c.GetItems() != G:
                s.c.Set(G)
            s.c.SetSelection(s.g)
        s.umple()

    def alt_grup(s, g):
        if s.ed:
            s.g = g
            s.umple(0)

    def umple(s, focus=None):
        s.B = s.ed.butoane(s.tb, s.g)
        s.l.pune([('%d, %s' % (i + 1, p5.nume_cale(x) if x else 'gol'),) for i, x in enumerate(s.B)], focus)

    def _pune(s, noi, eticheta_, focus):
        s.ed.pune_butoane(s.tb, s.g, noi, eticheta_)
        s.sec.schimbat(s)
        s.umple(focus)

    def _foc(s):
        i = s.l.GetFocusedItem()
        if i < 0:
            raise ValueError('Alege întâi un buton.')
        return i

    def alege(s):
        i = s._foc()
        L = s.ed.alegeri[s.tb]
        v = Alege(s, 'Butonul %d' % (i + 1), lambda t: [x for x in L if t.lower() in x[0].lower()]).cere()
        if v:
            s._pune({i: v}, 'alegerea', i)

    def pas(s, d):
        i = s._foc()
        j = i + d
        if 0 <= j < len(s.B):
            s._pune({i: s.B[j], j: s.B[i]}, 'schimbarea butoanelor', j)

    def copiaza(s):
        i = s._foc()
        if not s.B[i]:
            raise ValueError('Butonul e gol.')
        s.sec.clip = dict(fel=s.tb, cale=s.B[i], ed=s.ed)
        spune('%s copiat' % p5.nume_cale(s.B[i]))

    def lipeste(s):
        c = s.sec.clip
        if not c or c['fel'] != s.tb:
            raise ValueError('Nu ai copiat nimic.')
        i = s._foc()
        s._pune({i: c['cale']}, 'lipirea', i)
        spune('Lipit pe butonul %d' % (i + 1))

    def goleste_sel(s):
        I = s.l.alese()
        if I:
            s._pune({i: '' for i in I}, 'golirea', I[0])
            spune('Golit')


class Verificare5(Pagina):
    def __init__(s, parinte, sec):
        super().__init__(parinte, sec)
        s.l = eticheta(s, s.b, 'Ce am găsit:', lambda: wx.ListBox(s), 1)

    def goleste(s):
        super().goleste()
        s.l.Clear()

    def reincarca(s):
        s.l.Set(s.ed.verifica() or ['Totul e în regulă.'])
        s.l.SetSelection(0)
