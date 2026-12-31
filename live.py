"""Ferestrele pentru cântare: F5 scala (coma, terța, tonul), F6 transpunerea."""
import time
import wx
from comun import *

NOTE = [0, 2, 4, 5, 7, 9, 11]
TONURI = ['do', 'do diez', 're', 're diez', 'mi', 'fa', 'fa diez', 'sol', 'sol diez', 'la', 'la diez', 'si']
MODURI = [('fiecare', 'Fiecare sunet cu coma lui'), ('toate', 'Coma rămâne la toate sunetele'), ('oprita', 'Coma se oprește când schimbi sunetul')]
MODURI_T = [('fiecare', 'Fiecare sunet cu transpunerea lui'), ('toate', 'Transpunerea rămâne la toate sunetele'), ('oprita', 'Transpunerea se oprește când schimbi sunetul')]
COMA, EGAL = 12, 0          # User Octave 01, Equal Temperament


class Mica(wx.Dialog):
    """Fereastră mică ce primește tastele direct; Escape o închide."""

    def __init__(s, cadru, titlu, text):
        super().__init__(cadru, title=titlu, size=(420, 160))
        s.cadru = cadru
        s.t = wx.StaticText(s, label=text)
        s.l = wx.ListBox(s, choices=[text])
        s.l.SetName(titlu)
        s.l.SetSelection(0)
        b = wx.BoxSizer(wx.VERTICAL)
        b.Add(s.t, 0, wx.ALL, 8)
        b.Add(s.l, 1, wx.EXPAND | wx.ALL, 8)
        s.SetSizer(b)
        s.Bind(wx.EVT_CHAR_HOOK, s._tasta)
        s.l.Bind(wx.EVT_CHAR, s._car)
        s.CentreOnParent()

    def _focus(s):
        s.Raise()
        s.l.SetFocus()

    def arata_stare(s, text, vorbeste_tot=True):
        spune(text)             # doar vocea; lista nu se schimbă, ca NVDA să nu citească de două ori

    def _tasta(s, e):
        k = e.GetKeyCode()
        if k == 0 or k == wx.WXK_NONE:          # tastă trimisă ca text: vine apoi ca EVT_CHAR
            e.Skip()
            return
        if k == wx.WXK_ESCAPE:
            s.EndModal(wx.ID_CANCEL)
            return
        try:
            if not s.tasta(e):
                e.Skip()
        except Exception as x:
            eroare(s, x)

    def _car(s, e):
        k = e.GetUnicodeKey()
        if 97 <= k <= 122:
            k -= 32

        class T:
            GetKeyCode = staticmethod(lambda: k)
            AltDown = staticmethod(e.AltDown)
            ControlDown = staticmethod(e.ControlDown)
        try:
            if not s.tasta(T):
                e.Skip()
        except Exception as x:
            eroare(s, x)

    def cere(s):
        wx.CallAfter(s._focus)
        s.ShowModal()
        s.Destroy()


