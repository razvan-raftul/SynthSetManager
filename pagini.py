"""Taburile comune celor două secțiuni: băncile, sample-urile, adusul din alt set și verificarea."""
import os, threading, time
import wx
import kronos_edit as ke, kronos_lib as kl, pa_ops as po
from comun import *
from comun import A, C, S


def spune_unde(s, ed, tip, b, i, banca_intai=False):
    """F3 pe un program sau combi: set list-ul și slotul; de două ori repede, felul, banca și locul (sau invers, la sample-uri). s ține minte apăsarea dinainte."""
    acum, x = time.monotonic(), (tip, b, i)
    doua = acum - s._f3[0] < .5 and s._f3[1] == x
    s._f3 = (0, None) if doua else (acum, x)
    if doua != banca_intai:
        spune('%s%s %03d' % ((ke.NUME_TIP[tip] + ', ') if banca_intai else '', b.replace('-', ''), i))
        return
    L = ed.in_liste(tip, b, i)
    t = '. '.join(ed.spune_slot(x, y) for x, y in L)
    spune('Nu e în niciun set list' if not L else t if len(L) == 1 else 'În %d locuri. %s' % (len(L), t))


class Cine(Fereastra):
    """Cine folosește un sample. F3 spune banca, de două ori set list-ul, Enter te duce la sunet; Alt+Stânga te aduce înapoi aici."""

    def __init__(s, pagina, k, rand=0):
        super().__init__(pagina, 'Folosit de')
        s.p, s.k, s.ed, s._f3, s.tinta = pagina, k, pagina.ed, (0, None), None
        s.L = s.ed.cine_sunete(k)
        s.l = eticheta(s, s.b, 'Folosit de:', lambda: wx.ListBox(s, choices=[t for t, _ in s.L] or ['Nimeni.']), 1)
        s.l.SetSelection(min(rand, max(0, len(s.L) - 1)))
        s.l.Bind(wx.EVT_LISTBOX_DCLICK, lambda e: s.du())
        s.butoane(('Du-mă la el', s.du), ('Închide', None))
        s.Bind(wx.EVT_CHAR_HOOK, s.tasta)
        s.l.SetFocus()

    def tasta(s, e):
        c = e.GetKeyCode()
        if s.L and wx.Window.FindFocus() is s.l and not e.HasAnyModifiers() and c in (wx.WXK_RETURN, wx.WXK_NUMPAD_ENTER, wx.WXK_F3):
            if c != wx.WXK_F3:
                s.du()
            elif s.p.sec.fel == 'kronos':
                spune_unde(s, s.ed, *s.L[s.l.GetSelection()][1], banca_intai=True)
            else:
                spune(s.ed.poz(*s.L[s.l.GetSelection()][1][1:]))
        else:
            e.Skip()

    def du(s):
        if not s.L:
            return
        t = s.L[s.l.GetSelection()][1]
        D = [('În bancă, la %s' % s.ed.poz(*t[1:]), t)]
        if s.p.sec.fel == 'kronos':
            D += [('În set list: ' + s.ed.spune_slot(x, y), ('lista', x, y)) for x, y in s.ed.in_liste(*t)]
        k = 0
        if len(D) > 1:
            k = alege_din(s, 'Unde te duc', [x[0] for x in D])
            if k is None:
                s.l.SetFocus()
                return
        s.tinta = D[k][1]
        s.EndModal(wx.ID_OK)

    def cere(s):
        """(unde te duce sau None, rândul pe care erai)"""
        s.ShowModal()
        r = s.tinta, s.l.GetSelection()
        s.Destroy()
        return r


