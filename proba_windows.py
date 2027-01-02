"""Proba din build, pe Windows: face un set Kronos de jucărie, pornește exe-ul și îl folosește de la tastatură."""
import json, os, shutil, struct, subprocess, sys, tempfile, time
import glob
import pa_edit, pa_lib as pl, pa4_ritm as r4
import kronos_edit as ke, kronos_lib as kl, pa5_edit, pa5_lib as p5, pa5_piesa as pp, pa5_sunete as ps


def chunk(n, date, coada=b'\0\0\0\0'):
    return n + struct.pack('>I', len(date)) + coada + date


def set_de_proba(cale):
    def banca(n, i, sz, cate, gol, nume):
        d = struct.pack('>III', cate, sz, i)
        for k in range(cate):
            r = bytearray(sz)
            t = nume[k] if k < len(nume) else gol
            r[:24] = t.encode().ljust(24, b'\0')
            if n == b'CBK1' and k < len(nume):
                r[kl.TIMBRES:kl.TIMBRES + 3] = bytes((k, 17, 0x20))
            d += bytes(r)
        return chunk(n, d)
    prg = chunk(b'PRG1', banca(b'PBK1', 0x20000, 4960, 128, 'Init Program', ['Vioara', 'Acordeon', 'Sax', 'Tambal']))
    cmb = chunk(b'CMB1', banca(b'CBK1', 0x20000, 7810, 128, 'Init Combi', ['Combi A', 'Combi B']))
    sl = struct.pack('>III', 128, ke.LISTA, 0)
    for L in range(128):
        sl += (b'BANAT' if L == 0 else b'').ljust(24, b'\0')
        for i in range(128):
            n = ['Vioara', 'Acordeon', 'Sax', 'Tambal'][i] if L == 0 and i < 4 else ''
            sl += n.encode().ljust(24, b'\0') + bytes((1, 17 if n else 0, i if n else 0, 6, 127)) + bytes(ke.SLOT - 29)
        sl += bytes(16)
    sls = chunk(b'SLS1', chunk(b'STL1', chunk(b'SBK1', sl)))
    open(cale, 'wb').write(bytes(0x1c) + sls + prg + cmb + chunk(b'GLB1', bytes(ke.GLOBAL)))
    open(cale[:-4] + '.KSC', 'w').write('#KORG Script Version 1.0\n#uuid:3ad125d1-233d-462d-b22c-cdac25dda30c\n')


def sts_pa5(nume):
    """Conținutul unui performance: la fel în .ksc și în STS-ul unui ritm."""
    F = lambda n, d: pp.Nod(b'Leaf', n.encode(), None, d.encode())
    return [pp.Nod(b'Branch', b'Main.ssn', [F('SessionDescription.xml', '<SESSION/>')]), F('ClipDescription.xml', '<CLIP nume="%s"/>' % nume)]


CLIP_TOBE = '<CLIP>\n  <PARAMS>\n    <Loop number="-1" length="-1"/>\n    <Pattern type="Drum"/>\n    <DrumMap table="0" kick="0" snare="0"/>\n    <ORIGINAL_CHORD/>\n    <CHORD_TABLE>\n      <Maj cv="1"/>\n    </CHORD_TABLE>\n  </PARAMS>\n</CLIP>\n'
SCENA = '<SCENE>\n  <RESOURCE name="Drum.pdc" type="PadClip" track="2"/>\n  <PARAMS>\n    <TimeSignature numerator="4" denominator="2" beatsubdivisions="1"/>\n  </PARAMS>\n</SCENE>\n'


def ritm_pa5(program):
    """Un .stg mic: o singură variațiune, cu tobe din USERDK01."""
    N = lambda n, *c: pp.Nod(b'Branch', n.encode(), list(c))
    F = lambda n, d: pp.Nod(b'Leaf', n.encode(), None, d if isinstance(d, bytes) else d.encode())
    mid = lambda *L: pp.pista_noua(list(L) + [(1536, 0xff, b'\x2f\0')])
    tobe = mid((0, 0xb0, b'\0\x78'), (0, 0xb0, b'\x20\x40'), (0, 0xc0, bytes((program,))), (0, 0xb0, b'\x07\x64'))
    note = pp.pista_noua([(1536, 0x90, b'\x24\x64'), (200, 0x80, b'\x24\0'), (184, 0x90, b'\x26\x64'), (200, 0x80, b'\x26\0'), (952, 0xff, b'\x2f\0')])[14:]
    tobe = tobe[:8] + struct.pack('>HHH', 1, 2, 384) + tobe[14:] + note
    res = lambda *L: '<SESSION>\n' + ''.join('  <RESOURCE %s/>\n' % x for x in L) + '  <PARAMS>\n    <NextClips/>\n    <NextScenes/>\n  </PARAMS>\n</SESSION>\n'
    stc = N('R.stc', N('Main.ssn', N('Var1.scn', N('Drum.pdc', F('Main.mid', tobe), F('ClipDescription.xml', CLIP_TOBE)), F('SceneDescription.xml', SCENA)), F('SessionDescription.xml', res('scenenum="4" role="0" name="Var1.scn"'))),
            F('MFX.mid', mid((0, 0xf0, bytes((11,)) + bytes.fromhex('427f780210000001007ff7')))), F('ClipDescription.xml', '<CLIP><Initial styleelement="0" variation="0"/></CLIP>'))
    ssn = N('Main.ssn', N('SongStyle1.scn', stc), N('PadSet1.scn', F('SceneDescription.xml', '<SCENE/>')), *[N('KbdSet%d.scn' % k, N('STS %d.ksc' % k, *sts_pa5('STS %d' % k)),
                F('SceneDescription.xml', '<SCENE>\n  <RESOURCE name="STS %d.ksc" type="KeyboardSetClip" track="21"/>\n</SCENE>\n' % k)) for k in range(1, 5)],
            F('SessionDescription.xml', res('scenenum="1" name="SongStyle1.scn"', 'scenenum="15" name="PadSet1.scn"', *['scenenum="%d" name="KbdSet%d.scn"' % (24 + k, k) for k in range(1, 5)])))
    st = '<STAGE type="1">\n  <PARAMS>\n    <Tempo value="500000"/>\n    <Signature value="1284"/>\n  </PARAMS>\n</STAGE>\n'
    return pp.Nod(b'Root', b'\1', [ssn, F('StageDescription.xml', st)])


