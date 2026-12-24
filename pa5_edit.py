"""Pa5X: modificarea unui set deschis (.KST). Se lucrează în memorie, cu anulare; pe disc se scrie doar la Salvează."""
import copy, os
import pa5_lib as p5
from kronos_edit import scrie_sigur

PE_PAGINA = 12
RAD = 'C:\\STARTUP\\ALL\\'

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
        s.piese = {}                        # nume -> (gen, tempo, calea ritmului)
        d = os.path.join(cale, 'SONGBOOK')
        B = os.path.join(d, 'SONGDB.SBD')
        L = sorted(os.listdir(B)) if os.path.isdir(B) else []
        for k, f in enumerate(L):
            if f.upper().endswith('.SBD'):
                for e in p5.Fisier(os.path.join(B, f)).intrari:
                    if e.loc[0] == 0x0b:
                        s.piese[e.nume] = p5.info_piesa(e.date())
            progres(k * 80 // max(1, len(L)))
        s.f = {}
        for k, folder, nume in (('liste', 'SONGBOOK', 'LISTDB.SBL'), ('matrix', 'MATRIXPRESET', 'PADS.MTP'), ('pref', 'SETTINGS', 'SETUP.GBL')):
            c = _cauta_fisier(os.path.join(cale, folder), nume)
            F = p5.Fisier(c) if c else None
            s.f[k] = (c, F) if F and F.sigur else None
        s.m = dict(liste=[], matrix=[], pref=[])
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
        s.resurse()
        progres(100)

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
    def resurse(s):
        """Padurile și performance-urile din set, plus cele din fabrică pe care le știm: [(eticheta, calea)]"""
        s.alegeri = {}
        for tip, folder, ext, fab in (('pad', 'PAD', '.PDC', FABRICA_PAD), ('perf', 'KEYBOARDSET', '.KSC', FABRICA_PERF)):
            L, r = [], os.path.join(s.cale, folder)
            for b in sorted(os.listdir(r)) if os.path.isdir(r) else []:
                if os.path.isdir(os.path.join(r, b)):
                    for f in sorted(os.listdir(os.path.join(r, b))):
                        if f.upper().endswith(ext):
                            c = '%s%s\\USER\\%s\\%s' % (RAD, folder, b, f)
                            L.append(('%s, %s' % (p5.nume_cale(c), p5.nume_cale(b)), c))
            stiute = {c.lower() for _, c in L}
            for x in fab:
                c = '%s%s\\FACTORY\\%s' % (RAD, folder, x)
                if c.lower() not in stiute:
                    L.append(('%s, din fabrică' % p5.nume_cale(c), c))
            s.alegeri[tip] = L

    # ------------------------------------------------------------------ anulare
    def _poza(s):
        return dict(liste=[[n, e, list(R)] for n, e, R in s.m['liste']], matrix=copy.deepcopy(s.m['matrix']), pref=list(s.m['pref']))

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
        for L, (n, _, _) in enumerate(s.m['liste']):
            for i, p in enumerate(s.lista(L)):
                if p not in s.piese:
                    out.append('%s, %s: %s nu e în SongBook' % (n, s.buton(i), p))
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
            N = copy.copy(F)
            N.intrari = []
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
        return out

    def salveaza(s, cale_noua=None, progres=None):
        progres = progres or (lambda p, m=None: None)
        if cale_noua:
            if os.path.exists(cale_noua):
                raise ValueError('Există deja un set cu numele %s.' % os.path.basename(cale_noua))
            from kronos_lib import copiaza_folder
            copiaza_folder(s.cale, cale_noua, lambda p: progres(p * 95 // 100))
        for c, N in s._scrieri().items():
            b = N.octeti()
            if not p5.Fisier(octeti=b).sigur:       # citesc înapoi ce scriu
                raise ValueError('Fișierul scris nu se citește la loc. Nu am salvat.')
            scrie_sigur(os.path.join(cale_noua, os.path.relpath(c, s.cale)) if cale_noua else c, b)
            if not cale_noua:
                k = next(k for k, v in s.f.items() if v and v[0] == c)
                s.f[k] = (c, N)
        if not cale_noua:
            s._salvat = s._poza()
        progres(100)
        return cale_noua or s.cale
