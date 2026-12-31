"""Efectele unui program sau combi de Kronos: pornite, oprite, intensitate, pe sunet și pe fiecare timbru. Fereastra se deschide cu F8.

Blocurile (verificate pe seturi adevărate): cei 64 de octeți cu setările efectului stau înaintea antetului lui. Antetul: tipul, apoi octetul cu comutatorul (bitul 6).
Intensitatea (Wet/Dry) e în primul octet al setărilor, biții 1-7; la unele efecte are și semn, în bitul 0 al octetului următor."""
import re
import wx
import kronos_lib as kl
from comun import *
from comun import C, S

NUME = '''No Effect|Stereo Dyna Compressor|Stereo Compressor|Stereo Expander|Stereo Multiband Compressor|Stereo Limiter|Multiband Limiter|Stereo Multiband \
Limiter|Stereo Mastering Limiter|Stereo Gate|Stereo Noise Reduction|Stereo Parametric 4-Band EQ|Stereo Graphic 7-Band EQ|Stereo Master 3-Band \
EQ|Stereo Exciter/Enhancer|Stereo Isolator|Stereo Wah/Auto Wah|Stereo Vintage/Custom Wah|Stereo Random Filter|Multi Mode Filter|Stereo Sub \
Oscillator|Talking Modulator|Stereo Decimator|Stereo Analog Record|Stereo Wave Shaper|Piano Body/Damper|Vocoder|Overdrive/Hi-Gain \
Wah|Overdrive/Hyper-Gain Wah|Stereo Guitar Cabinet|Guitar Amp Model + P4EQ|Guitar Amp Model + Cabinet|Stereo Bass Cabinet|Bass Amp Model|Bass Amp \
Model + Cabinet|Bass Amp Tube Drive + Cabinet|Tube PreAmp Modeling|Stereo Tube PreAmp Modeling|Mic Modeling + PreAmp|Stereo Mic Modeling + \
PreAmp|Stereo Chorus|Stereo Harmonic Chorus|Stereo Bi-phase Modulation|Multitap Chorus/Delay 4Taps|Multitap Chorus/Delay 6Taps|Bi \
Chorus|Ensemble|Polysix Ensemble|Stereo Flanger|Stereo Random Flanger|Stereo Envelope Flanger|Stereo Phaser|Stereo Random Phaser|Stereo Envelope \
Phaser|Bi Phaser|Stereo Vibrato|Stereo Auto Fade Modulation|2-Voice Resonator|Doppler|Scratch|Grain Shifter|Stereo Tremolo|Stereo Envelope \
Tremolo|Stereo Auto Pan|Stereo Phaser + Tremolo|Stereo Ring Modulator|Stereo Frequency Shifter|Detune|Pitch Shifter|Stereo Pitch Shifter|Pitch Shifter\
 BPM|Stereo Pitch Shifter BPM|Pitch Shift Modulation|Organ Vibrato/Chorus|Rotary Speaker|Rotary Speaker Pro OD|Rotary Speaker Pro CX|L/C/R Delay|L/C/R\
 Long Delay|Stereo/Cross Delay|Stereo/Cross Long Delay|Stereo Multitap Delay|Stereo Modulation Delay|Stereo Dynamic Delay|Stereo Auto Panning \
Delay|Tape Echo|Multiband Modulation Delay|Reverse Delay|Hold Delay|Auto Reverse|Sequence BPM Delay|L/C/R BPM Delay|L/C/R BPM Long Delay|Stereo BPM \
Delay|Stereo BPM Long Delay|Stereo BPM Multitap Delay|Stereo BPM Modulation Delay|Stereo BPM Auto Panning Delay|Tape Echo BPM|Reverse BPM \
Delay|O-verb|Reverb Hall|Reverb Smooth Hall|Reverb Wet Plate|Reverb Dry Plate|Reverb Room|Reverb Bright Room|Early Reflections|Early Reflections Hi \
Dens|P4EQ - Exciter|P4EQ - Wah|P4EQ - Chorus/Flanger|P4EQ - Phaser|P4EQ - Multitap Delay|Compressor - Wah|Compressor - Amp Simulation|Compressor - \
OD/Hi-Gain|Compressor - P4EQ|Compressor - Chorus/Flanger|Compressor - Phaser|Compressor - Multitap Delay|Limiter - P4EQ|Limiter - \
Chorus/Flanger|Limiter - Phaser|Limiter - Multitap Delay|Exciter - Compressor|Exciter - Limiter|Exciter - Chorus/Flanger|Exciter - Phaser|Exciter - \
Multitap Delay|OD/Hi-Gain - Amp Simulation|OD/Hi-Gain - Chorus/Flanger|OD/Hi-Gain - Phaser|OD/Hi-Gain - Multitap Delay|Wah - Amp Simulation|Decimator \
- Amp Simulation|Decimator - Compressor|Amp Simulation - Tremolo|Chorus/Flanger - Multitap Delay|Phaser - Chorus/Flanger|Reverb - Gate|P4EQ // \
P4EQ|P4EQ // Compressor|P4EQ // Limiter|P4EQ // Exciter|P4EQ // OD/Hi-Gain|P4EQ // Wah|P4EQ // Chorus/Flanger|P4EQ // Phaser|P4EQ // Multitap BPM \
Delay|Compressor // Compressor|Compressor // Limiter|Compressor // Exciter|Compressor // OD/Hi-Gain|Compressor // Wah|Compressor // \
Chorus/Flanger|Compressor // Phaser|Compressor // Multitap BPM Delay|Limiter // Limiter|Limiter // Exciter|Limiter // OD/Hi-Gain|Limiter // \
Wah|Limiter // Chorus/Flanger|Limiter // Phaser|Limiter // Multitap BPM Delay|Exciter // Exciter|Exciter // OD/Hi-Gain|Exciter // Wah|Exciter // \
Chorus/Flanger|Exciter // Phaser|Exciter // Multitap BPM Delay|OD/Hi-Gain // OD/Hi-Gain|OD/Hi-Gain // Wah|OD/Hi-Gain // Chorus/Flanger|OD/Hi-Gain // \
Phaser|OD/Hi-Gain // Multitap BPM Delay|Wah // Wah|Wah // Chorus/Flanger|Wah // Phaser|Wah // Multitap BPM Delay|Chorus/Flanger // \
Chorus/Flanger|Chorus/Flanger // Phaser|Chorus/Flanger // Multitap BPM Delay|Phaser // Phaser|Phaser // Multitap BPM Delay|Multitap BPM Delay // \
Multitap BPM Delay|Small Phase|Orange Phase|Black Phase|Vintage Chorus|Black Chorus|EP Chorus|Vintage Flanger|Red Comp|Vox Wah|Stereo EP \
Cabinet|Rotary Speaker Amp Model|Rotary Speaker Pro CX Custom'''.split('|')
CU_SEMN = {96, 40, 42, 45, 48, 49, 18, 50, 51, 52, 53, 54, 56, 82}
ANTET = [88 + 74 * k for k in range(12)] + [976, 1044, 1116, 1184]
LOC = ['Insert %d' % (k + 1) for k in range(12)] + ['Master 1', 'Master 2', 'Total 1', 'Total 2']
INTOARCERE = {12: 1048, 13: 1049}           # cât se aude din efectul master
SFARSIT = 1189
FEL = {'reverb': re.compile('reverb|o-verb|early refl', re.I), 'delay': re.compile('delay|echo', re.I)}
BUS, SEND = 29, (15, 16)                    # în timbru


