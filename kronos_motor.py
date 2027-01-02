"""Programele și combi-urile de Kronos, cântate întregi pe laptop: oscilatoare, filtre, anvelope, LFO-uri, timbre, scală și efecte.

Sunetul îl face motor.c, din octeții programului și ai combi-ului. Aici se strâng sample-urile din set, se înlocuiesc cele din fabrică
(din GeneralUser, sau înregistrate de pe orga lui: fabrica.py) și se pun efectele. Ieșirea e cea a lui FluidSynth, cu new_fluid_audio_driver2.
"""
import collections, ctypes, os, re, struct, sys, threading, time
import numpy as np
import efecte as ef, kronos_canta as kc, kronos_efecte as kf, kronos_lib as kl
from pa5_canta import _biblioteca, s8

RATA = 48000
_lib = None
# sample-urile Korg, după nume -> programul General MIDI cu sunetul cel mai apropiat
NUME_GM = [(r'e\.?piano|ep[ -]|rhodes|wurl|suitcase|mk ?i|dx', 4), (r'piano|grand', 0), (r'harpsi', 6), (r'clav', 7), (r'celest', 8), (r'glock', 9), (r'music box', 10), (r'vib(es|ra)', 11), (r'marimba', 12), (r'xylo', 13), (r'bell|chime', 14),
           (r'santur|dulcimer|cimbalom|zymbal', 15), (r'kanun|qanun|zither|koto', 107), (r'accord|musette', 21), (r'harmonica', 22), (r'bandon', 23), (r'church|pipe', 19), (r'org(an)?|tonewheel|cx-?3|vox', 16),
           (r'slap', 36), (r'fretless', 35), (r'ac\.?bass|upright|double ?b', 32), (r'pick.*bass', 34), (r'syn.*bass|bass.*(saw|sq)', 38), (r'bass', 33),
           (r'nylon|classic.*g', 24), (r'12.?str', 25), (r'mandol', 25), (r'(ac|steel|folk).*(g\.?it|gtr|gui)', 25), (r'mute.*(gtr|gui)|ghost', 28), (r'dist|power', 30), (r'overd|lead g', 29), (r'strat|e\.?l?\.?gtr|e\.?l?\.?g', 27), (r'guit|gtr', 27),
           (r'saz|bagl|banjo|sitar|oud|ud\b|bouz', 104), (r'harp\b', 46), (r'pizz', 45), (r'trem.*str', 44), (r'violin|fiddle|kaman', 40), (r'viola', 41), (r'cell', 42), (r'contrab', 43), (r'string|violins|marcato|legato', 48),
           (r'choir|ooh|aah|voice|vox|vocal|scat', 52), (r'timp', 47), (r'orch.*hit|hit', 55), (r'flugel', 56), (r'mute.*(trump|tp)', 59), (r'trump|tp\b|cornet', 56), (r'tromb|tb\b', 57), (r'tuba', 58), (r'f.*horn', 60), (r'brass|sect', 61),
           (r'sopr', 64), (r'a(lto|\.).*sax', 65), (r'tenor|t\.?sax', 66), (r'bari', 67), (r'sax', 65), (r'oboe', 68), (r'eng.*horn', 69), (r'basso', 70), (r'clari|klar', 71), (r'picc', 72), (r'pan ?f|nai', 75), (r'recorder', 74), (r'shaku|ney|kaval', 77), (r'flute|whist', 73),
           (r'duduk|zurna|shana', 111), (r'bagpipe|gaida', 109), (r'kalimb', 108), (r'pwm|square|sq\b|pulse', 80), (r'saw|super', 81), (r'sine', 79), (r'triang', 79), (r'pad|air|wave', 89)]


