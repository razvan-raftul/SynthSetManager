"""Legătura cu programul mic instalat în Kronos (KronosScreenRemoteDaemon), prin cablul de rețea.
Portul 7373 trimite ecranul, 7374 primește atingerile și butoanele, 7372 e căutarea în rețea."""
import re, socket, struct, threading, time, zlib
import numpy as np

MODURI = {1: 'Set List', 2: 'Combination', 3: 'Program', 4: 'Sequencer', 5: 'Sampling', 6: 'Global', 7: 'Disk'}
BUTOANE = dict(COMBI=1, PROGRAM=2, SEQUENCER=3, SAMPLING=4, GLOBAL=5, DISK=6, SETLIST=7, EXIT=8, HELP=9, COMPARE=10, MINUS=21, PUNCT=22,
               ENTER=23, INC=51, DEC=52, START=43, REC=42, LOCATE=41, TAP=44, RESET=75)
BUTOANE.update({str(n): 11 + n for n in range(10)})
BUTOANE.update(PAUSE=38, REW=39, FF=40, SREC=45, SSTART=46, KMODUL=47, KARMA=48, LATCH=49, DRUM=50, TIMBRE=53, AUDIO=54, EXT=55, RTKNOBS=56,
               TONE=57, MIXKNOBS=74, SOLO=76, SW1=77, SW2=78)
BUTOANE.update({'PLAY%d' % (n + 1): 58 + n for n in range(8)})
BUTOANE.update({'SELECT%d' % (n + 1): 66 + n for n in range(8)})
BUTOANE.update({'I' + x: 24 + n for n, x in enumerate('ABCDEFG')})
BUTOANE.update({'U' + x: 31 + n for n, x in enumerate('ABCDEFG')})
DUBLE = {'U' + x + x: ('I' + x, 'U' + x) for x in 'ABCDEFG'}           # U-AA…U-GG: ții I și apeși U


def adrese():
    """Adresele plăcilor de rețea din calculator (pentru căutare)."""
    try:
        return sorted({x[4][0] for x in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET)})
    except OSError:
        return []


def cauta(timp=2.5):
    """Găsește Kronos-ul în rețea: (adresă, port ecran, port comenzi) sau None. Întreabă pe fiecare placă, ca să meargă și cu cablul direct."""
    S = []
    for a in adrese() + ['']:
        try:
            s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            s.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
            s.bind((a, 0))
            s.settimeout(0.1)
            S.append(s)
        except OSError:
            pass
    try:
        sf, urm = time.time() + timp, 0
        while time.time() < sf:
            if time.time() >= urm:
                urm = time.time() + 0.8
                for s in S:
                    try:
                        s.sendto(b'KSCR?', ('255.255.255.255', 7372))
                    except OSError:
                        pass
            for s in S:
                try:
                    d, de = s.recvfrom(512)
                except OSError:
                    continue
                t = d.decode('ascii', 'replace')
                if t.startswith('KSCR SP='):
                    m = dict(re.findall(r'(\w+)=(\S+)', t))
                    if m.get('FAMILY', 'KRONOS') == 'KRONOS':
                        return de[0], int(m['SP']), int(m['CP'])
        return None
    finally:
        for s in S:
            s.close()


def despacheteaza(d, n):
    """PackBits."""
    out, i = bytearray(), 0
    while i < len(d) and len(out) < n:
        h = d[i]
        i += 1
        if h < 128:
            out += d[i:i + h + 1]
            i += h + 1
        elif h > 128:
            out += d[i:i + 1] * (257 - h)
            i += 1
    if len(out) != n:
        raise OSError('Imaginea de la Kronos a venit stricată.')
    return bytes(out)


