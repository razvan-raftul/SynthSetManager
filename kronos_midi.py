"""Legătura cu Kronos-ul prin cablul USB (MIDI): îl trece pe sunetul ales în aplicație
și spune ce sunet ai ales de pe claviatură."""
import threading, time

# banca -> (MSB, LSB), după tabelul de bănci al Kronos-ului
_LIT = 'ABCDEFG'
BANCI = {}
for k, l in enumerate(_LIT):
    BANCI['I-' + l] = (0, k)            # I-A..I-G: 0/0..6
    BANCI['U-' + l] = (0, 8 + k)        # U-A..U-G: 0/8..14
    BANCI['U-' + l + l] = (0, 15 + k)   # U-AA..U-GG: 0/15..21 (Korg, KRONOS MIDI Implementation)
INAPOI = {v: k for k, v in BANCI.items()}
MOD = {'combi': 0, 'prog': 2, 'lista': 9}


def _rtmidi():
    import rtmidi
    return rtmidi


def porturi():
    """(ieșiri, intrări) cu numele lor din Windows."""
    r = _rtmidi()
    o, i = r.MidiOut(), r.MidiIn()
    try:
        return o.get_ports(), i.get_ports()
    finally:
        o.delete(); i.delete()


def alege(nume, cuvinte):
    """Primul port care conține KRONOS, de preferat cu unul din cuvinte."""
    k = [n for n in nume if 'KRONOS' in n.upper()]
    for c in cuvinte:
        for n in k:
            if c in n.upper():
                return n
    return k[0] if k else None


