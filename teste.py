"""Probe pe seturi adevărate (copii): python teste.py <SET Kronos .PCG> <SET Pa>, sau python teste.py pa5 <KST>..."""
import os, random, shutil, sys, tempfile
import kronos_edit as ke, kronos_lib as kl, pa_edit as pe, pa_ops as po, pa_lib as pl, pa5_edit as p5e, pa5_lib as p5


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


def pa5(cale):
    d = os.path.join(tempfile.mkdtemp(), 'P.KST'); shutil.copytree(cale, d)
    oct_ = lambda r: {os.path.relpath(os.path.join(c, f), r): open(os.path.join(c, f), 'rb').read() for c, _, F in os.walk(r) for f in F}
    inainte = oct_(d)
    e = p5e.Editor(d)
    assert e.f['liste'] and e.f['matrix'] and e.f['pref'] and e.piese and not e.modificat
    e.salveaza(); assert oct_(d) == inainte
    P = sorted(e.piese); R = e.lista(0); N = [n for n, _ in e.liste()]
    assert e.muta(0, [0, 1], 3) == [3, 4] and sorted(e.lista(0)) == sorted(R) and e.lista(0)[3:5] == R[:2]
    while e.anuleaza(): pass
    assert e.lista(0) == R and not e.modificat
    L = e.lista_noua('Nuntă', [P[0]])
    for x in P[1:40]: e.insereaza(L, len(e.lista(L)), [e.rec(x)])
    assert e.lista(L) == P[:40] and e.buton(12) == 'pagina 2, butonul 1'
    e.muta_lista(L, 0); e.redenumeste_lista(1, 'Hore'); e.sterge_lista(2); e.scoate(0, [1]); e.inlocuieste(0, 0, P[50])
    try:
        e.scoate(0, range(39)); raise SystemExit('lista goala')
    except ValueError:
        pass
    pad, perf = e.alegeri['pad'][0][1], e.alegeri['perf'][0][1]
    e.pune_butoane('pad', 2, {0: pad, 15: pad}); e.pune_butoane('pad', 0, {3: ''}); e.pune_butoane('perf', 0, {10: perf, 0: '', 5: perf})
    stare = [e.liste(), [e.lista(k) for k in range(len(e.liste()))], e.m['matrix'], e.m['pref']]
    n = os.path.join(os.path.dirname(d), 'N.KST'); e.salveaza(n); assert oct_(d) == inainte and e.modificat
    e.salveaza(); assert not e.modificat
    for c in (d, n):
        x = p5e.Editor(c)
        assert [x.liste(), [x.lista(k) for k in range(len(x.liste()))], x.m['matrix'], x.m['pref']] == stare
        dupa = oct_(c)
        assert {k.replace(os.sep, '/').upper() for k in inainte if dupa[k] != inainte[k]} == {'SONGBOOK/LISTDB.SBL', 'MATRIXPRESET/PADS.MTP', 'SETTINGS/SETUP.GBL'} and set(dupa) == set(inainte)
        assert [i.loc[2] for i in p5.Fisier(x.f['liste'][0]).intrari] == list(range(len(N)))
    a, b = (p5.Fisier(octeti=y[next(k for k in y if k.upper().endswith('SETUP.GBL'))]) for y in (inainte, dupa))
    assert sum(p.date() != q.date() for p, q in zip(a.intrari, b.intrari)) == 1       # celelalte setări, neatinse
    while e.anuleaza(): pass
    assert [n for n, _ in e.liste()] == N and e.lista(0) == R
    e.salveaza(); x = p5e.Editor(d); assert [n for n, _ in x.liste()] == N and x.lista(0) == R
    print('Pa5 ok,', len(e.piese), 'piese,', e.verifica()[:3])
    shutil.rmtree(os.path.dirname(d))


