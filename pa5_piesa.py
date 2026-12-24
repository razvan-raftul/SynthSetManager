"""Pa5X: fișierele .stg/.pdc/.ksc ca arbore și o piesă nouă de SongBook făcută dintr-un ritm.

Aflat pe 24 decembrie 2026, comparând 560 de piese cu ritmurile lor:
  .stg = Root > Main.ssn > (SongStyle1.scn, PadSet1.scn, KbdSet1-4.scn, SessionDescription.xml), StageDescription.xml
  piesa (tip 0x1a) = același arbore fără SongStyle1, plus Main.sbf (MasterFx.mid, Trk01-08.mid = Bass, Drum, Perc, Acc1-5).
  TrkNN = prima pistă MIDI din <instrument>.pdc al ritmului, fără CC0, CC32, Program Change (deci sună sunetele ritmului) și fără CC11
  (expresia, care diferă la fiecare variațiune). Volumele, panul și efectele sunt aceleași la toate variațiunile unui ritm.
  MasterFx = primul grup de mesaje SysEx din MFX.mid al ritmului.
  fișa (tip 0x0b): 03, genul și artistul (UTF-16), tempoul u16, 00, măsura u16 (ca în StageDescription), data, calea ritmului (UTF-16),
  00 00 01, numărul piesei u32, 3 octeți, elementul de pornire, variațiunea, 01 01 00 00.
  Elementele: 0-3 variațiuni, 4 5 11 intro, 6 7 13 14 fill, 10 break, 8 9 12 ending (la fel ca „role” din SessionDescription).
"""
import datetime, re, struct
import pa5_lib as p5

ELEMENTE = [(0, 'Variațiunea 1'), (1, 'Variațiunea 2'), (2, 'Variațiunea 3'), (3, 'Variațiunea 4'), (4, 'Intro 1'), (5, 'Intro 2'), (11, 'Intro 3 sau Count In')]
INSTRUMENTE = ('Bass', 'Drum', 'Perc', 'Acc1', 'Acc2', 'Acc3', 'Acc4', 'Acc5')


# ----------------------------------------------------------------------------- arborele

class Nod:
    """fel: Root, Branch sau Leaf; la Leaf `date` sunt octeți, la celelalte `copii`."""
    __slots__ = ('fel', 'nume', 'copii', 'date')

    def __init__(s, fel, nume, copii=None, date=None):
        s.fel, s.nume, s.copii, s.date = fel, nume, copii, date

    def octeti(s):
        c = s.date if s.copii is None else b''.join(x.octeti() for x in s.copii)
        return s.fel + b'\0' + s.nume + b'\0' + struct.pack('>I', len(c)) + c

    def da(s, *cale):
        x = s
        for q in cale:
            x = next((y for y in x.copii or [] if y.nume == q.encode()), None) if x else None
        return x

    def frunze(s):
        if s.copii is None:
            yield s
        else:
            for x in s.copii:
                yield from x.frunze()


def arbore(d, p=0, end=None):
    end = len(d) if end is None else end
    out = []
    while p + 8 <= end:
        z = d.index(b'\0', p)
        fel = d[p:z]
        if fel not in (b'Root', b'Branch', b'Leaf'):
            raise ValueError('Nu înțeleg un fișier din set.')
        y = d.index(b'\0', z + 1)
        s, e = y + 5, y + 5 + struct.unpack('>I', d[y + 1:y + 5])[0]
        if e > end:
            raise ValueError('Un fișier din set e tăiat.')
        out.append(Nod(fel, d[z + 1:y], None, d[s:e]) if fel == b'Leaf' else Nod(fel, d[z + 1:y], arbore(d, s, e)))
        p = e
    return out


# ----------------------------------------------------------------------------- MIDI

def _vlq(b, p):
    v = 0
    while True:
        c = b[p]
        p += 1
        v = v << 7 | c & 127
        if c < 128:
            return v, p


def _scrie_vlq(v):
    o = bytes((v & 127,))
    while v > 127:
        v >>= 7
        o = bytes((v & 127 | 128,)) + o
    return o


def piste(m):
    """[(început, sfârșit)] ale pistelor dintr-un .mid"""
    p, out = 8 + struct.unpack('>I', m[4:8])[0], []
    while p + 8 <= len(m):
        n = struct.unpack('>I', m[p + 4:p + 8])[0]
        out.append((p + 8, p + 8 + n))
        p += 8 + n
    return out