def set_pa5(d, cu_ritm=False):
    """Un set Pa5X mic: 14 piese, un Set List cu 3, un set de paduri, 11 preferate goale. cu_ritm: și un ritm, cu trusa și sample-ul lui."""
    def antet(nume, *loc):
        return struct.pack('>HHH', 2, 2, 28) + nume.encode().ljust(28, b'\0') + struct.pack('>HH', 0, 3) + bytes(loc)

    def scrie(cale, L, tip_dir=p5.DIR_NOU):
        F = p5.Fisier.__new__(p5.Fisier)
        F.korf, F.tip_dir, F.sigur = b'\x0b\0\0\0\0\0\0KORF\0', tip_dir, True
        F.intrari = [p5.Intrare(a, 0x10, b) for a, b in L]
        os.makedirs(os.path.dirname(cale), exist_ok=True)
        open(cale, 'wb').write(F.octeti())
    u = lambda x: x.encode('utf-16-be') + b'\0\0'
    rec = lambda t, b: struct.pack('>II', t, len(b)) + b
    piese = ['Hora %02d' % i for i in range(1, 15)]
    scrie(os.path.join(d, 'SONGBOOK', 'SONGDB.SBD', 'BANK01.SBD'),
          [x for i, n in enumerate(piese) for x in (
              (antet(n, 0x0b, 0, i), rec(8, b'\3' + u('Folclor') + u('') + struct.pack('>HBH', 100 + i, 0, 1284) + b'\0' * 8
                                         + u('C:\\STARTUP\\ALL\\STYLE\\FACTORY\\Pop\\Ritm.stg') + bytes.fromhex('00000100000000000000000001010000'))),
              (antet(n, 0x1a, 0, i), rec(8, ritm_pa5(0).octeti())))])
    scrie(os.path.join(d, 'SONGBOOK', 'LISTDB.SBL'), [(antet('Nunta', 12, 0, 0), b''.join(p5.rec_piesa(n, True) for n in piese[:3]))])
    scrie(os.path.join(d, 'MATRIXPRESET', 'Pads.MTP'), [(antet('Pads 1', 25, 1, 0), rec(0x01000008, b'\1\1\x2d' + b'\0' * 16))])
    scrie(os.path.join(d, 'SETTINGS', 'SETUP.GBL'), [(antet('Global', 3, 0, 10), rec(8, b'\1') + rec(0x01000008, b''))], p5.DIR_GBL)
    if cu_ritm:
        os.makedirs(os.path.join(d, 'STYLE', 'HORE'))
        open(os.path.join(d, 'STYLE', 'HORE', '01.Hora mare.stg'), 'wb').write(ritm_pa5(5).octeti())
        scrie(os.path.join(d, 'SOUND', 'USERDK01.PCG'), [(antet('Trusa', 4, 11, 5), b'\0\x0f\0' + b'TOBATOBA' + bytes(20))])
        k = ps.Kmp()
        k.S = [b'Toba'.rjust(79, b'\0').ljust(91, b'\0') + b'SAMPSAMP' + bytes(7)]
        k.D = [b'Toba'.ljust(24, b'\0') + bytes(4) + b'\xff' * 76 + bytes(6) + b'TOBATOBA']
        scrie(os.path.join(d, 'MULTISMP', 'RAM.KMP'), [(antet('', 5, 1, 0), k.octeti())])
        scrie(os.path.join(d, 'PCM', 'RAM01.PCM'), [(antet('Toba', 6, 0, 0), rec(8, b'SAMPSAMP' + os.urandom(300000)))])
    for f in (('PAD', 'PADURI', 'Tambal.pdc'), ('KEYBOARDSET', 'HORE', 'Acordeon.ksc')):
        os.makedirs(os.path.join(d, *f[:2]))
        with open(os.path.join(d, *f), 'wb') as x:
            if f[2].endswith('.ksc'):
                x.write(pp.Nod(b'Root', b'\1', sts_pa5('Acordeon')).octeti())


def ritm_pa4(nume):
    """Un ritm de Pa4 cu toba mare și fusul pe Drum, în Variațiunea 1; celelalte elemente goale."""
    b = r4._bloc
    sun = b(0x02000308, (bytes((127, 120, 0, 0, 0, 127)) * 2 + bytes((127, 121, 0, 0, 21, 108)) * 6).ljust(72, b'\0') + b'\1' * 8 + b'\4' * 8)
    clip = r4._clip(2, 1536, r4._fa_ev([[0, 36, 100, 96], [768, 42, 90, 96]], 1536))
    plin = b(0x03000008, r4._scrie(1536, [(0, bytes((9, 0x7e, 0, 4, 3, 0, 0, 0)))], b'\1\0\0'))
    gol = b(0x03000008, r4._scrie(1536, [], b'\0'))
    E = b''.join(b(0x03000000, b(0x01010108, b'\3\x22\x18' + bytes(24) + bytes((3 if r < 4 else 1,))) + sun + (plin if r == 0 else gol) + gol) for r in range(15))
    return b(0x01050000, b(0x01000308, b'\0' + nume.encode().ljust(16, b'\0') + bytes(8)) + b(0x02000000, b(0x01000008, struct.pack('>HHH', 1, 1, 1)) + b(*clip)) + E)


