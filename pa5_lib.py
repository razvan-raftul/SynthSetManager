"""Formatul seturilor Korg Pa5X (.KST): containerul fișierelor, Set List-uri, Matrix, performance-uri preferate, SongBook.

Aflat pe 24 decembrie 2026 din trei seturi ale lui Răzvan:
  containerul e cel de la Pa3X (pa_lib), dar directorul nou (05010018, la SETUP.GBL 05010118) are la fiecare intrare
  [u16 lungime][antet][u32 sumă]; suma e CRC-32 cu polinomul 0xEDB88320, bitul mare întâi, start 0, peste lungime + antet.
  Datele NU intră în sumă. Verificat pe 1566 de intrări.
  Antetul: u16 numărul de câmpuri, apoi [u16 cod][u16 lungime][valoare]; 2 = numele (28 octeți), 0 = tip, bancă, slot.
  Bucata de date: bitul 0x20 al tipului spune că e comprimată (OC31): 0x10/0x30, la sunete și multisample-uri 0x18/0x38.
"""
import re, struct
import pa_lib as pl

DIR_VECHI, DIR_NOU, DIR_GBL = 0x05000018, 0x05010018, 0x05010118

_T = []
for _i in range(256):
    _c = _i << 24
    for _ in range(8):
        _c = ((_c << 1) ^ 0xEDB88320 if _c & 0x80000000 else _c << 1) & 0xffffffff
    _T.append(_c)


def suma(d):
    c = 0
    for x in d:
        c = ((c << 8) & 0xffffffff) ^ _T[(c >> 24) ^ x]
    return c


class Intrare:
    """antet = octeții din director, fără lungime și sumă (formatul nou) sau cei 24 de octeți (formatul vechi)."""

    def __init__(s, antet, tip_bucata, bucata, nou=True):
        s.antet, s.tb, s.bucata, s.nou = antet, tip_bucata, bucata, nou

    def _camp(s, cod):
        n, q = struct.unpack('>H', s.antet[:2])[0], 2
        for _ in range(n):
            c, L = struct.unpack('>HH', s.antet[q:q + 4])
            if c == cod:
                return q + 4, L
            q += 4 + L
        return None, 0

    @property
    def nume(s):
        if s.nou:
            q, L = s._camp(2)
            b = s.antet[q:q + L] if q else b''
        else:
            b = s.antet[:16]
        return text(b.split(b'\0')[0])

    @property
    def loc(s):
        """(tip, bancă, slot)"""
        if s.nou:
            q, _ = s._camp(0)
            return tuple(s.antet[q:q + 3])
        return tuple(s.antet[18:21])

    def copie(s, nume=None, slot=None, banca=None):
        a = bytearray(s.antet)
        if s.nou:
            q, L = s._camp(2)
            p, _ = s._camp(0)
        else:
            q, L, p = 0, 16, 18
        if nume is not None:
            a[q:q + L] = nume.encode('latin1', 'replace')[:L - 1].ljust(L, b'\0')
        if slot is not None:
            a[p + 2] = slot
        if banca is not None:
            a[p + 1] = banca
        return Intrare(bytes(a), s.tb, s.bucata, s.nou)

    def date(s):
        return pl.oc31_unpack(s.bucata) if s.bucata[:4] == b'OC31' else s.bucata

    def pune_date(s, d):
        d = bytes(d)
        if d == s.date():
            return
        z = pl.oc31_pack(d) if len(d) >= 64 else d
        if len(z) < len(d) and pl.oc31_unpack(z) == d:
            s.tb, s.bucata = s.tb | 0x20, z         # bitul 0x20 = comprimat; ceilalți rămân
        else:
            s.tb, s.bucata = s.tb & ~0x20, d


def fisier_nou(ca, intrari):
    """Un fișier cu antetul lui `ca` și alte intrări."""
    F = Fisier.__new__(Fisier)
    F.korf, F.tip_dir, F.sigur, F.intrari = ca.korf, ca.tip_dir, True, list(intrari)
    return F


def text(b):
    try:
        return b.decode('utf8')
    except UnicodeDecodeError:
        return b.decode('latin1')


class Fisier:
    def __init__(s, cale=None, octeti=None):
        b = octeti if octeti is not None else open(cale, 'rb').read()
        if len(b) < 8 or struct.unpack('>I', b[:4])[0] != pl.HDR_TYPE:
            raise ValueError('%s nu e un fișier Korg.' % (cale or 'Asta'))
        s.korf, s.tip_dir, s.intrari = b'', DIR_NOU, []
        A, B, p = [], [], 8
        while p + 8 <= len(b):
            t, n = struct.unpack('>II', b[p:p + 8])
            c = b[p + 8:p + 8 + n]
            p += 8 + n
            if t == pl.KORF_TYPE:
                s.korf = c
            elif t in (DIR_VECHI, DIR_NOU, DIR_GBL):
                s.tip_dir = t
                A = s.antete(t, c)
            elif t != pl.INDEX_TYPE:
                B.append((t, c))
        # la SETUP.GBL directorul poate avea o intrare fără date: atunci fișierul nu se modifică
        s.sigur = len(A) == len(B)
        for e, (e.tb, e.bucata) in zip(A, B):
            s.intrari.append(e)
        s.sigur = s.sigur and s.octeti() == b

    @staticmethod
    def antete(t, c):
        """Directorul -> intrări, încă fără date."""
        if t == DIR_VECHI:
            return [Intrare(c[i:i + 24], 0, b'', False) for i in range(0, len(c), 24)]
        q, A = 0, []
        while q < len(c):
            L = struct.unpack('>H', c[q:q + 2])[0]
            A.append(Intrare(c[q + 2:q + 2 + L - 4], 0, b'', True))
            q += 2 + L
        return A

    @property
    def nou(s):
        return s.tip_dir != DIR_VECHI

    def octeti(s):
        if s.nou:
            D = b''
            for e in s.intrari:
                x = struct.pack('>H', len(e.antet) + 4) + e.antet
                D += x + struct.pack('>I', suma(x))
        else:
            D = b''.join(e.antet for e in s.intrari)
        P = [struct.pack('>II', pl.KORF_TYPE, len(s.korf)) + s.korf, struct.pack('>II', s.tip_dir, len(D)) + D]
        P += [struct.pack('>II', e.tb, len(e.bucata)) + e.bucata for e in s.intrari]
        off, O = 8 + len(P[0]), []
        for x in P[1:]:
            O.append(off)
            off += len(x)
        i = b'KBEG' + b''.join(struct.pack('>I', o) for o in O) + b'KEND' + struct.pack('>I', len(O))
        P.append(struct.pack('>II', pl.INDEX_TYPE, len(i)) + i)
        c = b''.join(P)
        return struct.pack('>II', pl.HDR_TYPE, len(c)) + c


