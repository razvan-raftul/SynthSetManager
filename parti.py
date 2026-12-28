"""Tabul „Schimbă ritmul” (Pa5): elementele și pistele unui ritm; bătăi pas cu pas, fișiere MIDI, WAV, intro și ending din alt ritm."""
import os, re
import wx
from comun import *
from comun import C
import pa5_lib as p5
import pa5_ritm as pr
import pa5_sunete as ps

VITEZE = {0: 'gol', 1: 'încet', 2: 'mediu', 3: 'tare'}


def _fel(v):
    return 0 if not v else 1 if v < 70 else 2 if v < 105 else 3


class Pasi(Fereastra):
    """Bătăile unei tobe. Spațiu pune sau scoate; 1, 2, 3 = încet, mediu, tare; Enter gata."""

    def __init__(s, parinte, titlu, P, cati, masura, pas):
        super().__init__(parinte, titlu, (520, 560))
        s.P, s.n, s.masura, s.pas, s.ok = dict(P), cati, masura, pas, False
        s.l = eticheta(s, s.b, 'Pași, Spațiu pune sau scoate bătaia:', lambda: wx.ListBox(s, choices=[s.rand(k) for k in range(cati)]), 1)
        s.l.SetName('Pași')
        s.l.SetSelection(0)
        s.butoane(('Gata', s.gata), ('Renunță', None))
        s.Bind(wx.EVT_CHAR_HOOK, s.tasta)
        s.l.Bind(wx.EVT_CHAR, s.car)
        s.l.SetFocus()

    def locul(s, k):
        t = k * s.pas
        m, r = divmod(t, s.masura)
        timp, r = divmod(r, 384)
        q = r // s.pas
        return 'Măsura %d, timpul %d%s' % (m + 1, timp + 1, ', și încă %d' % q if q else '')

    def rand(s, k):
        return '%s: %s' % (s.locul(k), VITEZE[_fel(s.P.get(k))])

    def pune(s, k, v):
        if v:
            s.P[k] = v
        else:
            s.P.pop(k, None)
        s.l.SetString(k, s.rand(k))
        s.l.SetSelection(k)
        spune(VITEZE[_fel(v)])

    def gata(s):
        s.ok = True
        s.EndModal(wx.ID_OK)

    def car(s, e):
        v = {49: 55, 50: 90, 51: 120}.get(e.GetUnicodeKey())
        if v and s.l.GetSelection() >= 0:
            s.pune(s.l.GetSelection(), v)
        else:
            e.Skip()

    def tasta(s, e):
        k, c = s.l.GetSelection(), e.GetKeyCode()
        if wx.Window.FindFocus() is not s.l or k < 0:
            e.Skip()
        elif c == wx.WXK_SPACE:
            s.pune(k, 0 if s.P.get(k) else 100)
        elif c in (wx.WXK_DELETE, wx.WXK_NUMPAD_DELETE):
            s.pune(k, 0)
        elif c in (wx.WXK_RETURN, wx.WXK_NUMPAD_ENTER):
            s.gata()
        else:
            e.Skip()


