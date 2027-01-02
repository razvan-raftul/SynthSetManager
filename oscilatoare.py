"""Oscilatoarele unui program de Kronos: volum, mut, transpunere, solo, zone. Ctrl+T pe un program, sau F7 când pe Kronos cântă un program.

HD-1 (Korg, Prog_HD-1.txt): două oscilatoare la 466 de octeți distanță. EXi (Prog_EXi_Common.txt): două motoare la 1052 de octeți."""
import wx
import kronos_lib as kl
from comun import *
from comun import C, S
from timbre import Timbre, nota, pan, semi

# cheia: (octetul, pasul până la al doilea, biții, cu semn, (SOC, PID)). TYP e al oscilatorului; la SOC None parametrul e comun, cu indexul oscilatorului
HD1 = {'volum': (3141, 466, 8, False, (15, 0)), 'octava': (3012, 466, 8, True, (11, 1)), 'semiton': (3013, 466, 8, True, (11, 0)),
       'acordaj': (3014, 466, 16, True, (11, 2)), 'pan': (3193, 466, 7, False, (3, 3)), 'send1': (3196, 466, 8, False, (3, 4)),
       'send2': (3197, 466, 8, False, (3, 5)), 'vjos': (2972, 466, 8, False, (12, 10)), 'vsus': (2973, 466, 8, False, (12, 9)),
       'jos': (2684, 2, 8, False, (None, 14)), 'sus': (2685, 2, 8, False, (None, 15))}
EXI = {'volum': (2866, 1052, 8, False, (3, 6)), 'semiton': (2858, 1052, 8, True, (None, 36)), 'mut': (2867, 1052, 1, False, (3, 7)),
       'pan': (2861, 1052, 7, False, (3, 3)), 'send1': (2864, 1052, 8, False, (3, 4)), 'send2': (2865, 1052, 8, False, (3, 5)),
       'jos': (2684, 2, 8, False, (None, 14)), 'sus': (2685, 2, 8, False, (None, 15))}
MOTOR = ['oprit', 'motorul 1', 'AL-1, analog', 'CX-3, orgă electrică', 'STR-1, coarde', 'MS-20EX', 'PolysixEX', 'MOD-7', 'SGX, pian', 'EP-1, pian electric']
DUBLU = {0: 1, 1: 0, 2: 5, 5: 2}            # Single cu Double, Drums cu Double Drums

TASTE = [('Editează oscilatorul…', 'Enter', (0, wx.WXK_RETURN), 'editeaza'),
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
         ('Pornește sau oprește oscilatorul 2', 'O', (0, ord('O')), 'oprit'),
         ('Ribbon-ul: câte semitonuri, filtrul, volumul…', 'B', (0, ord('B')), 'ribbon'),
         ('Efectele programului…', 'E', (0, ord('E')), 'efecte'),
         ('Anulează', 'Ctrl+Z', (C, ord('Z')), lambda s: s.istoric(False)),
         ('Refă', 'Ctrl+Y', (C, ord('Y')), lambda s: s.istoric(True)),
         ('Spune tot despre oscilator', 'F4', (0, wx.WXK_F4), 'f4'),
         ('Sample-urile programului', 'Ctrl+Enter', (C, wx.WXK_RETURN), 'zone')]


def camp(c, K, cheie, n):
    o, pas, biti, semn, _ = K[cheie]
    o += pas * n
    x = c[o] | c[o + 1] << 8 if biti == 16 else c[o] & (1 << biti) - 1
    return x - (1 << biti) if semn and x >> biti - 1 else x


def pune(c, K, cheie, n, v):
    o, pas, biti, _, _ = K[cheie]
    o += pas * n
    if biti == 16:
        c[o:o + 2] = (v & 0xFFFF).to_bytes(2, 'little')
    else:
        m = (1 << biti) - 1
        c[o] = c[o] & ~m & 255 | v & m


def parametri(K, exi, a, b):
    """[(TYP, SOC, PID, index, valoarea)] ca programul a să devină b."""
    L = []
    if not exi and (a[kl.OSCMODE] ^ b[kl.OSCMODE]) & 7:
        L.append((0, 0, 0, 0, b[kl.OSCMODE] & 7))
    for n in (0, 1):
        for cheie, x in K.items():
            soc, pid = x[4]
            v = camp(b, K, cheie, n)
            if v != camp(a, K, cheie, n):
                L.append((0, 0, pid, n, v) if soc is None else ((11 if exi else 9) + n, soc, pid, 0, v))
    return L