def evenimente(m, p, end):
    """(delta, status, poziția datelor, sfârșitul lor); la FF, datele încep cu tipul"""
    st = 0
    while p < end:
        dt, p = _vlq(m, p)
        c = m[p]
        if c == 0xff:
            n, q = _vlq(m, p + 2)
            yield dt, c, p + 1, q + n
            p = q + n
        elif c in (0xf0, 0xf7):
            n, q = _vlq(m, p + 1)
            yield dt, c, p + 1, q + n
            p = q + n
        else:
            if c & 128:
                st = c
                p += 1
            n = 1 if st >> 4 in (0xc, 0xd) else 2
            yield dt, st, p, p + n
            p += n


def pista_noua(L):
    """[(delta, status, date)] -> .mid cu o singură pistă"""
    o, st = b'', None
    for dt, c, d in L:
        o += _scrie_vlq(dt)
        if c >= 0xf0:
            o += bytes((c,)) + d
            st = None
        else:
            o += (b'' if c == st else bytes((c,))) + d
            st = c
    return b'MThd' + struct.pack('>IHHH', 6, 0, 1, 384) + b'MTrk' + struct.pack('>I', len(o)) + o


def _filtreaza(m, pastreaza):
    a, b = piste(m)[0]
    L, rest = [], 0
    for dt, c, p, q in evenimente(m, a, b):
        if pastreaza(c, m[p:q]):
            L.append((dt + rest, c, m[p:q]))
            rest = 0
        else:
            rest += dt
    return L


# ----------------------------------------------------------------------------- ritmul

def _val(x, cheie):
    m = re.search(r'%s="(\d+)"' % cheie, x)
    return int(m.group(1)) if m else None


class Ritm:
    def __init__(s, d):
        s.r = arbore(d)[0]
        s.ssn = s.r.da('Main.ssn')
        s.stil = next(x for x in s.r.da('Main.ssn', 'SongStyle1.scn').copii if x.fel == b'Branch')
        s.scena = s.r.da('StageDescription.xml').date.decode('utf8')
        s.tempo = round(6e7 / _val(s.scena, 'Tempo value'))
        s.masura = _val(s.scena, 'Signature value')
        c = s.stil.da('ClipDescription.xml').date.decode('utf8')
        s.roluri = {int(a): b for a, b in re.findall(r'role="(\d+)" name="([^"]+)"', s.stil.da('Main.ssn', 'SessionDescription.xml').date.decode('utf8'))}
        s.porneste, s.variatiune = _val(c, 'Initial styleelement') or 0, _val(c, 'variation') or 0
        if s.porneste not in dict(ELEMENTE) or s.porneste not in s.roluri:
            s.porneste = next((x for x, _ in ELEMENTE if x in s.roluri), 0)
        s.variatiune = min(s.variatiune, 3)

    def _pdc(s, instr):
        """Primul element, de la variațiuni încolo, care are instrumentul."""
        E = s.stil.da('Main.ssn').copii
        for x in sorted((x for x in E if x.fel == b'Branch'), key=lambda x: (not x.nume.startswith(b'Var'), x.nume)):
            m = x.da(instr + '.pdc', 'Main.mid')
            if m:
                return m.date
        return None

    def mixer(s):
        mfx = s.stil.da('MFX.mid').date
        vazut = set()

        def tine(c, d):
            if c == 0xff:
                return True
            if c != 0xf0:
                return False
            q = _vlq(d, 0)[1]
            k = (bytes(d[q + 4:q + 6]), d[q + 7:q + 8])
            if k in vazut:
                return False
            vazut.add(k)
            return True
        out = [Nod(b'Leaf', b'MasterFx.mid', None, pista_noua(_filtreaza(mfx, tine)))]
        for k, instr in enumerate(INSTRUMENTE):
            m = s._pdc(instr)
            if m:
                L = _filtreaza(m, lambda c, d: not (c >> 4 == 0xc or c >> 4 == 0xb and d[0] in (0, 32, 11)))
                out.append(Nod(b'Leaf', b'Trk%02d.mid' % (k + 1), None, pista_noua(L)))
        return Nod(b'Branch', b'Main.sbf', out)

    def piesa(s, scena_model, tempo):
        """Arborele piesei. scena_model: StageDescription.xml al unei piese din același set (antetul diferă după versiune)."""
        cp = [x for x in s.ssn.copii if x.nume.startswith((b'PadSet', b'KbdSet'))]
        L = [l for l in s.ssn.da('SessionDescription.xml').date.decode('utf8').splitlines(True)]
        nume = {x.nume.decode() for x in cp}
        t = ''.join(l for l in L if '<RESOURCE' not in l or re.search('name="([^"]+)"', l).group(1) in nume)
        t = re.sub(r'<NextClips>.*?</NextClips>', '<NextClips/>', t, flags=re.S)
        t = re.sub(r'<NextScenes>.*?</NextScenes>', '<NextScenes/>', t, flags=re.S)
        ssn = Nod(b'Branch', b'Main.ssn', cp + [Nod(b'Leaf', b'SessionDescription.xml', None, t.encode('utf8'))])
        par = s.scena[s.scena.index('<PARAMS>'):]
        par = re.sub(r'Tempo value="\d+"', 'Tempo value="%d"' % round(6e7 / tempo), par)
        st = scena_model[:scena_model.index('<PARAMS>')] + par
        return Nod(b'Root', s.r.nume, [ssn, Nod(b'Leaf', b'StageDescription.xml', None, st.encode('utf8')), s.mixer()])