def pa5_adu(sursa, tinta):
    """Aduce din sursă în țintă și urmărește fiecare legătură până la sample. Apoi face piese din ritmurile aduse."""
    import pa5_piesa as pp, pa5_sunete as ps
    d = os.path.join(tempfile.mkdtemp(), 'T.KST'); shutil.copytree(tinta, d)
    oct_ = lambda r: {os.path.relpath(os.path.join(c, f), r): hash(open(os.path.join(c, f), 'rb').read()) for c, _, F in os.walk(r) for f in F}
    inainte = oct_(d); src, e = p5e.Editor(sursa), p5e.Editor(d)
    st, kb, pd = (src.fisiere(*p5e.FEL[k][:2]) for k in ('style', 'perf', 'pad'))
    E = st[:3] + st[-2:] + kb[:4] + pd[:6]
    nev = set().union(*(src.nevoie(x, e) for x in E)); cost = sum(src.sunete().marime(i) for i in nev)
    tot = e.sunete().total()
    J = e.aduce(src, E, 'ADUSE'); print(J[-3:])
    adus = e.sunete().total() - tot; print('anunțat', p5e.mb(cost), 'adus', p5e.mb(adus)); assert adus == cost
    assert not set().union(*(src.nevoie(x, e) for x in E)) and e.aduce(src, E, 'ADUSE')[0].endswith('era deja în set.')
    L = 0
    for i, x in enumerate(st[:3]):
        r = e.ritm('STYLE/ADUSE/' + x.split('/')[2])
        assert e.piesa_noua('STYLE/ADUSE/' + x.split('/')[2], 'Proba %d' % i, r.tempo + 1, 0, 0, L) == e.lista(L)[-1]
    e.salveaza(); assert not e.modificat
    n = p5e.Editor(d); assert n.lista(L)[-3:] == ['Proba 0', 'Proba 1', 'Proba 2'] and n.piese['Proba 0'][1] == src.ritm(st[0]).tempo + 1
    S, T = src.sunete(), n.sunete(); vazut, nr, alt = set(), 0, 0
    for x in E:
        a, b = src.octeti(x), n.octeti('%s/ADUSE/%s' % (x.split('/')[0], x.split('/')[2]))
        A, B = ps.legaturi(pp.arbore(a)), ps.legaturi(pp.arbore(b))
        assert len(a) == len(b) and len(A) == len(B)
        for u, v in zip(A, B):
            q, w = S.sunet(*u[4:]), T.sunet(*v[4:])
            if q is None or (u[4:], v[4:]) in vazut:
                continue
            vazut.add((u[4:], v[4:]))
            assert q.nume == w.nume and w.loc[1] == ps.BANCI[v[4]][0]
            da, db = q.date(), w.date(); assert len(da) == len(db)
            alt += da != db
            for i in range(len(da) - 7):            # fiecare legătură, pe locul ei din sunet
                for ia, ib, lung in ((S.mid, T.mid, 1), (S.did, T.did, 0)):
                    g = ia.get(da[i:i + 8])
                    if g is None:
                        continue
                    h = ib[db[i:i + 8]]
                    if lung:
                        ma, mb_ = S.k.M[g], T.k.M[h]; assert ma[28:160] == mb_[28:160]
                        za, zb = [S.k.Z[c] for c in S.k.zone(ma)], [T.k.Z[c] for c in T.k.zone(mb_)]
                        assert [c[4:] for c in za] == [c[4:] for c in zb]
                        la, lb = [ps.u32(c, 0) for c in za], [ps.u32(c, 0) for c in zb]
                    else:
                        la, lb = ([ps.u32(k.D[c], o) for o in k.locuri_toba(k.D[c])] for k, c in ((S.k, g), (T.k, h)))
                    for y, z in zip(la, lb):
                        if (y, z) in vazut:
                            continue
                        vazut.add((y, z))
                        if y == ps.NIMIC or not S.are_date(y):
                            assert z == ps.NIMIC
                        else:
                            assert S.sample(y)[16:] == T.sample(z)[16:]; nr += 1
    print('sunete cu legături schimbate:', alt)
    dupa = oct_(d); schimbate = sorted(k for k in inainte if dupa.get(k) != inainte[k])
    print('Pa5 adu ok, cost %s, %d sample-uri urmărite; schimbate: %s; noi: %d' % (p5e.mb(cost), nr, schimbate, len(set(dupa) - set(inainte))))
    while e.anuleaza(): pass
    assert e.sunete().total() == tot and not any('ADUSE' in x for x in e.fisiere('STYLE', '.STG'))
    e.salveaza(); acum = oct_(d); assert set(acum) == set(inainte) and all(v == inainte[k] or k.upper().endswith('.SBL') for k, v in acum.items())
    o, z = p5e.Editor(tinta), p5e.Editor(d); assert [(x[0], x[2]) for x in o.m['liste']] == [(x[0], x[2]) for x in z.m['liste']]     # alt fel de a comprima, aceleași date
    while e.refa(): pass
    e.salveaza(); assert {k: v for k, v in oct_(d).items()} == dupa
    shutil.rmtree(os.path.dirname(d))


def sts_pa(cale):
    """Pa3X: fiecare performance pus în fiecare STS al primului ritm, apoi anulat."""
    e = pe.Editor(cale)
    S = [(b, i) for b in po.TIPURI['style'][2] for i in range(e.locuri('style', b)) if any(x.tip == 7 for x in e.intrari('style', b, i))]
    P = [(b, i) for b in po.TIPURI['perf'][2] for i in range(e.locuri('perf', b)) if not e.e_gol('perf', b, i)]
    for x in S:
        assert len(e.sts(*x)) == 4, x
    if S and P:
        o = e._sts(*S[0]).date()
        for k, p in enumerate(P[:20]):
            e.pune_sts(*S[0], k % 4, e.bucata_sts('perf', *p))
            assert e.sts(*S[0])[k % 4] == e.nume('perf', *p)
            e.anuleaza()
            assert e._sts(*S[0]).date() == o
    print('STS Pa3X:', len(S), 'ritmuri,', len(P), 'performance-uri: bine')