def biblioteca():
    global _lib
    if _lib is None:
        f = _biblioteca()
        d = getattr(sys, '_MEIPASS', os.path.dirname(os.path.abspath(__file__)))
        c = os.environ.get('SSM_MOTOR') or os.path.join(d, 'motor.dll' if sys.platform == 'win32' else 'motor.so')
        m = ctypes.CDLL(c)
        P, I, F = ctypes.c_void_p, ctypes.c_int, ctypes.c_float
        for n, rez, arg in (('km_nou', P, [F]), ('km_sample', I, [P, P, I, F, I, I]), ('km_sample_la', None, [P, I, P, I, F, I, I]), ('km_scena', P, [ctypes.c_char_p, I]), ('km_comutatoare', None, [P, I, I]),
                            ('km_prog', I, [P, ctypes.c_char_p, ctypes.c_char_p, P, I]), ('km_zone', None, [P, I, I, I, I, P, P]), ('km_fx', None, [P, I, I, F, F, F]), ('km_op', I, [P, I, I, I, P, I]),
                            ('km_octet', None, [P, I, I, I, I]), ('km_scala', None, [P, I, P]), ('km_ev', I, [P, I, I, I, F, P]), ('km_gata', I, [P]), ('km_sterge_scena', None, [P]), ('km_sterge', None, [P]),
                            ('km_nivel', None, [P, F, F]), ('km_varf', F, [P]), ('km_voci', I, [P]), ('km_sunet', None, [P, I, P, P])):
            q = getattr(m, n)
            q.restype, q.argtypes = rez, arg
        f.new_fluid_audio_driver2.restype, f.new_fluid_audio_driver2.argtypes = P, [P, P, P]
        _lib = m
    return _lib


# ----------------------------------------------------------------------------- sunetele General MIDI

class Gm:
    """Zonele unui SoundFont, fără să-l încarce în memorie."""

    def __init__(s, cale):
        s.cale = cale
        s.zone_ = {}
        with open(cale, 'rb') as f:
            d = f.read(12)
            buc, smpl = {}, None
            while True:
                h = f.read(8)
                if len(h) < 8:
                    break
                t, n = h[:4], struct.unpack('<I', h[4:])[0]
                if t != b'LIST':
                    f.seek(n + (n & 1), 1)
                    continue
                fel, sfarsit = f.read(4), f.tell() + n - 4
                while f.tell() < sfarsit:
                    u, m = struct.unpack('<4sI', f.read(8))
                    if fel == b'pdta':
                        buc[u] = f.read(m)
                    else:
                        if u == b'smpl':
                            smpl = f.tell(), m // 2
                        f.seek(m, 1)
                    f.seek(m & 1, 1)
        s.y = np.memmap(cale, '<i2', 'r', smpl[0], (smpl[1],))
        s.b = buc
        s.pr = {}
        L = [struct.unpack('<HHH', buc[b'phdr'][k + 20:k + 26]) for k in range(0, len(buc[b'phdr']), 38)]
        for k, (p, b, bag) in enumerate(L[:-1]):
            s.pr[b, p] = bag, L[k + 1][2]

    def _gen(s, bag, gen, k):
        a, z = struct.unpack('<H', s.b[bag][4 * k:4 * k + 2])[0], struct.unpack('<H', s.b[bag][4 * k + 4:4 * k + 6])[0]
        return {struct.unpack('<H', s.b[gen][4 * i:4 * i + 2])[0]: s.b[gen][4 * i + 2:4 * i + 4] for i in range(a, z)}

    def zone(s, banca, prog, vit=100):
        """[(jos, sus, baza, ton, volum, (date, rata, buclă a, z) stânga, dreapta sau None)]"""
        if (banca, prog) in s.zone_:
            return s.zone_[banca, prog]
        if (banca, prog) not in s.pr:
            return s.zone(banca, 0) if prog else []
        i16 = lambda g, k, d=0: struct.unpack('<h', g[k])[0] if k in g else d
        out = []
        a, z = s.pr[banca, prog]
        gp = {}
        for k in range(a, z):
            g = s._gen(b'pbag', b'pgen', k)
            if 41 not in g:
                gp = g
                continue
            g = {**gp, **g}
            kp, vp = g.get(43, b'\0\x7f'), g.get(44, b'\0\x7f')
            if not vp[0] <= vit <= vp[1]:
                continue
            i = i16(g, 41)
            ia, iz = struct.unpack('<H', s.b[b'inst'][22 * i + 20:22 * i + 22])[0], struct.unpack('<H', s.b[b'inst'][22 * i + 42:22 * i + 44])[0]
            gi = {}
            for j in range(ia, iz):
                h = s._gen(b'ibag', b'igen', j)
                if 53 not in h:
                    gi = h
                    continue
                h = {**gi, **h}
                ki, vi = h.get(43, b'\0\x7f'), h.get(44, b'\0\x7f')
                jos, sus = max(kp[0], ki[0]), min(kp[1], ki[1])
                if jos > sus or not vi[0] <= vit <= vi[1]:
                    continue
                q = 46 * i16(h, 53)
                st, en, la, lz, rata, rad, cor = struct.unpack('<IIIIIBb', s.b[b'shdr'][q + 20:q + 42])
                mod = i16(h, 54) & 3
                n = en - st
                la, lz = la - st + i16(h, 2) + 32768 * i16(h, 45), lz - st + i16(h, 3) + 32768 * i16(h, 50)
                baza = i16(h, 58, -1)
                ton = 100 * (i16(h, 51) + i16(g, 51)) + i16(h, 52) + i16(g, 52) + cor
                vol = 10 ** (-(i16(h, 48) + i16(g, 48)) * .4 / 200)
                out.append([jos, sus, baza if 0 <= baza <= 127 else rad if rad <= 127 else 60, ton, vol, (st, n, rata, la if mod and 0 <= la < lz <= n else 0, lz if mod and 0 <= la < lz <= n else 0), None, i16(h, 17) + i16(g, 17)])
        # perechile stereo
        bune = []
        for x in out:
            p = next((y for y in bune if y[6] is None and y[:3] == x[:3] and y[7] * x[7] < 0), None)
            if p:
                p[5], p[6] = (p[5], x[5]) if p[7] < 0 else (x[5], p[5])
            elif not any(y[0] <= x[0] and x[1] <= y[1] and y[6] is None for y in bune) or len(bune) < 200 and x[7] == 0 and False:
                bune.append(list(x))
        s.zone_[banca, prog] = bune
        return bune


