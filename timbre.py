"""Timbrele unui combi de Kronos: mut, volum, transpunere, solo, mutări. Se deschide cu Enter pe un combi sau cu F7."""
import wx
import kronos_edit as ke, kronos_lib as kl
from comun import *
from comun import A, C, S

NOTE = ['Do', 'Do diez', 'Re', 'Re diez', 'Mi', 'Fa', 'Fa diez', 'Sol', 'Sol diez', 'La', 'La diez', 'Si']
STARI = ['Oprit', 'Pornit', 'Pornit și trimis afară prin MIDI', 'Doar afară prin MIDI', 'Doar afară prin MIDI, cu bancă']
TASTE = [('Editează timbrul…', 'Enter', (0, wx.WXK_RETURN), 'editeaza'),
         ('Mut sau cu sunet', 'M', (0, ord('M')), 'mut'),
         ('Solo: se aude doar el', 'S', (0, ord('S')), 'pune_solo'),
         ('Volum mai mare', 'Dreapta', (0, wx.WXK_RIGHT), lambda s: s.volum(1)),
         ('Volum mai mic', 'Stânga', (0, wx.WXK_LEFT), lambda s: s.volum(-1)),
         ('Volum mai mare cu 10', 'Ctrl+Dreapta', (C, wx.WXK_RIGHT), lambda s: s.volum(10)),
         ('Volum mai mic cu 10', 'Ctrl+Stânga', (C, wx.WXK_LEFT), lambda s: s.volum(-10)),
         ('Scrie volumul…', 'V', (0, ord('V')), 'scrie_volum'),
         ('Un semiton mai sus', 'Shift+Dreapta', (S, wx.WXK_RIGHT), lambda s: s.transpune(1)),
         ('Un semiton mai jos', 'Shift+Stânga', (S, wx.WXK_LEFT), lambda s: s.transpune(-1)),
         ('O octavă mai sus', 'Ctrl+Shift+Dreapta', (C | S, wx.WXK_RIGHT), lambda s: s.transpune(12)),
         ('O octavă mai jos', 'Ctrl+Shift+Stânga', (C | S, wx.WXK_LEFT), lambda s: s.transpune(-12)),
         ('Efectele timbrului…', 'E', (0, ord('E')), 'efecte'),
         ('Ribbon-ul: pe ce timbre merge și ce face…', 'B', (0, ord('B')), 'ribbon'),
         ('Oscilatoarele programului', 'Ctrl+T', (C, ord('T')), 'oscilatoare'),
         ('Alt program…', 'P', (0, ord('P')), 'alt'),
         ('Oprit sau pornit', 'O', (0, ord('O')), 'oprit'),
         ('Mută în sus', 'Alt+Sus', (A, wx.WXK_UP), lambda s: s.pas(-1)),
         ('Mută în jos', 'Alt+Jos', (A, wx.WXK_DOWN), lambda s: s.pas(1)),
         ('Taie', 'Ctrl+X', (C, ord('X')), lambda s: s.tine(True)),
         ('Copiază', 'Ctrl+C', (C, ord('C')), lambda s: s.tine(False)),
         ('Lipește', 'Ctrl+V', (C, ord('V')), 'lipeste'),
         ('Anulează', 'Ctrl+Z', (C, ord('Z')), lambda s: s.istoric(False)),
         ('Refă', 'Ctrl+Y', (C, ord('Y')), lambda s: s.istoric(True)),
         ('Spune banca programului', 'F3', (0, wx.WXK_F3), 'f3'),
         ('Spune tot despre timbru', 'F4', (0, wx.WXK_F4), 'f4'),
         ('Sample-urile programului', 'Ctrl+Enter', (C, wx.WXK_RETURN), 'zone')]