# ----------------------------------------------------------------------------- înregistrări [u32 tip][u32 lungime][date]

def inregistrari(d):
    p, out = 0, []
    while p < len(d):
        n = struct.unpack('>I', d[p + 4:p + 8])[0]
        out.append(d[p:p + 8 + n])
        p += 8 + n
    if b''.join(out) != d or any(len(r) < 8 or len(r) != 8 + struct.unpack('>I', r[4:8])[0] for r in out):
        raise ValueError('Nu înțeleg un fișier din set.')
    return out


def rec_piesa(nume, nou):
    """O piesă într-un Set List: e legată doar prin nume."""
    n = nume.encode('latin1', 'replace') + b'\0'
    if nou:
        n += nume.encode('utf-16-be') + b'\0\0'
    return struct.pack('>II', 0x108 if nou else 8, len(n)) + n


def nume_rec(r):
    b = r[8:]
    k = b.index(b'\0')
    if r[2] and len(b) > k + 3:
        return b[k + 1:].decode('utf-16-be', 'replace').rstrip('\0')
    return b[:k].decode('latin1')


def info_piesa(d):
    """(genul, tempoul, calea ritmului) din fișa unei piese din SongBook."""
    b = d[8:]
    try:
        def u16(p):
            q = p
            while b[q:q + 2] != b'\0\0':
                if q >= len(b):
                    raise ValueError
                q += 2
            return b[p:q].decode('utf-16-be', 'replace'), q + 2
        gen, p = u16(1)
        _, p = u16(p)                                   # artistul
        tempo = struct.unpack('>H', b[p:p + 2])[0]
        k = b.find('C:\\'.encode('utf-16-be'), p)
        cale = u16(k)[0] if k >= 0 else ''
        return gen, tempo if 20 <= tempo <= 400 else 0, cale
    except (ValueError, struct.error, IndexError):
        return '', 0, ''


# ----------------------------------------------------------------------------- Matrix și preferate

BUTOANE_MATRIX, PREFERATE = 16, 11


def citeste_matrix(d):
    p = d[11:].split(b'\0')
    if len(p) < BUTOANE_MATRIX:
        raise ValueError('Nu înțeleg padurile din Matrix.')
    return [x.decode('utf8') for x in p[:BUTOANE_MATRIX]]


def scrie_matrix(d, cai):
    c = d[8:11] + b''.join(x.encode('utf8') + b'\0' for x in cai)
    return d[:4] + struct.pack('>I', len(c)) + c


LOC_PREFERATE = (3, 0, 10)      # în SETUP.GBL


def citeste_preferate(d):
    R = inregistrari(d)
    out, b, p = [''] * PREFERATE, R[1][8:], 0
    while p < len(b):
        q = b.index(b'\0', p + 1)
        out[b[p]] = b[p + 1:q].decode('utf8')
        p = q + 1
    return out


def scrie_preferate(d, cai):
    R = inregistrari(d)
    ord_, p = [], 0                 # ordinea din fișier nu e cea a butoanelor; o păstrez
    while p < len(R[1]) - 8:
        ord_.append(R[1][8 + p])
        p = R[1].index(b'\0', 9 + p) - 7
    ord_ += [i for i in range(len(cai)) if i not in ord_]
    c = b''.join(bytes((i,)) + cai[i].encode('utf8') + b'\0' for i in ord_ if cai[i])
    return R[0] + R[1][:4] + struct.pack('>I', len(c)) + c + b''.join(R[2:])


# literele grecești și chirilice cu care unii scriu numele ritmurilor, ca să arate frumos; NVDA nu le citește ca pe litere latine
ASEMENEA = dict(zip('αβγδεηικλμνορστυχωıвгекмнорстухьи' 'яɢсαѕј', 'abydenlklmvopotuxwibrekmhopctyxbn' 'rgcasj'))
ASEMENEA.update({'ł': 'l', 'đ': 'd', 'ø': 'o', '’': "'", '”': '"', '„': '"', '–': '-'})


def nume_cale(c):
    """C:\\STARTUP\\ALL\\PAD\\USER\\Folder\\Nume.pdc -> Nume"""
    n = re.sub(r'\.(pdc|ksc|stg)$', '', c.split('\\')[-1], flags=re.I)
    n = re.sub(r'%([0-9A-Fa-f]{2})', lambda m: chr(int(m.group(1), 16)), n)
    return ''.join(ASEMENEA.get(x, x) for x in n)