def set_pa4(d):
    """Un set de Pa4X mic: un ritm și o tobă."""
    os.makedirs(os.path.join(d, 'KEYBOARDSET'))
    for rel, e in (('STYLE/FAVORITE01.STY', pl.Intrare('Sarba de proba', 2, pl.banca_style('FAVORITE01'), 0, 0, 0, 0, 0x06000030, pl.oc31_pack(ritm_pa4('Sarba de proba')))),
                   ('MULTISMP/RAM.KMP', pl.Intrare('', 5, 1, 0, 5, 0, 0, 0x11050018, b'\1\3' + bytes(8)))):
        F = pl.Fisier()
        F.dir_nou, F.intrari = True, [e]
        F.scrie(os.path.join(d, *rel.split('/')))


class ListaMica:
    """ListBox-ul de la sloturi, cu numele de la celelalte liste."""

    def __init__(s, x):
        s.x, s.set_focus, s.item_count, s.rectangle = x, x.set_focus, x.item_count, x.rectangle

    def item(s, i, c=0):
        class R:
            text = staticmethod(lambda: s.x.item_texts()[i])
        return R
    get_item = item

    def alese(s):
        n = s.x.item_count()
        return [i for i in range(n) if s.x.send_message(0x187, i) > 0]       # LB_GETSEL


def kronos_de_proba(cale, din):
    """Memoria unui Kronos întreg, cu sunetele din setul de probă."""
    import kronos_live as kv
    e = ke.Editor(din)
    rec = lambda n, sz: n.encode().ljust(24, b'\0') + bytes(sz - 24)
    o, p, c = e._lista(0), e._off('prog', 'U-A', 0)[0], e._off('combi', 'U-A', 0)[0]
    date = {('lista', ''): bytes(e.d[o:o + 128 * ke.LISTA])}
    for b in kl.PB:
        date['prog', b] = bytes(e.d[p:p + 128 * 4960]) if b == 'U-A' else rec('Init Program', 4960) * 128
    for b in kl.CB:
        date['combi', b] = bytes(e.d[c:c + 128 * 7810]) if b == 'U-A' else rec('Init Combi', 7810) * 128
    open(cale, 'wb').write(kv.construieste({b: False for b in kl.PB}, date))