def nume(t):
    n = NUME[t] if t < len(NUME) else 'Efectul %d' % t
    return n + ', reverb' if re.match('O-verb|Early', n) else n


def intensitate(c, k):
    """-100..100. c: octeții programului sau ai combi-ului."""
    h = ANTET[k]
    v = c[h - 64] >> 1
    if c[h] in CU_SEMN and c[h - 63] & 1:
        v -= 128
    return v


def efecte(c):
    """[(k, tipul, pornit, intensitatea)] doar locurile în care e un efect."""
    return [(k, c[h], bool(c[h + 1] & 64), intensitate(c, k)) for k, h in enumerate(ANTET) if c[h]]


def pune_pornit(c, k, x):
    h = ANTET[k] + 1
    c[h] = c[h] | 64 if x else c[h] & ~64 & 255


def pune_intensitate(c, k, v):
    h = ANTET[k]
    v = max(-100 if c[h] in CU_SEMN else 0, min(100, v))
    c[h - 64] = c[h - 64] & 1 | (v & 127) << 1
    if c[h] in CU_SEMN:
        c[h - 63] = c[h - 63] & ~1 | (v < 0)
    return v


def _tq(t):
    return kl.TIMBRES + t * kl.TIMBRE_SIZE


def trimiteri(c, t):
    """Unde stau trimiterile spre cele două efecte master ale timbrului: la el, sau la ultimul insert prin care trece."""
    k = c[_tq(t) + BUS] & 31
    if not 1 <= k <= 12:
        return tuple(_tq(t) + x for x in SEND)
    k -= 1
    while c[ANTET[k] + 1] & 128 and k < (c[ANTET[k] + 2] & 15) - 1 < 12:        # legat la alt insert
        k = (c[ANTET[k] + 2] & 15) - 1
    return ANTET[k] + 6, ANTET[k] + 7


