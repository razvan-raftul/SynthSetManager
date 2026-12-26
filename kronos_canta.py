"""Programele și combi-urile din setul de Kronos, cântate pe calculator cu motorul din pa5_canta.py.

Doar sample-urile user (KMP + KSF) sunt în set; ce folosește doar sample-uri din fabrică sau EXi se ia de pe Kronos (fabrica.py) sau e înlocuit cu un sunet General MIDI din aceeași categorie.
Programul (față de începutul lui): 2568 categoria (5 biți) și subcategoria (<< 5); 2684-2687 clapele oscilatoarelor (jos, sus); pe oscilator, de la 2774, pas 466:
  zonele multisample (22 de octeți; la +20 volumul), de la +176 câte 3 octeți pe zonă, primul = viteza de jos, +198/+199 viteza oscilatorului, +238 octava, +239 semitonuri, +240 sutimi (u16 mic întâi).
Timbrul din combi: +2 canalul (5 biți; 16 = Gch, 0 = canalul 1) și starea, +5 volumul, +7 semitonuri, +8 sutimi, +14 panorama, +37 și +38 clapa de sus și de jos, +40 și +41 viteza de sus și de jos.
KSF: SMP1 = numele 16, banca, începutul (3), apoi al doilea început, începutul și sfârșitul buclei (câte 4); SMD1 +4 bitul 7 = fără buclă.
"""
import hashlib, os, struct
import numpy as np
import kronos_lib as kl
import pa5_canta as pc
from pa5_canta import G, s8

GM = {0: (0, 4, 4, 7), 1: (16, 19, 17), 2: (14, 12, 11), 3: (48, 40, 44), 4: (52, 53), 5: (61, 56), 6: (73, 65), 7: (25, 27, 46), 8: (38, 32, 33), 9: (89, 88, 95), 10: (62, 81, 63),
      11: (80, 81), 12: (98, 100), 13: (99, 101), 14: (28, 55), 15: (0, 0, 47, 47)}


