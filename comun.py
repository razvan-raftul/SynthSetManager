"""Lucruri folosite în toată aplicația: setările, vorbirea prin NVDA, listele, ferestrele mici și lucrările în fundal."""
import ctypes, json, os, re, shutil, sys, tempfile, threading, time, traceback
import wx

AICI = getattr(sys, '_MEIPASS', os.path.dirname(os.path.abspath(__file__)))
DATE = os.path.join(os.environ.get('APPDATA', os.path.expanduser('~')), 'SynthSetManager')
SETARI_F = os.path.join(DATE, 'setari.json')
TITLU = 'Synth Set Manager'


def versiune():
    try:
        return open(os.path.join(AICI, 'versiune.txt'), encoding='utf-8').read().strip()
    except OSError:
        return '0.0.0'


def documente():
    try:
        b = ctypes.create_unicode_buffer(260)
        ctypes.windll.shell32.SHGetFolderPathW(None, 5, None, 0, b)
        if b.value:
            return b.value
    except Exception:
        pass
    return os.path.join(os.path.expanduser('~'), 'Documents')


def lucru(fel):
    """Folderul unde stau copiile de lucru; seturile încărcate de altundeva nu se modifică niciodată."""
    p = os.path.join(documente(), 'Synth Set Manager', {'kronos': 'Kronos', 'pa': 'Seria Pa', 'pa5': 'Pa5'}[fel])
    os.makedirs(p, exist_ok=True)
    return p


def in_lucru(fel, cale):
    a, b = os.path.normcase(os.path.abspath(cale)), os.path.normcase(os.path.abspath(lucru(fel)))
    return a == b or a.startswith(b + os.sep)


def la_cos(cale):
    """Trimite fișierul sau folderul în Coșul de reciclare (se poate recupera)."""
    if sys.platform != 'win32':
        shutil.rmtree(cale) if os.path.isdir(cale) else os.remove(cale)
        return
    from ctypes import wintypes

    class SH(ctypes.Structure):
        _fields_ = [('hwnd', wintypes.HWND), ('wFunc', wintypes.UINT), ('pFrom', wintypes.LPCWSTR), ('pTo', wintypes.LPCWSTR),
                    ('fFlags', ctypes.c_ushort), ('fAnyOperationsAborted', wintypes.BOOL), ('hNameMappings', ctypes.c_void_p),
                    ('lpszProgressTitle', wintypes.LPCWSTR)]
    op = SH(None, 3, os.path.abspath(cale) + '\0', None, 0x40 | 0x10 | 0x400 | 0x04, False, None, None)  # DELETE, ALLOWUNDO, NOCONFIRMATION, NOERRORUI, SILENT
    r = ctypes.windll.shell32.SHFileOperationW(ctypes.byref(op))
    if r or op.fAnyOperationsAborted or os.path.exists(cale):
        raise OSError('Nu am putut muta setul în Coșul de reciclare (cod %d).' % r)


def _implicite():
    l = os.path.join(documente(), 'Claude working')
    k, p = os.path.join(l, 'Kronos'), os.path.join(l, 'Korg Pa Manager')
    if not os.path.isdir(l):        # alt calculator: seturile noi merg în Documente
        k = p = documente()
        return dict(kronos_dirs=[], pa_dirs=[], kronos_out=k, pa_out=p, kronos_set='', pa_set='',
                    nume_in_liste=True, sw_octava=False, banca_timbre='U-D', tab=0)
    return dict(kronos_dirs=[k], pa_dirs=[p], kronos_out=k, pa_out=p, kronos_set='', pa_set='',
                nume_in_liste=True, sw_octava=True, banca_timbre='U-D', tab=0)


def _implicite5():
    d = os.path.join(documente(), 'Claude working', 'Synth Set Manager', 'SETS')
    return dict(pa5_dirs=[d] if os.path.isdir(d) else [], pa5_out=documente(), pa5_set='')


SETARI = _implicite()
SETARI.update(_implicite5())
try:
    SETARI.update(json.load(open(SETARI_F, encoding='utf-8')))
except Exception:
    pass


def scrie_setari():
    try:
        os.makedirs(DATE, exist_ok=True)
        with open(SETARI_F, 'w', encoding='utf-8') as f:
            json.dump(SETARI, f, ensure_ascii=False, indent=1)
    except OSError:
        pass


