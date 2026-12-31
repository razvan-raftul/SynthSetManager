# Synth Set Manager – aplicația pentru seturile Kronos și Korg Pa

Refăcută pe 19 decembrie 2026 ca aplicație Windows adevărată (fereastră nativă, wxPython), la cererea lui Răzvan. Versiunea din noiembrie era o pagină deschisă în Chrome; nu mai există.

## Instalare și actualizare
SynthSetManager-Setup.exe din release-ul „latest” de pe github.com/razvan-raftul/SynthSetManager. Se instalează în AppData\Local\Programs\Synth Set Manager, cu scurtătură pe desktop.
Fiecare commit pe main: build pe Windows, proba de la tastatură (proba_windows.py), proba de instalare, apoi release. Dacă o probă pică, nu se publică nimic. Versiunea: 2.0.<numărul build-ului>.
La pornire aplicația caută versiune nouă și o instalează singură (bara de progres, NVDA spune doar procentul). Cât e deschisă, caută la 30 de minute, descarcă în tăcere și instalează la închidere. Nu se actualizează peste modificări nesalvate.
Claude poate urca direct în depozit (add_repo cu acces push).

## Fereastra
Control+1 Kronos, Control+2 Pa4 (Pa3X și Pa4X, fosta Seria Pa), Control+3 Pa5, Control+4 Ajutor, Control+5 Setări. F1 = ajutorul pentru locul în care ești. Alt+1, Alt+2... taburile din secțiune.
Kronos: Set list-uri, Combi-uri, Programe, Sample-uri, Adu din alt set, Verificare, Ascultă, Compară (compara.py), Global (kronos_global.py: setările din GLB1, doar în seturile de pe laptop).
Pa4: Performance-uri, Style-uri, Sunete, Pad-uri, Sample-uri, Adu din alt set, Verificare, STS-uri.
Pa5: Set List-uri, Matrix, Preferate, Adu din alt set, Verificare, STS-uri, Foldere, Ascultă, Schimbă ritmul (la Pa4: Alt+0, al zecelea tab).
În liste: Alt+săgeți mută, F2 redenumește, Control+M mută la, Control+X/C/V taie, copiază, lipește, Delete șterge, Enter arată sample-urile, Spațiu ascultă un sample (Control+L în Adu din alt set), Control+U unde e folosit, F1 = toate comenzile listei.
Control+S salvează, Control+Shift+S set nou, Control+Z anulează, Control+Y reface, Control+F caută. Fără F12 (îl folosește un add-on NVDA).
Textele: scurte, fără explicații.

## Ce face
Tot ce se modifică stă în memorie până la Salvează. Scrierea: întâi fișier alăturat, apoi înlocuire. Nu face backup (le face Răzvan).
Kronos, mutarea: se schimbă singure timbrele combi-urilor, programul de Drum Track al programelor (octeții 2688 număr, 2689 bancă, verificat pe setul de fabrică) și sloturile din set list-uri. HD-1 și EXi nu se amestecă.
Kronos, trimiterea prin cablu (kronos_trimite.py, meniul Kronos, Ctrl+Shift+W, 28 decembrie 2026): programe, combi-uri și set list-uri din setul deschis, direct în memoria Kronos-ului, fără Disk (mesajele 72, 73, 76). Citește întâi ce e acolo, sare peste ce e la fel, face copie în APPDATA\SynthSetManager\copii de pe Kronos (ultimele 20), scrie, recitește, salvează banca. „Pune înapoi” folosește ultima copie. Nu trimite sample-uri, drum kituri și wave sequence-uri. Băncile HD-1/EXi de alt fel decât pe Kronos se refuză. ÎNCERCAT DOAR CU UN KRONOS SIMULAT; codurile răspunsului 24 sunt toate explicate în CODURI (1–7, 64–66, din documentul Korg). Set list-ul are 80 KB într-un mesaj: de văzut dacă driverul îl lasă.
Kronos Live (kronos_live.py, Ctrl+K, 29 decembrie 2026): memoria Kronos-ului citită prin cablu și deschisă ca un set, cu aceleași taburi. Schimbările pleacă imediat (73), rămân după oprire doar la Ctrl+S (76); „Nu salva” trimite înapoi ce era. Băncile neschimbate se iau din APPDATA\SynthSetManager\Kronos Live, după amprentele SHA-1 ale Kronos-ului (37–3A). Sample-urile: doar văzut și legat, Korg nu are mesaj pentru adăugat sau șters. Probat cu un Kronos simulat (kronos_fals.py, SSM_KRONOS_PROBA=<pcg>), pe setul 22 întreg. NEÎNCERCAT pe unul adevărat: de văzut viteza citirii și mesajele de 80 KB. Fostul Ctrl+K, „Lucrez doar pe Kronos”, nu mai există.
Ajutor (ajutor.py): secțiunile scrise se schimbă în același commit cu funcția pe care o descriu; tastele se iau singure din meniuri și din comenzile taburilor.
Seria Pa, mutarea: referințele din performance-uri, STS, style-uri și pad-uri se rescriu la salvare.
Legătura cu sample-uri: pe zonele active ale unui program HD-1 (tip 1, UUID-ul setului, număr) sau înlocuind ID-ul multisample-ului într-un sunet Pa.

