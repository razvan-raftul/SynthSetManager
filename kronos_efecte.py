"""Traduce efectele Kronos în ce știe motor.c. Parametrii vin din efecte_korg.json (făcut din Effect.txt), după numele lor."""
import json, math, os, re
import efecte as ef

GAIN, EQ, DYN, TUB, OD, COR, FAZ, DEL, REV, ER, TREM, WAH, TALK, DEC, PIT, EXC, REZ, ROT, RING, ENS, MULTE = range(21)
_T = None


def tabel():
    global _T
    if _T is None:
        import comun
        _T = {int(k): v for k, v in json.load(open(os.path.join(comun.AICI, 'efecte_korg.json'), encoding='utf-8')).items()}
    return _T


def parametri(tip, d):
    """{nume: valoare brută} din cei 64 de octeți ai efectului."""
    x = int.from_bytes(bytes(d[:64]), 'little')
    out = {}
    for n, a, l, s in tabel().get(tip, ()):
        v = x >> a & (1 << l) - 1
        out[n] = v - (1 << l) if s and v >> l - 1 else v
    return out


def lfo(v):
    return .02 * v if v <= 150 else 3 + .1 * (v - 150) if v <= 220 else 10 + (v - 220)


def q10(v):
    return .5 + .1 * v


def fr(v, a, b, mx):
    return a * (b / a) ** (v / mx)


def ms50(v):
    return (v * .1 if v <= 100 else 10 + v - 100) / 1000


def rap(v):
    return 1 + v / 10 if v <= 90 else 1000 if v >= 131 else 10 + v - 90


def dB(v):
    return 10 ** (v / 20)


NOTA = (.125, 1 / 6, .25, 1 / 3, .5, 2 / 3, 1, 4 / 3, 2, 4)
BANDE = {0: (80, 200, 500, 1250, 3200, 8000, 14000), 1: (80, 250, 630, 1600, 4000, 8000, 12500), 2: (100, 250, 630, 1600, 4000, 10000, 16000), 3: (100, 200, 400, 800, 1600, 3150, 6300), 4: (200, 400, 800, 1600, 3150, 6300, 12500),
         5: (250, 500, 1000, 2000, 4000, 8000, 16000), 6: (80, 100, 125, 160, 200, 250, 315), 7: (50, 100, 160, 250, 400, 630, 1000), 8: (400, 500, 630, 800, 1000, 1250, 1600), 9: (250, 400, 630, 1000, 1600, 2500, 4000),
         10: (2000, 2500, 3150, 4000, 5000, 6300, 8000), 11: (1000, 1600, 2500, 4000, 6300, 10000, 16000)}


class P(dict):
    """Parametrii unui bloc: după nume, cu valoare implicită."""

    def g(s, n, d=0):
        return s.get(n, d)

    def eq2(s):
        """EQ-ul de intrare cu două benzi."""
        L = []
        a, b = s.g('Pre LEQ Gain', s.g('LEQ Gain', s.g('Pre Low EQ Gain'))), s.g('Pre HEQ Gain', s.g('HEQ Gain', s.g('Pre High EQ Gain')))
        k = 2 if s.g('_dublu') else 1
        if a:
            L.append((1, 400 if s.g('Pre LEQ Fc', s.g('LEQ Fc', s.g('Pre Low EQ Fc'))) else 180, .7, a * .5 * k))
        if b:
            L.append((2, 2500 if s.g('Pre HEQ Fc', s.g('HEQ Fc', s.g('Pre High EQ Fc'))) else 6000, .7, b * .5 * k))
        return [_eq(L)] if L else []


def _eq(L):
    return EQ, [len(L)] + [x for b in L for x in b]


def _bpm(v, tempo):
    return tempo if v <= 0x0F9F else v / 100