def noteaza_eroarea(text=None):
    try:
        os.makedirs(DATE, exist_ok=True)
        with open(os.path.join(DATE, 'erori.txt'), 'a', encoding='utf-8') as f:
            f.write(time.strftime('%Y-%m-%d %H:%M ') + versiune() + '\n' + (text or traceback.format_exc()) + '\n')
    except OSError:
        pass


# ----------------------------------------------------------------------------- vorbirea

_dll = None


def vorbeste(text):
    """NVDA spune textul (dacă rulează)."""
    global _dll
    if sys.platform != 'win32' or not text:
        return
    try:
        if _dll is None:
            _dll = ctypes.windll.LoadLibrary(os.path.join(AICI, 'nvdaControllerClient.dll'))
        if _dll.nvdaController_testIfRunning() == 0:
            _dll.nvdaController_speakText(ctypes.c_wchar_p(text))
    except Exception:
        pass


def taci_nvda():
    """Oprește ce spune NVDA acum."""
    if sys.platform == 'win32' and _dll:
        try:
            _dll.nvdaController_cancelSpeech()
        except Exception:
            pass


def spune(text):
    """Scrie în bara de stare și spune prin NVDA."""
    f = next((w for w in wx.GetTopLevelWindows() if hasattr(w, 'stare')), None) if wx.GetApp() else None    # și când e deschisă o fereastră mică
    if f:
        f.SetStatusText(text)
    vorbeste(text)


def eroare(parinte, e):
    if not isinstance(e, (ValueError, OSError)):
        noteaza_eroarea()
    wx.MessageBox(str(e) or e.__class__.__name__, TITLU, wx.OK | wx.ICON_ERROR, parinte)


def anunt(parinte, text):
    """O veste care trebuie auzită sigur: fereastră cu OK, nu doar vorbă pe care NVDA o poate acoperi."""
    wx.MessageBox(text, TITLU, wx.OK | wx.ICON_INFORMATION, parinte)


def intreaba(parinte, text, da='Da', nu='Nu', renunta=False):
    """True, False sau None (renunță)."""
    d = wx.MessageDialog(parinte, text, TITLU, (wx.YES_NO | wx.CANCEL if renunta else wx.YES_NO) | wx.ICON_QUESTION)
    if renunta:
        d.SetYesNoCancelLabels(da, nu, 'Renunță')
    else:
        d.SetYesNoLabels(da, nu)
    r = d.ShowModal()
    d.Destroy()
    return {wx.ID_YES: True, wx.ID_NO: False}.get(r)


def cere_text(parinte, eticheta, val=''):
    d = wx.TextEntryDialog(parinte, eticheta, TITLU, val)
    r = d.GetValue().strip() if d.ShowModal() == wx.ID_OK else None
    d.Destroy()
    return r


def alege_din(parinte, titlu, L):
    """Numărul rândului ales din listă, sau None."""
    d = wx.SingleChoiceDialog(parinte, titlu + ':', titlu, L)
    d.SetSelection(0)
    r = d.GetSelection() if d.ShowModal() == wx.ID_OK else None
    d.Destroy()
    return r


def cere_numar(parinte, eticheta, val, mic, mare):
    t = cere_text(parinte, '%s, de la %d la %d' % (eticheta, mic, mare), str(val))
    if t is None:
        return None
    if not t.isdigit() or not mic <= int(t) <= mare:
        raise ValueError('Scrie un număr de la %d la %d.' % (mic, mare))
    return int(t)


def nume_folder(t):
    for c in '<>:"/\\|?*':
        t = t.replace(c, ' ')
    return t.strip(' .')


# ----------------------------------------------------------------------------- lucrări în fundal