def sts_pa5(cale):
    e = p5e.Editor(cale)
    R = [r for f, _ in e.banci_aduse('style') for r in e.fisiere('STYLE/' + f, '.STG')]
    for r in R:
        assert len(e.sts('style', r)) == 4, r
    for _, p in e.performance_uri():
        o, v = e.octeti(R[0]), e.sts('style', R[0])
        e.pune_sts(None, [('style', R[0])] + [('piesa', x) for x in e.piese_din(R[0])], 1, e.bucata_sts('perf', p))
        w = e.sts('style', R[0])
        assert w[0] == v[0] and w[2:] == v[2:] and w[1] == p5.nume_cale(os.path.basename(p)[:-4])
        e.anuleaza()
        assert e.octeti(R[0]) == o
    if e.performance_uri():
        o, v = e._poza(), e.verifica()
        K = lambda: sorted(e.octeti(x) for _, x in e.performance_uri())
        k = K()
        e.muta_performance([e.performance_uri()[0][1]], nume='Proba')
        e.pune_pe_butoane()
        e.muta_folder(0, len(e.foldere()) - 1)
        assert K() == k and e.verifica() == v and e.foldere()[0][0] == 'Piano'
        e.pune_pe_butoane(False)
        assert K() == k and e.verifica() == v and not e.pe_butoane
        while e.anuleaza():
            pass
        assert e._poza() == o
    print('STS Pa5:', len(R), 'ritmuri: bine')


def canta(cale, gm, cate=0):
    """Tot ce se poate cânta din set, în gol: ritmurile câte 3 secunde, mâinile pe claviatură. Cere numpy și FluidSynth. cate: doar atâtea de fiecare fel."""
    import numpy as np
    import pa5_canta as pc, surse
    e = (ke if cale.upper().endswith('.PCG') else p5e if os.path.isdir(os.path.join(cale, 'KEYBOARDSET')) else pe).Editor(cale)
    Q = surse.sursa(e)
    X = pc.Sinteza(gm, 'fisier')
    C = pc.Cantaret(X)
    V = pc.Claviatura(X, C)
    mute, gresite, stat = [], [], {}
    for tip, _ in Q.TIPURI:
        L = [x for _, g in Q.grupe(tip) for _, x in g]
        if cate and len(L) > cate:
            L = random.Random(1).sample(L, cate)
        for x in L:
            try:
                st, M, F, c = Q.pregateste(tip, x)
            except ValueError as er:
                gresite.append((tip, Q.nume(tip, x), str(er)))
                continue
            X.incarca(c)
            C.stil = None
            if st:
                C.pune(st, F)
                C.porneste()
                v = 0
                for _ in range(3 * 44100 // 256):
                    C.pas()
                    v = max(v, int(np.abs(X.ia(256).astype(int)).max()))
                C.opreste()
                X.ia(4096)
                stat[tip] = stat.get(tip, 0) + 1
                if v < 100:
                    mute.append((tip, Q.nume(tip, x)))
                C.stil = None
            for q, m in enumerate(M):
                if not m or all(p.mut for p in m.parti):
                    continue
                V.pune(m, F)
                v = 0
                for k in range(24, 97, 3 if tip != 'sunet' else 1):
                    for vel in (100,) if tip != 'prog' else (50, 120):
                        V.nota(k, vel)
                        v = max(v, int(np.abs(X.ia(1500).astype(int)).max()))
                        V.nota(k, 0)
                V.taci()
                X.f.fluid_synth_all_sounds_off(X.syn, -1)
                X.ia(512)
                stat['maini ' + tip] = stat.get('maini ' + tip, 0) + 1
                if v < 60:
                    mute.append((tip, Q.nume(tip, x), q))
    print('Cântă:', stat)
    print('Fără sunet:', mute)
    print('Nu se deschid:', gresite)


if __name__ == '__main__':
    if sys.argv[1] == 'pa5adu':
        pa5_adu(*sys.argv[2:4])
        sys.exit()
    if sys.argv[1] == 'canta':
        canta(sys.argv[2], sys.argv[3], int((sys.argv + [0])[4]))
        sys.exit()
    if sys.argv[1] == 'sts':
        for c in sys.argv[2:]:
            (sts_pa if c.upper().endswith('.SET') else sts_pa5)(c)
        sys.exit()
    if sys.argv[1] == 'pa5':
        for c in sys.argv[2:]:
            pa5(c)
        sys.exit()
    kronos(sys.argv[1])
    for c in sys.argv[2:]:
        pa(c)
