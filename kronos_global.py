"""Setările din Global, așa cum sunt scrise în fișierul PCG (Korg, Global.txt): motorul și tabul Global.

Bucata GLB1 are 24708 octeți. Kronos-ul nu ține în ea protecția memoriei, System Clock și KSC Auto-Load (manualul, Save PCG)."""
import wx
from comun import *
from comun import C

NOTE = ['Do', 'Do diez', 'Re', 'Re diez', 'Mi', 'Fa', 'Fa diez', 'Sol', 'Sol diez', 'La', 'La diez', 'Si']
NU_DA = ['oprit', 'pornit']
DA_NU = ['pornit', 'oprit']                                 # Korg are setarea pe dos: „All KARMA Off”
CANALE = ['%d' % k for k in range(1, 17)]
_RT = ['RT Knob %d' % k for k in range(1, 9)]
_KS = ['KARMA Slider %d' % k for k in range(1, 9)]
PEDALA = ['nimic', 'volumul general', 'Foot Pedal', 'timpul de Portamento', 'volumul', 'balansul după efecte', 'balansul', 'Expression',
          'FX Control 1', 'FX Control 2', 'MFX Send 1', 'MFX Send 2', 'joystick în sus', 'joystick în jos', 'Ribbon', 'Value Slider'] + _RT + _KS
BUTON = ['nimic', 'Foot Switch', 'Portamento', 'Sostenuto', 'Soft', 'Program Up, sunetul următor', 'Program Down, sunetul dinainte', 'Song Start și Stop',
         'Song Punch In și Out', 'Tap Tempo', 'KARMA pornit și oprit', 'KARMA Latch', 'KARMA Scene', 'joystick în sus', 'joystick în jos', 'Ribbon',
         'Value Slider'] + _RT + ['SW1', 'SW2'] + _KS + ['KARMA Switch %d' % k for k in range(1, 9)] + ['Pad %d' % k for k in range(1, 9)] + ['Value Inc', 'Value Dec', 'Chord']
_M, _F = 24577, 24578

# (cheia, numele, octetul, bitul, câți biți, valorile sau (minim, maxim, ce se adaugă la afișare))
GRUPE = [
    ('MIDI', [
        ('exclusiv', 'Enable Exclusive, legătura cu laptopul', _F, 5, 1, NU_DA),
        ('program', 'Program Change', _F, 0, 1, NU_DA),
        ('banca', 'Bank Change', _F, 1, 1, NU_DA),
        ('combi', 'Combination Change', _F, 2, 1, NU_DA),
        ('control', 'Control Change', _F, 4, 1, NU_DA),
        ('after', 'Aftertouch', _F, 3, 1, NU_DA),
        ('start', 'Trimite Start și Stop', _F, 6, 1, NU_DA),
        ('canal', 'Canalul MIDI global', 24576, 0, 8, CANALE),
        ('local', 'Local Control, clapele cântă sunetele din orgă', _M, 0, 1, NU_DA),
        ('note', 'Ce note primește', 24579, 0, 2, ['toate', 'doar cele pare', 'doar cele impare']),
        ('convert', 'Convert Position, unde lucrează transpunerea', 4, 2, 1, ['Pre MIDI', 'Post MIDI']),
        ('tobe_canal', 'Canalul Drum Track în programe', 24619, 0, 4, CANALE),
        ('tobe_out', 'Drum Track trimite MIDI', 24619, 4, 1, NU_DA)]),
    ('General', [
        ('ton', 'Master Tune, în cenți', 0, 0, 8, (-50, 50, 0)),
        ('transp', 'Transpunerea generală, în semitonuri', 1, 0, 8, (-12, 12, 0)),
        ('transp_scala', 'Transpunerea timbrelor', 24699, 0, 1, ['rămâne în scala aleasă', 'mută și scala']),
        ('velocity', 'Curba de apăsare a clapelor', 2, 0, 8, (1, 9, 1)),
        ('after_curba', 'Curba de Aftertouch', 3, 0, 8, (1, 8, 1)),
        ('beep', 'Bipul la atingerea ecranului', _M, 6, 1, NU_DA),
        ('pornire', 'La pornire deschide', _M, 5, 1, ['primul combi', 'ce era deschis ultima dată']),
        ('mute', 'Mute la timbre', 24579, 2, 1, ['Studio, oprește doar sunetul', 'Live, oprește notele']),
        ('butoane', 'Butoanele și sliderele', 4, 6, 1, ['Jump, schimbă imediat', 'Catch, schimbă după ce ajung la valoare']),
        ('netezire', 'Netezirea textului pe ecran', 24700, 0, 2, ['oprită', 'mică', 'mare']),
        ('metre', 'Indicatoarele de nivel de pe ecran', 24700, 2, 1, DA_NU)]),
    ('KARMA și Drum Track', [
        ('karma', 'KARMA', 4, 5, 1, DA_NU),
        ('tobe', 'Drum Track', 9, 6, 1, DA_NU),
        ('karma_prog', 'La alt program ia și setările lui KARMA', 4, 3, 1, NU_DA),
        ('karma_combi', 'La alt combi ia și setările lui KARMA', 4, 4, 1, NU_DA),
        ('karma_out', 'KARMA trimite MIDI', 9, 2, 1, NU_DA),
        ('karma_in', 'KARMA primește MIDI', 9, 3, 1, NU_DA)]),
    ('Pedale', [
        ('buton', 'Pedala buton face', 5, 0, 8, BUTON),
        ('pedala', 'Pedala de picior face', 6, 0, 8, PEDALA),
        ('pedala_mod', 'Pedala de picior la alt sunet', 9, 7, 1, ['rămâne unde e', 'pornește de la maxim']),
        ('damper', 'Pedala de sustain', 4, 1, 1, ['obișnuită, ca la Korg', 'inversată']),
        ('buton_pol', 'Pedala buton', 4, 0, 1, ['obișnuită, ca la Korg', 'inversată'])])]
