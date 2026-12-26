"""Sunetele din fabrică, luate de pe orga ta: aplicația cântă pe ea câteva note din fiecare sunet și le înregistrează. Rămân doar pe calculatorul acesta (APPDATA\\SynthSetManager\\fabrica).

Cheia: (CC0, CC32, PC) la seria Pa, la fel pentru toate modelele; ('k', amprenta programului) la Kronos.
"""
import os, time
import numpy as np

RATA = 44100
NOTE = range(28, 101, 4)
TOBE = range(24, 88)
TINUT, DUPA = 2.4, 0.5                  # secunde cu clapa apăsată și după


def folder():
    import comun
    return os.path.join(comun.DATE, 'fabrica')


def cale(k):
    return os.path.join(folder(), '-'.join(map(str, k)) + '.npz')


def citeste(k):
    """(rata, tobe, [(nota, int16, începutul buclei, sfârșitul sau 0)]) sau None"""
    try:
        with np.load(cale(k)) as z:
            I = z['info']
            return int(I[0]), bool(I[1]), [(int(n), z['s%d' % j], int(a), int(b)) for j, (n, a, b) in enumerate(z['note'])]
    except (OSError, KeyError, ValueError, ImportError):
        return None


def scrie(k, tobe, N):
    os.makedirs(folder(), exist_ok=True)
    c = cale(k)
    with open(c + '.part', 'wb') as f:
        np.savez_compressed(f, info=np.array([RATA, tobe]), note=np.array([(n, a, b) for n, _, a, b in N]), **{'s%d' % j: x[1] for j, x in enumerate(N)})
    os.replace(c + '.part', c)


def e_tobe(k):
    return k[0] == 120


def durata(chei):
    """Secunde, cam cât ține."""
    return sum(len(TOBE) * 1.15 if e_tobe(k) else len(NOTE) * (TINUT + DUPA + .1) for k in chei)


# ----------------------------------------------------------------------------- prelucrarea

def taie(y, zgomot):
    """Fără liniștea de la început; None dacă nu s-a auzit nimic."""
    p = np.abs(y)
    prag = max(4 * zgomot, .02 * p.max(), .0008)
    w = np.nonzero(p > prag)[0]
    if p.max() < max(6 * zgomot, .002) or not len(w):
        return None
    return y[max(0, w[0] - 30):]


def bucla(y, sf):
    """(sunetul cu capătul buclei netezit, începutul, sfârșitul) sau (sunetul, 0, 0) la cele care se sting singure. sf = unde s-a ridicat clapa."""
    r = lambda a, b: float(np.sqrt(np.mean(y[int(a):int(b)] ** 2)) + 1e-9)
    e = min(sf, len(y)) - int(.08 * RATA)
    if e < 1.4 * RATA or r(e - .4 * RATA, e) < .55 * r(.25 * RATA, .65 * RATA):
        return y, 0, 0
    F = 2048
    s0, s1 = int(.5 * RATA), e - int(.4 * RATA)
    m, z = y[e - F:e], y[s0 - F:s1]
    n = len(z) + F
    c = np.fft.irfft(np.fft.rfft(z, n) * np.conj(np.fft.rfft(m, n)), n)[:len(z) - F + 1]
    en = np.concatenate([[0], np.cumsum(z ** 2)])
    c = c / np.sqrt((en[F:] - en[:-F]) * np.sum(m ** 2) + 1e-12)
    s = s0 + int(np.argmax(c))
    x = min(int(.05 * RATA), s)
    w = np.linspace(0, 1, x)
    y = y[:e + 1].copy()
    y[e - x:e] = y[e - x:e] * (1 - w) + y[s - x:s] * w
    return y, s, e


# ----------------------------------------------------------------------------- orga și sunetul ei

class Microfoane:
    """Toate intrările de sunet ale calculatorului, ascultate deodată."""

    def __init__(s):
        import sounddevice as sd
        s.b, s.f = {}, {}
        A = sd.query_hostapis()
        api = next((k for k, a in enumerate(A) if 'MME' in a['name']), sd.default.hostapi)
        for k, d in enumerate(sd.query_devices()):
            if d['max_input_channels'] < 1 or d['hostapi'] != api or 'mapper' in d['name'].lower():
                continue
            try:
                s.b[k] = []
                f = sd.InputStream(device=k, samplerate=RATA, channels=min(2, d['max_input_channels']), dtype='float32', callback=lambda x, n, t, e, k=k: s.b[k].append(x.mean(axis=1).copy()))
                f.start()
                s.f[k] = f
            except Exception:
                s.b.pop(k, None)
        if not s.f:
            raise ValueError('Calculatorul nu are intrare de sunet.')

    def curata(s):
        for k in s.b:
            s.b[k] = []

    def ia(s, k):
        L = s.b[k]
        s.b[k] = []
        return np.concatenate(L) if L else np.zeros(1, 'float32')

    def doar(s, k):
        for j in list(s.f):
            if j != k:
                s.f.pop(j).close()
                s.b.pop(j)

    def asteapta(s, t):
        time.sleep(t)

    def inchide(s):
        for f in s.f.values():
            f.close()
        s.f = {}


def iesiri():
    """[(numele, portul MIDI deschis)]"""
    import rtmidi
    L = []
    q = rtmidi.MidiOut()
    P = q.get_ports()
    q.delete()
    for k, n in enumerate(P):
        if any(x in n.lower() for x in ('microsoft', 'through', 'kronos')):
            continue
        try:
            o = rtmidi.MidiOut()
            o.open_port(k)
            L.append((n, o))
        except Exception:
            pass
    return L


