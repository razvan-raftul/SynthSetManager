"""Pa5X: schimbarea unui ritm din set: părți din fișiere MIDI, tobe bătute pas cu pas, sunete WAV, intro și ending aduse din alt ritm.

Aflat pe 28 decembrie 2026, pe 74 de ritmuri și 8801 de sample-uri dintr-un set:
  Un element = <Nume>.scn: instrumentele (.pdc), SceneDescription.xml (pistele: Bass 1 … Acc5 8) și, rar, Chords.csc (acordurile unui intro).
  Rolul elementului stă în SessionDescription.xml; fiecare rol are mereu același scenenum și același nume.
  O pistă: pista MIDI 0 = reglajele (sunetul, volumul), de 1536 de tacturi; pista 1 = notele, de la 1536, cu note off 0x80, până la End of Track.
  Variațiunile se repetă (<Loop number="-1" length="-1"/>), restul se cântă o dată (0, 0).
  Sample neprelucrat: 00000008 00000042, ID, 01 10, rata, n, 36 de zerouri, n-1, 0, n-1, 01000008, 2n, apoi 16 biți, octetul mare întâi.
Scrierea NU e încercată pe o orgă adevărată.
"""
import base64, hashlib, re, struct, zlib
import numpy as np
import pa5_lib as p5
import pa5_piesa as pp
import pa5_sunete as ps

MASURA0, PPQ = 1536, 384
# rol: (numele spus, numele nodului, scenenum)
ELEMENTE = {0: ('Variațiunea 1', 'Var1', 4), 1: ('Variațiunea 2', 'Var2', 5), 2: ('Variațiunea 3', 'Var3', 6), 3: ('Variațiunea 4', 'Var4', 7),
            4: ('Intro 1', 'Intro1', 1), 5: ('Intro 2', 'Intro2', 2), 11: ('Intro 3, Count In', 'CountIn', 3),
            6: ('Fill 1', 'Fill1', 8), 7: ('Fill 2', 'Fill2', 9), 13: ('Fill 3', 'Fill3', 10), 14: ('Fill 4', 'Fill4', 11), 10: ('Break', 'Break', 12),
            8: ('Ending 1', 'End1', 13), 9: ('Ending 2', 'End2', 14), 12: ('Ending 3', 'End3', 15)}
PISTE = pp.INSTRUMENTE
MAX_MASURI = 32
TOBE = {35: 'toba mare 2', 36: 'toba mare', 37: 'rimshot', 38: 'toba mică', 39: 'bătaie din palme', 40: 'toba mică 2', 41: 'tom jos', 42: 'fus închis', 43: 'tom jos 2',
        44: 'fus cu pedala', 45: 'tom mijlociu', 46: 'fus deschis', 47: 'tom mijlociu 2', 48: 'tom sus', 49: 'crash', 50: 'tom sus 2', 51: 'ride', 53: 'clopotul de la ride',
        54: 'tamburină', 55: 'splash', 56: 'talangă', 57: 'crash 2', 60: 'bongo sus', 61: 'bongo jos', 62: 'conga închisă', 63: 'conga deschisă', 64: 'conga jos',
        69: 'cabasa', 70: 'maracas', 75: 'claves', 80: 'trianglu închis', 81: 'trianglu deschis'}
NOTE = ('Do', 'Do diez', 'Re', 'Re diez', 'Mi', 'Fa', 'Fa diez', 'Sol', 'Sol diez', 'La', 'La diez', 'Si')
RAD_XML = ('C', 'Cs', 'D', 'Ds', 'E', 'F', 'Fs', 'G', 'Gs', 'A', 'As', 'B')
_KIT = zlib.decompress(base64.b64decode('eNpjEFvEAAb1DKNgcAINBob/jAwMDWAEBmoM/EAIBPysMEUsTxjq/yFpgvMZGesZ6sEawTpSGNxAFB+DMAMSCwgEGbggKoAk0z8msIggA0MySFBQMNlICMSDATQuMmADu81W2/Zq/b8AhDDQFQzJlkCGHELMBggZkxmigEwHBgYGAKoWFL8='))
_INTR_KIT = bytes.fromhex('7fff014000000060000000057f7f7f7f7f7f7f7f')
_REC = bytes.fromhex('0000000000001f520a0163005a000000040f00')