Pa5 (pa5_lib.py, pa5_edit.py, pagini5.py, 24 decembrie 2026): Set List-uri (piesele de pe butoanele Matrix, 12 pe pagină), cele 3 seturi de paduri de pe Matrix, cele 11 performance-uri preferate. Ctrl+N adaugă, F3 pagina și butonul, F4 ritmul și tempoul. Ctrl+R face o piesă nouă dintr-un ritm din set (nume, tempo, cu ce începe). Adu din alt set: ritmuri, performance-uri, paduri, cu sunetele și sample-urile lor; rămâne în memorie până la Ctrl+S, se poate anula.
STS-uri (sts.py, ultimul tab, Alt+8 la Pa4 și Alt+6 la Pa5): banca sau folderul, ritmul, cele 4 STS-uri, Enter = alegi performance-ul care intră în el; Ctrl+C și Ctrl+V copiază un STS în altul. La Pa5 întreabă dacă se schimbă și în piesele din SongBook făcute din ritm (au copia lor); Ctrl+T în Set List-uri = STS-urile piesei. STS-ul e o copie a performance-ului: dacă schimbi apoi performance-ul, STS-ul rămâne cum era.
Foldere (foldere.py, Pa5, Alt+7): folderele cu performance-uri. Ctrl+B le numește Local01-Local10, User01…, ca butoanele Piano, E.Piano, Organ, Guitar, Strings, Brass, Trumpet, Sax, Woodwind, Synth, World să le deschidă; numele date de om stau în „Nume foldere.txt”, în rădăcina setului; Delete le dă înapoi numele. Alt+Sus/Jos = alt buton, F2 = alt nume, Enter pe performance = mutat în alt folder. Preferatele se rescriu. Regula cu Local01 vine de la un singur om, de pe korgforums.com (t=130490): NU e încercată pe orgă.
Ascultă (asculta.py, pa5_canta.py, Pa5, Alt+8; Ctrl+L în Set List-uri, Matrix și Adu din alt set): cântă ritmurile și padurile setului. Fereastra: Spațiu pornește/oprește, F1-F4 variațiuni, F5-F8 break 1-4 (Fill la Korg), B pauză (Break la Korg), I intro, R ending, 1-7 acordul (Alt = diez), M minor, V septimă, plus/minus tempoul, N/P alt ritm. Cântatul (Claviatura, Maini în pa5_canta.py): literele A-L, X/Z octava, Shift+F1-F4 cele 4 STS-uri ale ritmului; orice claviatură MIDI legată (python-rtmidi, Intrari), cu splitul din performance; acordul din stânga schimbă ritmul. Portul Kronos-ului e ținut de legătura live: notele vin prin Kronos.clape. „Ce ascult” are și Performance-uri și Sunete; Ctrl+L și în Foldere. Neîncercat cu o claviatură adevărată. Motorul e FluidSynth 2.4.6 (LGPL, dll-urile în fluidsynth\). Sunetele setului se fac SoundFont temporar; cele din fabrică nu sunt în set, le ține locul GeneralUser GS (sunete.sf2 în release, descărcat o dată în APPDATA). NU sună la fel ca orga: fără efectele, filtrele și anvelopele sunetelor. Proba: SSM_FARA_SUNET=1.
Ascultă la toate seriile (26 decembrie 2026): Pa4 Alt+9, Kronos Alt+7, Ctrl+L în tabul fiecărui fel de sunet. surse.py = ce se poate cânta din fiecare fel de set. pa4_canta.py = ritmurile, padurile, performance-urile și sunetele Pa3X (formatul e descris acolo; acordajul verificat pe sunetele din Ceamakito PA3X 2027). kronos_canta.py = programe și combi-uri: doar sample-urile user, cu octava, tonul, clapele și vitezele lor; fără filtre, anvelope și efecte; programele cu drum kit user nu se citesc încă. Q la Kronos = sunetul vine de pe Kronos, literele cântă pe el.
Sunetele din fabrică (fabrica.py): nu sunt în set și nu se pot descărca legal. Se iau de pe orga lui: „Ia de pe orgă sunetele din fabrică” cântă notele prin USB și înregistrează intrarea de sunet pe care aude orga (o caută singur, și canalul MIDI la Pa). Stau în APPDATA\SynthSetManager\fabrica, doar pe calculatorul lui: NU se pun în release sau pe GitHub. Probat doar cu o orgă simulată. Până le ia, le țin locul sunete General MIDI.
Cum arată o piesă și un ritm: pa5_piesa.py. Sunete, multisample-uri, sample-uri și capcana ID-urilor la fel cu alt conținut: pa5_sunete.py. Formatul e descris în pa5_lib.py.