GRUPE += [('Scala de utilizator %02d%s' % (k, ', cea de comă' if k == 1 else ''),
           [('scala%d_%d' % (k, n), NOTE[n], 12592 + 12 * k + n, 0, 8, (-99, 99, 0)) for n in range(12)]) for k in range(16)]
CAMP = {x[0]: x for _, L in GRUPE for x in L}
LAPTOP = ('exclusiv', 'program', 'banca', 'combi', 'control', 'local')


def citeste(ed, cheie):
    """Valoarea brută, sau None dacă setul nu are Global."""
    if ed.glob is None:
        return None
    _, _, o, bit, n, V = CAMP[cheie]
    x = ed.d[ed.glob + o] >> bit & (1 << n) - 1
    return x - 256 if isinstance(V, tuple) and V[0] < 0 and x > 127 else x


def pune(ed, valori, eticheta='setarea din Global'):
    with ed.actiune(eticheta):
        for cheie, x in valori.items():
            _, _, o, bit, n, _ = CAMP[cheie]
            m = (1 << n) - 1
            v = ed.d[ed.glob + o]
            ed._w(ed.glob + o, bytes((v & ~(m << bit) & 255 | (x & m) << bit,)))


def limite(cheie):
    V = CAMP[cheie][5]
    return (0, len(V) - 1) if isinstance(V, list) else (V[0] - V[2], V[1] - V[2])


def spus(cheie, x):
    V = CAMP[cheie][5]
    if isinstance(V, list):
        return V[x] if 0 <= x < len(V) else 'altă valoare, %d' % x
    x += V[2]
    return 'minus %d' % -x if x < 0 else 'plus %d' % x if x and V[0] < 0 else '%d' % x