# ----------------------------------------------------------------------------- STS-urile (Keyboard Set 1-4), la ritm și la piesă

def _scena_sts(r, n):
    """Scena STS-ului n (0-3): SessionDescription îi spune numele; de obicei KbdSet1.scn-KbdSet4.scn"""
    t = r.da('Main.ssn', 'SessionDescription.xml').date.decode('utf8')
    m = re.search(r'scenenum="%d" name="([^"]+)"' % (25 + n), t)
    return r.da('Main.ssn', _din_xml(m.group(1))) if m else None


def _din_xml(t):
    return t.replace('&lt;', '<').replace('&gt;', '>').replace('&quot;', '"').replace('&apos;', "'").replace('&amp;', '&')


def _in_xml(t):
    return t.replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;').replace('"', '&quot;')


def sts(r):
    out = []
    for n in range(4):
        x = _scena_sts(r, n)
        k = next((y for y in x.copii if y.fel == b'Branch'), None) if x else None
        out.append((p5.nume_cale(k.nume.decode('utf8', 'replace')) or 'fără nume') if k else 'gol')
    return out


def nod_sts(r, n):
    x = _scena_sts(r, n)
    k = next((y for y in x.copii if y.fel == b'Branch'), None) if x else None
    if not k:
        raise ValueError('STS-ul e gol.')
    return k


def nod_ksc(d, nume):
    """Un fișier .ksc (performance) -> nodul care stă în STS. Conținutul e același, doar rădăcina se cheamă altfel."""
    return Nod(b'Branch', nume.encode('utf8'), arbore(d)[0].copii)


def pune_sts(r, n, k):
    x = _scena_sts(r, n)
    if not x:
        raise ValueError('Ritmul nu are STS-ul %d.' % (n + 1))
    s = x.da('SceneDescription.xml')
    t = s.date.decode('utf8')
    nume = 'name="%s" type="KeyboardSetClip"' % _in_xml(k.nume.decode('utf8'))
    t2 = re.sub(r'name="[^"]*" type="KeyboardSetClip"', lambda m: nume, t)
    if 'type="KeyboardSetClip"' not in t:
        raise ValueError('Nu înțeleg STS-ul acestui ritm.')
    s.date = t2.encode('utf8')
    x.copii = [k] + [y for y in x.copii if y.fel != b'Branch']


# ----------------------------------------------------------------------------- fișa piesei

def _u16z(t):
    return t.encode('utf-16-be') + b'\0\0'


def coada_fisei(d):
    """Cei 16 octeți de la capătul primei înregistrări."""
    return p5.inregistrari(d)[0][-16:]


def numar(d):
    return struct.unpack('>I', coada_fisei(d)[3:7])[0]


def fisa(model, gen, tempo, masura, cale, element, variatiune, nr):
    """Fișa unei piese noi, după o piesă din același set."""
    R = p5.inregistrari(model)
    q = coada_fisei(model)
    a = datetime.datetime.now()
    data = bytes((a.day, a.month, a.year // 100, a.year % 100, a.hour, a.minute, a.second))
    b = b'\3' + _u16z(gen) + _u16z('') + struct.pack('>HBH', tempo, 0, masura)
    b += b'\0' + data + _u16z(cale)
    b += q[:3] + struct.pack('>I', nr) + q[7:10] + bytes((element, variatiune)) + q[12:]
    return struct.pack('>I', struct.unpack('>I', R[0][:4])[0]) + struct.pack('>I', len(b)) + b + b''.join(R[1:])
