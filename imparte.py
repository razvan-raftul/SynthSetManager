"""Împarte clapele: un sunet la stânga, altul la dreapta, într-un combi nou (Ctrl+Shift+N)."""
import wx
import kronos_edit as ke
from comun import *
from pagini import alege_sunet


def cere_nota(parinte, cadru, acum=60, titlu='Unde se despart clapele', ce='Prima notă din dreapta. '):
    """O notă (de obicei cea de la care începe partea dreaptă): apăsată pe Kronos, sau aleasă din listă. None dacă renunță."""
    k = cadru.cauta_kronos()
    d = Fereastra(parinte, titlu, (460, 420))
    text = ce + ('Apeși clapa pe orgă, sau o alegi din listă și dai Enter:' if k and k.i else 'O alegi din listă și dai Enter:')
    l = eticheta(d, d.b, text, lambda: wx.ListBox(d, choices=[ke.nota(n) for n in range(1, 128)]), 1)
    l.SetSelection(acum - 1)
    r = []

    def gata(n=None):
        if not r and d and d.IsModal():
            r.append(l.GetSelection() + 1 if n is None else n)
            d.EndModal(wx.ID_OK)

    def tasta(e):
        if e.GetKeyCode() in (wx.WXK_RETURN, wx.WXK_NUMPAD_ENTER) and wx.Window.FindFocus() is l:
            return gata()
        e.Skip()

    def clapa(m):               # din firul MIDI
        if m[0] & 0xF0 == 0x90 and len(m) > 2 and m[2] and m[1]:
            wx.CallAfter(gata, m[1])
    d.Bind(wx.EVT_CHAR_HOOK, tasta)
    l.Bind(wx.EVT_LISTBOX_DCLICK, lambda e: gata())
    d.butoane(('Alege', gata), ('Renunță', None))
    l.SetFocus()
    vechi = k.clape if k else None
    if k:
        k.clape = clapa
    try:
        d.arata()
    finally:
        if k:
            k.clape = vechi
    return r[0] if r else None


def loc_liber(ed, banca, i):
    """Locul de sub cursor dacă e gol, altfel primul gol din bancă, altfel din oricare."""
    if banca and ed.e_gol('combi', banca, i):
        return banca, i
    for b in ([banca] if banca else []) + [x for x in ed.p.combi_banks() if x != banca]:
        for k in range(ed.locuri('combi', b)):
            if ed.e_gol('combi', b, k):
                return b, k
    raise ValueError('Nu mai e niciun loc gol de combi. Șterge unul de care nu ai nevoie.')


def imparte(cadru):
    x = cadru.sectiuni[0]
    ed = x.ed
    if not ed:
        raise ValueError('Deschide întâi un set de Kronos.')
    lista = x.pagini[0] if x.nb.GetSelection() == 0 else None
    stg = alege_sunet(x, ed, ('combi', 'prog'), 'Sunetul din stânga')
    dr = stg and alege_sunet(x, ed, ('combi', 'prog'), 'Sunetul din dreapta')
    n = dr and cere_nota(x, cadru)
    if not n:
        return
    t = cere_text(x, 'De la %s în sus cântă %s. Numele combi-ului:' % (ke.nota(n), ed.nume(*dr).strip()), ' + '.join(ed.nume(*v).strip()[:10].strip() for v in (stg, dr)))
    if t is None:
        return
    p = x.pagini[1]
    b, i = loc_liber(ed, p.banca if p.B and not p.veche else None, max(0, p.l.GetFocusedItem()))
    incap = ed.combi_impartit(b, i, t, stg, dr, n, cadru.canal_kronos())
    x.schimbat()
    unde = '%s %03d' % (b.replace('-', ''), i)
    if lista:
        L = lista.L
        k = ed.ultimul(L) + 1
        if k < ke.SLOTURI and intreaba(x, '%s e gata, în %s. Îl pun și în set list-ul %s, pe slotul %d?' % (ed.nume('combi', b, i), unde, ed.lista_nume(L) or L, k), 'Pune-l', 'Nu'):
            ed.insereaza(L, k, [ed.rec_pentru('combi', b, i)])
            x.schimbat()
            x.arata()
            lista.du_te_slot(L, k)
        else:
            lista = None
    if not lista:
        x.nb.SetSelection(1)
        p.du_te(b, i)
    anunt(x, '%s e gata, în %s. Stânga cântă până la %s, dreapta de la %s.%s%s' % (
        ed.nume('combi', b, i), unde, ke.nota(n - 1), ke.nota(n),
        '' if incap else ' Efectele sunetului din stânga nu au mai avut loc, folosește reverb-ul și delay-ul celui din dreapta.',
        '' if x.live else ' Pe orgă îl trimiți cu Control Shift W.'))
