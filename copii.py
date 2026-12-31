"""Copiile unui set: varianta de dinainte de fiecare Ctrl+S. Rămân ultimele zece.

Setul de Kronos e un fișier PCG. Setul de Pa e un folder: în arhivă intră tot, în afară de sample-uri (.PCM), care sunt mari și se schimbă
rar. Un sample care chiar s-a schimbat se păstrează o singură dată, lângă arhive, în folderul „sample-uri”."""
import json, os, shutil, time, zipfile

PASTREZ = 10
LISTA = 'sample-uri.json'


def lista(f):
    return sorted((x for x in os.listdir(f) if x.endswith('.zip')), reverse=True) if os.path.isdir(f) else []


def _fisiere(cale):
    for c, _, F in os.walk(cale):
        for x in F:
            p = os.path.join(c, x)
            yield os.path.relpath(p, cale).replace(os.sep, '/'), p


def _semn(p):
    x = os.stat(p)
    return '%d-%d' % (x.st_size, x.st_mtime_ns)


def _pus(f, rel, semn):
    """Unde stă păstrat un sample schimbat."""
    return os.path.join(f, 'sample-uri', rel.replace('/', '_') + '.' + semn)


def _manifest(f, x):
    with zipfile.ZipFile(os.path.join(f, x)) as z:
        return json.loads(z.read(LISTA)) if LISTA in z.namelist() else {}


def fa(f, cale, schimba=()):
    """schimba: sample-urile din setul de Pa pe care salvarea o să le rescrie sau să le șteargă."""
    os.makedirs(f, exist_ok=True)
    n = c = os.path.join(f, time.strftime('%Y-%m-%d %H.%M.%S') + '.zip')
    k = 2
    while os.path.exists(c):                    # două în aceeași secundă
        c = n[:-4] + '_%d.zip' % k            # „_” vine după „.”, deci ordinea rămâne bună
        k += 1
    M = {}
    try:
        with zipfile.ZipFile(c + '.tmp', 'w', zipfile.ZIP_DEFLATED, compresslevel=3) as z:
            if os.path.isfile(cale):
                z.write(cale, os.path.basename(cale))
            else:
                for rel, p in sorted(_fisiere(cale)):
                    if rel.upper().endswith('.PCM'):
                        M[rel] = _semn(p)
                    else:
                        z.write(p, rel)
                z.writestr(LISTA, json.dumps(M))
        S = {x.upper() for x in schimba}
        for rel in M:
            if rel.upper() in S:
                pastreaza(f, cale, rel, M[rel])
        os.replace(c + '.tmp', c)
    finally:
        if os.path.exists(c + '.tmp'):
            os.remove(c + '.tmp')
    curata(f)


def pastreaza(f, cale, rel, semn):
    p = _pus(f, rel, semn)
    if not os.path.exists(p):
        os.makedirs(os.path.dirname(p), exist_ok=True)
        shutil.copy2(os.path.join(cale, *rel.split('/')), p + '.tmp')
        os.replace(p + '.tmp', p)


def curata(f):
    for x in lista(f)[PASTREZ:]:
        os.remove(os.path.join(f, x))
    d = os.path.join(f, 'sample-uri')
    if os.path.isdir(d):
        bune = {os.path.basename(_pus(f, r, s)) for x in lista(f) for r, s in _manifest(f, x).items()}
        for x in os.listdir(d):
            if x not in bune:
                os.remove(os.path.join(d, x))


def citeste(f, x):
    with zipfile.ZipFile(os.path.join(f, x)) as z:
        return z.read(z.namelist()[0])


def pune(f, x, cale):
    """Pune setul de Pa la loc, exact ca în copie. Ce e acum devine întâi și el copie."""
    M = _manifest(f, x)
    acum = dict(_fisiere(cale))
    iau = [r for r, s in M.items() if r not in acum or _semn(acum[r]) != s]
    if any(not os.path.exists(_pus(f, r, M[r])) for r in iau):
        raise ValueError('Copia aceasta are nevoie de sample-uri care nu mai sunt pe laptop. Nu am schimbat nimic.')
    with zipfile.ZipFile(os.path.join(f, x)) as z:          # tot în memorie întâi: o arhivă stricată nu atinge setul
        D = {n: z.read(n) for n in z.namelist() if n != LISTA}
    pleaca = [r for r in acum if r not in D and r not in M]
    # sample-urile de luat sunt la loc sigur înainte ca fa() să curețe copiile mai vechi de zece
    tmp = {}
    try:
        for k, r in enumerate(iau):
            q = os.path.join(f, 'vin%d.nou' % k)
            shutil.copy2(_pus(f, r, M[r]), q)
            tmp[os.path.join(cale, *r.split('/'))] = q
        fa_din = [r for r in acum if r.upper().endswith('.PCM') and (r in iau or r in pleaca)]
        fa(f, cale, fa_din)
        for n, d in D.items():
            p = os.path.join(cale, *n.split('/'))
            if n in acum:
                with open(acum[n], 'rb') as h:
                    if h.read() == d:
                        continue
            os.makedirs(os.path.dirname(p), exist_ok=True)
            with open(p + '.nou', 'wb') as h:
                h.write(d)
            os.replace(p + '.nou', p)
        for p, q in tmp.items():
            os.makedirs(os.path.dirname(p), exist_ok=True)
            os.replace(q, p)
        for r in pleaca:
            os.remove(acum[r])
    finally:
        for q in tmp.values():
            if os.path.exists(q):
                os.remove(q)