def lucreaza(parinte, titlu, functie, oprire=None):
    """Rulează functie(progres) în fundal, cu bara de progres (NVDA face bipurile ei). Întoarce rezultatul sau ridică eroarea."""
    d = wx.Dialog(parinte, title=titlu, style=wx.CAPTION)
    if oprire is not None:          # Escape: oprire['da'] = True, funcția se oprește singură
        d.Bind(wx.EVT_CHAR_HOOK, lambda e: oprire.update(da=True) if e.GetKeyCode() == wx.WXK_ESCAPE else e.Skip())
    g = wx.Gauge(d, range=100, size=(360, 22))
    b = wx.BoxSizer(wx.VERTICAL)
    b.Add(g, 0, wx.ALL, 16)
    d.SetSizerAndFit(b)
    d.CentreOnParent()
    stare = dict(p=0, rez=None, er=None, gata=False)

    def progres(p, m=None):
        stare['p'] = max(stare['p'], min(100, int(p)))

    def run():
        try:
            stare['rez'] = functie(progres)
        except BaseException as e:
            stare['er'] = e
            stare['tb'] = traceback.format_exc()
        stare['gata'] = True

    t = wx.Timer(d)

    def tic(_):
        if g.GetValue() != stare['p']:
            g.SetValue(stare['p'])
        if stare['gata']:
            t.Stop()
            d.EndModal(wx.ID_OK)
    d.Bind(wx.EVT_TIMER, tic, t)
    d.Bind(wx.EVT_CLOSE, lambda e: None)
    threading.Thread(target=run, daemon=True).start()
    t.Start(60)
    d.ShowModal()
    d.Destroy()
    if stare['er'] is not None:
        if not isinstance(stare['er'], (ValueError, OSError)):
            noteaza_eroarea(stare['tb'])
        raise stare['er']
    return stare['rez']


# ----------------------------------------------------------------------------- ascultare

_wav = [None, 0]


def asculta(octeti):
    if sys.platform != 'win32':
        return
    import winsound
    winsound.PlaySound(None, 0)
    _wav[1] = 1 - _wav[1]
    p = os.path.join(tempfile.gettempdir(), 'synthset-%d.wav' % _wav[1])
    with open(p, 'wb') as f:
        f.write(octeti)
    winsound.PlaySound(p, winsound.SND_FILENAME | winsound.SND_ASYNC)


def bip(hz=2000):
    """Un bip scurt, prin placa de sunet a laptopului."""
    if sys.platform != 'win32' or os.environ.get('SSM_FARA_SUNET'):
        return
    import math, struct, wave, winsound
    p = os.path.join(tempfile.gettempdir(), 'synthset-bip%d.wav' % hz)
    if not os.path.exists(p):
        n = 44100 * 45 // 1000
        with wave.open(p, 'wb') as w:
            w.setnchannels(1); w.setsampwidth(2); w.setframerate(44100)
            w.writeframes(b''.join(struct.pack('<h', int(9000 * min(1, k / 90, (n - k) / 400) * math.sin(k * 2 * math.pi * hz / 44100))) for k in range(n)))
    try:
        winsound.PlaySound(p, winsound.SND_FILENAME | winsound.SND_ASYNC)
    except RuntimeError:
        pass


def taci():
    if sys.platform == 'win32':
        import winsound
        winsound.PlaySound(None, 0)


# ----------------------------------------------------------------------------- liste