class Kronos:
    """O legătură deschisă. ecran() dă imaginea (indici) și numărul ei; numărul crește la fiecare schimbare."""

    def __init__(s, adresa, sp, cp, nume, parola):
        s.adresa, s.cp = adresa, cp
        s.lacat, s.lacat_c = threading.Lock(), threading.Lock()
        s.nr, s.ultima, s.er, s.inchis, s.c, s.rest = 0, 0.0, None, False, None, b''
        u, p = nume.encode(), parola.encode()
        if not 1 <= len(u) <= 64 or len(p) > 128:
            raise ValueError('Scrie numele și parola de rețea din Kronos.')
        s.s = socket.create_connection((adresa, sp), 5)
        try:
            s.s.settimeout(8)
            s.s.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
            s.s.sendall(b'KSCR' + bytes((3, 2, 10, len(u), len(p))) + u + p)
            r = s._ia(5)
            if r[:4] != b'KSCR':
                raise OSError('La adresa aceasta răspunde alt program, nu cel din Kronos.')
            if r[4]:
                raise OSError({1: 'Numele sau parola nu sunt bune.', 2: 'Kronos-ul nu cunoaște numele acesta.'}.get(
                    r[4], 'Programul din Kronos nu se potrivește cu aplicația.'))
            s.w, s.h, fmt, _, _, _ = struct.unpack('<HHBBBB', s._ia(8))
            if fmt:
                raise OSError('Acesta nu e un Kronos.')
            s.paleta = np.frombuffer(s._ia(768), np.uint8).reshape(256, 3).copy()
            s.img = np.zeros((s.h, s.w), np.uint8)
            s._cadru()
        except BaseException:
            s.s.close()
            raise
        s.s.settimeout(None)            # ecran neschimbat = nu vine nimic
        s.s.setsockopt(socket.SOL_SOCKET, socket.SO_KEEPALIVE, 1)
        if hasattr(socket, 'SIO_KEEPALIVE_VALS'):
            s.s.ioctl(socket.SIO_KEEPALIVE_VALS, (1, 5000, 1000))
        threading.Thread(target=s._asculta, daemon=True).start()

    def _ia(s, n):
        b = bytearray()
        while len(b) < n:
            x = s.s.recv(min(65536, n - len(b)))
            if not x:
                raise OSError('Legătura cu Kronos-ul s-a întrerupt.')
            b += x
        return bytes(b)

    def _cadru(s):
        n = struct.unpack('<I', s._ia(4))[0]
        if not 9 <= n <= 4 * s.w * s.h:
            raise OSError('Imaginea de la Kronos a venit stricată.')
        d = s._ia(n)
        enc, x, y, w, h = struct.unpack('<BHHHH', d[:9])
        if not w or not h:
            return
        d = d[9:]
        d = despacheteaza(d, w * h) if enc == 1 else zlib.decompress(d) if enc == 2 else d
        if len(d) != w * h or x + w > s.w or y + h > s.h:
            raise OSError('Imaginea de la Kronos a venit stricată.')
        with s.lacat:
            s.img[y:y + h, x:x + w] = np.frombuffer(d, np.uint8).reshape(h, w)
            s.nr += 1
            s.ultima = time.time()

    def _asculta(s):
        try:
            while not s.inchis:
                s._cadru()
        except Exception:
            if not s.inchis:
                s.er = 'Legătura cu Kronos-ul s-a întrerupt.'

    def ecran(s):
        with s.lacat:
            return s.nr, s.img.copy()

    # ------------------------------------------------------------------ comenzi

    def _linie(s, linie):
        if s.c is None:
            s.c = socket.create_connection((s.adresa, s.cp), 4)
            s.c.settimeout(4)
            s.c.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
            s.c.sendall(b'CTRL_PERSIST\n')
            s.rest = b''
        s.c.sendall(linie.encode() + b'\n')
        while b'\n' not in s.rest:
            x = s.c.recv(4096)
            if not x:
                raise ConnectionError
            s.rest += x
        r, s.rest = s.rest.split(b'\n', 1)
        return r.decode('ascii', 'replace').strip()

    def cere(s, linie):
        """Trimite o comandă și întoarce răspunsul. O apăsare nu se repetă singură: poate a ajuns deja."""
        with s.lacat_c:
            for incercare in (0, 1):
                try:
                    r = s._linie(linie)
                    break
                except OSError:
                    if s.c:
                        s.c.close()
                    s.c = None
                    if incercare or linie != 'STATE':
                        raise OSError('Kronos-ul nu a răspuns la comandă.')
        if r.startswith('ERR'):
            raise OSError('Kronos-ul încă pornește. Mai așteaptă puțin.' if 'BOOTING' in r else 'Kronos-ul nu a primit comanda.')
        return r

    def atinge(s, x, y):
        s.cere('TOUCH %d %d' % (x, y))

    def buton(s, nume):
        if nume not in DUBLE:
            s.cere('BTN %d' % BUTOANE[nume])
            return
        jos = []
        try:
            for x in DUBLE[nume]:
                jos.insert(0, x)
                s.cere('BTN_DOWN %d' % BUTOANE[x])
        finally:
            for x in jos:
                s.cere('BTN_UP %d' % BUTOANE[x])

    def mod(s):
        m = re.search(r'MODE=(\d+)', s.cere('STATE'))
        return MODURI.get(int(m.group(1))) if m else None

    def inchide(s):
        s.inchis = True
        for x in (s.s, s.c):
            try:
                x and x.close()
            except OSError:
                pass
