"""Tabul Favorite (Kronos): sloturi și sunete legate de o tastă aleasă de el. Și semnul de pe Backspace.

Un favorit ține numele și locul. Dacă în setul deschis sunetul s-a mutat, se caută după nume."""
import wx
import kronos_edit as ke
from comun import *
from comun import A, C, S

FARA = {wx.WXK_TAB: 'Tab', wx.WXK_RETURN: 'Enter', wx.WXK_NUMPAD_ENTER: 'Enter', wx.WXK_UP: 'Sus', wx.WXK_DOWN: 'Jos', wx.WXK_LEFT: 'Stânga', wx.WXK_RIGHT: 'Dreapta'}
NUME = {wx.WXK_SPACE: 'Spațiu', wx.WXK_BACK: 'Backspace', wx.WXK_DELETE: 'Delete', wx.WXK_INSERT: 'Insert', wx.WXK_HOME: 'Home', wx.WXK_END: 'End',
        wx.WXK_PAGEUP: 'Page Up', wx.WXK_PAGEDOWN: 'Page Down', wx.WXK_PAUSE: 'Pause', wx.WXK_NUMPAD_ADD: 'Plus din dreapta', wx.WXK_NUMPAD_SUBTRACT: 'Minus din dreapta',
        wx.WXK_NUMPAD_MULTIPLY: 'Stea din dreapta', wx.WXK_NUMPAD_DIVIDE: 'Slash din dreapta', wx.WXK_NUMPAD_DECIMAL: 'Punct din dreapta',
        ord('.'): 'Punct', ord(','): 'Virgulă', ord(';'): 'Punct și virgulă', ord("'"): 'Apostrof', ord('/'): 'Slash', ord('\\'): 'Backslash', ord('`'): 'Accent',
        ord('-'): 'Minus', ord('='): 'Egal', ord('['): 'Paranteză pătrată deschisă', ord(']'): 'Paranteză pătrată închisă', **FARA}
NUME.update({wx.WXK_F1 + k: 'F%d' % (k + 1) for k in range(24)})
NUME.update({wx.WXK_NUMPAD0 + k: '%d din dreapta' % k for k in range(10)})
FURI = {wx.WXK_F1 + k for k in range(24)}
MODIF = {wx.WXK_SHIFT, wx.WXK_CONTROL, wx.WXK_ALT, wx.WXK_WINDOWS_LEFT, wx.WXK_WINDOWS_RIGHT, wx.WXK_CAPITAL, wx.WXK_NUMLOCK, wx.WXK_SCROLL, wx.WXK_RAW_CONTROL, 0}


DOAR_AICI = ', care merge doar în tabul Favorite'


def nume_tasta(t):
    mod, cod = t
    return ''.join(n + '+' for m, n in ((C, 'Ctrl'), (A, 'Alt'), (S, 'Shift')) if mod & m) + (NUME.get(cod) or (chr(cod) if 32 < cod < 0x3000 else 'tasta %d' % cod))


def eticheta_sunet(ed, v):
    """Numele locului, sau None dacă e gol ori nu există."""
    tip, b, i = v
    if tip == 'lista':
        return None if b >= ed.nr_liste or ed.slot_gol(b, i) else ed.slot_nume(b, i)
    return None if b not in (ed.p.pidx if tip == 'prog' else ed.p.cidx) or i >= ed.locuri(tip, b) or ed.e_gol(tip, b, i) else ed.nume(tip, b, i)


def gaseste(ed, f):
    """Unde e favoritul în setul deschis: pe locul lui, sau oriunde e același nume. None dacă nu e."""
    v = tuple(f['loc'])
    if eticheta_sunet(ed, v) == f['nume']:
        return v
    if v[0] == 'lista':
        L = [(L, i) for L in range(ed.nr_liste) for i in range(ke.SLOTURI) if not ed.slot_gol(L, i) and ed.slot_nume(L, i) == f['nume']]
        return ('lista',) + min(L, key=lambda x: (x[0] != v[1], abs(x[1] - v[2]))) if L else None
    return next((x for x in ed.cauta(f['nume'], (v[0],)) if ed.nume(*x) == f['nume']), None)


def unde(ed, v):
    return '%s, slotul %d' % (ed.lista_nume(v[1]) or 'set list-ul %d' % v[1], v[2]) if v[0] == 'lista' else '%s %s %03d' % ('combi' if v[0] == 'combi' else 'program', v[1].replace('-', ''), v[2])


