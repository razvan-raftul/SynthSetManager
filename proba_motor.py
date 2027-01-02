"""Proba din build: motorul compilat cântă, fără placă de sunet, un program și un combi din setul de jucărie."""
import os, sys, tempfile, time
import numpy as np
import kronos_edit as ke, kronos_motor as km, proba_windows as pw

d = tempfile.mkdtemp()
c = os.path.join(d, 'P.PCG')
pw.set_de_proba(c)
ed = ke.Editor(c)
M = km.Motor('sunete.sf2', driver=False)
K = km.Claviatura(M)
# programul de jucărie e gol: îi pun reglajele unui Init Program și un multisample din ROM
r = bytearray(M.neutru(ed))
r[:24] = b'Vioara'.ljust(24, b'\0')
r[2684:2688] = bytes((0, 127, 0, 127))
r[1188] = 127
r[km.kl.ZONE0:km.kl.ZONE0 + 22] = bytes((1,)) + b'KORG' + bytes(15) + bytes((127, 0))
o, n = ed._off('prog', ed.p.prog_banks()[0], 0)
ed.d[o:o + n] = r[:n]
sc = M.pregateste(ed, 'prog', ed.p.prog_banks()[0], 0)
K.pune(sc)
t = time.time()
for a in (57, 60, 64, 69):
    K.nota(a, 100)
y = np.concatenate([M.ia(256) for _ in range(190)], 1)
print('varf %.3f, voci %d, %.0f%% din procesor' % (abs(y).max(), M.l.km_voci(M.e), 100 * (time.time() - t)))
assert np.isfinite(y).all() and .01 < abs(y).max() <= 1
for a in (57, 60, 64, 69):
    K.nota(a, 0)
M.ia(48000 * 3)
M.inchide()
if sys.platform == 'win32':
    import ribon
    x = ribon.Ribon(lambda v: None)
    print('touchpad pe mașina de probă:', x.gasit)
    x.inchide()
    assert __import__('ctypes').sizeof(ribon.VAL) == 72 and __import__('ctypes').sizeof(ribon.CAPS) == 64
print('MOTOR OK')
