"""Probe pe seturi adevărate (copii): python teste.py <SET Kronos .PCG> <SET Pa>"""
import os, random, shutil, sys, tempfile
import kronos_edit as ke, kronos_lib as kl, pa_edit as pe, pa_ops as po, pa_lib as pl


def ce_se_aude(e):
    """Conținutul, urmărind legăturile, fără poziții."""
    P = lambda b, i: hash(bytes(e.d[e._off('prog', b, i)[0]:][:2688])) if b in e.p.pidx else hash((b, i))
    combi = sorted((e.nume('combi', b, i), tuple((t, P(pb, pi)) for t, pb, pi in e.timbre(b, i))) for b in e.p.combi_banks() for i in range(128) if not e.e_gol('combi', b, i))
    tobe = sorted((e.nume('prog', b, i), P(kl.ID_PB.get(e.d[e._off('prog', b, i)[0] + 2689]), e.d[e._off('prog', b, i)[0] + 2688])) for b in e.p.prog_banks() for i in range(128) if not e.e_gol('prog', b, i))
    sl = []
    for L in range(e.nr_liste):
        for i in range(128):
            t = e.slot_tinta(L, i)
            sl.append((L, i, e.slot_nume(L, i), t[0], P(*t[1:]) if t[0] == 'prog' else e.nume(*t)))
    return combi, tobe, sl


def kronos(cale):
    d = tempfile.mkdtemp()
    f = os.path.dirname(cale); b = os.path.basename(cale)[:-4]
    for x in (b + '.PCG', b + '.KSC', b + '_UserBank.KSC'):
        shutil.copy(os.path.join(f, x), d)
    if os.path.isdir(os.path.join(f, b)):
        shutil.copytree(os.path.join(f, b), os.path.join(d, b))
    p = os.path.join(d, b + '.PCG')
    orig = open(p, 'rb').read()
    e = ke.Editor(p)
    a0 = ce_se_aude(e)
    random.seed(1)
    hd = [x for x in e.p.prog_banks() if not e.p.is_exi_bank(x)]
    for _ in range(12):
        tip = random.choice(('prog', 'combi'))
        bn = random.choice(hd if tip == 'prog' else e.p.combi_banks())
        e.muta_bloc(tip, bn, random.sample(range(128), random.randint(1, 5)), random.randrange(128))
    e.schimba('prog', [('U-A', 1), ('U-A', 2)], [('U-D', 1), ('U-D', 2)])
    e.strange('combi', 'U-A'); e.ordoneaza('prog', 'U-D')
    e.muta_lista(5, 1); e.muta_lista(1, 5)
    assert ce_se_aude(e) == a0, 'legături stricate'
    try:
        e.schimba('prog', [('U-A', 1)], [('U-B', 1)]); raise SystemExit('EXi amestecat')
    except ValueError:
        pass
    # set list-uri
    R = [e.slot_nume(5, i) for i in range(128)]
    assert e.muta_sloturi(5, [3, 4], 10) == [10, 11]
    assert [e.slot_nume(5, i) for i in (10, 11)] == R[3:5] and sorted(e.slot_nume(5, i) for i in range(128)) == sorted(R)
    u = e.ultimul(5)
    e.insereaza(5, 2, [e.rec_pentru('combi', 'U-A', 0)]); assert e.ultimul(5) == u + 1
    e.scoate(5, [2]); assert e.ultimul(5) == u
    n5, n4 = e.ultimul(5), e.ultimul(4); x = e.slot_nume(5, 1)
    e.muta_in_lista(5, [1], 4, 0); assert (e.ultimul(5), e.ultimul(4)) == (n5 - 1, n4 + 1) and e.slot_nume(4, 0) == x
    e.anuleaza(); assert (e.ultimul(5), e.ultimul(4)) == (n5, n4)
    e.goleste(5, [0]); assert e.slot_gol(5, 0)
    e.volum(5, [1], 90); e.redenumeste_slot(5, 1, 'Țambal știut'); assert e.slot_nume(5, 1) == 'Tambal stiut'
    e.pune_in_slot(5, 0, 'prog', 'U-A', 3); assert e.slot_tinta(5, 0) == ('prog', 'U-A', 3)
    e.redenumeste('prog', 'U-A', 3, 'Proba'); assert e.slot_nume(5, 0) == 'Proba'
    e.redenumeste_lista(5, 'Liste'); e.sw_octava('prog', 'U-A', [3])
    z = next((b, i, z) for b in hd for i in range(128) if not e.e_gol('prog', b, i) for z in e.zone(b, i) if z['ms'] is not None and e.ss.has(z['ms']))
    nou = max(e.ss.idx); e.leaga(z[0], z[1], z[2]['osc'], z[2]['zona'], nou); assert nou in e.k.ms_program(z[0], z[1])[0]
    e.sterge('prog', 'U-A', [3]); assert e.folosiri('prog', 'U-A', 3)
    assert e.modificat
    e.salveaza(); assert not e.modificat
    e2 = ke.Editor(p); assert e2.d == e.d
    for k in e2.p.pbanks + e2.p.cbanks:
        assert e2.d[k['chunk'] + 11] == sum(e2.d[k['chunk'] + 12:k['chunk'] + 12 + k['len']]) % 256
    while e.anuleaza():
        pass
    e._sume()
    dif = [i for i in range(len(orig)) if orig[i] != e.d[i]]
    assert all(i == e.sdb + 11 for i in dif), dif[:9]
    while e.refa():
        pass
    e._sume(); assert e.d == e2.d
    print('Kronos ok,', len(e.verifica()), 'observații,', len(e.sampleuri()), 'multisample-uri')
    shutil.rmtree(d)