def nota(n):
    return '%s %d' % (NOTE[n % 12], n // 12 - 1)


def pan(v):
    return 'la întâmplare' if v == 0 else 'centru' if v == 64 else 'stânga %d' % (64 - v) if v < 64 else 'dreapta %d' % (v - 64)


def semi(n):
    return 'normal' if not n else '%s %d' % ('plus' if n > 0 else 'minus', abs(n))


class Timbre(Fereastra):
    def __init__(s, parinte, cadru, ed, b, i, urmareste=False):
        super().__init__(parinte, 'Timbrele din ' + ed.nume('combi', b, i), (620, 520))
        s.cadru, s.ed, s.loc, s.urmareste = cadru, ed, (b, i), urmareste
        s.taste, s._ceas, s.solo, s.fara_sunet = {}, None, None, False
        s.l = eticheta(s, s.b, 'Timbre:', lambda: ListaSimpla(s, multi=False), 1)
        s.comenzi(s.l, [(t, sc, k, (lambda f=f: f(s)) if callable(f) else getattr(s, f)) for t, sc, k, f in TASTE],
                  ('Editează timbrul…', 'Alt program…', 'Sample-urile programului'))
        s.butoane(('Închide', None))
        s.l.Bind(wx.EVT_LIST_ITEM_FOCUSED, lambda e: (e.Skip(), s.randuri()))
        s.Bind(wx.EVT_CHAR_HOOK, s._tasta)
        s.l.Bind(wx.EVT_CHAR, s._litera)
        s.inceput = len(ed._istoric)
        s.leaga()
        s.randuri(0)
        s.l.SetFocus()

    sectiune_ajutor = 'k_timbre'
    comenzi, cu_f1, sigur, _tasta = Pagina.comenzi, Pagina.cu_f1, Pagina.sigur, Pagina._tasta

    def _litera(s, e):
        """Litera trimisă ca text (de alt program) nu trece prin EVT_CHAR_HOOK cu codul ei."""
        k = e.GetUnicodeKey()
        f = s.taste[s.l].get((0, k - 32 if 97 <= k <= 122 else k)) if not e.ControlDown() and not e.AltDown() and chr(k).isalpha() else None
        s.sigur(f) if f else e.Skip()

    def titlu(s):
        s.cadru.titlu()

    def arata(s):
        s.cadru.vie = s
        try:
            s.ShowModal()
        finally:
            s.cadru.vie = None
            s.solo = None
            s.suna()
            s.ed.sunat = None
        s.Destroy()

    # --- ce se aude pe Kronos
    def leaga(s):
        """Dacă pe Kronos cântă chiar combi-ul acesta, fiecare schimbare se aude pe loc."""
        k = s.cadru.cauta_kronos()
        try:
            s.canta = bool(k) and k.performanta() == ('combi',) + s.loc
            if s.canta:
                k.afla_modul()
        except Exception:
            s.canta = False
        s.trimis = s.octeti()

    def alt_sunet(s, v):
        """Ai schimbat sunetul pe Kronos cât fereastra e deschisă."""
        if s.urmareste and v[0] == 'combi' and v[1:] != s.loc and not s.ed.e_gol(*v):
            s.loc, s.inceput = v[1:], len(s.ed._istoric)
            s.SetTitle('Timbrele din ' + s.ed.nume(*v))
            s.randuri(s.t)
        s.canta, s.solo, s.fara_sunet, s.ed.sunat = v == ('combi',) + s.loc, None, False, None
        s.trimis = s.octeti()

    def octeti(s):
        """Cele 16 timbre așa cum trebuie să se audă: ca în combi, sau doar cel pus pe solo."""
        out = [bytearray(s.ed.timbru_octeti(*s.loc, t)) for t in range(16)]
        if s.solo is not None:
            for t, r in enumerate(out):
                r[34] = r[34] & 0x7F | (0 if t == s.solo else 0x80)
        return [bytes(r) for r in out]

    def suna(s):
        if s._ceas:
            s._ceas.Stop()
            s._ceas = None
        k, nou = s.cadru.kronos, s.octeti()
        if not k or not s.canta or nou == s.trimis:
            s.trimis = nou if not s.fara_sunet else s.trimis
            return True
        ok = False
        try:
            P = [(t, ke.timbru_diferente(a, b)) for t, (a, b) in enumerate(zip(s.trimis, nou)) if a != b]
            if k.mod == 'combi' and not k._slot and all(x is not None for _, x in P):
                for t, L in P:
                    k.timbru_param(t, L)
                ok = True
            elif not s.fara_sunet:
                def pune(c):
                    c[kl.TIMBRES:kl.TIMBRES + 16 * kl.TIMBRE_SIZE] = b''.join(nou)
                ok = k.pe_slot('combi', *s.loc, pune, doar_tampon=True)
        except Exception as e:
            if not isinstance(e, ValueError):
                noteaza_eroarea()
        if ok:
            s.trimis = nou
            s.cadru.bip()
        else:                       # orga nu primește schimbări la ce cântă: în Kronos Live se aude după ce sunetul se încarcă din nou
            s.fara_sunet, s.solo, s.ed.sunat = True, None, None
            if getattr(s.ed, 'live', False):
                s.ed.reincarca_sunetul()
        return ok

    def schimbat(s, spus=None, focus=None):
        if s.canta and not s.fara_sunet and getattr(s.ed, 'live', False):
            s.ed.sunat = ('combi',) + s.loc         # se aude deja: motorul nu mai reîncarcă sunetul după ce scrie
        s.cadru.set_schimbat()
        if s._ceas:
            s._ceas.Stop()
        s._ceas = wx.CallLater(80, s.suna)          # ținând apăsată săgeata, pleacă doar ultima valoare
        if focus is not None:
            s.randuri(focus)
        if spus:
            spune(spus)

    # --- lista
    @property
    def t(s):
        return max(0, s.l.GetFocusedItem())

    def rand(s, t):
        v = s.ed.timbru(*s.loc, t)
        r = '%d, %s' % (t + 1, s.program(v))
        if not v['stare']:
            return r + ', oprit'
        r += ', volum %d' % v['volum']
        if v['mut']:
            r += ', mut'
        if v['transpunere']:
            r += ', transpus ' + semi(v['transpunere'])
        if v['canal'] not in (16, s.cadru.canal_kronos()):
            r += ', canal %d' % (v['canal'] + 1)
        return r

    def program(s, v):
        b = kl.ID_PB.get(v['banca'])
        return (s.ed.nume('prog', b, v['program']) or 'gol') if b in s.ed.p.pidx else 'program GM %d' % v['program']

    def randuri(s, focus=None):
        """Rândul pe care stai se rescrie abia când pleci de pe el: altfel NVDA l-ar citi încă o dată după fiecare tastă."""
        R = [s.rand(t) for t in range(16)]
        if s.l.GetItemCount() != 16 or focus is not None:
            s.l.pune([(r,) for r in R], focus)
            return
        for t, r in enumerate(R):
            if t != s.t and s.l.GetString(t) != r:
                s.l.SetString(t, r)

    # --- comenzile
    def pune(s, eticheta, **v):
        s.ed.pune_camp(*s.loc, s.t, eticheta, **v)

    def val(s):
        return s.ed.timbru(*s.loc, s.t)

    def mut(s):
        v = s.val()
        s.pune('mut', mut=int(not v['mut']))
        s.schimbat('Cu sunet' if v['mut'] else 'Mut')

    def oprit(s):
        v = s.val()
        s.pune('pornirea timbrului', stare=0 if v['stare'] else 1)
        s.schimbat('Oprit' if v['stare'] else 'Pornit')

    def volum(s, d):
        v = max(0, min(127, s.val()['volum'] + d))
        s.pune('volumul timbrului', volum=v)
        s.schimbat('%d' % v)

    def scrie_volum(s):
        n = cere_numar(s, 'Volumul timbrului %d' % (s.t + 1), s.val()['volum'], 0, 127)
        if n is not None:
            s.pune('volumul timbrului', volum=n)
            s.schimbat('Volum %d' % n)

    def transpune(s, d):
        v = max(-60, min(60, s.val()['transpunere'] + d))
        s.pune('transpunerea timbrului', transpunere=v)
        s.schimbat(semi(v).capitalize())

    def pune_solo(s):
        if not s.canta or s.fara_sunet:
            raise ValueError('Solo merge doar cu Kronos-ul legat, pe combi-ul care cântă acum.')
        s.solo = None if s.solo == s.t else s.t
        pornit = s.solo is not None
        if not s.suna():
            raise ValueError('Kronos-ul nu primește solo în modul în care e acum. Alege combi-ul din Combi-uri și încearcă de acolo.')
        spune('Solo pe timbrul %d' % (s.t + 1) if pornit else 'Solo oprit')

    def alt(s):
        from pagini import alege_sunet
        v = alege_sunet(s, s.ed, ('prog',), 'Program pentru timbrul %d' % (s.t + 1))
        if v:
            s.ed.pune_timbru(*s.loc, s.t, v[1], v[2])
            s.schimbat(focus=s.t)

    def efecte(s):
        from efecte import Efecte
        s.solo = None
        s.suna()
        Efecte(s, s.cadru, s.ed, ('combi',) + s.loc, timbru=s.t).arata()
        s.trimis = s.octeti()
        s.cadru.set_schimbat()

    def ribbon(s):
        from ribon_sunet import Ribbon
        s.solo = None
        s.suna()
        Ribbon(s, s.cadru, s.ed, ('combi',) + s.loc, timbru=s.t).arata()
        s.trimis = s.octeti()
        s.cadru.set_schimbat()
        s.randuri(s.t)

    def oscilatoare(s):
        from oscilatoare import Oscilatoare
        v = s.val()
        b = kl.ID_PB.get(v['banca'])
        if b not in s.ed.p.pidx or s.ed.e_gol('prog', b, v['program']):
            raise ValueError('Programul nu e în set.')
        s.solo = None
        s.suna()
        Oscilatoare(s, s.cadru, s.ed, b, v['program']).arata()
        s.trimis = s.octeti()
        s.cadru.set_schimbat()

    def zone(s):
        from pagini import Zone
        v = s.val()
        b = kl.ID_PB.get(v['banca'])
        if b not in s.ed.p.pidx:
            raise ValueError('E un program GM, nu are sample-uri în set.')
        Zone(s, s.ed, b, v['program']).arata()
        s.schimbat()

    def pas(s, d):
        t = s.t
        if 0 <= t + d < 16:
            s.ed.schimba_timbre(*s.loc, t, t + d)
            s.schimbat('Timbrul %d' % (t + d + 1), focus=t + d)

    def tine(s, taie):
        s.cadru.timbru_tinut = dict(ed=s.ed, loc=s.loc, t=s.t, taie=taie, o=s.ed.timbru_octeti(*s.loc, s.t), nume=s.program(s.val()))
        spune('%s %s' % ('Tăiat' if taie else 'Copiat', s.cadru.timbru_tinut['nume']))

    def lipeste(s):
        c, t = s.cadru.timbru_tinut, s.t
        if not c or c['ed'] is not s.ed:
            raise ValueError('Nu ai tăiat și nu ai copiat niciun timbru din setul acesta.')
        if c['taie']:
            if c['loc'] != s.loc:
                raise ValueError('Tăiat, timbrul se mută doar în același combi. Pentru alt combi folosește Ctrl+C.')
            s.ed.schimba_timbre(*s.loc, c['t'], t)
            s.cadru.timbru_tinut = None
            s.schimbat('%s mutat pe timbrul %d, schimbat cu ce era aici' % (c['nume'], t + 1), focus=t)
            return
        s.ed.lipeste_timbru(*s.loc, t, c['o'])
        s.schimbat('%s lipit pe timbrul %d' % (c['nume'], t + 1), focus=t)

    def istoric(s, refa):
        if not refa and len(s.ed._istoric) <= s.inceput:
            spune('Nimic de anulat aici')
            return
        e = s.ed.refa() if refa else s.ed.anuleaza()
        if e:
            s.schimbat('%s: %s' % ('Refăcut' if refa else 'Anulat', e), focus=s.t)
        else:
            spune('Nimic de refăcut')

    def f3(s):
        v = s.val()
        b = kl.ID_PB.get(v['banca'])
        spune('%s %03d, %s' % (b.replace('-', ''), v['program'], s.program(v)) if b in s.ed.p.pidx else s.program(v))

    def f4(s):
        v = s.val()
        T = [STARI[min(v['stare'], 4)]] if v['stare'] != 1 else []
        T += ['mut'] if v['mut'] else []
        T += ['volum %d' % v['volum'], 'transpunere ' + semi(v['transpunere'])]
        T += ['acordaj fin %s' % semi(v['acordaj'])] if v['acordaj'] else []
        T += ['balans ' + pan(v['pan'])]
        if (v['jos'], v['sus']) != (0, 127):
            T.append('cântă de la %s la %s' % (nota(v['jos']), nota(v['sus'])))
        if (v['vjos'], v['vsus']) != (1, 127):
            T.append('la apăsare de la %d la %d' % (v['vjos'], v['vsus']))
        T += ['canal global' if v['canal'] == 16 else 'canal %d' % (v['canal'] + 1), 'trimitere 1 %d, trimitere 2 %d' % (v['send1'], v['send2'])]
        T += ['scala programului'] if v['scala_prog'] else []
        spune(', '.join(T))

    def editeaza(s):
        v, t = s.val(), s.t
        d = Fereastra(s, 'Timbrul %d, %s' % (t + 1, s.program(v)), (460, 720))
        X = {}

        def nr(cheie, text, mic, mare):
            X[cheie] = eticheta(d, d.b, text, lambda: wx.SpinCtrl(d, min=mic, max=mare, initial=v[cheie])).GetValue

        def lista(cheie, text, L, baza=0):
            c = eticheta(d, d.b, text, lambda: wx.Choice(d, choices=L))
            c.SetSelection(max(0, min(v[cheie] - baza, len(L) - 1)))
            X[cheie] = lambda: c.GetSelection() + baza

        def bifa(cheie, text):
            c = wx.CheckBox(d, label=text)
            c.SetValue(bool(v[cheie]))
            d.b.Add(c, 0, wx.ALL, 6)
            X[cheie] = lambda: int(c.GetValue())
            return c
        prima = bifa('mut', 'Mut')
        nr('volum', 'Volumul, de la 0 la 127:', 0, 127)
        nr('transpunere', 'Transpunerea, în semitonuri:', -60, 60)
        nr('acordaj', 'Acordajul fin, în cenți:', -1200, 1200)
        lista('pan', 'Balansul stânga-dreapta:', [pan(x).capitalize() for x in range(128)])
        nr('send1', 'Trimitere spre efectul master 1:', 0, 127)
        nr('send2', 'Trimitere spre efectul master 2:', 0, 127)
        N = [nota(x) for x in range(128)]
        lista('jos', 'Cântă de la nota:', N)
        lista('sus', 'Până la nota:', N)
        nr('vjos', 'Apăsarea cea mai slabă la care cântă:', 1, 127)
        nr('vsus', 'Apăsarea cea mai tare la care cântă:', 1, 127)
        lista('canal', 'Canalul MIDI:', ['%d' % (x + 1) for x in range(16)] + ['Global'])
        lista('stare', 'Starea:', STARI)
        bifa('scala_prog', 'Folosește scala programului, nu pe a combi-ului')
        h = wx.StdDialogButtonSizer()
        ok = wx.Button(d, wx.ID_OK, 'Gata'); ok.SetDefault(); h.AddButton(ok)
        h.AddButton(wx.Button(d, wx.ID_CANCEL, 'Renunță')); h.Realize()
        d.b.Add(h, 0, wx.ALL | wx.ALIGN_RIGHT, 6)
        d.Fit(); d.CentreOnParent()
        prima.SetFocus()
        nou = {k: f() for k, f in X.items()} if d.ShowModal() == wx.ID_OK else {}
        d.Destroy()
        nou = {k: x for k, x in nou.items() if x != v[k]}
        if not nou:
            return
        z = dict(v, **nou)
        if z['jos'] > z['sus']:
            raise ValueError('Nota de jos e mai sus decât cea de sus. Nu am schimbat nimic.')
        if z['vjos'] > z['vsus']:
            raise ValueError('Apăsarea cea mai slabă e mai mare decât cea mai tare. Nu am schimbat nimic.')
        s.pune('editarea timbrului', **nou)
        s.schimbat(focus=t)
