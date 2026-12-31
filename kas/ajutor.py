"""Tabul Ajutor: secțiuni alese dintr-o listă. Textele se schimbă în același commit cu funcția pe care o descriu; tastele din meniuri se iau singure."""
import wx

SECTIUNI = [
('Cum începi', '''
Aici citești ecranul Kronos-ului pe laptop și îl atingi de la tastatură.
Control R te duce înapoi la Synth Set Manager, unde erai. Tot Control R te aduce iar aici. Legătura rămâne pornită.
Filele: Control 1 Ecran, Control 2 Butoane, Control 3 Ajutor, Control 4 Setări.
Prima dată mergi în Setări, scrii numele și parola de rețea din Kronos și apeși Leagă. Data viitoare se leagă singură.
După ce s-a legat, stai în fila Ecran. Acolo se întâmplă aproape tot.
A fost probat doar cu un Kronos simulat. Încă nu a fost probat pe unul adevărat.
'''),
('Ce îți trebuie', '''
Un Kronos cu programul KronosScreenRemoteDaemon instalat în el.
Un adaptor de rețea USB pus în Kronos, unul pe care Kronos-ul îl recunoaște, și un cablu de rețea până la laptop sau până la router.
Dacă laptopul nu are mufă de rețea, încă un adaptor pentru el.
Cablul USB ca de imprimantă nu ajunge pentru ecran. Acela e pentru MIDI, adică pentru restul din Synth Set Manager.
Atenție: programul din Kronos nu e făcut de Korg și intră adânc în sistem. Nu-l instala fără discurile de restaurare gata făcute și fără setul tău salvat pe stick.
'''),
('Cum te conectezi', '''
1. Pui adaptorul de rețea în Kronos și cablul între el și laptop sau router. Pornești Kronos-ul.
2. Pe Kronos, în Global, la rețea, pui un nume și o parolă. Aici s-ar putea să ai nevoie de cineva care vede, o singură dată.
3. Tot în Global, la Basic, câmpul Text Anti-aliasing trebuie să fie pe Off. Altfel scrisul nu se poate citi.
4. În aplicație, în Setări, scrii același nume și aceeași parolă. Adresa o lași goală, o caută aplicația.
5. Apeși Leagă. Când auzi Legat de Kronos, e gata.
Control L leagă și dezleagă. Dacă legătura cade, aplicația încearcă singură din nou.
Parola nu e ascunsă pe drum. Folosește aplicația doar pe cablu direct sau în rețeaua ta de acasă, nu pe un wi-fi public.
'''),
('Cum citești ecranul', '''
Sus și jos merg pe rândurile de pe ecran. Stânga și dreapta merg pe lucrurile din rând.
Primul rând e titlul paginii.
Control T spune pagina. Control A spune ce e ales. Control F caută un cuvânt pe ecran.
Când se schimbă ceva după ce apeși, aplicația îți spune ce s-a schimbat.
'''),
('Cum atingi și cum schimbi valori', '''
Enter sau Spațiu atinge pe Kronos lucrul pe care ești.
Ca să schimbi o valoare: mergi pe ea, apeși Enter, apoi plus sau minus. Sau scrii numărul cu cifrele și apeși Control Enter.
Escape e butonul Exit de pe Kronos, iar Control Enter e butonul Enter. Merg și în fila Ecran, și în fila Butoane, la fel ca plus, minus, cifrele și punctul.
Control P îți dă lista filelor din pagină. Control M deschide meniul paginii, cel din colțul de sus.
'''),
('Ferestrele mici', '''
Când pe Kronos se deschide o fereastră mică sau un meniu, aplicația spune Fereastră și îți arată doar ce e în ea.
F9 trece între fereastra mică și tot ecranul.
Alegi cu Enter. Escape o închide, dacă are ieșire.
'''),
('Ce poți face pe Kronos', '''
F1 Set List: alegi set list-ul și sloturile pentru cântat.
F2 Combi: combi-urile și timbrele lor, volumul, programul și clapele fiecărui timbru.
F3 Program: sunetele, cu filtre, efecte și restul.
F4 Sequencer: înregistrezi și cânți melodii.
F5 Sampling: înregistrezi și tai sample-uri.
F6 Global: setările orgii, MIDI, rețeaua, protecția memoriei.
F7 Disk: încarci și salvezi seturi.
Restul butoanelor de pe panou sunt în fila Butoane.
Pentru mutat și redenumit sunete e mai ușor cu Kronos Live, pe cablul USB. Control R te întoarce în Synth Set Manager, iar acolo apeși Control K.
'''),
('Fila Butoane', '''
Control 2 te duce aici. Ai trei locuri, treci între ele cu Tab.
Primul e Bănci. Cu sus și jos alegi banca, cu Enter o apeși. Sunt toate: I-A până la I-G, U-A până la U-G și cele duble, U-AA până la U-GG. La cele duble aplicația apasă singură amândouă butoanele, de exemplu I-A cu U-A.
Banca se schimbă doar când pe orgă e pagina de cântat a unui program sau combi, ca atunci când apeși butonul cu mâna. Băncile duble sunt doar pentru programe.
I-G apăsat încă o dată trece la băncile General MIDI.
Al doilea e lista Butoane: Help, Compare, Start, Rec, Pause, Rewind, Fast Forward, Locate, Tap Tempo, KARMA, Drum Track, SW1, SW2, Sampling, Reset Controls. Enter apasă.
Al treilea sunt butoanele de la potențiometre: Timbre Track, Audio, External, RT Knobs, Tone Adjust, Mixer Knobs, Solo, cele opt Play Mute și cele opt Select.
Potențiometrele, slider-ele și joystick-ul nu sunt aici, doar butoanele.
Plus și minus schimbă valoarea, direct din tastatură. Cifrele scriu numere, iar Control Enter le confirmă.
'''),
('Un exemplu: încarci un set', '''
Apeși F7, Disk. Cu Control P alegi fila Load.
Cu săgețile cauți stick-ul sau discul și apeși Enter pe el, apoi la fel folderul și fișierul.
Control M deschide meniul paginii. Alegi Load Selected cu Enter.
În fereastra care apare cauți OK și apeși Enter.
Atenție: încărcarea înlocuiește sunetele din băncile setului. Salvează întâi ce ai.
'''),
('Când nu merge', '''
Nu găsesc Kronos-ul: verifică să fie pornit de cel puțin un minut, cablul de rețea și luminița de la adaptor. Dacă tot nu merge, scrie în Setări adresa care apare pe Kronos, în Global, la rețea.
Numele sau parola nu sunt bune: trebuie scrise exact ca pe Kronos, cu litere mari și mici la fel.
Sunt legat, dar nu pot citi scrisul: pe Kronos, în Global, la Basic, pune Text Anti-aliasing pe Off.
Nu s-a schimbat nimic pe ecran: atingerea a ajuns, dar locul acela nu face nimic. Încearcă lucrul de lângă el.
Kronos-ul încă pornește: mai așteaptă puțin și încearcă din nou.
'''),
]
TASTE_ECRAN = '''În filele Ecran și Butoane
Plus și minus: schimbă valoarea.
Cifrele: tastele cu numere de pe Kronos.
Control Enter: butonul Enter.
Punct sau virgulă: punctul.
Escape: butonul Exit.
Doar în fila Ecran
Sus și jos: rândurile.
Stânga și dreapta: lucrurile din rând.
Enter sau Spațiu: atinge.
'''