class Luare:
    """iesiri = [(numele, ceva cu send_message)]; mic = Microfoane; alege(k) = trece Kronos-ul pe program (la Pa se face singur)."""

    def __init__(s, iesiri, mic, alege=None, canal=0, gata=lambda: False):
        s.L, s.m, s.alege, s.canal, s.gata = iesiri, mic, alege, canal, gata
        s.o = s.k = None
        s.zgomot, s.octava, s.castig = .0005, 0, None

    def _pune(s, k):
        if s.alege:
            s.alege(k)
        else:
            c = s.canal
            s.o.send_message([0xB0 | c, 0, k[0]])
            s.o.send_message([0xB0 | c, 32, k[1]])
            s.o.send_message([0xC0 | c, k[2]])
        s.m.asteapta(.5)

    def _nota(s, n, tinut, dupa, k=None):
        c = s.canal
        s.m.curata()
        s.o.send_message([0x90 | c, n, 100])
        s.m.asteapta(tinut)
        s.o.send_message([0x80 | c, n, 0])
        s.m.asteapta(dupa)
        return s.m.ia(s.k if k is None else k)

    def _pe_unde(s):
        """Intrarea pe care se aude orga, sau None."""
        s.m.curata()
        s.m.asteapta(.4)
        Z = {k: float(np.abs(s.m.ia(k)).max()) for k in s.m.b}
        c = s.canal
        for _ in range(2):
            s.o.send_message([0x90 | c, 60, 110])
            s.m.asteapta(.6)
            V = {k: float(np.abs(s.m.ia(k)).max()) for k in s.m.b}
            s.o.send_message([0x80 | c, 60, 0])
            s.m.asteapta(.3)
        k = max(V, key=lambda k: V[k] / (Z[k] + 1e-4))
        if V[k] > max(.004, 5 * Z[k]):
            s.zgomot = max(Z[k], .0002)
            return k
        return None

    def cauta(s):
        """Găsește portul, intrarea de sunet și, la Pa, canalul care schimbă sunetul."""
        if not s.L:
            raise ValueError('Nu găsesc orga. Leag-o cu cablul USB.')
        for _, o in s.L:
            s.o = o
            for c in [s.canal] if s.alege else [0] + list(range(1, 16)):
                s.canal = c
                if not s.alege:
                    s._pune((121, 0, 0))
                s.k = s._pe_unde()
                if s.k is None:
                    if c >= 3:
                        break
                    continue
                if s.alege:
                    s.m.doar(s.k)
                    return
                a = s._nota(69, .8, .4)
                s._pune((121, 0, 16))                     # orga electronică: se ține, pianul se stinge
                b = s._nota(69, .8, .4)
                if s._diferite(a, b):
                    s.m.doar(s.k)
                    s.octava = s._octava(a)
                    s.castig = .5 / max(float(np.abs(a).max()), .01)
                    return
        raise ValueError('Nu aud orga în calculator. Leagă ieșirea ei de sunet în intrarea calculatorului și dă-i volumul tare.' if s.k is None else 'Aud orga, dar nu îmi ascultă schimbarea de sunet.')

    @staticmethod
    def _diferite(a, b):
        A, B = (np.abs(np.fft.rfft(x[:30000], 32768)) for x in (a, b))
        return float(np.dot(A, B) / (np.linalg.norm(A) * np.linalg.norm(B) + 1e-9)) < .9

    @staticmethod
    def _octava(y):
        """Cu câte octave mai sus sună La de sus (69) decât trebuie."""
        F = np.abs(np.fft.rfft(y[:40000] * np.hanning(min(len(y), 40000)), 1 << 17))
        hz = np.arange(len(F)) * RATA / (1 << 17)
        P = {o: F[np.abs(hz - 440 * 2.0 ** o) < 8 * 2.0 ** min(o, 0)].max() for o in range(-3, 4)}
        v = max(P.values())
        return min(o for o in P if P[o] > .5 * v)

    def sunet(s, k, tobe, pas):
        s._pune(k)
        N, gol = [], 0
        for n in TOBE if tobe else NOTE:
            if s.gata():
                return False
            if not tobe and s.octava:
                n = max(0, min(127, n - 12 * s.octava))
            y = taie(s._nota(n, .9 if tobe else TINUT, .15 if tobe else DUPA), s.zgomot)
            pas()
            if y is None:
                gol += 1
                if gol == 8 and not N and not tobe:
                    break
                continue
            y, a, b = (y, 0, 0) if tobe else bucla(y, int(TINUT * RATA))
            N.append([n + (0 if tobe else 12 * s.octava), y, a, b])
        if N:
            g = min(s.castig or 9e9, .85 / max(float(np.abs(x[1]).max()) for x in N))
            scrie(k, tobe, [(n, (y * g * 32767).astype('int16'), a, b) for n, y, a, b in N if 0 <= n <= 127])
        return bool(N)


def ia_toate(luare, chei, progres=lambda p: None):
    """chei = [(cheia, tobe)]. Întoarce câte s-au luat."""
    luare.cauta()
    tot = sum(len(TOBE) if t else len(NOTE) for _, t in chei)
    n, f = 0, [0]

    def pas():
        f[0] += 1
        progres(100 * f[0] // tot)
    for k, t in chei:
        if luare.gata():
            break
        n += luare.sunet(k, t, pas)
    return n