def fara_efecte(c, t):
    q = _tq(t)
    return c[q + BUS] & 0x9F == 0 and not c[q + SEND[0]] and not c[q + SEND[1]]


def parametri(tip, a, b):
    """[(TYP, SOC, PID, valoarea)] ca obiectul a să devină b, sau None dacă diferă și ceva din afara lor."""
    E, X = (23, 24) if tip == 'combi' else (6, 7)
    x, L = bytearray(a), []

    def octet(o, typ, soc, pid, masca=255, jos=0):
        if (x[o] ^ b[o]) & masca:
            x[o] = x[o] & ~masca & 255 | b[o] & masca
            L.append((typ, soc, pid, (b[o] & masca) >> jos))
    for k, h in enumerate(ANTET):
        octet(h + 1, E, k, 0, 64, 6)
        if a[h] == b[h] and intensitate(a, k) != intensitate(b, k):
            x[h - 64:h - 62] = b[h - 64:h - 62]
            L.append((E, k, 1, intensitate(b, k)))
        if k < 12:
            octet(h + 6, X, k, 7)
            octet(h + 7, X, k, 8)
        elif k in INTOARCERE:
            octet(INTOARCERE[k], X, k, 9)
    if tip == 'combi':
        for t in range(16):
            q = _tq(t)
            octet(q + BUS, 4, t, 0, 31)
            octet(q + BUS, 4, t, 5, 128, 7)
            octet(q + SEND[0], 4, t, 3)
            octet(q + SEND[1], 4, t, 4)
    return L if x == b else None