class Kronos:
    def __init__(s, la_schimbare, canal=0, iesire=None, intrare=None):
        """la_schimbare(tip, banca, nr) se cheamă (din alt fir) când schimbi sunetul de pe Kronos."""
        r = _rtmidi()
        ies, intr = porturi()
        s.nume_out = iesire if iesire in ies else alege(ies, ('SOUND', 'MIDI IN', ''))
        if not s.nume_out:
            raise ValueError('Nu găsesc Kronos-ul. Verifică cablul USB și că e pornit.')
        s.nume_in = intrare if intrare in intr else alege(intr, ('KEYBOARD', 'MIDI OUT', ''))
        s.canal, s.la_schimbare = canal & 15, la_schimbare
        s.o = r.MidiOut(); s.o.open_port(ies.index(s.nume_out))
        s.i = None
        s.mod, s.msb, s.lsb = 'combi', 0, 0
        s.mod_trimis = None     # primul sunet trimite mereu și schimbarea de mod
        s._ultim = None         # sunetul care cântă: (tip, banca, nr)
        s._cerut = s._rasp = None
        s.anunt = None          # funcția care primește amprentele pe care le trimite singur, când se scrie ceva pe el (Kronos Live)
        s._coada = threading.Lock()     # o singură întrebare odată
        s.clape = None          # funcția care primește tot ce cânți pe Kronos, cât e deschisă fereastra Ascultă
        s._lacat = threading.Lock()
        if s.nume_in:
            s.i = r.MidiIn()
            s.i.ignore_types(sysex=False, timing=True, active_sense=True)
            s.i.open_port(intr.index(s.nume_in)); s.i.set_callback(s._primit)

    _slot = None        # (set list, slot), cât e în modul Set List
    _bucati = None      # începutul unui mesaj Korg care vine în bucăți
    jurnal = None       # listă în care cere() notează fiecare întrebare și răspuns, cât se leagă Kronos Live
    oprire = None       # dicționarul ferestrei cu progres: Escape oprește și o așteptare

    def noteaza(s, *a):
        if s.jurnal is not None and len(s.jurnal) < 20000:
            s.jurnal.append('%.2f ' % (time.time() % 1000) + ' '.join(map(str, a)))

    def inchide(s):
        for p in (s.o, s.i):
            try:
                if p:
                    p.close_port(); p.delete()
            except Exception:
                pass
        s.o = s.i = None

    def _sysex_mod(s, tip):
        return [0xF0, 0x42, 0x30 | s.canal, 0x68, 0x4E, MOD[tip], 0xF7]

    def trimite(s, tip, banca, nr):
        """Trece Kronos-ul pe combi-ul sau programul dat. Imediat, la fiecare apel."""
        if tip not in ('combi', 'prog') or banca not in BANCI or not s.o:
            return False
        s._trece(tip, *BANCI[banca], nr)
        s._ultim, s._slot = (tip, banca, nr), None
        return True

    def trimite_slot(s, lista, slot, tinta=None):
        """Modul Set List: banca e set list-ul, programul e slotul (Korg, Operation Guide). tinta: sunetul din slot."""
        if not s.o:
            return False
        if s._slot != (lista, slot) or s.mod != 'lista':
            s._trece('lista', 0, lista, slot)
        s._ultim, s._slot = tinta, (lista, slot)
        return True

    def _trece(s, mod, msb, lsb, nr):
        if s.mod_trimis != mod or s.mod != mod:
            # aștept să confirme că a schimbat modul: altfel banca și numărul le ia în modul vechi
            if s._coada.locked() or not s.cere([0x4E, MOD[mod]], lambda m: m[4] == 0x24, 1.5):
                with s._lacat:
                    s.o.send_message(s._sysex_mod(mod))
            s.mod = s.mod_trimis = mod
        c = s.canal
        with s._lacat:
            s.o.send_message([0xB0 | c, 0, msb])
            s.o.send_message([0xB0 | c, 32, lsb])
            s.o.send_message([0xC0 | c, nr & 127])

    # ---------------------------------------------- scala și transpunerea (Korg: Parameter Change, func. 43)
    def param(s, typ, soc, sub, pid, idx, val):
        v = val & 0x1FFFFF
        s.o.send_message([0xF0, 0x42, 0x30 | s.canal, 0x68, 0x43, typ, soc, sub, pid, idx, (v >> 14) & 127, (v >> 7) & 127, v & 127, 0xF7])

    def scala(s, tip_scala, ton):
        """Pune scala sunetului care cântă acum (doar în memoria Kronos-ului)."""
        with s._lacat:
            if s.mod == 'prog':
                s.param(0, 0, 0, 10, 0, tip_scala)
                s.param(0, 0, 0, 11, 0, ton)
            else:
                s.param(16, 0, 0, 1, 0, tip_scala)
                s.param(16, 0, 0, 3, 0, ton)

    def timbre(s, L, pornit):
        """Pornește sau oprește timbrele date (Status Int / Off) în combi-ul care cântă."""
        with s._lacat:
            for t in L:
                s.param(4, t, 0, 11, 0, 1 if pornit else 0)

    def transpune_timbre(s, valori):
        with s._lacat:
            for t, v in enumerate(valori):
                s.param(4, t, 0, 22, 0, v)

    # ---------------------------------------------- Write Program / Write Combi (Korg: func. 74, 75, 73, 76)
    def _bank_cod(s, tip, banca):
        if banca.startswith('I-'):
            return 'ABCDEFG'.index(banca[2])
        L = banca[2:]
        return 0x40 + 'ABCDEFG'.index(L[0]) + (7 if len(L) == 2 else 0)

    def cere(s, corp, bun, timp=4.0):
        """Trimite un mesaj Korg și așteaptă răspunsul pentru care bun(mesaj) e adevărat; None dacă nu vine."""
        with s._coada:
            gata = threading.Event()
            s._rasp = None
            s._cerut = (bun, gata)
            try:
                with s._lacat:
                    s.o.send_message([0xF0, 0x42, 0x30 | s.canal, 0x68] + list(corp) + [0xF7])
                t = time.time()
                while not gata.wait(min(0.2, max(0.01, timp))):
                    if s.oprire and s.oprire.get('da'):
                        raise ValueError('Oprit.')
                    if time.time() - t >= timp:
                        s.noteaza('cer', [hex(x) for x in list(corp)[:5]], 'FARA RASPUNS dupa %d s' % timp)
                        return None
                s.noteaza('cer', [hex(x) for x in list(corp)[:5]], 'primit', hex(s._rasp[4]), len(s._rasp), 'octeti in %d ms' % (1000 * (time.time() - t)))
                return s._rasp
            finally:
                s._cerut = None

    def scrie_curent(s, tip, banca, nr):
        """Ce se aude acum pe Kronos (cu schimbările live) se scrie în memoria lui, pe locul sunetului. Întoarce None sau eroarea."""
        if not s.i:
            return 'Nu primesc nimic de la Kronos, verifică cablul.'
        from kronos_trimite import _cod
        obj = 1 if tip == 'combi' else 0
        m = s.cere([0x74, obj], lambda m: m[4] == 0x75 and m[5] == obj)
        if not m:
            return 'Kronos-ul nu mi-a trimis sunetul.'
        bk = s._bank_cod(tip, banca)
        r = s.cere([0x73, obj, bk, (nr >> 7) & 127, nr & 127, m[6]] + list(m[7:-1]), lambda m: m[4] == 0x24)
        if r and r[5]:
            return 'Kronos-ul a refuzat: %s' % _cod(r[5])
        r = s.cere([0x76, obj, bk], lambda m: m[4] == 0x24, 8.0)
        if r and r[5]:
            return 'Kronos-ul nu a scris: %s' % _cod(r[5])
        return None

    def reaplica(s):
        """Reîncarcă sunetul curent așa cum e salvat (scoate scala pusă live)."""
        if s._slot:
            (L, i), s._slot = s._slot, None
            return s.trimite_slot(L, i, s._ultim)
        if s._ultim:
            s.mod_trimis = None
            return s.trimite(*s._ultim)
        return False

    def transpune(s, n):
        """Transpunerea din Global, -12..+12 semitonuri."""
        n = max(-12, min(12, n))
        with s._lacat:
            s.o.send_message([0xF0, 0x7F, s.canal, 0x04, 0x04, 0x00, 0x40 + n, 0xF7])
        return n

    def _primit(s, ev, _=None):
        m = ev[0]
        if not m:
            return
        # Windows dă mesajele Korg mari în bucăți, cât încape într-un tampon: doar prima începe cu F0, doar ultima se termină cu F7
        if m[0] == 0xF0:
            s._bucati = None
            if m[-1] != 0xF7:
                s._bucati = list(m)
                return
        elif s._bucati is not None and (m[0] < 0x80 or m[0] == 0xF7):
            s._bucati += m
            if m[-1] != 0xF7:
                return
            m, s._bucati = s._bucati, None
        st = m[0]
        if s.clape and st < 0xF0:
            s.clape(m)
        c = s._cerut
        if c and st == 0xF0 and len(m) >= 7 and m[-1] == 0xF7 and m[1] == 0x42 and m[3] == 0x68 and c[0](m):
            s._rasp = m
            s._cerut = None
            c[1].set()
            return
        if st == 0xF0:
            s.noteaza('altceva', [hex(x) for x in m[:9]], len(m), 'octeti, sfarsit', hex(m[-1]))
        if s.anunt and st == 0xF0 and len(m) >= 31 and m[1] == 0x42 and m[3] == 0x68 and m[4] == 0x38:
            s.anunt(m)
            return
        if st == 0xF0 and len(m) >= 7 and m[1] == 0x42 and m[3] == 0x68 and m[4] == 0x4E:
            s.mod = {v: k for k, v in MOD.items()}.get(m[5], 'altul')
            s._slot = None
            return
        if st & 0x0F != s.canal:
            return
        if st & 0xF0 == 0xB0 and len(m) >= 3:
            if m[1] == 0:
                s.msb = m[2]
            elif m[1] == 32:
                s.lsb = m[2]
        elif st & 0xF0 == 0xC0 and len(m) >= 2:
            if s.mod == 'lista':
                s._slot, s._ultim = (s.msb << 7 | s.lsb, m[1]), None
                if s.la_schimbare:
                    s.la_schimbare('lista', *s._slot)
                return
            if s.mod not in ('combi', 'prog'):
                return
            b = INAPOI.get((s.msb, s.lsb))
            if b:
                s._ultim, s._slot = (s.mod, b, m[1]), None
            if b and s.la_schimbare:
                s.la_schimbare(s.mod, b, m[1])