class Parti(Pagina):
    def __init__(s, parinte, sec):
        super().__init__(parinte, sec)
        s.c = eticheta(s, s.b, 'Folderul:', lambda: wx.Choice(s))
        s.c.Bind(wx.EVT_CHOICE, lambda e: s.sigur(lambda: s.umple(0)))
        s.r = eticheta(s, s.b, 'Ritmuri:', lambda: Lista(s, [('Ritm', 420)], multi=False), 2)
        s.r.Bind(wx.EVT_LIST_ITEM_FOCUSED, lambda e: (e.Skip(), s.gata and s.ed and not s.veche and s.elemente(0, e.GetIndex())))
        s.e = eticheta(s, s.b, 'Elemente:', lambda: Lista(s, [('Element', 420)], multi=False), 2)
        s.e.Bind(wx.EVT_LIST_ITEM_FOCUSED, lambda e: (e.Skip(), s.gata and s.ed and not s.veche and s.piste(0, e.GetIndex())))
        s.p = eticheta(s, s.b, 'Piste:', lambda: Lista(s, [('Pistă', 520)], multi=False), 2)
        s.comenzi(s.p, [('Bate pas cu pas…', 'Enter', (0, wx.WXK_RETURN), s.bate),
                        ('Pune un fișier MIDI…', 'Ctrl+I', (C, ord('I')), s.midi),
                        ('Pune un WAV…', 'Ctrl+U', (C, ord('U')), s.wav),
                        ('Schimbă sunetul…', 'F2', (0, wx.WXK_F2), s.sunet),
                        ('Golește pista', 'Delete', (0, wx.WXK_DELETE), s.goleste_pista),
                        ('Copiază pista', 'Ctrl+C', (C, ord('C')), s.copiaza_pista),
                        ('Lipește pista', 'Ctrl+V', (C, ord('V')), s.lipeste_pista)],
                  ('Bate pas cu pas…', 'Pune un fișier MIDI…', 'Pune un WAV…'))
        for l, urm, inapoi in ((s.r, s.e, None), (s.e, s.p, s.r), (s.p, None, s.e)):
            if urm:
                s.taste.setdefault(l, {})[(0, wx.WXK_RETURN)] = urm.SetFocus
            if inapoi:
                s.taste.setdefault(l, {})[(0, wx.WXK_ESCAPE)] = inapoi.SetFocus
        s._meniu(s.r, [('Ascultă', 'Ctrl+L', (C, ord('L')), s.asculta), ('Fă o copie a ritmului…', 'Ctrl+D', (C, ord('D')), s.copie)])
        s._meniu(s.e, [('Ascultă ritmul', 'Ctrl+L', (C, ord('L')), s.asculta), ('Copiază elementul', 'Ctrl+C', (C, ord('C')), s.copiaza_element),
                       ('Lipește elementul aici', 'Ctrl+V', (C, ord('V')), s.lipeste_element), ('Ia elementul din alt ritm…', 'Ctrl+I', (C, ord('I')), s.din_alt)])
        s.taste[s.p][(C, ord('L'))] = s.asculta
        s.B, s.R, s.gata, s.q = [], [], False, None

    def _meniu(s, lista, L):
        for _, _, t, f in L:
            s.taste.setdefault(lista, {})[t] = f

        def meniu(e):
            m = wx.Menu()
            for text, sc, _, f in L:
                i = m.Append(wx.ID_ANY, text + '\t' + sc)
                m.Bind(wx.EVT_MENU, lambda e, f=f: wx.CallAfter(s.sigur, f), i)
            s.PopupMenu(m, s.ScreenToClient(lista.ClientToScreen((10, 10))))
            m.Destroy()
        lista.Bind(wx.EVT_CONTEXT_MENU, meniu)

    # ------------------------------------------------------------------ listele
    def goleste(s):
        super().goleste()
        s.B, s.R, s.gata, s.q = [], [], False, None
        s.c.Clear()
        for l in (s.r, s.e, s.p):
            l.DeleteAllItems()

    def reincarca(s):
        v = s.B[s.c.GetSelection()] if s.B and s.c.GetSelection() >= 0 else None
        L = s.ed.banci_aduse('style')
        s.B = [f for f, _ in L]
        s.c.Set(['%s, %d' % (p5.nume_cale(f), n) for f, n in L])
        if not L:
            for l in (s.r, s.e, s.p):
                l.DeleteAllItems()
            spune('Setul nu are ritmuri.')
            return
        s.c.SetSelection(s.B.index(v) if v in s.B else 0)
        s.umple(None if v in s.B else 0)

    def umple(s, focus=None):
        s.R = s.ed.fisiere('STYLE/' + s.B[s.c.GetSelection()], '.STG')
        s.gata = False
        s.r.pune([('%d, %s' % (i + 1, p5.nume_cale(x.split('/')[-1])),) for i, x in enumerate(s.R)], focus)
        s.gata = True
        s.elemente(0 if focus == 0 else None)

    def x(s):
        i = s.r.GetFocusedItem()
        if not 0 <= i < len(s.R):
            raise ValueError('Alege întâi un ritm.')
        return s.R[i]

    def deschide(s):
        return pr.Ritm(s.ed.octeti(s.x()))

    def elemente(s, focus=None, i=None):
        s.gata = False
        try:
            i = s.r.GetFocusedItem() if i is None else i
            s.q = pr.Ritm(s.ed.octeti(s.R[i])) if 0 <= i < len(s.R) else None
            L = []
            for rol, (n, _, _) in pr.ELEMENTE.items():
                if s.q and s.q.nod(rol):
                    m = pr._masuri(s.q.lung(rol), s.q.masura(rol))
                    L.append('%s, %s' % (n, 'o măsură' if m == 1 else '%d măsuri' % m))
                else:
                    L.append('%s, nu există' % n)
        except (ValueError, StopIteration) as e:
            s.q, L = None, [str(e) or 'Nu înțeleg ritmul acesta.']
        s.e.pune([(t,) for t in L], focus)
        s.gata = True
        s.piste(focus)

    def piste(s, focus=None, i=None):
        i = s.e.GetFocusedItem() if i is None else i
        rol = list(pr.ELEMENTE)[i] if 0 <= i < len(pr.ELEMENTE) else None
        L = []
        if s.q and rol is not None and s.q.nod(rol):
            for p in pr.PISTE:
                k = s.q.pdc(rol, p)
                n = len(pr.note(k)) if k else 0
                L.append('%s, %s%s' % (p, 'goală' if not n else 'o notă' if n == 1 else '%d note' % n, ', ' + s.nume_sunet(pr.sunetul(k)) if k else ''))
        s.p.pune([(t,) for t in L or ['Elementul nu există. Pe lista de elemente, Ctrl+I îl ia din alt ritm.']], focus)

    def nume_sunet(s, q):
        c0, c32, pc = q
        b = ps.DUPA_CC.get((c0, c32))
        if b:
            F = s.ed.fis('SOUND/%s.PCG' % b)
            e = next((e for e in F.intrari if e.loc[2] == pc), None) if F else None
            return e.nume if e else 'sunet care lipsește din set'
        return ('trusă de tobe din fabrică, ' if c0 == 120 else 'sunet din fabrică, ') + '%s-%s-%s' % (c0, c32, pc) if pc is not None else 'fără sunet'

    def rol(s, trebuie=True):
        i = s.e.GetFocusedItem()
        if not 0 <= i < len(pr.ELEMENTE) or not s.q:
            raise ValueError('Alege întâi un element.')
        rol = list(pr.ELEMENTE)[i]
        if trebuie:
            s.q.cere(rol)
        return rol

    def pista(s):
        i = s.p.GetFocusedItem()
        s.rol()
        if not 0 <= i < len(pr.PISTE):
            raise ValueError('Alege întâi o pistă.')
        return pr.PISTE[i]

    def scrie(s, R, eticheta_, fisiere=None):
        s.ed.pune_ritm(s.x(), R, eticheta_, fisiere)
        s.sec.schimbat(s)
        s.elemente()

    # ------------------------------------------------------------------ pistele
    def _tobe(s, R, rol, p):
        """[(eticheta, nota)] întâi cele folosite pe pistă, apoi restul"""
        k = R.pdc(rol, p)
        F, nume = {}, dict(pr.TOBE)
        for _, n, _, _ in pr.note(k) if k else []:
            F[n] = F.get(n, 0) + 1
        q = pr.sunetul(k) if k else (None, None, None)
        b = ps.DUPA_CC.get(q[:2])
        if b and b.startswith('USERDK'):                # truse din set: numele adevărate ale tobelor
            import pa5_canta as pc
            S = s.ed.sunete()
            e = S.sunet(b, q[2])
            T = pc.trusa(S, e) if e else {}
            nume = {n: p5.text(S.k.D[L[0][0]][:24].split(b'\0')[0]).strip() for n, L in T.items()}
        et = lambda n: '%s%s, %s %d' % (nume.get(n, 'toba'), ', nota %d' % n, pr.NOTE[n % 12], n // 12 - 1)
        return [('%s, %s' % (et(n), 'o bătaie' if F[n] == 1 else '%d bătăi' % F[n]), n) for n in sorted(F, key=lambda n: -F[n])] + [(et(n), n) for n in sorted(nume) if n not in F]

    def bate(s):
        rol, p = s.rol(), s.pista()
        R = s.deschide()
        k = R.pdc(rol, p)
        if k and pr.note(k) and not pr.e_toba(k):
            raise ValueError('Pe pista %s sunt note care se mută după acord, nu tobe. Alege Drum sau Perc.' % p)
        L = s._tobe(R, rol, p)
        n = Alege(s, 'Ce tobă bați', lambda t: [x for x in L if t.lower() in x[0].lower()]).cere()
        if n is None:
            return
        i = alege_din(s, 'Cât de des', ['Șaisprezecimi, 4 pe timp', 'Optimi, 2 pe timp', 'Treizecidoimi, 8 pe timp', 'Triolete, 3 pe timp', 'Sextolete, 6 pe timp'])
        if i is None:
            return
        pas = (96, 192, 48, 128, 64)[i]
        P, afara, cati = pr.pasii(R, rol, p, n, pas)
        if afara and not intreaba(s, '%s din bătăile de acum nu cad pe pașii aleși. Le mut pe cel mai apropiat pas?' % ('Una' if afara == 1 else str(afara)), 'Da', 'Renunță'):
            return
        d = Pasi(s, next(e for e, m in L if m == n).split(', ')[0], P, cati, R.masura(rol), pas)
        d.arata()
        if d.ok and d.P != P:
            pr.bate(R, rol, p, n, d.P, pas)
            s.scrie(R, 'bătăile')
            spune('%s, %s' % (p, 'o bătaie' if len(d.P) == 1 else '%d bătăi' % len(d.P) if d.P else 'nicio bătaie'))
        s.p.SetFocus()

    def _fisier(s, titlu, filtru):
        d = wx.FileDialog(s, titlu, SETARI.get('dir_parti', ''), wildcard=filtru, style=wx.FD_OPEN | wx.FD_FILE_MUST_EXIST)
        c = d.GetPath() if d.ShowModal() == wx.ID_OK else None
        d.Destroy()
        if c:
            SETARI['dir_parti'] = os.path.dirname(c)
            scrie_setari()
        return c

    def midi(s):
        rol, p = s.rol(), s.pista()
        c = s._fisier('Alege fișierul MIDI', 'Fișiere MIDI|*.mid;*.midi;*.kar')
        if not c:
            return
        with open(c, 'rb') as f:
            _, L = pr.citeste_midi(f.read())
        i = 0 if len(L) == 1 else alege_din(s, 'Ce pistă iau din fișier', [x[0] for x in L])
        if i is None:
            return
        _, can, N = L[i]
        R = s.deschide()
        k = R.pdc(rol, p)
        toba = can == 9 or bool(k) and pr.sunetul(k)[0] == 120
        if not toba:
            A = ['Da, e în ' + n + m for m in (' major', ' minor') for n in pr.NOTE]
            j = alege_din(s, 'Notele se mută după acordul pe care îl ții? Spune în ce acord ai cântat', A + ['Nu, rămân cum le-am cântat'])
            if j is None:
                return
            toba, rad, minor = j == 24, j % 12, 12 <= j < 24
        else:
            rad, minor = 0, False
        m = pr.pune_note(R, rol, p, N, toba=toba, rad=rad, minor=minor)
        s.scrie(R, 'fișierul MIDI')
        spune('%d note puse pe %s. %s are acum %s.' % (len(N), p, pr.ELEMENTE[rol][0], 'o măsură' if m == 1 else '%d măsuri' % m))
        s.p.SetFocus()

    def wav(s):
        rol, p = s.rol(), s.pista()
        R = s.deschide()
        k = R.pdc(rol, p)
        if k and pr.note(k) and not intreaba(s, 'Pista %s are deja note în %s. Le înlocuiesc cu WAV-ul? Dacă nu, alege o pistă goală.' % (p, pr.ELEMENTE[rol][0]), 'Înlocuiește', 'Renunță'):
            return
        c = s._fisier('Alege fișierul WAV', 'Fișiere WAV|*.wav')
        if not c:
            return
        cate = pr._masuri(R.lung(rol), R.masura(rol))
        m = alege_din(s, 'Unde începe WAV-ul', ['La măsura %d' % (q + 1) for q in range(cate)]) if cate > 1 else 0
        if m is None:
            return
        nume = os.path.splitext(os.path.basename(c))[0]
        with open(c, 'rb') as f:
            d = f.read()
        noi, sunet, sec, mb = lucreaza(s, 'Pregătesc sunetul', lambda pg: (pg(20), pr.adauga_wav(s.ed, nume, d), pg(100))[1])
        t0 = m * R.masura(rol)
        tact = int(sec * R.r.tempo * pr.PPQ / 60) + 1
        l = pr.pune_note(R, rol, p, [[t0, 60, 110, tact]], max(R.lung(rol), t0 + 1), toba=True, sunet=sunet)
        s.scrie(R, 'WAV-ul', noi)
        lipsa = t0 + tact - l * R.masura(rol)
        spune('%s pus pe %s, la măsura %d.%s' % (nume, p, m + 1, ' E mai lung decât elementul, deci se taie la capăt.' if lipsa > pr.PPQ // 2 else ''))
        s.p.SetFocus()

    def sunet(s):
        rol, p = s.rol(), s.pista()
        R = s.deschide()
        if not R.pdc(rol, p):
            raise ValueError('Pista e goală. Pune întâi note pe ea.')
        L = []
        for b, v in ps.BANCI.items():
            F = s.ed.fis('SOUND/%s.PCG' % b)
            L += [('%s, %s' % (e.nume, 'trusă de tobe' if 'DK' in b else 'sunet'), (v[1], v[2], e.loc[2])) for e in sorted(F.intrari if F else [], key=lambda e: e.nume.lower())]
        v = Alege(s, 'Sunetul pistei ' + p, lambda t: [x for x in L if t.lower() in x[0].lower()]).cere()
        if not v:
            return
        toate = intreaba(s, 'Schimb sunetul pistei %s în tot ritmul sau doar în %s?' % (p, pr.ELEMENTE[rol][0]), 'În tot ritmul', 'Doar aici', renunta=True)
        if toate is None:
            return
        for q in (pr.ELEMENTE if toate else [rol]):
            if R.pdc(q, p):
                pr.pune_sunet(R.pdc(q, p), *v)
        s.scrie(R, 'sunetul')
        spune('%s, %s' % (p, s.nume_sunet(v)))
        s.p.SetFocus()

    def goleste_pista(s):
        rol, p = s.rol(), s.pista()
        R = s.deschide()
        k = R.pdc(rol, p)
        if not k or not pr.note(k):
            raise ValueError('Pista e deja goală.')
        pr.scrie_note(k, [], pr.lungimea(k))
        s.scrie(R, 'golirea pistei')
        spune('%s, goală. Ctrl+Z o aduce înapoi.' % p)

    def copiaza_pista(s):
        rol, p = s.rol(), s.pista()
        k = s.q.pdc(rol, p)
        if not k or not pr.note(k):
            raise ValueError('Pista e goală.')
        s.sec.clip = dict(fel='pista', ed=s.ed, x=k.octeti())
        spune('%s din %s, copiat' % (p, pr.ELEMENTE[rol][0]))

    def lipeste_pista(s):
        c = s._clip('pista')
        rol, p = s.rol(), s.pista()
        import pa5_piesa as pp
        R, k = s.deschide(), pp.arbore(c)[0]
        N, l = pr.note(k), pr.lungimea(k)
        toba = pr.e_toba(k)
        t = pr._text(k.da('ClipDescription.xml'))
        q = re.search(r'<CV1 root="(\w+)" chord="(\w+)"', t)
        rad, minor = pr.RAD_XML.index(q.group(1)) if q and q.group(1) in pr.RAD_XML else 0, bool(q) and q.group(2).startswith('Min')
        pr.pune_note(R, rol, p, N, l, toba=toba, rad=rad, minor=minor, sunet=pr.sunetul(k))
        s.scrie(R, 'lipirea pistei')
        spune('Lipit pe ' + p)

    def _clip(s, fel):
        c = s.sec.clip
        if not c or c.get('fel') != fel or c['ed'] is not s.ed:
            raise ValueError('Nu ai copiat %s.' % ('nicio pistă' if fel == 'pista' else 'niciun element'))
        return c['x']

    # ------------------------------------------------------------------ elementele
    def copiaza_element(s):
        rol = s.rol()
        s.sec.clip = dict(fel='element', ed=s.ed, x=s.q.cere(rol).octeti())
        spune('%s copiat' % pr.ELEMENTE[rol][0])

    def _pune_element(s, nod):
        rol = s.rol(False)
        R = s.deschide()
        if R.nod(rol) and not intreaba(s, '%s există deja. Îl înlocuiesc?' % pr.ELEMENTE[rol][0], 'Înlocuiește', 'Renunță'):
            return
        pr.pune_element(R, rol, nod)
        s.scrie(R, pr.ELEMENTE[rol][0])
        spune('%s pus în %s' % (pr.ELEMENTE[rol][0], p5.nume_cale(s.x().split('/')[-1])))
        s.e.SetFocus()

    def lipeste_element(s):
        import pa5_piesa as pp
        s._pune_element(pp.arbore(s._clip('element'))[0])

    def din_alt(s):
        s.rol(False)
        L = s.ed.ritmuri()
        x = Alege(s, 'Din ce ritm', lambda t: [y for y in L if t.lower() in y[0].lower()]).cere()
        if not x:
            return
        Q = pr.Ritm(s.ed.octeti(x))
        E = [r for r in pr.ELEMENTE if Q.nod(r)]
        i = alege_din(s, 'Ce element iau', ['%s, %d măsuri' % (pr.ELEMENTE[r][0], pr._masuri(Q.lung(r), Q.masura(r))) for r in E])
        if i is not None:
            s._pune_element(Q.nod(E[i]))

    # ------------------------------------------------------------------ ritmul
    def copie(s):
        x = s.x()
        n = cere_text(s, 'Numele ritmului nou', p5.nume_cale(x.split('/')[-1])[:20] + ' 2')
        if not n:
            return
        y = s.ed.copie_ritm(x, n)
        s.sec.schimbat(s)
        s.umple()
        s.umple(s.R.index(y))
        spune('%s, copie făcută' % n)
        s.r.SetFocus()

    def asculta(s):
        from asculta import asculta_din_set
        f = wx.Window.FindFocus()
        asculta_din_set(s, s.ed, [s.x()], 0, 'style')
        if f:
            f.SetFocus()