def proba_live(exe, d):
    """Kronos Live și Ajutorul, cu un Kronos simulat."""
    from pywinauto import Application, keyboard
    pcg, k, ap = os.path.join(d, 'PROBA', 'PROBA.PCG'), os.path.join(d, 'KRONOS.PCG'), os.path.join(d, 'live', 'SynthSetManager')
    kronos_de_proba(k, pcg)
    os.makedirs(ap)
    json.dump(dict(kronos_dirs=[os.path.join(d, 'PROBA')], pa_dirs=[], pa5_dirs=[], kronos_out=d, pa_out=d, pa5_out=d, kronos_set=pcg, pa_set='', pa5_set='', tab=0), open(os.path.join(ap, 'setari.json'), 'w'))
    p = subprocess.Popen([exe, '--fara-actualizare'], env=dict(os.environ, APPDATA=os.path.join(d, 'live'), SSM_FARA_SUNET='1', SSM_KRONOS_PROBA=k))
    T = lambda k, t=.7: (keyboard.send_keys(k, pause=.08), time.sleep(t))
    try:
        w = Application(backend='win32').connect(process=p.pid, timeout=40).window(title_re='.*Synth Set Manager')
        w.wait('visible', 40); time.sleep(20); w.set_focus()          # Kronos-ul simulat se încarcă greu
        titlu = lambda: w.wrapper_object().window_text()
        sb = lambda: ' | '.join(x.window_text() for x in w.descendants(class_name='msctls_statusbar32'))
        viz = lambda c='SysListView32': sorted([x for x in w.descendants(class_name=c) if x.is_visible()], key=lambda x: x.rectangle().top)
        # tabul Global: Spațiu pornește, Control+P pornește tot, Control+Z anulează
        T('%8', 1); g = viz('ListBox')[0]; g.set_focus(); T('{HOME}', .5); print('global:', g.item_texts()[:3]); assert g.item_texts()[0].endswith(': oprit')
        T('{SPACE}', .5); print('spatiu:', sb()); assert sb().startswith('pornit'), sb()
        T('^p', .5); print('ctrl p:', sb()); assert 'Program Change' in sb(), sb()
        T('^z', .5); T('^z', .5); print(titlu()); assert 'nesalvat' not in titlu(), titlu(); T('%1', 1)
        # Control+F: din alt tab sare pe slotul gasit
        T('%8', 1); T('^f', 1); T('tambal', 1); T('{ENTER}', 1.5); l = viz('ListBox')[1]; print('cautare:', viz('ListBox')[0].item_texts()[0], l.selected_indices()); assert list(l.selected_indices()) == [3], l.selected_indices()
        T('%9', 1); print('compara:', [x.window_text() for x in viz('Button')]); assert any('Compar' in x.window_text() for x in viz('Button')); T('%1', 1)
        T('^k', 20); print('live:', titlu(), sb()); assert titlu().startswith('Kronos Live - '), titlu()
        s = ListaMica(viz('ListBox')[1]); s.set_focus(); T('{HOME}'); T('%{DOWN}', 1.5); R = [s.item(i, 0).text() for i in range(3)]; print(R, titlu())
        assert R[:2] == ['0, Acordeon', '1, Vioara'] and 'nesalvat' in titlu()
        T('^s', 5); dl = Application(backend='win32').connect(process=p.pid).window(class_name='#32770'); print([x.window_text() for x in dl.descendants()])
        assert any('Pune și în set' == x.window_text() for x in dl.descendants()); T('{ENTER}', 5)       # Pune și în set
        print(sb(), titlu()); assert 'Salvat în Kronos și în setul' in sb() and 'nesalvat' not in titlu(), sb()
        # timbrele unui combi, cu Enter din banca
        T('%2', 1); c = viz('SysListView32')[0]; c.set_focus(); T('{HOME}'); T('{ENTER}', 1.5)
        dl = Application(backend='win32').connect(process=p.pid).window(title_re='Timbrele din .*'); print('timbre:', dl.window_text(), dl.child_window(class_name='ListBox').item_texts()[:3])
        T('{HOME}'); T('{RIGHT}', .5); print('dreapta:', sb()); assert sb().startswith('1'), sb()
        T('m', .7); print('m:', sb()); assert 'Mut' in sb() or 'Cu sunet' in sb(), sb()
        T('+{RIGHT}', .5); print('shift dreapta:', sb()); assert 'Plus 1' in sb(), sb()
        from pywinauto import findwindows
        T('{F1}', 1.5); M = findwindows.find_windows(title='Ajutor, Timbre'); print('F1 ajutor:', len(M)); assert M; T('{ESC}', .7)
        T('+{F10}', 1); M = findwindows.find_windows(class_name='#32768'); print('meniu Shift F10:', len(M)); assert M; T('{ESC}', .5)
        for _ in range(3): T('^z', .5)
        print('anulat:', sb()); assert 'Anulat' in sb(); T('{ESC}', 1); print(titlu()); assert 'nesalvat' not in titlu(), titlu()
        c.set_focus(); T('{HOME}', 1); T('{F8}', 1.5); dl = Application(backend='win32').connect(process=p.pid).window(title_re='Efectele din .*'); print('efecte:', dl.window_text(), [x.window_text() for x in dl.descendants(class_name='Static')])
        x = dl.descendants(class_name='ListBox')[1]; x.set_focus(); T('{HOME}', .5); T('{RIGHT}', .7); print('efecte dreapta:', x.item_texts()[0], '|', sb()); assert 'Master 1, 5' in sb(), sb()
        T('^z', .7); T('{ESC}', 1); assert 'nesalvat' not in titlu(), titlu()
        c.set_focus(); T('{HOME}', 1); T('{F9}', 1.5); dl = Application(backend='win32').connect(process=p.pid).window(title_re='Ribbon-ul din .*'); print('ribbon:', dl.window_text(), [x.item_texts() for x in dl.descendants(class_name='ListBox')])
        T('{SPACE}', .7); print('ribbon timbru:', sb()); assert 'ribbon' in sb(), sb()
        dl.descendants(class_name='ListBox')[1].set_focus(); T('{HOME}', .5); T('{SPACE}', .7); print('ribbon inaltime:', sb()); assert '2 semitonuri' in sb(), sb()
        T('^z', .7); T('^z', .7); T('{ESC}', 1); assert 'nesalvat' not in titlu(), titlu()
        c.set_focus(); T('{HOME}', .5); T('{F7}', 1.5); T('b', 1.5); M = findwindows.find_windows(title_re='Ribbon-ul din .*'); print('B din timbre:', len(M)); assert M; T('{ESC}', 1); T('{ESC}', 1)
        T('%1', 1)
        # Favorite: Control+D si tasta Q, apoi Q din alt tab; Backspace pune semnul
        l = viz('ListBox')[1]; l.set_focus(); T('{HOME}', .5); T('{DOWN}', .7); T('^d', 1.5); T('^q', 1.5); print('favorit:', sb()); assert 'e la Favorite, pe Ctrl+Q' in sb(), sb()
        T('{BACKSPACE}', .7); print('semn:', sb()); assert 'Semn pus' in sb(), sb()
        T('{HOME}', 1); T('%2', 1); T('^q', 1.5); l = viz('ListBox')[1]; print('sarit la:', l.selected_indices()); assert list(l.selected_indices()) == [1]
        T('{HOME}', 1); T('{BACKSPACE}', 1); assert list(viz('ListBox')[1].selected_indices()) == [1]
        T('%0', 1); print('tab favorite:', viz('ListBox')[0].item_texts()); assert viz('ListBox')[0].item_texts()[0].startswith('Ctrl+Q: '); T('{ESC}', 1); T('{F4}', 1); print('escape din favorite, F4:', sb()); assert 'volum' in sb(), sb()
        T('{BACKSPACE}{BACKSPACE}', 1.5); print('doi backspace:', sb()); assert 'Semn scos' in sb(), sb()
        T('{HOME}', 1); T('{F4}{F4}', 1.5); from pywinauto import findwindows as fw; D = fw.find_windows(class_name='#32770'); print('f4 de doua ori:', len(D)); assert D; T('{ESC}', 1)
        T('^+e', 2.5); from pywinauto import findwindows as fw; M = fw.find_windows(title='Încearcă pe orgă'); print('incearca:', len(M)); assert M; T('{ESC}', 1.5)
        # Control+Shift+W in Kronos Live merge invers: cere numele setului nou de pe calculator
        T('^+w', 1.5); dl = Application(backend='win32').connect(process=p.pid).window(class_name='#32770'); R = [x.window_text() for x in dl.descendants(class_name='Static')]; print('live, ctrl shift w:', R)
        assert any('Din Kronos în calculator' in x for x in R), R; B = [x.window_text() for x in dl.descendants(class_name='Button')]; print('bife:', B); assert 'Setările din Global' in B, B; T('{ESC}', 1)
        T('+{F1}', 1); l = [x for x in viz('ListBox')][0]; print('ajutor:', l.item_texts()); t = viz('Edit')[-1].window_text(); assert t.startswith('Control K intră în Kronos Live'), t[:80]
        T('{ENTER}'); T('{ESC}'); T('{END}'); t = viz('Edit')[-1].window_text(); print(t[:200]); assert 'Tabul Set List-uri, Alt 1' in t
        T('^1', 1); T('^k', 4); print('iesit:', titlu()); assert titlu().startswith('PROBA')
        T('%1', 1); R = viz('ListBox')[1].item_texts()[:2]; print('setul de pe laptop:', R); assert R == ['0, Acordeon', '1, Vioara'], R
        assert not os.path.exists(os.path.join(ap, 'erori.txt')), open(os.path.join(ap, 'erori.txt'), encoding='utf-8').read()
        print('LIVE OK')
    finally:
        p.kill()


