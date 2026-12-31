"""Pa5X: modificarea unui set deschis (.KST). Se lucrează în memorie, cu anulare; pe disc se scrie doar la Salvează."""
import copy, os, re, struct
import pa5_lib as p5
import pa5_piesa as pp
import pa5_sunete as ps
from kronos_edit import scrie_sigur

PE_PAGINA = 12
RAD = 'C:\\STARTUP\\ALL\\'
STERS = 'șters'                 # în m['fis']: fișierul dispare la salvare
FOLDERE = 'Nume foldere.txt'    # în rădăcina setului: numele date de om folderelor care stau pe butoane
# butoanele KEYBOARD SET LIBRARY, în ordinea de pe orgă
BUTOANE = ['Piano', 'E.Piano', 'Organ', 'Guitar', 'Strings', 'Brass', 'Trumpet', 'Sax', 'Woodwind', 'Synth', 'World']


def _locul(k):
    """Numele folderului pentru butonul k: Local01-Local10, apoi User01, User02…"""
    return 'Local%02d' % (k + 1) if k < 10 else 'User%02d' % (k - 9)


# paduri și performance-uri din fabrică, cu calea lor exactă (din seturi adevărate)
FABRICA_PAD = [
    'Acoustic Guitar\\Nylon Gtr Strum 2.pdc',
    'Acoustic Guitar\\Steel Gtr Strum 12.pdc',
    'Acoustic Guitar\\Steel Gtr Strum 6.pdc',
    'Cinematic\\Atmos Melody 1.pdc',
    'Cinematic\\Cinematic Bang 02.pdc',
    'Drum Hit\\Crash 1.pdc',
    'Drum Hit\\Crash 2.pdc',
    'Drum Hit\\Hi-Hat 2.pdc',
    'Drum Hit\\Kick 1.pdc',
    'Drum Hit\\Snare 2.pdc',
    'Electric Guitar\\Country Gtr 1.pdc',
    'Electric Guitar\\Distortion Mute Gtr.pdc',
    'Electric Guitar\\Electric Gtr Mute 8th.pdc',
    'Electric Guitar\\Electric Gtr UpBeat 1.pdc',
    'Ethnic Hit\\Darbuka 1.pdc',
    'Ethnic Hit\\Darbuka 2.pdc',
    'Ethnic Hit\\Dragon Gong.pdc',
    'Ethnic Hit\\Dumbek 4.pdc',
    'Ethnic Hit\\Tef 1.pdc',
    'Orchestral\\5th Intro.pdc',
    'Orchestral\\French Horns 1.pdc',
    'Orchestral\\Orch. Cymbal.pdc',
    'Orchestral\\Orch. Harp 1.pdc',
    'Orchestral\\Orch. Snare Roll.pdc',
    'Orchestral\\Orch. Tutti.pdc',
    'Orchestral\\Strings 7.pdc',
    'Orchestral\\Timpani Roll 2.pdc',
    'Percussion\\Conga & Tambourine 3.pdc',
    'Percussion\\Hi-Hat & Triangle.pdc',
    'Percussion\\Mixed Percussion.pdc',
    'Percussion\\Shaker & Conga 1.pdc',
    'Piano\\Piano Accomp 4.pdc',
    'Piano\\Piano Arpeggio 2.pdc',
    'SFX\\Aah!.pdc',
    'SFX\\Applause.pdc',
    'SFX\\Clock Set.pdc',
    'SFX\\Hit It!.pdc',
    'SFX\\Quiz 1.pdc',
    'SFX\\Quiz 2.pdc',
    'SFX\\Quiz 3.pdc',
    'SFX\\Quiz 4.pdc',
    'SFX\\Scratch 1.pdc',
    'SFX\\Scratch 2.pdc',
    'SFX\\Scratch 4.pdc',
    'SFX\\Siren 1.pdc',
    'SFX\\Whistle 2.pdc',
    'SFX\\Yeah! 1.pdc',
    'SFX\\Yeah! 2.pdc',
]
FABRICA_PERF = [
    'Brass\\Shake Brass1 Y+.ksc',
    'E.Piano\\MK II  phaser.ksc',
    'Guitar\\Famous Guitar1.ksc',
    'Organ\\DWB Jazz 1 Y+.ksc',
    'Piano\\German Grand.ksc',
    'Sax\\Nat. Tenor Sax .ksc',
    'Strings\\Real Strings DNC.ksc',
    'Synth\\Saw Solo.ksc',
    'Trumpet\\Nat. Trumpet.ksc',
    'Woodwind\\Latin Flute.ksc',
    "World\\It. Accordion16'.ksc",
]


PIESE_PE_BANCA = 50
FEL = {'style': ('STYLE', '.STG', 'Ritmuri'), 'perf': ('KEYBOARDSET', '.KSC', 'Performance-uri'), 'pad': ('PAD', '.PDC', 'Paduri')}


def mb(n):
    return ('%.1f' % (n / 1048576)).replace('.', ',') + ' MB'


def curata_nume(t):
    """Doar litere pe care orga le poate ține în numele unei piese (latin1)."""
    import unicodedata
    t = ''.join(p5.ASEMENEA.get(c, c) for c in t)
    o = ''
    for c in t:
        try:
            c.encode('latin1')
            o += c
        except UnicodeEncodeError:
            o += ''.join(x for x in unicodedata.normalize('NFKD', c) if ord(x) < 128)
    return re.sub(r'\s+', ' ', o).strip()


