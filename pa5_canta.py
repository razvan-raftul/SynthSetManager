"""Pa5X: ascultarea ritmurilor și a padurilor pe calculator.

Aflat pe 26 decembrie 2026:
  Un instrument (<instr>.pdc) = Main.mid + ClipDescription.xml. Pista 0 are o măsură de 1536 de tacturi cu reglajele (CC0, CC32, PC, CC7, CC10…),
  pistele 1-6 sunt CV1-CV6 (variante după acord), care încep la 1536. CHORD_TABLE spune ce CV cântă la fiecare acord, ORIGINAL_CHORD în ce acord e scris.
  Pattern: Drum = nu se transpune; Bass, Accompaniment = după NTT, NTR, WrapAroundDegree, KeyRange; Guitar = nu se cântă ca pe orgă, doar aproximativ.
  Sunetul (.PCG), pe oscilator: ID-ul multisample-ului (8), 3 octeți, volumul u16 (0x8000 = întreg); apoi, după intervalele [viteză jos, sus, clapă jos, sus],
  un 0x64, iar la +21 octava și la +22 transpoziția (cu semn).
  Trusa (USERDK): tabelul de 128 de clape, apoi mostrele. Variantă nouă: tabelul la 651, pas 22, pragurile la +14, mostrele de la 3469, pas 33, ID la +25.
  Variantă veche: 514, pas 20, pragurile la +12, mostrele de la 3076, pas 32, ID la +24. Mostra: 01 00, numărul, volumul u16, semitonuri, sutimi.
  Multisample: la 28 + clapa stă numărul zonei. Zona: sample u32, acord fin s16, volum u16, la 10 clapa de sus, la 11 clapa de bază.
Sunetele din fabrică nu sunt în set: în locul lor cântă GeneralUser GS (programul e cel General MIDI). NU sună ca orga, e doar pentru ales ritmuri.
"""
import ctypes, math, os, re, struct, sys, tempfile, threading, time
import numpy as np
import pa_sunet
import pa5_piesa as pp
import pa5_sunete as ps

MASURA0 = 1536
PPQ = 384
_FNP = np.array(pa_sunet._F, dtype='float64')


def s8(v):
    return v - 256 if v > 127 else v


def u16(d, o):
    return d[o] << 8 | d[o + 1]


# ----------------------------------------------------------------------------- sample-urile