# ----------------------------------------------------------------------------- citirea

def _text(n):
    return n.date.decode('utf8')


class Ritm:
    """Un .stg deschis pentru schimbat."""

    def __init__(s, d):
        s.r = pp.Ritm(d)
        s.main = s.r.stil.da('Main.ssn')

    def octeti(s):
        return s.r.r.octeti()

    def nod(s, rol):
        n = s.r.roluri.get(rol)
        x = s.main.da(pp._din_xml(n)) if n else None
        return x if x and x.copii is not None else None

    def cere(s, rol):
        n = s.nod(rol)
        if not n:
            raise ValueError('Ritmul nu are %s.' % ELEMENTE[rol][0])
        return n

    def masura(s, rol):
        n = s.nod(rol)
        q = re.search(r'numerator="(\d+)" denominator="(\d+)"', _text(n.da('SceneDescription.xml'))) if n and n.da('SceneDescription.xml') else None
        return int(q.group(1)) * PPQ * 4 >> int(q.group(2)) if q else MASURA0

    def pdc(s, rol, pista):
        n = s.nod(rol)
        return n.da(pista + '.pdc') if n else None

    def lung(s, rol):
        """Tacturile elementului."""
        L = [lungimea(p) for p in map(lambda x: s.pdc(rol, x), PISTE) if p]
        return max(L or [0])


def lungimea(pdc):
    m = pdc.da('Main.mid').date
    return max([sum(e[0] for e in pp.evenimente(m, a, b)) - MASURA0 for a, b in pp.piste(m)[1:]] or [0])


def note(pdc):
    """[[tactul, nota, viteza, durata]] din prima variantă de acord."""
    m = pdc.da('Main.mid').date
    P = pp.piste(m)
    if len(P) < 2:
        return []
    return note_din([(dt, c, m[p:q]) for dt, c, p, q in pp.evenimente(m, *P[1])], -MASURA0)


def note_din(L, t0=0):
    out, desc, t = [], {}, t0
    for dt, c, d in L:
        t += dt
        f = c >> 4
        if f == 9 and d[1]:
            n = [t, d[0], d[1], 0]
            desc.setdefault((c & 15, d[0]), []).append(n)
            out.append(n)
        elif f in (8, 9) and desc.get((c & 15, d[0])):
            n = desc[(c & 15, d[0])].pop(0)
            n[3] = max(1, t - n[0])
    for q in desc.values():
        for n in q:
            n[3] = max(1, t - n[0])
    return out


def sunetul(pdc):
    """(CC0, CC32, program) din reglajele pistei"""
    c0 = c32 = pc = None
    m = pdc.da('Main.mid').date
    for _, c, p, q in pp.evenimente(m, *pp.piste(m)[0]):
        if c >> 4 == 11 and m[p] == 0:
            c0 = m[p + 1]
        elif c >> 4 == 11 and m[p] == 32:
            c32 = m[p + 1]
        elif c >> 4 == 12:
            pc = m[p]
    return c0, c32, pc


def e_toba(pdc):
    """Notele nu se mută după acord."""
    x = pdc.da('ClipDescription.xml')
    q = re.search(r'<Pattern type="(\w*)"', _text(x)) if x else None
    return not q or q.group(1) == 'Drum'


# ----------------------------------------------------------------------------- scrierea notelor