def ksf(cale):
    """(rata, int16, începutul buclei, sfârșitul sau 0) sau None"""
    with open(cale, 'rb') as f:
        b = f.read()
    a = z = 0
    for n, o, l in kl.kchunks(b):
        if n == b'SMP1':
            a, z = struct.unpack('>II', b[o + 32:o + 40])
        elif n == b'SMD1':
            rata, atr, _, canale, biti = struct.unpack('>IBBBB', b[o + 8:o + 16])
            if atr & 0x10 or biti not in (8, 16):
                return None
            d = b[o + 20:o + 8 + l]
            y = np.frombuffer(d[:len(d) // 2 * 2], '>i2').astype('int16') if biti == 16 else np.frombuffer(d, 'int8').astype('int16') * 256
            if canale == 2:
                y = y[::2]
            z += 1
            if not len(y):
                return None
            return (rata or 48000, y, 0, 0) if atr & 0x80 or not 0 <= a < z <= len(y) or z - a < 8 else (rata or 48000, y, a, z)
    return None


class Program:
    def __init__(s, ed, b, i):
        s.ed, s.b, s.i = ed, b, i
        o, n = ed._off('prog', b, i)
        s.r = bytes(ed.d[o:o + n])
        s.cat, s.sub = s.r[2568] & 31, s.r[2568] >> 5
        s.mod = s.r[kl.OSCMODE] & 7
        s.exi = ed.p.is_exi_bank(b)
        s.tobe = not s.exi and s.mod in (2, 5) or s.cat == 15 and s.sub == 0
        L = GM.get(s.cat, (0,))
        s.gm = L[min(s.sub, len(L) - 1)]
        s.cheie = ('k', hashlib.sha1(s.r[24:]).hexdigest()[:20])

    def zone(s):
        """[(multisample, volum, viteză jos, sus, clapă jos, sus, semitonuri, sutimi)], doar cele din set"""
        out = []
        if s.exi or s.mod not in (0, 1):
            return out
        U, ss, r = s.ed.k.U, s.ed.ss, s.r
        for osc in range(1 + s.mod):
            o = kl.ZONE0 + osc * kl.OSC_STRIDE
            cj, cs = r[2684 + 2 * osc], r[2685 + 2 * osc]
            vj0, vs0 = r[o + 198], r[o + 199] or 127
            semi = 12 * s8(r[o + 238]) + s8(r[o + 239])
            fin = struct.unpack('<h', r[o + 240:o + 242])[0]
            sus = vs0
            for z in range(8):
                q = r[o + 22 * z:o + 22 * z + 22]
                jos = max(vj0, r[o + 176 + 3 * z])
                if not q[0]:
                    continue
                if sus >= jos and q[0] == 1 and (U and q[1:16] == U[:15] or q[1:5] == b'KORG' and q[16] == 2):
                    n = q[18] | q[19] << 8
                    if ss.has(n):
                        out.append((n, q[20] / 127, jos, sus, cj, max(cj, cs), semi, fin))
                sus = min(sus, jos - 1)
        return out


class Font(pc.Font):
    def __init__(s, ed, programe, progres=lambda p: None):
        s.ed = ed
        s.programe = {p.cheie: p for p in programe}
        super().__init__(None, set(s.programe), progres)

    def _zone_pentru(s, cheie):
        out = []
        for ms, vol, vj, vs, cj, cs, semi, fin in s.programe[cheie].zone():
            for m, pan in s._pereche(ms):
                jos = 0
                for baza, sus, ton, niv, f in s._kmp(m):
                    a, b = max(jos, cj), min(sus, cs)
                    jos = sus + 1
                    x = s._sample((m, f)) if a <= b else None
                    if x:
                        tot = semi * 100 + ton + fin
                        out.append([(G['clape'], a | b << 8), (G['viteza'], vj | vs << 8), (G['pan'], pan), (G['atenuare'], pc._cb(vol * max(0.0, 1 + niv / 100) * (.75 if pan else 1))),
                                    (G['semi'], round(tot / 100)), (G['fin'], tot - 100 * round(tot / 100)), (G['elib'], -2400), (G['mod'], 1 if x[1] else 0), (G['baza'], baza), (G['sample'], x[0])])
        return out

    def _pereche(s, n):
        """Multisample-urile stereo sunt două la rând, cu numele în -L și -R."""
        a = s.ed.ss.nume_ms(n)
        if a.endswith('-L') and s.ed.ss.has(n + 1) and s.ed.ss.nume_ms(n + 1) == a[:-1] + 'R':
            return [(n, -500), (n + 1, 500)]
        return [(n, 0)]

    def _kmp(s, n):
        try:
            with open(s.ed.ss.kmp_path(n), 'rb') as f:
                b = f.read()
        except OSError:
            return
        for t, o, l in kl.kchunks(b):
            if t == b'RLP1':
                for j in range(o + 8, o + 8 + l - 17, 18):
                    yield b[j] & 127, b[j + 1] & 127, s8(b[j + 2]), s8(b[j + 3]), b[j + 6:j + 18].decode('latin1').strip('\0 ')

    def _citeste(s, k):
        m, f = k
        if not f or f == 'SKIPPEDSAMPL':
            return None
        for d in (s.ed.ss.ksf_folder(m), os.path.join(s.ed.ss.folder, s.ed.ss.base)):
            c = os.path.join(d, f)
            if os.path.exists(c):
                return ksf(c)
        return None


class Parte:
    def __init__(s, p, t=None):
        s.cheie, s.jos, s.mut = p.cheie, False, False
        s.cc0, s.cc32, s.pc = (120 if p.tobe else 121), 0, (0 if p.tobe else p.gm)
        s.program = p
        s.reglaje, semi, fin = [(7, 110), (91, 30)], 0, 0
        s.clape = s.viteza = (0, 127)
        if t:
            semi, fin = s8(t[7]), struct.unpack('<h', t[8:10])[0]
            s.reglaje = [(7, t[5] & 127), (10, t[14] & 127 or 64), (91, 30)]
            s.clape, s.viteza = (t[38], t[37]), (t[41], t[40] or 127)
            s.mut = not t[5]
        s.rpn = {0: 2, 1: max(0, min(127, 64 + round(fin * .64))), 2: 64 + max(-48, min(48, semi))}


def pregateste(ed, x, tip='prog', progres=lambda p: None):
    M = pc.Maini.__new__(pc.Maini)
    M.split = None
    if tip == 'prog':
        M.parti = [Parte(Program(ed, *x))]
    else:
        o = ed._off('combi', *x)[0] + kl.TIMBRES
        L = []
        for t, pb, pi in ed.timbre(*x):
            r = bytes(ed.d[o + t * kl.TIMBRE_SIZE:o + (t + 1) * kl.TIMBRE_SIZE])
            if pb in ed.p.pidx:
                L.append((r[2] & 31, pb, pi, r))
        can = {0, 16} if any(c in (0, 16) for c, *_ in L) else {min((c for c, *_ in L), default=0)}      # claviatura cântă pe Gch și pe canalul 1; restul le cântă KARMA sau secvențe
        M.parti = [Parte(Program(ed, pb, pi), r) for c, pb, pi, r in L if c in can]
        if not M.parti:
            raise ValueError('Combi-ul e gol.')
    F = Font(ed, [p.program for p in M.parti], progres)
    return (None, [M]) + pc.scrie_font(F)
