"""Actualizarea automată, din release-ul „latest” de pe GitHub.

La pornire: dacă e o versiune nouă, o descarcă (bara de progres a ferestrei, NVDA spune doar procentul), o instalează și repornește aplicația.
Cât aplicația e deschisă: la 30 de minute se uită din nou, descarcă în tăcere și instalează la închidere.
"""
import os, subprocess, sys, tempfile, threading, urllib.request
import wx
from comun import versiune

URL = 'https://github.com/razvan-raftul/SynthSetManager/releases/download/latest/'


def _nr(v):
    try:
        return tuple(int(x) for x in v.strip().split('.'))
    except ValueError:
        return (0,)


def poate():
    return getattr(sys, 'frozen', False) and '--fara-actualizare' not in sys.argv


def cauta(gata):
    """gata(None) = fără internet, gata('') = la zi, gata('1.0.9') = versiune nouă."""
    if not poate():
        return

    def run():
        try:
            v = urllib.request.urlopen(URL + 'version.txt', timeout=8).read().decode('utf-8', 'replace').strip()
            r = v if _nr(v) > _nr(versiune()) else ''
        except Exception:
            r = None
        wx.CallAfter(gata, r)
    threading.Thread(target=run, daemon=True).start()


def descarca(progres=lambda p: None):
    cale = os.path.join(tempfile.gettempdir(), 'SynthSetManager-Setup.exe')
    r = urllib.request.urlopen(URL + 'SynthSetManager-Setup.exe', timeout=30)
    total = int(r.headers.get('Content-Length') or 0)
    n = 0
    with open(cale + '.part', 'wb') as f:
        while b := r.read(128 * 1024):
            f.write(b)
            n += len(b)
            if total:
                progres(n * 100 // total)
    if total and n != total or n < 1000000:
        raise OSError('Descărcare întreruptă')
    os.replace(cale + '.part', cale)
    return cale


def descarca_in_fundal(gata):
    def run():
        try:
            c = descarca()
        except Exception:
            return
        wx.CallAfter(gata, c)
    threading.Thread(target=run, daemon=True).start()


def instaleaza(cale, reporneste):
    subprocess.Popen([cale, '/VERYSILENT', '/SUPPRESSMSGBOXES', '/NORESTART'] + (['/AUTOUPDATE'] if reporneste else []))