def _delay(p, tempo, mono=None):
    b = _bpm(p.g('BPM'), tempo)
    n = lambda x: min(5.4, NOTA[min(9, p.g(x + ' Delay Base Note'))] * max(1, p.g(x + ' Delay Times', 1)) * 60 / b)
    hd, ld = p.g('High Damp') / 100, p.g('Low Damp') / 100
    if 'C Delay Time' in p or 'C Delay Times' in p:
        t = [n(x) if 'C Delay Times' in p else p.g(x + ' Delay Time') / 1000 for x in 'LRC']
        return DEL, t + [0, 0] + [p.g(x + ' Delay Level') / 50 for x in 'LRC'] + [0, p.g('Feedback') / 100, 0, 1, 0, hd, ld, p.g('Spread', 50) / 50]
    if 'Tap1 Time' in p or 'Tap1 Times' in p or 'Tap1 Base Note' in p:
        if 'Tap1 Time' in p:
            a, c = p.g('Tap1 Time') / 10000, p.g('Tap2 Time') / 10000
        else:
            a, c = (min(5.4, NOTA[min(9, p.g(x + ' Base Note'))] * max(1, p.g(x + ' Times', 1)) * 60 / b) for x in ('Tap1', 'Tap2'))
        m = p.g('Mode')
        return DEL, [c, c, 0, a, 0, 0, 0, 0, p.g('Tap1 Level', 100) / 100, p.g('Feedback') / 100, p.g('Feedback') / 100, 2, 1 if m == 1 else 2 if m > 1 else 0, hd, ld, p.g('Spread') / 100]
    if 'L Delay Times' in p:
        t = [n('L'), n('R')]
    else:
        t = [p.g('L Delay Time', p.g('Delay Time')) / 10000, p.g('R Delay Time', p.g('L Delay Time', p.g('Delay Time'))) / 10000]
    fb = p.g('L Feedback', p.g('Feedback')) / 100
    return DEL, t + [0] * 7 + [fb, p.g('R Feedback', fb * 100) / 100, 0, 1 if p.g('Stereo Or Cross') else 0, hd, ld, 1, lfo(p.g('LFO Frequency')), .003 * p.g('L Depth') / 200 if 'L Depth' in p else 0]


def _comp(p):
    """Dyna: sensibilitate și atac."""
    s = p.g('Sensitivity', 50)
    return DYN, [0, -6 - .34 * s, 4, .0005 + .0006 * p.g('Attack', 20), .25, 6, .18 * s - 2, p.g('Envelope Select')]


def _limita(p):
    return DYN, [1, p.g('Threshold'), max(1, rap(p.g('Ratio', 131))), .0002 * p.g('Attack', 5), .005 * p.g('Release', 40), 0, p.g('Gain Adjust') if p.g('Gain Adjust') > -39 else -100, p.g('Envelope Select') == 3]


def _cor(p, tip=''):
    d = p.g('Depth') / 100
    if 'Left Pre Delay' in p or 'L Pre Delay' in p:
        a, b = ms50(p.g('Left Pre Delay', p.g('L Pre Delay'))), ms50(p.g('Right Pre Delay', p.g('R Pre Delay')))
    else:
        a = b = ms50(p.g('Pre Delay', p.g('Delay Time', 20)))
    fb = p.g('Feedback', p.g('Resonance')) / 100
    return COR, [a, b, d * (.0025 if 'Flanger' in tip or fb else .0035), lfo(p.g('LFO Frequency', p.g('LFO1 Frequency', 30))), p.g('LFO Waveform'), p.g('Right LFO Phase', p.g('LFO Phase')) * 10 / 360, fb, p.g('High Damp') / 100]


def _fazer(p):
    return FAZ, [p.g('Manual', 50) / 100, p.g('Depth', 50) / 100, lfo(p.g('LFO Frequency', p.g('Speed', 20))), p.g('LFO Waveform'), p.g('LFO Phase') * 10 / 360, p.g('Resonance', p.g('Feedback')) / 100, p.g('LFO Shape') / 100]


def _peq(p):
    L = []
    F = {1: (20, 1000, 98), 2: (50, 10000, 995), 3: (300, 10000, 97), 4: (500, 20000, 195)}
    for b in range(1, 5):
        g = p.g('Band%d Gain' % b)
        if g:
            a, z, m = F[b]
            if b == 2 and p.g('Band2 Cutoff') <= 0x1EF and p.g('_dublu'):
                z, m = 5000, 0x1EF
            sh = p.g('Band%d Type' % b)
            L.append(((1 if b == 1 else 2) if sh and b in (1, 4) else 0, fr(p.g('Band%d Cutoff' % b), a, z, m), q10(p.g('Band%d Q' % b, 5)), g * .5))
    return [_eq(L)] if L else []


