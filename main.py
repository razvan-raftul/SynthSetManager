"""Synth Set Manager – fereastra principală."""
import os, sys, time, traceback
import wx
import actualizare, kronos_edit, kronos_lib as kl, kronos_midi, pa_edit, pa_ops as po, pa5_edit
from comun import *
from pagini import Adu, Banci, Sampleuri, Verificare
from pagini5 import Adu5, Butoane, SetListuri5, Verificare5
from setlist import SetListuri
from kronos_global import Global
from compara import Compara
from favorite import Favorite
import copii, favorite
from sts import Sts
from foldere import Foldere5
from asculta import Asculta
from ajutor import Ajutor
from parti import Parti, Parti4

COPII_KRONOS = os.path.join(DATE, 'copii de pe Kronos')
CACHE_LIVE = os.path.join(DATE, 'Kronos Live')
FELURI = (('kronos', 'Kronos'), ('pa', 'Pa4'), ('pa5', 'Pa5'))
EXT = {'pa': '.SET', 'pa5': '.KST'}


def copiaza_kronos(pcg, dst, progres):
    """Copiază doar fișierele setului: PCG, KSC-urile lui și folderele cu sample-uri din KSC (nu tot folderul, care poate avea și alte seturi)."""
    folder, base = os.path.dirname(pcg), os.path.splitext(os.path.basename(pcg))[0]
    nume = set()
    for f in os.listdir(folder):
        if f.lower().startswith(base.lower()):
            nume.add(f)
    for k in (base + '.KSC', base + '_UserBank.KSC'):
        p = os.path.join(folder, k)
        if os.path.exists(p):
            for l in open(p, encoding='latin1').read().splitlines():
                l = l.strip().replace('/', os.sep).replace('\\', os.sep)
                if l and not l.startswith('#'):
                    nume.add(l.split(os.sep)[0])
    fis = []
    for n in nume:
        p = os.path.join(folder, n)
        if os.path.isdir(p):
            for c, _, F in os.walk(p):
                fis += [os.path.join(c, f) for f in F]
        elif os.path.isfile(p):
            fis.append(p)
    tot = sum(os.path.getsize(f) for f in fis) or 1
    facut = 0
    for f in fis:
        q = os.path.join(dst, os.path.relpath(f, folder))
        os.makedirs(os.path.dirname(q), exist_ok=True)
        import shutil
        shutil.copy2(f, q)
        facut += os.path.getsize(f)
        progres(facut * 100 // tot)
    os.makedirs(dst, exist_ok=True)


class Sectiune(wx.Panel):
    """O claviatură: setul deschis și taburile lui."""

    def __init__(s, parinte, cadru, fel, nume):
        super().__init__(parinte)
        s.cadru, s.fel, s.nume = cadru, fel, nume
        s.Editor = {'kronos': kronos_edit, 'pa': pa_edit, 'pa5': pa5_edit}[fel].Editor
        s.mod = {'kronos': kl, 'pa': po, 'pa5': pa5_edit}[fel]        # caută seturile
        s.ed = s.clip = None
        b = wx.BoxSizer(wx.VERTICAL)
        s.but = wx.Button(s, label='Deschide un set…')
        s.but.Bind(wx.EVT_BUTTON, lambda e: s.alege())
        s.Bind(wx.EVT_CHAR_HOOK, lambda e: s._tasta_buton(e) if wx.Window.FindFocus() is s.but else e.Skip())
        s._sari_ceas, s._sari_tinta = None, None
        b.Add(s.but, 0, wx.ALL, 6)
        s.nb = wx.Notebook(s)
        P = ([('Set list-uri', lambda: SetListuri(s.nb, s)), ('Combi-uri', lambda: Banci(s.nb, s, 'combi', 'Combi')), ('Programe', lambda: Banci(s.nb, s, 'prog', 'Program'))]
             if fel == 'kronos' else
             [('Performance-uri', lambda: Banci(s.nb, s, 'perf', 'Performance')), ('Style-uri', lambda: Banci(s.nb, s, 'style', 'Style')),
              ('Sunete', lambda: Banci(s.nb, s, 'sunet', 'Sunet')), ('Pad-uri', lambda: Banci(s.nb, s, 'pad', 'Pad'))])
        if fel == 'pa5':
            P = [('Set List-uri', lambda: SetListuri5(s.nb, s)), ('Matrix', lambda: Butoane(s.nb, s, 'pad')),
                 ('Preferate', lambda: Butoane(s.nb, s, 'perf')), ('Adu din alt set', lambda: Adu5(s.nb, s)), ('Verificare', lambda: Verificare5(s.nb, s))]
        else:
            P += [('Sample-uri', lambda: Sampleuri(s.nb, s)), ('Adu din alt set', lambda: Adu(s.nb, s)), ('Verificare', lambda: Verificare(s.nb, s))]
        if fel != 'kronos':
            P.append(('STS-uri', lambda: Sts(s.nb, s)))
        if fel == 'pa5':
            P.append(('Foldere', lambda: Foldere5(s.nb, s)))
        P.append(('Ascultă', lambda: Asculta(s.nb, s)))
        if fel == 'kronos':
            P.append(('Global', lambda: Global(s.nb, s)))
            P.append(('Compară', lambda: Compara(s.nb, s)))
            P.append(('Favorite', lambda: Favorite(s.nb, s)))
        if fel != 'kronos':
            P.append(('Schimbă ritmul', lambda: (Parti if fel == 'pa5' else Parti4)(s.nb, s)))
        for n, f in P:
            s.nb.AddPage(f(), n)
        s.nb.Bind(wx.EVT_NOTEBOOK_PAGE_CHANGED, lambda e: (e.Skip(), s.arata()))
        b.Add(s.nb, 1, wx.EXPAND)
        s.SetSizer(b)

    @property
    def pagini(s):
        return [s.nb.GetPage(i) for i in range(s.nb.GetPageCount())]

    def arata(s):
        try:
            p = s.nb.GetCurrentPage()
            if p:
                p.arata()
        except Exception as e:
            eroare(s, e)

    def schimbat(s, de_la=None):
        """Ceva s-a schimbat în set: celelalte taburi se reîncarcă la prima vedere."""
        for p in s.pagini:
            if p is not de_la and not isinstance(p, Verificare):
                p.veche = True
        if s.live:
            s.ed.schimbat()
        s.cadru.titlu()

    # --- Kronos Live
    @property
    def live(s):
        return getattr(s.ed, 'live', False)

    def intra_live(s):
        import kronos_live
        if not s.cadru.cauta_kronos(tacut=False) or not s.gata_de_inchis():
            return
        C = [x['id'] for x in s.seturi()]
        if s.ed:
            C.insert(0, s.ed.id)
        op, K = {}, s.cadru.kronos
        K.pune_la_loc()
        K.jurnal, K.oprire = [], op
        try:
            ed = lucreaza(s.cadru, 'Citesc Kronos-ul', lambda p: kronos_live.Live(s.cadru.leaga_live, CACHE_LIVE, COPII_KRONOS, C, p, op, wx.CallAfter, lambda *a: wx.CallAfter(s._anunt_live, *a)), op)
        except Exception as e:
            if op.get('da'):
                spune('Oprit')
            else:
                eroare(s, e)
            return
        finally:
            J, K.jurnal, K.oprire = K.jurnal, None, None
            try:                # cum a mers legătura, ca să se poată repara de la distanță
                f = os.path.join(os.path.expanduser('~'), 'Documents', 'Synth Set Manager')
                os.makedirs(f, exist_ok=True)
                open(os.path.join(f, 'jurnal Kronos Live.txt'), 'w', encoding='utf-8').write('\n'.join(['iesire %s, intrare %s, canal %d' % (getattr(K, 'nume_out', ''), K.nume_in, K.canal + 1)] + J))
            except OSError:
                pass
        ed.bip = s.cadru.bip
        s._pune_ed(ed)
        s.but.SetLabel('Kronos Live. Schimbă…')
        s.Layout()
        s.arata()
        s.cadru.titlu()
        s.cadru.bip_primit()
        spune('Kronos Live')

    def citeste_orga(s, lasa=False):
        """Memoria Kronos-ului ca set, doar de citit (pentru Compară și pentru set nou). lasa: rămâne legată, o închide cine o cere."""
        import kronos_live
        if not s.cadru.cauta_kronos(tacut=False):
            return None
        op, K = {}, s.cadru.kronos
        C = ([s.ed.id] if s.ed else []) + ([x['id'] for x in s.seturi()] if lasa else [])
        K.pune_la_loc()
        K.jurnal, K.oprire = [], op
        try:
            e = lucreaza(s.cadru, 'Citesc Kronos-ul', lambda p: kronos_live.Live(s.cadru.leaga_live, CACHE_LIVE, COPII_KRONOS, C, p, op, wx.CallAfter), op)
            if not lasa:
                e.inchide()
            return e
        except ValueError:
            if op.get('da'):
                spune('Oprit')
                return None
            raise
        finally:
            K.jurnal, K.oprire = None, None

    def la_fel_ca_orga(s):
        """La legarea cablului și la deschiderea unui set: e același cu ce e în Kronos?"""
        import threading, kronos_live
        ed, k = s.ed, s.cadru.kronos
        if s.fel != 'kronos' or not ed or s.live or not k or ed.modificat:
            return

        def spus(L):
            if s.ed is not ed or L is None or s.__dict__.get('_spus_orga') == (id(ed), L):
                return
            s._spus_orga = id(ed), L
            if not L:
                return spune('Setul deschis e la fel ca cel din Kronos')
            N = {t: [b.replace('-', '') for x, b in L if x == t] for t in ('prog', 'combi', 'lista')}
            T = ['%s %s' % (n, ', '.join(N[t][:4]) + (' și încă %d bănci' % (len(N[t]) - 4) if len(N[t]) > 4 else '')) for t, n in (('prog', 'programele din'), ('combi', 'combi-urile din')) if N[t]] + (['set list-urile'] if N['lista'] else [])
            spune('Atenție, setul deschis nu e la fel ca cel din Kronos. Diferă %s. Amănunte în tabul Compară' % ', '.join(T))

        def f():
            try:
                L = kronos_live.banci_altfel(k, ed)
            except Exception:
                noteaza_eroarea()
                return
            wx.CallAfter(spus, L)
        threading.Thread(target=f, daemon=True).start()

    # --- copiile de dinainte de fiecare salvare
    def _folder_copii(s):
        return os.path.join(os.path.dirname(lucru(s.fel)), 'Copii', *({'pa': ['Seria Pa'], 'pa5': ['Pa5']}.get(s.fel, [])), s.ed.nume_set)

    def pastreaza_copia(s):
        """Ultimele zece variante ale setului, în Documente, Synth Set Manager, Copii."""
        if s.live or not os.path.exists(s.ed.id):
            return
        try:
            copii.fa(s._folder_copii(), s.ed.id, s.ed.sampleuri_de_scris() if s.fel != 'kronos' else ())
        except OSError:
            noteaza_eroarea()

    def copii(s):
        """Alegi o variantă veche. La Kronos intră în setul deschis ca o schimbare, la Pa se pune direct pe laptop, după ce ce e acum devine și el copie."""
        if not s.ed:
            return spune('Deschide întâi un set')
        if s.live:
            return spune('Ești în Kronos Live. Copiile sunt pentru seturile de pe laptop')
        f = s._folder_copii()
        L = copii.lista(f)
        if not L:
            return spune('Setul acesta nu are încă nicio copie. Se face una la fiecare Ctrl+S')
        i = alege_din(s, 'Copiile setului %s, cea mai nouă prima' % s.ed.nume_set, ['%s.%s.%s, ora %s' % (x[8:10], x[5:7], x[:4], x[11:16].replace('.', ':')) for x in L])
        if i is None:
            return
        kr, cand = s.fel == 'kronos', '%s.%s.%s, ora %s' % (L[i][8:10], L[i][5:7], L[i][:4], L[i][11:16].replace('.', ':'))
        if not intreaba(s, 'Pun la loc varianta din %s? %s' % (cand, 'Ctrl+Z te întoarce la ce ai acum.' if kr else 'Ce ai acum rămâne și el printre copii.'), 'Pune la loc', 'Renunță'):
            return
        try:
            if kr:
                d = copii.citeste(f, L[i])
                if len(d) != len(s.ed.d):
                    raise ValueError('Copia are altă mărime decât setul de acum. O găsești în Documente, Synth Set Manager, Copii.')
                with s.ed.actiune('copia pusă la loc'):
                    s.ed._w(0, d)
                s.schimbat()
                s.arata()
                spune('Varianta veche e la loc. Ctrl+S o salvează')
                return
            if not s.gata_de_inchis():
                return
            sid = s.ed.id
            lucreaza(s.cadru, 'Pun la loc', lambda p: copii.pune(f, L[i], sid))
            s.deschide(sid)
            spune('Varianta din %s e la loc' % cand)
        except Exception as e:
            eroare(s, e)

    def iese_live(s):
        if not s.gata_de_inchis():
            return
        s._pune_ed(None)
        s.but.SetLabel('Deschide un set…')
        sid = SETARI[s.fel + '_set']
        if sid and os.path.exists(sid):
            try:
                s.deschide(sid)
            except Exception as e:
                eroare(s, e)
        s.cadru.titlu()
        spune('Am ieșit din Kronos Live')

    def _anunt_live(s, text, schimbat=False):
        if s.live:
            if schimbat:
                s.cadru.bip_primit()
                for p in s.pagini:
                    p.veche = True
                s.arata()
            s.cadru.titlu()
            spune(text)

    def _pune_ed(s, ed, pastreaza=False):
        if s.live and ed is not s.ed:
            s.ed.inchide()
        s.ed, s.clip = ed, None
        for p in s.pagini:
            if pastreaza:
                p.veche = True
            else:
                p.goleste()

    def seturi(s):
        mod = s.mod
        ascunse = set(SETARI.get('ascunse', []))
        mele = [x for x in mod.gaseste_seturi([lucru(s.fel)]) if os.path.normcase(os.path.abspath(x['id'])) not in ascunse]
        for x in mele:
            x['nume'] += ', copia mea'
        ids = {os.path.normcase(os.path.abspath(x['id'])) for x in mele}
        return mele + [x for x in mod.gaseste_seturi(SETARI[s.fel + '_dirs'])
                       if os.path.normcase(os.path.abspath(x['id'])) not in ids and os.path.normcase(os.path.abspath(x['id'])) not in ascunse]

    def copie_de_lucru(s, sid):
        if s.fel == 'pa5' and not pa5_edit.e_set(sid):
            raise ValueError('Acesta nu e un set de Pa5X. Alege folderul care se termină în KST.')
        """Setul ales de altundeva nu se atinge: lucrăm pe o copie din Documente\\Synth Set Manager (una singură pentru fiecare set)."""
        if in_lucru(s.fel, sid):
            return sid
        copii = SETARI.setdefault('copii', {})
        cheie = os.path.normcase(os.path.abspath(sid))
        c = copii.get(cheie)
        if c and os.path.exists(c):
            spune('Deschid copia ta de lucru')
            return c
        if s.fel == 'kronos':
            src = os.path.dirname(sid)
            nume = nume_folder(os.path.basename(src)) or 'Set'
        else:
            src = sid
            nume = nume_folder(os.path.basename(sid))
            if s.fel == 'pa5' and not nume.upper().endswith('.KST'):
                nume += '.KST'          # altfel orga nu îl vede ca set
        dst, k = os.path.join(lucru(s.fel), nume), 2
        while os.path.exists(dst):
            baza, ext = os.path.splitext(nume) if s.fel != 'kronos' else (nume, '')
            dst = os.path.join(lucru(s.fel), '%s %d%s' % (baza, k, ext))
            k += 1
        try:
            if s.fel == 'kronos':
                lucreaza(s.cadru, 'Fac copia de lucru', lambda p: copiaza_kronos(sid, dst, p))
            else:
                lucreaza(s.cadru, 'Fac copia de lucru', lambda p: kl.copiaza_folder(src, dst, p))
        except Exception:
            import shutil
            shutil.rmtree(dst, ignore_errors=True)
            raise
        c = os.path.join(dst, os.path.basename(sid)) if s.fel == 'kronos' else dst
        copii[cheie] = c
        scrie_setari()
        spune('Am făcut copia de lucru în Documente, Synth Set Manager')
        return c

    def deschide(s, sid, pastreaza=False):
        sid = s.copie_de_lucru(sid)
        A = SETARI.get('ascunse', [])
        for k in (os.path.normcase(os.path.abspath(sid)),):
            if k in A:
                A.remove(k)          # îl deschizi din nou: reapare în listă
        ed = lucreaza(s.cadru, 'Deschid setul', lambda p: s.Editor(sid, p))
        s._pune_ed(ed, pastreaza)
        s.but.SetLabel('Set: %s. Schimbă…' % ed.nume_set)
        s.Layout()
        SETARI[s.fel + '_set'] = sid
        scrie_setari()
        s.arata()
        s.cadru.titlu()
        s.la_fel_ca_orga()

    def alege(s):
        if not s.gata_de_inchis():
            return
        L = [(x['nume'], x['id']) for x in s.seturi()]
        INC = ('Încarcă un set de pe calculator…', '__cauta__')
        d = Alege(s, 'Deschide un set ' + s.nume, lambda t: [INC] + [x for x in L if t.lower() in x[0].lower()])

        def tasta(e):
            if e.GetKeyCode() in (wx.WXK_DELETE, wx.WXK_NUMPAD_DELETE) and wx.Window.FindFocus() is d.l and d.val() and d.val() != '__cauta__':
                try:
                    if s.sterge_set(d, d.val()):
                        L[:] = [(x['nume'], x['id']) for x in s.seturi()]
                        i = d.l.GetSelection()
                        d.umple()
                        if d.L:
                            d.l.SetSelection(min(i, len(d.L) - 1))
                        d.l.SetFocus()
                except Exception as x:
                    eroare(d, x)
                return
            d.tasta(e)
        d.Bind(wx.EVT_CHAR_HOOK, tasta)

        d.l.SetFocus()
        v = d.cere()
        if v == '__cauta__':
            if s.fel == 'kronos':
                f = wx.FileDialog(s, 'Alege fișierul PCG', wildcard='Set Kronos (*.PCG)|*.PCG;*.pcg', style=wx.FD_OPEN | wx.FD_FILE_MUST_EXIST)
            else:
                f = wx.DirDialog(s, 'Alege folderul %s' % EXT[s.fel], style=wx.DD_DIR_MUST_EXIST)
            v = f.GetPath() if f.ShowModal() == wx.ID_OK else None
            f.Destroy()
        if v:
            try:
                s.deschide(v)
                s.nb.SetFocus()
            except Exception as e:
                eroare(s, e)

    def mele(s):
        """Seturile încărcate în aplicație (copiile tale de lucru)."""
        return [(x['nume'][:-len(', copia mea')] if x['nume'].endswith(', copia mea') else x['nume'], x['id'])
                for x in s.mod.gaseste_seturi([lucru(s.fel)])
                if os.path.normcase(os.path.abspath(x['id'])) not in set(SETARI.get('ascunse', []))]

    def _tasta_buton(s, e):
        """Pe butonul setului: stânga și dreapta trec prin seturile încărcate, Delete îl scoate din aplicație."""
        k = e.GetKeyCode()
        if k in (wx.WXK_LEFT, wx.WXK_RIGHT) and not e.HasAnyModifiers():
            L = s.mele()
            if not L:
                spune('Nu ai seturi încărcate')
                return
            ids = [os.path.normcase(os.path.abspath(x[1])) for x in L]
            acum = s._sari_tinta if s._sari_tinta is not None else (ids.index(os.path.normcase(os.path.abspath(s.ed.id))) if s.ed and os.path.normcase(os.path.abspath(s.ed.id)) in ids else -1)
            n = acum + (1 if k == wx.WXK_RIGHT else -1)
            if len(L) == 1 and acum == 0:
                spune('E singurul set încărcat')
                return
            if n < 0 or n >= len(L):
                spune('Primul' if n < 0 else 'Ultimul')
                return
            s._sari_tinta = n
            spune(L[n][0])
            if s._sari_ceas:
                s._sari_ceas.Stop()
            s._sari_ceas = wx.CallLater(700, s._sari, L[n][1])
            return
        if k in (wx.WXK_DELETE, wx.WXK_NUMPAD_DELETE) and not e.HasAnyModifiers():
            if s.ed:
                try:
                    s.sterge_set(s, s.ed.id)
                except Exception as x:
                    eroare(s, x)
                s.but.SetFocus()
            return
        e.Skip()

    def _sari(s, sid):
        s._sari_tinta = None
        if s.ed and os.path.normcase(os.path.abspath(s.ed.id)) == os.path.normcase(os.path.abspath(sid)):
            return
        if not s.gata_de_inchis():
            return
        try:
            s.deschide(sid)
            s.but.SetFocus()
        except Exception as x:
            eroare(s, x)

    def sterge_set(s, parinte, sid):
        """Delete: setul dispare doar din aplicație. Fișierele rămân pe laptop, neatinse."""
        if s.live and sid == s.ed.id:
            spune('Ctrl+K iese din Kronos Live')
            return False
        nume = os.path.basename(os.path.dirname(sid) if s.fel == 'kronos' else sid)
        if not intreaba(parinte, 'Scot setul %s din aplicație?' % nume, 'Scoate', 'Renunță'):
            return False
        cheie = os.path.normcase(os.path.abspath(sid))
        if s.ed and os.path.normcase(os.path.abspath(s.ed.id)) == cheie:
            s._pune_ed(None)
            s.but.SetLabel('Deschide un set…')
            SETARI[s.fel + '_set'] = ''
        A = SETARI.setdefault('ascunse', [])
        if cheie not in A:
            A.append(cheie)
        scrie_setari()
        s.cadru.titlu()
        spune('Scos din aplicație')
        return True

    # --- salvare
    def salveaza(s):
        if not s.ed:
            return False
        if not s.ed.modificat:
            if s.live and s.ed.de_dus_acum():
                return s.du_in_set()
            spune('Nu e nimic de salvat')
            return True
        if s.fel == 'kronos' and s.ed.schimbat_pe_disc() and not intreaba(s, 'Setul s-a schimbat pe disc de când l-ai deschis. Scriu peste?', 'Scrie peste', 'Renunță'):
            return False
        try:
            lucreaza(s.cadru, 'Salvez în Kronos' if s.live else 'Salvez', lambda p: (s.pastreaza_copia(), s.ed.salveaza(None, p)))
        except Exception as e:
            eroare(s, e)
            return False
        s.cadru.titlu()
        spune('Salvat în Kronos' if s.live else 'Salvat')
        if s.live:
            s.du_in_set()               # în Kronos e deja salvat, orice s-ar alege aici
        return True

    def du_in_set(s):
        """Ce s-a salvat în Kronos Live, pus la cerere și în setul de pe laptop, cel deschis înainte de Ctrl+K."""
        import kronos_trimite as kt
        ed, sid = s.ed, SETARI[s.fel + '_set']
        L = ed.de_dus_acum()
        if not L or not sid or not os.path.exists(sid):
            return True
        folder = os.path.basename(os.path.dirname(sid))
        loc = lambda c: 'set list-ul %d, %s' % (c[2], ed.lista_nume(c[2]) or 'fără nume') if c[0] == 'lista' else ed.nume(*c)
        cate = loc(L[0]) if len(L) == 1 else kt.spus(L)
        if not intreaba(s, 'Salvat în Kronos. Pun ce ai schimbat și în setul %s de pe laptop? %s.' % (folder, cate[:1].upper() + cate[1:]), 'Pune și în set', 'Doar în Kronos'):
            ed.de_dus.clear()
            return True
        try:
            sid = s.copie_de_lucru(sid)
            e, bune, altfel, nu = lucreaza(s.cadru, 'Deschid setul', lambda p: ed.pregateste_ducerea(sid, p))
            if altfel:
                N = ', '.join(loc(c) for c in altfel[:3]) + (' și încă %d' % (len(altfel) - 3) if len(altfel) > 3 else '')
                r = intreaba(s, 'În set era altceva decât în Kronos la: %s. Înlocuiesc și acolo cu ce e în Kronos?' % N, 'Înlocuiește', 'Lasă cum e în set', True)
                if r is None:
                    spune('Setul a rămas cum era')
                    return True
                if r:
                    bune += altfel
            if bune:
                lucreaza(s.cadru, 'Salvez setul', lambda p: ed.du_in_set(e, bune))
            ed.de_dus.clear()
        except Exception as x:
            eroare(s, x)                # rămân de dus: Ctrl+S întreabă din nou
            return True
        if nu:
            anunt(s, 'Nu au loc în setul %s, că banca lipsește sau e de alt fel: %s. În Kronos sunt salvate.' % (folder, kt.spus(nu)))
        spune('Salvat în Kronos și în setul %s' % folder if bune else 'Setul a rămas cum era' if altfel or nu else 'Setul avea deja schimbările')
        return True

    def cere_nume_nou(s):
        t = cere_text(s, 'Numele setului nou:', s.ed.nume_set + ' nou')
        t = nume_folder(t) if t else None
        if not t:
            return None
        if s.fel in EXT and not t.upper().endswith(EXT[s.fel]):
            t += EXT[s.fel]
        c = os.path.join(lucru(s.fel), t)
        if os.path.exists(c):
            raise ValueError('Există deja %s.' % t)
        return c

    def din_orga(s, live=None):
        """Din Kronos în calculator: un set nou, cu ce e bifat. live: memoria orgii deja deschisă; altfel se citește acum."""
        import din_kronos
        if not live and not s.cadru.cauta_kronos(tacut=False):
            return
        d = din_kronos.Ce(s, time.strftime('Din Kronos %Y-%m-%d'), lucru(s.fel))
        v = d.cere()
        if not v:
            return
        cale, ce = v
        e = live
        try:
            e = e or s.citeste_orga(True)
            if not e:
                return
            n = lucreaza(s.cadru, 'Aduc din Kronos', lambda p: e.salveaza(cale, p, ce))
            s.cadru.bip_primit()
            nu = (['setările din Global'] if 'global' in ce and not e.cu_global else []) + (['toate trusele și wave sequence-urile'] if 'truse' in ce and not e.cu_truse else [])
            text = 'Gata, setul %s e în %s.' % (os.path.basename(cale), os.path.dirname(cale))
            if nu:
                text += ' Kronos-ul nu a dat %s. Acolo am lăsat ce era în setul de pe laptop.' % ' și '.join(nu)
            anunt(s, text)
        except Exception as x:
            eroare(s, x)
            return
        finally:
            if e and not live:
                e.inchide()
        if 'sunete' in ce:
            din_kronos.ia_sunetele(s, n)

    def salveaza_ca(s):
        if not s.ed:
            return
        if s.live:
            return s.din_orga(s.ed)
        try:
            c = s.cere_nume_nou()
            if not c:
                return
            n = lucreaza(s.cadru, 'Salvez', lambda p: s.ed.salveaza(c, p))
            s.deschide(n)
            spune('Salvat')
        except Exception as e:
            eroare(s, e)

    def intreaba_salvare(s, text, obligatoriu=False):
        r = intreaba(s, text, 'Salvează', 'Renunță' if obligatoriu else 'Nu salva', renunta=not obligatoriu)
        if r:
            return s.salveaza()
        return r is False and not obligatoriu

    def gata_de_inchis(s):
        if not s.ed or not s.ed.modificat:
            return s.du_in_set() if s.live else True      # scrise cu Ctrl+W, dar neduse în set
        if not s.live:
            return s.intreaba_salvare('Salvez modificările din %s?' % s.ed.nume_set)
        if not s.intreaba_salvare('Salvez în Kronos ce ai schimbat?'):
            return False
        if s.ed.modificat:              # Nu salva: Kronos-ul primește înapoi ce era
            try:
                lucreaza(s.cadru, 'Pun înapoi ce era', s.ed.renunta)
            except Exception as e:
                eroare(s, ValueError('%s Oprește și pornește Kronos-ul, și are iar ce avea.' % e))
                s.ed.salvat[:] = s.ed.d
                s.ed.de_dus.clear()         # nu mai știm sigur ce e în Kronos
            s.schimbat()
            s.du_in_set()
        return True

    # --- comenzi generale
    def pas_istoric(s, refa):
        if not s.ed:
            return
        e = s.ed.refa() if refa else s.ed.anuleaza()
        if e is None:
            spune('Nimic de refăcut' if refa else 'Nimic de anulat')
            return
        s.clip = None
        s.schimbat()
        s.arata()
        spune('%s: %s' % ('Refăcut' if refa else 'Anulat', e))

    de_unde = None      # (setul, sample-ul, rândul) din „Folosit de”, unde te întoarce Alt+Stânga

    def inapoi(s):
        k = next((k for k, p in enumerate(s.pagini) if isinstance(p, Sampleuri)), None)
        if k is None or not s.de_unde or s.de_unde[0] is not s.ed:
            s.de_unde = None
            spune('Nu ai de unde să te întorci')
            return
        s.nb.SetSelection(k)
        wx.CallAfter(s.pagini[k].sigur, lambda: s.pagini[k].inapoi(*s.de_unde[1:]))

    def du_te(s, tip, b, i):
        if tip == 'lista':
            k = next(k for k, p in enumerate(s.pagini) if hasattr(p, 'du_te_slot'))
            s.nb.SetSelection(k)
            s.pagini[k].du_te_slot(b, i)
            return
        for k, p in enumerate(s.pagini):
            if getattr(p, 'tip', None) == tip and hasattr(p, 'du_te'):
                s.nb.SetSelection(k)
                p.du_te(b, i)

    def cauta(s, tot=False):
        """Ctrl+F: întâi ce e în tabul în care ești (în Sample-uri, doar sample-urile). tot, Ctrl+Shift+F: peste tot, cu sample-uri."""
        if not s.ed:
            return
        T = {'kronos': ('combi', 'prog'), 'pa': ('perf', 'style', 'sunet', 'pad'), 'pa5': ('piesa',)}[s.fel]
        N = dict(combi='combi', prog='program', perf='performance', style='style', sunet='sunet', pad='pad', piesa='piesa')
        p = s.nb.GetCurrentPage()
        ps = next((x for x in s.pagini if isinstance(x, Sampleuri)), None)
        doar_ms = p is ps and ps is not None and not tot
        aici = getattr(p, 'tip', None)
        T = tuple(sorted(T, key=lambda x: x != aici))
        ms = [(n, kronos_edit._simplu(n), k, o) for k, n, o, _ in s.ed.sampleuri()] if ps and (tot or doar_ms) else []

        def optiuni(t):
            if not t:
                return []
            x = kronos_edit._simplu(t)
            M = [('%s, sample, %s' % (n, kl.mb(o)), ('ms', k)) for n, m, k, o in ms if x in m]
            if doar_ms:
                return M
            L = [('%s, %s, slotul %d' % (n, s.ed.lista_nume(L) or 'set list-ul %d' % L, i), ('slot', L, i)) for L, i, n in s.ed.cauta_sloturi(t)] if s.fel == 'kronos' else []
            B = [('%s, %s %s' % (s.ed.nume(*x), N[x[0]], s.ed.poz(*x[1:])), x) for x in s.ed.cauta(t, T)]
            return (B + L if aici in T else L + B) + M
        v = Alege(s, 'Caută în sample-uri' if doar_ms else 'Caută peste tot' if tot else 'Caută în set', optiuni).cere()
        if v and v[0] == 'slot':
            p = next(p for p in s.pagini if isinstance(p, SetListuri))
            s.nb.SetSelection(s.pagini.index(p))
            p.du_te_slot(*v[1:])
        elif v and v[0] == 'ms':
            s.nb.SetSelection(s.pagini.index(ps))
            ps.du_te(v[1])
        elif v:
            s.du_te(*v)


class Setari(wx.ScrolledWindow):
    def __init__(s, parinte, cadru):
        super().__init__(parinte)
        s.SetScrollRate(0, 12)
        s.cadru = cadru
        b = wx.BoxSizer(wx.VERTICAL)
        for fel, nume in FELURI:
            l = eticheta(s, b, 'Foldere cu seturi %s:' % nume, lambda: wx.ListBox(s, size=(-1, 70)))
            l.Set(SETARI[fel + '_dirs'])
            h = wx.BoxSizer(wx.HORIZONTAL)
            for t, f in (('Adaugă folder %s…' % nume, lambda e, fel=fel, l=l: s.adauga(fel, l)), ('Scoate folderul', lambda e, fel=fel, l=l: s.scoate(fel, l))):
                x = wx.Button(s, label=t)
                x.Bind(wx.EVT_BUTTON, f)
                h.Add(x, 0, wx.ALL, 4)
            b.Add(h)
            t = eticheta(s, b, 'Seturile noi %s se salvează în:' % nume, lambda: wx.TextCtrl(s, value=SETARI[fel + '_out'], style=wx.TE_READONLY))
            x = wx.Button(s, label='Alt folder pentru seturi noi %s…' % nume)
            x.Bind(wx.EVT_BUTTON, lambda e, fel=fel, t=t: s.iesire(fel, t))
            b.Add(x, 0, wx.ALL, 4)
        for cheie, t in (('nume_in_liste', 'Când redenumesc un sunet, schimbă-i numele și în set list-uri'), ('sw_octava', 'La ce aduc pe Kronos, pune SW1 și SW2 pe octavă')):
            c = wx.CheckBox(s, label=t)
            c.SetValue(SETARI[cheie])
            c.Bind(wx.EVT_CHECKBOX, lambda e, k=cheie: s.pune(k, e.IsChecked()))
            b.Add(c, 0, wx.ALL, 6)
        c = eticheta(s, b, 'Programele timbrelor aduse pe Kronos merg în banca:', lambda: wx.Choice(s, choices=kl.BANCI_TIMBRE))
        c.SetStringSelection(SETARI['banca_timbre'])
        c.Bind(wx.EVT_CHOICE, lambda e: s.pune('banca_timbre', e.GetString()))
        c = eticheta(s, b, 'Canalul global MIDI al Kronos-ului (Global, MIDI):', lambda: wx.Choice(s, choices=[str(i) for i in range(1, 17)]))
        c.SetSelection(SETARI.get('kronos_canal', 0))
        c.Bind(wx.EVT_CHOICE, lambda e: s.pune('kronos_canal', e.GetSelection()))
        lb = eticheta(s, b, 'Memoria liberă pe Kronos fără set încărcat, în MB (din Global, Free Sample Memory; 0 dacă nu știi):', lambda: wx.SpinCtrl(s, min=0, max=8000, initial=int(SETARI.get('kronos_liber_mb', 0))))
        lb.Bind(wx.EVT_SPINCTRL, lambda e: s.pune('kronos_liber_mb', e.GetPosition()))
        lb.Bind(wx.EVT_TEXT, lambda e: s.pune('kronos_liber_mb', lb.GetValue()))
        x = wx.Button(s, label='Caută actualizări')
        x.Bind(wx.EVT_BUTTON, lambda e: cadru.actualizari(True))
        b.Add(x, 0, wx.ALL, 6)
        eticheta(s, b, 'Versiunea:', lambda: wx.TextCtrl(s, value=versiune(), style=wx.TE_READONLY))
        s.SetSizer(b)

    def pune(s, k, v):
        SETARI[k] = v
        scrie_setari()

    def _dir(s, titlu):
        d = wx.DirDialog(s, titlu, style=wx.DD_DIR_MUST_EXIST)
        r = d.GetPath() if d.ShowModal() == wx.ID_OK else None
        d.Destroy()
        return r

    def adauga(s, fel, l):
        p = s._dir('Alege folderul')
        if p and p not in SETARI[fel + '_dirs']:
            s.pune(fel + '_dirs', SETARI[fel + '_dirs'] + [p])
            l.Set(SETARI[fel + '_dirs'])
            next(x for x in s.cadru.sectiuni if x.fel == fel).schimbat()

    def scoate(s, fel, l):
        i = l.GetSelection()
        if i >= 0:
            L = list(SETARI[fel + '_dirs'])
            L.pop(i)
            s.pune(fel + '_dirs', L)
            l.Set(L)

    def iesire(s, fel, t):
        p = s._dir('Alege folderul')
        if p:
            s.pune(fel + '_out', p)
            t.SetValue(p)


class Cadru(wx.Frame):
    def __init__(s):
        super().__init__(None, title=TITLU, size=(980, 760))
        s.CreateStatusBar()
        s.stare = True
        s.nb = wx.Notebook(s)
        s.sectiuni = [Sectiune(s.nb, s, f, n) for f, n in FELURI]
        for x in s.sectiuni:
            s.nb.AddPage(x, x.nume)
        s.meniu()
        s.ajutor = Ajutor(s.nb, s)
        s.nb.AddPage(s.ajutor, 'Ajutor')
        s.nb.AddPage(Setari(s.nb, s), 'Setări')
        s.incercat = set()
        s.inceput = False
        s.pregatita = None      # actualizarea descărcată, care se instalează la închidere
        s.kronos = None         # legătura prin cablu cu Kronos-ul (Ctrl+K)
        s.k_transp, s._incercat_k = 0, 0
        s.transpuse = {}        # {(sunetul, setul sau 0): (semitonuri, transpunerea timbrelor înainte)}
        s.comele = {}           # sunetele pe care ai pornit coma: {(tip, banca, nr): tonul}
        wx.CallLater(2500, s.cauta_kronos)
        s.nb.SetSelection(SETARI['tab'] if SETARI['tab'] in range(len(FELURI)) else 0)
        s.nb.Bind(wx.EVT_NOTEBOOK_PAGE_CHANGED, lambda e: (e.Skip(), e.GetEventObject() is s.nb and wx.CallAfter(s.arata)))
        s.Bind(wx.EVT_CLOSE, s.inchide)
        s.Bind(wx.EVT_CHAR_HOOK, s._tasta_rapida)

        s.ceas = wx.Timer(s)
        s.Bind(wx.EVT_TIMER, lambda e: s.actualizari(False), s.ceas)
        s.ceas.Start(30 * 60 * 1000)
        wx.CallAfter(s.porneste)

    def meniu(s):
        mb = wx.MenuBar()

        def m(nume, L):
            x = wx.Menu()
            for t, f in L:
                if t is None:
                    x.AppendSeparator()
                    continue
                it = x.Append(wx.ID_ANY, t)
                s.Bind(wx.EVT_MENU, lambda e, f=f: f(), it)
            mb.Append(x, nume)
        c = lambda f: lambda: s.sec() and getattr(s.sec(), f)()
        m('&Fișier', [('&Deschide un set…\tCtrl+O', c('alege')), ('&Salvează\tCtrl+S', c('salveaza')), ('Salvează ca set &nou…\tCtrl+Shift+S', c('salveaza_ca')),
                      ('&Copiile setului, ultimele zece salvări…', c('copii')),
                      (None, None), ('&Ieșire\tAlt+F4', s.Close)])
        m('&Kronos', [('Kronos Live, pornit sau oprit\tCtrl+K', s.kronos_live),
                      ('Kronos Accessible Screen, ecranul orgii prin cablul de rețea\tCtrl+R', s.ecranul),
                      ('Spune ce schimb pe Kronos, pornit sau oprit\tCtrl+Shift+K', s.comuta_spus),
                      ('Cursorul merge după Kronos, pornit sau oprit\tCtrl+Shift+U', s.comuta_urmarire),
                      ('Bip când ajunge ceva pe Kronos sau din Kronos, pornit sau oprit\tCtrl+Shift+B', s.comuta_bip),
                      ('Scala: coma, terța, tonul…\tF5', s.fereastra_scala),
                      ('Transpunerea…\tF6', s.fereastra_transp),
                      ('Timbrele sau oscilatoarele a ce cântă: volum, mut, solo…\tF7', s.fereastra_timbre),
                      ('Efectele: reverb, delay, pornite, oprite, intensitate…\tF8', s.fereastra_efecte),
                      ('Ribbon-ul: câte semitonuri, filtrul, volumul, pe ce timbre…\tF9', s.fereastra_ribbon),
                      ('Încearcă pe orgă sunete din fabrică sau din alt set…\tCtrl+Shift+E', s.incearca),
                      ('Împarte clapele, un sunet la stânga și altul la dreapta…\tCtrl+Shift+N', s.imparte),
                      ('Program sau combi nou din WAV-uri…', s.din_wav),
                      ('Write: scrie pe Kronos sunetul ales\tCtrl+W', s.write_kronos),
                      ('&Trimite din set în Kronos, iar în Kronos Live din Kronos în calculator…\tCtrl+Shift+W', s.trimite_in_kronos),
                      ('&Pune înapoi ce era pe Kronos înainte de ultima trimitere', s.inapoi_kronos)])
        m('&Editare', [('&Anulează\tCtrl+Z', lambda: s.sec() and s.sec().pas_istoric(False)), ('&Refă\tCtrl+Y', lambda: s.sec() and s.sec().pas_istoric(True)),
                       (None, None), ('&Caută în set sau în ajutor…\tCtrl+F', lambda: s.sec().cauta() if s.sec() else s.ajutor.cauta() if s.nb.GetCurrentPage() is s.ajutor else None),
                       ('Caută &peste tot, și în sample-uri…\tCtrl+Shift+F', lambda: s.sec() and s.sec().cauta(True)),
                       ('Înapoi la sample-ul de la care ai plecat\tAlt+Left', c('inapoi'))])
        m('&Taburi', [('%s\tCtrl+%d' % (n, k + 1), lambda k=k: s.tab(k)) for k, n in enumerate([n for _, n in FELURI] + ['Ajutor', 'Setări'])])
        m('A&jutor', [('Ajutor pentru lista în care ești\tF1', s.f1), ('Tot ajutorul\tShift+F1', s.arata_ajutor)])
        s.SetMenuBar(mb)
        # Alt+1, Alt+2… = taburile din secțiune; Alt+0 = al zecelea
        A_ = []
        for k in range(10):
            i = wx.NewIdRef()
            s.Bind(wx.EVT_MENU, lambda e, k=k: s.subtab(k), id=i)
            A_.append((wx.ACCEL_ALT, ord('1') + k if k < 9 else ord('0'), i))
        s.SetAcceleratorTable(wx.AcceleratorTable(A_))

    def cauta_kronos(s, tacut=True):
        """Kronos-ul se leagă singur când e conectat cu cablul."""
        if s.kronos:
            return s.kronos
        if time.time() - s._incercat_k < 3:
            return None
        s._incercat_k = time.time()
        try:
            if os.environ.get('SSM_KRONOS_PROBA'):
                import kronos_fals
                s.kronos = kronos_fals.Kronos(os.environ['SSM_KRONOS_PROBA'], lambda *a: wx.CallAfter(s.de_pe_kronos, *a))
            else:
                s.kronos = kronos_midi.Kronos(lambda *a: wx.CallAfter(s.de_pe_kronos, *a), SETARI.get('kronos_canal', 0),
                                              SETARI.get('kronos_out'), SETARI.get('kronos_in'))
            if not tacut:
                spune('Kronos găsit')
            wx.CallLater(1500, s.sectiuni[0].la_fel_ca_orga)
        except Exception as e:
            s.kronos = None
            if not isinstance(e, ValueError) and not isinstance(e, ImportError):
                noteaza_eroarea()
            if not tacut:
                spune(str(e))
        return s.kronos

    def comuta_bip(s):
        SETARI['kronos_bip'] = not SETARI.get('kronos_bip', False)
        scrie_setari()
        spune('Bip pornit' if SETARI['kronos_bip'] else 'Bip oprit')
        s.bip()

    _bip_t = 0

    def bip_primit(s):
        """A ajuns ceva din Kronos în laptop: același bip, dar mai jos."""
        if SETARI.get('kronos_bip', False) and time.time() - s._bip_t > .12:
            s._bip_t = time.time()
            bip(1000)

    def bip(s):
        """Bipul adevărat al Kronos-ului se face doar la atingerea ecranului, nu are comandă MIDI: acesta e al aplicației."""
        if SETARI.get('kronos_bip', False) and time.time() - s._bip_t > .12:
            s._bip_t = time.time()
            bip()

    def comuta_spus(s):
        SETARI['kronos_spune'] = not SETARI.get('kronos_spune', True)
        scrie_setari()
        spune('Spun ce schimbi pe Kronos' if SETARI['kronos_spune'] else 'Nu mai spun ce schimbi pe Kronos')

    def comuta_urmarire(s):
        SETARI['kronos_urmeaza'] = not SETARI.get('kronos_urmeaza', True)
        scrie_setari()
        spune('Cursorul merge după Kronos' if SETARI['kronos_urmeaza'] else 'Cursorul nu mai merge după Kronos')

    _urmez = None       # (tip, banca, nr) unde duc cursorul acum: lista nu trimite locul acesta înapoi spre Kronos

    def urmeaza(s, tip, banca, nr):
        """Ai schimbat sunetul pe orgă: cursorul se duce pe el. Întoarce True dacă NVDA îl citește singur din listă."""
        x = s.sectiuni[0]
        p = x.nb.GetCurrentPage()
        if not s.IsShown() or not SETARI.get('kronos_urmeaza', True) or not x.ed or s.sec() is not x or not s.IsEnabled() or any(isinstance(w, wx.Dialog) and w.IsShown() for w in wx.GetTopLevelWindows()):
            return False
        if not isinstance(p, SetListuri) and getattr(p, 'tip', None) not in ('combi', 'prog'):
            return False                    # în Global, Compară, Sample-uri lucrezi la altceva
        f = wx.Window.FindFocus()
        s._urmez = tip, banca, nr
        try:
            if tip == 'lista':
                if not 0 <= banca < x.ed.nr_liste:
                    return False
                q = x.pagini[0]
            else:
                if banca not in (x.ed.p.pidx if tip == 'prog' else x.ed.p.cidx) or nr >= x.ed.p.count(tip, banca):
                    return False
                q = next(q for q in x.pagini if getattr(q, 'tip', None) == tip)
            if q is not p:
                x.nb.SetSelection(x.pagini.index(q))
            mutat = q.urmeaza(banca, nr)
            if f is not q.l:
                q.l.SetFocus()
            return (mutat or f is not q.l) and s.IsActive()
        finally:
            wx.CallLater(150, s._gata_urmarirea, s._urmez)

    def _gata_urmarirea(s, v):
        if s._urmez == v:
            s._urmez = None

    def spus_kronos(s, t):
        if SETARI.get('kronos_spune', True):
            spune(t)

    def kronos_live(s):
        """Kronos Live: memoria Kronos-ului, deschisă ca un set. Ctrl+K intră și iese."""
        x = s.sectiuni[0]
        if s.nb.GetSelection() != 0:
            s.incercat.add('kronos')
            s.nb.SetSelection(0)
        x.iese_live() if x.live else x.intra_live()
        if not x.ed:                    # n-a mers: rămâne ultimul set
            s.incercat.discard('kronos')
            s.arata()
        if wx.Window.FindFocus() is None or not x.IsDescendant(wx.Window.FindFocus()):
            x.nb.SetFocus()

    ecran_k = None      # fereastra Kronos Accessible Screen, făcută la primul Ctrl+R

    def ecranul(s):
        """Ctrl+R: în locul aplicației apare ecranul Kronos-ului, cu tastele lui. Tot Ctrl+R te aduce înapoi, unde erai."""
        if s.sec() in s.sectiuni[1:]:
            return spune('Ecranul Kronos-ului se deschide din partea de Kronos, Control 1')
        try:
            if not s.ecran_k:
                from kas.fereastra import Cadru as Ecranul
                s.ecran_k = Ecranul(s.din_ecran)
            s._focus_ecran = wx.Window.FindFocus()
            s.ecran_k.intra()
            s.Hide()
        except Exception as e:
            s.Show()
            eroare(s, e)

    def din_ecran(s):
        s.Show()
        s.Raise()
        f = s._focus_ecran
        (f if f and f.IsShownOnScreen() else s.nb).SetFocus()
        wx.CallLater(350, spune, 'Kronos Accessible Screen disabled')

    def leaga_live(s, din_nou=False):
        """Legătura pentru Kronos Live; din_nou: cea veche nu mai răspunde."""
        if din_nou and s.kronos:
            s.kronos.inchide()
            s.kronos = None
        if not s.kronos:
            s._incercat_k = 0
        return s.cauta_kronos()

    def f1(s):
        w = wx.Window.FindFocus()
        if hasattr(w, 'ajutor_lista'):
            w.ajutor_lista()
        else:
            s.arata_ajutor()

    def arata_ajutor(s):
        x = s.sec()
        cheie = (x.fel, x.nb.GetPageText(x.nb.GetSelection())) if x else None
        if cheie and x.live:
            cheie = 'live'
        s.nb.SetSelection(len(FELURI))
        s.ajutor.du_te(cheie)

    # --- favorite și semnul de pe Backspace
    acum = None         # (tip, banca, nr) al sunetului pe care e Kronos-ul, din orgă sau din aplicație
    semn = None         # dict(nume, loc)

    def _pot_taste(s):
        x, w = s.sectiuni[0], wx.Window.FindFocus()
        return s.sec() is x and x.ed and not (isinstance(w, wx.SpinCtrl) or isinstance(w, wx.TextCtrl) and w.IsEditable())

    def favorit_pe(s, e):
        """Tasta unui favorit: trece pe el și întoarce True."""
        k = e.GetModifiers() & (wx.MOD_ALT | wx.MOD_CONTROL | wx.MOD_SHIFT), e.GetKeyCode()
        f = next((f for f in SETARI.get('favorite', []) if f['tasta'] and tuple(f['tasta']) == k), None)
        if not f or not s._pot_taste():
            return False
        if k[1] in favorite.FARA:               # cu Tab, Enter și săgețile umbli prin aplicație: ca favorite merg doar din lista Favorite
            p = s.sec().nb.GetCurrentPage()
            if not isinstance(p, favorite.Favorite) or wx.Window.FindFocus() is not p.l:
                return False
        try:
            s.la_favorit(f)
        except Exception as x:
            eroare(s, x)
        return True

    def _tasta_rapida(s, e):
        k = e.GetModifiers() & (wx.MOD_ALT | wx.MOD_CONTROL | wx.MOD_SHIFT), e.GetKeyCode()
        if s.favorit_pe(e):
            return
        if not s._pot_taste():
            return e.Skip()
        try:
            if k == (0, wx.WXK_BACK):
                if getattr(e, 'IsAutoRepeat', lambda: False)():
                    return                      # ținută apăsată nu înseamnă de două ori
                s.la_semn()
            elif k == (wx.MOD_SHIFT, wx.WXK_BACK):
                s.pune_semn()
            else:
                e.Skip()
        except Exception as x:
            eroare(s, x)

    def ce_face_tasta(s, k):
        """Ce comandă din aplicație are tasta asta, sau None."""
        n = favorite.nume_tasta(k).lower()
        if k[1] == wx.WXK_BACK and k[0] in (0, wx.MOD_SHIFT):
            return 'semnul la care te întorci'
        if k == (wx.MOD_ALT, wx.WXK_LEFT):
            return 'înapoi la sample'
        mb = s.GetMenuBar()
        for m in range(mb.GetMenuCount()):
            for it in mb.GetMenu(m).GetMenuItems():
                t = it.GetItemLabel().replace('&', '').split('\t')
                if len(t) > 1 and t[1].lower() == n:
                    return t[0].rstrip('…')
        x = s.sectiuni[0]
        for i, p in enumerate(x.pagini):
            if k == (wx.MOD_ALT, ord('0') + (i + 1) % 10) and i < 10:
                return 'tabul ' + x.nb.GetPageText(i)
            for lista, T in p.taste.items():
                if k in T:
                    L = next((L for nl, L in getattr(p, 'toate_comenzile', []) if nl == lista.GetName()), [])
                    return next((t.rstrip('…') for t, sc in L if sc.lower() == n), 'o comandă') + ', în ' + x.nb.GetPageText(i)
        return None

    def sari_la(s, v, nume):
        """Orga trece pe loc, iar cursorul după ea."""
        ed = s.ed_kronos()
        if not s.cauta_kronos():
            raise ValueError('Nu găsesc Kronos-ul. Verifică cablul USB și că e pornit.')
        s._urmez = None
        s.la_kronos(*v, ed.slot_tinta(*v[1:])) if v[0] == 'lista' else s.la_kronos(*v)
        if not s.urmeaza(*v):
            spune(nume)

    def la_favorit(s, f):
        v = favorite.gaseste(s.ed_kronos(), f)
        if not v:
            raise ValueError('%s nu e în setul deschis.' % f['nume'])
        s.sari_la(v, f['nume'])

    def pune_semn(s):
        ed = s.ed_kronos()
        v = s.acum
        if not v:
            p = s.sectiuni[0].nb.GetCurrentPage()
            v = ('lista', p.L, p.foc()) if isinstance(p, SetListuri) else p.sunet_ales() if hasattr(p, 'sunet_ales') else None
        nume = v and favorite.eticheta_sunet(ed, v)
        if not nume:
            raise ValueError('Nu știu ce cântă acum. Alege o dată sunetul pe orgă sau în aplicație.')
        s.semn = dict(nume=nume, loc=list(v))
        spune('Semn pus pe ' + nume)

    _semn_t = None      # (când s-a terminat Backspace-ul dinainte, pe ce sunet erai înainte de el)

    def la_semn(s):
        """Prima apăsare pune semnul, următoarele te întorc la el. De două ori repede îl scoate și rămâi unde erai."""
        inainte, erai, s._semn_t = s._semn_t, s.acum, None
        if s.semn and inainte and time.monotonic() - inainte[0] < .45:
            s.semn = None
            if inainte[1] and inainte[1] != s.acum:
                s.sari_la(inainte[1], '')
            wx.CallLater(150, spune, 'Semn scos')
            return
        if not s.semn:
            s.pune_semn()
        else:
            v = favorite.gaseste(s.ed_kronos(), s.semn)
            if not v:
                raise ValueError('%s, unde era semnul, nu e în setul deschis. Shift+Backspace pune semnul în altă parte.' % s.semn['nume'])
            if v == s.acum:
                spune('Ești pe semn, ' + s.semn['nume'])
            else:
                s.sari_la(v, s.semn['nume'])
        s._semn_t = time.monotonic(), erai      # de la sfârșit: trecerea orgii poate dura

    def favorit_nou(s, parinte, v):
        favorite.pune(parinte, s, s.ed_kronos(), v)

    def imparte(s):
        from imparte import imparte
        try:
            if s.sec() is not s.sectiuni[0]:
                raise ValueError('Împărțirea clapelor merge la seturile de Kronos.')
            imparte(s)
        except Exception as e:
            eroare(s, e)

    def din_wav(s):
        from din_wav import din_wav
        try:
            s.nb.SetSelection(0)
            din_wav(s.sectiuni[0])
        except Exception as e:
            eroare(s, e)

    def ed_kronos(s):
        return s.sectiuni[0].ed

    def set_schimbat(s):
        s.sectiuni[0].schimbat()

    def pe_kronos(s, f):
        k = s.cauta_kronos()
        if k:
            try:
                f(k)
                s.bip()
            except Exception:
                noteaza_eroarea()
                s.kronos = None
                spune('Kronos-ul nu mai răspunde')

    def sunet_curent(s):
        """Sunetul pe care stai în aplicație (slot, combi sau program), altfel cel ales pe Kronos."""
        sec = s.sectiuni[0]
        p = sec.nb.GetCurrentPage() if sec.ed else None
        try:
            if p is not None and hasattr(p, 'sunet_ales'):
                v = p.sunet_ales()
                if v:
                    return v
        except Exception:
            pass
        return s.kronos._ultim if s.kronos else None

    def _sunet_sau_spune(s):
        v = s.sunet_curent()
        if not v:
            spune('Alege întâi un combi sau un program, în set sau pe Kronos')
        return v

    def fereastra_scala(s):
        v = s._ce_canta()
        if v:
            import live
            s._fereastra_vie(live.Scala, v)

    def fereastra_transp(s):
        v = s._ce_canta()
        if v:
            import live
            s._fereastra_vie(live.Transpunere, v)

    timbru_tinut = None         # timbrul tăiat sau copiat

    def canal_kronos(s):
        return SETARI.get('kronos_canal', 0)

    def fereastra_timbre(s):
        x, ed = s.sectiuni[0], s.ed_kronos()
        if not ed:
            return spune('Deschide întâi un set Kronos, sau intră în Kronos Live cu Ctrl+K')
        v = s._ce_canta()
        if not v:
            return
        if v[1] not in (ed.p.pidx if v[0] == 'prog' else ed.p.cidx) or ed.e_gol(*v):
            return spune('Sunetul acesta nu e în setul deschis')
        from oscilatoare import Oscilatoare
        from timbre import Timbre
        (Timbre if v[0] == 'combi' else Oscilatoare)(s, s, ed, v[1], v[2], urmareste=True).arata()
        x.arata()

    def incearca(s):
        x = s.sectiuni[0]
        if not x.ed:
            return spune('Deschide întâi setul tău de Kronos')
        if not s.cauta_kronos(tacut=False):
            return
        from incearca import Incearca
        Incearca(s, x).arata()
        x.arata()

    def fereastra_efecte(s):
        ed = s.ed_kronos()
        if not ed:
            return spune('Deschide întâi un set Kronos, sau intră în Kronos Live cu Ctrl+K')
        v = s._ce_canta()
        if not v:
            return
        if v[1] not in (ed.p.pidx if v[0] == 'prog' else ed.p.cidx) or ed.e_gol(*v):
            return spune('Sunetul acesta nu e în setul deschis')
        from efecte import Efecte
        Efecte(s, s, ed, v, urmareste=True).arata()
        s.sectiuni[0].arata()

    def fereastra_ribbon(s):
        ed = s.ed_kronos()
        if not ed:
            return spune('Deschide întâi un set Kronos, sau intră în Kronos Live cu Ctrl+K')
        v = s._ce_canta()
        if not v:
            return
        if v[1] not in (ed.p.pidx if v[0] == 'prog' else ed.p.cidx) or ed.e_gol(*v):
            return spune('Sunetul acesta nu e în setul deschis')
        from ribon_sunet import Ribbon
        Ribbon(s, s, ed, v, urmareste=True).arata()
        s.sectiuni[0].arata()

    def transpune_global(s, n):
        if n != s.k_transp:
            s.k_transp = n
            s.pe_kronos(lambda k: k.transpune(n))

    def transpune_la(s, v):
        """La schimbarea sunetului: transpunerea din Global se potrivește cu felul ales în F6."""
        mod = SETARI.get('transp_mod', 'fiecare')
        if mod == 'toate' or not v:
            return
        n = 0
        if mod == 'fiecare':
            ed = s.ed_kronos()
            combi = v[0] == 'combi' and ed is not None
            if not (combi and getattr(ed, 'live', False)):          # în Kronos Live combi-ul e transpus chiar în orgă
                n = s.transpuse.get((v, id(ed) if combi else 0), (0, None))[0]
        s.transpune_global(n)

    def _ce_canta(s):
        """Sunetul pentru F5 și F6: cel care cântă chiar acum pe Kronos, altfel cel ales în aplicație."""
        k = s.cauta_kronos()
        try:
            v = k.performanta() if k else None
        except Exception:
            v = None
        return v or s._sunet_sau_spune()

    vie = None          # fereastra F5, F6, Timbre sau Efecte deschisă: când schimbi slotul pe Kronos, trece și ea pe sunetul nou

    def _fereastra_vie(s, F, v):
        s.vie = F(s, v)
        try:
            s.vie.cere()
        finally:
            s.vie = None

    def write_kronos(s):
        k = s.cauta_kronos(tacut=False)
        if not k:
            return
        v = k._ultim or s.sunet_curent()
        if not v:
            spune('Nu știu ce sunet e pe Kronos. Alege-l întâi.')
            return
        tip, b, i = v
        ed = s.ed_kronos()
        nume = ed.nume(tip, b, i) if ed else ''
        if not intreaba(s, 'Scriu pe Kronos %s %s %03d%s, cu tot ce ai schimbat live? Ce era acolo se înlocuiește.' % ('combi-ul' if tip == 'combi' else 'programul', b.replace('-', ''), i, ', ' + nume if nume else ''), 'Scrie', 'Renunță'):
            return
        if k._slot and s.sectiuni[0].live and ed.modificat:         # în modul Set List schimbarea e deja în bancă
            s.sectiuni[0].salveaza()
            return
        k._orig = None
        er = lucreaza(s, 'Scriu pe Kronos', lambda p: k.scrie_curent(tip, b, i))
        if not er and s.sectiuni[0].live:
            try:
                lucreaza(s, 'Scriu pe Kronos', lambda p: ed.reia(tip, b, i))
                s.sectiuni[0]._anunt_live('', True)
            except Exception as e:
                return eroare(s, e)
        spune(er or 'Scris pe Kronos')

    def _trimit(s, k, CE, gata):
        import kronos_trimite as kt
        op = {}
        try:
            n, la_fel = lucreaza(s, 'Trimit în Kronos', lambda p: kt.trimite(k, CE, COPII_KRONOS, p, op), op)
        except ValueError as e:
            return eroare(s, e)
        except Exception:
            noteaza_eroarea()
            s.kronos = None
            return eroare(s, ValueError('S-a rupt legătura cu Kronos-ul. Dacă ceva nu sună bine, oprește-l și pornește-l.'))
        try:
            k.reaplica()
        except Exception:       # datele sunt deja salvate, doar sunetul de acum nu s-a reîncărcat
            noteaza_eroarea()
        F = ('Un loc schimbat' if n == 1 else '%d%s locuri schimbate' % (n, ' de' if n % 100 == 0 or n % 100 > 19 else '')) + (', %d erau deja la fel' % la_fel if la_fel else '')
        anunt(s, '%s. %s. Rămâne așa și după ce oprești orga.' % (gata, F) if n else 'Pe Kronos era deja totul la fel. Nu am schimbat nimic.')

    def trimite_in_kronos(s):
        """Programe, combi-uri, set list-uri și Global din setul deschis, direct în memoria Kronos-ului."""
        import kronos_trimite as kt
        sec = s.sectiuni[0]
        ed = sec.ed
        if not ed or sec.live:
            return sec.din_orga(ed)         # invers: din Kronos în calculator
        p = sec.nb.GetCurrentPage()
        tot = lambda t, b: [(t, b, i) for i in range(ed.p.count(t, b))]
        O = []
        if getattr(p, 'tip', None) in ('combi', 'prog') and getattr(p, 'B', None):
            L = [i for i in p.l.alese() if not ed.e_gol(p.tip, p.banca, i)]
            if L:
                O.append(('Doar %s' % ed.nume(p.tip, p.banca, L[0]) if len(L) == 1 else 'Cele %d sunete alese' % len(L), [(p.tip, p.banca, i) for i in L]))
            O.append(('Toată banca %s de %s' % (p.banca.replace('-', ''), 'combi-uri' if p.tip == 'combi' else 'programe'), tot(p.tip, p.banca)))
        elif isinstance(p, SetListuri) and p.L >= 0:
            t = p.sunet_ales()
            if t and not ed.e_gol(*t):
                O.append(('Doar %s' % ed.nume(*t), [t]))
            O.append(('Set list-ul %03d, %s' % (p.L, ed.lista_nume(p.L) or 'fără nume'), [('lista', '', p.L)]))
        O.append(('Toate programele și combi-urile din set', [x for t, B in (('prog', ed.p.prog_banks()), ('combi', ed.p.combi_banks())) for b in B for x in tot(t, b)]))
        O.append(('Tot setul: programe, combi-uri și set list-uri', O[-1][1] + [('lista', '', L) for L in range(min(128, ed.nr_liste))]))
        if ed.glob is not None:
            G = [('global', '', 0)]
            O += [('Tot setul, cu setările din Global', O[-1][1] + G), ('Doar setările din Global', G)]
        i = alege_din(s, 'Ce trimit în Kronos', [x[0] for x in O] + ['Invers: din Kronos în calculator, într-un set nou…'])
        if i is None:
            return
        if i == len(O):
            return sec.din_orga()
        k = s.cauta_kronos(tacut=False)
        if not k:
            return
        L = O[i][1]
        are = set(L)
        P = [x for x in kt.cu_ce_foloseste(ed, L) if x not in are]
        la_fel = ''
        if P:               # aplicația se uită singură dacă pe orgă sunt aceleași
            try:
                op = {}
                dif = lucreaza(s, 'Verific sunetele de care are nevoie', lambda pr: kt.altfel(k, ed, P, pr, op), op)
            except ValueError as e:
                return eroare(s, e)
            if not dif:
                la_fel = ' Sunetele pe care le folosesc sunt deja la fel pe orgă.'
            else:
                N = [ed.nume(*x) for x in dif]
                r = intreaba(s, 'Am verificat: pe orgă, din cele %d sunete folosite, %d sunt altfel: %s. Le trimit și pe ele?'
                             % (len(P), len(N), ', '.join(N[:5]) + (' și încă %d' % (len(N) - 5) if len(N) > 5 else '')) if len(P) > 1 else
                             'Am verificat: sunetul folosit, %s, e altfel pe orgă. Îl trimit și pe el?' % N[0], 'Trimite și pe ele' if len(N) > 1 else 'Trimite și pe el', 'Doar ce am ales', True)
                if r is None:
                    return
                L = L + dif if r else L
        midi = ' Legăturile MIDI și protecția memoriei rămân cum sunt pe orgă.' if L[-1][0] == 'global' else ''
        if not intreaba(s, 'Scriu în Kronos %s?%s Ce e acum în locurile acelea se înlocuiește.%s Fac întâi o copie.' % (kt.spus(L), la_fel, midi), 'Trimite', 'Renunță'):
            return
        s._trimit(k, [x + (kt.corp(ed, *x),) for x in L], 'Trimis și salvat în Kronos')

    def inapoi_kronos(s):
        import kronos_trimite as kt
        c = kt.ultima_copie(COPII_KRONOS)
        if not c:
            return spune('Nu ai trimis nimic în Kronos încă')
        if s.sectiuni[0].live:
            return spune('Ieși întâi din Kronos Live, cu Ctrl+K')
        k = s.cauta_kronos(tacut=False)
        if not k:
            return
        V = kt.citeste_copia(c)
        if intreaba(s, 'Pun înapoi în Kronos %s, cum erau înainte de trimiterea din %s?' % (kt.spus(V), os.path.basename(c)[:16].replace('.', ':')), 'Pune înapoi', 'Renunță'):
            s._trimit(k, [(t, b, n, x) for t, b, n, _, x in V], 'Am pus înapoi ce era și am salvat în Kronos')

    def trimite_curent(s):
        """Kronos-ul trece pe sunetul pe care stai acum în aplicație."""
        p = s.sectiuni[0].nb.GetCurrentPage() if s.sectiuni[0].ed else None
        if p is not None and hasattr(p, 'spre_kronos'):
            p.spre_kronos()

    def la_kronos(s, tip, banca, nr, tinta=None):
        """Pentru sloturi: ('lista', set list-ul, slotul, sunetul din slot)."""
        if s._urmez:
            return
        if s.cauta_kronos():
            s.acum = tip, banca, nr
            try:
                if s.kronos.trimite_slot(banca, nr, tinta) if tip == 'lista' else s.kronos.trimite(tip, banca, nr):
                    s.bip()
                if s.k_transp or s.transpuse:
                    s.transpune_la(tinta if tip == 'lista' else (tip, banca, nr))
            except Exception:
                noteaza_eroarea()
                s.kronos = None
                spune('Kronos-ul nu mai răspunde, l-am dezlegat')

    def de_pe_kronos(s, tip, banca, nr):
        s.acum = tip, banca, nr
        s.bip_primit()
        try:
            citit = s.urmeaza(tip, banca, nr)
        except Exception:
            noteaza_eroarea()
            citit = False
        s._spune_de_pe_kronos(tip, banca, nr, citit)
        if s.vie or s.k_transp or s.transpuse:
            try:
                if tip == 'lista' and s.kronos and s.kronos._slot != (banca, nr):       # între timp ai trecut mai departe
                    return
                v = (s.kronos.performanta() if s.kronos else None) or (None if tip == 'lista' else (tip, banca, nr))
                if v and s.vie:
                    s.vie.alt_sunet(v)
                if v:
                    s.transpune_la(v)
            except Exception:
                noteaza_eroarea()

    def _spune_de_pe_kronos(s, tip, banca, nr, citit=False):
        """citit: cursorul s-a dus acolo și NVDA citește rândul, nu-l mai spun și eu."""
        spus = (lambda t: None) if citit or not s.IsShown() else s.spus_kronos
        ed = s.sectiuni[0].ed
        if tip == 'lista':
            try:
                gol = ed.slot_gol(banca, nr)
                if s.kronos and s.kronos._slot == (banca, nr) and not gol:
                    s.kronos._ultim = ed.slot_tinta(banca, nr)
                spus('Slotul %d, %s' % (nr, 'gol' if gol else ed.slot_nume(banca, nr)))
            except Exception:
                spus('Set list %d, slotul %d' % (banca, nr))
            return
        nume = ''
        try:
            nume = ed.nume(tip, banca, nr) if ed else ''
        except Exception:
            pass
        spus('%s %s %03d%s' % ('combi' if tip == 'combi' else 'program', banca.replace('-', ''), nr, ', ' + nume if nume else ''))

    def sec(s):
        p = s.nb.GetCurrentPage()
        return p if isinstance(p, Sectiune) else None

    def tab(s, k):
        s.nb.SetSelection(k)
        s.nb.SetFocus()

    def subtab(s, k):
        x = s.sec()
        if x and k < x.nb.GetPageCount():
            x.nb.SetSelection(k)
            p = x.nb.GetCurrentPage()
            (p.l if isinstance(p, Favorite) else x.nb).SetFocus()       # la Favorite tastele merg imediat, din listă

    def titlu(s):
        x = s.sec()
        t = TITLU if not x or not x.ed else '%s%s - %s' % (x.ed.nume_set, ', nesalvat' if x.ed.modificat else '', TITLU)
        if s.GetTitle() != t:
            s.SetTitle(t)

    def arata(s):
        """Prima dată când se intră într-o secțiune se deschide ultimul ei set."""
        x = s.sec()
        s.titlu()
        if not x:
            if s.nb.GetCurrentPage() is s.ajutor:
                s.ajutor.arata()
            return
        SETARI['tab'] = s.nb.GetSelection()
        sid = SETARI[x.fel + '_set']
        if not x.ed and x.fel not in s.incercat:
            s.incercat.add(x.fel)
            if sid and os.path.exists(sid):
                try:
                    x.deschide(sid)
                except Exception as e:
                    eroare(s, e)
            s.nb.SetFocus()

    def porneste(s):
        s.nb.SetFocus()
        if actualizare.poate():
            s.actualizari(False, pornire=True)
            wx.CallLater(5000, s.incepe)        # fără internet nu aștept mai mult
        else:
            s.incepe()

    def incepe(s):
        if not s.inceput:
            s.inceput = True
            s.arata()

    # --- actualizare
    def ocupat(s):
        return any(x.ed and x.ed.modificat for x in s.sectiuni)

    def actualizari(s, manual, pornire=False):
        if s.pregatita and not manual:
            return

        def gasit(v):
            if pornire and not v:
                s.incepe()
            if v is None:
                if manual:
                    spune('Nu am putut căuta actualizări')
            elif not v:
                if manual:
                    spune('Ai ultima versiune, ' + versiune())
            elif manual or pornire:
                if s.ocupat() or (pornire and s.inceput):
                    actualizare.descarca_in_fundal(s._pregatita)
                else:
                    s.instaleaza()
            else:
                actualizare.descarca_in_fundal(s._pregatita)
        actualizare.cauta(gasit)

    def _pregatita(s, cale):
        s.pregatita = cale

    def instaleaza(s):
        ultim = [0]
        s.inceput = True

        def f(p):
            def pr(x):
                p(x)
                if x // 10 > ultim[0]:
                    ultim[0] = x // 10
                    wx.CallAfter(vorbeste, '%d la sută' % (x // 10 * 10))
            return actualizare.descarca(pr)
        try:
            c = lucreaza(s, 'Actualizare', f)
        except Exception:
            noteaza_eroarea()
            s.arata()
            return
        actualizare.instaleaza(c, reporneste=True)
        scrie_setari()
        s.Destroy()

    def inchide(s, e):
        for x in s.sectiuni:
            if not x.gata_de_inchis() and e.CanVeto():
                e.Veto()
                return
        taci()
        if s.ecran_k:
            s.ecran_k.opreste()
        for x in s.sectiuni:
            if x.live:
                x.ed.inchide()
        if s.kronos:
            s.kronos.inchide()
        scrie_setari()
        if s.pregatita:
            actualizare.instaleaza(s.pregatita, reporneste=False)
        s.Destroy()


def prinde(tip, val, tb):
    noteaza_eroarea(''.join(traceback.format_exception(tip, val, tb)))
    try:
        wx.MessageBox('Ceva n-a mers: %s' % (val or tip.__name__), TITLU, wx.OK | wx.ICON_ERROR)
    except Exception:
        pass


def main():
    app = wx.App(False)
    sys.excepthook = prinde
    una = wx.SingleInstanceChecker('SynthSetManager-' + wx.GetUserId())
    if una.IsAnotherRunning() and '--actualizat' not in sys.argv:
        wx.MessageBox('Synth Set Manager e deja deschis.', TITLU)
        return
    f = Cadru()
    app.SetTopWindow(f)
    f.Show()
    f.Raise()
    app.MainLoop()


if __name__ == '__main__':
    try:
        main()
    except Exception:
        noteaza_eroarea()
        raise
