"""„Încearcă pe orgă”: mergi cu săgețile prin sunetele altui set (de obicei cel din fabrică) și fiecare se aude pe Kronos, fără Disk.

Sunetul se scrie pe locuri goale din memoria Kronos-ului, fără să fie salvat (mesajul 73, fără 76); la sunetul următor și la închidere
locurile primesc înapoi ce aveau. Merge doar cu sample-uri care sunt deja în orgă: cele Korg, sau aceleași cu ale setului deschis."""
import glob, os, threading
import wx
import kronos_edit as ke, kronos_lib as kl, kronos_trimite as kt
from kronos_live import _Adu
from comun import *
from comun import A, C, S


class Proba(_Adu):
    """Pune sunete din alt set pe locurile goale ale setului deschis, doar într-o copie din memorie."""

    def __init__(t, ed, src_id):
        bt = SETARI['banca_timbre']
        super().__init__(ed, src_id, dict(in_loc=True, sw_octava=SETARI['sw_octava'], banca_prog='U-A', banca_combi='U-A', banca_timbre=[bt] + [x for x in kl.BANCI_TIMBRE if x != bt]), None)
        t.ed, t.ocupate, t.vechi = ed, set(), {}

    def loc(t, x):
        o, z = (t.D.prog if x[0] == 'prog' else t.D.combi)(x[1], x[2])
        return o, z

    def pune(t, tip, b, i):
        """[(tip, banca, nr)] de scris; ultimul e sunetul cerut. Ce era pus de proba dinainte se scoate."""
        for x, d in t.vechi.items():
            o, z = t.loc(x)
            t.D.d[o:o + z] = d
        t.vechi, t.placed, t.scrise, t.log = {}, {}, [], []
        t.taken = set(t.ocupate)
        if tip == 'prog':
            b2, i2 = t.copy_program(b, i, ['U-A'], 'Program')
            r = 'prog', b2, i2
        else:
            t.copy_combi(b, i)
            r = t.scrise[-1]
        L = [x for x in t.scrise if x != r] + [r]
        for x in t.scrise:
            o, z = t.loc(x)
            t.vechi[x] = bytes(t.ed.d[o:o + z])
        return L

    def corp(t, x):
        o, z = t.loc(x)
        return bytes(t.D.d[o:o + (kt.HD1 if x[0] == 'prog' and not t.D.is_exi_bank(x[1]) else z)])


class PeOrga:
    """Scrie probele în memoria Kronos-ului și pune la loc ce era."""

    def __init__(s, k, proba):
        s.k, s.p, s.era = k, proba, {}

    def canta(s, tip, b, i):
        s.la_loc()
        for _ in range(60):
            L = s.p.pune(tip, b, i)
            rau, era = None, {}
            for x in s.p.vechi:                     # locurile goale din set trebuie să fie goale și pe orgă
                ver, v = kt.citeste(s.k, *x)
                if kl.pname(v, 0) not in (kl.INIT_PROG if x[0] == 'prog' else kl.INIT_COMBI):
                    rau = x
                    break
                era[x] = ver, v
            if not rau:
                break
            s.p.ocupate.add(rau[1:] if rau[0] == 'prog' else ('C',) + rau[1:])
        else:
            raise ValueError('Locurile goale din setul deschis au pe orgă alte sunete. Deschide același set ca pe orgă.')
        for x, (ver, v) in era.items():
            s.era[x] = ver, v
            e = kt.scrie(s.k, *x, ver, s.p.corp(x))
            if e:
                s.la_loc()
                raise ValueError('Kronos-ul nu a primit sunetul: %s.' % (kt._cod(e) if e > 0 else 'nu a răspuns'))
        s.k.trimite(*L[-1])
        return L

    def la_loc(s):
        """Locurile folosite primesc ce aveau înainte."""
        for x, (ver, v) in list(s.era.items()):
            if kt.scrie(s.k, *x, ver, v) == 0:
                s.era.pop(x)


def fabrica():
    """Setul din fabrică, dacă e pe laptop."""
    a = os.path.expanduser('~')
    for m in ('Documents/Claude working/Kronos/FACTORY/PRELOAD.PCG', 'Documents/Seturi/Kronos/**/FACTORY/PRELOAD.PCG', 'Downloads/*/FACTORY/PRELOAD.PCG', 'Downloads/FACTORY/PRELOAD.PCG'):
        L = glob.glob(os.path.join(a, *m.split('/')), recursive=True)
        if L:
            return L[0]
    return None