class Scala(Mica):
    def __init__(s, cadru, sunet):
        super().__init__(cadru, 'Scala', 'Scala')
        s.incarca(sunet)
        s._coma_lui()
        s.spune()

    def incarca(s, sunet):
        s.sunet, s.ed = sunet, s.cadru.ed_kronos()
        s.in_set = s.ed is not None
        s.live = getattr(s.ed, 'live', False)
        tip, b, i = sunet
        s.ton = SETARI.get('kronos_ton', 2)
        s.coma = False
        s.terte, s.terta = [], False
        if s.ed:
            tsc, ton = s.ed.scala(*sunet)
            s.coma = tsc == COMA
            if s.coma:
                s.ton = ton
            if tip == 'combi':
                s.terte = s.ed.timbre_terta(b, i)
                s.terta = any(s.ed.timbru_pornit(b, i, t) for t in s.terte)
        s.ton_t = s.ton_terta_din_set()

    @property
    def mod(s):
        return SETARI.get('coma_mod', 'fiecare')

    def _coma_lui(s):
        """În modul „fiecare cu coma lui”: sunetul pe care ai pornit-o o are din nou când te întorci."""
        ton = s.cadru.comele.get(s.sunet)
        if s.mod == 'fiecare' and ton is not None:
            pusa = s.live and s.coma and s.ton == ton      # în Kronos Live e deja în orgă
            s.coma, s.ton = True, ton
            if not pusa:
                s.coma_pe_kronos()

    def alt_sunet(s, sunet):
        """Ai schimbat sunetul sau slotul pe Kronos, cu fereastra deschisă."""
        coma, ton = s.coma, s.ton
        s.incarca(sunet)
        if s.mod == 'toate' and coma:
            s.coma, s.ton = True, ton
            s.coma_pe_kronos()
        else:
            s._coma_lui()

    def alt_mod(s):
        k = ([x for x, _ in MODURI].index(s.mod) + 1) % len(MODURI)
        SETARI['coma_mod'] = MODURI[k][0]
        scrie_setari()
        if s.mod == 'fiecare' and s.coma:
            s.cadru.comele[s.sunet] = s.ton
        spune(MODURI[k][1])

    def schimba(s, param, octeti):
        """Pe Kronos: în modul Set List schimb chiar sunetul din slot, altfel parametrii."""
        k = s.cadru.cauta_kronos()
        if k and k._slot:
            try:
                k.pe_slot(*s.sunet, octeti, doar_tampon=s.live and s.mod == 'fiecare')
                s.cadru.bip()
            except ValueError as e:
                spune(str(e))
        else:
            s.cadru.pe_kronos(param)

    def ton_terta_din_set(s):
        """Tonul pe care e terța: din programul primului timbru de terță."""
        if not s.ed or not s.terte:
            return None
        tip, b, i = s.sunet
        for x in s.ed.timbre(b, i) + [(t, None, None) for t in s.terte]:
            if x[0] in s.terte and x[1]:
                return s.ed.scala('prog', x[1], x[2])[1]
        return None

    def stare(s):
        st = 'Coma pe %s' % TONURI[s.ton] if s.coma else 'Fără comă'
        if s.sunet[0] != 'combi':
            return st
        if not s.terte:
            return st + ', fără timbru de terță'
        if not s.terta:
            return st + ', terța oprită'
        return st + ', terța pe %s' % TONURI[s.ton_t] if s.ton_t is not None else st + ', terța pornită'

    def spune(s, ce=None):
        st = 'Comă pe %s' % TONURI[s.ton] if s.coma else 'Fără comă'
        if s.sunet[0] == 'combi' and s.terte:
            st += ', terță %s' % ('pornită' if s.terta else 'oprită')
        s.arata_stare(ce or st)

    def tasta(s, e):
        k, alt = e.GetKeyCode(), e.AltDown()
        if ord('1') <= k <= ord('7') or wx.WXK_NUMPAD1 <= k <= wx.WXK_NUMPAD7:
            n = k - (ord('1') if k <= ord('7') else wx.WXK_NUMPAD1)
            s.ton = (NOTE[n] + (1 if alt else 0)) % 12
            SETARI['kronos_ton'] = s.ton
            mesaj = TONURI[s.ton]
            if s.coma:
                s.pune_coma()
            if s.terta and s.terte:
                mesaj += s.ton_terta()
                if s.in_set:
                    s.ton_t = s.ton_terta_din_set()
            s.spune(mesaj)
            return True
        if k == ord('A') and not e.ControlDown():
            s.arata_stare(s.stare())
            return True
        if k == ord('M') and not e.ControlDown():
            s.alt_mod()
            return True
        if k == ord('C') and not e.ControlDown():
            s.coma = not s.coma
            s.pune_coma()
            s.spune('Comă pornită' if s.coma else 'Comă oprită')
            return True
        if k == ord('T') and not e.ControlDown():
            if s.sunet[0] != 'combi':
                s.spune('Terța merge doar la combi-uri')
            elif not s.terte:
                s.spune('Combi-ul nu are niciun timbru de terță')
            else:
                s.terta = not s.terta
                tip, b, i = s.sunet
                if s.in_set:
                    s.ed.porneste_timbre(b, i, s.terte, s.terta)
                    s.cadru.set_schimbat()

                def pune(c):
                    for t in s.terte:
                        q = 4802 + t * 188 + 2
                        c[q] = c[q] & 0x1F | (0x20 if s.terta else 0)
                s.schimba(lambda k: k.timbre(s.terte, s.terta), pune)
                s.spune('Terță pornită' if s.terta else 'Terță oprită')
            return True
        return False

    def pune_coma(s):
        """Doar în modul „fiecare cu coma lui” intră și în set; în celelalte două se schimbă numai ce cântă acum."""
        if s.mod == 'fiecare':
            if s.coma:
                s.cadru.comele[s.sunet] = s.ton
            else:
                s.cadru.comele.pop(s.sunet, None)
            if s.in_set:
                s.ed.pune_scala(*s.sunet, *((COMA, s.ton) if s.coma else (EGAL, 0)))
                s.cadru.set_schimbat()
        s.coma_pe_kronos()

    def coma_pe_kronos(s):
        tsc, ton = (COMA, s.ton) if s.coma else (EGAL, 0)
        o = 4793 if s.sunet[0] == 'combi' else 2569
        s.schimba(lambda k: k.scala(tsc, ton), lambda c: c.__setitem__(slice(o, o + 2), bytes((tsc, ton))))

    def ton_terta(s):
        if not s.in_set:
            return ', tonul terței se schimbă doar în set'
        noi = s.ed.ton_terta(s.sunet[1], s.sunet[2], s.ton)
        s.cadru.set_schimbat()
        return ', terța pe copie în %s' % noi[0][0].replace('-', '') if noi else ''