class Banci(Pagina):
    """Un fel de sunete (combi-uri, programe, performance-uri...), bancă cu bancă."""

    def __init__(s, parinte, sec, tip, sg):
        super().__init__(parinte, sec)
        s.B = []
        s.tip, s.sg = tip, sg
        s.ch = eticheta(s, s.b, 'Banca:', lambda: wx.Choice(s))
        s.ch.Bind(wx.EVT_CHOICE, lambda e: s.incarca(0))
        cu_mb = tip in ('combi', 'prog', 'sunet')
        s.l = eticheta(s, s.b, 'Sunete:' if tip in ('combi', 'prog', 'sunet') else sg + '-uri:',
                       lambda: Lista(s, [('Loc', 60), ('Nume', 300)] + ([('Sample-uri', 110)] if cu_mb else [])), 1)
        L = [('Redenumește', 'F2', (0, wx.WXK_F2), s.redenumeste)]
        if tip in ('combi', 'prog', 'sunet'):
            L.append(('Timbre' if tip == 'combi' else 'Sample-uri', 'Enter', (0, wx.WXK_RETURN), s.detalii))
        elif tip in ('perf', 'style', 'pad'):
            L.append(('Sunete folosite', 'Enter', (0, wx.WXK_RETURN), s.sunete))
        if tip == 'sunet' or tip in ('combi', 'prog') and sec.fel != 'kronos':
            L.append(('Ascultă un sample', 'Spațiu', (0, wx.WXK_SPACE), lambda: asculta_sunet(s, s.ed, s.tip, s.banca, s.alese()[0])))
        L.append(('Ascultă și cântă', 'Ctrl+L', (C, ord('L')), s.canta))
        if tip in ('combi', 'prog', 'sunet', 'pad'):
            L.append(('Unde e folosit', 'Ctrl+U', (C, ord('U')), s.unde))
        if tip in ('combi', 'prog') and sec.fel == 'kronos':
            L.append(('Pune la Favorite…', 'Ctrl+D', (C, ord('D')), lambda: s.sec.cadru.favorit_nou(s, (s.tip, s.banca, s.alese()[0]))))
            L.append(('Spune în ce set list și pe ce slot e pus (de două ori: banca și locul)', 'F3', (0, wx.WXK_F3), s.f3))
        if tip == 'combi' and sec.fel == 'kronos':
            L.append(('Combi nou din programe…', 'Ctrl+N', (C, ord('N')), s.combi_nou))
            L.append(('Împarte clapele, un sunet la stânga și altul la dreapta…', 'Ctrl+Shift+N', (C | S, ord('N')), lambda: s.sec.cadru.imparte()))
        if tip == 'prog' and sec.fel == 'kronos':
            L.append(('Oscilatoarele programului', 'Ctrl+T', (C, ord('T')), s.oscilatoare))
        L += [('Mută în sus', 'Alt+Sus', (A, wx.WXK_UP), lambda: s.pas(-1)),
              ('Mută în jos', 'Alt+Jos', (A, wx.WXK_DOWN), lambda: s.pas(1)),
              ('Mută la…', 'Ctrl+M', (C, ord('M')), s.muta_la),
              ('Taie', 'Ctrl+X', (C, ord('X')), lambda: s.tine(True)),
              ('Copiază', 'Ctrl+C', (C, ord('C')), lambda: s.tine(False)),
              ('Lipește', 'Ctrl+V', (C, ord('V')), s.lipeste),
              ('Șterge', 'Delete', (0, wx.WXK_DELETE), s.sterge),
              ('Strânge golurile', '', None, lambda: s.tot('strange')),
              ('Ordonează alfabetic', '', None, lambda: s.tot('ordoneaza'))]
        if tip in ('combi', 'prog'):
            L.append(('SW1 și SW2 pe octavă', '', None, s.sw))
        s.comenzi(s.l, L, ('Redenumește', 'Timbre', 'Combi nou din programe…', 'Sample-uri', 'Sunete folosite', 'Unde e folosit', 'Mută la…', 'Șterge'))
        s.taste[s.l][(C, ord('A'))] = lambda: s.l.alege(range(s.l.GetItemCount()), s.l.GetFocusedItem())
        # Enter pe bancă duce la sunete, Escape din sunete te întoarce la bancă
        s.taste.setdefault(s.ch, {})[(0, wx.WXK_RETURN)] = s.l.SetFocus
        s.taste[s.l][(0, wx.WXK_ESCAPE)] = s.ch.SetFocus
        if tip in ('combi', 'prog'):
            s.l.Bind(wx.EVT_LIST_ITEM_FOCUSED, lambda e: (e.Skip(), s.spre_kronos(e.GetIndex())))

    def canta(s):
        import asculta as asc
        L = [(s.banca, i) for i in range(s.ed.locuri(s.tip, s.banca)) if not s.ed.e_gol(s.tip, s.banca, i)]
        x = (s.banca, s.alese()[0])
        if x not in L:
            raise ValueError('Locul e gol.')
        asc.asculta_din_set(s, s.ed, L, L.index(x), s.tip)
        s.l.SetFocus()

    def spre_kronos(s, i=None):
        """Cu Kronos-ul legat, fiecare săgeată îl trece pe combi-ul sau programul ales."""
        v = s.sunet_ales(i)
        if v:
            s.sec.cadru.la_kronos(*v)

    def sunet_ales(s, i=None):
        if not s.ed or s.tip not in ('combi', 'prog') or s.sec.fel != 'kronos' or not s.B:
            return None
        i = max(0, s.l.GetFocusedItem()) if i is None else i
        return (s.tip, s.banca, i) if not s.ed.e_gol(s.tip, s.banca, i) else None

    @property
    def banca(s):
        return s.B[s.ch.GetSelection()]

    def reincarca(s):
        L = s.ed.banci(s.tip)
        vechi = s.ch.GetSelection()
        s.B = [x[0] for x in L]
        s.ch.Set([x[1] for x in L])
        if vechi < 0:
            vechi = s.B.index('U-A') if 'U-A' in s.B else 0
        if not s.B:
            s.l.pune([])
            return
        s.ch.SetSelection(min(vechi, len(s.B) - 1))
        s.incarca()

    def goleste(s):
        super().goleste()
        s.l.DeleteAllItems()

    def incarca(s, focus=None, sel=None):
        if not s.B:
            s.l.pune([])
            return
        s.l.pune(s.ed.randuri(s.tip, s.banca), focus, sel)

    def schimbat(s, focus=None, sel=None):
        s.sec.schimbat(s)
        k = s.ch.GetSelection()
        for i, (b, t) in enumerate(s.ed.banci(s.tip)):
            if s.ch.GetString(i) != t:
                s.ch.SetString(i, t)
        s.ch.SetSelection(k)
        s.incarca(focus, sel)

    def urmeaza(s, b, i):
        """Cursorul merge pe sunetul ales pe orgă. True dacă s-a mișcat."""
        s.arata()
        k = s.B.index(b)
        mutat = k != s.ch.GetSelection() or s.l.GetFocusedItem() != i
        if k != s.ch.GetSelection():
            s.ch.SetSelection(k)
            s.incarca(i)
        elif mutat:
            s.l.alege([i], i)
        return mutat

    def du_te(s, b, i):
        s.arata()
        s.ch.SetSelection(s.B.index(b))
        s.incarca(i)
        s.l.SetFocus()

    def alese(s, pline=True):
        L = s.l.alese()
        if pline:
            L = [i for i in L if not s.ed.e_gol(s.tip, s.banca, i)]
            if not L:
                raise ValueError('Locul e gol.')
        return L

    def redenumeste(s):
        i = s.alese()[0]
        t = cere_text(s, 'Numele nou:', s.ed.nume(s.tip, s.banca, i))
        if t:
            s.ed.redenumeste(s.tip, s.banca, i, t, SETARI['nume_in_liste'])
            s.schimbat(i)

    def pas(s, d):
        L = s.l.alese()
        if not L or (d < 0 and L[0] == 0) or (d > 0 and L[-1] == s.l.GetItemCount() - 1):
            return
        s.muta(L, L[0] + d)

    def muta(s, L, poz):
        N = s.ed.muta_bloc(s.tip, s.banca, L, poz)
        s.schimbat(N[0], N)

    def muta_la(s):
        L = s.l.alese()
        d = Fereastra(s, 'Mută la', (380, 260))
        ch = eticheta(d, d.b, 'Banca:', lambda: wx.Choice(d, choices=[s.ch.GetString(i) for i in range(len(s.B))]))
        ch.SetSelection(s.ch.GetSelection())
        t = eticheta(d, d.b, 'Locul:', lambda: wx.TextCtrl(d, value=str(L[0] + s.ed.baza)))
        ok = []

        def gata():
            ok.append((s.B[ch.GetSelection()], t.GetValue().strip()))
            d.EndModal(wx.ID_OK)
        d.butoane(('Mută', gata), ('Renunță', None))
        d.FindWindowByLabel('Mută', d).SetDefault()
        t.SetFocus(); t.SelectAll()
        d.arata()
        if not ok:
            return
        b, n = ok[0]
        if not n.isdigit() or not 0 <= int(n) - s.ed.baza < s.ed.locuri(s.tip, b):
            raise ValueError('Locul nu există.')
        s.du([(s.banca, i) for i in L], b, int(n) - s.ed.baza)

    def du(s, A_, b, poz):
        """Duce locurile A_ la (b, poz): în aceeași bancă se dau la o parte, în alta fac schimb."""
        if all(x[0] == b for x in A_):
            if s.banca != b:
                s.ch.SetSelection(s.B.index(b))
            s.muta([x[1] for x in A_], poz)
            return
        B_ = [(b, poz + k) for k in range(len(A_))]
        if B_[-1][1] >= s.ed.locuri(s.tip, b):
            raise ValueError('Nu încap până la capătul băncii.')
        ocup = [x for x in B_ if not s.ed.e_gol(s.tip, *x)]
        if ocup and not intreaba(s, '%s: %s. Fac schimb de locuri?' % (
                'Loc ocupat' if len(ocup) == 1 else 'Locuri ocupate', ', '.join('%s %s' % (s.ed.poz(*x), s.ed.nume(s.tip, *x)) for x in ocup[:4])), 'Schimbă', 'Renunță'):
            return
        s.ed.schimba(s.tip, A_, B_)
        s.ch.SetSelection(s.B.index(b))
        s.schimbat(poz, [x[1] for x in B_])
        s.l.SetFocus()

    def tine(s, taie):
        L = s.alese()
        s.sec.clip = dict(fel='sunet', tip=s.tip, taie=taie, L=[(s.banca, i) for i in L], ed=s.ed)
        spune('%s %s' % ('Tăiat' if taie else 'Copiat', s.ed.nume(s.tip, s.banca, L[0]) if len(L) == 1 else '%d sunete' % len(L)))

    def lipeste(s):
        c = s.sec.clip
        if not c or c['fel'] != 'sunet' or c['tip'] != s.tip or c['ed'] is not s.ed:
            raise ValueError('Nu ai tăiat și nu ai copiat nimic de aici.')
        i = max(0, s.l.GetFocusedItem())
        if c['taie']:
            s.sec.clip = None
            s.du(c['L'], s.banca, i)
            return
        n = s.ed.locuri(s.tip, s.banca)
        lib = [k for k in list(range(i, n)) + list(range(i)) if s.ed.e_gol(s.tip, s.banca, k)][:len(c['L'])]
        if len(lib) < len(c['L']):
            raise ValueError('Nu sunt destule locuri goale în bancă.')
        s.ed.duplica(s.tip, c['L'], [(s.banca, k) for k in lib])
        s.schimbat(lib[0], lib)

    def sterge(s):
        L = s.alese()
        f = sum(len(s.ed.folosiri(s.tip, s.banca, i) or []) for i in L) if s.tip in ('combi', 'prog', 'sunet', 'pad') else 0
        t = 'Șterg %s?' % (s.ed.nume(s.tip, s.banca, L[0]) if len(L) == 1 else '%d sunete' % len(L))
        if f:
            t += ' E folosit în %d %s.' % (f, 'loc' if f == 1 else 'locuri')
        if intreaba(s, t, 'Șterge', 'Renunță'):
            s.ed.sterge(s.tip, s.banca, L)
            s.schimbat(L[0])

    def tot(s, ce):
        getattr(s.ed, ce)(s.tip, s.banca)
        s.schimbat(0)
        spune('Gata')

    def sw(s):
        s.ed.sw_octava(s.tip, s.banca, s.alese())
        s.schimbat()
        spune('Gata')

    _f3 = 0, None

    def f3(s):
        """O dată: set list-ul și slotul. De două ori repede: banca și locul din ea."""
        i = max(0, s.l.GetFocusedItem())
        if s.ed.e_gol(s.tip, s.banca, i):
            spune('gol')
            return
        spune_unde(s, s.ed, s.tip, s.banca, i)

    def unde(s):
        i = s.alese()[0]
        n = s.ed.nume(s.tip, s.banca, i)
        arata_lista(s, 'Unde e folosit ' + n, s.ed.folosiri(s.tip, s.banca, i), 'Nicăieri.')

    def sunete(s):
        i = s.alese()[0]
        L = s.ed.sunete_de(s.tip, s.banca, i)
        arata_lista(s, 'Sunetele user din ' + s.ed.nume(s.tip, s.banca, i),
                    ['%s %s' % (s.ed.poz(*k), s.ed.nume('sunet', *k) or 'gol') for k in L], 'Niciun sunet user.')

    def combi_nou(s):
        """Alegi programele unul câte unul; combi-ul merge pe locul gol de sub cursor, sau pe primul gol din bancă."""
        i = max(0, s.l.GetFocusedItem())
        if not s.ed.e_gol('combi', s.banca, i):
            i = next((k for k in range(s.ed.locuri('combi', s.banca)) if s.ed.e_gol('combi', s.banca, k)), None)
            if i is None:
                raise ValueError('Banca e plină. Alege altă bancă de combi-uri.')
        P = []
        while len(P) < 16:
            v = alege_sunet(s, s.ed, ('prog',), 'Programul %d din combi-ul nou' % (len(P) + 1))
            if v:
                P.append(v[1:])
            elif not P:
                return
            n = '%d: %s' % (len(P), s.ed.nume('prog', *P[-1])) if len(P) == 1 else ', '.join(s.ed.nume('prog', *x) for x in P)
            r = intreaba(s, 'Ai ales %s. Mai pui unul peste?' % n, 'Mai pun unul', 'Gata', True)
            if r is None:
                return
            if not r:
                break
        t = cere_text(s, 'Numele combi-ului:', ' + '.join(s.ed.nume('prog', *x).strip() for x in P)[:24])
        if t is None:
            return
        s.ed.combi_nou(s.banca, i, t, P)
        s.schimbat(i)
        s.spre_kronos(i)
        from timbre import Timbre
        Timbre(s, s.sec.cadru, s.ed, s.banca, i).arata()
        s.schimbat(i)

    def oscilatoare(s):
        i = s.alese()[0]
        if s.ed.e_gol('prog', s.banca, i):
            raise ValueError('Locul e gol.')
        from oscilatoare import Oscilatoare
        Oscilatoare(s, s.sec.cadru, s.ed, s.banca, i).arata()
        s.schimbat(i)

    def detalii(s):
        i = s.alese()[0]
        if s.tip == 'combi':
            from timbre import Timbre
            Timbre(s, s.sec.cadru, s.ed, s.banca, i).arata()
        else:
            Zone(s, s.ed, s.banca, i).arata()
        s.schimbat(i)


