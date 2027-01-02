"""Din Kronos în calculator (Ctrl+Shift+W): bifezi ce aduce, iar aplicația face un set nou în folderul ei din Documente."""
import os
import wx
import kronos_canta as kc, kronos_edit as ke
from comun import *

CE = [('prog', 'Programele'), ('combi', 'Combi-urile'), ('lista', 'Set list-urile'), ('truse', 'Trusele de tobe și wave sequence-urile'), ('global', 'Setările din Global'),
      ('sample', 'Sample-urile, copiate din setul de pe laptop, pentru că prin cablu nu vin')]
SUNETE = 'Înregistrează și sunetele din fabrică și EXi, pentru cântat pe laptop. Ține mult'


class Ce(Fereastra):
    sectiune_ajutor = 'k_trimite'

    def __init__(s, parinte, nume, folder):
        super().__init__(parinte, 'Din Kronos în calculator', (560, 420))
        s.folder = folder
        s.n = eticheta(s, s.b, 'Din Kronos în calculator. Numele setului nou:', lambda: wx.TextCtrl(s, value=nume))
        s.c = {}
        for k, t in CE + [('sunete', SUNETE)]:
            s.c[k] = wx.CheckBox(s, label=t)
            s.c[k].SetValue(k != 'sunete')
            s.b.Add(s.c[k], 0, wx.ALL, 6)
        s.butoane(('Adu', s.gata), ('Renunță', None))
        s.Bind(wx.EVT_CHAR_HOOK, s._tasta)
        s.v = None
        s.n.SetFocus()

    def _tasta(s, e):
        if e.GetKeyCode() in (wx.WXK_RETURN, wx.WXK_NUMPAD_ENTER) and not isinstance(wx.Window.FindFocus(), wx.Button):
            s.gata()
        else:
            e.Skip()

    def gata(s):
        t = nume_folder(s.n.GetValue())
        ce = [k for k, c in s.c.items() if c.GetValue()]
        try:
            if not t:
                raise ValueError('Scrie numele setului.')
            if not [k for k in ce if k not in ('sample', 'sunete')]:
                raise ValueError('Bifează măcar un lucru de adus din Kronos.')
            cale = os.path.join(s.folder, t)
            if os.path.exists(cale):
                raise ValueError('Există deja %s. Scrie alt nume.' % t)
        except ValueError as x:
            eroare(s, x)
            return
        s.v = cale, ce
        s.EndModal(wx.ID_OK)

    def cere(s):
        s.ShowModal()
        v = s.v
        s.Destroy()
        return v


def lipsesc(ed):
    """Programele puse în set list-uri (direct sau prin combi-uri) care n-au sample-uri în set și nu-s înregistrate încă."""
    import fabrica
    S, vazut, out = {}, set(), []
    for L in range(min(128, ed.nr_liste)):
        for i in range(ke.SLOTURI):
            t = None if ed.slot_gol(L, i) else ed.slot_tinta(L, i)
            if not t or t[1] not in (ed.p.pidx if t[0] == 'prog' else ed.p.cidx) or ed.e_gol(*t):
                continue
            for x in [t[1:]] if t[0] == 'prog' else [(b, n) for _, b, n in ed.timbre(*t[1:])]:
                S[x] = None
    for b, i in S:
        if b not in ed.p.pidx or ed.e_gol('prog', b, i):
            continue
        P = kc.Program(ed, b, i)
        if P.cheie in vazut or not (P.exi or P.mod not in (0, 1)) and P.zone() or os.path.exists(fabrica.cale(P.cheie)):
            continue
        vazut.add(P.cheie)
        out.append(P)
    return out


def ia_sunetele(sec, sid):
    """Înregistrează sunetele care nu sunt în set. Ce s-a luat rămâne, deci se poate opri și continua altă dată."""
    import fabrica as fa
    ed, k = ke.Editor(sid), sec.cadru.kronos
    L = lipsesc(ed)
    if not L:
        return spune('Toate sunetele din set list-uri sunt deja înregistrate')
    if not k:
        raise ValueError('Kronos-ul nu mai e legat.')
    t = max(1, round(sum(74 if P.tobe else 57 for P in L) / 60))
    if not intreaba(sec, 'Înregistrez %s din set list-uri. Leagă sunetul din ieșirea Kronos-ului în intrarea laptopului. Ține cam %s. Escape oprește, iar ce s-a luat până atunci rămâne.' % (
            'un sunet' if len(L) == 1 else '%d sunete' % len(L), 'un minut' if t == 1 else '%d minute' % t), 'Începe', 'Renunță'):
        return
    P, stop = {p.cheie: p for p in L}, {}

    def f(p):
        m = fa.Microfoane()
        try:
            return fa.ia_toate(fa.Luare([('Kronos', k.o)], m, lambda c: k.trimite('prog', P[c].b, P[c].i), k.canal, lambda: 'da' in stop), [(p.cheie, p.tobe) for p in L], p)
        finally:
            m.inchide()
    try:
        n = lucreaza(sec.cadru, 'Iau sunetele', f, stop)
    except Exception as x:
        return eroare(sec, x)
    spune('Un sunet luat' if n == 1 else '%d sunete luate' % n)