def e_set(cale, dirs=None):
    try:
        N = {x.upper() for x in (dirs if dirs is not None else os.listdir(cale))}
    except OSError:
        return False
    return cale.upper().endswith('.KST') or 'MATRIXPRESET' in N and 'SONGBOOK' in N


def gaseste_seturi(radacini):
    out, vazute = [], set()
    for r in radacini:
        if not os.path.isdir(r):
            continue
        for cale, dirs, _ in os.walk(r):
            adanc = 0 if cale == r else os.path.relpath(cale, r).count(os.sep) + 1
            for d in list(dirs):
                p = os.path.join(cale, d)
                if d.upper().endswith('.SET'):
                    dirs.remove(d)
                elif e_set(p):
                    dirs.remove(d)
                    k = os.path.normcase(os.path.abspath(p))
                    if k not in vazute:
                        vazute.add(k)
                        out.append(dict(id=p, nume=d[:-4] if d.upper().endswith('.KST') else d))
            if adanc >= 1:
                dirs[:] = []
    out.sort(key=lambda s: s['nume'].lower())
    return out


def _cauta_fisier(folder, nume):
    """Calea adevărată, oricum ar fi scrise literele (listdb.sbl sau LISTDB.SBL)."""
    try:
        return next((os.path.join(folder, f) for f in os.listdir(folder) if f.upper() == nume), None)
    except OSError:
        return None