class Oscilatoare(Fereastra):
    def __init__(s, parinte, cadru, ed, b, i, urmareste=False):
        super().__init__(parinte, 'Oscilatoarele', (620, 360))
        s.cadru, s.ed, s.urmareste = cadru, ed, urmareste
        s.taste, s._ceas, s.solo, s.fara_sunet, s.tinut = {}, None, None, False, {}
        s.l = eticheta(s, s.b, 'Oscilatoare:', lambda: ListaSimpla(s, multi=False), 1)
        s.comenzi(s.l, [(t, sc, k, (lambda f=f: f(s)) if callable(f) else getattr(s, f)) for t, sc, k, f in TASTE],
                  ('Editează oscilatorul…', 'Sample-urile programului'))
        s.butoane(('Închide', None))
        s.l.Bind(wx.EVT_LIST_ITEM_FOCUSED, lambda e: (e.Skip(), s.randuri()))
        s.Bind(wx.EVT_CHAR_HOOK, s._tasta)
        s.l.Bind(wx.EVT_CHAR, s._litera)
        s.incarca((b, i))
        s.leaga()
        s.l.SetFocus()

    sectiune_ajutor = 'k_osc'
    comenzi, cu_f1, sigur, _tasta, _litera, titlu = Pagina.comenzi, Pagina.cu_f1, Pagina.sigur, Pagina._tasta, Timbre._litera, Timbre.titlu
    arata_timbre = Timbre.arata
    t, istoric = Timbre.t, Timbre.istoric

    def arata(s):
        vechi = s.cadru.vie
        s.arata_timbre()
        s.cadru.vie = vechi

    def incarca(s, loc):
        s.loc, s.inceput, s.tinut = loc, len(s.ed._istoric), {}
        s.exi = s.ed.p.is_exi_bank(loc[0])
        s.K = EXI if s.exi else HD1
        s.o, s.z = s.ed._off('prog', *loc)
        s.SetTitle('Oscilatoarele din ' + s.ed.nume('prog', *loc))
        s.randuri(0)

    # --- ce se aude pe Kronos
    def leaga(s):
        k = s.cadru.cauta_kronos()
        try:
            s.canta = bool(k) and k.performanta() == ('prog',) + s.loc
            if s.canta:
                k.afla_modul()
        except Exception:
            s.canta = False
        s.trimis = s.octeti()

    def alt_sunet(s, v):
        """Ai schimbat sunetul pe Kronos cât fereastra e deschisă."""
        if s.urmareste and v[0] == 'prog' and v[1:] != s.loc and v[1] in s.ed.p.pidx and not s.ed.e_gol(*v):
            s.incarca(v[1:])
        s.canta, s.solo, s.fara_sunet, s.ed.sunat = v == ('prog',) + s.loc, None, False, None
        s.trimis = s.octeti()

    def octeti(s):
        """Programul așa cum trebuie să se audă: cum e, sau cu celălalt oscilator tăcut."""
        c = bytearray(s.ed.d[s.o:s.o + s.z])
        if s.solo is not None:
            pune(c, s.K, *(('mut', 1 - s.solo, 1) if s.exi else ('volum', 1 - s.solo, 0)))
        return bytes(c)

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
            if k.mod == 'prog' and not k._slot:
                k.parametri_idx(parametri(s.K, s.exi, s.trimis, nou))
                ok = True
            elif not s.fara_sunet:
                D = [j for j, (x, y) in enumerate(zip(s.trimis, nou)) if x != y]

                def f(c):
                    for j in D:
                        c[j] = nou[j]
                ok = k.pe_slot('prog', *s.loc, f, doar_tampon=True)
        except Exception as e:
            if not isinstance(e, ValueError):
                noteaza_eroarea()
        if ok:
            s.trimis = nou
            s.cadru.bip()
        else:
            s.fara_sunet, s.solo, s.ed.sunat = True, None, None
            if getattr(s.ed, 'live', False):
                s.ed.reincarca_sunetul()
        return ok

    def schimbat(s, spus=None, focus=None):
        if s.canta and not s.fara_sunet and getattr(s.ed, 'live', False):
            s.ed.sunat = ('prog',) + s.loc
        s.cadru.set_schimbat()
        if s._ceas:
            s._ceas.Stop()
        s._ceas = wx.CallLater(80, s.suna)
        if focus is not None:
            s.randuri(focus)
        if spus:
            spune(spus)

    # --- lista
    def val(s, n=None):
        n = s.t if n is None else n
        c = s.ed.d[s.o:s.o + s.z]
        v = {k: camp(c, s.K, k, n) for k in s.K}
        v['transp'] = v['semiton'] + 12 * v.get('octava', 0)
        v['mod'] = c[kl.OSCMODE] & 7
        v['activ'] = bool(c[2857 + 1052 * n]) if s.exi else n == 0 or v['mod'] in (1, 5)
        v['tace'] = bool(v['mut']) if s.exi else not v['volum']
        v['motor'] = c[2857 + 1052 * n] if s.exi else None
        return v

    def sunet(s, n):
        v = s.val(n)
        if s.exi:
            return MOTOR[min(v['motor'], 9)]
        Z = [z['text'].split(', ')[0] if z['ms'] is not None and s.ed.ss.has(z['ms']) else z['text'] for z in s.ed.zone(*s.loc) if z['osc'] == n]
        Z = list(dict.fromkeys(x.strip() for x in Z))
        return 'niciun sample' if not Z else Z[0] + (', și încă %d' % (len(Z) - 1) if len(Z) > 1 else '')

    def rand(s, n):
        v = s.val(n)
        if not v['activ']:
            return '%d, oprit' % (n + 1)
        r = '%d, %s, volum %d' % (n + 1, s.sunet(n), v['volum'])
        return r + (', mut' if v['tace'] else '') + (', transpus ' + semi(v['transp']) if v['transp'] else '')

    def randuri(s, focus=None):
        R = [s.rand(n) for n in (0, 1)]
        if s.l.GetItemCount() != 2 or focus is not None:
            s.l.pune([(r,) for r in R], focus)
            return
        for n, r in enumerate(R):
            if n != s.t and s.l.GetString(n) != r:
                s.l.SetString(n, r)

    # --- comenzile
    def activ(s):
        v = s.val()
        if not v['activ']:
            raise ValueError('Oscilatorul %d e oprit.%s' % (s.t + 1, '' if s.exi else ' Apasă O ca să-l pornești.'))
        return v

    def pune(s, eticheta, **V):
        c = bytearray(s.ed.d[s.o:s.o + s.z])
        for k, x in V.items():
            pune(c, s.K, k, s.t, x)
        s.ed.pune_octeti(eticheta, s.o, bytes(c), True)

    def mut(s):
        v, n = s.activ(), s.t
        if s.exi:
            s.pune('mut', mut=int(not v['mut']))
        elif v['volum']:                    # HD-1 nu are mut: volumul merge la 0 și se ține minte cât a fost
            s.tinut[n] = v['volum']
            s.pune('mut', volum=0)
        else:
            s.pune('mut', volum=s.tinut.pop(n, 127))
        s.schimbat('Cu sunet' if v['tace'] else 'Mut')

    def volum(s, d):
        v = max(0, min(127, s.activ()['volum'] + d))
        s.pune('volumul oscilatorului', volum=v)
        s.schimbat('%d' % v)

    def scrie_volum(s):
        n = cere_numar(s, 'Volumul oscilatorului %d' % (s.t + 1), s.activ()['volum'], 0, 127)
        if n is not None:
            s.pune('volumul oscilatorului', volum=n)
            s.schimbat('Volum %d' % n)

    def cu_transp(s, x):
        """Semitonurile, împărțite cum le ține Kronos-ul: octavă de la minus 2 la plus 1, și cel mult 12 semitonuri."""
        if s.exi:
            return dict(semiton=x)
        o = max(-2, min(1, int(x / 12)))
        return dict(octava=o, semiton=x - 12 * o)

    @property
    def lim(s):
        return (-60, 60) if s.exi else (-36, 24)

    def transpune(s, d):
        v = max(s.lim[0], min(s.lim[1], s.activ()['transp'] + d))
        s.pune('transpunerea oscilatorului', **s.cu_transp(v))
        s.schimbat(semi(v).capitalize())

    def oprit(s):
        if s.exi:
            raise ValueError('La programele EXi motorul nu se oprește de aici. Îl pui pe mut cu M.')
        if s.t == 0:
            raise ValueError('Oscilatorul 1 e mereu pornit. Îl pui pe mut cu M.')
        c = bytearray(s.ed.d[s.o:s.o + s.z])
        m = DUBLU.get(c[kl.OSCMODE] & 7)
        if m is None:
            raise ValueError('Felul acestui program nu-l cunosc, nu îl schimb.')
        c[kl.OSCMODE] = c[kl.OSCMODE] & ~7 & 255 | m
        s.ed.pune_octeti('pornirea oscilatorului 2', s.o, bytes(c))
        s.solo = None
        s.schimbat('Pornit' if m in (1, 5) else 'Oprit')

    def pune_solo(s):
        s.activ()
        if not s.canta or s.fara_sunet:
            raise ValueError('Solo merge doar cu Kronos-ul legat, pe programul care cântă acum.')
        s.solo = None if s.solo == s.t else s.t
        pornit = s.solo is not None
        if not s.suna():
            raise ValueError('Kronos-ul nu primește solo în modul în care e acum. Alege programul din Programe și încearcă de acolo.')
        spune('Solo pe oscilatorul %d' % (s.t + 1) if pornit else 'Solo oprit')

    def efecte(s):
        from efecte import Efecte
        s.solo = None
        s.suna()
        Efecte(s, s.cadru, s.ed, ('prog',) + s.loc).arata()
        s.trimis = s.octeti()
        s.cadru.set_schimbat()

    def ribbon(s):
        from ribon_sunet import Ribbon
        s.solo = None
        s.suna()
        Ribbon(s, s.cadru, s.ed, ('prog',) + s.loc).arata()
        s.trimis = s.octeti()
        s.cadru.set_schimbat()

    def zone(s):
        from pagini import Zone
        Zone(s, s.ed, *s.loc).arata()
        s.schimbat(focus=s.t)

    def f4(s):
        v = s.val()
        if not v['activ']:
            spune('Oprit')
            return
        T = [s.sunet(s.t)] + (['mut'] if v['tace'] else []) + ['volum %d' % v['volum'], 'transpunere ' + semi(v['transp'])]
        T += ['acordaj fin %s' % semi(v['acordaj'])] if v.get('acordaj') else []
        T += ['balans ' + pan(v['pan'])]
        if (v['jos'], v['sus']) != (0, 127):
            T.append('cântă de la %s la %s' % (nota(v['jos']), nota(v['sus'])))
        if 'vjos' in v and (v['vjos'], v['vsus']) != (1, 127):
            T.append('la apăsare de la %d la %d' % (v['vjos'], v['vsus']))
        spune(', '.join(T + ['trimitere 1 %d, trimitere 2 %d' % (v['send1'], v['send2'])]))

    def editeaza(s):
        v, n = s.activ(), s.t
        d = Fereastra(s, 'Oscilatorul %d, %s' % (n + 1, s.sunet(n)), (460, 600))
        X = {}

        def nr(cheie, text, mic, mare):
            c = eticheta(d, d.b, text, lambda: wx.SpinCtrl(d, min=mic, max=mare, initial=v[cheie]))
            X[cheie] = c.GetValue
            return c

        def lista(cheie, text, L):
            c = eticheta(d, d.b, text, lambda: wx.Choice(d, choices=L))
            c.SetSelection(max(0, min(v[cheie], len(L) - 1)))
            X[cheie] = c.GetSelection
        prima = nr('volum', 'Volumul, de la 0 la 127:', 0, 127)
        nr('transp', 'Transpunerea, în semitonuri:', *s.lim)
        if not s.exi:
            nr('acordaj', 'Acordajul fin, în cenți:', -1200, 1200)
        lista('pan', 'Balansul stânga-dreapta:', [pan(x).capitalize() for x in range(128)])
        nr('send1', 'Trimitere spre efectul master 1:', 0, 127)
        nr('send2', 'Trimitere spre efectul master 2:', 0, 127)
        N = [nota(x) for x in range(128)]
        lista('jos', 'Cântă de la nota:', N)
        lista('sus', 'Până la nota:', N)
        if not s.exi:
            nr('vjos', 'Apăsarea cea mai slabă la care cântă:', 1, 127)
            nr('vsus', 'Apăsarea cea mai tare la care cântă:', 1, 127)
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
        if 'vjos' in z and z['vjos'] > z['vsus']:
            raise ValueError('Apăsarea cea mai slabă e mai mare decât cea mai tare. Nu am schimbat nimic.')
        if 'transp' in nou:
            nou.update(s.cu_transp(nou.pop('transp')))
        s.pune('editarea oscilatorului', **nou)
        s.schimbat(focus=n)