TASTE_E = [('Pornește sau oprește efectul', 'Spațiu', (0, wx.WXK_SPACE), 'comuta'),
           ('Toate efectele, oprite sau pornite la loc', 'A', (0, ord('A')), lambda s: s.toate(None)),
           ('Reverb-urile, oprite sau pornite', 'R', (0, ord('R')), lambda s: s.toate('reverb')),
           ('Delay-urile, oprite sau pornite', 'D', (0, ord('D')), lambda s: s.toate('delay')),
           ('Intensitate mai mare', 'Dreapta', (0, wx.WXK_RIGHT), lambda s: s.mai(1)),
           ('Intensitate mai mică', 'Stânga', (0, wx.WXK_LEFT), lambda s: s.mai(-1)),
           ('Intensitate mai mare cu 10', 'Ctrl+Dreapta', (C, wx.WXK_RIGHT), lambda s: s.mai(10)),
           ('Intensitate mai mică cu 10', 'Ctrl+Stânga', (C, wx.WXK_LEFT), lambda s: s.mai(-10)),
           ('Scrie intensitatea…', 'Enter', (0, wx.WXK_RETURN), 'scrie'),
           ('Volumul efectului master, mai tare', 'Shift+Dreapta', (S, wx.WXK_RIGHT), lambda s: s.volum(5)),
           ('Volumul efectului master, mai încet', 'Shift+Stânga', (S, wx.WXK_LEFT), lambda s: s.volum(-5)),
           ('Spune tot despre efect', 'F4', (0, wx.WXK_F4), 'f4'),
           ('Anulează', 'Ctrl+Z', (C, ord('Z')), lambda s: s.istoric(False)),
           ('Refă', 'Ctrl+Y', (C, ord('Y')), lambda s: s.istoric(True))]
TASTE_T = [('Efectele timbrului, oprite sau pornite la loc', 'Spațiu', (0, wx.WXK_SPACE), 'timbru'),
           ('Mai mult spre Master 1', 'Dreapta', (0, wx.WXK_RIGHT), lambda s: s.trimite(0, 5)),
           ('Mai puțin spre Master 1', 'Stânga', (0, wx.WXK_LEFT), lambda s: s.trimite(0, -5)),
           ('Mai mult spre Master 2', 'Shift+Dreapta', (S, wx.WXK_RIGHT), lambda s: s.trimite(1, 5)),
           ('Mai puțin spre Master 2', 'Shift+Stânga', (S, wx.WXK_LEFT), lambda s: s.trimite(1, -5)),
           ('Spune prin ce efecte trece', 'F4', (0, wx.WXK_F4), 'f4_timbru'),
           ('Anulează', 'Ctrl+Z', (C, ord('Z')), lambda s: s.istoric(False)),
           ('Refă', 'Ctrl+Y', (C, ord('Y')), lambda s: s.istoric(True))]