def _pista_note(N, lung, rest=()):
    """Notele (și alte evenimente: (tact, status, date)) -> octeții unei piste MIDI, fără antet."""
    E = []
    for t, n, v, d in N:
        if -MASURA0 <= t < lung:                        # unele ritmuri au o mică introducere înainte de primul timp
            E.append((t, 1, 0x90, bytes((n, v))))
            E.append((min(lung, t + max(1, d)), 0, 0x80, bytes((n, 64))))
    E += [(t, 0.5, c, d) for t, c, d in rest if -MASURA0 <= t < lung]
    E.sort(key=lambda e: (e[0], e[1]))
    o, st, u = b'', None, -MASURA0
    for t, _, c, d in E:
        o += pp._scrie_vlq(t - u) + (b'' if c == st else bytes((c,))) + d
        st, u = c, t
    return o + pp._scrie_vlq(lung - u) + b'\xff\x2f\0'


def _mid(piste):
    return b'MThd' + struct.pack('>IHHH', 6, 1, len(piste), PPQ) + b''.join(b'MTrk' + struct.pack('>I', len(x)) + x for x in piste)


def _alte(m, a, b):
    """Ce mai e pe pistă în afară de note: (tact, status, date)"""
    t, out = -MASURA0, []
    for dt, c, p, q in pp.evenimente(m, a, b):
        t += dt
        if c < 0xf0 and c >> 4 not in (8, 9):
            out.append((t, c, m[p:q]))
    return out


def scrie_note(pdc, N, lung, pastreaza=False):
    """Pune notele N pe pistă. pastreaza: rămân și celelalte (expresie, bend) și variantele de acord nu se pierd dacă sunt."""
    m = pdc.da('Main.mid').date
    P = pp.piste(m)
    rest = _alte(m, *P[1]) if pastreaza and len(P) > 1 else []
    pdc.da('Main.mid').date = _mid([m[P[0][0]:P[0][1]], _pista_note(N, lung, rest)] + ([m[a:b] for a, b in P[2:]] if pastreaza else []))


def intinde(pdc, lung, repeta):
    """Aduce toată pista (toate variantele de acord) la lungimea nouă: o repetă sau pune liniște la coadă."""
    m = pdc.da('Main.mid').date
    P = pp.piste(m)
    out = [m[P[0][0]:P[0][1]]]
    for a, b in P[1:]:
        L = [(dt, c, m[p:q]) for dt, c, p, q in pp.evenimente(m, a, b)]
        l0 = sum(x[0] for x in L) - MASURA0
        N, R = note_din(L, -MASURA0), _alte(m, a, b)
        if repeta and 0 < l0 < lung:
            K = range(0, lung, l0)
            N = [[t + k, n, v, min(d, l0 - t)] for k in K for t, n, v, d in N if (0 <= t or not k) and t < l0]
            R = [(t + k, c, d) for k in K for t, c, d in R if (0 <= t or not k) and t < l0]
        out.append(_pista_note(N, lung, R))
    pdc.da('Main.mid').date = _mid(out)


def _pune_xml(pdc, toba, rad=0, minor=False):
    """O singură variantă de acord, scrisă în acordul dat."""
    x = pdc.da('ClipDescription.xml')
    t = _text(x)
    nl = '\r\n' if '\r\n' in t else '\n'
    if toba != e_toba(pdc) or 'Pattern type="Guitar"' in t:
        if toba:
            B = ['<Pattern type="Drum"/>', '<DrumMap table="0" kick="0" snare="0"/>']
        else:
            bas = pdc.nume == b'Bass.pdc'
            B = ['<Pattern type="%s"/>' % ('Bass' if bas else 'Accompaniment'), '<NoiseOffset value="0"/>', '<ReTrigger mode="2"/>', '<KeyRange enabled="true"/>',
                 '<KeyLow value="21"/>', '<KeyHigh value="108"/>', '<WrapAroundDegree value="8"/>', '<NTT value="1"/>', '<NTR value="0"/>'] + ([] if bas else ['<Tension enabled="true"/>'])
        i, j = t.index('<Pattern type'), t.index('<ORIGINAL_CHORD')
        t = t[:i] + ''.join(x + nl + '    ' for x in B) + t[j:]
    t = re.sub(r'(<\w+ cv=")\d"', r'\g<1>1"', t)
    a = '<ORIGINAL_CHORD>%s      <CV1 root="%s" chord="%s"/>%s    </ORIGINAL_CHORD>' % (nl, RAD_XML[rad], 'Min' if minor else 'Maj', nl)
    t = re.sub(r'<ORIGINAL_CHORD\s*/>|<ORIGINAL_CHORD>.*?</ORIGINAL_CHORD>', lambda m: a, t, flags=re.S)
    x.date = t.encode('utf8')


