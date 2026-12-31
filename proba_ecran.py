"""Proba din build pentru Ctrl+R, pe Windows: un Kronos simulat pe calculatorul de probă (ecrane desenate aici), iar aplicația e folosită de la tastatură."""
import json, os, socket, struct, subprocess, sys, tempfile, threading, time
import numpy as np

T = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'kas', 'litere.json'), encoding='utf-8'))


def _forme():
    """Un singur set de litere: cele subțiri, înalte de 7–9 rânduri."""
    F = {}
    for f, c in T.items():
        w, r = f.split(':')
        F.setdefault(c, []).append((int(w), [int(x, 16) for x in r.split(',')]))
    return F


F = _forme()


def scrie(img, x, y, text, cul):
    for c in text:
        if c == ' ':
            x += 5
            continue
        L = F['\x01'] if c in 'Il' and '\x01' in F else F[c]
        w, r = min(L, key=lambda f: abs(len(f[1]) - (9 if c.isupper() or c.isdigit() or c in 'bdfhklt' else 7)))
        jos = y + 9 + (2 if c in 'gpqy' else 0)
        for k, v in enumerate(r):
            for b in range(w):
                if v >> (w - 1 - b) & 1:
                    img[jos - len(r) + k, x + b] = cul
        x += w + 2


def ecran(titlu, randuri, file, deschisa):
    i = np.full((600, 800), 1, np.uint8)
    i[:24] = 2
    scrie(i, 7, 7, titlu, 0)
    for k, t in enumerate(randuri):
        scrie(i, 40, 60 + 30 * k, t, 0)
    for k, t in enumerate(file):
        i[558:598, 10 + k * 130:130 + k * 130] = 4 if k == deschisa else 3
        scrie(i, 20 + k * 130, 572, t, 0)
    return i


class Kronos:
    def __init__(s):
        s.pal = np.zeros((256, 3), np.uint8)
        s.pal[:6] = [(0, 0, 0), (255, 255, 255), (166, 187, 211), (130, 160, 200), (225, 232, 240), (153, 0, 0)]
        s.unu = ecran('PROGRAM P0:Play', ['Bank INT', 'Tempo 120', 'Octave 5'], ['Play', 'Filter', 'KARMA'], 0)
        s.doi = ecran('PROGRAM P7:KARMA', ['GE Setup', 'Random'], ['Play', 'Filter', 'KARMA'], 2)
        s.img, s.log = s.unu.copy(), []
        s.a, s.b = socket.create_server(('127.0.0.1', 7373)), socket.create_server(('127.0.0.1', 7374))
        threading.Thread(target=s.video, daemon=True).start()
        threading.Thread(target=s.comenzi, daemon=True).start()

    def video(s):
        while True:
            c, _ = s.a.accept()
            threading.Thread(target=s.un_ecran, args=(c,), daemon=True).start()

    def un_ecran(s, c):
        if True:
            h = c.recv(9)
            u = c.recv(h[7] + h[8])
            if u != b'kronosparola':
                c.sendall(b'KSCR\1')
                c.close()
                return
            c.sendall(b'KSCR\0' + struct.pack('<HHBBBB', 800, 600, 0, 8, 1, 0) + s.pal.tobytes())
            v = None
            try:
                while True:
                    i = s.img.copy()
                    if v is None or (i != v).any():
                        c.sendall(struct.pack('<IBHHHH', 9 + 480000, 0, 0, 0, 800, 600) + i.tobytes())
                        v = i
                    time.sleep(.06)
            except OSError:
                pass

    def comenzi(s):
        while True:
            c, _ = s.b.accept()
            threading.Thread(target=s.una, args=(c,), daemon=True).start()

    def una(s, c):
        for l in c.makefile('rb'):
            t = l.decode().strip()
            if t == 'CTRL_PERSIST':
                continue
            s.log.append(t)
            if t.startswith('TOUCH') and 270 <= int(t.split()[1]) <= 390 and int(t.split()[2]) > 556:
                s.img = s.doi.copy()
            elif t == 'BTN 2':
                s.img = s.unu.copy()
            elif t == 'BTN 51':
                i = s.img.copy()
                i[85:105, 30:300] = 1
                scrie(i, 40, 90, 'Tempo 121', 0)
                s.img = i
            c.sendall(b'OK\n')