class Zone(Fereastra):
    """Sample-urile unui program sau sunet și legătura cu altele."""

    def __init__(s, parinte, ed, b, i):
        s.kronos = hasattr(ed, 'k')
        super().__init__(parinte, 'Sample-urile din ' + ed.nume('prog' if s.kronos else 'sunet', b, i), (620, 440))
        s.ed, s.loc = ed, (b, i)
        s.l = eticheta(s, s.b, 'Sample-uri:', lambda: Lista(s, [('Unde', 170), ('Sample', 400)] if s.kronos else [('Sample', 560)], multi=False), 1)
        s.butoane(('Leagă alt sample…', s.leaga), ('Ascultă', s.asculta), ('Notele, Control L' if s.kronos else 'Sample-urile din el, Control L', s.note), ('Închide', None))
        s.Bind(wx.EVT_CHAR_HOOK, s.tasta)
        s.umple()
        s.l.SetFocus()

    def tasta(s, e):
        if wx.Window.FindFocus() is s.l and e.GetKeyCode() in (wx.WXK_RETURN, wx.WXK_NUMPAD_ENTER):
            s.leaga()
        elif wx.Window.FindFocus() is s.l and e.GetKeyCode() == wx.WXK_SPACE:
            s.asculta()
        elif e.GetModifiers() == C and e.GetKeyCode() == ord('L'):
            s.note()
        else:
            e.Skip()

    def note(s):
        """Ctrl+L: notele din care e făcut multisample-ul ales, ca în Sample-uri."""
        z = s.ales()
        try:
            if not z:
                raise ValueError('Programul nu are niciun sample.')
            if z['ms'] is None or s.kronos and not s.ed.ss.has(z['ms']):
                raise ValueError('Acesta nu e un sample din setul tău, deci nu îi pot arăta notele.')
            lista_note(s, s.ed, z['ms'] if s.kronos else (z['fel'], z['ms']), s.kronos, titlu='Notele din ' + z['text'].split(', ')[0].strip())
        except Exception as e:
            eroare(s, e)
        s.l.SetFocus()

    def umple(s):
        s.Z = s.ed.zone(*s.loc)
        s.l.pune([('Oscilator %d, zona %d' % (z['osc'] + 1, z['zona'] + 1), z['text']) if s.kronos else (z['text'],) for z in s.Z]
                 or [('Niciun sample', '')])

    def ales(s):
        i = s.l.GetFocusedItem()
        return s.Z[i] if 0 <= i < len(s.Z) else None

    def asculta(s):
        z = s.ales()
        if z and z['ms'] is not None:
            canta(s, s.ed, z['ms'] if s.kronos else (z['fel'], z['ms']))

    def leaga(s):
        z = s.ales()
        if not z:
            return
        try:
            v = alege_sample(s, s.ed, None if s.kronos else z['fel'])
            if v is None:
                return
            if s.kronos:
                s.ed.leaga(*s.loc, z['osc'], z['zona'], v)
            else:
                s.ed.leaga(*s.loc, z['fel'], z['ms'], v[1])
        except Exception as e:
            eroare(s, e)
        s.umple()


