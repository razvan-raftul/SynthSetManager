"""Fereastra care face un program sau un combi de Kronos din WAV-uri (Ctrl+N în Sample-uri)."""
import os
import wx
import kronos_edit as ke, kronos_lib as kl, kronos_wav as kw
from comun import *
from comun import A, C, S
from imparte import cere_nota
from pagini import alege_sunet, liber_kronos


def din_clipboard():
    d, L = wx.FileDataObject(), []
    if wx.TheClipboard.Open():
        try:
            if wx.TheClipboard.GetData(d):
                L = d.GetFilenames()
        finally:
            wx.TheClipboard.Close()
    return L


def doar_wav(L):
    """WAV-urile din fișierele și folderele date."""
    out = []
    for p in L:
        if os.path.isdir(p):
            out += sorted((os.path.join(p, f) for f in os.listdir(p) if f.lower().endswith('.wav')), key=str.lower)
        elif p.lower().endswith('.wav'):
            out.append(p)
    return out


class DinWav(Fereastra):
    def __init__(s, sec):
        super().__init__(sec.cadru, 'Program sau combi din WAV-uri', (640, 620))
        s.sec, s.ed, s.W, s.model, s.numit, s.facut = sec, sec.ed, [], None, '', None
        s.l = eticheta(s, s.b, 'WAV-uri:', lambda: Lista(s, [('Nume', 300), ('Nota', 130), ('Cât', 130)]), 1)
        h = wx.WrapSizer(wx.HORIZONTAL)
        for t, f in (('Adaugă WAV-uri…', s.adauga), ('Adaugă un folder…', s.folder), ('Schimbă nota', s.nota), ('Ascultă', s.canta), ('Scoate din listă', s.scoate)):
            x = wx.Button(s, label=t)
            x.Bind(wx.EVT_BUTTON, lambda e, f=f: s.sigur(f))
            h.Add(x, 0, wx.ALL, 3)
        s.b.Add(h)
        s.fel = eticheta(s, s.b, 'Ce fac:', lambda: wx.Choice(s, choices=kw.FELURI))
        s.fel.SetSelection(0)
        s.fel.Bind(wx.EVT_CHOICE, lambda e: s.alt_fel())
        s.nume = eticheta(s, s.b, 'Numele:', lambda: wx.TextCtrl(s))
        B = kw.banci_bune(s.ed)
        s.banca = eticheta(s, s.b, 'Programele merg în banca:', lambda: wx.Choice(s, choices=B))
        if B:
            s.banca.SetSelection(0)
        s.bm = wx.Button(s, label='Model: niciunul, pornesc de la un program gol')
        s.bm.Bind(wx.EVT_BUTTON, lambda e: s.sigur(s.alege_model))
        s.b.Add(s.bm, 0, wx.ALL, 6)
        s.total = eticheta(s, s.b, 'Memorie:', lambda: wx.TextCtrl(s, style=wx.TE_READONLY, value='Niciun WAV'))
        s.butoane(('Fă sunetul', lambda: s.sigur(s.fa)), ('Renunță', None))
        s.Bind(wx.EVT_CHAR_HOOK, s.tasta)
        s.l.SetFocus()

    def sigur(s, f):
        try:
            f()
        except Exception as e:
            eroare(s, e)

    def tasta(s, e):
        if wx.Window.FindFocus() is s.l:
            f = {(0, wx.WXK_F1): s.f1, (C, ord('N')): s.adauga, (C, ord('V')): s.lipeste, (C, ord('A')): lambda: s.l.alege(list(range(len(s.W)))), (0, wx.WXK_F2): s.nota, (0, wx.WXK_RETURN): s.nota,
                 (0, wx.WXK_NUMPAD_ENTER): s.nota, (0, wx.WXK_SPACE): s.canta, (0, wx.WXK_DELETE): s.scoate, (0, wx.WXK_NUMPAD_DELETE): s.scoate}.get((e.GetModifiers(), e.GetKeyCode()))
            if f:
                return s.sigur(f)
        e.Skip()

    sectiune_ajutor = 'wav'

    def f1(s):
        import ajutor
        ajutor.ajutorul_listei(s, 'WAV-uri', [('Adaugă WAV-uri', 'Ctrl+N'), ('Lipește WAV-urile sau folderul copiat', 'Ctrl+V'), ('Alege tot', 'Ctrl+A'), ('Schimbă nota', 'F2'), ('Ascultă', 'Spațiu'), ('Scoate din listă', 'Delete')])

    # --- lista
    def adauga(s):
        d = wx.FileDialog(s, 'Alege WAV-urile', wildcard='WAV (*.wav)|*.wav', style=wx.FD_OPEN | wx.FD_FILE_MUST_EXIST | wx.FD_MULTIPLE)
        L = d.GetPaths() if d.ShowModal() == wx.ID_OK else []
        d.Destroy()
        s.pune(L)

    def folder(s):
        d = wx.DirDialog(s, 'Alege folderul cu WAV-uri', style=wx.DD_DIR_MUST_EXIST)
        L = [d.GetPath()] if d.ShowModal() == wx.ID_OK else []
        d.Destroy()
        if L and not doar_wav(L):
            raise ValueError('Folderul nu are WAV-uri.')
        s.pune(L)

    def lipeste(s):
        L = din_clipboard()
        if not doar_wav(L):
            raise ValueError('Nu ai copiat niciun WAV.')
        s.pune(L)

    def pune(s, L):
        L = [p for p in doar_wav(L) if p not in {w.cale for w in s.W}]
        if not L:
            return
        if len(s.W) + len(L) > 128:
            raise ValueError('Cel mult 128 de WAV-uri deodată.')
        rele, N = [], []

        def f(p):
            for k, x in enumerate(L):
                p(k * 100 // len(L))
                try:
                    N.append(kw.Wav(x))
                except (ValueError, OSError) as e:
                    rele.append('%s: %s' % (os.path.basename(x), e))
        lucreaza(s, 'Citesc WAV-urile', f)
        s.W += N
        s.aseaza()
        auto = s.W and (s.W[0].nume if len(s.W) == 1 else os.path.basename(os.path.dirname(s.W[0].cale)))
        if auto and s.nume.GetValue() == s.numit:
            s.numit = ke.ascii_nume(auto, 24)
            s.nume.SetValue(s.numit)
        s.arata_lista()
        s.l.SetFocus()
        ghicite = [w.nume for w in N if not w.sigur]
        t = '%d WAV-uri' % len(s.W) if len(s.W) != 1 else 'Un WAV'
        if ghicite and s.fel.GetSelection() != kw.TOBE:
            t += '. La %d nu mi-am dat seama ce notă e, am pus Do 4. Verifică-le' % len(ghicite) if len(ghicite) > 1 else '. La %s nu mi-am dat seama ce notă e, am pus Do 4. Verifică' % ghicite[0]
        spune(t)
        if rele:
            arata_lista(s, 'Nu le-am putut citi', rele)

    def aseaza(s):
        """Clapa fiecăruia: la tobe la rând, de la Do 2; altfel nota lui."""
        tobe = s.fel.GetSelection() == kw.TOBE
        luate = {w.clapa for w in s.W if tobe and getattr(w, 'pe_toba', False)}
        n = 36 if len(s.W) <= 92 else 0
        for w in s.W:
            if not tobe:
                w.clapa, w.pe_toba = w.nota, False
            elif not getattr(w, 'pe_toba', False):
                while n in luate:
                    n += 1
                w.clapa, w.pe_toba = n, True
                luate.add(n)

    def alt_fel(s):
        s.aseaza()
        s.arata_lista()

    def arata_lista(s, focus=None):
        s.l.pune([(w.nume, ke.nota(w.clapa) + ('' if w.sigur or s.fel.GetSelection() == kw.TOBE else ', nesigur'), '%s secunde%s' % (('%.1f' % (len(w.y) / w.rata)).replace('.', ','), ', buclă' if w.bucla else '')) for w in s.W], focus)
        t = sum(w.octeti for w in s.W)
        v = kl.mb(t) if s.W else 'Niciun WAV'
        if s.W and liber_kronos():
            r = liber_kronos() - sum(x[2] for x in s.ed.sampleuri()) - t
            v += ', rămân liberi %s' % kl.mb(r) if r >= 0 else ', nu încap: lipsesc %s' % kl.mb(-r)
        s.total.SetValue(v)

    def _ales(s):
        i = s.l.GetFocusedItem()
        if not 0 <= i < len(s.W):
            raise ValueError('Adaugă întâi un WAV.')
        return i

    def nota(s):
        i = s._ales()
        w = s.W[i]
        n = cere_nota(s, s.sec.cadru, max(1, w.clapa), 'Nota lui ' + w.nume, 'Nota WAV-ului. ')
        if n:
            w.clapa = n
            if s.fel.GetSelection() != kw.TOBE:
                w.nota, w.sigur = n, True
            s.arata_lista(i)
        s.l.SetFocus()

    def canta(s):
        asculta(s.W[s._ales()].asculta())

    def scoate(s):
        s._ales()
        L = set(s.l.alese())
        s.W = [w for i, w in enumerate(s.W) if i not in L]
        s.arata_lista(min(min(L), max(0, len(s.W) - 1)))
        spune('Scos' if s.W else 'Lista e goală')

    # --- sunetul
    def alege_model(s):
        m = alege_sunet(s, s.ed, ('prog',), 'Programul de la care iau efectele și reglajele')
        s.model = m
        s.bm.SetLabel('Model: ' + s.ed.nume(*m) if m else 'Model: niciunul, pornesc de la un program gol')
        s.bm.SetFocus()

    def fa(s):
        if s.banca.GetSelection() < 0:
            raise ValueError('Setul nu are nicio bancă user de programe HD-1.')
        a = s.W, s.fel.GetSelection(), s.nume.GetValue(), s.banca.GetStringSelection(), s.model
        s.facut = kw.fa(s.ed, *a)
        taci()
        s.EndModal(wx.ID_OK)


def din_wav(sec):
    if not sec.ed:
        raise ValueError('Deschide întâi un set de Kronos.')
    if sec.live:
        raise ValueError('Ești în Kronos Live. Sample-uri noi nu intră prin cablu. Ieși cu Control K și fă sunetul în set.')
    d = DinWav(sec)
    d.arata()
    if not d.facut:
        return
    (tip, b, i), L = d.facut
    sec.schimbat()
    sec.du_te(tip, b, i)
    anunt(sec, '%s e gata, în %s %03d%s. Salvezi cu Control S. Ca să-l auzi pe orgă, pui setul pe stick și îl încarci din Disk, pentru că sample-urile noi nu trec prin cablu.' % (
        sec.ed.nume(tip, b, i), b.replace('-', ''), i, '' if len(L) == 1 else ', și programele lui sunt de la %s %03d' % (L[0][0].replace('-', ''), L[0][1]) if tip == 'combi' else ', urmat de celelalte, %d programe cu totul' % len(L)))