## Nu face încă
Pa5: nu a fost încercat pe o orgă adevărată. Din fabrică știe doar padurile și performance-urile găsite în seturi.
Song-urile din .SNG (Kronos) și SongBook-ul (Pa) nu urmează sunetele mutate. Legătura performance – style nu se schimbă la mutarea unui style.
Nu face multisample-uri noi din WAV. Nu aduce drum kit-uri și wave sequence-uri cu sample-uri user.

## Aflat pe 19 decembrie 2026
Numele băncii vine din ID-ul ei din PCG (0–4, 0x8000 = I-F, 0x20000+ = U-A...), nu din ordine: setului de fabrică îi lipsește U-G, iar codul vechi citea greșit băncile de după ea.
Pa: la style și pad PC-ul sunetului e la +2 față de MSB (la performance și STS la +3). Vechiul pa_transfer scria la +3 și la style-uri: nu schimba sunetul, ci strica octetul de după. Reparat aici; copia din Korg Pa Manager\Pa Tools are încă greșeala. Cele 5 style-uri din Ceamakito PA3X 2027 au octetul acela schimbat (sunetele lor sunt corecte, fiindcă au rămas pe același loc).
Sample-urile Pa comprimate (codul 0x80 la octetul 9; 0x10 = 16 biți): 8 biți pe punct, diferența față de punctul dinainte, pas e^(|cod|/23,3)-1, aflat din bucle și din sunetele cu înălțime; bun pentru ascultat, nu e tabelul exact (pa_sunet.py).
Originalele celor 5 style-uri: 4 în Luis last, FAVORITE01 locurile 5, 11, 13, 14; ES PAM în Mugurel, FAVORITE11 locul 4. Copia reparată: Ceamakito PA3X 2027 reparat.SET.
SDB1 (numele vechi din set list) are și el octet de control la +11.
KSF: SMD1 = rata (4), atribute (bitul 0x10 = comprimat), canale, biți, număr de sample-uri, apoi date pe 16 biți big endian.

## Fișiere
main.py fereastra; ajutor.py ajutorul; kronos_live.py Kronos Live; kronos_fals.py Kronos-ul simulat pentru probe; pagini.py și setlist.py taburile; comun.py setări, NVDA, liste; actualizare.py; kronos_edit.py și pa_edit.py modificarea seturilor; kronos_lib.py și pa_*.py citirea și transferul; teste.py probe pe seturi adevărate (și `teste.py pa5 <KST>`, `teste.py pa5adu <sursa.KST> <tinta.KST>`); proba_windows.py proba din build.
Setările: %APPDATA%\SynthSetManager\setari.json. Erorile: erori.txt, în același loc.
Schimbă ritmul (28 decembrie 2026; parti.py, pa5_ritm.py, Pa5, Alt+9): ritmuri, elemente, piste. Pe pistă: Enter bate pas cu pas, Ctrl+I fișier MIDI, Ctrl+U WAV (face sample, tobă și o trusă cu toate clapele pe el), F2 sunetul, Delete, Ctrl+C/V. Pe element: Ctrl+C/V, Ctrl+I îl ia din alt ritm. Pe ritm: Ctrl+D copie. Ctrl+L ascultă. Formatul e descris în pa5_ritm.py; scrierea notelor verificată pe 6869 de piste. NEÎNCERCAT pe o orgă adevărată.
Schimbă ritmul la Pa4 și Pa3X (pa4_ritm.py; Alt+0): aceleași comenzi. Scrierea verificată: 229 de ritmuri rescrise identic, 1280 de schimbări la întâmplare fără să se strice altceva. Regula lui: ce se face la Pa5 se face și la celelalte Pa.
Seturile de Pa4X se deschid din 28 decembrie 2026 (pa_lib.py, sus, are diferențele față de Pa3X). 32 de fișiere rescrise identic. PCM-urile nu se mai țin în memorie, se citesc de pe disc când e nevoie. Între Pa3X și Pa4X nu se aduc sunete. NEÎNCERCAT pe o orgă adevărată.