class Efecte(Fereastra):
    def __init__(s, parinte, cadru, ed, sunet, urmareste=False, timbru=None):
        super().__init__(parinte, 'Efecte', (620, 560))
        s.cadru, s.ed, s.urmareste = cadru, ed, urmareste
        s.taste, s._ceas, s.fara_sunet = {}, None, False
        s.le = eticheta(s, s.b, 'Efecte:', lambda: ListaSimpla(s, multi=False), 1)
        s.lt = eticheta(s, s.b, 'Timbre:', lambda: ListaSimpla(s, multi=False), 1)
        f = lambda T: [(t, sc, k, (lambda x=x: x(s)) if callable(x) else getattr(s, x)) for t, sc, k, x in T]
        s.comenzi(s.le, f(TASTE_E), ('Toate efectele, oprite sau pornite la loc',))
        s.comenzi(s.lt, f(TASTE_T), ('-',))
        s.butoane(('Închide', None))
        s.le.Bind(wx.EVT_LIST_ITEM_FOCUSED, lambda e: (e.Skip(), s.randuri()))
        s.lt.Bind(wx.EVT_LIST_ITEM_FOCUSED, lambda e: (e.Skip(), s.randuri()))
        s.Bind(wx.EVT_CHAR_HOOK, s._tasta)
        s.le.Bind(wx.EVT_CHAR, s._litera)
        s.incarca(sunet)
        s.leaga()
        if timbru is not None:
            s.lt.alege([timbru], timbru)
            s.lt.SetFocus()
        else:
            s.le.SetFocus()

    sectiune_ajutor = 'k_efecte'
    comenzi, cu_f1, sigur, _tasta = Pagina.comenzi, Pagina.cu_f1, Pagina.sigur, Pagina._tasta

    def _litera(s, e):
        k = e.GetUnicodeKey()
        f = s.taste[s.le].get((0, k - 32 if 97 <= k <= 122 else k)) if not e.ControlDown() and not e.AltDown() and chr(k).isalpha() else None
        s.sigur(f) if f else e.Skip()

    def titlu(s):
        s.cadru.titlu()

    def incarca(s, sunet):
        s.sunet, s.inceput = sunet, len(s.ed._istoric)
        s.o, s.z = s.ed._off(*sunet)
        s.SetTitle('Efectele din ' + s.ed.nume(*sunet))
        s.lt.Enable(sunet[0] == 'combi')
        s.randuri(True)

    def arata(s):
        vechi, s.cadru.vie = s.cadru.vie, s
        try:
            s.ShowModal()
        finally:
            s.cadru.vie = vechi
            s.suna()
            s.ed.sunat = None
        s.Destroy()

    # --- ce se aude pe Kronos
    def leaga(s):
        k = s.cadru.cauta_kronos()
        try:
            s.canta = bool(k) and k.performanta() == s.sunet
            if s.canta:
                k.afla_modul()
        except Exception:
            s.canta = False
        s.trimis = s.octeti()

    def alt_sunet(s, v):
        """Ai schimbat sunetul pe Kronos cât fereastra e deschisă."""
        if s.urmareste and v != s.sunet and not s.ed.e_gol(*v):
            s.suna()
            s.incarca(v)
        s.canta, s.fara_sunet, s.ed.sunat = v == s.sunet, False, None
        s.trimis = s.octeti()

    def octeti(s):
        return bytearray(s.ed.d[s.o:s.o + s.z])

    def suna(s):
        if s._ceas:
            s._ceas.Stop()
            s._ceas = None
        k, nou = s.cadru.kronos, s.octeti()
        if not k or not s.canta or nou == s.trimis:
            s.trimis = nou
            return
        ok = False
        try:
            L = parametri(s.sunet[0], s.trimis, nou)
            if k.mod == s.sunet[0] and not k._slot and L is not None:
                k.parametri(L)
                ok = True
            elif not s.fara_sunet:
                def pune(c):
                    c[24:SFARSIT] = nou[24:SFARSIT]
                    if s.sunet[0] == 'combi':
                        for t in range(16):
                            for x in (BUS,) + SEND:
                                c[_tq(t) + x] = nou[_tq(t) + x]
                ok = k.pe_slot(*s.sunet, pune, doar_tampon=True)
        except Exception as e:
            if not isinstance(e, ValueError):
                noteaza_eroarea()
        if ok:
            s.trimis = nou
            s.cadru.bip()
        else:
            s.fara_sunet, s.ed.sunat = True, None
            if getattr(s.ed, 'live', False):
                s.ed.reincarca_sunetul()

    def pune(s, eticheta, c, spus, contopeste=False):
        """c: octeții noi ai sunetului."""
        if s.canta and not s.fara_sunet and getattr(s.ed, 'live', False):
            s.ed.sunat = s.sunet
        s.ed.pune_octeti(eticheta, s.o, c, contopeste)
        s.cadru.set_schimbat()
        if s._ceas:
            s._ceas.Stop()
        s._ceas = wx.CallLater(80, s.suna)
        spune(spus)

    # --- listele
    def rand(s, k, t, pornit, v):
        return '%s, %s: %s, %s' % (nume(t), LOC[k], 'pornit' if pornit else 'oprit', s.spus_v(v))

    def spus_v(s, v):
        return '%s%d la sută' % ('minus ' if v < 0 else '', abs(v))

    def rand_t(s, c, t):
        q = _tq(t)
        v = s.ed.timbru(*s.sunet[1:], t)
        b = kl.ID_PB.get(v['banca'])
        r = '%d, %s' % (t + 1, (s.ed.nume('prog', b, v['program']) or 'gol') if b in s.ed.p.pidx else 'program GM %d' % v['program'])
        if not v['stare']:
            return r + ', timbru oprit'
        if fara_efecte(c, t):
            return r + ', fără efecte'
        k = c[q + BUS] & 31
        a, b = trimiteri(c, t)
        return r + (', prin Insert %d' % k if 1 <= k <= 12 else '') + ', Master 1 %d, Master 2 %d' % (c[a], c[b])

    def randuri(s, din_nou=False):
        """Rândul pe care stai se rescrie abia când pleci de pe el, ca NVDA să nu-l citească de două ori."""
        c = s.octeti()
        s.E = efecte(c)
        for l, R in ((s.le, [s.rand(*x) for x in s.E] or ['Niciun efect']),
                     (s.lt, [s.rand_t(c, t) for t in range(16)] if s.sunet[0] == 'combi' else [])):
            if din_nou or l.GetItemCount() != len(R):
                i = l.GetFocusedItem()
                l.pune([(r,) for r in R], min(max(0, i), max(0, len(R) - 1)))
                continue
            for i, r in enumerate(R):
                if (i != l.GetFocusedItem() or not l.HasFocus()) and l.GetString(i) != r:
                    l.SetString(i, r)

    def ales(s):
        if not s.E:
            raise ValueError('Sunetul acesta nu are niciun efect.')
        return s.E[max(0, min(s.le.GetFocusedItem(), len(s.E) - 1))][0]

    # --- comenzile pe efecte
    def comuta(s):
        k, c = s.ales(), s.octeti()
        x = not c[ANTET[k] + 1] & 64
        pune_pornit(c, k, x)
        s.pune('comutarea efectului', c, 'Pornit' if x else 'Oprit')

    def _cheie(s, ce):
        return '%s|%s %s %d|%s' % (s.ed.id, *s.sunet, ce)

    def _tine(s, ce, v):
        """Ce era pornit se ține minte și după închidere, ca să se poată porni la loc."""
        T = SETARI.setdefault('efecte', {})
        T.pop(s._cheie(ce), None)
        T[s._cheie(ce)] = v
        while len(T) > 2000:
            T.pop(next(iter(T)))
        scrie_setari()

    def toate(s, fel):
        c = s.octeti()
        L = [x for x in efecte(c) if not fel or FEL[fel].search(nume(x[1]))]
        cum = {None: 'Toate efectele', 'reverb': 'Reverb', 'delay': 'Delay'}[fel]
        if not L:
            raise ValueError('Sunetul acesta nu are %s.' % (fel or 'niciun efect'))
        P = [k for k, _, x, _ in L if x]
        if P:
            s._tine(fel or 'toate', P)
            for k in P:
                pune_pornit(c, k, False)
        else:
            T = {x[0] for x in L}
            V = T & set(SETARI.get('efecte', {}).get(s._cheie(fel or 'toate'), []))
            if not V and not fel:
                raise ValueError('Toate efectele sunt deja oprite. Pornește cu Spațiu pe care îl vrei.')
            V = V or T
            for k in V:
                pune_pornit(c, k, True)
        s.pune('comutarea efectelor', c, '%s %s' % (cum, ('oprite' if P else 'pornite la loc') if not fel else 'oprit' if P else 'pornit'))
        s.randuri(True)

    def mai(s, d):
        k, c = s.ales(), s.octeti()
        v = pune_intensitate(c, k, intensitate(c, k) + d)
        s.pune('intensitatea efectului', c, s.spus_v(v), True)

    def scrie(s):
        k, c = s.ales(), s.octeti()
        n = cere_numar(s, 'Intensitatea, la sută', abs(intensitate(c, k)), 0, 100)
        if n is not None:
            s.pune('intensitatea efectului', c, s.spus_v(pune_intensitate(c, k, -n if intensitate(c, k) < 0 else n)))
            s.randuri(True)

    def volum(s, d):
        k, c = s.ales(), s.octeti()
        if k not in INTOARCERE:
            raise ValueError('Volum separat au doar efectele Master 1 și Master 2. La celelalte schimbi intensitatea.')
        o = INTOARCERE[k]
        c[o] = max(0, min(127, c[o] + d))
        s.pune('volumul efectului', c, 'Volum %d' % c[o], True)

    def f4(s):
        k, c = s.ales(), s.octeti()
        t = s.rand(k, c[ANTET[k]], c[ANTET[k] + 1] & 64, intensitate(c, k))
        if k in INTOARCERE:
            t += ', volum %d' % c[INTOARCERE[k]]
        elif k < 12 and s.sunet[0] == 'combi':
            T = [str(x + 1) for x in range(16) if c[_tq(x) + 2] >> 5 and c[_tq(x) + BUS] & 31 == k + 1]
            t += ', intră timbrele ' + ', '.join(T) if len(T) > 1 else ', intră timbrul ' + T[0] if T else ', niciun timbru nu intră direct'
        spune(t)

    # --- comenzile pe timbre
    @property
    def t(s):
        return max(0, s.lt.GetFocusedItem())

    def timbru(s):
        t, c = s.t, s.octeti()
        q, ce = _tq(t), 'timbrul %d' % s.t
        O = [q + BUS, q + SEND[0], q + SEND[1]]
        if fara_efecte(c, t):
            V = SETARI.get('efecte', {}).get(s._cheie(ce))
            if not V:
                raise ValueError('Timbrul acesta nu avea efecte dinainte. Cu dreapta și Shift dreapta îi dai din Master 1 și Master 2.')
            for o, v in zip(O, V):
                c[o] = v
            s.pune('efectele timbrului', c, 'Efectele timbrului %d pornite la loc' % (t + 1))
            return
        s._tine(ce, [c[o] for o in O])
        c[O[0]] &= 0x60
        c[O[1]] = c[O[2]] = 0
        s.pune('efectele timbrului', c, 'Timbrul %d fără efecte' % (t + 1))

    def trimite(s, m, d):
        t, c = s.t, s.octeti()
        o = trimiteri(c, t)[m]
        c[o] = max(0, min(127, c[o] + d))
        k = c[_tq(t) + BUS] & 31
        cu = [str(x + 1) for x in range(16) if x != t and c[_tq(x) + 2] >> 5 and trimiteri(c, x)[m] == o] if 1 <= k <= 12 else []
        s.pune('trimiterea spre Master %d' % (m + 1), c, 'Master %d, %d%s' % (m + 1, c[o], ', la fel și pentru timbrul ' + ', '.join(cu) if cu else ''), True)

    def f4_timbru(s):
        t, c = s.t, s.octeti()
        T, k = [], (c[_tq(t) + BUS] & 31) - 1
        while 0 <= k < 12:
            h = ANTET[k]
            if c[h]:
                T.append(s.rand(k, c[h], c[h + 1] & 64, intensitate(c, k)))
            n = (c[h + 2] & 15) - 1
            k = n if c[h + 1] & 128 and n > k else -1
        for m, o in enumerate(trimiteri(c, t)):
            h = ANTET[12 + m]
            if c[h]:
                T.append('spre %s, %s, %d' % (nume(c[h]), LOC[12 + m], c[o]))
        spune('. '.join(T) if T and not fara_efecte(c, t) else 'Timbrul %d nu trece prin niciun efect' % (t + 1))

    def istoric(s, refa):
        if not refa and len(s.ed._istoric) <= s.inceput:
            spune('Nimic de anulat aici')
            return
        e = s.ed.refa() if refa else s.ed.anuleaza()
        if not e:
            spune('Nimic de refăcut')
            return
        s.cadru.set_schimbat()
        s.suna()
        s.randuri(True)
        spune('%s: %s' % ('Refăcut' if refa else 'Anulat', e))