def _tub(p):
    out = []
    for k in (1, 2):
        n = 'Tube%d ' % k
        lc, hc = p.g(n + 'Low Cut'), p.g(n + 'High Cut', 0x65)
        out.append((TUB, [fr(lc, 20, 8000, 0x68) if lc else 0, fr(hc, 53, 20000, 0x64) if hc < 0x65 else 0, dB(p.g(n + 'Gain') * .5), p.g(n + 'Saturation') / 100, p.g(n + 'Bias') / 100, -1 if k == 1 and p.g('Phase') else 1,
                          dB(p.g('Output Level') * .5) if k == 2 else 1]))
    return out


def _od(p):
    d = p.g('Drive', 30)
    L = []
    for n, t, a, z, m in (('Low', 1, 20, 1000, 0x31), ('Mid 1', 0, 300, 10000, 0x3E), ('Mid 2', 0, 500, 20000, 0x37)):
        g = p.g('EQ %s Gain' % n)
        if g:
            L.append((t, fr(p.g('EQ %s Cutoff' % n), a, z, m), .5 + p.g('EQ %s Q' % n) / 6.3, g))
    o = [(OD, [40 + 40 * p.g('Pre Low Cut'), 4500 if p.g('Speaker Simulator') else 9000, 1 + d * d * .006, p.g('Output Level', 25) / 50 * .8, p.g('Direct Mix') / 50, p.g('Hi-Gain On')])]
    return o + ([_eq(L)] if L else [])


def _amp(tip=1):
    return [(OD, [70, 5200, 2.2, .7, 0, 0]), _eq([(0, 110, .9, 3), (0, 450, .8, -3), (0, 2400, 1, 4)])]


def _cabinet(bas, k=0):
    return [_eq([(4, 45 if bas else 75, .8, 0), (0, (70 if bas else 110) + 6 * k, 1, 4), (0, 500, .8, -3), (0, 1800 if bas else 2600, 1.1, 4), (3, 3800 if bas else 5200, .9, 0), (3, 6500, .7, 0)])]


def _wah(p):
    m = p.g('Sweep Mode')
    return WAH, [fr(p.g('Frequency Bottom', 20), 200, 3000, 100), fr(p.g('Frequency Top', 75), 200, 3000, 100) + 1, 1.5 + p.g('Resonance Bottom', p.g('Resonance', 50)) / 15, 0 if m == 0 and 'Sweep Mode' in p else 1 if m == 1 else 2, p.g('Manual', 50) / 100, p.g('Envelope Sens', 50) / 100, lfo(p.g('LFO Frequency', 50)), 2, 5]


def _decim(p):
    return DEC, [max(1, p.g('Sampling Frequency', 480)) * 100, 2 ** (max(4, p.g('Resolution', 16)) - 1), p.g('Output Level', 100) / 100, p.g('High Damp') / 100]


def _reverb(n, p):
    out = p.eq2()
    if 'Pre EQ Band1 Cutoff' in p:           # O-verb
        L = [(0, fr(p.g('Pre EQ Band%d Cutoff' % k) - 10, 200, 20000, 320), max(.5, p.g('Pre EQ Band%d Q' % k) / 10), p.g('Pre EQ Band%d Gain' % k) * .5) for k in (1, 2) if p.g('Pre EQ Band%d Enable' % k) and p.g('Pre EQ Band%d Gain' % k)]
        v, s = p.g('Reverb Time') / 100, p.g('Size', 50) / 100
        pd = p.g('Pre Delay')
        out = ([_eq(L)] if L else []) + [(REV, [.2 * (150 ** v) * (.4 + .9 * s), 1 - p.g('Damping', 60) / 100, (pd if pd <= 100 else 100 + (pd - 100) * 10) / 1000, 0, 0, 1, .5 + 1.2 * s, p.g('Diffusion', 60) / 100, dB(p.g('Bass Gain') * .5 * .15), p.g('Mod Depth') / 100])]
        r = p.g('Rolloff', 100)
        return out + ([_eq([(3, fr(r, 500, 20000, 100), .7, 0)])] if r < 100 else [])
    cam = 'Room' in n
    m, dif = (.42, .5) if cam else (.62, .9) if 'Plate' in n else (1.35, .8) if 'Smooth' in n else (1.0, .65)
    d = p.g('High Damp') / 100
    return out + [(REV, [p.g('Reverb Time', 20) / 10, .12 + .8 * d + (-.06 if 'Bright' in n or 'Plate' in n else 0), p.g('Pre Delay') / 1000, p.g('Pre Delay Thru') / 100, p.g('ER Level') / 100 if cam else 0, p.g('Reverb Level', 100) / 100 if cam else 1, m, dif, 1, .35 if 'Smooth' in n else .15])]