class Lista(wx.ListCtrl):
    """Lista nativă Windows, cu coloane; NVDA citește tot rândul."""

    def __init__(s, parinte, coloane, multi=True, bife=False):
        super().__init__(parinte, style=wx.LC_REPORT | (0 if multi else wx.LC_SINGLE_SEL))
        s.coloane = coloane
        for k, (n, w) in enumerate(coloane):
            s.InsertColumn(k, n, width=w)
        if bife:
            s.EnableCheckBoxes(True)
        s._cifre, s._ceas = '', None
        s.Bind(wx.EVT_CHAR, s._car)

    def _car(s, e):
        """Scrii un număr (2, 11, 127) și sari la rândul cu numărul acela."""
        k = e.GetUnicodeKey()
        if e.GetModifiers() or not (48 <= k <= 57):
            e.Skip()
            return
        s._cifre += chr(k)
        if s._ceas:
            s._ceas.Stop()
        s._ceas = wx.CallLater(800, s._gata_cifre)
        if not s._sari(s._cifre) and len(s._cifre) > 1:      # 1 apoi 9 cu slotul 19 inexistent: încep alt număr
            s._cifre = chr(k)
            s._sari(s._cifre)

    def _gata_cifre(s):
        s._cifre = ''

    def _sari(s, n):
        """Sare imediat, la fiecare cifră: 1 merge la 1, apoi 12 la 12."""
        tinta = int(n)
        for i in range(s.GetItemCount()):
            m = re.search(r'(\d+)\D*$', s.GetItemText(i, 0).split(',')[0])
            if m and int(m.group(1)) == tinta:
                s.alege([i], i)
                return True
        if len(n) == 1:
            spune('Nu există %s' % n)
        return False

    def pune(s, randuri, focus=None, sel=None):
        """Schimbă doar ce e diferit, ca să nu se piardă locul."""
        f = s.GetFocusedItem() if focus is None else focus
        s.Freeze()
        n = s.GetItemCount()
        for i, r in enumerate(randuri):
            if i >= n:
                s.InsertItem(i, r[0])
            for c in range(len(s.coloane)):
                t = r[c] if c < len(r) else ''
                if s.GetItemText(i, c) != t:
                    s.SetItem(i, c, t)
        for i in range(n - 1, len(randuri) - 1, -1):
            s.DeleteItem(i)
        s.Thaw()
        if randuri:
            f = max(0, min(f, len(randuri) - 1))
            s.alege(sel if sel else [f], f)

    def alese(s):
        out, i = [], s.GetFirstSelected()
        while i >= 0:
            out.append(i)
            i = s.GetNextSelected(i)
        return out or ([s.GetFocusedItem()] if s.GetFocusedItem() >= 0 else [])

    def alege(s, L, focus=None):
        L = [i for i in L if 0 <= i < s.GetItemCount()]
        i = s.GetFirstSelected()
        while i >= 0:
            if i not in L:
                s.Select(i, 0)
            i = s.GetNextSelected(i)
        for i in L:
            if not s.IsSelected(i):
                s.Select(i)
        if L:
            f = L[0] if focus is None else focus
            if s.GetFocusedItem() != f:
                s.Focus(f)
            s.EnsureVisible(f)


class ListaSimpla(wx.ListBox):
    """Ca Lista, cu o singură coloană, dar pe ListBox-ul din Windows: aici NVDA nu mai adaugă „5 din 128” după fiecare rând."""

    def __init__(s, parinte, multi=True):
        super().__init__(parinte, style=(wx.LB_EXTENDED if multi else wx.LB_SINGLE) | wx.LB_NEEDED_SB)
        s.multi, s._loc = multi, -1
        s._cifre, s._ceas = '', None
        s.Bind(wx.EVT_CHAR, s._car)
        s.Bind(wx.EVT_LISTBOX, lambda e: s._mutat())
        s.Bind(wx.EVT_KEY_UP, lambda e: (e.Skip(), s._mutat()))         # Control cu săgeți mută locul fără să aleagă

    _car, _gata_cifre, _sari = Lista._car, Lista._gata_cifre, Lista._sari

    def _msg(s, m, w=0, l=0):
        import ctypes
        return ctypes.windll.user32.SendMessageW(ctypes.c_void_p(s.GetHandle()), m, ctypes.c_size_t(w), ctypes.c_ssize_t(l))

    def GetItemCount(s):
        return s.GetCount()

    def GetItemText(s, i, c=0):
        return s.GetString(i)

    def GetFocusedItem(s):
        if not s.GetCount():
            return -1
        if s.multi and sys.platform == 'win32':
            return min(s._msg(0x19F), s.GetCount() - 1)         # LB_GETCARETINDEX
        L = s.GetSelections()
        return s._loc if s._loc in L else L[0] if L else -1

    def _mutat(s):
        i = s.GetFocusedItem()
        if i != s._loc:
            s._loc = i
            if i >= 0:
                e = wx.ListEvent(wx.wxEVT_LIST_ITEM_FOCUSED, s.GetId())
                e.SetEventObject(s)
                e.SetIndex(i)
                s.GetEventHandler().ProcessEvent(e)

    def DeleteAllItems(s):
        s.Clear()
        s._loc = -1

    def alese(s):
        L = sorted(s.GetSelections())
        return L or ([s.GetFocusedItem()] if s.GetFocusedItem() >= 0 else [])

    def alege(s, L, focus=None):
        L = [i for i in L if 0 <= i < s.GetCount()]
        if not L:
            return
        f = L[0] if focus is None else focus
        if not s.multi:
            if s.GetSelection() != f:
                s.SetSelection(f)
        else:
            A = set(s.GetSelections())
            for i in A - set(L):
                s.Deselect(i)
            for i in L:
                if i not in A:
                    s.SetSelection(i)
            if sys.platform == 'win32':
                if s._msg(0x19F) != f:
                    s._msg(0x19E, f)            # LB_SETCARETINDEX
                s._msg(0x19C, f)                # LB_SETANCHORINDEX: Shift cu săgeți pleacă de aici
            else:
                s._loc = f
        s.EnsureVisible(f)
        if sys.platform != 'win32':
            s._loc = -1
            s._mutat_la(f)
        else:
            s._mutat()

    def _mutat_la(s, f):
        s._loc = f
        e = wx.ListEvent(wx.wxEVT_LIST_ITEM_FOCUSED, s.GetId())
        e.SetIndex(f)
        s.GetEventHandler().ProcessEvent(e)

    def pune(s, randuri, focus=None, sel=None):
        """Schimbă doar ce e diferit, ca să nu se piardă locul."""
        f = s.GetFocusedItem() if focus is None else focus
        R = [r[0] for r in randuri]
        if not s.GetCount():
            if R:
                s.Set(R)
        else:
            for i, t in enumerate(R):
                if i >= s.GetCount():
                    s.Append(t)
                elif s.GetString(i) != t:
                    s.SetString(i, t)
            while s.GetCount() > len(R):
                s.Delete(s.GetCount() - 1)
        if R:
            f = max(0, min(f, len(R) - 1))
            s.alege(sel if sel else [f], f)