def pune_sunet(pdc, cc0, cc32, prog):
    n = pdc.da('Main.mid')
    m = bytearray(n.date)
    gasit = 0
    for _, c, p, q in pp.evenimente(n.date, *pp.piste(n.date)[0]):
        if c >> 4 == 11 and m[p] in (0, 32):
            m[p + 1] = cc0 if m[p] == 0 else cc32
            gasit |= 1 if m[p] == 0 else 2
        elif c >> 4 == 12:
            m[p] = prog
            gasit |= 4
    if gasit != 7:
        raise ValueError('Nu înțeleg reglajele acestei piste.')
    n.date = bytes(m)


# ----------------------------------------------------------------------------- fișierul MIDI

def citeste_midi(d):
    """(tempo sau None, [(eticheta, canalul, [[tact, nota, viteza, durata]])]) la 384 de tacturi pe pătrime"""
    if d[:4] == b'RIFF' and b'MThd' in d[:64]:
        d = d[d.index(b'MThd'):]
    if d[:4] != b'MThd':
        raise ValueError('Acesta nu e un fișier MIDI.')
    div = struct.unpack('>H', d[12:14])[0]
    if div & 0x8000 or not div:
        raise ValueError('Fișierul MIDI e făcut pe secunde, nu pe măsuri. Exportă-l din nou ca MIDI obișnuit.')
    tempo, out = None, []
    try:
        for k, (a, b) in enumerate(pp.piste(d)):
            L = [(dt, c, d[p:q]) for dt, c, p, q in pp.evenimente(d, a, b)]
            nume = next((p5.text(bytes(x[2][1:])[pp._vlq(x[2], 1)[1] - 1:]).strip('\0 ') for x in L if x[1] == 0xff and x[2][0] == 3), '')
            for _, c, x in L:
                if c == 0xff and x[0] == 0x51 and tempo is None:
                    tempo = round(6e7 / int.from_bytes(x[-3:], 'big'))
            for can in sorted({c & 15 for _, c, _ in L if c >> 4 == 9}):
                r, M = 0, []
                for dt, c, x in L:          # păstrez timpul celor sărite
                    r += dt
                    if c >> 4 in (8, 9) and c & 15 == can:
                        M.append((r, c, x))
                        r = 0
                N = [[round(t * PPQ / div), n, v, max(1, round(l * PPQ / div))] for t, n, v, l in note_din(M)]
                if N:
                    out.append(('%s, canalul %d, %d note' % (nume or 'Pista %d' % (k + 1), can + 1, len(N)), can, N))
    except IndexError:
        raise ValueError('Fișierul MIDI e stricat.')
    if not out:
        raise ValueError('Fișierul MIDI nu are nicio notă.')
    return tempo, out


# ----------------------------------------------------------------------------- operații pe ritm

