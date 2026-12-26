"""Taburile din Pa5: Set List-uri, Matrix, Preferate, Verificare."""
import os, re
import wx
from comun import *
from comun import A, C
import pa5_edit, pa5_lib as p5
from pa5_piesa import ELEMENTE


def nume_scurt(x):
    """STYLE/Hore/04.Hora mare.stg -> Hora mare"""
    n = p5.nume_cale(x.split('/')[-1])
    return re.sub(r'^\d+[ .\-]+', '', n) or n


def date_piesa(parinte, nume, r):
    """Numele, tempoul și cu ce începe piesa, sau None."""
    d = Fereastra(parinte, 'Piesă nouă', (460, 300))
    a = eticheta(d, d.b, 'Numele piesei:', lambda: wx.TextCtrl(d, value=nume))
    t = eticheta(d, d.b, 'Tempoul:', lambda: wx.SpinCtrl(d, min=30, max=300, initial=max(30, min(300, r.tempo))))
    E = [(k, n) for k, n in ELEMENTE if k in r.roluri] or ELEMENTE[:1]
    c = eticheta(d, d.b, 'Începe cu:', lambda: wx.Choice(d, choices=[n for _, n in E]))
    c.SetSelection(next((i for i, (k, _) in enumerate(E) if k == r.porneste), 0))
    h = wx.StdDialogButtonSizer()
    ok = wx.Button(d, wx.ID_OK, 'Gata')
    ok.SetDefault()
    h.AddButton(ok)
    h.AddButton(wx.Button(d, wx.ID_CANCEL, 'Renunță'))
    h.Realize()
    d.b.Add(h, 0, wx.ALL | wx.ALIGN_RIGHT, 6)
    d.Layout()
    d.CentreOnParent()
    a.SetFocus()
    a.SelectAll()
    v = (a.GetValue(), t.GetValue(), E[c.GetSelection()][0]) if d.ShowModal() == wx.ID_OK else None
    d.Destroy()
    return v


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
                        ('Piesă nouă dintr-un ritm…', 'Ctrl+R', (C, ord('R')), s.din_ritm),
                        ('Inserează aici…', 'Insert', (0, wx.WXK_INSERT), s.insereaza),
                        ('Mută în sus', 'Alt+Sus', (A, wx.WXK_UP), lambda: s.pas(-1)),
                        ('Mută în jos', 'Alt+Jos', (A, wx.WXK_DOWN), lambda: s.pas(1)),
                        ('Mută la…', 'Ctrl+M', (C, ord('M')), s.muta_la),
                        ('Taie', 'Ctrl+X', (C, ord('X')), lambda: s.tine(True)),
                        ('Copiază', 'Ctrl+C', (C, ord('C')), lambda: s.tine(False)),
                        ('Lipește', 'Ctrl+V', (C, ord('V')), s.lipeste),
                        ('Scoate din listă', 'Delete', (0, wx.WXK_DELETE), s.scoate),
                        ('STS-urile piesei…', 'Ctrl+T', (C, ord('T')), s.sts),
                        ('Ascultă ritmul piesei', 'Ctrl+L', (C, ord('L')), s.asculta),
                        ('Spune pagina și butonul', 'F3', (0, wx.WXK_F3), lambda: s.R and spune(s.ed.buton(s.foc()))),
                        ('Spune ritmul și tempoul', 'F4', (0, wx.WXK_F4), lambda: s.R and spune(s.ed.info(s.R[s.foc()])))],
                  ('Adaugă la sfârșit…', 'Piesă nouă dintr-un ritm…'))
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

    def asculta(s):
        import asculta as asc
        if s.R:
            asc.asculta_din_set(s, s.ed, [asc.cale_in_set(s.ed, 'style', s.ed.piese[s.R[s.foc()]][2])], 0, 'style')
            s.l.SetFocus()

    def sts(s):
        from sts import StsPiesa
        if s.R:
            i = s.foc()
            d = StsPiesa(s, s.ed, s.R[i])
            d.arata()
            if d.schimbat:
                s.schimbat(i)
            s.l.SetFocus()

    def din_ritm(s):
        s._are()
        R = s.ed.ritmuri()
        if not R:
            raise ValueError('Setul nu are ritmuri. Adu-le întâi din alt set.')
        i = len(s.R)
        x = Alege(s, 'Ritmul pentru %s' % s.ed.buton(i), lambda t: [y for y in R if t.lower() in y[0].lower()]).cere()
        if not x:
            return
        r = s.ed.ritm(x)
        v = date_piesa(s, s.ed.nume_liber(nume_scurt(x)), r)
        if v:
            n = s.ed.piesa_noua(x, v[0], v[1], v[2], None, s.L)
            s.schimbat(i)
            s.l.SetFocus()
            spune('%s, %s' % (n, s.ed.buton(i)))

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
                        ('Golește', 'Delete', (0, wx.WXK_DELETE), s.goleste_sel)] + ([('Ascultă padul', 'Ctrl+L', (C, ord('L')), s.asculta)] if tip == 'pad' else []), ('Alege padul…', 'Alege performance-ul…'))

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

    def asculta(s):
        import asculta as asc
        i = s._foc()
        if not s.B[i]:
            raise ValueError('Butonul e gol.')
        asc.asculta_din_set(s, s.ed, [asc.cale_in_set(s.ed, 'pad', s.B[i])], 0, 'pad')
        s.l.SetFocus()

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