def eticheta(parinte, sizer, text, ctrl_nou, prop=0):
    """Eticheta se creează chiar înaintea controlului: așa îi știe NVDA numele."""
    sizer.Add(wx.StaticText(parinte, label=text), 0, wx.LEFT | wx.TOP, 6)
    c = ctrl_nou()
    c.SetName(text.rstrip(':'))
    sizer.Add(c, prop, wx.EXPAND | wx.ALL, 6)
    return c


class Fereastra(wx.Dialog):
    """Fereastră mică; Escape o închide."""

    def __init__(s, parinte, titlu, size=(560, 480)):
        super().__init__(parinte, title=titlu, size=size, style=wx.DEFAULT_DIALOG_STYLE | wx.RESIZE_BORDER)
        s.b = wx.BoxSizer(wx.VERTICAL)
        s.SetSizer(s.b)

    def butoane(s, *L):
        h = wx.WrapSizer(wx.HORIZONTAL)
        for text, f in L:
            x = wx.Button(s, wx.ID_CANCEL if f is None else wx.ID_ANY, text)
            if f:
                x.Bind(wx.EVT_BUTTON, lambda e, f=f: f())
            h.Add(x, 0, wx.ALL, 5)
        s.b.Add(h, 0, wx.ALL, 3)
        s.Layout()
        s.CentreOnParent()

    def arata(s):
        r = s.ShowModal()
        s.Destroy()
        return r


def arata_lista(parinte, titlu, linii, gol='Nimic.'):
    d = Fereastra(parinte, titlu)
    d.l = l = eticheta(d, d.b, titlu + ':', lambda: wx.ListBox(d, choices=list(linii) or [gol]), 1)
    l.SetSelection(0)
    d.butoane(('Închide', None))
    l.SetFocus()
    d.arata()


class Alege(Fereastra):
    """Caută după nume și alege dintr-o listă. optiuni(text) -> [(eticheta, valoare)]"""

    def __init__(s, parinte, titlu, optiuni, ascult=None):
        super().__init__(parinte, titlu)
        s.optiuni, s.valoare = optiuni, None
        s.t = eticheta(s, s.b, 'Caută:', lambda: wx.TextCtrl(s))
        s.l = eticheta(s, s.b, 'Rezultate:', lambda: wx.ListBox(s), 1)
        L = [('Alege', s.gata)]
        if ascult:
            L.append(('Ascultă', lambda: ascult(s.val()) if s.val() is not None else None))
        s.butoane(*L, ('Renunță', None))
        s.t.Bind(wx.EVT_TEXT, lambda e: s.umple())
        s.l.Bind(wx.EVT_LISTBOX_DCLICK, lambda e: s.gata())
        s.Bind(wx.EVT_CHAR_HOOK, s.tasta)
        s.umple()
        s.t.SetFocus()

    def umple(s):
        s.L = s.optiuni(s.t.GetValue().strip())
        s.l.Set([x[0] for x in s.L])
        if s.L:
            s.l.SetSelection(0)

    def val(s):
        i = s.l.GetSelection()
        return s.L[i][1] if 0 <= i < len(s.L) else None

    def gata(s):
        s.valoare = s.val()
        if s.valoare is not None:
            s.EndModal(wx.ID_OK)

    def tasta(s, e):
        f = wx.Window.FindFocus()
        if e.GetKeyCode() in (wx.WXK_RETURN, wx.WXK_NUMPAD_ENTER) and f in (s.t, s.l):
            s.gata()
        else:
            e.Skip()

    def cere(s):
        s.arata()
        return s.valoare


