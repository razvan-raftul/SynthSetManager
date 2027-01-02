"""Un Kronos simulat, pentru probe: are în memorie un PCG și răspunde la mesajele Korg ca în KRONOS_MIDI_SysEx.txt.
Se folosește doar când SSM_KRONOS_PROBA arată spre un PCG."""
import hashlib, threading
import kronos_edit as ke, kronos_lib as kl, kronos_midi, kronos_trimite as kt

T = {v: t for t, v in kt.OBJ_TOT.items()}


class Kronos(kronos_midi.Kronos):
    def __init__(s, pcg, la_schimbare=None):
        s.canal, s.la_schimbare, s.nume_in = 0, la_schimbare, 'fals'
        s.mod, s.msb, s.lsb, s.mod_trimis = 'combi', 0, 0, None
        s._ultim = s._cerut = s._rasp = s.clape = s.anunt = None
        s._lacat, s._coada = threading.Lock(), threading.Lock()
        s.o = s.i = s
        s.e = e = ke.Editor(pcg) if isinstance(pcg, str) else pcg
        L = [('prog', b) for b in e.p.prog_banks()] + [('combi', b) for b in e.p.combi_banks()] + [('lista', '')]
        s.mem = {(t, b, i): kt.corp(e, t, b, i) for t, b in L for i in range(128)}
        if e.glob is not None:
            s.mem['global', '', 0] = kt.corp(e, 'global', '', 0)
        import kronos_live
        s.alte = {(ob, bk): [bytes(e.d[o + i * sz:o + (i + 1) * sz]) for i in range(n)] for ob, bk, o, n, sz in kronos_live._bancile_alte(e.d)}     # truse și wave sequence-uri
        s.scris = dict(s.mem)
        s.log, s.strica, s.mut, s.protejat, s.sampl = [], 0, False, False, []

    def close_port(s): pass
    def delete(s): pass

    def _amprenta(s, t, b):
        return hashlib.sha1(b''.join(s.scris[t, b, i] for i in range(128))).digest()

    def _da(s, *corp):
        m = [0xF0, 0x42, 0x30, 0x68] + list(corp) + [0xF7]
        for i in range(0, len(m), 1024):        # în bucăți, ca pe Windows
            s._primit((m[i:i + 1024],))
            if len(m) > 1024:
                s._primit(([0xB0, 1, 5],))      # printre bucăți poate veni și altceva

    def scrie_pe_panou(s, t, b, i, c):
        """Cineva apasă Write pe Kronos."""
        s.mem[t, b, i] = s.scris[t, b, i] = c
        s._da(0x38, kt.OBJ[t], kt.cod_banca(t, b), *kt.in7(s._amprenta(t, b)))

    def opreste(s):
        s.mem = dict(s.scris)

    def send_message(s, m):
        m = list(m)
        if m[:2] == [0xF0, 0x7F] and m[4] == 4:
            s.glob = m[6] - 0x40
        if m[0] != 0xF0 or m[1] != 0x42:
            s.log.append(tuple(m))
            if m[0] & 0xF0 == 0xB0 and m[1] in (0, 32):
                s.bk = m[2] if m[1] else s.bk
            elif m[0] & 0xF0 == 0xC0:
                s.alege_loc(m[1])
            return
        if m[4] == 0x4E and s.stie_mod:
            s.pe, s.slot = m[5], None
        if m[4] == 0x4E:
            s.log.append(('mod', m[5]))
        if not s.mut:
            threading.Thread(target=s._raspunde, args=(m,), daemon=True).start()

    # ce cântă: modul, banca, sunetul și tamponul lui
    glob = 0        # transpunerea din Global
    pe, bk, tampon, canta, slot, stie_mod, tampon_in_lista = 0, 0, None, None, None, True, True

    def alege_loc(s, n):
        import kronos_midi as km
        if s.pe == 9:
            s.slot = s.bk, n
            c = s.mem['lista', '', s.bk][24 + n * 542:]
            t, b, i = c[24] & 3, c[25] & 31, c[26]
            s.canta = ('prog', kl.ID_PB[b], i) if t == 1 else ('combi', kl.CB[b], i)
        else:
            s.canta = 'prog' if s.pe == 2 else 'combi', km.INAPOI[0, s.bk], n
        s.tampon = bytearray(s.mem.get(s.canta, b''))

    def _raspunde(s, m):
        f = m[4]
        s.log.append((f,) + tuple(m[5:9]) if f in (0x72, 0x73, 0x76) else (f,))
        if f == 0x72 and m[5] in (4, 5):
            L, n = s.alte.get((m[5], m[6]), []), m[7] << 7 | m[8]
            return s._da(0x73, *m[5:9], 1, *kt.in7(L[n])) if n < len(L) else s._da(0x24, 4)
        if f in (0x72, 0x73, 0x76, 0x37):
            t = T.get(m[5])
            b = kt.BANCA_TOT.get((t, m[6]))
            if b is None or (t, b, 0) not in s.mem:
                return s._da(0x24, 4)
        if f == 0x72:
            s._da(0x73, *m[5:9], kt.VERSIUNE.get(t, 1), *kt.in7(s.mem[t, b, m[7] << 7 | m[8]]))
        elif f == 0x73:
            c = kt.din7(bytes(m[10:-1]))
            if s.protejat:
                return s._da(0x24, 65)
            if s.strica:
                s.strica -= 1
                return s._da(0x24, 3)
            if len(c) != len(s.mem[t, b, 0]):
                return s._da(0x24, 64)
            s.mem[t, b, m[7] << 7 | m[8]] = c
            s._da(0x24, 0)
        elif f == 0x32:
            if not s.canta:
                return s._da(0x24, 1)
            t, b, i = s.canta
            s._da(0x33, *((1, next(k for k, v in kl.ID_PB.items() if v == b)) if t == 'prog' else (0, kl.CB.index(b))), 0, i)
        elif f == 0x12:
            s._da(0x42, s.pe, 0, 0)
        elif f == 0x43:
            e = (23, 24) if s.canta and s.canta[0] == 'combi' else (6, 7)
            if s.canta and s.pe == (0 if s.canta[0] == 'combi' else 2) and (m[5] in e or m[5] == 4 and e[0] == 23 and m[8] in (0, 5)):     # efectele
                import efecte
                v, h, B = m[10] << 14 | m[11] << 7 | m[12], efecte.ANTET[m[6]], s.tampon
                if m[5] == 4:
                    q = kl.TIMBRES + m[6] * kl.TIMBRE_SIZE + efecte.BUS
                    B[q] = B[q] & ~31 & 255 | v if m[8] == 0 else B[q] & 127 | v << 7
                elif m[5] == e[0]:
                    efecte.pune_pornit(B, m[6], v) if m[8] == 0 else efecte.pune_intensitate(B, m[6], v - (1 << 21) if v >> 20 else v)
                else:
                    B[h + m[8] - 1 if m[8] < 9 else efecte.INTOARCERE[m[6]]] = v
            elif s.canta and s.canta[0] == 'prog' and s.pe == 2 and m[5] in (0, 9, 10, 11, 12):       # oscilatoarele
                import oscilatoare as osc
                exi = s.e.p.is_exi_bank(s.canta[1])
                K = osc.EXI if exi else osc.HD1
                v = m[10] << 14 | m[11] << 7 | m[12]
                import ribon_sunet as rs
                q = next((o for o, x in rs.SYX.items() if x == (m[6], m[7], m[8])), None) if not exi and m[5] in (9, 10) else None
                if q:
                    s.tampon[q + 466 * (m[5] - 9)] = v & 255
                elif m[5] == 0 and m[8] == 0:
                    s.tampon[kl.OSCMODE] = s.tampon[kl.OSCMODE] & ~7 & 255 | v
                else:
                    soc, n = (None, m[9]) if m[5] == 0 else (m[6], m[5] - (11 if exi else 9))
                    k = next((k for k, x in K.items() if x[4] == (soc, m[8])), None)
                    if k and n in (0, 1):
                        osc.pune(s.tampon, K, k, n, v - (1 << 21) if v >> 20 else v)
            elif m[5] == 4 and s.pe == 0 and s.canta and s.canta[0] == 'combi':        # parametrii timbrelor
                import kronos_edit as ke
                v = m[10] << 14 | m[11] << 7 | m[12]
                o, sh, n, _, pid = next(x for x in ke.CAMPURI.values() if x[4] == m[8])
                q = kl.TIMBRES + m[6] * kl.TIMBRE_SIZE + o
                if n == 16:
                    s.tampon[q:q + 2] = (v & 0xFFFF).to_bytes(2, 'big')
                else:
                    k = ((1 << n) - 1) << sh
                    s.tampon[q] = s.tampon[q] & ~k & 255 | (v << sh) & k
        elif f in (0x74, 0x75):
            if not s.canta or kt.OBJ[s.canta[0]] != m[5] or s.pe == 9 and not s.tampon_in_lista:
                return s._da(0x24, 1)
            if f == 0x74:
                return s._da(0x75, m[5], 5, *kt.in7(bytes(s.tampon)))
            s.tampon = bytearray(kt.din7(bytes(m[7:-1])))
            s._da(0x24, 0)
        elif f == 0x4E:
            s._da(0x24, 0)
        elif f == 0x76:
            for i in range(1 if t == 'global' else 128):
                s.scris[t, b, i] = s.mem[t, b, i]
            s._da(0x24, 0)
        elif f == 0x37:
            s._da(0x38, m[5], m[6], *kt.in7(s._amprenta(t, b)))
        elif f == 0x39:
            d = b''.join(bytes((kt.OBJ[t], kt.cod_banca(t, b))) + s._amprenta(t, b) for t, b, i in s.mem if i == 0 and t in kt.OBJ)
            d += b''.join(bytes(x) + hashlib.sha1(b''.join(L)).digest() for x, L in s.alte.items())
            s._da(0x3A, 0, len(d) // 22, *kt.in7(d))
        elif f == 0x60:
            d = [0, 0, 0]
            for j, b in enumerate(kl.PB):
                if ('prog', b, 0) in s.mem and len(s.mem['prog', b, 0]) == kt.EXI:
                    d[(j + 1) // 7] |= 1 << (j + 1) % 7
            s._da(0x61, 21, *d)
        elif f == 0x30:
            U = s.e.k.U
            d = b''
            if m[5] == 0 and U:
                d = U + b'\3' + b'PROBA'.ljust(80, b'\0') + b'Proba'.ljust(80, b'\0')
            elif m[5] == 1:
                d = b''.join(bytes((k >> 8, k & 255)) + s.e.ss.nume_ms(k).encode('latin1')[:24].ljust(24, b'\0') + b'\1' for k in sorted(s.e.ss.idx))
            x = kt.in7(d)
            s._da(0x31, m[5], *m[6:25], len(x) >> 21, len(x) >> 14 & 127, len(x) >> 7 & 127, len(x) & 127, *x)
