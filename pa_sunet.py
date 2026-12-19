"""Sample-urile de pe seria Pa ca WAV, doar pentru ascultare.

Cele comprimate (codul 0x80) țin pe 8 biți diferența față de punctul dinainte, cu pas exponențial.
Pasul e aflat din bucle (valoarea de la capăt trebuie să fie cea de la început) și confirmat de sunetele
cu înălțime: cel mai curat ies la 23,3. Nu e tabelul exact al Korg-ului, deci nu se folosește la scris sample-uri.
"""
import array, io, math, struct, sys, wave

PAS = 23.3
_F = [math.exp(abs(b if b < 128 else b - 256) / PAS) - 1 for b in range(256)]
_F = [f if b < 128 else -f for b, f in enumerate(_F)]


def wav(q):
    """q = conținutul unei intrări PCM: ID 8, canale, cod, rata 4, număr 4, ..., început și sfârșit de buclă, date de la 66."""
    cod = q[9]
    rata, n = struct.unpack('>II', q[10:18])
    inc, sf = struct.unpack('>II', q[50:58])
    d = q[66:]
    if cod == 0x10:
        a = array.array('h', d[:min(n, len(d) // 2) * 2])
        if sys.byteorder == 'little':
            a.byteswap()
        y = a
    elif cod == 0x80:
        r = math.exp(-2 * math.pi * 20 / rata)       # taie sub 20 Hz, să nu alunece
        d = bytearray(d[:n])
        if 0 < inc < sf <= len(d):
            d[sf - 1] = 0                            # aici e o corecție de buclă, nu sunet
        y, a, b, x0 = [], 0.0, 0.0, 0.0
        for c in d:
            a = r * a + _F[c]
            b = r * b + a - x0
            x0 = a
            y.append(b)
    else:
        raise ValueError('Sample-ul acesta nu poate fi ascultat.')
    if not y:
        raise ValueError('Sample-ul nu are sunet.')
    m = max(max(y), -min(y)) or 1
    g = 26000 / m
    o = array.array('h', [int(v * g) for v in y])
    if sys.byteorder == 'big':
        o.byteswap()
    f = io.BytesIO()
    w = wave.open(f, 'wb')
    w.setnchannels(1)
    w.setsampwidth(2)
    w.setframerate(rata or 44100)
    w.writeframes(o.tobytes())
    w.close()
    return f.getvalue()