def gm_pentru(nume, cat, sub):
    t = nume.lower()
    for r, p in NUME_GM:
        if t and re.search(r, t):
            return p
    L = kc.GM.get(cat, (0,))
    return L[min(sub, len(L) - 1)]


# ----------------------------------------------------------------------------- scala

PURA = [0, -29, 4, 16, -14, -2, -10, 2, 14, -16, 18, -12]
SCALE = {1: PURA, 2: [0, 33, 4, 16, -14, -2, 31, 2, 14, -16, 18, -12], 3: [0, 0, 0, 0, -50, 0, 0, 0, 0, 0, 0, -50], 4: [0, 14, 4, -6, 8, -2, 12, 2, 16, 6, -4, 10],
         5: [0, -10, -8, -6, -10, -2, -12, -4, -8, -12, -4, -8], 6: [0, -10, -7, -6, -14, -2, -10, -3, -8, -10, -4, -12], 7: [0, 0, 30, 0, 0, -20, 0, 10, 0, 0, 40, 0], 8: [0, 30, 0, -40, 0, 0, 30, 0, 0, 0, 0, 0]}


def centi(ed, tip, ton):
    """12 sutimi, pentru fiecare notă, cu scala rotită pe tonul ei."""
    if tip >= 11 and ed.glob is not None:
        o = ed.glob + 12592 + 12 * (tip - 11)
        T = [s8(x) for x in ed.d[o:o + 12]]
    else:
        T = SCALE.get(tip, [0] * 12)
    return np.array([T[(n - ton) % 12] for n in range(12)], 'float32')


# ----------------------------------------------------------------------------- motorul