def _integreaza(x, r):
    """a[n] = r a[n-1] + x[n], pe blocuri"""
    B = 1024
    n = len(x)
    y = np.zeros((n + B - 1) // B * B)
    y[:n] = x
    y = y.reshape(-1, B)
    w = r ** -np.arange(B, dtype='float64')
    c = np.cumsum(y * w, axis=1) / w
    a, q = 0.0, r ** np.arange(1, B + 1, dtype='float64')
    for k in range(len(c)):
        c[k] += a * q
        a = c[k, -1]
    return c.reshape(-1)[:n]


def decodeaza(d):
    """bucata PCM -> (rata, int16, început de buclă, sfârșit sau 0)"""
    q = d[8:]
    cod = q[9]
    rata, n = struct.unpack('>II', q[10:18])
    inc, sf = struct.unpack('>II', q[50:58])
    b = q[66:]
    if cod == 0x10:
        y = np.frombuffer(b[:min(n, len(b) // 2) * 2], dtype='>i2').astype('int16')
    elif cod == 0x80:
        b = bytearray(b[:n])
        if 0 < inc < sf <= len(b):
            b[sf - 1] = 0
        x = _FNP[np.frombuffer(bytes(b), dtype='uint8')]
        a = _integreaza(x, math.exp(-2 * math.pi * 20 / (rata or 44100)))
        y = (a * (32000 / (np.abs(a).max() if len(a) and a.any() else 1))).astype('int16')      # la Korg toate sunt la volum maxim
    else:
        return None
    if not len(y):
        return None
    if not 0 < inc < sf <= len(y) or sf - inc < 8:
        inc = sf = 0
    return rata or 44100, y, inc, sf


# ----------------------------------------------------------------------------- sunetele setului -> SoundFont

G = dict(pan=17, atac=34, elib=38, clape=43, viteza=44, atenuare=48, semi=51, fin=52, sample=53, mod=54, exclusiv=57, baza=58)


def _cb(v):
    return min(1440, max(0, int(round(-200 * math.log10(max(v, 1e-6))))))


def oscilatoare(S, e):
    """[(multisample, volum, viteză jos, sus, clapă jos, sus, semitonuri)] ale unui sunet, doar cele cu multisample-uri din set"""
    d, out, i = e.date(), [], 0
    while i < len(d) - 60:
        w = d[i:i + 8]
        if w not in S.mid:
            i += 1
            continue
        vol = u16(d, i + 11) / 0x8000 if i + 13 <= len(d) else 1
        g = None
        for o in range(i + 13, min(i + 60, len(d) - 30)):
            if d[o] == 0x64 and d[o - 4:o] == bytes(4) and d[o - 5] == 0x0f:
                for k in range(o - 8, o - 14, -1):          # [vj vs cj cs] înainte de panoramă
                    vj, vs, cj, cs = d[k - 4:k]
                    if 0 <= vj <= vs <= 127 and vs and cj <= cs <= 127 and d[k] >= 0x40:
                        g = (vj, vs, cj, cs, 12 * s8(d[o + 21]) + s8(d[o + 22]) if abs(s8(d[o + 21])) <= 4 and abs(s8(d[o + 22])) <= 24 else 0, o)
                        break
                break
        if not g:                                           # două multisample-uri în același oscilator: primul de la pragul de viteză în sus
            j = next((j for j in range(i + 12, min(i + 20, len(d) - 30)) if d[j:j + 8] in S.mid), None)
            o = next((o for o in range(i + 24, min(i + 60, len(d) - 30)) if d[o] == 0x64 and d[o - 5] == 0x0f and d[o - 2:o] == bytes(2)), None)
            for k in range(o - 8, o - 14, -1) if j and o else ():
                vj, vs, cj, cs = d[k - 4:k]
                if 0 <= vj <= vs <= 127 and vs and cj <= cs <= 127 and d[k] >= 0x40:
                    a, b, p = s8(d[o + 21]), s8(d[o + 22]), max(vj + 1, d[k - 5])
                    t = 12 * a + b if abs(a) <= 4 and abs(b) <= 24 else 0
                    if p <= vs:
                        out.append((S.mid[w], min(vol, 1) or 1, p, vs, cj, cs, t))
                    out.append((S.mid[d[j:j + 8]], min(u16(d, j + 11) / 0x8000, 1) or 1, vj, max(vj, min(p - 1, vs)), cj, cs, t))
                    g = (0, 0, 0, 0, 0, o)
                    break
            if g:
                i = g[5]
                continue
        if g:
            out.append((S.mid[w], min(vol, 1) or 1) + g[:5])
            i = g[5]
        else:
            i += 8
    return out


def trusa(S, e):
    """{clapa: [(tobă, volum, semitonuri, sutimi, viteză jos, sus)]}"""
    d = e.date()
    for t, pas, prag, m0, pm, pid in ((651, 22, 14, 3469, 33, 25), (514, 20, 12, 3076, 32, 24)):
        n = (len(d) - m0) / pm
        if n == int(n) and n >= 128 and d[t + 2:t + 4] == b'\x7f\xff':
            break
    else:
        return {}
    out = {}
    for k in range(128):
        p = t + pas * k
        i, jos = u16(d, p), 1
        for x in range(8):
            sus = d[p + prag + x]
            q = m0 + pm * (i + x)
            if q + pm > len(d) + 8 or sus < jos:
                break
            z = S.did.get(d[q + pid:q + pid + 8])
            if z is not None:
                out.setdefault(k, []).append((z, u16(d, q + 4) / 0x8000, s8(d[q + 6]), s8(d[q + 7]), jos, min(sus, 127)))
            if sus >= 127:
                break
            jos = sus + 1
    return out


class Font:
    """Sunetele folosite -> un SoundFont temporar. prog[(banca, slot)] = (banca SF2, programul)"""

    def __init__(s, S, folosite, progres=lambda p: None):
        s.S, s.prog, s.clape = S, {}, {}
        s.smp, s.date, s.poz, s.ix = [], [], 0, {}
        s.inst = []
        s.lipsa = []                # din fabrică și neluate încă de pe orgă
        L = sorted(folosite, key=str)
        for n, k in enumerate(L):
            Z = s._luate(k) or s._zone_pentru(k)
            if Z:
                s.prog[k] = (1 + len(s.inst) // 128, len(s.inst) % 128)
                s.inst.append(Z)
            elif len(k) == 3 or k[0] == 'k':
                s.lipsa.append(k)
            progres(100 * (n + 1) // len(L))

    def _zone_pentru(s, k):
        e = s.S.sunet(*k) if len(k) == 2 else None
        if not e:
            return []
        return s._tobe(s._trusa(s.S, e), k) if k[0].startswith('USERDK') else s._sunet(oscilatoare(s.S, e))

    def _luate(s, k):
        """Sunetul din fabrică înregistrat de pe orgă, dacă e."""
        import fabrica
        r = fabrica.citeste(k) if len(k) == 3 or k[0] == 'k' else None
        if not r:
            return []
        rata, tobe, N = r
        out, jos = [], 0
        for j, (nota, y, a, b) in enumerate(N):
            i = ('luat', k, j)
            s.ix[i] = (s._pune(rata, y, a, b), b > 0)
            sus = nota if tobe else 127 if j == len(N) - 1 else (nota + N[j + 1][0]) // 2
            if tobe:
                jos = nota
                s.clape.setdefault(k, set()).add(nota)
            out.append([(G['clape'], jos | sus << 8), (G['viteza'], 0 | 127 << 8), (G['atenuare'], 0), (G['elib'], 4200 if tobe else -2000), (G['mod'], 1 if b else 0),
                        (G['baza'], nota), (G['sample'], s.ix[i][0])])
            jos = sus + 1
        return out

    # formatul Pa5; la Pa4 și Pa3X e altul (pa4_canta.py)
    _trusa = staticmethod(lambda S, e: trusa(S, e))

    @staticmethod
    def _zona(q):
        """(sample-ul sau None, sutimi, volum, clapa de bază)"""
        si = ps.u32(q, 0)
        return si if si != ps.NIMIC else None, struct.unpack('>h', q[4:6])[0], u16(q, 6) / 0x8000, q[11]

    @staticmethod
    def _toba(D):
        return [i for i in (ps.u32(D, 24 + 4 * j) for j in range(2)) if i != ps.NIMIC]

    def _sample(s, i):
        if i not in s.ix:
            r = s._citeste(i)
            s.ix[i] = (s._pune(*r), r[3] > 0) if r else None
        return s.ix[i]

    def _citeste(s, i):
        return decodeaza(s.S.sample(i)) if i < len(s.S.k.S) and s.S.are_date(i) else None

    def _pune(s, rata, y, a, b):
        s.smp.append((s.poz, s.poz + len(y), s.poz + a, s.poz + (b or len(y)), rata))
        s.date += [y, np.zeros(46, 'int16')]
        s.poz += len(y) + 46
        return len(s.smp) - 1

    def _sunet(s, osc):
        out, k = [], s.S.k
        for mi, vol, vj, vs, cj, cs, semi in osc:
            m, zone = k.M[mi], list(k.zone(k.M[mi]))
            jos = None
            for c in range(cj, cs + 2):
                z = m[28 + c] if c <= cs else None
                if jos is not None and z != jos[1]:
                    zi = jos[1]
                    if zi < len(zone):
                        si, fin, vz, baza = s._zona(k.Z[zone[zi]])
                        x = s._sample(si) if si is not None else None
                        if x:
                            out.append([(G['clape'], jos[0] | (c - 1) << 8), (G['viteza'], vj | vs << 8), (G['atenuare'], _cb(vol * vz)),
                                        (G['semi'], semi), (G['fin'], max(-99, min(99, fin))), (G['elib'], -2400), (G['mod'], 1 if x[1] else 0),
                                        (G['baza'], baza), (G['sample'], x[0])])
                    jos = None
                if c <= cs and jos is None:
                    jos = (c, z)
        return out

    def _tobe(s, T, cheie):
        out = []
        for c, L in T.items():
            for di, vol, semi, fin, vj, vs in L:
                I = [x for x in map(s._sample, s._toba(s.S.k.D[di])) if x]
                for j, x in enumerate(I):
                    s.clape.setdefault(cheie, set()).add(c)
                    pan = 0 if len(I) == 1 else (-500, 500)[j]
                    out.append([(G['clape'], c | c << 8), (G['viteza'], vj | vs << 8), (G['pan'], pan), (G['atenuare'], _cb(vol)), (G['semi'], semi),
                                (G['fin'], max(-99, min(99, fin))), (G['elib'], 4200), (G['mod'], 0), (G['exclusiv'], c + 1 if len(I) == 1 else 0), (G['baza'], c), (G['sample'], x[0])])
        return out

    def scrie(s, cale):
        def ck(t, *d):
            b = b''.join(d)
            return t + struct.pack('<I', len(b)) + b + b'\0' * (len(b) & 1)

        def nume(t):
            return t.encode('ascii', 'replace')[:19].ljust(20, b'\0')
        phdr, pbag, pgen, inst, ibag, igen = [], [], [], [], [], []
        ng = 0
        for n, Z in enumerate(s.inst):
            phdr.append(nume('p%d' % n) + struct.pack('<HHHIII', n % 128, 1 + n // 128, n, 0, 0, 0))
            pbag.append(struct.pack('<HH', n, 0))
            pgen.append(struct.pack('<HH', 41, n))
            inst.append(nume('i%d' % n) + struct.pack('<H', len(ibag)))
            for z in Z:
                ibag.append(struct.pack('<HH', ng, 0))
                for g, v in sorted(z, key=lambda q: (q[0] == 53, {43: 0, 44: 1}.get(q[0], 2))):
                    igen.append(struct.pack('<Hh' if g not in (43, 44) else '<HH', g, v))
                    ng += 1
        n = len(s.inst)
        phdr.append(nume('EOP') + struct.pack('<HHHIII', 0, 0, n, 0, 0, 0))
        pbag.append(struct.pack('<HH', n, 0))
        inst.append(nume('EOI') + struct.pack('<H', len(ibag)))
        ibag.append(struct.pack('<HH', ng, 0))
        shdr = [nume('s%d' % i) + struct.pack('<IIIIIBbHH', a, b, c, d, r, 60, 0, 0, 1) for i, (a, b, c, d, r) in enumerate(s.smp)]
        shdr.append(nume('EOS') + bytes(26))
        info = ck(b'LIST', b'INFO', ck(b'ifil', struct.pack('<HH', 2, 1)), ck(b'isng', b'EMU8000\0'), ck(b'INAM', b'set\0'))
        pdta = ck(b'LIST', b'pdta', ck(b'phdr', *phdr), ck(b'pbag', *pbag), ck(b'pmod', bytes(10)), ck(b'pgen', *pgen, bytes(4)),
                  ck(b'inst', *inst), ck(b'ibag', *ibag), ck(b'imod', bytes(10)), ck(b'igen', *igen, bytes(4)), ck(b'shdr', *shdr))
        nb = s.poz * 2
        with open(cale, 'wb') as f:
            f.write(b'RIFF' + struct.pack('<I', 4 + len(info) + 8 + 4 + 8 + nb + len(pdta)) + b'sfbk' + info)
            f.write(b'LIST' + struct.pack('<I', 4 + 8 + nb) + b'sdta' + b'smpl' + struct.pack('<I', nb))
            for y in s.date:
                f.write(y.astype('<i2').tobytes())
            f.write(pdta)


# ----------------------------------------------------------------------------- ritmul

ACORDURI = {  # terța (sau ce stă în loc), cvinta, a patra treaptă (sexta, septima) sau None
    'Maj': (4, 7, None), 'Maj6': (4, 7, 9), 'Maj7': (4, 7, 11), 'Maj7b5': (4, 6, 11), 'Sus4': (5, 7, None), 'Sus2': (2, 7, None), 'Maj7sus4': (5, 7, 11),
    'Min': (3, 7, None), 'Min6': (3, 7, 9), 'Min7': (3, 7, 10), 'Min7b5': (3, 6, 10), 'Minmaj7': (3, 7, 11), 'Dom7': (4, 7, 10), 'Dom7b5': (4, 6, 10),
    'Dom7sus4': (5, 7, 10), 'Dim': (3, 6, None), 'Dimmaj7': (3, 6, 11), 'Aug': (4, 8, None), 'Aug7': (4, 8, 10), 'Augmaj7': (4, 8, 11),
    'MajNo3': (4, 7, None), 'MajNo3No5': (4, 7, None), 'Majb5': (4, 6, None), 'Dim7': (3, 6, 9)}
RAD = {'C': 0, 'Cs': 1, 'Db': 1, 'D': 2, 'Ds': 3, 'Eb': 3, 'E': 4, 'F': 5, 'Fs': 6, 'Gb': 6, 'G': 7, 'Gs': 8, 'Ab': 8, 'A': 9, 'As': 10, 'Bb': 10, 'B': 11}
TINE = {1, 7, 10, 11, 64, 91, 93}


def reglaje_pista(m, a, b):
    """(CC0, CC32, PC, [(cc, valoare)], {0: bend, 1: acord fin, 2: transpoziție}) dintr-o pistă de reglaje; RPN-urile stau amestecate cu NRPN-uri"""
    c0 = c32 = pc = rm = rl = None
    nrpn, L, R = False, [], {0: 2, 1: 64, 2: 64}
    for _, c, p, q in pp.evenimente(m, a, b):
        f, k = c >> 4, m[p]
        if f == 12:
            pc = k
        elif f == 11:
            v = m[p + 1]
            if k == 0:
                c0 = v
            elif k == 32:
                c32 = v
            elif k == 101:
                rm, nrpn = v, False
            elif k == 100:
                rl, nrpn = v, False
            elif k in (98, 99):
                nrpn = True
            elif k == 6 and not nrpn and rm in (0, None) and rl in R:
                R[rl] = v
            elif k in TINE:
                L.append((k, v))
    return c0, c32, pc, L, R


def corzi(rad, tip):
    """Un acord de chitară, de la coarda groasă la cea subțire."""
    a = ACORDURI[tip]
    T = [0, a[0], a[1]] + ([a[2]] if a[2] is not None else [])
    b = 40 + (rad - 40) % 12
    L = [b] + [n for n in range(b + 5, 77) if (n - rad) % 12 in T]
    return L[:1] + L[1:6]


class Pista:
    """Un instrument dintr-un element."""

    def __init__(s, nod):
        m, x = nod.da('Main.mid').date, nod.da('ClipDescription.xml')
        x = x.date.decode('utf8', 'replace') if x else ''

        def v(t, implicit):
            q = re.search(r'<%s (?:value|enabled|type)="([^"]*)"' % t, x)
            return q.group(1) if q else implicit
        s.fel = v('Pattern', 'Drum')
        s.ntt, s.ntr, s.wrap = int(v('NTT', 1)), int(v('NTR', 0)), int(v('WrapAroundDegree', 8))
        s.jos, s.sus = (int(v('KeyLow', 0)), int(v('KeyHigh', 127))) if v('KeyRange', '') == 'true' else (0, 127)
        q = re.search(r'<Loop number="(-?\d+)"', x)
        s.bucla = not q or q.group(1) != '0'
        s.orig = {int(a): (RAD.get(r, 0), c if c in ACORDURI else 'Maj') for a, r, c in re.findall(r'<CV(\d) root="(\w+)" chord="(\w+)"', x)}
        s.tabel = {a: int(b) for a, b in re.findall(r'<(\w+) cv="(\d)"', x)}
        s.cv = []
        s.rpn = {0: 2, 1: 64, 2: 64}
        for k, (a, b) in enumerate(pp.piste(m)):
            if not k:
                s.cc0, s.cc32, s.pc, s.reglaje, s.rpn = reglaje_pista(m, a, b)
                continue
            t, L, deschise, sf = 0, [], {}, 0
            for dt, c, p, q in pp.evenimente(m, a, b):
                t += dt
                d = m[p:q]
                if c == 0xff:
                    if d[:1] == b'\x2f':
                        sf = t
                    continue
                if c >= 0xf0:
                    continue
                f = c >> 4
                w = t - MASURA0
                if f == 9 and d[1]:
                    n = [w, d[0], d[1], 0]
                    deschise.setdefault(d[0], []).append(n)
                    L.append((w, 0, n))
                elif f in (8, 9):
                    if deschise.get(d[0]):
                        n = deschise[d[0]].pop(0)
                        n[3] = max(1, w - n[0])
                elif f == 11 and d[0] in TINE:
                    L.append((w, 1, (d[0], d[1])))
                elif f == 14:
                    L.append((w, 2, d[0] | d[1] << 7))
            lung = max(0, sf - MASURA0)
            for q in deschise.values():
                for n in q:
                    n[3] = max(1, lung - n[0])
            L.sort(key=lambda e: (e[0], -e[1]))
            s.cv.append((lung, L))

    @property
    def lung(s):
        return max([l for l, _ in s.cv] or [0])

    def varianta(s, tip):
        """(lungimea, evenimentele, acordul în care e scris)"""
        k = s.tabel.get(tip, 1)
        if not s.cv:
            return 0, [], (0, 'Maj')
        if k > len(s.cv):
            k = 1
        return s.cv[k - 1] + (s.orig.get(k, (0, 'Maj')),)

    def nota(s, n, orig, rad, tip):
        if s.fel == 'Drum':
            return n
        r0, t0 = orig
        if s.ntr == 1 and s.ntt == 3:
            return n                                    # scris în tonul piesei, pare „No Transpose”
        a, b = ACORDURI[t0], ACORDURI[tip]
        rel = (n - r0) % 12
        lipsa = 12 if s.ntt in (0, 2) else b[1]
        if rel == a[0] or t0 in ('Maj', 'Maj7', 'Maj6') and rel == 4 or t0[:3] == 'Min' and rel == 3:
            nou = b[0]
        elif rel == a[1]:
            nou = b[1]
        elif a[2] is not None and rel == a[2]:
            nou = b[2] if b[2] is not None else lipsa
        elif a[2] is None and b[2] is not None and rel in (10, 11):
            nou = b[2]
        else:
            nou = rel
        sh = (rad - r0) % 12
        if s.ntr == 1:                                  # Fixed: rămâne cât mai aproape de unde era
            v = (r0 + sh + nou) % 12
            n = min((x for x in range(n - 6, n + 7) if x % 12 == v), key=lambda x: abs(x - n))
        else:
            if s.wrap and sh >= s.wrap:
                sh -= 12
            n += sh + nou - rel
        while n > s.sus and n - 12 >= s.jos:
            n -= 12
        while n < s.jos and n + 12 <= s.sus:
            n += 12
        return max(0, min(127, n))


class Element:
    def __init__(s, nod):
        s.piste = [(pp.INSTRUMENTE.index(x.nume[:-4].decode()), Pista(x)) for x in nod.copii
                   if x.fel == b'Branch' and x.nume[:-4].decode('latin1') in pp.INSTRUMENTE and x.da('Main.mid')]
        x = nod.da('SceneDescription.xml')
        q = re.search(r'numerator="(\d+)" denominator="(\d+)"', x.date.decode('utf8')) if x else None
        s.masura = int(q.group(1)) * PPQ * 4 >> int(q.group(2)) if q else MASURA0
        s.lung = max([p.lung for _, p in s.piste] or [0]) or s.masura
        s.lung = -(-s.lung // s.masura) * s.masura


class Stil:
    def __init__(s, d):
        r = pp.Ritm(d)
        s.tempo, s.el = r.tempo, {}
        ssn = r.stil.da('Main.ssn')
        for rol, nume in r.roluri.items():
            n = ssn.da(nume)
            if n and n.fel == b'Branch':
                e = Element(n)
                if e.piste:
                    s.el[rol] = e
        s.porneste = r.porneste
        s.variatiune = next((v for v in [r.variatiune, 0, 1, 2, 3] if v in s.el), None)
        if not s.el:
            raise ValueError('Ritmul e gol.')


class Pad:
    """Un pad ca un stil cu un singur element."""

    def __init__(s, d, tempo=120):
        r = pp.arbore(d)[0]
        s.tempo, s.porneste, s.variatiune = tempo, 0, 0
        e = Element.__new__(Element)
        p = Pista(r)
        e.piste, e.masura, e.lung = [(2, p)], MASURA0, max(p.lung, 1)
        s.el = {0: e}
        s.o_data = not p.bucla


# ----------------------------------------------------------------------------- FluidSynth

_fs = None


def cheie(p):
    """Ce sunet îi trebuie unei piste: la Kronos ce scrie în ea, la Pa (banca, locul) pentru cele din set, (CC0, CC32, PC) pentru cele din fabrică."""
    if getattr(p, 'cheie', None):
        return p.cheie
    if p.pc is None:
        return None
    b = ps.DUPA_CC.get((p.cc0, p.cc32))
    return (b, p.pc) if b else (p.cc0 or 0, p.cc32 or 0, p.pc)


def _biblioteca():
    global _fs
    if _fs is None:
        if sys.platform == 'win32':
            d = os.path.join(getattr(sys, '_MEIPASS', os.path.dirname(os.path.abspath(__file__))), 'fluidsynth')
            os.add_dll_directory(d)
            f = ctypes.CDLL(os.path.join(d, 'libfluidsynth-3.dll'))
        else:
            f = ctypes.CDLL('libfluidsynth.so.3')
        P, I, S_, D = ctypes.c_void_p, ctypes.c_int, ctypes.c_char_p, ctypes.c_double
        U = ctypes.c_uint
        for n, rez, arg in (
                ('new_fluid_settings', P, []), ('delete_fluid_settings', None, [P]), ('fluid_settings_setstr', I, [P, S_, S_]), ('fluid_settings_setint', I, [P, S_, I]),
                ('fluid_settings_setnum', I, [P, S_, D]), ('new_fluid_synth', P, [P]), ('delete_fluid_synth', None, [P]), ('fluid_synth_sfload', I, [P, S_, I]),
                ('fluid_synth_sfunload', I, [P, I, I]), ('fluid_synth_program_select', I, [P, I, I, I, I]), ('fluid_synth_cc', I, [P, I, I, I]),
                ('fluid_synth_all_sounds_off', I, [P, I]), ('fluid_synth_reset_basic_channel', I, [P, I]), ('fluid_synth_noteon', I, [P, I, I, I]),
                ('fluid_synth_pitch_bend', I, [P, I, I]), ('fluid_synth_pitch_wheel_sens', I, [P, I, I]), ('fluid_synth_set_gain', None, [P, ctypes.c_float]),
                ('fluid_synth_noteoff', I, [P, I, I]), ('new_fluid_audio_driver', P, [P, P]), ('delete_fluid_audio_driver', None, [P]),
                ('fluid_synth_write_s16', I, [P, I, P, I, I, P, I, I]), ('new_fluid_sequencer2', P, [I]), ('delete_fluid_sequencer', None, [P]),
                ('fluid_sequencer_register_fluidsynth', ctypes.c_short, [P, P]), ('fluid_sequencer_get_tick', U, [P]), ('fluid_sequencer_remove_events', None, [P, ctypes.c_short, ctypes.c_short, I]),
                ('fluid_sequencer_send_at', I, [P, P, U, I]), ('new_fluid_event', P, []), ('delete_fluid_event', None, [P]), ('fluid_event_set_source', None, [P, ctypes.c_short]),
                ('fluid_event_set_dest', None, [P, ctypes.c_short]), ('fluid_event_noteon', None, [P, I, ctypes.c_short, ctypes.c_short]),
                ('fluid_event_noteoff', None, [P, I, ctypes.c_short]), ('fluid_event_control_change', None, [P, I, ctypes.c_short, I]), ('fluid_event_pitch_bend', None, [P, I, I]),
                ('fluid_set_log_function', P, [I, P, P])):
            q = getattr(f, n)
            q.restype, q.argtypes = rez, arg
        for k in range(5):
            f.fluid_set_log_function(k, None, None)
        _fs = f
    return _fs


class Sinteza:
    """driver: None = cel al sistemului; 'fisier' = nimic la boxe, se cere sunetul cu ia(n); 'mut' = merge singur, fără boxe (proba)."""

    def __init__(s, gm, driver=None):
        s.f = f = _biblioteca()
        s.set = f.new_fluid_settings()
        f.fluid_settings_setint(s.set, b'synth.midi-channels', 32)
        f.fluid_settings_setint(s.set, b'synth.polyphony', 256)
        f.fluid_settings_setnum(s.set, b'synth.gain', 0.35)
        f.fluid_settings_setnum(s.set, b'synth.reverb.level', 0.4)
        f.fluid_settings_setint(s.set, b'audio.period-size', 256)        # cam 23 ms, să se poată cânta
        f.fluid_settings_setint(s.set, b'audio.periods', 4)
        if driver is None and sys.platform == 'win32':
            for d in (b'wasapi', b'dsound'):
                if f.fluid_settings_setstr(s.set, b'audio.driver', d) == 0:
                    break
        s.syn = f.new_fluid_synth(s.set)
        s.gm = f.fluid_synth_sfload(s.syn, gm.encode('utf8'), 0) if gm else -1
        s.font = -1
        s.seq = f.new_fluid_sequencer2(0)
        s.dest = f.fluid_sequencer_register_fluidsynth(s.seq, s.syn)
        s.drv, s.mut = None, driver == 'mut'
        if driver is None:
            s.drv = f.new_fluid_audio_driver(s.set, s.syn)
            if not s.drv and sys.platform == 'win32':
                f.fluid_settings_setstr(s.set, b'audio.driver', b'dsound')
                f.fluid_settings_setint(s.set, b'audio.period-size', 512)
                s.drv = f.new_fluid_audio_driver(s.set, s.syn)
            if not s.drv:
                s.inchide()
                raise ValueError('Calculatorul nu are ieșire de sunet.')

    def incarca(s, cale):
        if s.font >= 0:
            s.f.fluid_synth_sfunload(s.syn, s.font, 1)
        s.font = s.f.fluid_synth_sfload(s.syn, cale.encode('utf8'), 0) if cale else -1

    def sunet(s, c, p, font):
        """Pune pe canal sunetul și reglajele unei piste. Întoarce None sau, la truse din set, clapele care au tobele lor (restul: trusa GM, pe canalul c + 16)."""
        f, syn = s.f, s.syn
        k = cheie(p)
        q = font.prog.get(k) if k and font else None
        tobe, clape = p.cc0 == 120, None
        if q:
            f.fluid_synth_program_select(syn, c, s.font, q[0], q[1])
            if tobe:
                clape = font.clape.get(k, set())
                f.fluid_synth_program_select(syn, c + 16, s.gm, 128, 0)
        elif tobe:
            if f.fluid_synth_program_select(syn, c, s.gm, 128, p.pc or 0) != 0:
                f.fluid_synth_program_select(syn, c, s.gm, 128, 0)
        else:
            f.fluid_synth_program_select(syn, c, s.gm, 0, (p.pc or 0) if (p.cc0, p.cc32) not in ps.DUPA_CC else 0)
        L = [(11, 127), (64, 0), (1, 0), (10, 64), (91, 0), (93, 0)] + p.reglaje
        for n, v in sorted(p.rpn.items()):
            L += [(101, 0), (100, n), (6, v), (38, 0)]
        L += [(101, 127), (100, 127)]
        for cc, v in L:
            f.fluid_synth_cc(syn, c, cc, v)
            f.fluid_synth_cc(syn, c + 16, cc, v)
        f.fluid_synth_pitch_bend(syn, c, 8192)
        return clape

    def acum(s):
        return s.f.fluid_sequencer_get_tick(s.seq)

    def trimite(s, t, fel, can, a, b=0):
        f = s.f
        e = f.new_fluid_event()
        f.fluid_event_set_source(e, -1)
        f.fluid_event_set_dest(e, s.dest)
        if fel == 'on':
            f.fluid_event_noteon(e, can, a, b)
        elif fel == 'off':
            f.fluid_event_noteoff(e, can, a)
        elif fel == 'cc':
            f.fluid_event_control_change(e, can, a, b)
        else:
            f.fluid_event_pitch_bend(e, can, a)
        f.fluid_sequencer_send_at(s.seq, e, max(0, int(t)), 1)
        f.delete_fluid_event(e)

    def taci(s):
        """Oprește ritmul; ce cânți tu (canalele 8-15) rămâne."""
        s.f.fluid_sequencer_remove_events(s.seq, -1, -1, -1)
        for c in list(range(8)) + list(range(16, 24)):
            s.f.fluid_synth_all_sounds_off(s.syn, c)

    def ia(s, n):
        b = np.zeros(2 * n, 'int16')
        p = b.ctypes.data
        s.f.fluid_synth_write_s16(s.syn, n, p, 0, 2, p, 1, 2)
        return b.reshape(-1, 2)

    def inchide(s):
        if s.drv:
            s.f.delete_fluid_audio_driver(s.drv)
        if s.seq:
            s.f.delete_fluid_sequencer(s.seq)
        if s.syn:
            s.f.delete_fluid_synth(s.syn)
            s.f.delete_fluid_settings(s.set)
        s.drv = s.seq = s.syn = None


class Cantaret:
    """Cântă un Stil: elementele se schimbă la începutul măsurii, acordul imediat."""
    AVANS = 70              # ms pregătite dinainte

    def __init__(s, sint, la_schimbare=lambda rol: None):
        s.x, s.la_schimbare = sint, la_schimbare
        s.lacat = threading.RLock()
        s.stil = s.font = None
        s.rad, s.tip, s.tempo = 0, 'Maj', 120
        s.merge, s.cere, s.var = False, None, 0
        s.fir = None

    # --- pregătirea
    def pune(s, stil, font):
        with s.lacat:
            s.opreste()
            s.stil, s.font, s.tempo = stil, font, stil.tempo
            s.var = stil.variatiune if stil.variatiune is not None else min(stil.el)

    def _reglaje(s, e):
        for c, p in e.piste:
            g = (p.cc0, p.cc32, p.pc, tuple(p.reglaje), tuple(sorted(p.rpn.items())))
            if s._reg.get(c) != g:
                s._reg[c] = g
                s._gm[c] = s.x.sunet(c, p, s.font)

    # --- comenzile
    def porneste(s, rol=None):
        with s.lacat:
            s.opreste()
            if not s.stil:
                return
            rol = s.var if rol is None or rol not in s.stil.el else rol
            s._reg, s._gm, s.suna = {}, {}, {}
            s.rol, s.e = rol, s.stil.el[rol]
            if rol < 4:
                s.var = rol
            s.cere = None
            s._reglaje(s.e)
            s.t0, s.baza, s.pana = s.x.acum() + 60, 0, 0    # t0 (ms) = locul „baza” (tacturi) din element; pana = tacturi deja trimise
            s.merge = True
        if s.x.drv or s.x.mut:
            s.fir = threading.Thread(target=s._ruleaza, args=(object(),), daemon=True)
            s.fir.start()
        s.la_schimbare(rol)

    def opreste(s):
        with s.lacat:
            s.merge = False
            s.x.taci()

    def element(s, rol):
        """Cere un element: la începutul măsurii următoare."""
        with s.lacat:
            if rol not in s.stil.el:
                return False
            if rol < 4:
                s.var = rol
            if s.merge:
                s.cere = rol
            return True

    def acord(s, rad, tip):
        with s.lacat:
            if (rad, tip) == (s.rad, s.tip):
                return
            s.rad, s.tip = rad, tip
            if not s.merge:
                return
            t = s._ms(s.pana)
            for (c, n), (sf, o, p, vel, orig) in list(s.suna.items()):
                if p.fel == 'Drum' or orig is None or sf <= t + 40:
                    continue
                m = p.nota(o, orig, rad, tip)
                if m != n:
                    s.x.trimite(t, 'off', c, n)
                    s.x.trimite(t + 1, 'on', c, m, vel)
                    s.suna.pop((c, n))
                    s.suna[(c, m)] = (sf, o, p, vel, orig)

    def pune_tempo(s, v):
        with s.lacat:
            v = max(30, min(300, v))
            if s.merge:
                s.t0, s.baza = s._ms(s.pana), s.pana
            s.tempo = v
            return v

    # --- mersul
    def _ms(s, tact):
        return s.t0 + (tact - s.baza) * 60000 / (s.tempo * PPQ)

    def _tact(s, ms):
        return s.baza + (ms - s.t0) * s.tempo * PPQ / 60000

    def _ruleaza(s, eu):
        s._eu = eu
        while s.merge and s._eu is eu:
            s.pas()
            time.sleep(0.008)
            if s.x.mut:
                with s.lacat:
                    if s.merge:
                        s.x.ia(400)

    def pas(s):
        with s.lacat:
            if not s.merge:
                return
            limita = s.x.acum() + s.AVANS
            s._stinge(limita)
            while s.merge:
                tinta = s._tact(limita)
                if tinta <= s.pana:
                    break
                capat = (int(s.pana) // s.e.masura + 1) * s.e.masura if s.cere is not None else s.e.lung
                capat = min(capat, s.e.lung)
                s._trimite(s.pana, min(tinta, capat))
                s.pana = min(tinta, capat)
                if s.pana >= capat:
                    s._urmatorul(capat)
            s._stinge(limita)

    def _stinge(s, limita):
        for k, v in list(s.suna.items()):
            if v[0] <= limita:
                s.x.trimite(v[0], 'off', k[0], k[1])
                del s.suna[k]

    def _urmatorul(s, capat):
        t, rol = s._ms(capat), s.cere
        s.cere = None
        if rol is None:
            if getattr(s.stil, 'o_data', False) or s.rol in (8, 9, 12):
                s.merge = False                          # după ending, gata; ce mai sună se stinge la vremea lui
                for k, v in s.suna.items():
                    s.x.trimite(max(v[0], t), 'off', k[0], k[1])
                s.suna = {}
                s.la_schimbare(None)
                return
            rol = s.rol if s.rol < 4 else s.var
        if rol != s.rol:
            for k, v in s.suna.items():
                s.x.trimite(min(v[0], t), 'off', k[0], k[1])
            s.suna = {}
            s.rol, s.e = rol, s.stil.el[rol]
            s._reglaje(s.e)
            s.la_schimbare(rol)
        s.t0, s.baza, s.pana = t, 0, 0

    def _trimite(s, a, b):
        for c, p in s.e.piste:
            lung, L, orig = p.varianta(s.tip)
            if not lung or not L:
                continue
            for w0 in range(int(a // lung) * lung if p.bucla or s.rol < 4 else 0, int(b) + 1, lung if p.bucla or s.rol < 4 else 1 << 30):
                for w, fel, d in L:
                    w += w0
                    if not a <= w < b:
                        continue
                    t = s._ms(w)
                    if fel == 1:
                        s.x.trimite(t, 'cc', c, *d)
                    elif fel == 2:
                        s.x.trimite(t, 'pb', c, d)
                    else:
                        o, vel = d[1], d[2]
                        if p.fel == 'Guitar' and o < 48:        # pe orgă: 24-35 = toate corzile, 36-47 = câte una; aici, aproximativ
                            K = corzi(s.rad, s.tip)
                            for j, n in enumerate(K if o < 36 else [K[min((o - 36) // 2, len(K) - 1)]]):
                                if (c, n) in s.suna:
                                    s.x.trimite(t, 'off', c, n)
                                s.x.trimite(t + 7 * j, 'on', c, n, max(vel, 20) * 3 // 4)
                                s.suna[(c, n)] = (t + max(d[3], 150 if o < 36 else 300) * 60000 / (s.tempo * PPQ), 48, p, vel, None)
                            continue
                        n = p.nota(o, orig, s.rad, s.tip)
                        k = c + 16 if s._gm.get(c) is not None and n not in s._gm[c] else c
                        if (k, n) in s.suna:
                            s.x.trimite(t, 'off', k, n)
                        s.x.trimite(t, 'on', k, n, vel)
                        s.suna[(k, n)] = (t + d[3] * 60000 / (s.tempo * PPQ), o, p, vel, orig)


# ----------------------------------------------------------------------------- claviatura: performance-uri, STS-uri, sunete

class Parte:
    """Lower, Upper1-3 dintr-un performance sau STS, ori un sunet singur."""

    def __init__(s, nod=None, x='', jos=False, sunet=None):
        s.jos = jos
        if sunet:
            b, s.pc = sunet
            _, s.cc0, s.cc32 = ps.BANCI[b]
            s.reglaje, s.rpn, s.mut, s.clape, s.viteza = [(7, 110)], {0: 2, 1: 64, 2: 64}, False, (0, 127), (0, 127)
            return
        m = nod.da('Main.mid').date
        s.cc0, s.cc32, s.pc, s.reglaje, s.rpn = reglaje_pista(m, *pp.piste(m)[0])

        def v(t, i):
            q = re.search(t + r'="(\d+)"', x)
            return int(q.group(1)) if q else i
        s.mut, s.clape = v('mute', 0) == 1, (v('keyrangelow', 0), v('keyrangehigh', 127))
        s.viteza = (v('dynamicrangelow', 0), v('dynamicrangehigh', 127))


class Maini:
    """Un performance sau un STS: părțile și punctul de split (None = toată claviatura e a dreptei)."""

    def __init__(s, nod=None, sunet=None):
        if sunet:
            s.split, s.parti = None, [Parte(sunet=sunet)]
            return
        x = nod.da('ClipDescription.xml')
        x = x.date.decode('utf8', 'replace') if x else ''
        q = re.search(r'keyboardmode="(\d)" splitpoint="(\d+)"', x)
        s.split = int(q.group(2)) if q and q.group(1) == '1' else None
        T = dict(re.findall(r'<Track(\d)Params([^>]*)', x))
        sc = nod.da('Main.ssn', 'RTTracks.scn')
        s.parti = []
        for k, n in enumerate(('Lower', 'Upper1', 'Upper2', 'Upper3')):
            y = sc.da(n + '.plc') if sc else None
            if y and y.da('Main.mid'):
                s.parti.append(Parte(y, T.get(str(k + 1), ''), k == 0))

    def nevoie(s):
        return {cheie(p) for p in s.parti if not p.mut and cheie(p)}


SABLOANE = {frozenset(k): v for k, v in (
    ((0, 4, 7), 'Maj'), ((0, 3, 7), 'Min'), ((0, 4, 7, 10), 'Dom7'), ((0, 4, 10), 'Dom7'), ((0, 3, 7, 10), 'Min7'), ((0, 3, 10), 'Min7'), ((0, 4, 7, 11), 'Maj7'), ((0, 4, 11), 'Maj7'),
    ((0, 3, 7, 11), 'Minmaj7'), ((0, 3, 6, 10), 'Min7b5'), ((0, 3, 6), 'Dim'), ((0, 3, 6, 9), 'Dim7'), ((0, 4, 8), 'Aug'), ((0, 4, 8, 10), 'Aug7'), ((0, 5, 7), 'Sus4'),
    ((0, 5, 7, 10), 'Dom7sus4'), ((0, 2, 7), 'Sus2'), ((0, 4, 7, 9), 'Maj6'), ((0, 3, 7, 9), 'Min6'), ((0, 4, 6, 10), 'Dom7b5'),
    ((0,), 'Maj'), ((0, 4), 'Maj'), ((0, 3), 'Min'), ((0, 10), 'Dom7'), ((0, 7), 'Maj'))}


def recunoaste(note):
    """Clapele ținute în stânga -> (tonica, acordul) sau None. Întâi se încearcă nota de jos ca tonică."""
    if not note:
        return None
    N = sorted(note)
    P = {n % 12 for n in N}
    for r in [N[0] % 12] + sorted(P - {N[0] % 12}):
        t = SABLOANE.get(frozenset((x - r) % 12 for x in P))
        if t:
            return r, t
    return None


class Claviatura:
    """Ce cânți tu, peste ritm. Canalele 8, 10, 11, 12 (cu perechile lor pentru truse, +16)."""
    CANALE = (8, 10, 11, 12)

    def __init__(s, sint, cantaret):
        s.x, s.c = sint, cantaret
        s.maini, s.font, s.gm = None, None, {}
        s.sub, s.suna, s.acord_da, s.de = set(), {}, True, {}
        s.afara = None              # funcția (nota, viteza) care cântă pe orga adevărată în loc de calculator
        s.canale = s.CANALE
        s.lacat = threading.RLock()

    def pune(s, maini, font):
        with s.lacat:
            s.taci()
            s.maini, s.font, s.gm = maini, font, {}
            s.canale = s.CANALE if not maini or len(maini.parti) <= 4 else tuple(range(16))
            for c, p in zip(s.canale, maini.parti if maini else []):
                s.gm[c] = s.x.sunet(c, p, font)

    def taci(s):
        for L in s.suna.values():
            for c, n in L:
                s.x.f.fluid_synth_noteoff(s.x.syn, c, n)
        s.suna, s.sub, s.de = {}, set(), {}
        for c in s.canale:
            s.x.f.fluid_synth_cc(s.x.syn, c, 64, 0)

    def nota(s, n, vel, sursa=0, dreapta=False):
        """vel 0 = ridicată. sursa: canalul MIDI (orgile Korg Pa trimit aceeași clapă pe mai multe canale: contează doar primul). dreapta: fără split."""
        with s.lacat:
            if n in s.suna and s.de.get(n) != sursa:
                return
            if not vel:
                s.de.pop(n, None)
                if s.afara and sursa == -1:
                    s.afara(n, 0)
                s.sub.discard(n)
                for c, m in s.suna.pop(n, []):
                    s.x.f.fluid_synth_noteoff(s.x.syn, c, m)
                return
            if n in s.suna:
                s.nota(n, 0, sursa)
            s.de[n] = sursa
            m = s.maini
            split = m.split if m else 60
            stanga = split is not None and n < split and not dreapta
            L = []
            if s.afara:                                 # ce cânți pe orgă se aude deja din ea
                m = None
                if sursa == -1:
                    s.afara(n, vel)
            for c, p in zip(s.canale, m.parti if m else []):
                if p.mut or p.jos != stanga or not p.clape[0] <= n <= p.clape[1] or not p.viteza[0] <= vel <= p.viteza[1]:
                    continue
                k = c + 16 if s.gm.get(c) is not None and n not in s.gm[c] else c
                s.x.f.fluid_synth_noteon(s.x.syn, k, n, vel)
                L.append((k, n))
            s.suna[n] = L
            if stanga and s.acord_da and s.c.stil:
                s.sub.add(n)
                a = recunoaste(s.sub)
                if a:
                    s.c.acord(*a)

    def mesaj(s, m):
        """Un mesaj MIDI de la o claviatură."""
        if len(m) < 2:
            return
        f = m[0] >> 4
        if f == 9 and len(m) > 2:
            s.nota(m[1], m[2], m[0] & 15)
        elif f == 8:
            s.nota(m[1], 0, m[0] & 15)
        elif f == 11 and len(m) > 2 and m[1] in (1, 11, 64):
            for c in s.canale:
                s.x.f.fluid_synth_cc(s.x.syn, c, m[1], m[2])
        elif f == 14 and len(m) > 2:
            for c in s.canale:
                s.x.f.fluid_synth_pitch_bend(s.x.syn, c, m[1] | m[2] << 7)


class Intrari:
    """Toate claviaturile MIDI legate la calculator."""

    def __init__(s, la_mesaj, fara=None):
        """fara: portul ținut deja de legătura cu Kronos-ul."""
        s.L, s.nume = [], []
        try:
            import rtmidi
            q = rtmidi.MidiIn()
            P = q.get_ports()
            q.delete()
        except Exception:
            return
        for k, n in enumerate(P):
            if n == fara or 'through' in n.lower():
                continue
            try:
                i = rtmidi.MidiIn()
                i.set_callback(lambda ev, _=None: la_mesaj(ev[0]))
                i.open_port(k)
                s.L.append(i)
                s.nume.append(re.sub(r'\s+\d+$', '', n))
            except Exception:                   # folosită de alt program sau de legătura live cu Kronos-ul
                pass

    def inchide(s):
        for i in s.L:
            try:
                i.cancel_callback()
                i.close_port()
                i.delete()
            except Exception:
                pass
        s.L = []


# ----------------------------------------------------------------------------- împreună

def pregateste(ed, cale, tip='style', progres=lambda p: None):
    """(Stil sau Pad sau None, [Maini sau None], Font, fișierul .sf2). La un ritm: cele 4 STS-uri; la un performance sau sunet: una singură."""
    st, M, nev = None, [], set()
    if tip == 'sunet':
        M = [Maini(sunet=cale)]
    else:
        d = ed.octeti(cale)
        if tip == 'perf':
            M = [Maini(pp.arbore(d)[0])]
        else:
            st = Stil(d) if tip == 'style' else Pad(d)
        if tip == 'style':
            a = pp.arbore(d)[0]
            for n in range(4):
                try:
                    M.append(Maini(pp.nod_sts(a, n)))
                except (ValueError, AttributeError):
                    M.append(None)
    for e in st.el.values() if st else ():
        for _, p in e.piste:
            if cheie(p):
                nev.add(cheie(p))
    for m in M:
        if m:
            nev |= m.nevoie()
    return (st, M) + scrie_font(Font(ed.sunete(), nev, progres) if nev else None)


def scrie_font(F):
    """(Font, fișierul .sf2) sau (None, None)"""
    if F and F.inst:
        c = os.path.join(tempfile.gettempdir(), 'ssm-ritm-%d.sf2' % os.getpid())
        F.scrie(c)
        F.date = []
        return F, c
    return F, None