def main(exe):
    from pywinauto import Application, keyboard
    from PIL import ImageGrab
    d = tempfile.mkdtemp()
    f = os.path.join(d, 'PROBA')
    os.makedirs(f)
    pcg = os.path.join(f, 'PROBA.PCG')
    set_de_proba(pcg)
    LB = lambda x: ListaMica(x)
    kst = os.path.join(d, 'PROBA5.KST')
    set_pa5(kst)
    set_pa5(os.path.join(d, 'ALTUL.KST'), True)
    pa4 = os.path.join(d, 'PROBA4.SET')
    set_pa4(pa4)
    ap = os.path.join(d, 'appdata', 'SynthSetManager')
    os.makedirs(ap)
    json.dump(dict(kronos_dirs=[d], pa_dirs=[d], kronos_out=d, pa_out=d, kronos_set=pcg, pa_set=pa4, pa5_dirs=[d], pa5_out=d, pa5_set=kst, tab=0), open(os.path.join(ap, 'setari.json'), 'w'))
    env = dict(os.environ, APPDATA=os.path.join(d, 'appdata'), SSM_FARA_SUNET='1')
    if os.path.exists('sunete.sf2'):
        os.makedirs(os.path.join(d, 'appdata', 'SynthSetManager'), exist_ok=True)
        shutil.copy('sunete.sf2', os.path.join(d, 'appdata', 'SynthSetManager'))
    p = subprocess.Popen([exe, '--fara-actualizare'], env=env)
    try:
        app = Application(backend='win32').connect(process=p.pid, timeout=40)
        w = app.window(title_re='.*Synth Set Manager')
        w.wait('visible', 40)
        time.sleep(4)
        titlu = lambda: w.wrapper_object().window_text()
        print('titlu:', titlu())
        assert titlu().startswith('PROBA - '), titlu()
        w.set_focus()
        L = [LB(x) for x in w.descendants(class_name='ListBox') if x.is_visible()]
        assert len(L) == 2, L
        a, s = sorted(L, key=lambda x: x.rectangle().top)
        print('liste:', a.get_item(0).text(), a.item_count(), '|', [s.item(i, 0).text() for i in range(4)])
        assert s.item(0, 0).text() == '0, Vioara', s.item(0, 0).text()
        nume = lambda n=4: [s.item(i, 0).text().split(', ', 1)[1] for i in range(n)]
        s.set_focus()
        time.sleep(.5)
        T = lambda k: (keyboard.send_keys(k, pause=.08), time.sleep(.6))
        T('{HOME}')
        T('%{DOWN}')
        print('dupa Alt+Jos:', nume()); assert nume() == ['Acordeon', 'Vioara', 'Sax', 'Tambal']
        assert 'nesalvat' in titlu()
        T('^x'); T('{END}'); T('{HOME}{DOWN}{DOWN}{DOWN}'); T('^v')
        print('dupa taie si lipeste:', nume()); assert nume() == ['Acordeon', 'Sax', 'Vioara', 'Tambal']
        T('^z'); assert nume() == ['Acordeon', 'Vioara', 'Sax', 'Tambal']
        T('{F2}'); T('^aLautar{ENTER}'); print('redenumit:', nume()); assert 'Lautar' in nume()
        T('12'); time.sleep(1)
        f = s.alese()
        print('dupa 12:', f); assert f == [12], f
        T('{HOME}')
        T('%3')
        B = [x for x in w.descendants(class_name='SysListView32') if x.is_visible()][0]
        B.set_focus(); T('{HOME}'); T('%{DOWN}')
        print('programe:', [B.item(i, 1).text() for i in range(4)]); assert B.item(0, 1).text() == 'Acordeon'
        # numele pe care îl vede cititorul de ecran
        from pywinauto import Desktop
        u = Desktop(backend='uia').window(handle=w.wrapper_object().handle)
        N = [(c.element_info.control_type, c.element_info.name) for c in u.descendants() if c.element_info.control_type in ('List', 'DataGrid', 'ComboBox', 'Button', 'TabItem', 'Tab', 'Edit')]
        print('accesibilitate:', N)
        assert any(t in ('List', 'DataGrid') and n == 'Sunete:' for t, n in N), 'lista nu are nume'
        ImageGrab.grab().save('proba.png')
        T('^k'); time.sleep(1.5); T('^k'); time.sleep(.5)
        sb = lambda: ' | '.join(x.window_text() for x in w.descendants(class_name='msctls_statusbar32'))
        s.set_focus(); T('{HOME}'); print('inainte F5:', sb()); T('{F5}'); time.sleep(1); print('F5:', sb(), [x.window_text() for x in app.windows()])
        T('2'); print('2:', sb())
        try:
            dl = app.window(title='Scala'); print('focus dialog:', dl.has_keyboard_focus() if hasattr(dl, 'has_keyboard_focus') else '?'); dl.set_focus()
        except Exception as x:
            print('dialog?', x)
        T('2'); print('2 bis:', sb()); T('c'); print('c:', sb()); T('{ESC}')
        T('{F6}'); time.sleep(1); T('-'); T('3'); print('F6:', sb()); T('{ESC}')
        print('F5/F6 ok')
        # Trimiterea în Kronos: aici nu e niciun Kronos, deci alege ce trimite și spune că nu-l găsește
        T('^+w'); time.sleep(1); dl = app.window(title='Ce trimit în Kronos'); R = dl.child_window(class_name='ListBox').item_texts(); print('de trimis:', R)
        assert R[0] == 'Doar Vioara' and R[1] == 'Toată banca UA de programe' and 'Toate programele și combi-urile din set' in R and R[-1].startswith('Invers: din Kronos') and R[-2].startswith(('Tot setul', 'Doar setările')), R
        T('{ENTER}'); time.sleep(1.5); print('fara Kronos:', sb()); assert 'Nu găsesc Kronos-ul' in sb()
        assert p.poll() is None and not os.path.exists(os.path.join(ap, 'erori.txt')), 'Ctrl+K a stricat ceva'
        T('^s'); time.sleep(1.5); print('titlu:', titlu()); assert 'nesalvat' not in titlu()
        copie = list(json.load(open(os.path.join(ap, 'setari.json'), encoding='utf-8'))['copii'].values())[0]
        print('copia:', copie)
        assert os.path.normcase(copie) != os.path.normcase(pcg)
        assert ke.Editor(pcg).nume('prog', 'U-A', 0) == 'Vioara', 'setul încărcat s-a schimbat'
        e = ke.Editor(copie)
        sc = [e.scala('prog', 'U-A', k) for k in range(4)]; print('scale U-A 0-3:', sc); assert (12, 2) in sc, 'coma nu s-a pus'
        assert e.nume('prog', 'U-A', 0) == 'Acordeon' and e.timbre('U-A', 0)[0][1:] == ('U-A', 1), 'timbrul n-a urmat programul'
        assert e.slot_tinta(0, 0) == ('prog', 'U-A', 0)
        # Program din WAV-uri: folderul copiat în Explorer, lipit în fereastră
        import wave, math
        fw = os.path.join(d, 'Nai meu'); os.makedirs(fw)
        for n in (55, 62, 69):
            x = wave.open(os.path.join(fw, 'nai %d.wav' % n), 'wb'); x.setparams((1, 2, 44100, 0, 'NONE', ''))
            x.writeframes(b''.join(struct.pack('<h', int(9000 * math.sin(2 * math.pi * 440 * 2 ** ((n - 69) / 12) * i / 44100))) for i in range(30000))); x.close()
        subprocess.run(['powershell', '-NoProfile', '-Command', 'Set-Clipboard -Path "%s"' % fw], check=True)
        w.set_focus(); T('%4'); time.sleep(1); l = next(x for x in w.descendants(class_name='SysListView32') if x.is_visible()); l.set_focus(); T('^n'); time.sleep(1.5)
        dl = app.window(title='Program sau combi din WAV-uri'); T('^v'); time.sleep(3); l = dl.child_window(class_name='SysListView32').wrapper_object()
        R = [(l.item(i, 0).text(), l.item(i, 1).text()) for i in range(l.item_count())]; print('wav:', R, sb()); ImageGrab.grab().save('proba.png'); assert R == [('nai 55', 'Sol 3'), ('nai 62', 'Re 4'), ('nai 69', 'La 4')]
        next(x for x in dl.descendants(class_name='Button') if x.window_text() == 'Fă sunetul').set_focus(); T('{SPACE}'); time.sleep(3); T('{ENTER}'); time.sleep(1); w.set_focus(); T('^s'); time.sleep(2)
        e = ke.Editor(copie); R = next(('U-A', i) for i in range(128) if e.nume('prog', 'U-A', i) == 'Nai meu'); print('wav in set:', R, e.zone(*R), [x for x, _ in e.bucati(0)])
        assert len(e.bucati(e.zone(*R)[0]['ms'])) == 3 and e.nume('prog', 'U-A', 0) == 'Acordeon' and not os.path.exists(pcg[:-4] + '_UserBank.KSC')
        # Ascultă la Kronos: un combi, cântat din litere
        import ctypes
        def fata():
            b = ctypes.create_unicode_buffer(300); ctypes.windll.user32.GetWindowTextW(ctypes.windll.user32.GetForegroundWindow(), b, 300); return b.value
        w.set_focus(); T('%7'); time.sleep(1.5)
        l = [x for x in w.descendants(class_name='SysListView32') if x.is_visible()][-1]
        R = [l.item(i, 0).text() for i in range(l.item_count())]; print('asculta Kronos:', R); assert R and R[0].startswith('U-A 000')
        l.set_focus(); T('{HOME}'); T('{ENTER}'); time.sleep(5); print('fereastra:', fata()); assert 'Synth Set' not in fata()
        T('a'); time.sleep(.6); T('x'); time.sleep(.5); print(sb()); assert 'Octava 5' in sb()
        T('{F5}'); time.sleep(.6); T('c'); time.sleep(.4); print('coma:', sb()); assert 'Comă pornită' in sb(); T('{ESC}'); time.sleep(.5); T('{F3}'); time.sleep(.3); print(sb()); assert 'U-A 000' in sb(); T('{ESC}'); time.sleep(1)
        w.set_focus(); T('^o'); time.sleep(1.5); T('{DOWN}'); T('{DELETE}'); time.sleep(1); T('{ENTER}'); time.sleep(2); T('{ESC}'); time.sleep(.5)
        print('dupa Delete:', os.path.exists(copie), titlu()); assert os.path.exists(copie), 'copia a disparut de pe disc'
        assert os.path.normcase(os.path.abspath(copie)) in json.load(open(os.path.join(ap, 'setari.json'), encoding='utf-8'))['ascunse']
        assert os.path.exists(pcg), 'originalul a disparut'
        assert p.poll() is None and not os.path.exists(os.path.join(ap, 'erori.txt')), open(os.path.join(ap, 'erori.txt'), encoding='utf-8').read()
        # --- Pa5
        w.set_focus(); T('^3'); time.sleep(3); print('Pa5:', titlu()); assert titlu().startswith('PROBA5 - '), titlu()
        viz = lambda: sorted([x for x in w.descendants(class_name='SysListView32') if x.is_visible()], key=lambda x: x.rectangle().top)
        rand = lambda l: [l.item(i, 0).text() for i in range(l.item_count())]
        a, s = viz(); print(rand(a), rand(s)); assert rand(a) == ['1, Nunta, 3 piese'] and rand(s) == ['1, Hora 01', '2, Hora 02', '3, Hora 03']
        s.set_focus(); T('{HOME}'); T('%{DOWN}'); print(rand(s)); assert rand(s) == ['1, Hora 02', '2, Hora 01', '3, Hora 03']
        T('^n'); time.sleep(1); T('Hora{SPACE}14'); T('{ENTER}'); time.sleep(1); print(rand(s), sb()); assert rand(s)[3] == '4, Hora 14'
        T('{F4}'); print('F4:', sb()); assert 'ritmul Ritm, tempo 113' in sb()
        T('{F3}'); print('F3:', sb()); assert 'pagina 1, butonul 4' in sb()
        T('{DELETE}'); assert len(rand(s)) == 3; T('^z'); assert len(rand(s)) == 4
        N = [(c.element_info.control_type, c.element_info.name) for c in u.descendants() if c.element_info.control_type in ('List', 'DataGrid', 'TabItem')]
        print('accesibilitate Pa5:', N); assert any(n == 'Piese:' for _, n in N) and [n for t, n in N if t == 'TabItem'][-5:] == ['Kronos', 'Pa4', 'Pa5', 'Ajutor', 'Setări']
        for k, nume in (('%2', 'Tambal'), ('%3', 'Acordeon')):
            T(k); time.sleep(.7); l, = viz(); l.set_focus(); T('{HOME}'); T('{ENTER}'); time.sleep(1); T(nume); T('{ENTER}'); time.sleep(1)
            print(k, rand(l)); assert rand(l)[0] == '1, ' + nume
        # Adu din alt set, apoi o piesă din ritmul adus
        T('%4'); time.sleep(1); assert next(x for x in w.descendants(class_name='ComboBox') if x.is_visible()).window_text().startswith('ALTUL')
        b = lambda n: next(x for x in w.descendants(class_name='Button') if x.is_visible() and x.window_text() == n)
        b('Deschide setul ales').set_focus(); T('{SPACE}'); time.sleep(3); l, = viz(); print('ritmuri:', [(l.item(i, 0).text(), l.item(i, 1).text()) for i in range(l.item_count())])
        assert (l.item(0, 0).text(), l.item(0, 1).text()) == ('01.Hora mare', '0,3 MB')
        l.set_focus(); T('{HOME}'); T('{SPACE}'); print('bifat:', sb()); assert 'Total 0,3 MB' in sb()
        b('Adu în setul deschis').set_focus(); T('{SPACE}'); time.sleep(3); ImageGrab.grab().save('proba.png'); T('{ESC}'); time.sleep(1)
        T('%1'); time.sleep(1); a, s = viz(); s.set_focus(); T('^r'); time.sleep(1); T('Hora'); T('{ENTER}'); time.sleep(1); T('^aHora{SPACE}mea'); T('{ENTER}'); time.sleep(1.5)
        print(rand(s), sb()); assert rand(s)[-1] == '5, Hora mea'
        T('{END}'); T('{F4}'); print(sb()); assert 'ritmul 01.Hora mare, tempo 120' in sb()
        # STS-uri: ritmul, STS 2, performance-ul; întreabă și de piesa făcută din ritm
        T('%6'); time.sleep(1); a, s = viz(); print('STS:', rand(a), rand(s)); assert rand(a) == ['1, 01.Hora mare'] and rand(s) == ['1, STS 1', '2, STS 2', '3, STS 3', '4, STS 4']
        a.set_focus(); T('{HOME}'); T('{ENTER}'); T('{HOME}{DOWN}'); T('{ENTER}'); time.sleep(1); T('Acord'); T('{ENTER}'); time.sleep(1); ImageGrab.grab().save('proba.png'); T('{ENTER}'); time.sleep(1.5)
        print('STS dupa:', rand(s), sb()); assert rand(s)[1] == '2, Acordeon' and 'STS 2, Acordeon' in sb()
        T('%7'); time.sleep(1); a, s = viz(); print('foldere:', rand(a), rand(s)); assert rand(a) == ['fără buton, HORE, un performance'] and rand(s) == ['Acordeon']
        a.set_focus(); T('{HOME}'); T('^b'); time.sleep(1); print(rand(a), sb()); assert rand(a) == ['Piano, HORE, un performance']
        # Ascultă: ritmul pornește (sunetul merge în gol, pe server nu sunt boxe)
        T('%8'); time.sleep(1); s = viz()[-1]; print('asculta:', rand(s)); assert rand(s) == ['1, 01.Hora mare']
        s.set_focus(); T('{HOME}'); T('{ENTER}'); time.sleep(6)
        import ctypes
        def titlu():
            b = ctypes.create_unicode_buffer(300); ctypes.windll.user32.GetWindowTextW(ctypes.windll.user32.GetForegroundWindow(), b, 300); return b.value
        print(titlu()); assert '01.Hora mare, tempo 120' in titlu()
        T('{SPACE}'); time.sleep(2); print(titlu(), sb()); assert titlu() == '01.Hora mare, cântă'
        T('3'); time.sleep(.5); print(sb()); assert 'Mi major' in sb()
        T('a'); time.sleep(.6); T('x'); time.sleep(.5); print(sb()); assert 'Octava 5' in sb()
        ImageGrab.grab().save('proba.png'); T('{SPACE}'); time.sleep(1); print(titlu()); assert titlu() == '01.Hora mare, oprit'
        T('{ESC}'); time.sleep(1)
        # Schimbă ritmul: pe Drum scot bătaia de pe primul pas și pun una tare pe al doilea
        w.set_focus(); T('%9'); time.sleep(1.5); r, e, q = viz(); print('schimbă:', rand(r), rand(e)[:5], rand(q)); assert rand(r) == ['1, 01.Hora mare'] and rand(e)[0].startswith('Variațiunea 1, ') and rand(e)[4] == 'Intro 1, nu există'
        assert rand(q)[1].startswith('Drum, 2 note')
        r.set_focus(); T('{ENTER}'); T('{HOME}'); T('{ENTER}'); T('{HOME}{DOWN}'); T('{ENTER}'); time.sleep(1); T('nota{SPACE}36'); T('{ENTER}'); time.sleep(1); T('{ENTER}'); time.sleep(1)
        T('{SPACE}'); T('{DOWN}'); T('3'); ImageGrab.grab().save('proba.png'); T('{ENTER}'); time.sleep(1.5); print(rand(q)[1], '|', sb()); assert 'o bătaie' in sb()
        e.set_focus(); T('{HOME}'); T('^c'); T('{DOWN 4}'); T('^v'); time.sleep(1); print(rand(e)[4], sb()); assert rand(e)[4].startswith('Intro 1, ') and 'nu există' not in rand(e)[4]
        T('%5'); time.sleep(1); T('^s'); time.sleep(1.5); print('titlu:', titlu()); assert 'nesalvat' not in titlu()
        c5 = json.load(open(os.path.join(ap, 'setari.json'), encoding='utf-8'))['pa5_set']; print('copia Pa5:', c5)
        x = pa5_edit.Editor(c5); assert x.lista(0) == ['Hora 02', 'Hora 01', 'Hora 03', 'Hora 14', 'Hora mea'] and p5.nume_cale(x.m['pref'][0]) == 'Acordeon' and p5.nume_cale(x.m['matrix'][0][1][0]) == 'Tambal' and not x.verifica() and x.sunete().total() > 300000 and x.sunete_din('STYLE/HORE/01.Hora mare.stg') == {('USERDK01', 5)}
        import pa5_ritm as pr
        q = pr.Ritm(x.octeti('STYLE/HORE/01.Hora mare.stg')); print('ritm salvat:', pr.note(q.pdc(0, 'Drum')), sorted(q.r.roluri))
        assert [n[:3] for n in sorted(pr.note(q.pdc(0, 'Drum'))) if n[1] == 36] == [[96, 36, 120]] and pr.note(q.pdc(4, 'Drum')) == pr.note(q.pdc(0, 'Drum'))
        print('STS salvate:', x.sts('style', 'STYLE/HORE/01.Hora mare.stg'), x.sts('piesa', 'Hora mea'))
        assert x.sts('style', 'STYLE/HORE/01.Hora mare.stg') == x.sts('piesa', 'Hora mea') == ['STS 1', 'Acordeon', 'STS 3', 'STS 4']
        assert os.listdir(os.path.join(c5, 'KEYBOARDSET')) == ['Local01'] and x.foldere()[0][:2] == ('Piano', 'HORE') and '\\Local01\\' in x.m['pref'][0]
        assert pa5_edit.Editor(kst).lista(0) == ['Hora 01', 'Hora 02', 'Hora 03'], 'setul Pa5 încărcat s-a schimbat'
        assert glob.glob(os.path.join(os.path.dirname(os.path.abspath(sys.argv[1])), '**', '*portaudio*.dll'), recursive=True), 'lipsește PortAudio'
        # Pa4: același tab, pe un set de Pa4X
        T('^2'); time.sleep(2); T('%0'); time.sleep(1.5); r, e, q = viz(); print('schimbă Pa4:', titlu(), rand(r), rand(e)[:5], rand(q)); assert rand(r) == ['1, Sarba de proba'] and rand(e)[4] == 'Intro 1, gol' and rand(q)[0].startswith('Drum, 2 note')
        r.set_focus(); T('{HOME}'); T('{ENTER}'); T('{HOME}'); T('{ENTER}'); T('{HOME}'); T('{ENTER}'); time.sleep(1); T('nota{SPACE}36'); T('{ENTER}'); time.sleep(1); T('{ENTER}'); time.sleep(1)
        T('{SPACE}'); T('{DOWN}'); T('3'); T('{ENTER}'); time.sleep(1.5); print(rand(q)[0], '|', sb()); assert 'o bătaie' in sb()
        e.set_focus(); T('{HOME}'); T('^c'); T('{DOWN 4}'); T('^v'); time.sleep(1); print(rand(e)[4], sb()); assert rand(e)[4] == 'Intro 1, o măsură'
        T('^s'); time.sleep(1.5); c4 = json.load(open(os.path.join(ap, 'setari.json'), encoding='utf-8'))['pa_set']; q = pa_edit.Editor(c4).ritm('FAVORITE01', 0); print('ritm Pa4 salvat:', c4, r4.note(q.pdc(0, 'Drum')))
        assert sorted(n[:3] for n in r4.note(q.pdc(0, 'Drum'))) == [[96, 36, 120], [768, 42, 90]] and r4.note(q.pdc(4, 'Drum')) == r4.note(q.pdc(0, 'Drum'))
        T('%9'); time.sleep(1); T('^4'); time.sleep(1); ImageGrab.grab().save('proba.png')
        assert p.poll() is None and not os.path.exists(os.path.join(ap, 'erori.txt')), open(os.path.join(ap, 'erori.txt'), encoding='utf-8').read()
        w.close(); time.sleep(2)
        p.kill()
        proba_live(exe, d)
        __import__('proba_ecran').main(exe)
        print('PROBA OK')
    except BaseException:
        ImageGrab.grab().save('proba.png')
        er = os.path.join(ap, 'erori.txt')
        if os.path.exists(er):
            print(open(er, encoding='utf-8').read())
        raise
    finally:
        p.kill()


if __name__ == '__main__':
    if len(sys.argv) > 1:
        main(os.path.abspath(sys.argv[1]))
    else:
        d = os.path.join(tempfile.mkdtemp(), 'P'); os.makedirs(d); set_de_proba(os.path.join(d, 'P.PCG'))
        e = ke.Editor(os.path.join(d, 'P.PCG')); print(e.randuri('prog', 'U-A')[:5], e.sloturi(0)[:5], e.liste()[:2], e.timbre('U-A', 1))