class Adu5(Pagina):
    """Aduce ritmuri, performance-uri și paduri dintr-un alt set, cu sunetele și sample-urile lor. Rămân în memorie până la Salvează."""

    def __init__(s, parinte, sec):
        super().__init__(parinte, sec)
        s.src, s.alesi, s.E, s.umplu = None, [], [], False
        s.din = eticheta(s, s.b, 'Din setul:', lambda: wx.Choice(s))
        s.din.Bind(wx.EVT_CHOICE, lambda e: s.goleste_sursa())
        x = wx.Button(s, label='Deschide setul ales')
        x.Bind(wx.EVT_BUTTON, lambda e: s.sigur(s.deschide))
        s.b.Add(x, 0, wx.LEFT, 6)
        s.tipuri = list(pa5_edit.FEL)
        s.ce = eticheta(s, s.b, 'Ce aduc:', lambda: wx.Choice(s, choices=[v[2] for v in pa5_edit.FEL.values()]))
        s.ce.SetSelection(0)
        s.ce.Bind(wx.EVT_CHOICE, lambda e: s.sigur(s.foldere))
        s.fo = eticheta(s, s.b, 'Folderul:', lambda: wx.Choice(s))
        s.fo.Bind(wx.EVT_CHOICE, lambda e: s.sigur(s.umple))
        s.l = eticheta(s, s.b, 'Bifează ce vrei:', lambda: Lista(s, [('Nume', 340), ('Cât adaugă', 110)], multi=False, bife=True), 1)
        s.l.Bind(wx.EVT_LIST_ITEM_CHECKED, lambda e: s.bifa(e.GetIndex(), True))
        s.l.Bind(wx.EVT_LIST_ITEM_UNCHECKED, lambda e: s.bifa(e.GetIndex(), False))
        s.ct = eticheta(s, s.b, 'Ales:', lambda: wx.TextCtrl(s, style=wx.TE_READONLY, value='Nimic'))
        s.unde = eticheta(s, s.b, 'Pun în folderul:', lambda: wx.Choice(s))
        s.comenzi(s.l, [('Ascultă', 'Ctrl+L', (C, ord('L')), s.asculta), ('Bifează tot folderul', 'Ctrl+A', (C, ord('A')), s.tot), ('Ce am ales', '', None, s.lista_alese), ('Renunță la tot', '', None, s.nimic),
                        ('Adu în setul deschis', '', None, s.adu)])

    def tip(s):
        return s.tipuri[s.ce.GetSelection()]

    def reincarca(s):
        s.S = [x for x in s.sec.seturi() if os.path.normcase(x['id']) != os.path.normcase(s.ed.id)]
        v = s.din.GetStringSelection()
        s.din.Set([x['nume'] for x in s.S])
        if v and s.din.FindString(v) >= 0:
            s.din.SetStringSelection(v)
        elif s.S:
            s.din.SetSelection(0)
            s.goleste_sursa()
        s.locuri()
        if s.src:                   # setul nostru s-a schimbat: costurile sunt altele
            s.umple()
            s.arata_total()

    def goleste(s):
        super().goleste()
        s.goleste_sursa()

    def goleste_sursa(s):
        s.src, s.alesi, s.E = None, [], []
        s.l.DeleteAllItems()
        s.fo.Clear()
        s.ct.SetValue('Nimic')

    def deschide(s):
        if s.din.GetSelection() < 0:
            raise ValueError('Nu am găsit alt set de Pa5. Adaugă folderul lui din Setări.')
        sid = s.S[s.din.GetSelection()]['id']
        s.goleste_sursa()

        def f(p):
            x = s.sec.Editor(sid, lambda v: p(v * 60 // 100))
            x.sunete()
            p(80)
            s.ed.sunete()
            return x
        s.src = lucreaza(s, 'Deschid setul', f)
        s.foldere()
        s.l.SetFocus()

    def locuri(s):
        v = s.unde.GetStringSelection()
        s.unde.Set(['Același folder'] + [f for f, _ in s.ed.banci_aduse(s.tip())])
        if not v or not s.unde.SetStringSelection(v):
            s.unde.SetSelection(0)

    def foldere(s):
        s.locuri()
        if not s.src:
            return
        L = s.src.banci_aduse(s.tip())
        s.F = [f for f, _ in L]
        s.fo.Set(['%s, %d' % (p5.nume_cale(f), n) for f, n in L])
        if L:
            s.fo.SetSelection(0)
        s.umple()

    def cost(s, X):
        S = s.src.sunete()
        return sum(S.marime(i) for i in X)

    def umple(s):
        if not s.src or s.fo.GetSelection() < 0:
            s.E = []
            s.l.DeleteAllItems()
            return
        folder, ext = pa5_edit.FEL[s.tip()][:2]
        E = s.src.fisiere('%s/%s' % (folder, s.F[s.fo.GetSelection()]), ext)

        def f(p):
            out = []
            for k, x in enumerate(E):
                out.append(s.cost(s.src.nevoie(x, s.ed)))
                p(k * 100 // len(E))
            return out
        N = lucreaza(s, 'Calculez cât adaugă', f)
        s.E = E
        s.umplu = True
        s.l.DeleteAllItems()
        s.l.pune([(p5.nume_cale(x.split('/')[-1]), pa5_edit.mb(n)) for x, n in zip(E, N)], 0)
        for i, x in enumerate(E):
            if x in s.alesi:
                s.l.CheckItem(i, True)
        s.umplu = False

    def rezumat(s):
        """[(calea, costul lui, cu cine împarte sample-uri)], totalul"""
        N = {x: s.src.nevoie(x, s.ed) for x in s.alesi}
        return [(x, s.cost(N[x]), [y for y in s.alesi if y != x and N[x] & N[y]]) for x in s.alesi], s.cost(set().union(*N.values()) if N else ())

    def arata_total(s):
        s.ct.SetValue('%d, împreună %s' % (len(s.alesi), pa5_edit.mb(s.rezumat()[1])) if s.alesi else 'Nimic')

    def bifa(s, i, da):
        if s.umplu or i >= len(s.E):
            return
        x = s.E[i]
        if da and x not in s.alesi:
            s.alesi.append(x)
        elif not da and x in s.alesi:
            s.alesi.remove(x)
        s.arata_total()
        if da:
            L, tot = s.rezumat()
            _, c, imp = next(y for y in L if y[0] == x)
            n = [p5.nume_cale(y.split('/')[-1]) for y in imp]
            spune('%s%s. Total %s' % (pa5_edit.mb(c), ', împarte sample-uri cu ' + ', '.join(n[:3]) + (' și încă %d' % (len(n) - 3) if len(n) > 3 else '') if n else '', pa5_edit.mb(tot)))

    def tot(s):
        s.umplu = True
        for i, x in enumerate(s.E):
            s.l.CheckItem(i, True)
            if x not in s.alesi:
                s.alesi.append(x)
        s.umplu = False
        s.arata_total()
        spune(s.ct.GetValue())

    def asculta(s):
        import asculta as asc
        i = s.l.GetFocusedItem()
        if s.tip() not in ('style', 'pad'):
            raise ValueError('Deocamdată pot cânta doar ritmuri și paduri.')
        if 0 <= i < len(s.E):
            asc.asculta_din_set(s, s.src, s.E, i, s.tip())
            s.l.SetFocus()

    def lista_alese(s):
        if not s.alesi:
            raise ValueError('Nu ai bifat nimic.')
        L, tot = s.rezumat()
        nume = lambda x: p5.nume_cale(x.split('/')[-1])
        arata_lista(s, 'Ce am ales', ['%s, %s%s' % (nume(x), pa5_edit.mb(c), ', împarte sample-uri cu ' + ', '.join(map(nume, imp)) if imp else '') for x, c, imp in L]
                    + ['Împreună ' + pa5_edit.mb(tot)])

    def nimic(s):
        s.alesi = []
        s.umplu = True
        for i in range(s.l.GetItemCount()):
            s.l.CheckItem(i, False)
        s.umplu = False
        s.arata_total()

    def adu(s):
        if not s.alesi:
            raise ValueError('Nu ai bifat nimic.')
        k = s.unde.GetSelection()
        folder = s.unde.GetString(k) if k > 0 else None
        E = list(s.alesi)
        J = lucreaza(s, 'Aduc', lambda p: s.ed.aduce(s.src, E, folder, p))
        s.nimic()
        s.sec.schimbat()
        s.arata()
        arata_lista(s, 'Rezultat', J)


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