def canta(parinte, ed, ms):
    """Cântă sample-ul din mijlocul claviaturii."""
    try:
        L = [c for _, c in ed.bucati(ms) if c]
        if not L:
            raise ValueError('Sample-ul nu are sunet.')
        asculta(ed.wav(L[len(L) // 2]))
    except Exception as e:
        eroare(parinte, e)


def asculta_sunet(parinte, ed, tip, b, i):
    """La Kronos cântă tot combi-ul sau programul; la Pa, un sample din sunet."""
    if tip in ('combi', 'prog'):
        import asculta as asc
        if ed.e_gol(tip, b, i):
            raise ValueError('Locul e gol.')
        asc.asculta_din_set(parinte, ed, [(b, i)], 0, tip)
        return
    k = ed.prima(tip, b, i)
    if k is None:
        raise ValueError('Nu are sample-uri user.')
    canta(parinte, ed, k)


def alege_sample(parinte, ed, fel=None):
    toate = [('%s, %s' % (n, kl.mb(o)), k) for k, n, o, f in ed.sampleuri() if fel is None or k[0] == fel]
    d = Alege(parinte, 'Alege sample-ul', lambda t: [x for x in toate if t.lower() in x[0].lower()],
              lambda m: canta(parinte, ed, m))
    v = d.cere()
    taci()
    return v


def alege_sunet(parinte, ed, tipuri, titlu):
    """Întâi felul (combi sau program), apoi banca, apoi sunetul. Enter îl alege."""
    d = Fereastra(parinte, titlu, (480, 460))
    NT = {'combi': 'Combi', 'prog': 'Program', 'perf': 'Performance'}
    tip = eticheta(d, d.b, 'Ce pui:', lambda: wx.Choice(d, choices=[NT[x] for x in tipuri]))
    banca = eticheta(d, d.b, 'Banca:', lambda: wx.Choice(d))
    lst = eticheta(d, d.b, 'Sunetul:', lambda: wx.ListBox(d), 1)
    st = dict(B=[], K=[], v=None)

    def umple_banci():
        t = tipuri[max(0, tip.GetSelection())]
        st['B'] = [x[0] for x in ed.banci(t)]
        banca.Set([b.replace('-', '') for b in st['B']])
        if st['B']:
            banca.SetSelection(st['B'].index('U-A') if 'U-A' in st['B'] else next((k for k, b in enumerate(st['B']) if any(not ed.e_gol(t, b, i) for i in range(ed.locuri(t, b)))), 0))
        umple()

    def umple():
        t = tipuri[max(0, tip.GetSelection())]
        b = st['B'][banca.GetSelection()] if st['B'] and banca.GetSelection() >= 0 else None
        st['K'] = [i for i in range(ed.locuri(t, b)) if not ed.e_gol(t, b, i)] if b else []
        lst.Set(['%03d, %s' % (i + (t == 'perf'), ed.nume(t, b, i)) for i in st['K']] or ['Banca e goală'])
        lst.SetSelection(0)

    def gata():
        if st['K'] and lst.GetSelection() >= 0:
            st['v'] = (tipuri[tip.GetSelection()], st['B'][banca.GetSelection()], st['K'][lst.GetSelection()])
            d.EndModal(wx.ID_OK)

    def tasta(e):
        f = wx.Window.FindFocus()
        if e.GetKeyCode() in (wx.WXK_RETURN, wx.WXK_NUMPAD_ENTER):
            if f is lst:
                gata()
            else:
                lst.SetFocus()
            return
        e.Skip()
    tip.SetSelection(0)
    tip.Bind(wx.EVT_CHOICE, lambda e: umple_banci())
    banca.Bind(wx.EVT_CHOICE, lambda e: umple())
    lst.Bind(wx.EVT_LISTBOX_DCLICK, lambda e: gata())
    d.Bind(wx.EVT_CHAR_HOOK, tasta)
    d.butoane(('Alege', gata), ('Renunță', None))
    umple_banci()
    (tip if len(tipuri) > 1 else banca).SetFocus()
    d.arata()
    return st['v']


def liber_kronos():
    """Memoria liberă pe Kronos fără set (din Setări), în octeți; 0 dacă nu e scrisă."""
    return int(SETARI.get('kronos_liber_mb', 0)) * 1024 * 1024


def cauta_sunet(parinte, ed, tipuri, titlu):
    return Alege(parinte, titlu, lambda t: [('%s, %s %s' % (ed.nume(*x), ke.NUME_TIP[x[0]], ed.poz(*x[1:])), x) for x in ed.cauta(t, tipuri)]).cere()


class Sampleuri(Pagina):
    def __init__(s, parinte, sec):
        super().__init__(parinte, sec)
        kr = sec.fel == 'kronos'
        s.filtru = eticheta(s, s.b, 'Arată:', lambda: wx.Choice(s, choices=['Toate', 'Folosite', 'Nefolosite de niciun ' + ('program' if kr else 'sunet')]))
        s.filtru.SetSelection(0)
        s.filtru.Bind(wx.EVT_CHOICE, lambda e: s.ed and s.reincarca())
        s.l = eticheta(s, s.b, 'Sample-uri:', lambda: Lista(s, [('Nume', 320), ('Mărime', 100), ('Folosit', 170)], multi=False), 1)
        s.t_note = 'Deschide lista notelor' if kr else 'Deschide lista sample-urilor'
        L = [(s.t_note, 'Ctrl+L', (C, ord('L')), s.clape),
             ('Exportă în WAV', 'Ctrl+E', (C, ord('E')), s.exporta),
             ('Cine îl folosește', 'Enter', (0, wx.WXK_RETURN), s.cine),
             ('Ascultă', 'Spațiu', (0, wx.WXK_SPACE), lambda: s.ales() is not None and canta(s, s.ed, s.ales())),
             ('Șterge', 'Delete', (0, wx.WXK_DELETE), s.sterge)]
        if kr:
            L.insert(1, ('Program sau combi nou din WAV-uri…', 'Ctrl+N', (C, ord('N')), s.din_wav))
        s.comenzi(s.l, L, (s.t_note, 'Program sau combi nou din WAV-uri…', 'Exportă în WAV', 'Cine îl folosește'))
        s.total = eticheta(s, s.b, 'Memorie:', lambda: wx.TextCtrl(s, style=wx.TE_READONLY))

    def ales(s):
        i = s.l.GetFocusedItem()
        return s.K[i] if 0 <= i < len(s.K) else None

    def goleste(s):
        super().goleste()
        s.l.DeleteAllItems()

    def reincarca(s):
        T = s.ed.sampleuri()
        f = s.filtru.GetSelection()
        L = [x for x in T if f == 0 or (f == 1) == bool(x[3])]
        s.K = [x[0] for x in L]
        ce, unul = ('programe', '1 program') if s.sec.fel == 'kronos' else ('sunete', '1 sunet')
        s.l.pune([(n, kl.mb(o), 'nefolosit' if not k else unul if k == 1 else '%d %s' % (k, ce)) for _, n, o, k in L])
        if s.sec.fel == 'kronos':
            ocupat = sum(x[2] for x in T)
            t = '%d multisample-uri, ocupat %s' % (len(T), kl.mb(ocupat))
            if liber_kronos():
                t += ', liber %s' % kl.mb(liber_kronos() - ocupat)
            s.total.SetValue(t + '; nefolosite %s' % kl.mb(sum(x[2] for x in T if not x[3])))
        else:
            s.total.SetValue(kl.mb(s.ed.s.marime_pcm()) + ('' if s.ed.s.pa4x else ' din 256 MB'))

    def du_te(s, k):
        s.arata()
        if k not in s.K:
            s.filtru.SetSelection(0)
            s.reincarca()
        i = s.K.index(k)
        s.l.alege([i], i)
        s.l.SetFocus()

    def cine(s):
        k = s.ales()
        if k is not None:
            s._cine(k)

    def din_wav(s):
        from din_wav import din_wav
        din_wav(s.sec)

    def _cine(s, k, rand=0):
        t, rand = Cine(s, k, rand).cere()
        if t:
            s.sec.de_unde = s.ed, k, rand
            s.sec.du_te(*t)

    def inapoi(s, k, rand):
        if k not in [x[0] for x in s.ed.sampleuri()]:
            raise ValueError('Sample-ul nu mai e în set.')
        s.du_te(k)
        s._cine(k, rand)

    def _nume_ales(s):
        i = s.l.GetFocusedItem()
        return s.l.GetItemText(i, 0) if i >= 0 else ''

    def _intreaba_stergere(s, parinte, ce, k):
        cine = s.ed.cine_sample(k)
        t = 'Șterg %s?' % ce
        if cine:
            t += '\n\nÎl folosesc:\n' + '\n'.join(cine[:20]) + ('\nși încă %d' % (len(cine) - 20) if len(cine) > 20 else '')
            t += '\n\nAcestea rămân fără sunetul lui.'
        else:
            t += '\n\nNu îl folosește nimic.'
        t += '\nFișierele merg în Coșul de reciclare. Ștergerea nu se anulează cu Control+Z.'
        return intreaba(parinte, t, 'Șterge', 'Renunță')

    def sterge(s):
        k = s.ales()
        if k is None:
            return
        if s.sec.fel != 'kronos':
            raise ValueError('La seria Pa, sample-urile se scot deocamdată din tabul Verificare, cu „Scoate sample-urile nefolosite”.')
        if not s._intreaba_stergere(s, s._nume_ales(), k):
            return
        i = s.l.GetFocusedItem()
        s.ed.sterge_ms(k, la_cos)
        s.sec.schimbat(s)
        s.reincarca()
        if s.l.GetItemCount():
            s.l.alege([min(i, s.l.GetItemCount() - 1)])
        spune('Șters')

    def exporta(s):
        """Toate notele sample-ului ales, ca fișiere WAV, în Documente, Synth Set Manager, Exporturi."""
        k = s.ales()
        if k is None:
            return
        nume = nume_folder(s._nume_ales()) or 'Sample'
        L = [x for x in s.ed.bucati(k) if x[1]]
        if not L:
            raise ValueError('Sample-ul nu are note de exportat.')
        baza = os.path.join(documente(), 'Synth Set Manager', 'Exporturi')
        dst, n = os.path.join(baza, nume), 2
        while os.path.exists(dst):
            dst = os.path.join(baza, '%s %d' % (nume, n)); n += 1

        def f(p):
            os.makedirs(dst)
            for j, (text, c) in enumerate(L):
                fis = '%02d %s.wav' % (j + 1, nume_folder(text.split(',')[0]))
                open(os.path.join(dst, fis), 'wb').write(s.ed.wav(c))
                p((j + 1) * 100 // len(L))
        lucreaza(s, 'Export', f)
        spune('Am exportat %d note în Documente, Synth Set Manager, Exporturi, %s' % (len(L), os.path.basename(dst)))

    def clape(s):
        k = s.ales()
        if k is None:
            return

        def sterge(d, j, nota):
            if s.sec.fel != 'kronos':
                raise ValueError('La seria Pa nu se pot șterge încă note una câte una.')
            if not s._intreaba_stergere(d, 'nota %s din %s' % (nota, s._nume_ales()), k):
                return False
            taci()
            s.ed.sterge_nota(k, j, la_cos)
            s.sec.schimbat(s)
            s.veche = True
            return True
        lista_note(s, s.ed, k, s.sec.fel == 'kronos', sterge)


def lista_note(parinte, ed, k, kronos, sterge=None, titlu=None):
    """Notele unui multisample; Spațiu o ascultă pe cea aleasă. sterge(fereastra, numărul, nota) → True dacă a șters-o."""
    L = ed.bucati(k)
    d = Fereastra(parinte, titlu or ('Notele' if kronos else 'Sample-urile'), (460, 400))
    d.l = l = eticheta(d, d.b, 'Note:' if kronos else 'Sample-uri:', lambda: wx.ListBox(d, choices=[x[0] for x in L] or ['Nimic']), 1)
    l.SetSelection(0)

    def tasta(e):
        c = e.GetKeyCode()
        if wx.Window.FindFocus() is l:
            if c in (wx.WXK_LEFT, wx.WXK_RIGHT):
                return                      # doar sus și jos, în ordine
            if c == wx.WXK_SPACE:
                return canta1()
            if c in (wx.WXK_DELETE, wx.WXK_NUMPAD_DELETE) and L and sterge:
                try:
                    sterge1()
                except Exception as x:
                    eroare(d, x)
                return
        e.Skip()

    def sterge1():
        j = l.GetSelection()
        if sterge(d, j, L[j][0].split(',')[0]):
            L[:] = ed.bucati(k)
            l.Set([x[0] for x in L] or ['Nimic'])
            l.SetSelection(min(j, len(L) - 1) if L else 0)
            spune('Șters')

    def canta1():
        c = L[l.GetSelection()][1] if L else None
        if c:
            try:
                asculta(ed.wav(c))
            except Exception as e:
                eroare(d, e)
    d.butoane(('Închide', None))
    d.Bind(wx.EVT_CHAR_HOOK, tasta)
    l.SetFocus()
    d.arata()
    taci()


def seturi_in_fundal(s):
    """Umple lista „Din setul” (s.din, s.S). Folderele se caută pe alt fir, ca tabul să se deschidă imediat."""
    ed, rez = s.ed, []

    def cauta():
        try:
            rez.append(s.sec.seturi())
        except Exception:
            noteaza_eroarea()

    def gata():
        if not rez or not s or s.ed is not ed or s.cautare is not fir:
            return
        s.cautare = None
        s.S = [x for x in rez[0] if os.path.normcase(x['id']) != os.path.normcase(ed.id)]
        N = [x['nume'] for x in s.S]
        if N == list(s.din.GetStrings()):
            return
        v = s.din.GetStringSelection()
        s.din.Set(N)
        if v and s.din.FindString(v) >= 0:
            s.din.SetStringSelection(v)
        elif N:
            s.din.SetSelection(0)
            s.goleste_sursa()
    fir = threading.Thread(target=lambda: (cauta(), wx.CallAfter(gata)), daemon=True)
    s.cautare, s.cautare_gata = fir, gata
    fir.start()


def asteapta_seturile(s):
    if getattr(s, 'cautare', None):
        s.cautare.join(30)
        s.cautare_gata()


class Adu(Pagina):
    """Aduce sunete dintr-un alt set în cel deschis, cu tot cu sample-uri."""

    def __init__(s, parinte, sec):
        super().__init__(parinte, sec)
        s.kr = sec.fel == 'kronos'
        s.src = None
        s.alesi = {}
        s.din = eticheta(s, s.b, 'Din setul:', lambda: wx.Choice(s))
        s.din.Bind(wx.EVT_CHOICE, lambda e: s.goleste_sursa())
        x = wx.Button(s, label='Deschide setul ales')
        x.Bind(wx.EVT_BUTTON, lambda e: s.sigur(s.deschide))
        s.b.Add(x, 0, wx.LEFT, 6)
        s.tipuri = ['combi', 'prog', 'slot'] if s.kr else ['perf', 'style', 'sunet', 'pad']
        s.ce = eticheta(s, s.b, 'Ce aduc:', lambda: wx.Choice(s, choices=['Combi-uri', 'Programe', 'Sloturi din set list'] if s.kr else ['Performance-uri', 'Style-uri', 'Sunete', 'Pad-uri']))
        s.ce.SetSelection(0)
        s.ce.Bind(wx.EVT_CHOICE, lambda e: s.banci())
        s.bc = eticheta(s, s.b, 'Banca:', lambda: wx.Choice(s))
        s.bc.Bind(wx.EVT_CHOICE, lambda e: s.umple())
        s.l = eticheta(s, s.b, 'Bifează ce vrei:', lambda: Lista(s, [('Loc', 90), ('Nume', 300), ('Cât adaugă', 110)], multi=False, bife=True), 1)
        s.l.Bind(wx.EVT_LIST_ITEM_CHECKED, lambda e: s.bifa(e.GetIndex(), True))
        s.l.Bind(wx.EVT_LIST_ITEM_UNCHECKED, lambda e: s.bifa(e.GetIndex(), False))
        s.ct = eticheta(s, s.b, 'Ales:', lambda: wx.TextCtrl(s, style=wx.TE_READONLY, value='Nimic'))
        s.lista = eticheta(s, s.b, 'Pun în set list-ul:', lambda: wx.Choice(s))
        s._arata_lista(False)
        s.unde = eticheta(s, s.b, 'Pun în banca:', lambda: wx.Choice(s))
        s.comenzi(s.l, [('Ascultă', 'Ctrl+L', (C, ord('L')), s.asculta), ('Bifează tot', 'Ctrl+A', (C, ord('A')), s.tot), ('Ce am ales', '', None, s.lista_alese), ('Renunță la tot', '', None, s.nimic),
                        ('Adu în setul deschis', '', None, lambda: s.adu(False)), ('Adu într-un set nou…', '', None, lambda: s.adu(True))])
        s.umplu = False

    def _arata_lista(s, da):
        for x in (s.lista.GetPrevSibling(), s.lista):
            x.Show(da)
        t = 'Set list-ul:' if da else 'Banca:'
        if s.bc.GetPrevSibling().GetLabel() != t:
            s.bc.GetPrevSibling().SetLabel(t)
            s.bc.SetName(t[:-1])
        s.Layout()

    def reincarca(s):
        seturi_in_fundal(s)
        s.locuri()

    def goleste_sursa(s):
        s.src = None
        s.alesi = {}
        s.l.DeleteAllItems()
        s.bc.Clear()
        s.ct.SetValue('Nimic')

    def deschide(s):
        asteapta_seturile(s)
        if s.din.GetSelection() < 0:
            raise ValueError('Nu am găsit alt set. Adaugă folderul lui din Setări.')
        sid = s.S[s.din.GetSelection()]['id']
        s.goleste_sursa()

        def f(p):
            e = s.sec.Editor(sid, lambda x, m=None: p(x // 2 if s.kr else x))
            if s.kr:
                e.ss.pregateste(lambda x: p(50 + x // 4))
                s.ed.ss.pregateste(lambda x: p(75 + x // 4))
                s.ed.k.semnaturi()
            return e
        s.src = lucreaza(s, 'Deschid setul', f)
        if not s.kr:
            s.info = lucreaza(s, 'Citesc sample-urile', lambda p: (po.Info(s.src.id), po.Info(s.ed.id)))
        s.banci()
        s.l.SetFocus()

    def tip(s):
        return s.tipuri[s.ce.GetSelection()]

    def locuri(s):
        if not s.ed:
            return
        if s.kr:
            if s.tip() == 'slot':
                v = s.lista.GetSelection()
                T = s.ed.liste()
                s.lista.Set(['%s %s, %s' % x for x in T])
                if T:
                    s.lista.SetSelection(v if v >= 0 else next((i for i, x in enumerate(T) if x[2] == 'goală' and s.ed.lista_fara_nume(i)), next((i for i, x in enumerate(T) if x[2] == 'goală'), 0)))
            L = [x for x in (s.ed.p.prog_banks() if s.tip() == 'prog' else s.ed.p.combi_banks()) if x.startswith('U-')]
            s.unde.Set(L)
            s.unde.SetSelection(L.index('U-A') if 'U-A' in L else 0)
        else:
            s.unde.Set(['Aceeași bancă'] + s.ed.tipuri[s.tip()][2])
            s.unde.SetSelection(0)

    def banci(s):
        s._arata_lista(s.tip() == 'slot')
        s.locuri()
        if not s.src:
            return
        if s.tip() == 'slot':
            T = s.src.liste()
            s.B = list(range(len(T)))
            s.bc.Set(['%s %s, %s' % x for x in T])
            s.l.DeleteAllItems()
            s.E = []
            if T:
                s.bc.SetSelection(next((i for i, x in enumerate(T) if x[2] != 'goală'), 0))
                s.umple()
            return
        L = s.src.banci(s.tip())
        s.B = [x[0] for x in L]
        s.bc.Set([x[1] for x in L])
        s.bc.SetSelection(next((i for i, x in enumerate(L) if ' 0 ocupate' not in x[1]), 0))
        s.umple()

    def umple(s):
        b = s.B[s.bc.GetSelection()]
        if s.tip() == 'slot':
            L = s.src.elemente_lista(b, s.ed.k)
        elif s.kr:
            L = kl.lista_elemente(s.src.k, s.ed.k, s.tip(), b)
        else:
            L = po.elemente(s.info[0], s.info[1], s.tip(), b)
        s.E = L
        s.umplu = True
        s.l.DeleteAllItems()
        s.l.pune([('%03d' % e['slot'][1] if 'slot' in e else s.src.poz(b, e['nr']), e['nume'], ', '.join([kl.mb(e['cost'])] + e.get('note', []))) for e in L], 0)
        for i, e in enumerate(L):
            if s.cheie(e) in s.alesi:
                s.l.CheckItem(i, True)
        s.umplu = False

    @staticmethod
    def cheie(e):
        return ('slot',) + e['slot'] if 'slot' in e else (e['tip'], e['banca'], e['nr'])

    def rezumat(s):
        L = list(s.alesi.values())
        return kl.rezumat_cost(s.src.k, s.ed.k, L) if s.kr else po.rezumat_cost(s.info[0], s.info[1], L)

    def total(s, r):
        t = '%d, împreună %s' % (len(s.alesi), kl.mb(r['impreuna']))
        if s.kr and liber_kronos() and s.ed:
            ramane = liber_kronos() - sum(x[2] for x in s.ed.sampleuri()) - r['impreuna']
            t += ', după aducere rămân liberi %s' % kl.mb(ramane) if ramane >= 0 else ', nu încap: lipsesc %s' % kl.mb(-ramane)
        return t

    def bifa(s, i, da):
        if s.umplu:
            return
        e = s.E[i]
        if da:
            s.alesi[s.cheie(e)] = e
        else:
            s.alesi.pop(s.cheie(e), None)
        if not s.alesi:
            s.ct.SetValue('Nimic')
            return
        r = s.rezumat()
        t = s.total(r)
        s.ct.SetValue(t)
        if da:
            k = list(s.alesi).index(s.cheie(e))
            imp = r['linii'][k]['imparte']
            t = kl.mb(r['linii'][k]['cost']) + (', împarte sample-uri cu ' + ', '.join(imp) if imp else '') + '. Total ' + kl.mb(r['impreuna'])
        spune(t)

    def asculta(s):
        i = s.l.GetFocusedItem()
        if s.src and 0 <= i < len(s.E):
            if s.E[i]['tip'] == 'fix':
                raise ValueError('Sunetul slotului nu e în set, e unul fix din Kronos.')
            asculta_sunet(s, s.src, s.E[i]['tip'], s.E[i]['banca'], s.E[i]['nr'])

    def tot(s):
        if not s.E:
            raise ValueError('Lista e goală.')
        s.umplu = True
        for i, e in enumerate(s.E):
            s.alesi[s.cheie(e)] = e
            s.l.CheckItem(i, True)
        s.umplu = False
        s.ct.SetValue(s.total(s.rezumat()))
        spune(s.ct.GetValue())

    def lista_alese(s):
        if not s.alesi:
            raise ValueError('Nu ai bifat nimic.')
        r = s.rezumat()
        arata_lista(s, 'Ce am ales', ['%s, %s%s' % (x['eticheta'], kl.mb(x['cost']), ', împarte sample-uri cu ' + ', '.join(x['imparte']) if x['imparte'] else '') for x in r['linii']]
                    + ['Împreună ' + kl.mb(r['impreuna'])])

    def nimic(s):
        s.alesi = {}
        s.ct.SetValue('Nimic')
        if s.src:
            s.umple()

    def adu(s, nou):
        if not s.alesi:
            raise ValueError('Nu ai bifat nimic.')
        live = getattr(s.ed, 'live', False)
        if live and nou:
            raise ValueError('Ești în Kronos Live. Ca să faci un set nou, ieși cu Ctrl+K.')
        if s.ed.modificat and not live and not s.sec.intreaba_salvare('Înainte de asta setul trebuie salvat. Îl salvez?', obligatoriu=True):
            return
        L = list(s.alesi.values())
        unde = s.unde.GetStringSelection()
        opt = dict(in_loc=not nou)
        SL, lst = sorted((e for e in L if 'slot' in e), key=lambda e: e['slot']), ''
        if SL:
            ll = s.lista.GetSelection()
            if ll < 0:
                raise ValueError('Setul deschis nu are set list-uri.')
            s.ed.incap_sloturi(ll, len(SL))
            X = {e['slot'][0] for e in SL}
            nume = s.src.lista_nume(min(X)) if len(X) == 1 else None
            opt['sloturi'] = ll, [(s.src.slot_rec(*e['slot']), e['tip'], e['banca'], e['nr']) for e in SL], nume
            lst = ', cu sloturile în set list-ul %03d %s' % (ll, s.ed.lista_nume(ll))

            def dupa(t):
                e = ke.Editor.pe_date(t.D)
                t.log.append(e.pune_aduse(t, *opt['sloturi']))
                e._sume()
            if not live:
                opt['dupa'] = dupa
        if nou:
            n = s.sec.cere_nume_nou()
            if not n:
                return
            opt['folder_nou'] = opt['nou'] = n
        elif not intreaba(s, 'Aduc %d în Kronos%s?' % (len(L), lst) if live else 'Aduc %d în %s%s și salvez setul?' % (len(L), s.ed.nume_set, lst), 'Adu', 'Renunță'):
            return
        if s.kr:
            bt = SETARI['banca_timbre']
            opt.update(sw_octava=SETARI['sw_octava'], banca_prog=unde if s.tip() == 'prog' else 'U-A', banca_combi=unde if s.tip() != 'prog' else 'U-A',
                       banca_timbre=[bt] + [x for x in kl.BANCI_TIMBRE if x != bt])
            f = lambda p: s.ed.adu(s.src.id, opt, L, p) if live else kl.Transfer(s.src.id, s.ed.id, opt, p).ruleaza(L)
        else:
            opt.update(peste=False, cu_sunete=True, banca={s.tip(): '' if s.unde.GetSelection() <= 0 else unde})
            f = lambda p: po.transfer(s.src.id, s.ed.id, L, opt, p)
        J = lucreaza(s, 'Aduc', f)
        if live:
            s.sec.schimbat(s)
        elif not nou:
            s.sec.deschide(s.ed.id, pastreaza=True)
        s.nimic()
        arata_lista(s, 'Rezultat', [x.strip() for x in J if x.strip()])
        if s.src and s.kr is False:
            s.info = (s.info[0], po.Info(s.ed.id))


class Verificare(Pagina):
    def __init__(s, parinte, sec):
        super().__init__(parinte, sec)
        L = [('Verifică setul', s.verifica)]
        s.V = []
        if sec.fel == 'kronos':
            L.append(('Sunete prea tari, care pot distorsiona', s.tari))
        if sec.fel == 'pa':
            L += [('Raport pe sample-uri', s.raport), ('Scoate sample-urile nefolosite…', s.curata)]
        h = wx.WrapSizer(wx.HORIZONTAL)
        for t, f in L:
            x = wx.Button(s, label=t)
            x.Bind(wx.EVT_BUTTON, lambda e, f=f: s.sigur(f))
            h.Add(x, 0, wx.ALL, 5)
        s.b.Add(h)
        s.l = eticheta(s, s.b, 'Rezultat:', lambda: wx.ListBox(s), 1)
        s.taste[s.l] = {(0, wx.WXK_RETURN): s.du_te}

    def goleste(s):
        super().goleste()
        s.V = []
        s.l.Clear()

    def tari(s):
        V = lucreaza(s, 'Verific volumele', lambda p: s.ed.prea_tari())
        s.pune(['%s, %s %s %03d: %s. Prea tare cu vreo %d dB' % (s.ed.nume(*x[1:4]), 'combi' if x[1] == 'combi' else 'program', x[2].replace('-', ''), x[3], x[4], round(x[0])) for x in V] or ['Niciun sunet prea tare.'])
        s.V = [x[1:4] for x in V]
        spune('%d sunete pot distorsiona. Enter te duce la sunet' % len(V) if V else 'Niciun sunet prea tare')

    def du_te(s):
        i = s.l.GetSelection()
        if 0 <= i < len(s.V):
            s.sec.du_te(*s.V[i])

    def pune(s, L):
        s.V = []
        s.l.Set([x.strip() for x in L if x.strip()] or ['Totul e în regulă.'])
        s.l.SetSelection(0)
        s.l.SetFocus()

    def _salvat(s):
        return not s.ed.modificat or s.sec.intreaba_salvare('Verific ce e pe disc. Salvez întâi?', obligatoriu=True)

    def verifica(s):
        if s.sec.fel == 'kronos':
            s.pune(lucreaza(s, 'Verific', lambda p: s.ed.verifica()))
        elif s._salvat():
            s.pune(lucreaza(s, 'Verific', lambda p: po.verifica(s.ed.cale)))

    def raport(s):
        if s._salvat():
            s.pune(lucreaza(s, 'Fac raportul', lambda p: po.raport(s.ed.cale)))

    def curata(s):
        if not s._salvat():
            return
        n = s.sec.cere_nume_nou()
        if n:
            s.pune(lucreaza(s, 'Curăț', lambda p: po.curatenie(s.ed.cale, [], dict(in_loc=False, nou=n), p)))