class Pagina(wx.Panel):
    """Un tab. `scurtaturi`: {(taste modificatoare, cod): funcție}, active doar când focusul e în lista `pe`."""

    def __init__(s, parinte, sectiune):
        super().__init__(parinte)
        s.sec = sectiune
        s.b = wx.BoxSizer(wx.VERTICAL)
        s.SetSizer(s.b)
        s.taste = {}
        s.veche = True
        s.Bind(wx.EVT_CHAR_HOOK, s._tasta)

    @property
    def ed(s):
        return s.sec.ed

    def comenzi(s, lista, L, butoane=()):
        """Meniu contextual și scurtături din aceeași listă: (text, scurtătură, (mod, cod) sau None, funcție).
        Butoane au doar cele din `butoane`; dacă rămân altele, butonul „Mai multe” deschide tot meniul."""
        s.__dict__.setdefault('toate_comenzile', []).append((lista.GetName(), [x[:2] for x in L]))      # de aici își ia Ajutorul tastele
        h = wx.WrapSizer(wx.HORIZONTAL)
        for text, sc, tasta, f in L:
            if not butoane or text in butoane:
                x = wx.Button(s, label=text)
                x.Bind(wx.EVT_BUTTON, lambda e, f=f, l=lista: s.sigur(f, l))
                h.Add(x, 0, wx.ALL, 3)
            if tasta:
                s.taste.setdefault(lista, {})[tasta] = f
        s.b.Add(h, 0, wx.LEFT, 4)

        def meniu(e=None):
            m = wx.Menu()
            for text, sc, tasta, f in L:
                it = m.Append(wx.ID_ANY, text + ('\t' + sc if sc else ''))
                m.Bind(wx.EVT_MENU, lambda e, f=f: wx.CallAfter(s.sigur, f), it)
            s.PopupMenu(m, s.ScreenToClient(lista.ClientToScreen((10, 10))))
            m.Destroy()
        lista.Bind(wx.EVT_CONTEXT_MENU, meniu)
        s.cu_f1(lista, meniu, [x[:2] for x in L])

    def cu_f1(s, lista, meniu, taste=()):
        """F1 într-o listă deschide ajutorul ei; comenzile sunt pe tasta Aplicații sau Shift+F10."""
        def f1():
            import ajutor
            ajutor.ajutorul_listei(s, lista.GetName(), taste)
        lista.meniu_comenzi, lista.ajutor_lista = meniu, f1
        s.taste.setdefault(lista, {})[(0, wx.WXK_F1)] = lambda: wx.CallAfter(f1)

    def sigur(s, f, focus=None):
        if not s.ed:
            spune('Deschide întâi un set.')
            return
        try:
            f()
        except Exception as e:
            eroare(s, e)
        if focus and wx.Window.FindFocus() is None:
            focus.SetFocus()
        s.GetTopLevelParent().titlu()

    def _tasta(s, e):
        fav = getattr(s.GetTopLevelParent(), 'favorit_pe', None)      # tasta unui favorit câștigă în fața comenzilor din listă
        if fav and fav(e):
            return
        t = s.taste.get(wx.Window.FindFocus(), {})
        c = e.GetKeyCode()
        c = {wx.WXK_NUMPAD_ENTER: wx.WXK_RETURN, wx.WXK_NUMPAD_DELETE: wx.WXK_DELETE}.get(c, c)
        f = t.get((e.GetModifiers(), c))
        if f:
            s.sigur(f)
        else:
            e.Skip()

    def arata(s):
        """Se cheamă când tabul e în față: reîncarcă doar dacă s-a schimbat ceva."""
        if s.veche and s.ed:
            s.veche = False
            s.reincarca()

    def reincarca(s):
        pass

    def goleste(s):
        s.veche = True


A, C, S = wx.MOD_ALT, wx.MOD_CONTROL, wx.MOD_SHIFT