class Transpunere(Mica):
    def __init__(s, cadru, sunet):
        super().__init__(cadru, 'Transpunere', 'Transpunere')
        s.incarca(sunet)
        s.arata_stare(s.text())

    def incarca(s, sunet):
        cadru = s.cadru
        s.sunet, s.ed = sunet, cadru.ed_kronos()
        s.in_set = s.ed is not None and sunet and sunet[0] == 'combi'
        s.live = s.in_set and getattr(s.ed, 'live', False)      # combi-ul însuși pleacă pe Kronos, transpus
        s.semn, s.n, s.ultima, s.baza = 1, cadru.k_transp, (0, 0), None
        if s.mod == 'fiecare':
            cadru.transpune_la(sunet)
            s.n, s.baza = cadru.transpuse.get((sunet, id(s.ed) if s.in_set else 0), (0, None))
            if s.in_set:
                acum = s.ed.transpunere_timbre(*sunet[1:])
                if s.baza is None or acum != [max(-60, min(60, x + s.n)) for x in s.baza]:      # nou, sau schimbat între timp (Ctrl+Z, alt set)
                    s.n, s.baza = 0, acum

    @property
    def mod(s):
        return SETARI.get('transp_mod', 'fiecare')

    def alt_sunet(s, sunet):
        s.cadru.transpune_la(sunet)
        s.incarca(sunet)

    def alt_mod(s):
        k = ([x for x, _ in MODURI_T].index(s.mod) + 1) % len(MODURI_T)
        SETARI['transp_mod'] = MODURI_T[k][0]
        scrie_setari()
        if s.mod == 'fiecare' and s.cadru.k_transp:         # ce cântă acum rămâne transpunerea acestui sunet
            s.cadru.transpuse[s.sunet, id(s.ed) if s.in_set else 0] = 0, None
            n, s.n = s.cadru.k_transp, 0
            s.baza = s.ed.transpunere_timbre(*s.sunet[1:]) if s.in_set else None
            s.pune(n, tacut=True)
        elif s.mod == 'toate' and s.n and not s.cadru.k_transp:     # transpunerea era în combi: o iau de acolo și o pun peste tot
            n = s.n
            s.ed.transpune_combi(s.sunet[1], s.sunet[2], s.baza, 0)
            s.cadru.set_schimbat()
            s.cadru.transpuse.pop((s.sunet, id(s.ed)), None)
            s.pune(n, tacut=True)
        spune(MODURI_T[k][1])

    def text(s):
        return 'Normal' if not s.n else '%s %d' % ('plus' if s.n > 0 else 'minus', abs(s.n))

    def pune(s, n, tacut=False):
        """Doar în modul „fiecare cu a lui” intră și în combi-ul din set; altfel e transpunerea din Global."""
        s.n = max(-12, min(12, n))
        if s.mod == 'fiecare':
            s.cadru.transpuse[s.sunet, id(s.ed) if s.in_set else 0] = s.n, s.baza
            if s.in_set:
                s.ed.transpune_combi(s.sunet[1], s.sunet[2], s.baza, s.n)
                s.cadru.set_schimbat()
        s.cadru.transpune_global(0 if s.mod == 'fiecare' and s.live else s.n)
        if not tacut:
            s.arata_stare(s.text())

    def tasta(s, e):
        k = e.GetKeyCode()
        if k == ord('M'):
            s.alt_mod()
            return True
        if k in (ord('-'), wx.WXK_NUMPAD_SUBTRACT):
            s.semn = -1
            s.arata_stare('minus')
            return True
        if k in (ord('+'), ord('='), wx.WXK_NUMPAD_ADD):
            s.semn = 1
            s.arata_stare('plus')
            return True
        if ord('0') <= k <= ord('9') or wx.WXK_NUMPAD0 <= k <= wx.WXK_NUMPAD9:
            c = k - (ord('0') if k <= ord('9') else wx.WXK_NUMPAD0)
            acum = time.monotonic()
            p, t = s.ultima
            if c == 0 and not (acum - t < 0.6 and p == 1):
                s.pune(0)
            elif acum - t < 0.6 and p == 1 and c <= 2:          # 10, 11, 12
                s.pune(s.semn * (10 + c))
            else:
                s.pune(s.semn * c)
            s.ultima = (c, acum)
            return True
        if k in (wx.WXK_UP, wx.WXK_DOWN):
            s.pune(s.n + (1 if k == wx.WXK_UP else -1))
            return True
        return False