def bloc(n, p, tempo):
    """Operațiile unui efect simplu (sau ale unei jumătăți de efect dublu), după numele lui."""
    x = n.lower()
    if 'dyna compressor' in x or x == 'compressor':
        return p.eq2() + [_comp(p)] + [(GAIN, [p.g('Output Level', 100) / 100] * 2)]
    if 'multiband limiter' in x:
        t, r = max(1e-4, dB(p.g('Threshold', p.g('Low Threshold', -10)))), max(1.01, rap(p.g('Ratio', 131)))
        k = lambda s: 1 - math.exp(-1 / (48000 * max(1e-4, s)))
        return [(MULTE, [250, 2500, t, r, k(.0002 * p.g('Attack', 5) + .0001), k(.005 * p.g('Release', 40)), dB(p.g('Low Offset')), dB(p.g('Mid Offset')), dB(p.g('High Offset')), dB(p.g('Gain Adjust')) if p.g('Gain Adjust') > -39 else 0])]
    if 'multiband compressor' in x:
        L = [p.g('Band%d Threshold' % k, -200) / 10 for k in range(1, 5)]
        G = [p.g('Band%d Gain' % k) / 10 for k in range(1, 5)]
        R = [min(0, p.g('Band%d Range' % k) / 10) for k in range(1, 5)]
        return [(DYN, [0, sum(L) / 4, 2 if min(R) < 0 else 1, .01, .15, 10, 0, 0]), _eq([(1, 120, .7, G[0]), (0, 700, .5, G[1]), (0, 3500, .5, G[2]), (2, 8000, .7, G[3])]), (GAIN, [dB(p.g('Output Gain') * .5)] * 2)]
    if 'mastering limiter' in x:
        t, c = p.g('Threshold') / 10, p.g('Out Ceiling') / 10
        return [(DYN, [1, t, 1000, .0003, .0007 * (1500 ** (p.g('Release', 100) / 290)), 0, c - t, 0])]
    if 'limiter' in x:
        return p.eq2() + [_limita(p)]
    if 'stereo compressor' in x:
        return [(DYN, [0, p.g('Threshold'), max(1, rap(p.g('Ratio'))), .00045 * 1111 ** ((p.g('Attack', 20) - 9) / 231), .005 * 1000 ** ((p.g('Release', 60) - 5) / 315), p.g('Soft Knee Width'), p.g('Gain Adjust') if p.g('Gain Adjust') > -39 else -100, p.g('Envelope Select') == 3])]
    if 'expander' in x:
        return [(DYN, [2, p.g('Threshold'), 1 + p.g('Ratio') / 10, .00045 * 1111 ** ((p.g('Attack', 20) - 9) / 231), .005 * 1000 ** ((p.g('Release', 60) - 5) / 315), 0, p.g('Gain Adjust') if p.g('Gain Adjust') > -39 else -100, 0])]
    if 'gate' in x:
        return [(DYN, [3, p.g('Threshold', 30) * (-.6 if p.g('Threshold', 30) > 0 else 1), 8, .001, .1, 0, 0, 0])]
    if 'graphic' in x:
        F = BANDE[min(11, p.g('Type'))]
        L = [(0, f, 1.1, p.g('Band%d Gain' % (k + 1)) * .5) for k, f in enumerate(F) if p.g('Band%d Gain' % (k + 1))]
        return [_eq(L)] if L else []
    if 'master 3-band' in x:
        L = [(1, fr(p.g('Low EQ Cutoff'), 20, 1000, 0x31), .7, p.g('Low EQ Gain') * .5), (0, fr(p.g('Mid EQ Cutoff'), 100, 10000, 0xA5), q10(p.g('Mid EQ Q')), p.g('Mid EQ Gain') * .5), (2, fr(p.g('High EQ Cutoff'), 500, 20000, 0xC3), .7, p.g('High EQ Gain') * .5)]
        return [_eq(L)]
    if 'parametric' in x or x == 'p4eq':
        return _peq(p)
    if 'exciter' in x:
        return p.eq2() + [(EXC, [p.g('Blend', p.g('Exciter Blend')) / 100, fr(p.g('Emphasis Frequency', p.g('Emphasis Freq', 20)), 9000, 900, 70), ms50(p.g('L Delay')), ms50(p.g('R Delay')), p.g('Depth') / 100])]
    if 'talking' in x:
        return [(TALK, [min(4, p.g('Voice Bottom')), min(4, p.g('Voice Center')), min(4, p.g('Voice Top')), p.g('Manual Voice Control') / 100, p.g('Sweep Mode'), lfo(p.g('LFO Frequency')), 2 ** (p.g('Formant Shift') / 100), p.g('Resonance') / 100])]
    if 'multi mode filter' in x:
        return [(WAH, [fr(p.g('Cutoff'), 30, 16000, 100), fr(min(100, p.g('Cutoff') + p.g('LFO Depth') / 2), 30, 16000, 100) + 1, .7 + p.g('Resonance') / 12, 1, 0, 0, lfo(p.g('LFO Frequency')), p.g('Output Level', 100) / 100, (3, 4, 5, 6)[p.g('Filter Type') & 3]])]
    if 'tremolo' in x and '+' not in x or 'auto pan' in x and 'delay' not in x:
        return [(TREM, [p.g('Depth', 50) / 100, lfo(p.g('LFO Frequency', 100)), 1 if 'pan' in x and p.g('LFO Waveform') else p.g('LFO Waveform') if 'pan' not in x else 0, p.g('LFO Shape') / 100, .5 if 'pan' in x else p.g('LFO Phase') * 10 / 360, 0])]
    if 'od/hi' in x or 'overdrive' in x:
        return ([_wah(p)] if p.g('Wah On') else []) + _od(p)
    if 'wah' in x:
        return [_wah(p)]
    if 'decimator' in x:
        return [_decim(p)]
    if 'analog record' in x:
        g = p.g('Pre EQ Gain')
        return ([_eq([(0, fr(p.g('Pre EQ Cutoff'), 300, 10000, 97), q10(p.g('Pre EQ Q')), g * .5)])] if g else []) + [(COR, [.002, .002, .0012 * p.g('Flutter') / 100, .6, 1, 0, 0, 0])]
    if 'wave shaper' in x:
        return [(OD, [20, 12000, 1 + p.g('Drive', 30) * .1, .7, 0, 0])]
    if 'mic modeling' in x:
        return _peq(p) + [(TUB, [0, 0, dB(p.g('Tube Gain', p.g('Gain')) * .5), p.g('Saturation', p.g('Tube Saturation')) / 100, p.g('Bias', p.g('Tube Bias')) / 100, 1, dB(p.g('Output Level') * .5)])]
    if 'tube preamp' in x:
        return _tub(p)
    if 'amp' in x and 'cabinet' in x or 'amp model' in x and 'p4eq' not in x or 'amp simulation' in x:
        bas = 'bass' in x
        L = [(1, 120, .7, (p.g('Bass', 50) - 50) * .2), (0, (200, 450, 700, 1100, 2000)[min(4, p.g('Mid Range', 1))] if bas else 600, .7, (p.g('Middle', 50) - 50) * .2), (2, 2500, .7, (p.g('Treble', 50) - 50) * .24), (0, 4500, 1, p.g('Presence', 0) * .08)]
        v = p.g('Volume', 40) / 100
        o = [(OD, [30 if bas else 80, 9000, 1 + (4 if bas else 14) * v * v, .75, 0, 0]), _eq(L)] if 'Volume' in p else _amp()
        return o + (_cabinet(bas, p.g('Cabinet Type')) if 'cabinet' in x and p.g('Cabinet On', 1) else [])
    if 'guitar amp' in x:
        return _amp() + _peq(p)
    if 'cabinet' in x:
        return _cabinet('bass' in x, p.g('Cabinet Type'))
    if 'piano body' in x:
        return [_eq([(0, 180, 1, 2), (0, 900, 1, -1.5)])]
    if 'ensemble' in x:
        return [(ENS, [.15 + p.g('Speed', 50) / 100 * 1.2, p.g('Depth', 50) / 100])]
    if 'bi-phase' in x or 'phase' in x and 'fazer' not in x and 'random' not in x:
        if 'Speed' in p and 'Depth' not in p:
            return [(FAZ, [.45, .8, .1 * 100 ** (p.g('Speed') / 100), 1, 0, .2 + .4 * p.g('Color', 0), 0])]
        return [_fazer(p)] if 'bi-phase' not in x else [_cor(p)]
    if 'phaser' in x:
        return [_fazer(p)] + ([(TREM, [p.g('Tremolo Depth', 40) / 100, lfo(p.g('LFO Frequency', 100)), 1, 0, 0, 0])] if 'tremolo' in x else [])
    if 'vibrato/chorus' in x:
        return [(COR, [.001, .001, .0006, 6.5, 1, 0, 0, 0])]
    if 'vibrato' in x:
        return [_cor(p)]
    if 'rotary' in x:
        iute = p.g('Mode Switch', p.g('Speed Switch', p.g('Speed', 0)))
        return [(ROT, [6.6 if iute else .8, 5.6 if iute else .67, p.g('Horn Depth', 80) / 100 if 'Horn Depth' in p else .8])]
    if 'delay' in x and 'chorus/delay' not in x or 'echo' in x or 'reverse' in x or 'hold' in x:
        return [_delay(p, tempo)]
    if 'flanger' in x or 'chorus' in x or 'doppler' in x:
        return p.eq2() + [_cor(p, n)]
    if 'detune' in x or 'pitch shift' in x:
        c = p.g('Pitch Shift') if 'detune' in x else 100 * p.g('Pitch Shift', p.g('L Pitch')) + p.g('Fine', p.g('L Fine'))
        d = p.g('Delay Time', p.g('L Delay'))
        return [(PIT, [2 ** (max(-2400, min(2400, c)) / 1200), (d if d <= 100 else 100 + 10 * (d - 100)) / 1000, p.g('Feedback') / 100, p.g('High Damp') / 100])]
    if 'resonator' in x:
        L = []
        for k in (1, 2):
            v = 'Voice%d ' % k
            L += [440 * 2 ** ((p.g(v + 'Pitch', 48) + 12 - 69 + (p.g(v + 'Fine', 5) - 5) * .1) / 12), p.g(v + 'Resonance') / 100, p.g(v + 'High Damp') / 100, p.g(v + 'Level', 100) / 100, .5 + p.g(v + 'Pan') / 12]
        return [(REZ, L)]
    if 'ring' in x or 'frequency shifter' in x:
        return [(RING, [max(1, p.g('Fixed Frequency', 100))])]
    if 'early refl' in x:
        return p.eq2() + [(ER, [max(.01, p.g('ER Time', 50) * (.01 if 'Hi' in n else .005)), p.g('Pre Delay') / 1000, p.g('Type')])]
    if 'reverb' in x or 'verb' in x:
        return _reverb(n, p)
    return []