def _masuri(lung, m):
    return max(1, -(-lung // m))


def _fa_pista(R, rol, pista):
    """Pista elementului; dacă lipsește, o face după alta din același ritm (de preferat tot ea, din alt element)."""
    n = R.cere(rol)
    p = n.da(pista + '.pdc')
    if p:
        return p
    model = next((R.pdc(r, pista) for r in ELEMENTE if R.pdc(r, pista)), None) or next((R.pdc(rol, x) for x in PISTE[::-1] if R.pdc(rol, x)), None)
    if not model:
        raise ValueError('Elementul nu are nicio pistă.')
    p = pp.arbore(model.octeti())[0]
    p.nume = (pista + '.pdc').encode()
    _bucla(p, rol)
    scrie_note(p, [], R.lung(rol) or R.masura(rol))
    i = PISTE.index(pista)
    k = next((j for j, x in enumerate(n.copii) if x.fel != b'Branch' or x.nume[:-4].decode('latin1') not in PISTE[:i]), len(n.copii))
    n.copii.insert(k, p)
    sc = n.da('SceneDescription.xml')
    t = _text(sc)
    if 'name="%s.pdc"' % pista not in t:
        nl = '\r\n' if '\r\n' in t else '\n'
        L = re.findall(r'[ \t]*<RESOURCE [^>]*/>\r?\n', t)
        nou = '  <RESOURCE name="%s.pdc" type="PadClip" track="%d"/>%s' % (pista, i + 1, nl)
        jos = [x for x in L if int(re.search(r'track="(\d+)"', x).group(1)) < i + 1]
        q = t.index(jos[-1]) + len(jos[-1]) if jos else t.index('<PARAMS>') - 2 if not L else t.index(L[0])
        sc.date = (t[:q] + nou + t[q:]).encode('utf8')
    return p


def _bucla(p, rol):
    x = p.da('ClipDescription.xml')
    v = '-1' if rol < 4 else '0'
    x.date = re.sub(r'<Loop number="[^"]*" length="[^"]*"/>', '<Loop number="%s" length="%s"/>' % (v, v), _text(x)).encode('utf8')


def _egaleaza(R, rol, pista, N, lung_n):
    """Potrivește lungimile: întoarce (notele, lungimea). Ce e mai scurt se repetă la variațiuni; la intro, fill și ending rămâne liniște."""
    m, rep = R.masura(rol), rol < 4
    alte = [x for x in PISTE if x != pista and R.pdc(rol, x)]
    l0 = max([lungimea(R.pdc(rol, x)) for x in alte if note(R.pdc(rol, x))] or [0])
    ln = _masuri(lung_n, m) * m
    if l0:
        lung = max(l0, ln)
        if rep and lung % ln:                           # 3 măsuri peste 4: până se potrivesc
            lung = next((x for x in range(lung, MAX_MASURI * m + 1, m) if x % ln == 0 and x % l0 == 0), lung)
        if rep and lung % l0:
            lung = next((x for x in range(lung, MAX_MASURI * m + 1, m) if x % ln == 0 and x % l0 == 0), lung)
    else:
        lung = ln
    if lung > MAX_MASURI * m:
        raise ValueError('Un element poate avea cel mult %d măsuri.' % MAX_MASURI)
    if rep and ln < lung:
        N = [[t + k, n, v, d] for k in range(0, lung, ln) for t, n, v, d in N]
    for x in alte:
        p = R.pdc(rol, x)
        if lungimea(p) != lung and (l0 != lung or lungimea(p) > lung or not note(p)):
            intinde(p, lung, rep)
    return N, lung


def pune_note(R, rol, pista, N, lung=None, toba=None, rad=0, minor=False, sunet=None):
    """Înlocuiește notele pistei. toba: True = notele nu se mută după acord. Întoarce numărul de măsuri al elementului."""
    if not N and lung is None:
        raise ValueError('Nu e nicio notă.')
    p = _fa_pista(R, rol, pista)
    N, l = _egaleaza(R, rol, pista, N, lung or max(t + 1 for t, *_ in N))
    scrie_note(p, N, l)
    if sunet:
        pune_sunet(p, *sunet)
    if toba is None:
        toba = e_toba(p)
    _pune_xml(p, toba, rad, minor)
    _bucla(p, rol)
    return l // R.masura(rol)


def bate(R, rol, pista, nota, pasi, pas):
    """Pune bătăile unei singure tobe: pasi = {numărul pasului: viteza}. Restul pistei rămâne. pas = tacturi."""
    p = _fa_pista(R, rol, pista)
    if len(pp.piste(p.da('Main.mid').date)) > 2:
        raise ValueError('Pista are mai multe variante de acord, deci nu e una obișnuită de tobe.')
    lung = lungimea(p) or R.lung(rol) or R.masura(rol)
    N = [n for n in note(p) if n[1] != nota or n[0] < 0] + [[k * pas, nota, v, pas // 2] for k, v in pasi.items()]
    scrie_note(p, N, lung, True)


def pasii(R, rol, pista, nota, pas):
    """({pasul: viteza}, câte bătăi nu cad pe pași, câți pași are elementul)"""
    p = R.pdc(rol, pista)
    lung = (lungimea(p) if p else 0) or R.lung(rol) or R.masura(rol)
    out, afara = {}, 0
    for t, n, v, _ in note(p) if p else []:
        if n == nota:
            k = round(t / pas)
            if abs(t - k * pas) > pas // 4:
                afara += 1
            if 0 <= k * pas < lung:
                out[k] = max(out.get(k, 0), v)
    return out, afara, -(-lung // pas)


def pune_element(R, rol, nod):
    """Pune o copie a unui element (din orice ritm) pe rolul dat; dacă rolul exista, îl înlocuiește."""
    nume, sc = ELEMENTE[rol][1] + '.scn', ELEMENTE[rol][2]
    n = pp.arbore(nod.octeti())[0]
    vechi = R.nod(rol)
    ses = R.main.da('SessionDescription.xml')
    if vechi:
        n.nume = vechi.nume
        R.main.copii[R.main.copii.index(vechi)] = n
    else:
        t = _text(ses)
        if re.search(r'scenenum="%d"' % sc, t) or R.main.da(nume):
            raise ValueError('Nu pot adăuga %s în ritmul acesta.' % ELEMENTE[rol][0])
        n.nume = nume.encode()
        nl = '\r\n' if '\r\n' in t else '\n'
        L = [m for m in re.finditer(r'[ \t]*<RESOURCE scenenum="(\d+)"[^>]*/>\r?\n', t)]
        q = next((m.start() for m in L if int(m.group(1)) > sc), L[-1].end())
        ses.date = (t[:q] + '  <RESOURCE scenenum="%d" role="%d" name="%s"/>%s' % (sc, rol, nume, nl) + t[q:]).encode('utf8')
        k = next((j for j, x in enumerate(R.main.copii) if x is ses), len(R.main.copii))
        for j, x in enumerate(R.main.copii):            # ordinea din fișier e cea a numerelor
            y = next((e for e in ELEMENTE.values() if e[1] + '.scn' == x.nume.decode('latin1')), None)
            if y and y[2] > sc:
                k = j
                break
        R.main.copii.insert(k, n)
        R.r.roluri[rol] = nume
    for x in n.copii:
        if x.nume.endswith(b'.pdc'):
            _bucla(x, rol)


# ----------------------------------------------------------------------------- WAV -> sample, tobă, trusă

def citeste_wav(d):
    """(rata, [canal int16, …]) din WAV de 8, 16, 24, 32 de biți sau float"""
    if d[:4] != b'RIFF' or d[8:12] != b'WAVE':
        raise ValueError('Acesta nu e un fișier WAV.')
    p, f, dat = 12, None, None
    while p + 8 <= len(d):
        t, n = d[p:p + 4], struct.unpack('<I', d[p + 4:p + 8])[0]
        if t == b'fmt ':
            f = struct.unpack('<HHIIHH', d[p + 8:p + 24])
            if f[0] == 0xfffe:
                f = (struct.unpack('<H', d[p + 32:p + 34])[0],) + f[1:]
        elif t == b'data':
            dat = d[p + 8:min(len(d), p + 8 + n)]
            break
        p += 8 + n + (n & 1)
    if not f or not dat:
        raise ValueError('Fișierul WAV e gol sau stricat.')
    fel, can, rata, _, _, biti = f
    b = biti // 8
    if (fel, biti) not in ((1, 8), (1, 16), (1, 24), (1, 32), (3, 32), (3, 64)) or not can:
        raise ValueError('Nu cunosc felul acesta de WAV. Salvează-l de 16 sau 24 de biți.')
    dat = dat[:len(dat) // (b * can) * b * can]
    if fel == 3:
        y = np.frombuffer(dat, '<f%d' % b).astype('float64') * 32767
    elif biti == 8:
        y = (np.frombuffer(dat, 'uint8').astype('float64') - 128) * 256
    elif biti == 16:
        y = np.frombuffer(dat, '<i2').astype('float64')
    elif biti == 24:
        x = np.frombuffer(dat, 'uint8').reshape(-1, 3).astype('int32')
        y = ((x[:, 0] | x[:, 1] << 8 | x[:, 2] << 16) ^ 0x800000) - 0x800000
        y = y / 256.0
    else:
        y = np.frombuffer(dat, '<i4') / 65536.0
    y = np.clip(np.nan_to_num(np.round(y)), -32768, 32767).reshape(-1, can)
    return rata, [y[:, k].astype('int16') for k in range(min(can, 2))]


def _intinde_rata(y, rata):
    """Orga are sample-uri de cel mult 48000 pe secundă."""
    if 8000 <= rata <= 48000:
        return rata, y
    nou = 48000 if rata > 48000 else 32000
    if rata % nou == 0:                                 # 96000: medie pe câte două, ca să nu apară fluierături
        k = rata // nou
        y = y[:len(y) // k * k].reshape(-1, k).mean(axis=1)
        return nou, y.astype('int16')
    t = np.arange(int(len(y) * nou / rata)) * rata / nou
    return nou, np.interp(t, np.arange(len(y)), y).astype('int16')


def _antet(tip, banca, slot, nume, semn):
    x = nume.encode('utf8')[:27]
    while True:                                         # să nu tai o literă la jumătate
        try:
            x.decode('utf8')
            break
        except UnicodeDecodeError:
            x = x[:-1]
    import datetime
    a = datetime.datetime.now()
    data = bytes((a.year // 100, a.year % 100, a.month, a.day, a.hour, a.minute, a.second))
    C = [(2, x.ljust(28, b'\0')), (0, bytes((tip, banca, slot))), (1, b'\2\0' if semn else b'\2\7')]
    if semn:
        C.append((4, semn))
    C += [(5, data), (6, b'Z105A STD v1.1.0')]
    return struct.pack('>H', len(C)) + b''.join(struct.pack('>HH', k, len(v)) + v for k, v in C)


def adauga_wav(ed, nume, wav):
    """Pregătește sample-ul, toba și o trusă în care toate clapele cântă WAV-ul.
    Întoarce ({fișier: Fisier}, (CC0, CC32, program), secunde, MB în plus)."""
    rata, Y = citeste_wav(wav)
    X = [_intinde_rata(y, rata) for y in Y]
    rata, Y = X[0][0], [y for _, y in X]
    if len(Y[0]) < 16:
        raise ValueError('Fișierul WAV e gol.')
    if len(Y) == 2 and np.array_equal(Y[0], Y[1]):
        Y = Y[:1]
    if sum(len(y) * 2 for y in Y) > 60 << 20:
        raise ValueError('Fișierul WAV e prea lung.')
    S = ed.sunete()
    FK = ed.fis('MULTISMP/RAM.KMP')
    if not FK or not FK.intrari:
        raise ValueError('Setul nu are niciun sunet propriu, nu am după ce să fac unul nou. Adu întâi un sunet din alt set.')
    K = ps.Kmp()
    K.cap, K.S, K.D, K.Z, K.M = S.k.cap, list(S.k.S), list(S.k.D), list(S.k.Z), list(S.k.M)
    ocupate = {f for f, _ in S.pcm} | {int(re.search(r'(\d+)\.', x).group(1)) - 1 for x in ed.fisiere('PCM', '.PCM') if re.search(r'(\d+)\.', x)}
    g = next((g for g in range(255) if g not in ocupate), None)
    if g is None:
        raise ValueError('Setul are deja numărul maxim de fișiere cu sample-uri.')
    scurt = nume.encode('ascii', 'replace')[:15].ljust(16, b'\0')
    I, intr, ids = [], [], set(S.sid)
    for k, y in enumerate(Y):
        date = y.astype('>i2').tobytes()
        sid = hashlib.sha1(b'ssm%d' % k + struct.pack('>I', rata) + date).digest()[:8]
        while sid in ids:
            sid = hashlib.sha1(sid + b'x').digest()[:8]
        ids.add(sid)
        n = len(y)
        c = struct.pack('>II', 8, 0x42) + sid + b'\1\x10' + struct.pack('>II', rata, n) + bytes(36) + struct.pack('>III', n - 1, 0, n - 1) + struct.pack('>II', 0x01000008, 2 * n) + date
        intr.append(p5.Intrare(_antet(6, g, k, nume, sid), 0x12020010, c))
        I.append(len(K.S))
        K.S.append(bytes.fromhex('ff4500000230') + b'\xff' * 52 + bytes(17) + scurt + sid + bytes((g, k)) + struct.pack('>I', rata) + b'\x3c')
    model = next((ed.fis(x) for x in ed.fisiere('PCM', '.PCM')), None) or FK
    P = p5.fisier_nou(model, intr)
    P.tip_dir = p5.DIR_NOU
    did = hashlib.sha1(b'toba' + b''.join(K.S[i][91:99] for i in I)).digest()[:8]
    while did in S.did:
        did = hashlib.sha1(did + b'x').digest()[:8]
    L0 = struct.pack('>II', I[0], I[1] if len(I) > 1 else ps.NIMIC) + b'\xff' * 8 + bytes.fromhex('7fff7fff')
    gol = b'\xff' * 16 + bytes.fromhex('80008000')
    K.D.append(scurt.ljust(24, b'\0') + L0 + gol * 3 + bytes.fromhex('01ff00000000') + did)
    nr = len(K.D) - 1
    kit = bytearray(_KIT)
    for c in range(128):
        kit += struct.pack('>H', c) + _INTR_KIT
    kit += b'\0' * 2
    kit += (b'\1\0' + struct.pack('>HH', nr, 0x8000) + _REC + did) * 128
    # locul trusei
    for b in ('USERDK03', 'USERDK02', 'USERDK01'):
        F = ed.fis('SOUND/%s.PCG' % b)
        oc = {e.loc[2] for e in F.intrari} if F else set()
        l = next((q for q in range(127, -1, -1) if q not in oc), None)
        if l is not None and (not F or F.nou and F.sigur):
            break
    else:
        raise ValueError('Nu mai e loc pentru truse de tobe în set.')
    e = p5.Intrare(_antet(4, ps.BANCI[b][0], l, nume, None), 0x10070018, b'')
    e.pune_date(bytes(kit))
    model = F or next((ed.fis(x) for x in ed.fisiere('SOUND', '.PCG')), None) or FK
    G = p5.fisier_nou(model, (list(F.intrari) if F else []) + [e])
    x = FK.intrari[0].copie()
    x.tb, x.bucata = x.tb & ~0x20, K.octeti()
    noi = {ed.rel('PCM/RAM%02d.PCM' % (g + 1)): P, ed.rel('SOUND/%s.PCG' % b): G, ed.rel('MULTISMP/RAM.KMP'): p5.fisier_nou(FK, [x] + list(FK.intrari[1:]))}
    for F in noi.values():
        if not p5.Fisier(octeti=F.octeti()).sigur:
            raise ValueError('Nu am putut scrie sunetul. Nu am schimbat nimic.')
    return noi, (ps.BANCI[b][1], ps.BANCI[b][2], l), len(Y[0]) / rata, sum(len(e.bucata) for e in intr)