class Incearca(Fereastra):
    sectiune_ajutor = 'k_incearca'

    def __init__(s, cadru, sec):
        super().__init__(cadru, 'Încearcă pe orgă', (640, 620))
        s.cadru, s.sec, s.ed = cadru, sec, sec.ed
        s.taste, s.src, s.orga, s._ceas, s.V = {}, None, None, None, []
        s.lacat, s.cerut = threading.Lock(), None
        s.din = eticheta(s, s.b, 'Din setul:', lambda: wx.Choice(s))
        s.ce = eticheta(s, s.b, 'Ce încerc:', lambda: wx.Choice(s, choices=['Programe', 'Combi-uri']))
        s.ce.SetSelection(0)
        s.bc = eticheta(s, s.b, 'Banca:', lambda: wx.Choice(s))
        s.f = eticheta(s, s.b, 'Caută după nume:', lambda: wx.TextCtrl(s))
        s.l = eticheta(s, s.b, 'Sunete:', lambda: ListaSimpla(s, multi=False), 1)
        s.li = eticheta(s, s.b, 'Enter pune sunetul în set list-ul:', lambda: wx.Choice(s, choices=['%d, %s' % (L, s.ed.lista_nume(L) or 'fără nume') for L in range(s.ed.nr_liste)]))
        p = sec.pagini[0]
        s.li.SetSelection(max(0, p.L))
        s.comenzi(s.l, [('Pune-l în set list', 'Enter', (0, wx.WXK_RETURN), s.pune),
                        ('Trimite-l din nou pe orgă', 'Spațiu', (0, wx.WXK_SPACE), lambda: s.canta(0))], ('Pune-l în set list',))
        s.butoane(('Închide', None))
        F = fabrica()
        s.S = ([dict(id=F, nume='Fabrica Kronos')] if F else []) + [x for x in sec.seturi() if not os.path.normcase(x['id']) == os.path.normcase(s.ed.id)]
        s.din.Set([x['nume'] for x in s.S] + ['Alt set de pe calculator…'])
        s.din.Bind(wx.EVT_CHOICE, lambda e: s.sigur(s.deschide))
        s.ce.Bind(wx.EVT_CHOICE, lambda e: s.banci())
        s.bc.Bind(wx.EVT_CHOICE, lambda e: s.umple())
        s.f.Bind(wx.EVT_TEXT, lambda e: s.umple())
        s.l.Bind(wx.EVT_LIST_ITEM_FOCUSED, lambda e: (e.Skip(), s.canta(350)))
        s.Bind(wx.EVT_CHAR_HOOK, s._tasta)

    comenzi, cu_f1, sigur, _tasta = Pagina.comenzi, Pagina.cu_f1, Pagina.sigur, Pagina._tasta

    def titlu(s):
        s.cadru.titlu()

    def arata(s):
        vechi, s.cadru.vie = s.cadru.acum, s
        try:
            if s.S:
                s.din.SetSelection(0)
                s.deschide()
            s.ShowModal()
        finally:
            s.cadru.vie = None
            s.inchide(vechi)
        s.Destroy()

    def alt_sunet(s, v):
        pass

    def inchide(s, vechi=None):
        if s._ceas:
            s._ceas.Stop()
        s.cerut = None
        with s.lacat:
            if s.orga:
                try:
                    s.orga.la_loc()
                    if vechi:
                        s.cadru._urmez = None
                        s.cadru.la_kronos(*vechi, s.ed.slot_tinta(*vechi[1:])) if vechi[0] == 'lista' else s.cadru.la_kronos(*vechi)
                except Exception:
                    noteaza_eroarea()
                    spune('Nu am putut pune la loc ce era pe orgă. Oprește și pornește Kronos-ul, și are iar ce avea.')
                s.orga = None

    # --- setul din care încerci
    def deschide(s):
        i = s.din.GetSelection()
        if i >= len(s.S):
            d = wx.FileDialog(s, 'Alege fișierul PCG al setului', wildcard='Set Kronos (*.PCG)|*.PCG;*.pcg', style=wx.FD_OPEN | wx.FD_FILE_MUST_EXIST)
            p = d.GetPath() if d.ShowModal() == wx.ID_OK else None
            d.Destroy()
            if not p:
                return
            s.S.append(dict(id=p, nume='%s, din %s' % (os.path.splitext(os.path.basename(p))[0], os.path.basename(os.path.dirname(p)))))
            s.din.Insert(s.S[-1]['nume'], len(s.S) - 1)
            s.din.SetSelection(i)
        sid = s.S[i]['id']
        s.inchide()

        def f(p):
            e = ke.Editor(sid, lambda x: p(x // 2))
            return e, Proba(s.ed, sid)
        s.src, s.proba = lucreaza(s, 'Deschid setul', f)
        s.banci()

    def tip(s):
        return ('prog', 'combi')[s.ce.GetSelection()]

    def banci(s):
        if s.src:
            L = s.src.banci(s.tip())
            s.B = [None] + [x[0] for x in L]
            s.bc.Set(['Toate'] + [x[1] for x in L])
            s.bc.SetSelection(0)
            s.umple()

    def umple(s):
        if not s.src:
            return
        t, b, x = s.tip(), s.B[max(0, s.bc.GetSelection())], ke._simplu(s.f.GetValue())
        s.V = [(t, c, i) for c in ([b] if b else s.B[1:]) for i in range(s.src.locuri(t, c)) if not s.src.e_gol(t, c, i) and x in ke._simplu(s.src.nume(t, c, i))]
        s._umplu = True
        s.l.pune([('%s, %s %03d' % (s.src.nume(*v), v[1].replace('-', ''), v[2]),) for v in s.V] or [('Nimic găsit',)], 0)
        s._umplu = False

    def ales(s):
        i = max(0, s.l.GetFocusedItem())
        return s.V[i] if s.src and i < len(s.V) else None

    # --- pe orgă
    _umplu = False

    def canta(s, dupa):
        if s._umplu or not s.src or not s.ales() or dupa and wx.Window.FindFocus() is not s.l:
            return
        if s._ceas:
            s._ceas.Stop()
        s._ceas = wx.CallLater(max(1, dupa), s._porneste)       # mergând repede cu săgeata, pleacă doar unde te oprești

    def _porneste(s):
        v = s.ales()
        k = s.cadru.cauta_kronos()
        if not v:
            return
        if not k:
            spune('Nu găsesc Kronos-ul. Verifică cablul USB și că e pornit.')
            return
        s.cerut = v
        threading.Thread(target=s._trimite, args=(k, v), daemon=True).start()

    def _trimite(s, k, v):
        with s.lacat:
            if s.cerut != v:            # între timp ai trecut mai departe
                return
            try:
                if not s.orga:
                    s.orga = PeOrga(k, s.proba)
                s.orga.canta(*v)
                wx.CallAfter(s.cadru.bip)
            except Exception as e:
                if not isinstance(e, ValueError):
                    noteaza_eroarea()
                wx.CallAfter(spune, str(e) if isinstance(e, ValueError) else 'Nu a mers pe orgă')

    def pune(s):
        """Enter: sunetul intră în setul deschis, pe primul slot liber de la capătul set list-ului ales."""
        v, L = s.ales(), s.li.GetSelection()
        if not v:
            raise ValueError('Nu ai ales niciun sunet.')
        if L < 0:
            raise ValueError('Setul nu are set list-uri.')
        i = s.ed.ultimul(L) + 1
        if i >= ke.SLOTURI:
            raise ValueError('Set list-ul e plin. Alege altul.')
        nume, lista = s.src.nume(*v), s.ed.lista_nume(L) or 'set list-ul %d' % L
        live, k = getattr(s.ed, 'live', False), s.cadru.kronos
        r = intreaba(s, 'Pun %s în %s, pe slotul %d?%s' % (nume, lista, i, '' if live or not k else ' Îl scriu și pe orgă?'), 'Pune' if live or not k else 'Și pe orgă', 'Renunță' if live or not k else 'Doar în set', not live and bool(k))
        if r is None or not r and (live or not k):
            return
        s.cerut = None
        with s.lacat:
            X = s.proba.pune(*v)
            if s.orga:
                s.orga.la_loc()
            C2 = [(x, s.proba.corp(x)) for x in X if x in s.proba.vechi]
            with s.ed.actiune('%s adus pe orgă' % nume):
                for x in s.proba.vechi:
                    o, z = s.proba.loc(x)
                    s.ed._w(o, bytes(s.proba.D.d[o:o + z]))
                s.ed.pune_in_slot(L, i, *X[-1])
            s.proba.vechi = {}                  # de acum locurile sunt ale setului
            s.proba.D.d[:] = s.ed.d
        s.sec.schimbat()
        if live or not r:
            spune('%s e pe slotul %d' % (nume, i))
        else:
            s.cadru._trimit(k, [x + (c,) for x, c in C2] + [('lista', '', L, kt.corp(s.ed, 'lista', '', L))], '%s e în %s, pe slotul %d, și e salvat și în Kronos' % (nume, lista, i))