def pa(cale):
    d = os.path.join(tempfile.mkdtemp(), 'P.SET'); shutil.copytree(cale, d)
    def aude(e):
        S = lambda t, k: next((x.chunk for x in e.intrari(t, *k)), 0)
        return sorted((t, x.nume, tuple(sorted(hash(S('sunet', e._acum('sunet', k))) for k in e._refs_de(x)[0])), len(e._refs_de(x)[1])) for t, b, x in e._toate())
    e = pe.Editor(d); a0 = aude(e)
    e.muta_bloc('sunet', 'USER01', [0, 1], 60); e.schimba('sunet', [('USER02', 0)], [('USER03', 100)]); e.muta_bloc('sunet', 'USERDK', [2], 0)
    e.muta_bloc('perf', 'BANK01', [0], 5); e.muta_bloc('pad', 'USER01', [1], 9) if e._f('pad', 'USER01') else None
    assert aude(e) == a0
    n = e.folosiri('sunet', 'USER01', 60)
    e.salveaza(); assert not e.modificat
    e = pe.Editor(d); a1 = aude(e)
    if e._f('pad', 'USER01') is None: assert a1 == a0
    else: assert [x[:3] for x in a1 if x[0] != 'pad'] and len(a1) == len(a0) and sorted(x[2] for x in a1) == sorted(x[2] for x in a0)
    assert e.folosiri('sunet', 'USER01', 60) == n
    e.redenumeste('sunet', 'USER01', 60, 'Proba Noua'); x = e.intrari('sunet', 'USER01', 60)[0]; assert x.date()[2:12] == b'Proba Noua'
    z = next((b, i, z) for b in ('USER01', 'USER02') for i in range(128) for z in e.zone(b, i)); e.leaga(z[0], z[1], z[2]['fel'], z[2]['ms'], 0); assert any(q['ms'] == 0 for q in e.zone(z[0], z[1]))
    lib = next(i for i in range(128) if e.e_gol('sunet', 'USER04', i)); e.duplica('sunet', [('USER01', 60)], [('USER04', lib)]); e.sterge('sunet', 'USER01', [60]); assert e.e_gol('sunet', 'USER01', 60)
    for _ in range(4): e.anuleaza()
    assert aude(e) == a1 and not e.modificat
    print('Pa ok,', len(e.sampleuri()), 'multisample-uri și tobe')
    shutil.rmtree(os.path.dirname(d))


if __name__ == '__main__':
    kronos(sys.argv[1])
    for c in sys.argv[2:]:
        pa(c)