def main(exe):
    from pywinauto import Application, keyboard
    K = Kronos()
    d = tempfile.mkdtemp()
    ap = os.path.join(d, 'KronosAccessibleScreen')
    os.makedirs(ap)
    json.dump(dict(adresa='127.0.0.1', nume='', parola=''), open(os.path.join(ap, 'setari.json'), 'w'))
    er = os.path.join(d, 'SynthSetManager', 'erori.txt')
    p = subprocess.Popen([exe, '--fara-actualizare'], env=dict(os.environ, APPDATA=d, SSM_FARA_SUNET='1'))
    T = lambda k, t=.7: (keyboard.send_keys(k, pause=.05), time.sleep(t))
    try:
        app = Application(backend='win32').connect(process=p.pid, timeout=40)
        m = app.window(title_re='.*Synth Set Manager')
        m.wait('visible', 40); time.sleep(4); m.set_focus()
        T('^1', 1); T('^r', 2.5)
        w = app.window(title='Kronos Accessible Screen')
        w.wait('visible', 15)
        viz = lambda c: [x for x in w.descendants(class_name=c) if x.is_visible()]
        sb = lambda: ' | '.join(x.window_text() for x in w.descendants(class_name='msctls_statusbar32'))
        print('ecran, ctrl r:', sb()); assert 'enabled' in sb(), sb()
        T('kronos{TAB}parola')
        next(x for x in viz('Button') if x.window_text() == 'Leagă').set_focus()
        T('{SPACE}', 5)
        l = viz('ListBox')[0]; print('ecran:', l.item_texts()); assert l.item_texts()[0] == 'PROGRAM P0:Play' and 'Tempo 120' in l.item_texts(), l.item_texts()
        T('{+}', 2.5); print('plus:', sb()); assert 'Tempo 121' in sb(), sb()
        T('^p', 1.5); T('{DOWN}{DOWN}{ENTER}', 3); print('ctrl p:', sb()); assert sb().startswith('PROGRAM P7:KARMA'), sb()
        T('{F3}', 3); print('f3:', sb()); assert sb().startswith('PROGRAM P0:Play'), sb()
        T('^2', 1); c = viz('ComboBox'); print('butoane:', len(c), viz('ListBox')[0].item_texts())
        N = [(x.element_info.control_type, x.element_info.name) for x in __import__('pywinauto').Desktop(backend='uia').window(handle=w.wrapper_object().handle).descendants() if x.element_info.control_type in ('ComboBox', 'List')]
        print(N); assert any('Bănci' in n for _, n in N), N
        K.log.clear(); T('{DOWN}'); T('{ENTER}', 1); assert K.log == ['BTN 25'], K.log
        T('{END}'); T('{ENTER}', 1); assert K.log[1:] == ['BTN_DOWN 30', 'BTN_DOWN 37', 'BTN_UP 37', 'BTN_UP 30'], K.log
        K.log.clear(); T('5', .5); T('{+}', .5); T('-', .5); T('.', .5); T('^{ENTER}', .5); T('{ESC}', .5); print(K.log); assert K.log == ['BTN 16', 'BTN 51', 'BTN 52', 'BTN 22', 'BTN 23', 'BTN 8'], K.log
        T('{TAB}'); T('{HOME}{DOWN}{DOWN}{DOWN}{DOWN}'); K.log.clear(); T('{ENTER}', 1); print(sb(), K.log); assert K.log == ['BTN 43'] and 'apăsat' in sb(), (sb(), K.log)
        K.log.clear(); T('7', .5); T('{TAB}'); T('{END}'); T('{ENTER}', 1); assert K.log == ['BTN 18', 'BTN 73'], K.log
        T('{F3}', 3); T('^1', 1)
        T('^r', 2); r = [x.window_text() for x in app.windows() if x.is_visible()]; print('inapoi:', r); assert any('Synth Set Manager' in x for x in r) and 'Kronos Accessible Screen' not in r, r
        T('^r', 2.5); print('iar:', sb()); assert 'enabled. PROGRAM P0:Play' in sb(), sb()
        T('%{F4}', 2); assert p.poll() is None; r = [x.window_text() for x in app.windows() if x.is_visible()]; assert any('Synth Set Manager' in x for x in r), r
        x = json.load(open(os.path.join(ap, 'setari.json'), encoding='utf-8')); assert x['parola'] and 'parola' not in x['parola'], 'parola nu e criptata'
        T('%{F4}', 4); assert p.poll() is not None, 'nu s-a inchis'
        assert not os.path.exists(er), 'erori'
        print('ECRAN OK')
    except BaseException:
        if os.path.exists(er):
            print(open(er, encoding='utf-8').read())
        raise
    finally:
        p.kill()