def traduce(tip, d, tempo=120):
    """(wet, trim, [(operația, masca, parametrii)])"""
    n = ef.NUME[tip] if tip < len(ef.NUME) else ''
    p = parametri(tip, d)
    B = re.split(r' (//|-) ', n)
    if len(B) == 3 and any(k.startswith('(') for k in p):
        a, fel, b = B
        out, sub = [], ({}, {})
        ult = None
        for k, v in p.items():
            m = re.match(r'\((.+?)\) (.*)', k)
            if m:
                # „P4EQ // P4EQ”: al doilea bloc are același nume și parametrii lui vin după ai primului
                pre = m.group(1)
                i = 0 if pre.rstrip(' 12').lower() in a.lower() or a.lower() in pre.lower() else 1
                if a == b:
                    i = 1 if pre.endswith('2') else 0
                sub[i][m.group(2)] = v
        for i, x in enumerate((a, b)):
            q = P(sub[i], _dublu=1)
            o = bloc(x, q, tempo)
            w = q.g('Wet/Dry', 100) / 100
            if x.lower() in ('chorus/flanger', 'phaser', 'multitap delay', 'multitap bpm delay') and fel == '-' and 'Wet/Dry' not in q:
                w = .5
            out += [(k, 3 if fel == '-' else i + 1, v) for k, v in o] if w else []
        return p.get('Wet/Dry', p.get('(%s) Wet/Dry' % a, 100)) / 100, 1, out
    q = P({re.sub(r'^\(.+?\) ', '', k): v for k, v in p.items()})
    return p.get('Wet/Dry', 100) / 100, p.get('Input Trim', 100) / 100, [(k, 3, v) for k, v in bloc(n, q, tempo)]