class Editor:
    baza = 1

    def __init__(s, cale, progres=None):
        progres = progres or (lambda p, m=None: None)
        if not e_set(cale):
            raise ValueError('Acesta nu e un set de Pa5X. Alege folderul care se termină în KST.')
        s.id = s.cale = cale
        s._ist, s._ref = [], []
        s._harta()
        s._disc, s._pcm_disc, s._orig, s._sun, s._aleg = {}, None, {}, None, None
        piese = {}                          # nume -> (gen, tempo, calea ritmului)
        d = os.path.join(cale, 'SONGBOOK')
        B = os.path.join(d, 'SONGDB.SBD')
        L = sorted(os.listdir(B)) if os.path.isdir(B) else []
        for k, f in enumerate(L):
            if f.upper().endswith('.SBD'):
                for e in p5.Fisier(os.path.join(B, f)).intrari:
                    if e.loc[0] == 0x0b:
                        piese[e.nume] = p5.info_piesa(e.date())
            progres(k * 80 // max(1, len(L)))
        s.f = {}
        for k, folder, nume in (('liste', 'SONGBOOK', 'LISTDB.SBL'), ('matrix', 'MATRIXPRESET', 'PADS.MTP'), ('pref', 'SETTINGS', 'SETUP.GBL')):
            c = _cauta_fisier(os.path.join(cale, folder), nume)
            F = p5.Fisier(c) if c else None
            s.f[k] = (c, F) if F and F.sigur else None
        s.m = dict(liste=[], matrix=[], pref=[], fis={}, piese=piese)      # fis: fișiere noi sau schimbate, {cale: Fisier sau octeți}
        if s.f['liste']:
            for e in sorted(s.f['liste'][1].intrari, key=lambda e: e.loc[2]):
                s.m['liste'].append([e.nume, e, p5.inregistrari(e.date())])
        if s.f['matrix']:
            for e in sorted(s.f['matrix'][1].intrari, key=lambda e: e.loc[2]):
                s.m['matrix'].append([e.nume, p5.citeste_matrix(e.date())])
        if s.f['pref']:
            e = s._intr_pref()
            if e:
                s.m['pref'] = p5.citeste_preferate(e.date())
        s._salvat = s._poza()
        progres(100)

    # ------------------------------------------------------------------ fișierele setului
    def _harta(s):
        """Numele adevărate ale fișierelor, oricum ar fi scrise literele."""
        s._nume = {}
        for c, _, F in os.walk(s.cale):
            for f in F:
                x = os.path.relpath(os.path.join(c, f), s.cale).replace(os.sep, '/')
                s._nume[x.upper()] = x

    def rel(s, x):
        return s._nume.get(x.upper(), x)

    def _anulat(s, x):
        """Pe disc e varianta salvată, dar în memorie s-a anulat: adevărată e cea dinainte."""
        return x in s._orig and x not in s.m['fis']

    def octeti(s, x):
        x = s.rel(x)
        v = s.m['fis'].get(x)
        if v is STERS:
            raise ValueError('%s nu mai e în set.' % x)
        if v is not None:
            return v if isinstance(v, bytes) else v.octeti()
        if s._anulat(x):
            if s._orig[x] is None:
                raise ValueError('%s nu mai e în set.' % x)
            return s._orig[x]
        with open(os.path.join(s.cale, *x.split('/')), 'rb') as f:
            return f.read()

    def fis(s, x):
        x = s.rel(x)
        if x in s.m['fis']:
            return None if s.m['fis'][x] is STERS else s.m['fis'][x]
        if s._anulat(x):
            return p5.Fisier(octeti=s._orig[x]) if s._orig[x] else None
        if x not in s._disc:
            c = os.path.join(s.cale, *x.split('/'))
            F = p5.Fisier(c) if os.path.exists(c) else None
            if x.upper().startswith('PCM/'):
                return F                        # sunt mari, nu le țin
            s._disc[x] = F
        return s._disc[x]

    def fisiere(s, folder, ext):
        """Căile relative din folder (și cele aduse acum), în ordine."""
        f, ext = folder.upper() + '/', ext.upper()
        L = {x for k, x in s._nume.items() if k.startswith(f) and k.endswith(ext)}
        L |= {x for x in s.m['fis'] if x.upper().startswith(f) and x.upper().endswith(ext)}
        L |= {x for x in s._salvat['fis'] if s._anulat(x) and s._orig[x] is not None and x.upper().startswith(f) and x.upper().endswith(ext)}
        L -= {x for x in s._salvat['fis'] if s._anulat(x) and s._orig[x] is None}
        L -= {x for x, v in s.m['fis'].items() if v is STERS}
        return sorted(L, key=str.lower)

    def sunete(s):
        """Sunetele, multisample-urile și sample-urile, așa cum sunt acum."""
        if s._sun and s._sun[0] == s.m['fis']:
            return s._sun[1]
        if s._pcm_disc is None:
            s._pcm_disc = {x: ps.antete_pcm(os.path.join(s.cale, *x.split('/'))) for x in s._nume.values() if x.upper().startswith('PCM/') and x.upper().endswith('.PCM')}
        P = {}
        for x in s.fisiere('PCM', '.PCM'):
            if x in s.m['fis']:
                P.update(ps.antete_memorie(s.m['fis'][x]))
            elif s._anulat(x):
                P.update(ps.antete_memorie(s.fis(x)))
            else:
                P.update(s._pcm_disc.get(x, {}))
        S = ps.Sunete(s.fis, None, P)
        s._sun = (dict(s.m['fis']), S)
        return S

    @property
    def piese(s):
        return s.m['piese']

    def _intr_pref(s):
        return next((e for e in s.f['pref'][1].intrari if e.loc == p5.LOC_PREFERATE), None)

    @property
    def nume_set(s):
        n = os.path.basename(s.cale.rstrip('/\\'))
        return n[:-4] if n.upper().endswith('.KST') else n

    @property
    def modificat(s):
        return s.m != s._salvat

    # ------------------------------------------------------------------ ce se poate alege
    @property
    def alegeri(s):
        """Padurile și performance-urile din set, plus cele din fabrică pe care le știm: [(eticheta, calea)]"""
        k = {x: v is STERS for x, v in s.m['fis'].items()}, set(s._nume), s.nume_foldere()
        if s._aleg and s._aleg[0] == k:
            return s._aleg[1]
        out = {}
        for tip, folder, ext, fab in (('pad', 'PAD', '.PDC', FABRICA_PAD), ('perf', 'KEYBOARDSET', '.KSC', FABRICA_PERF)):
            L = []
            for x in s.fisiere(folder, ext):
                if x.count('/') == 2:
                    c = s.cale_orga(x)
                    L.append(('%s, %s' % (p5.nume_cale(c), s.nume_folder(x.split('/')[1]) if tip == 'perf' else p5.nume_cale(x.split('/')[1])), c))
            stiute = {c.lower() for _, c in L}
            for x in fab:
                c = '%s%s\\FACTORY\\%s' % (RAD, folder, x)
                if c.lower() not in stiute:
                    L.append(('%s, din fabrică' % p5.nume_cale(c), c))
            out[tip] = L
        s._aleg = (k, out)
        return out

    @staticmethod
    def cale_orga(x):
        """STYLE/Hore/Hora.stg -> C:\\STARTUP\\ALL\\STYLE\\USER\\Hore\\Hora.stg"""
        a, b, c = x.split('/')
        return '%s%s\\USER\\%s\\%s' % (RAD, a.upper(), b, c)

    # ------------------------------------------------------------------ anulare
    def _poza(s):
        return dict(liste=[[n, e, list(R)] for n, e, R in s.m['liste']], matrix=copy.deepcopy(s.m['matrix']), pref=list(s.m['pref']), fis=dict(s.m['fis']), piese=s.m['piese'])

    def _pas(s, eticheta, f):
        p = s._poza()
        try:
            r = f()
        except Exception:
            s.m = p
            raise
        if s.m != p:
            s._ist.append((eticheta, p))
            del s._ist[:-60]
            s._ref = []
        return r

    def anuleaza(s):
        if not s._ist:
            return None
        e, p = s._ist.pop()
        s._ref.append((e, s._poza()))
        s.m = p
        return e

    def refa(s):
        if not s._ref:
            return None
        e, p = s._ref.pop()
        s._ist.append((e, s._poza()))
        s.m = p
        return e

    # ------------------------------------------------------------------ Set List-uri
    @property
    def _nou(s):
        return s.f['liste'][1].nou

    def liste(s):
        return [(n, len(R)) for n, _, R in s.m['liste']]

    def lista(s, L):
        return [p5.nume_rec(r) for r in s.m['liste'][L][2]]

    def buton(s, i):
        return 'pagina %d, butonul %d' % (i // PE_PAGINA + 1, i % PE_PAGINA + 1)

    def info(s, nume):
        x = s.piese.get(nume)
        if not x:
            return 'piesa nu mai e în SongBook'
        r = 'ritmul %s' % p5.nume_cale(x[2]) if x[2] else 'fără ritm găsit'
        return r + (', tempo %d' % x[1] if x[1] else '')

    def _nume_ok(s, t, L=None):
        t = (t or '').strip()
        lung = 27 if s._nou else 15
        if not t:
            raise ValueError('Scrie un nume.')
        if len(t) > lung:
            raise ValueError('Numele poate avea cel mult %d litere.' % lung)
        try:
            t.encode('latin1')
        except UnicodeEncodeError:
            t = ''.join({'ă': 'a', 'Ă': 'A', 'ș': 's', 'Ș': 'S', 'ş': 's', 'Ş': 'S', 'ț': 't', 'Ț': 'T', 'ţ': 't', 'Ţ': 'T'}.get(c, c) for c in t).encode('latin1', 'replace').decode('latin1')
        if any(k != L and n.lower() == t.lower() for k, (n, _, _) in enumerate(s.m['liste'])):
            raise ValueError('Există deja un Set List cu numele %s.' % t)
        return t

    def lista_noua(s, nume, piese):
        if not s.f['liste'] or not s.f['liste'][1].intrari:
            raise ValueError('Setul nu are niciun Set List după care să-l fac pe cel nou.')
        if len(s.m['liste']) >= 255:
            raise ValueError('Nu mai încap Set List-uri.')
        nume = s._nume_ok(nume)
        R = [p5.rec_piesa(p, s._nou) for p in piese]
        s._pas('Set List nou', lambda: s.m['liste'].append([nume, s.f['liste'][1].intrari[0], R]))
        return len(s.m['liste']) - 1

    def redenumeste_lista(s, L, nume):
        nume = s._nume_ok(nume, L)
        s._pas('redenumirea', lambda: s.m['liste'][L].__setitem__(0, nume))

    def sterge_lista(s, L):
        if len(s.m['liste']) < 2:
            raise ValueError('E singurul Set List, nu îl pot șterge.')
        s._pas('ștergerea Set List-ului', lambda: s.m['liste'].pop(L))

    def muta_lista(s, L, poz):
        s._pas('mutarea Set List-ului', lambda: s.m['liste'].insert(poz, s.m['liste'].pop(L)))
        return poz

    def insereaza(s, L, i, recs, eticheta='adăugarea'):
        def f():
            s.m['liste'][L][2][i:i] = recs
        s._pas(eticheta, f)

    def rec(s, nume):
        return p5.rec_piesa(nume, s._nou)

    def inlocuieste(s, L, i, nume):
        s._pas('înlocuirea', lambda: s.m['liste'][L][2].__setitem__(i, s.rec(nume)))

    def scoate(s, L, I):
        R = s.m['liste'][L][2]
        if len(I) >= len(R):
            raise ValueError('Set List-ul ar rămâne gol. Șterge tot Set List-ul sau lasă o piesă.')
        s._pas('scoaterea', lambda: s.m['liste'][L].__setitem__(2, [r for k, r in enumerate(R) if k not in I]))

    def muta(s, L, I, poz):
        R = s.m['liste'][L][2]
        X = [R[k] for k in I]
        rest = [r for k, r in enumerate(R) if k not in I]
        poz = max(0, min(poz, len(rest)))
        s._pas('mutarea', lambda: s.m['liste'][L].__setitem__(2, rest[:poz] + X + rest[poz:]))
        return list(range(poz, poz + len(I)))

    # ------------------------------------------------------------------ piese făcute din ritmuri
    def ritmuri(s):
        """[(eticheta, calea relativă)]"""
        return [('%s, %s' % (p5.nume_cale(x.split('/')[2]), p5.nume_cale(x.split('/')[1])), x) for x in s.fisiere('STYLE', '.STG') if x.count('/') == 2]

    def ritm(s, x):
        return pp.Ritm(s.octeti(x))

    def nume_liber(s, t):
        """Numele piesei: litere latine, cel mult 27, nefolosit."""
        t = curata_nume(t)[:27].strip() or 'Piesa'
        stiute, n, k = {p.lower() for p in s.piese}, t, 2
        while n.lower() in stiute:
            c = ' %d' % k
            n, k = t[:27 - len(c)].strip() + c, k + 1
        return n

    def piesa_noua(s, x, nume, tempo, element, variatiune=None, L=None, i=None):
        """Face din ritmul x o piesă în SongBook; cu L, o pune și în Set List-ul L, pe locul i."""
        nume = curata_nume(nume).strip()
        if not nume:
            raise ValueError('Scrie un nume.')
        if len(nume) > 27:
            raise ValueError('Numele poate avea cel mult 27 de litere.')
        if nume.lower() in {p.lower() for p in s.piese}:
            raise ValueError('Există deja o piesă cu numele %s.' % nume)
        if not 30 <= tempo <= 300:
            raise ValueError('Tempoul e de la 30 la 300.')
        B = s.fisiere('SONGBOOK/SONGDB.SBD', '.SBD')
        F = {b: s.fis(b) for b in B}
        model = None
        for b in reversed(B):                       # o piesă întreagă din set, ca model
            I = {e.loc: e for e in F[b].intrari}
            for l, e in I.items():
                if F[b].sigur and l[0] == 0x0b and (0x1a,) + l[1:] in I and p5.info_piesa(e.date())[2]:
                    model = e, I[(0x1a,) + l[1:]]
                    break
            if model:
                break
        if not model:
            raise ValueError('SongBook-ul setului e gol. Trebuie să aibă măcar o piesă, ca model.')
        locuri = [(b, max([e.loc[1] for e in F[b].intrari] or [k]), {e.loc[2] for e in F[b].intrari}) for k, b in enumerate(B)]
        b, banca, oc = locuri[-1]
        if len(oc) < PIESE_PE_BANCA:
            slot = max(oc or [-1]) + 1
            if slot >= PIESE_PE_BANCA:
                slot = next(q for q in range(PIESE_PE_BANCA) if q not in oc)
            vechi = list(F[b].intrari)
        else:
            banca, slot, vechi = banca + 1, 0, []
            b = 'SONGBOOK/SONGDB.SBD/BANK%02d.SBD' % (banca + 1)
            if banca > 255 or s.rel(b) in B:
                raise ValueError('SongBook-ul e plin.')
        r = s.ritm(x)
        d1 = model[1].date()
        sc = pp.arbore(d1, 8, 8 + struct.unpack('>I', d1[4:8])[0])[0].da('StageDescription.xml').date.decode('utf8')
        arb = r.piesa(sc, tempo).octeti()
        nr = max((pp.numar(e.date()) for f in F.values() for e in f.intrari if e.loc[0] == 0x0b), default=0)
        fisa = pp.fisa(model[0].date(), curata_nume(p5.nume_cale(x.split('/')[1])), tempo, r.masura, s.cale_orga(x),
                       element, r.variatiune if variatiune is None else variatiune, nr + 1 if nr else 0)
        N = []
        for e, d in ((model[0], fisa), (model[1], d1[:4] + struct.pack('>I', len(arb)) + arb)):
            e = e.copie(nume, slot, banca)
            e.pune_date(d)
            N.append(e)

        def f():
            s.m['fis'] = dict(s.m['fis'])
            s.m['fis'][s.rel(b)] = p5.fisier_nou(F.get(s.rel(b)) or F[B[-1]], vechi + N)
            s.m['piese'] = dict(s.m['piese'])
            s.m['piese'][nume] = p5.info_piesa(fisa)
            if L is not None:
                R = s.m['liste'][L][2]
                R[len(R) if i is None else i:len(R) if i is None else i] = [s.rec(nume)]
        s._pas('piesa nouă', f)
        return nume

    # ------------------------------------------------------------------ schimbarea unui ritm (pa5_ritm.py)
    def pune_ritm(s, x, R, eticheta, fisiere=None):
        """Scrie în memorie ritmul schimbat (și sunetele noi). Îl citește înapoi înainte."""
        import pa5_canta
        d = R.octeti()
        pa5_canta.Stil(d)
        noi = dict(fisiere or {})
        noi[s.rel(x)] = d

        def f():
            s.m['fis'] = dict(s.m['fis'])
            s.m['fis'].update(noi)
        s._pas(eticheta, f)

    def copie_ritm(s, x, nume):
        """Același ritm, cu alt nume, în același folder. Întoarce calea lui."""
        nume = curata_nume(nume).strip()
        if not nume or any(c in nume for c in '<>:"/\\|?*%'):
            raise ValueError('Numele acesta nu e bun.')
        if len(nume) > 27:
            raise ValueError('Numele poate avea cel mult 27 de litere.')
        n = '%s/%s.stg' % (x.rsplit('/', 1)[0], nume)
        if n.upper() in {y.upper() for y in s.fisiere('STYLE', '.STG')}:
            raise ValueError('Există deja un ritm cu numele %s.' % nume)
        d = s.octeti(x)

        def f():
            s.m['fis'] = dict(s.m['fis'])
            s.m['fis'][n] = d
        s._pas('copia ritmului', f)
        return n

    # ------------------------------------------------------------------ STS-uri
    def performance_uri(s):
        """[(eticheta, calea relativă)] cele din set (cele din fabrică nu au fișier, deci nu se pot pune)"""
        return [('%s, %s' % (p5.nume_cale(x.split('/')[2]), s.nume_folder(x.split('/')[1])), x) for x in s.fisiere('KEYBOARDSET', '.KSC') if x.count('/') == 2]

    def _intr_piesa(s, nume):
        """(fișierul, locul intrării 0x1a) al unei piese din SongBook"""
        for b in s.fisiere('SONGBOOK/SONGDB.SBD', '.SBD'):
            I = s.fis(b).intrari
            for e in I:
                if e.loc[0] == 0x0b and e.nume == nume:
                    k = next((k for k, q in enumerate(I) if q.loc == (0x1a,) + e.loc[1:]), None)
                    if k is not None and s.fis(b).sigur:
                        return b, k
        raise ValueError('Nu găsesc piesa %s în SongBook.' % nume)

    def _arbore_sts(s, tip, x):
        if tip == 'style':
            return pp.arbore(s.octeti(x))[0]
        b, k = s._intr_piesa(x)
        d = s.fis(b).intrari[k].date()
        return pp.arbore(d, 8, 8 + struct.unpack('>I', d[4:8])[0])[0]

    def sts(s, tip, x):
        """Numele celor patru STS-uri ale unui ritm (tip 'style', x = calea) sau ale unei piese (tip 'piesa', x = numele)."""
        return pp.sts(s._arbore_sts(tip, x))

    def bucata_sts(s, tip, x, n=0):
        if tip == 'perf':
            return pp.nod_ksc(s.octeti(x), re.sub(r'%([0-9A-Fa-f]{2})', lambda m: chr(int(m.group(1), 16)), x.split('/')[2]))
        return pp.nod_sts(s._arbore_sts(tip, x), n)

    def piese_din(s, x):
        """Piesele din SongBook făcute din ritmul x: au STS-urile lor, copiate."""
        c = s.cale_orga(x).lower()
        return [n for n, v in s.piese.items() if v[2].lower() == c]

    def pune_sts(s, tip, L, n, nod):
        """L = [căi] la ritmuri; la fel, [nume] la piese. Pentru amândouă deodată: tip = None și L = [(tip, x)]"""
        noi = {}
        for t, x in (L if tip is None else [(tip, x) for x in L]):
            r = s._arbore_sts(t, x) if t == 'style' else None
            if t == 'style':
                pp.pune_sts(r, n, nod)
                noi[s.rel(x)] = r.octeti()
                continue
            b, k = s._intr_piesa(x)
            F = noi.get(b) or p5.fisier_nou(s.fis(b), s.fis(b).intrari)
            e = F.intrari[k].copie()
            d = e.date()
            r = pp.arbore(d, 8, 8 + struct.unpack('>I', d[4:8])[0])[0]
            pp.pune_sts(r, n, nod)
            o = r.octeti()
            e.pune_date(d[:4] + struct.pack('>I', len(o)) + o)
            F.intrari[k] = e
            noi[b] = F

        def f():
            s.m['fis'] = dict(s.m['fis'])
            s.m['fis'].update(noi)
        s._pas('STS-ul', f)

    # ------------------------------------------------------------------ folderele cu performance-uri
    # Un om de pe forumul Korg spune că butoanele KEYBOARD SET LIBRARY deschid folderele din User doar dacă se cheamă Local01, Local02…, User01.
    # NU e încercat pe orgă. Numele adevărate le ține minte FOLDERE.
    def nume_foldere(s):
        """{folderul cu litere mari: numele dat de om}"""
        try:
            t = s.octeti(FOLDERE).decode('utf-8-sig')
        except (OSError, ValueError):
            return {}
        return {a.strip().upper(): b.strip() for a, e, b in (x.partition('=') for x in t.splitlines()) if e and b.strip()}

    def nume_folder(s, f):
        return s.nume_foldere().get(f.upper()) or p5.nume_cale(f)

    def _foldere(s):
        """(câte sunt pe butoane, [[numele, [căile performance-urilor]]]), în ordinea butoanelor"""
        D = {}
        for x in s.fisiere('KEYBOARDSET', '.KSC'):
            if x.count('/') == 2:
                D.setdefault(x.split('/')[1].upper(), []).append(x)
        n = 0
        while _locul(n).upper() in D:
            n += 1
        pe = [_locul(k).upper() for k in range(n)]
        N = s.nume_foldere()
        L = [(f, N.get(f) or D[f][0].split('/')[1]) for f in D]
        L.sort(key=lambda x: (pe.index(x[0]) if x[0] in pe else n, x[1].lower()))
        return n, [[nume, D[f]] for f, nume in L]

    def foldere(s):
        """[(butonul sau '', numele, [performance-uri])]"""
        n, L = s._foldere()
        return [((BUTOANE[k] if k < len(BUTOANE) else '') if k < n else '', p5.nume_cale(a), P) for k, (a, P) in enumerate(L)]

    @property
    def pe_butoane(s):
        return s._foldere()[0] > 0

    def _nume_folder_bun(s, t, L, fara=None):
        t = re.sub(r'\s+', ' ', t or '').strip().rstrip('.')
        if not t:
            raise ValueError('Scrie un nume.')
        if re.search(r'[\\/:*?"<>|=%]', t) or len(t) > 24:
            raise ValueError('Numele poate avea cel mult 24 de litere, fără semne ca / : * ? sau =.')
        if any(k != fara and a.lower() == t.lower() for k, (a, _) in enumerate(L)):
            raise ValueError('Există deja un folder cu numele %s.' % t)
        return t

    def _aseaza(s, eticheta, L, pe):
        """Scrie folderele așa cum sunt în L; pe = pe butoane (Local01…) sau cu numele lor."""
        L = [x for x in L if x[1]]
        vechi = {x.split('/')[1].upper(): x.split('/')[1] for x in s.fisiere('KEYBOARDSET', '.KSC') if x.count('/') == 2}
        M, N = {}, []
        for k, (nume, P) in enumerate(L):
            f = _locul(k) if pe else nume
            f = vechi.get(f.upper(), f)
            if pe:
                N.append('%s=%s' % (f, nume))
            for x in P:
                M[x] = 'KEYBOARDSET/%s/%s' % (f, x.split('/')[2])
        V = [x.upper() for x in M.values()]
        if len(set(V)) != len(V):
            raise ValueError('În folderul acela există deja un performance cu același nume.')
        M = {a: b for a, b in M.items() if a != b}
        stiute = {x.upper(): x for x in list(s._nume.values()) + list(s.m['fis'])}
        noi = {}
        for a, b in M.items():
            if a.upper() not in V:
                noi[a] = STERS
        for a, b in M.items():
            noi[stiute.get(b.upper(), b)] = s.octeti(a)
        t = '\r\n'.join(N).encode('utf-8-sig') if N else None
        if t:
            noi[FOLDERE] = t
        elif s.nume_foldere():
            noi[FOLDERE] = STERS
        C_ = {s.cale_orga(a).lower(): s.cale_orga(stiute.get(b.upper(), b)) for a, b in M.items()}

        def f():
            s.m['fis'] = dict(s.m['fis'])
            s.m['fis'].update(noi)
            s.m['pref'] = [C_.get(c.lower(), c) for c in s.m['pref']]
        s._pas(eticheta, f)

    def pune_pe_butoane(s, da=True):
        L = s._foldere()[1]
        if not L:
            raise ValueError('Setul nu are performance-uri.')
        s._aseaza('folderele pe butoane' if da else 'scoaterea de pe butoane', L, da)

    def muta_folder(s, i, j):
        n, L = s._foldere()
        if not n:
            raise ValueError('Pune întâi folderele pe butoane, cu Ctrl+B.')
        L.insert(j, L.pop(i))
        s._aseaza('mutarea folderului', L, True)

    def redenumeste_folder(s, i, nume):
        n, L = s._foldere()
        L[i][0] = s._nume_folder_bun(nume, L, i)
        s._aseaza('redenumirea folderului', L, n > 0)

    def muta_performance(s, P, i=None, nume=None):
        """P (căi) în folderul i sau într-unul nou, cu numele dat."""
        n, L = s._foldere()
        if i is None:
            L.append([s._nume_folder_bun(nume, L), []])
            i = len(L) - 1
        for k, x in enumerate(L):
            x[1] = [p for p in x[1] if k == i or p not in P]
        L[i][1] += [p for p in P if p not in L[i][1]]
        s._aseaza('mutarea performance-urilor', L, n > 0)

    # ------------------------------------------------------------------ aducerea din alt set
    def banci_aduse(s, tip):
        """[(folderul, câte sunt)] din set"""
        folder, ext = FEL[tip][:2]
        N = {}
        for x in s.fisiere(folder, ext):
            if x.count('/') == 2:
                N[x.split('/')[1]] = N.get(x.split('/')[1], 0) + 1
        return sorted(N.items(), key=lambda x: x[0].lower())

    def sunete_din(s, x):
        """Sunetele user folosite de un ritm, performance sau pad (ținute minte)."""
        d = s.octeti(x)
        k = (x, len(d))
        if not hasattr(s, '_sf'):
            s._sf = {}
        if k not in s._sf:
            s._sf[k] = ps.sunete_folosite(d)
        return s._sf[k]

    def nevoie(s, x, tinta):
        """Sample-urile din setul ăsta (indici) care îi lipsesc lui `tinta` ca să cânte x."""
        S, T = s.sunete(), tinta.sunete()
        X = set()
        for b, sl in s.sunete_din(x):
            X |= S.sample_sunet(b, sl, T)
        return X

    def aduce(s, src, E, folder=None, progres=None):
        """E = căile relative din src. Totul rămâne în memorie, până la Salvează. Întoarce ce s-a făcut."""
        progres = progres or (lambda p, m=None: None)
        S, D = src.sunete(), s.sunete()
        t = ps.Transfer(S, D)
        noi, J = {}, []
        exista = {x.upper(): x for f, e in ((v[0], v[1]) for v in FEL.values()) for x in s.fisiere(f, e)}
        for k, x in enumerate(E):
            a, b, c = x.split('/')
            d = t.rescrie(src.octeti(x))
            baza, ext = os.path.splitext(c)
            n, q = '%s/%s/%s' % (a.upper(), folder or b, c), 2
            la = next((y for y in s._nume.values() if y.upper().startswith(('%s/%s/' % (a, folder or b)).upper())), None)
            if la:
                n = '/'.join(la.split('/')[:2] + [c])
            gata = False
            while n.upper() in exista or n in noi:
                if (noi.get(n) or s.octeti(exista.get(n.upper(), n))) == d:
                    gata = True
                    break
                n, q = '%s/%s %d%s' % (n.rsplit('/', 1)[0], baza, q, ext), q + 1
            if gata:
                J.append('%s era deja în set.' % p5.nume_cale(c))
            else:
                noi[n] = d
                J.append('%s, pus în %s%s.' % (p5.nume_cale(c), p5.nume_cale(n.split('/')[1]), ', cu numele ' + p5.nume_cale(n.split('/')[2]) if q > 2 else ''))
            progres((k + 1) * 95 // len(E))
        if D.total() + t.adus > ps.MAX_MEM:
            raise ValueError('Nu încape: Pa5X are 4 GB pentru sample-uri.')
        mp = next((src.fis(x) for x in src.fisiere('PCM', '.PCM')), None)
        mg = next((src.fis(x) for x in src.fisiere('SOUND', '.PCG')), None)
        noi.update({s.rel(x): F for x, F in t.gata(mp, mg).items()})
        if noi:
            def f():
                s.m['fis'] = dict(s.m['fis'])
                s.m['fis'].update(noi)
            s._pas('aducerea', f)
        J.append('Sunete aduse: %d. Sample-uri aduse: %s.' % (t.nr_sunete, mb(t.adus)))
        J.append('Setul are acum %s de sample-uri.' % mb(D.total() + t.adus))
        if t.fara_date:
            L = sorted(t.fara_date)
            J.append('%d sample-uri lipsesc și din setul celălalt: %s%s' % (len(L), ', '.join(L[:10]), '…' if len(L) > 10 else ''))
        progres(100)
        return J

    # ------------------------------------------------------------------ Matrix (tip 'pad') și preferate (tip 'perf')
    def grupuri(s, tip):
        return [n for n, _ in s.m['matrix']] if tip == 'pad' else (['Preferate'] if s.m['pref'] else [])

    def butoane(s, tip, g):
        return s.m['matrix'][g][1] if tip == 'pad' else s.m['pref']

    def pune_butoane(s, tip, g, noi, eticheta='schimbarea butoanelor'):
        """noi: {buton: cale}"""
        def f():
            B = s.butoane(tip, g)
            for i, c in noi.items():
                B[i] = c
        s._pas(eticheta, f)

    # ------------------------------------------------------------------ căutare
    def cauta(s, t, tipuri=None):
        t = t.lower()
        return [('piesa', L, i) for L in range(len(s.m['liste'])) for i, n in enumerate(s.lista(L)) if t in n.lower()]

    def nume(s, tip, L, i):
        return s.lista(L)[i]

    def poz(s, L, i):
        return '%s, %s' % (s.m['liste'][L][0], s.buton(i))

    # ------------------------------------------------------------------ verificare
    def verifica(s):
        out = []
        ritmuri = {s.cale_orga(x).lower() for _, x in s.ritmuri()}
        for L, (n, _, _) in enumerate(s.m['liste']):
            for i, p in enumerate(s.lista(L)):
                if p not in s.piese:
                    out.append('%s, %s: %s nu e în SongBook' % (n, s.buton(i), p))
                c = s.piese.get(p, ('', 0, ''))[2]
                if '\\STYLE\\USER\\' in c.upper() and c.lower() not in ritmuri:
                    out.append('%s, %s: ritmul piesei %s, %s, nu e în set' % (n, s.buton(i), p, p5.nume_cale(c)))
        for tip, ce in (('pad', 'padul'), ('perf', 'performance-ul')):
            am = {c.lower() for _, c in s.alegeri[tip]}
            for g, n in enumerate(s.grupuri(tip)):
                for i, c in enumerate(s.butoane(tip, g)):
                    if '\\USER\\' in c.upper() and c.lower() not in am:
                        out.append('%s, butonul %d: %s %s nu e în set' % (n, i + 1, ce, p5.nume_cale(c)))
        return out

    # ------------------------------------------------------------------ salvare
    def _scrieri(s):
        """{cale relativă: octeți} doar pentru ce s-a schimbat"""
        out = {}
        if s.m['liste'] != s._salvat['liste']:
            c, F = s.f['liste']
            N = p5.fisier_nou(F, [])
            for k, (nume, e, R) in enumerate(s.m['liste']):
                x = e.copie(nume if nume != e.nume else None, k)
                x.pune_date(b''.join(R))
                N.intrari.append(x)
            out[c] = N
        if s.m['matrix'] != s._salvat['matrix']:
            c, F = s.f['matrix']
            N = copy.copy(F)
            N.intrari = [e.copie() for e in F.intrari]
            for e, (_, B) in zip(sorted(N.intrari, key=lambda e: e.loc[2]), s.m['matrix']):
                if p5.citeste_matrix(e.date()) != B:
                    e.pune_date(p5.scrie_matrix(e.date(), B))
            out[c] = N
        if s.m['pref'] != s._salvat['pref']:
            c, F = s.f['pref']
            N = copy.copy(F)
            N.intrari = [e.copie() for e in F.intrari]
            e = next(e for e in N.intrari if e.loc == p5.LOC_PREFERATE)
            e.pune_date(p5.scrie_preferate(e.date(), s.m['pref']))
            out[c] = N
        for x, v in s.m['fis'].items():
            if s._salvat['fis'].get(x) is not v:
                out[os.path.join(s.cale, *x.split('/'))] = None if v is STERS else v
        for x in s._salvat['fis']:                  # adus, salvat, apoi anulat: revin la ce era, sau îl șterg
            if x not in s.m['fis']:
                out[os.path.join(s.cale, *x.split('/'))] = s._orig.get(x)
        return out

    def sampleuri_de_scris(s):
        """Fișierele cu sample-uri pe care salvarea le rescrie (copia de dinainte trebuie să le păstreze)."""
        a, b = s.m['fis'], s._salvat['fis']
        return [s.rel(x) for x in set(a) | set(b) if x.upper().startswith('PCM/') and a.get(x) is not b.get(x)]

    def salveaza(s, cale_noua=None, progres=None):
        progres = progres or (lambda p, m=None: None)
        if cale_noua:
            if os.path.exists(cale_noua):
                raise ValueError('Există deja un set cu numele %s.' % os.path.basename(cale_noua))
            from kronos_lib import copiaza_folder
            copiaza_folder(s.cale, cale_noua, lambda p: progres(p * 95 // 100))
        for c, N in s._scrieri().items():
            x = os.path.relpath(c, s.cale)
            unde, x = os.path.join(cale_noua or s.cale, x), x.replace(os.sep, '/')
            b = N if N is None or isinstance(N, bytes) else N.octeti()
            if isinstance(N, p5.Fisier) and not p5.Fisier(octeti=b).sigur:       # citesc înapoi ce scriu
                raise ValueError('Fișierul scris nu se citește la loc. Nu am salvat.')
            if x in s.m['fis'] and x not in s._orig and not cale_noua:
                s._orig[x] = open(c, 'rb').read() if os.path.exists(c) else None
            if b is None:
                if os.path.exists(unde):
                    os.remove(unde)
                    if not os.listdir(os.path.dirname(unde)):
                        os.rmdir(os.path.dirname(unde))
            else:
                os.makedirs(os.path.dirname(unde), exist_ok=True)
                scrie_sigur(unde, b)
            if not cale_noua:
                k = next((k for k, v in s.f.items() if v and v[0] == c), None)
                if k:
                    s.f[k] = (c, N)
                s._disc.pop(x, None)
        if not cale_noua:
            s._salvat = s._poza()
            s._harta()
            s._pcm_disc = None
        progres(100)
        return cale_noua or s.cale