def _memorie():
    """Câtă memorie pot ține sample-urile: cel mult o treime din a calculatorului."""
    try:
        class M(ctypes.Structure):
            _fields_ = [('l', ctypes.c_ulong), ('p', ctypes.c_ulong)] + [(n, ctypes.c_ulonglong) for n in 'abcdefg']
        m = M()
        m.l = ctypes.sizeof(m)
        ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m))
        return max(600 << 20, min(4 << 30, m.a // 3))
    except Exception:
        return 1 << 30


class Scena:
    """Un program sau un combi pregătit de cântat."""

    def __init__(s, M, ed, tip, b, i):
        s.M, s.ed, s.tip, s.b, s.i = M, ed, tip, b, i
        s.L = L = M.l
        o, n = ed._off(tip, b, i)
        s.r = r = bytes(ed.d[o:o + n])
        s.p = L.km_scena(r[:1190], tip == 'combi')
        s.folosite, s.lipsa, s.timbre, s.terte = set(), [], [], []
        s.sters, s.ton_t = False, None
        s.ton_terta_lui = None
        q = 4796 if tip == 'combi' else 2572
        L.km_comutatoare(s.p, r[q], r[q + 1])
        o = 4793 if tip == 'combi' else 2569
        s.scala_lui = s.scala = r[o], r[o + 1]
        fx = True
        if tip == 'combi':
            s.terte = ed.timbre_terta(b, i)
            T = []
            for t in range(16):
                x = r[kl.TIMBRES + t * kl.TIMBRE_SIZE:kl.TIMBRES + (t + 1) * kl.TIMBRE_SIZE]
                st = x[2] >> 5
                if (st == 1 or not st and t in s.terte) and kl.ID_PB.get(x[1]) in ed.p.pidx:
                    T.append((t, x))
            # claviatura cântă pe canalul global și pe canalul 1; restul le cântă KARMA sau secvențe
            can = {0, 16} if any(x[2] & 31 in (0, 16) for _, x in T) else {min((x[2] & 31 for _, x in T), default=0)}
            T = [(t, x) for t, x in T if x[2] & 31 in can]
            if not T:
                raise ValueError('Combi-ul e gol.')
            for t, x in T:
                s._program(kl.ID_PB[x[1]], x[0], x, t)
        else:
            fx = not s._program(b, i, None, 0)
        if fx:
            s._efecte()

    # --- timbrele
    def _program(s, b, i, t, nr):
        """Întoarce True dacă sunetul e înregistrat de pe orgă, cu efectele lui cu tot."""
        ed, M = s.ed, s.M
        P = kc.Program(ed, b, i)
        r, luat, nume = P.r, None, ed.nume('prog', b, i)
        simplu = P.exi or P.mod not in (0, 1)
        proprii = [] if simplu else [z for z in P.zone()]
        if not proprii:
            import fabrica
            luat = fabrica.citeste(P.cheie)
            if not luat:
                s.lipsa.append(P.cheie)
        if simplu or luat:
            g = bytearray(M.neutru(ed))
            g[2558:2572] = r[2558:2572]
            g[2558] &= 0xF8
            g[2560] &= 127
            r = bytes(g)
        tobe = P.tobe
        sc = s._scala(r, t)
        if nr in s.terte and s.ton_terta_lui is None:
            s.ton_terta_lui = r[2570]
        k = s.L.km_prog(s.p, r, bytes(t) if t else None, sc.ctypes.data, int(bool(tobe)))
        s.timbre.append(dict(t=nr, nume=nume, oct=bytearray(t) if t else None, r=r, P=P))
        if luat:
            rata, tb, N = luat
            jos, Z = 0, []
            for j, (n, y, a, z) in enumerate(N):
                sus = n if tb else 127 if j == len(N) - 1 else (n + N[j + 1][0]) // 2
                Z.append((n if tb else jos, sus, n, int(tb), M.sample(s, ('luat', P.cheie, j), lambda y=y: (rata, y, a, z)), -1, 0, 1))
                jos = sus + 1
            s._zone(k, 0, 0, Z)
        elif simplu:
            s._zone(k, 0, 0, M.din_gm(s, 128 if tobe else 0, 0 if tobe else gm_pentru(nume, P.cat, P.sub), tobe))
        else:
            s._oscilatoare(k, P, r)
        return bool(luat)

    def _oscilatoare(s, k, P, r):
        ed, M = s.ed, s.M
        U, ss = ed.k.U, ed.ss
        for osc in range(1 + P.mod):
            o = kl.ZONE0 + osc * kl.OSC_STRIDE
            for z in range(8):
                q = r[o + 22 * z:o + 22 * z + 22]
                if not q[0]:
                    continue
                n = q[18] | q[19] << 8
                al_lui = U and q[1:16] == U[:15]
                if q[0] == 1 and (al_lui or q[1:5] == b'KORG' and q[16] in (2, 3)) and ss.has(n):
                    st = q[17] & 1 if al_lui else q[16] & 1
                    s._zone(k, osc, z, M.din_set(s, ed, n, n + 1 if st and ss.has(n + 1) else None))
                elif q[1:5] == b'KORG' or q[0] == 2:
                    nume = M.nume_korg(ed, q[16], n) if q[0] == 1 and q[16] not in (2, 3) else ''
                    s._zone(k, osc, z, M.din_gm(s, 0, gm_pentru(nume, P.cat, P.sub)))

    def _zone(s, k, osc, z, Z):
        if Z:
            a = np.array([[x[0], x[1], x[2], x[3], 0, 127, x[4], x[5]] for x in Z], 'int32')
            f = np.array([[x[6], x[7]] for x in Z], 'float32')
            s.L.km_zone(s.p, k, osc, z, len(Z), a.ctypes.data, f.ctypes.data)

    def _efecte(s):
        for k, h in enumerate(ef.ANTET):
            t, da = s.r[h], bool(s.r[h + 1] & 64)
            if not t:
                continue
            try:
                w, tr, O = kf.traduce(t, s.r[h - 64:h], s.M.tempo)
            except (ZeroDivisionError, ValueError, KeyError, OverflowError):
                continue
            s.L.km_fx(s.p, k, da and bool(O), w, tr, 1)
            for fel, masca, p in O[:10]:
                v = np.array(list(p) + [0] * (40 - len(p)), 'float32')
                s.L.km_op(s.p, k, fel, masca, v.ctypes.data, 40)

    # --- în timpul cântatului
    def _scala(s, r, t):
        tip, ton = s.scala
        if t and t[34] & 32:                # timbrul ascultă de scala programului (terța)
            tip, ton = r[2569], r[2570] if s.ton_t is None else s.ton_t
        return centi(s.ed, tip, ton)

    def pune_scala(s, tip, ton):
        s.scala = tip, ton
        for k, x in enumerate(s.timbre):
            v = s._scala(x['r'], x['oct'])
            s.L.km_scala(s.p, k, v.ctypes.data)

    def octet(s, k, o, v):
        """Schimbă un octet al timbrului k (volum, pornit, panoramă)."""
        s.timbre[k]['oct'][o] = v
        s.L.km_octet(s.p, k, 1, o, v)

    def sterge(s):
        if not s.sters:
            s.sters = True
            s.L.km_sterge_scena(s.p)


class Motor:
    def __init__(s, gm, driver=None):
        s.l, s.f = biblioteca(), _biblioteca()
        s.e = s.l.km_nou(RATA)
        s.gm = Gm(gm) if gm else None
        s.tempo = 120
        s.smp, s.libere, s.octeti, s.max = collections.OrderedDict(), [], 0, _memorie()
        s.lacat, s.coada = threading.RLock(), threading.Lock()
        s.kmp, s.korg, s._neutru = {}, {}, None
        s.acum = None
        s.scene = collections.OrderedDict()
        s.de_sters = []
        s.drv, s.set, s.merge = None, None, True
        if driver is None:
            f = s.f
            for dr in (b'wasapi', b'dsound') if sys.platform == 'win32' else (None,):
                s.set = f.new_fluid_settings()
                f.fluid_settings_setnum(s.set, b'synth.sample-rate', float(RATA))
                f.fluid_settings_setint(s.set, b'audio.period-size', 256 if dr != b'dsound' else 512)
                f.fluid_settings_setint(s.set, b'audio.periods', 3)
                if dr:
                    f.fluid_settings_setstr(s.set, b'audio.driver', dr)
                s.drv = f.new_fluid_audio_driver2(s.set, ctypes.cast(s.l.km_audio, ctypes.c_void_p), s.e)
                if s.drv:
                    break
                f.delete_fluid_settings(s.set)
                s.set = None
            if not s.drv:
                raise ValueError('Calculatorul nu are ieșire de sunet.')
        elif driver == 'mut':
            threading.Thread(target=s._mut, daemon=True).start()

    def _mut(s):
        while s.merge:
            s.ia(480)
            time.sleep(.01)

    def ia(s, n):
        y = np.zeros((2, n), 'float32')
        s.l.km_sunet(s.e, n, y[0].ctypes.data, y[1].ctypes.data)
        return y

    def ev(s, fel, a=0, b=0, f=0., p=None):
        with s.coada:
            s.l.km_ev(s.e, fel, a, b, f, p)

    # --- sample-urile
    def sample(s, sc, cheie, citeste):
        """Numărul sample-ului în motor; se citește o singură dată."""
        if cheie in s.smp:
            s.smp.move_to_end(cheie)
            sc.folosite.add(cheie)
            return s.smp[cheie][0]
        x = citeste()
        if not x:
            return -1
        rata, y, a, z = x
        y = np.ascontiguousarray(y, '<i2')
        if s.libere:
            k = s.libere.pop()
            s.l.km_sample_la(s.e, k, y.ctypes.data, len(y), rata, int(a), int(z))
        else:
            k = s.l.km_sample(s.e, y.ctypes.data, len(y), rata, int(a), int(z))
        s.smp[cheie] = k, y
        if cheie[0] != 'gm':
            s.octeti += y.nbytes
        sc.folosite.add(cheie)
        return k

    def din_set(s, sc, ed, n, drept):
        def kmp(m):
            c = ed.ss.kmp_path(m)
            if c not in s.kmp:
                s.kmp[c] = list(kc.Font._kmp(_Cu(ed), m))
            return s.kmp[c]

        def unul(m, f):
            if not f or f == 'SKIPPEDSAMPL':
                return -1
            d = ed.ss.ksf_folder(m)
            return s.sample(sc, ('ksf', d, f), lambda: kc.Font._citeste(_Cu(ed), (m, f)))
        out, jos = [], 0
        D = kmp(drept) if drept is not None else []
        for j, (baza, sus, ton, niv, f) in enumerate(kmp(n)):
            k = unul(n, f)
            k2 = unul(drept, D[j][4]) if j < len(D) else -1
            if k >= 0:
                out.append((jos, sus, baza, 0, k, k2, ton, max(0.0, 1 + niv / 100)))
            jos = sus + 1
        return out

    def din_gm(s, sc, banca, prog, tobe=False):
        if not s.gm:
            return []
        out = []
        for jos, sus, baza, ton, vol, st, dr, _ in s.gm.zone(banca, prog):
            k = [s.sample(sc, ('gm', x[0]), lambda x=x: (x[2], s.gm.y[x[0]:x[0] + x[1]], x[3], x[4])) if x else -1 for x in (st, dr)]
            out.append((jos, sus, baza, 0, k[0], k[1], ton, vol * .9))
        return out

    def nume_korg(s, ed, banca, n):
        """Numele unui multisample Korg, din KSC-ul setului. banca: 0, 1 = ROM mono și stereo, 4, 5 = EXs1…"""
        c = ed.ss.folder, ed.ss.base
        if c not in s.korg:
            s.korg[c] = {(int(m.group(1)), int(m.group(2))): m.group(3).strip() for m in (re.match(r'#>EXS(\d+)\.MS(\d+)\.\d+\.\d+\.(.*)', l) for l in ed.ss.ub) if m}
        return '' if banca & 1 else s.korg[c].get((0 if banca < 2 else banca // 2 - 1, n), '')

    def neutru(s, ed):
        """Un Init Program, pentru sunetele care vin gata făcute."""
        if s._neutru is None:
            r = bytearray(4960)
            b = next((b for b in ed.p.prog_banks() if not ed.p.is_exi_bank(b)), None)
            try:
                r[:] = ed.program_gol(b)
            except (ValueError, KeyError):
                r[2684:2688] = bytes((0, 127, 0, 127))
            o = 2774
            r[2580] = 227           # fără EQ
            r[o] = 1
            r[o + 20] = 127
            r[o + 198:o + 200] = bytes((1, 127))
            r[o + 197] = 0
            r[o + 244] = 10
            r[o + 252:o + 254] = bytes((2, 254))
            r[o + 262] = 0
            r[o + 268:o + 274] = bytes((0, 99, 99, 0, 0, 99))
            r[o + 361] = 128
            r[o + 367:o + 369] = bytes((127, 60))
            r[o + 377:o + 389] = bytes((0, 0, 99, 0, 99, 0, 99, 32, 0, 0, 0, 5))
            r[o + 419] = 64
            r[o + 422:o + 424] = bytes((127, 127))
            s._neutru = bytes(r)
        return s._neutru

    # --- scenele
    def pregateste(s, ed, tip, b, i):
        """Scena sunetului, din cele ținute sau făcută acum."""
        o, n = ed._off(tip, b, i)
        semn = hash(bytes(ed.d[o:o + n]))
        k = id(ed), tip, b, i, semn
        with s.lacat:
            if k in s.scene:
                s.scene.move_to_end(k)
                return s.scene[k]
            x = s.scene[k] = Scena(s, ed, tip, b, i)
            s._curata()
            return x

    def _curata(s):
        """Scoate scenele vechi când sunt prea multe sau sample-urile lor ocupă prea mult."""
        s.de_sters = [x for x in s.de_sters if not s._poate(x)]
        while len(s.scene) > 40 or s.octeti > s.max and len(s.scene) > 2:
            k = next((k for k, x in s.scene.items() if x is not s.acum), None)
            if k is None or k == next(reversed(s.scene)):
                break
            x = s.scene.pop(k)
            s.ev(9, p=x.p)
            s.de_sters.append(x)
            vii = set().union(*(y.folosite for y in list(s.scene.values()) + s.de_sters if y is not x)) if s.octeti > s.max else None
            if vii is not None:
                for _ in range(40):
                    if s.l.km_gata(x.p):
                        break
                    time.sleep(.005)
                if s._poate(x):
                    s.de_sters.remove(x)
                    for c in x.folosite - vii:
                        if c[0] != 'gm' and c in s.smp:
                            q, y = s.smp.pop(c)
                            s.octeti -= y.nbytes
                            s.libere.append(q)

    def _poate(s, x):
        if s.l.km_gata(x.p):
            x.sterge()
            return True
        return False

    def uita(s):
        """Toate scenele se fac din nou (s-au înregistrat sunete noi)."""
        with s.lacat:
            s.pune(None)
            for x in s.scene.values():
                s.ev(9, p=x.p)
                s.de_sters.append(x)
            s.scene.clear()

    def pune(s, x):
        s.acum = x
        s.ev(6, p=x.p if x else None)

    def nivel(s, vol):
        s.l.km_nivel(s.e, vol, s.tempo)

    def inchide(s):
        s.merge = False
        time.sleep(.03)
        if s.drv:
            s.f.delete_fluid_audio_driver(s.drv)
            s.f.delete_fluid_settings(s.set)
        s.drv = None
        with s.lacat:
            for x in list(s.scene.values()) + s.de_sters:
                x.sterge()
            s.scene.clear()
            s.l.km_sterge(s.e)


class _Cu:
    """Doar setul, pentru funcțiile de citit din kronos_canta.Font."""

    def __init__(s, ed):
        s.ed = ed


class Claviatura:
    """Clapele, pedala, joystick-ul și ribbon-ul, spre motor."""

    def __init__(s, M):
        s.M, s.sc = M, None
        s.de, s.afara, s.lacat = {}, None, threading.RLock()
        s.transp = 0

    def pune(s, sc):
        s.sc = sc
        s.M.pune(sc)

    def taci(s):
        s.de.clear()
        s.M.ev(7)
        s.M.ev(2, 64, 0, 0.)

    def nota(s, n, vel, sursa=0, dreapta=False):
        with s.lacat:
            if n in s.de and s.de[n] != sursa:
                return
            if s.afara:
                if sursa == -1:
                    s.afara(n, vel)
                return
            if not vel:
                s.de.pop(n, None)
                s.M.ev(1, n)
                return
            if n in s.de:
                s.M.ev(1, n)
            s.de[n] = sursa
            s.M.ev(0, n, vel)

    def mesaj(s, m):
        if len(m) < 2 or s.afara:
            return
        f = m[0] >> 4
        if f == 9 and len(m) > 2:
            s.nota(m[1], m[2], m[0] & 15)
        elif f == 8:
            s.nota(m[1], 0, m[0] & 15)
        elif f == 11 and len(m) > 2:
            if m[1] == 16:
                s.ribon((m[2] - 64) / 63)
            else:
                s.M.ev(2, m[1], 0, m[2] / 127)
        elif f == 13:
            s.M.ev(4, 0, 0, m[1] / 127)
        elif f == 14 and len(m) > 2:
            s.M.ev(3, 0, 0, max(-1., min(1., ((m[1] | m[2] << 7) - 8192) / 8191)))

    def ribon(s, v):
        """-1 … 1; 0 = în mijloc sau degetul ridicat"""
        s.M.ev(5, 0, 0, max(-1., min(1., v)))

    def transpune(s, n):
        s.transp = n
        s.taci()
        s.M.ev(8, n)
