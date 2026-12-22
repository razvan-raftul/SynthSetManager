"""Proba din build, pe Windows: face un set Kronos de jucărie, pornește exe-ul și îl folosește de la tastatură."""
import json, os, struct, subprocess, sys, tempfile, time
import kronos_edit as ke, kronos_lib as kl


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
    open(cale, 'wb').write(bytes(0x1c) + sls + prg + cmb)
    open(cale[:-4] + '.KSC', 'w').write('#KORG Script Version 1.0\n#uuid:3ad125d1-233d-462d-b22c-cdac25dda30c\n')


def main(exe):
    from pywinauto import Application, keyboard
    from PIL import ImageGrab
    d = tempfile.mkdtemp()
    f = os.path.join(d, 'PROBA')
    os.makedirs(f)
    pcg = os.path.join(f, 'PROBA.PCG')
    set_de_proba(pcg)
    ap = os.path.join(d, 'appdata', 'SynthSetManager')
    os.makedirs(ap)
    json.dump(dict(kronos_dirs=[d], pa_dirs=[], kronos_out=d, pa_out=d, kronos_set=pcg, pa_set='', tab=0), open(os.path.join(ap, 'setari.json'), 'w'))
    env = dict(os.environ, APPDATA=os.path.join(d, 'appdata'))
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
        L = [x for x in w.descendants(class_name='SysListView32') if x.is_visible()]
        assert len(L) == 2, L
        a, s = sorted(L, key=lambda x: x.rectangle().top)
        print('liste:', a.get_item(0).text(), a.item_count(), '|', [s.item(i, 0).text() for i in range(4)])
        assert s.item(0, 0).text() == '000, Vioara', s.item(0, 0).text()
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
        f = [i for i in range(s.item_count()) if s.get_item(i).is_selected()]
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
        w.set_focus(); T('^o'); time.sleep(1.5); T('{DOWN}'); T('{DELETE}'); time.sleep(1); T('{ENTER}'); time.sleep(2); T('{ESC}'); time.sleep(.5)
        print('dupa Delete:', os.path.exists(copie), titlu()); assert os.path.exists(copie), 'copia a disparut de pe disc'
        assert os.path.normcase(os.path.abspath(copie)) in json.load(open(os.path.join(ap, 'setari.json'), encoding='utf-8'))['ascunse']
        assert os.path.exists(pcg), 'originalul a disparut'
        assert p.poll() is None and not os.path.exists(os.path.join(ap, 'erori.txt')), open(os.path.join(ap, 'erori.txt'), encoding='utf-8').read()
        w.close(); time.sleep(2)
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