def taste(cadru):
    out, mb = [TASTE_ECRAN], cadru.GetMenuBar()
    for k in range(mb.GetMenuCount()):
        out.append('Meniul ' + mb.GetMenuLabelText(k))
        for it in mb.GetMenu(k).GetMenuItems():
            t = it.GetItemLabel().replace('&', '').split('\t')
            if len(t) > 1:
                out.append('%s: %s.' % (t[1].replace('Ctrl', 'Control').replace('+', ' '), t[0].rstrip('…')))
        out.append('')
    return '\n'.join(out)


class Ajutor(wx.Panel):
    def __init__(s, nb, cadru):
        super().__init__(nb)
        s.S = SECTIUNI + [('Comenzi rapide', lambda: taste(cadru))]
        b = wx.BoxSizer(wx.VERTICAL)
        b.Add(wx.StaticText(s, label='Secțiuni, Enter citește:'), 0, wx.ALL, 4)
        s.l = wx.ListBox(s, choices=[n for n, _ in s.S])
        s.l.SetName('Secțiuni')
        b.Add(s.l, 1, wx.EXPAND | wx.ALL, 4)
        b.Add(wx.StaticText(s, label='Textul:'), 0, wx.ALL, 4)
        s.t = wx.TextCtrl(s, style=wx.TE_MULTILINE | wx.TE_READONLY)
        s.t.SetName('Textul')
        b.Add(s.t, 2, wx.EXPAND | wx.ALL, 4)
        s.SetSizer(b)
        s.l.Bind(wx.EVT_LISTBOX, lambda e: s.pune())
        s.Bind(wx.EVT_CHAR_HOOK, s.tasta)
        s.l.SetSelection(0)
        s.t.SetValue(SECTIUNI[0][1].strip())

    def pune(s):
        t = s.S[max(0, s.l.GetSelection())][1]
        s.t.SetValue((t() if callable(t) else t).strip())
        s.t.SetInsertionPoint(0)

    def tasta(s, e):
        k, f = e.GetKeyCode(), wx.Window.FindFocus()
        if f is s.l and k in (wx.WXK_RETURN, wx.WXK_NUMPAD_ENTER):
            s.t.SetFocus()
        elif f is s.t and k == wx.WXK_ESCAPE:
            s.l.SetFocus()
        else:
            e.Skip()