class Global(Pagina):
    def __init__(s, parinte, sec):
        super().__init__(parinte, sec)
        s.g = eticheta(s, s.b, 'Grupa:', lambda: wx.Choice(s, choices=[n for n, _ in GRUPE]))
        s.g.SetSelection(0)
        s.g.Bind(wx.EVT_CHOICE, lambda e: s.randuri(0))
        s.l = eticheta(s, s.b, 'Setări:', lambda: ListaSimpla(s, multi=False), 1)
        s.comenzi(s.l, [('Alege valoarea…', 'Enter', (0, wx.WXK_RETURN), s.alege),
                        ('Pornește sau oprește, ori valoarea următoare', 'Spațiu', (0, wx.WXK_SPACE), s.comuta),
                        ('Valoarea mai mare', 'Dreapta', (0, wx.WXK_RIGHT), lambda: s.pas(1)),
                        ('Valoarea mai mică', 'Stânga', (0, wx.WXK_LEFT), lambda: s.pas(-1)),
                        ('Pornește tot ce trebuie pentru laptop', 'Ctrl+P', (C, ord('P')), s.laptop)],
                  ('Alege valoarea…', 'Pornește tot ce trebuie pentru laptop'))
        s.l.Bind(wx.EVT_LIST_ITEM_FOCUSED, lambda e: (e.Skip(), s.randuri()))

    @property
    def L(s):
        return GRUPE[max(0, s.g.GetSelection())][1]

    def goleste(s):
        super().goleste()
        s.l.DeleteAllItems()

    def reincarca(s):
        if s.ed.glob is None:
            s.l.DeleteAllItems()
            spune('În Kronos Live nu pot schimba Global. Aici se schimbă doar în seturile de pe laptop.' if getattr(s.ed, 'live', False) else 'Setul nu are partea de Global.')
            return
        s.randuri(max(0, s.l.GetFocusedItem()))

    def randuri(s, focus=None):
        """Rândul pe care stai se rescrie când pleci de pe el, ca NVDA să nu-l citească de două ori."""
        if not s.ed or s.ed.glob is None:
            return
        R = ['%s: %s' % (x[1], spus(x[0], citeste(s.ed, x[0]))) for x in s.L]
        if focus is not None or s.l.GetItemCount() != len(R):
            s.l.pune([(r,) for r in R], min(focus or 0, len(R) - 1))
            return
        for k, r in enumerate(R):
            if k != s.l.GetFocusedItem() and s.l.GetString(k) != r:
                s.l.SetString(k, r)

    def cheia(s):
        if s.ed.glob is None:
            raise ValueError('Global se schimbă doar în seturile de pe laptop.')
        return s.L[max(0, s.l.GetFocusedItem())][0]

    def schimba(s, cheie, x):
        if x != citeste(s.ed, cheie):
            pune(s.ed, {cheie: x})
            s.sec.schimbat(s)
        spune(spus(cheie, x))

    def pas(s, d):
        k = s.cheia()
        a, b = limite(k)
        s.schimba(k, max(a, min(b, citeste(s.ed, k) + d)))

    def comuta(s):
        k = s.cheia()
        if not isinstance(CAMP[k][5], list):
            raise ValueError('Aici e un număr. Îl schimbi cu stânga și dreapta, sau Enter ca să-l scrii.')
        s.schimba(k, (citeste(s.ed, k) + 1) % len(CAMP[k][5]))

    def alege(s):
        k = s.cheia()
        V, x = CAMP[k][5], citeste(s.ed, k)
        if isinstance(V, list):
            d = wx.SingleChoiceDialog(s, CAMP[k][1] + ':', CAMP[k][1], [v[:1].upper() + v[1:] for v in V])
            d.SetSelection(x if x < len(V) else 0)
            nou = d.GetSelection() if d.ShowModal() == wx.ID_OK else None
            d.Destroy()
        else:
            t = cere_text(s, '%s, de la %d la %d' % (CAMP[k][1], V[0], V[1]), str(x + V[2]))
            if t is None:
                return
            try:
                nou = int(t.replace('minus', '-').replace(' ', ''))
            except ValueError:
                nou = V[1] + 1
            if not V[0] <= nou <= V[1]:
                raise ValueError('Scrie un număr de la %d la %d.' % V[:2])
            nou -= V[2]
        if nou is not None:
            s.schimba(k, nou)
            s.randuri(s.l.GetFocusedItem())

    def laptop(s):
        s.cheia()
        L = [k for k in LAPTOP if citeste(s.ed, k) != 1]
        canal = citeste(s.ed, 'canal')
        bun = s.sec.cadru.canal_kronos()
        T = 'Totul era deja pornit' if not L else 'Am pornit ' + ', '.join(CAMP[k][1].split(',')[0] for k in L)
        if L:
            pune(s.ed, dict.fromkeys(L, 1), 'pornirea MIDI din Global')
            s.sec.schimbat(s)
        if canal != bun:
            T += '. Atenție, setul are canalul global %d, iar aplicația e pe %d' % (canal + 1, bun + 1)
        s.randuri(max(0, s.l.GetFocusedItem()))
        spune(T)