def cere_tasta(parinte, nume, cadru, propriu=None):
    """Fereastra care prinde orice tastă. Întoarce (modificatori, cod), sau None. Dacă e luată, întreabă."""
    while True:
        d = Fereastra(parinte, 'Apasă tasta pentru ' + nume, (460, 160))
        t = wx.TextCtrl(d, value='Apasă tasta sau combinația. Escape renunță.', style=wx.TE_READONLY)
        d.b.Add(t, 0, wx.EXPAND | wx.ALL, 12)
        r = []

        def prinde(e):
            c = e.GetKeyCode()
            m = e.GetModifiers() & (A | C | S)
            if c in MODIF:
                return
            if c != wx.WXK_ESCAPE:
                r.append((m, c))
            d.EndModal(wx.ID_OK)
        d.Bind(wx.EVT_CHAR_HOOK, prinde)
        t.SetFocus()
        d.ShowModal()
        d.Destroy()
        if not r:
            return None
        k = r[0]
        n = nume_tasta(k)
        if k[1] in FURI:
            wx.MessageBox('Tastele F rămân pentru comă, transpunere, timbre și efecte. Alege altă tastă.', TITLU, wx.OK, parinte)
            continue
        alt = next((f for f in SETARI.get('favorite', []) if tuple(f['tasta'] or ()) == k and f is not propriu), None)
        ce = 'Tasta %s e deja la favoritul %s.' % (n, alt['nume']) if alt else ''
        if not ce and k[1] not in FARA:         # Tab, Enter și săgețile merg doar în tabul Favorite, în rest umbli cu ele
            x = cadru.ce_face_tasta(k)
            ce = 'Tasta %s face deja altceva în aplicație: %s.' % (n, x) if x else ''
        if ce and not intreaba(parinte, ce + ' O iau pentru %s?' % nume, 'Suprascrie', 'Renunță'):
            return None
        if alt:
            alt['tasta'] = None
        return k


def pune(parinte, cadru, ed, v):
    """Pune la Favorite: cere tasta și ține minte."""
    nume = eticheta_sunet(ed, v)
    if not nume:
        raise ValueError('Locul e gol.')
    F = SETARI.setdefault('favorite', [])
    f = next((x for x in F if x['nume'] == nume and x['loc'][0] == v[0]), None)
    k = cere_tasta(parinte, nume, cadru, f)
    if not k:
        spune('Nu am pus nimic la Favorite')
        return
    if f:
        f.update(loc=list(v), tasta=list(k))
    else:
        F.append(dict(nume=nume, loc=list(v), tasta=list(k)))
    scrie_setari()
    spune('%s e la Favorite, pe %s%s' % (nume, nume_tasta(k), DOAR_AICI if k[1] in FARA else ''))


class Favorite(Pagina):
    def __init__(s, parinte, sec):
        super().__init__(parinte, sec)
        s.l = eticheta(s, s.b, 'Favorite:', lambda: ListaSimpla(s, multi=False), 1)
        s.comenzi(s.l, [('Treci pe el', 'Enter', (0, wx.WXK_RETURN), s.treci),
                        ('Schimbă tasta…', 'F2', (0, wx.WXK_F2), s.tasta),
                        ('Adaugă sunetul care cântă acum pe orgă…', 'Ctrl+N', (C, ord('N')), s.adauga),
                        ('Mută în sus', 'Alt+Sus', (A, wx.WXK_UP), lambda: s.pas(-1)),
                        ('Mută în jos', 'Alt+Jos', (A, wx.WXK_DOWN), lambda: s.pas(1)),
                        ('Scoate de la Favorite', 'Delete', (0, wx.WXK_DELETE), s.scoate)],
                  ('Treci pe el', 'Schimbă tasta…', 'Adaugă sunetul care cântă acum pe orgă…', 'Scoate de la Favorite'))

        s.taste[s.l][(0, wx.WXK_ESCAPE)] = s.iesi

    def iesi(s):
        """Escape: în Set list-uri, la sloturi."""
        s.sec.nb.SetSelection(0)
        p = s.sec.pagini[0]
        p.arata()
        (p.l if p.l.GetItemCount() else p.a).SetFocus()

    @property
    def F(s):
        return SETARI.setdefault('favorite', [])

    def arata(s):
        s.veche = True          # se poate schimba și din alte taburi
        super().arata()

    def goleste(s):
        super().goleste()
        s.l.DeleteAllItems()

    def reincarca(s, focus=None):
        R = []
        for f in s.F:
            v = gaseste(s.ed, f)
            R.append(('%s: %s, %s' % (nume_tasta(tuple(f['tasta'])) if f['tasta'] else 'fără tastă', f['nume'], unde(s.ed, v) if v else 'nu e în setul deschis'),))
        s.l.pune(R or [('Niciun favorit. Pe un slot, din comenzile lui, alegi Pune la Favorite.',)], max(0, s.l.GetFocusedItem()) if focus is None else focus)

    def ales(s):
        i = max(0, s.l.GetFocusedItem())
        if i >= len(s.F):
            raise ValueError('Nu ai niciun favorit încă.')
        return i

    def treci(s):
        s.sec.cadru.la_favorit(s.F[s.ales()])

    def tasta(s):
        i = s.ales()
        k = cere_tasta(s, s.F[i]['nume'], s.sec.cadru, s.F[i])
        if k:
            s.F[i]['tasta'] = list(k)
            scrie_setari()
            s.reincarca(i)
            spune(nume_tasta(k) + (DOAR_AICI if k[1] in FARA else ''))

    def adauga(s):
        v = s.sec.cadru.acum
        if not v:
            raise ValueError('Nu știu ce cântă acum. Alege o dată sunetul pe orgă sau în aplicație, apoi încearcă din nou.')
        pune(s, s.sec.cadru, s.ed, v)
        s.reincarca(len(s.F) - 1)

    def pas(s, d):
        i = s.ales()
        if 0 <= i + d < len(s.F):
            s.F.insert(i + d, s.F.pop(i))
            scrie_setari()
            s.reincarca(i + d)

    def scoate(s):
        i = s.ales()
        n = s.F.pop(i)['nume']
        scrie_setari()
        s.reincarca(min(i, max(0, len(s.F) - 1)))
        spune('%s nu mai e la Favorite' % n)
