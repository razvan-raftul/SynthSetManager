"""Tabul Ajutor: secțiuni alese dintr-o listă, fiecare cu textul ei.

Textele scrise sunt în SECTIUNI; când se schimbă ceva în aplicație, se schimbă și aici, în același commit.
Tastele nu se scriu de mână: se iau din meniuri și din comenzile taburilor, deci sunt mereu cele adevărate.
Proba din build pică dacă un tab nou nu are secțiune în TABURI."""
import wx
from comun import *

SECTIUNI = [
('inceput', 'Cum începi', '''
Synth Set Manager lucrează cu seturile de Kronos, Pa4, Pa3X și Pa5. Le deschizi pe laptop, le aranjezi și le duci înapoi pe orgă.
Sus sunt filele mari: Control 1 Kronos, Control 2 Pa4 și Pa3X, Control 3 Pa5, Control 4 Ajutor, Control 5 Setări.
Fiecare claviatură are taburile ei: Alt 1, Alt 2 și așa mai departe. Alt 0 e al zecelea.
Control O deschide un set. Aplicația face singură o copie de lucru în Documente, Synth Set Manager. Setul de unde l-ai luat nu se atinge.
În orice listă, F1 deschide ajutorul ei: ce poți face acolo și cu ce taste. Escape te aduce înapoi în listă.
Shift F10, sau tasta Aplicații, deschide comenzile listei, de exemplu șterge sau redenumește. Mergi cu săgețile și Enter o face pe cea aleasă.
Scrii un număr într-o listă și sari la locul acela.
Shift F1 deschide tot ajutorul, în tabul lui, la secțiunea locului în care ești.
'''),
('salvare', 'Salvarea, anularea și căutarea', '''
Ce schimbi stă în memorie până apeși Control S.
Control Shift S salvează ca set nou.
La fiecare Control S, varianta de dinainte a setului se păstrează în Documente, Synth Set Manager, Copii. Merge la Kronos și la toate seriile Pa. Rămân ultimele zece. Din meniul Fișier, Copiile setului, alegi una veche, după dată și oră, și o pui la loc.
La Kronos, Control Z te întoarce la ce aveai. La Pa, ce aveai rămâne și el printre copii, deci te întorci alegându-l de acolo.
Control Z anulează, Control Y refă.
Control F caută după nume în locul în care ești: din Sample-uri caută doar în sample-uri, din Combi-uri sau Programe le arată întâi pe acelea. La Kronos caută și în toate set list-urile. În tabul Ajutor caută în ajutor.
Control Shift F caută peste tot deodată, și în sample-uri. Lângă fiecare rezultat spune ce este.
Pe butonul cu numele setului, stânga și dreapta trec prin seturile încărcate, iar Delete scoate setul din aplicație. Fișierele rămân pe laptop.
Aplicația nu face copii de rezervă ale seturilor tale. Pe acelea le faci tu.
'''),
('k_set', 'Kronos: set list-uri, combi-uri și programe', '''
În Set list-uri, prima listă are set list-urile, a doua sloturile. Enter te duce la sloturi, Escape te aduce înapoi.
Enter pe un slot pune un sunet acolo. Insert îl bagă între celelalte.
F2 redenumește. Alt cu săgeți mută. Control X, C și V taie, copiază și lipesc.
Delete golește slotul și te întreabă dacă rămâne gol sau dacă vin următoarele în locul lui. Shift Delete le aduce direct, fără întrebare.
F3 spune din ce bancă e slotul, iar de două ori repede spune dacă e combi sau program. F4 spune volumul, iar de două ori repede te lasă să scrii alt volum. Control L îți deschide fereastra în care cânți cu sunetul din slot, iar N și P trec la slotul următor și la cel dinainte.
Control F găsește un sunet în orice set list. Scrii o parte din nume, cu săgeata în jos alegi, Enter te duce în set list-ul și pe slotul lui. Dacă e legat cablul, trece și Kronos-ul acolo.
Tot F3, în Combi-uri și Programe, spune în ce set list e pus sunetul, cu numele și numărul lui, și pe ce slot. Dacă e în mai multe, le spune pe toate. De două ori repede, F3 spune banca și locul din ea.
În Combi-uri și Programe alegi banca, apoi sunetul. Când muți un sunet, timbrele din combi-uri și sloturile din set list-uri merg singure după el.
Băncile HD-1 și EXi nu se pot amesteca. Așa e făcut Kronos-ul.
Enter pe un combi deschide timbrele. Din Set list-uri, Control T face același lucru pentru combi-ul din slot. Vezi secțiunea Timbrele.
Control U spune unde e folosit un sunet.
În Combi-uri, Control N face un combi nou din programe. Alegi primul, de exemplu un pian, apoi îl pui pe al doilea peste el, de exemplu niște strings, și tot așa până la 16. La sfârșit îi dai un nume.
Combi-ul merge pe locul gol pe care stai, sau pe primul loc gol din bancă. Se deschid imediat timbrele lui, ca să le reglezi volumul, transpunerea și de la ce notă la ce notă cântă.
Control Shift N împarte clapele între două sunete. Alegi sunetul din stânga, apoi pe cel din dreapta, combi sau program. Apoi apeși pe orgă prima clapă din partea dreaptă, sau o alegi din listă și dai Enter. Combi-ul se face singur, pe un loc gol. Din Set list-uri te întreabă dacă îl pune și acolo.
La împărțire, efectele master, adică reverb-ul și delay-ul, sunt ale sunetului din dreapta. Cele două sunete păstrate în set nu se schimbă. Volumele le potrivești din Timbre.
Efectele combi-ului nou sunt cele ale primului program. Le schimbi cu E.
Într-un set de pe laptop, combi-ul ajunge pe orgă cu Control Shift W. În Kronos Live ajunge imediat.
'''),
('live', 'Kronos Live: lucrezi direct pe Kronos', '''
Control K intră în Kronos Live și tot Control K iese. Îți trebuie doar cablul USB.
La intrare aplicația citește memoria Kronos-ului. Prima dată poate ține câteva minute. După aceea citește doar ce s-a schimbat. Escape oprește citirea.
Cât citește, Kronos-ul poate să nu cânte note noi. Nu intra în Kronos Live în timpul unei cântări.
Control Shift B pornește sau oprește un bip scurt când ajunge ceva pe Kronos, și unul mai gros când ajunge ceva din Kronos în laptop, de exemplu când schimbi sunetul de pe orgă. E bipul aplicației, din laptop. Bipul Kronos-ului se face doar la atingerea ecranului.
După aceea lucrezi ca într-un set: set list-uri, bănci, combi-uri, programe, nume, timbre, mutări, anulare. Tastele sunt aceleași.
Ce schimbi pleacă imediat pe Kronos și se aude. Rămâne și după oprire doar dacă apeși Control S.
După Control S te întreabă dacă pune schimbările și în setul de pe laptop, cel pe care îl aveai deschis înainte de Control K. Merge pentru orice: programe, combi-uri și set list-uri. Pune și în set le scrie în amândouă. Doar în Kronos lasă setul neatins.
Dacă în set era altceva în locul acela, te întreabă înainte să înlocuiască.
Ce scrii cu Control W se adună și el. Te întreabă la următorul Control S sau la ieșire.
Dacă ieși și alegi Nu salva, Kronos-ul primește înapoi ce era.
Dacă scrii ceva din panoul Kronos-ului, aplicația citește din nou banca aceea.
Înainte de fiecare salvare se face o copie pe laptop. După ce ieși din Kronos Live, din meniul Kronos, Pune înapoi aduce ce era înainte de ultima salvare.
Control Shift W aduce ce e pe Kronos într-un set nou pe laptop. Control Shift S face același lucru. Cum merge scrie la Kronos: trimiți din set, fără Disk.

Sample-urile în Kronos Live
Vezi sample-urile încărcate în Kronos și ce programe le folosesc. Poți lega un program la alt sample încărcat.
Nu poți adăuga, șterge sau muta sample-uri. Kronos-ul nu primește asta prin cablu. Sample-urile noi intră doar din Disk.
Adu din alt set merge dacă sample-urile sunetului sunt deja încărcate în Kronos.
'''),
('k_cablu', 'Kronos: cum îl legi cu cablul', '''
Folosești un cablu USB ca la imprimantă. Capătul pătrat intră în Kronos, celălalt în laptop. Kronos-ul trebuie să fie pornit.
Aplicația îl găsește singură. Când îl găsește, sau când deschizi un set, verifică singură dacă setul deschis e același cu cel din orgă și îți spune ce bănci diferă.
Cât e legat, săgețile din liste trec Kronos-ul pe sunetul ales. În Set list-uri, orga trece în modul Set List, pe același set list și slot. În Combi-uri și Programe trece în modul acela. Când schimbi sunetul sau slotul pe Kronos, aplicația îi spune numele. Control Shift K oprește sau pornește vorba asta.
Cursorul merge și el după orgă: când schimbi acolo combi-ul, programul sau slotul, aplicația trece pe același loc, cu tot cu tabul potrivit. Merge când ești în Set list-uri, Combi-uri sau Programe. Control Shift U oprește sau pornește urmărirea.
Locul e cel din setul deschis, deci deschide același set ca pe orgă, sau Kronos Live.
Pe Kronos, în Global, pagina MIDI, trebuie bifate Enable Program Change, Bank Change, Combination Change și Enable Exclusive. Le salvezi din meniul paginii, cu Write Global Setting.
Canalul din Global trebuie să fie același cu cel din Setările aplicației. De obicei e 1.
Dacă nu-l găsește: verifică să nu fie deschis alt program care folosește Kronos-ul, scoate și pune cablul, apoi apasă din nou.
'''),
('k_trimite', 'Kronos: trimiți din set, fără Disk', '''
Control Shift W trimite din setul deschis în Kronos: un sunet, o bancă, un set list sau toate programele și combi-urile.
Merge și invers: aduce ce e în Kronos într-un set nou pe laptop. În Kronos Live, Control Shift W face direct asta. Când ești în setul tău, e ultimul rând din listă.
Scrii numele setului și bifezi ce vrei: programele, combi-urile, set list-urile, trusele de tobe cu wave sequence-urile, Global, sample-urile. La început sunt toate bifate. Ce nu bifezi rămâne cum e în setul de pe laptop.
Setul nou e un folder în Documente, Synth Set Manager, Kronos, dacă nu ai schimbat folderul în Setări. Apare în listă la Control O.
Sample-urile nu vin prin cablu, se copiază din setul de pe laptop. De aceea setul din care ai încărcat Kronos-ul trebuie să fie și în aplicație.
Ultima bifă înregistrează sunetele din fabrică și EXi din set list-uri, ca să sune mai bine la Control L. Pentru ea legi și sunetul din ieșirea Kronos-ului în intrarea laptopului. Ține cam un minut de fiecare sunet. Escape oprește, ce s-a luat rămâne, iar data viitoare continuă de acolo.
Dacă trimiți un combi sau un set list, aplicația verifică singură dacă pe orgă sunt aceleași programe. Dacă sunt altfel, îți spune care și te întreabă dacă le trimite și pe ele. Dacă sunt la fel, nu întreabă nimic.
Întâi face o copie cu ce era pe Kronos, apoi scrie, citește din nou și salvează.
La sfârșit apare o fereastră care spune Trimis și salvat în Kronos. Atunci rămâne și după ce oprești orga, nu mai apeși Write.
Dacă nu-ți place rezultatul, din meniul Kronos alegi Pune înapoi.
Tot setul trimite programele, combi-urile și set list-urile dintr-o dată, fără Global. E bun când pe Kronos sunt deja aceleași sample-uri. Locurile care sunt deja la fel le sare.
Tot setul, cu setările din Global trimite și ce e în tabul Global: transpunere, curbe, pedale, scalele de utilizator. Le poți trimite și singure, cu Doar setările din Global.
Legăturile MIDI, cum sunt Enable Exclusive, Program Change și canalul, precum și protecția memoriei, rămân mereu cum le ai pe orgă.
Nu trimite sample-uri, truse de tobe și wave sequence-uri. Pe acelea le încarci din Disk.
Control W scrie pe Kronos sunetul care cântă acum, cu ce ai schimbat la el.
'''),
('k_timbre', 'Kronos: timbrele unui combi', '''
Enter pe un combi îi deschide timbrele, toate 16. Din Set list-uri, Control T. F7 le deschide de oriunde pe ale combi-ului care cântă acum pe Kronos.
Sus și jos alegi timbrul.
M îl pune pe mut sau îi dă drumul.
Stânga și dreapta schimbă volumul cu 1, iar cu Control cu 10. V te lasă să scrii volumul.
Shift cu stânga și dreapta îl transpune cu un semiton. Control Shift, cu o octavă.
S e solo: se aude doar timbrul acela. Încă o dată S și se aud toate. Solo nu se salvează și se oprește când închizi fereastra.
E deschide efectele, direct pe timbrul acela. P pune alt program. O îl oprește de tot sau îl pornește.
Enter deschide toate setările: volum, balans, acordaj fin, de la ce notă la ce notă cântă, cât de tare trebuie să apeși, canalul MIDI și altele.
Alt cu săgeți mută timbrul. Control X și V fac schimb între două timbre. Control C și V îl copiază, și în alt combi. Când lipești, ce era pe timbrul acela se înlocuiește.
Efectele combi-ului nu vin cu timbrul copiat, deci în alt combi poate suna puțin altfel.
Control Z anulează. F3 spune banca programului, F4 spune tot despre timbru.
Dacă în listă auzi canal 5, de exemplu, timbrul acela nu se aude de pe clape, pentru că ascultă pe alt canal.
Cu cablul legat, dacă pe Kronos cântă chiar combi-ul acela, auzi schimbarea imediat. În Kronos Live rămâne salvată după Control S. Într-un set de pe laptop se salvează în set.
'''),
('k_efecte', 'Kronos: efectele', '''
F8 deschide efectele sunetului care cântă acum, program sau combi. Prima listă are efectele. La combi, Tab te duce la a doua listă, cu timbrele.
La fiecare efect auzi numele, locul, dacă e pornit și intensitatea.
Spațiu pornește sau oprește efectul pe care stai. A le oprește pe toate, iar încă o dată A le pornește la loc doar pe cele care erau pornite. R face la fel doar cu reverb, D doar cu delay.
Stânga și dreapta schimbă intensitatea cu 1, iar cu Control cu 10. Enter te lasă să o scrii.
Shift cu stânga și dreapta schimbă volumul efectelor Master 1 și Master 2. De obicei acolo sunt delay-ul și reverb-ul.
Efectele Insert sunt pentru timbrele care trec prin ele. Total 1 și Total 2 lucrează pe tot sunetul, de obicei sunt limiter sau egalizator. Dacă le oprești și pe ele, sunetul poate ieși mai tare sau mai încet.
În lista cu timbre, Spațiu scoate toate efectele de pe un singur timbru, iar încă o dată le pune la loc. Total 1 și Total 2 rămân, pentru că sunt ale întregului combi.
Stânga și dreapta schimbă cât merge din timbru spre Master 1, iar cu Shift spre Master 2.
Dacă mai multe timbre trec prin același Insert, trimiterea e comună și aplicația îți spune ce timbre se mai schimbă.
F4 spune tot. Control Z anulează. Control S salvează.
La combi se schimbă efectele combi-ului, nu ale programelor din el.
'''),
('k_scala', 'Kronos: scala, terța și transpunerea', '''
F5 deschide scala pentru sunetul ales. C pornește sau oprește coma. 1 până la 7 aleg tonul, Do până la Si, iar cu Alt e diez. T pornește sau oprește terța. A spune cum e acum.
F6 deschide transpunerea. Plus sau minus, apoi cifra. Sus și jos schimbă cu câte un semiton. 0 e normal.
Tot M schimbă și aici ce se întâmplă când treci pe alt sunet: fiecare cu transpunerea lui, rămâne la toate, sau se oprește. La transpunere ține și după ce închizi fereastra.
La Fiecare cu transpunerea lui, combi-urile se transpun și în set. La celelalte două nu se scrie nimic în set.
Aplicația ține minte ce ai ales cu M, și la coma, și la transpunere, și după ce o închizi.
M schimbă ce face coma când treci pe alt sunet sau slot de pe Kronos, cu fereastra F5 deschisă. Sunt trei feluri:
Fiecare sunet cu coma lui: pornești coma pe un sunet, treci pe altul și acolo nu e. Când te întorci, coma e iar pornită. Doar în felul acesta coma intră și în set, și rămâne dacă salvezi.
Coma rămâne la toate sunetele: orice sunet alegi are coma pornită, pe același ton, până o oprești cu C.
Coma se oprește când schimbi sunetul: și când te întorci e tot oprită.
La ultimele două, coma e doar pentru cântat, nu se scrie nicăieri. Un sunet salvat deja cu comă o păstrează pe a lui.
Fereastra lucrează pe sunetul care cântă acum pe Kronos. Dacă schimbi slotul pe orgă cât e deschisă, trece și ea pe sunetul nou.
Escape închide fereastra.
'''),
('k_osc', 'Kronos: oscilatoarele unui program', '''
Un program poate avea două oscilatoare, adică două sunete care cântă împreună.
Control T pe un program le deschide, din Set list-uri, din Programe sau dintr-un timbru al unui combi. F7 deschide ce cântă acum pe Kronos: timbrele la un combi, oscilatoarele la un program.
Tastele sunt ca la timbre. M pune pe mut, S e solo. Stânga și dreapta schimbă volumul cu 1, cu Control cu 10. V te lasă să scrii volumul.
Shift cu stânga și dreapta transpune cu un semiton. Control Shift, cu o octavă.
O pornește sau oprește oscilatorul 2. Pornit, folosește mai multe voci din orgă.
Enter deschide toate setările: volum, transpunere, acordaj fin, balans, trimiteri, de la ce notă la ce notă cântă și cât de tare trebuie să apeși.
Control Enter arată sample-urile. Acolo Spațiu ascultă, Enter pune alt sample, iar Control L deschide lista cu notele din care e făcut. E deschide efectele programului. B deschide ce face ribbon-ul. F4 spune tot.
Programele EXi au două motoare în loc de oscilatoare, de exemplu AL-1 sau STR-1. Au volum, mut, transpunere, balans, dar fără acordaj fin.
La celelalte programe mut înseamnă volum 0. Dacă apeși iar M cât fereastra e deschisă, volumul revine.
Atenție: dacă programul e folosit și în combi-uri, schimbarea se aude și acolo.
Control Z anulează. Control S salvează.
'''),
('k_ribbon', 'Kronos: ce face ribbon-ul', '''
Apeși B, de la bandă, în lista cu timbrele unui combi sau în lista cu oscilatoarele unui program. Se deschide fereastra Ribbon. Merge la fel în setul tău și în Kronos Live, și din fereastra de la Control L.
F9 o deschide direct, de oriunde, pentru sunetul care cântă acum pe Kronos sau pentru cel pe care ești.
Lista Ce face ribbon-ul are trei rânduri: înălțimea, în semitonuri, filtrul, adică sunetul mai luminos sau mai închis, și volumul.
Dreapta și stânga schimbă valoarea. Spațiu oprește sau pornește. Enter te lasă să scrii numărul. Înălțimea e aceeași la stânga și la dreapta, pentru că așa e făcut Kronos-ul.
Dacă treci sub zero, ribbon-ul merge invers: la dreapta coboară, la stânga urcă.
La combi ai întâi lista Timbre. Spațiu hotărăște dacă ribbon-ul merge pe timbrul acela. D îl lasă doar pe el. T îl pune pe toate. Cu Tab ajungi la ce face ribbon-ul la programul timbrului.
Semitonurile stau în program, nu în combi. Dacă programul e folosit și în alte combi-uri, te întreabă: schimb peste tot, sau fac o copie doar pentru combi-ul acesta.
Butonul Toate programele care îl au oprit le pune deodată pe 2 semitonuri. Control Z le anulează pe toate.
La unele programe filtrul sau volumul sunt deja legate de altceva, și atunci nu pun ribbon-ul peste. La programele EXi poți doar să oprești sau să pornești ribbon-ul pe timbru.
Control S salvează.
'''),
('k_incearca', 'Kronos: încearcă pe orgă sunete din fabrică', '''
Control Shift E deschide fereastra. Îți trebuie cablul legat și setul tău deschis, același ca pe orgă.
Alegi setul din care încerci. Dacă setul din fabrică e pe laptop, e primul. Apoi alegi programe sau combi-uri și banca. Poți căuta după nume.
În lista de sunete mergi cu săgețile. Când te oprești pe unul, ajunge singur pe orgă și îl cânți pe loc. Spațiu îl trimite din nou.
Enter îl pune în set list-ul ales, pe primul slot liber de la capăt, și te întreabă dacă îl scrie și pe orgă.
Sunetele stau, cât le încerci, pe locuri goale din memoria orgii. Nu se salvează, iar când închizi fereastra locurile sunt iar goale.
Merge cu sunetele din fabrică și cu orice sunet ale cărui sample-uri sunt deja în orgă. Dacă îi lipsesc sample-uri, îți spune.
'''),
('k_favorite', 'Kronos: Favorite și semnul de pe Backspace', '''
La Favorite pui sloturile la care vrei să sari dintr-o tastă, oriunde ar fi în set.
Pe un slot, un combi sau un program, Control D îl pune la Favorite. E și în comenzile listei, Shift F10. Apoi apeși tasta pe care o vrei, singură sau cu Control, Alt ori Shift.
Dacă tasta e deja luată, îți spune la ce și te întreabă dacă o suprascrii sau renunți.
De atunci, tasta aceea duce orga direct pe sunet, din orice tab de la Kronos. Fereastra aplicației trebuie să fie în față.
Dacă îi dai o tastă pe care aplicația o folosea, favoritul câștigă.
Merge orice tastă, în afară de Escape și de F-uri. F-urile rămân pentru comă, transpunere, timbre și efecte, și merg și de aici.
Tab, Enter și săgețile, puse la un favorit, merg doar în lista Favorite, fiindcă în rest umbli cu ele prin aplicație. Dacă ai pus un sunet pe o săgeată, în lista Favorite ea nu mai mută cursorul.
Alt 0 te duce direct în listă, deci tastele merg imediat. Escape iese din Favorite și te duce în Set list-uri, la sloturi.
În tabul Favorite, Alt 0, Enter trece pe sunet, F2 schimbă tasta, Delete îl scoate, Control N adaugă ce cântă acum pe orgă.
Dacă muți sunetul pe alt slot, favoritul îl găsește după nume.
Semnul: prima dată, Backspace pune un semn pe sunetul care cântă. Apoi te plimbi prin alte sloturi, iar Backspace te întoarce mereu la semn. Shift Backspace mută semnul pe sunetul de acum. Backspace de două ori, repede, scoate semnul de tot, iar orga rămâne pe sunetul pe care erai. Semnul se uită când închizi aplicația.
'''),
('k_ecran', 'Kronos Accessible Screen: ecranul orgii', '''
Control R, din partea de Kronos, îți arată ecranul orgii în locul aplicației, ca text, cu meniurile și tastele lui. Tot Control R te aduce înapoi, unde erai.
Îți trebuie cablul de rețea și programul KronosScreenRemoteDaemon instalat în Kronos. Cablul USB nu ajunge pentru ecran.
Atenție: programul din Kronos nu e făcut de Korg și intră adânc în sistem. Nu-l instala fără discurile de restaurare gata făcute și fără setul tău salvat pe stick.
Acolo, F1 până la F7 sunt modurile orgii, de la Set List la Disk. Săgețile merg pe ecran, iar Enter atinge.
Are ajutorul lui, pe Control 3, după ce ai intrat.
A fost probat doar cu un Kronos simulat, încă nu pe unul adevărat.
'''),
('k_global', 'Kronos: setările din Global ale setului', '''
Tabul Global, Alt 8, arată setările generale salvate în set. Alegi grupa, apoi setarea.
Grupele sunt MIDI, General, KARMA și Drum Track, Pedale, și scalele de utilizator.
Spațiu pornește sau oprește. Stânga și dreapta schimbă valoarea. Enter îți dă lista cu valori sau te lasă să scrii numărul.
Control P pornește tot ce trebuie pentru laptop: Enable Exclusive, Program Change, Bank Change, Combination Change, Control Change și Local Control. Îți spune ce era oprit.
Scala de utilizator 01 e cea pe care o folosește coma din aplicație. Acolo alegi cu câți cenți coboară sau urcă fiecare notă. Schimbarea se aude la toate sunetele care au scala aceea.
Control Z anulează. Control S salvează în set, nu în orgă.
Setările ajung pe Kronos prin cablu, cu Control Shift W, sau când încarci setul din Disk. Dacă încarci doar o bancă, Global nu vine. Atunci, în Disk, alegi fișierul PCG și din meniul paginii Load Global Setting.
Protecția memoriei și System Clock nu se salvează în set. Pe acelea le schimbi doar pe orgă.
În Kronos Live tabul acesta nu lucrează, e doar pentru seturile de pe laptop.
'''),
('k_compara', 'Kronos: compari două seturi', '''
Tabul Compară, Alt 9, îți spune ce diferă între setul deschis și alt set. E făcut pentru două variante ale aceluiași set.
Alegi celălalt set, apoi apeși Compară. Primul din listă e Ce e acum în Kronos: citește orga prin cablu și îți spune ce e altfel față de setul deschis. Dacă setul nu e în listă, apeși Alt set de pe calculator și alegi fișierul lui PCG.
În listă, aici înseamnă setul deschis, iar acolo înseamnă celălalt.
La Arată alegi dacă vrei tot, sau doar set list-uri, combi-uri, programe ori Global.
Enter spune amănunte, de exemplu ce volum are fiecare timbru aici și acolo. Control L ascultă sunetul din celălalt set.
Control I ia în setul deschis ce e ales. Alegi mai multe cu Shift și săgeți, sau pe toate cu Control A.
Un combi sau un program se pune pe același loc, peste ce e acolo. Un slot intră pe locul lui, iar celelalte coboară.
Dacă ce iei folosește programe care aici lipsesc, te întreabă dacă le ia și pe ele.
Celălalt set nu se schimbă. Control Z anulează, Control S salvează.
Dacă un program are sample-uri care nu sunt în setul deschis, îl iei din Adu din alt set, că acolo vin și sample-urile.
'''),
('k_disk', 'Kronos: încarci și salvezi seturi de pe orgă', '''
Pentru încărcare, pui setul pe un stick: fișierul PCG, fișierele KSC și folderul cu sample-uri, toate împreună, la fel cum sunt în folderul setului.
Pe Kronos apeși Disk, apoi fila Load. Alegi stick-ul, intri în folder, alegi fișierul și deschizi meniul paginii, Load Selected.
Dacă alegi KSC-ul se încarcă sample-urile. Dacă alegi PCG-ul, te întreabă dacă încarcă și KSC-ul cu același nume.
Atenție: încărcarea înlocuiește ce e în băncile din set. Salvează întâi ce ai pe Kronos.
Pentru salvare, tot în Disk, fila Save, din meniu alegi Save All. Asta scrie sunetele și lista de sample-uri.
Ce se vede pe ecran diferă puțin de la o versiune de sistem la alta.
'''),
('sample', 'Sample-urile', '''
La Kronos, tabul Sample-uri arată fiecare multisample, cât ocupă și câte programe îl folosesc. Poți arăta doar pe cele nefolosite.
Spațiu ascultă. Enter spune cine îl folosește: programele și combi-urile.
În lista aceea, F3 spune dacă e program sau combi, banca și locul. De două ori repede spune în ce set list e pus și pe ce slot. Enter te duce la el. Dacă e și într-un set list, te întreabă unde: în bancă sau în set list.
Alt cu săgeata stânga te aduce înapoi la sample, în aceeași listă, pe același rând.
Control L deschide lista notelor. Control E le scoate ca fișiere WAV.
Delete șterge sample-ul din set. Fișierele merg în Coșul de reciclare. Ștergerea asta nu se anulează cu Control Z.
Pe un program, Enter arată sample-urile lui, iar de acolo îl poți lega la altul.
La Pa4 și Pa3X, sample-urile nefolosite se scot din Verificare.
Dacă scrii în Setări câtă memorie liberă ai pe Kronos, aplicația îți spune cât îți mai rămâne.
'''),
('wav', 'Program sau combi din WAV-uri', '''
Face sample-uri de Kronos din WAV-urile tale, și din ele un program sau un combi. Merge la seturile de Kronos de pe laptop, nu în Kronos Live.
În tabul Sample-uri apeși Control N. Îl găsești și în meniul Kronos. Se deschide o fereastră cu lista WAV-urilor, goală la început.
În listă, Control N adaugă WAV-uri. Sau le copiezi din folderul lor cu Control C și le lipești aici cu Control V. Poți lipi și un folder întreg.
La fiecare auzi numele, nota și cât ține. Nota o ia din nume, dacă e scrisă acolo, sau din sunet. Dacă scrie nesigur, n-a putut să-și dea seama.
F2 schimbă nota: o alegi din listă, sau apeși clapa pe orgă dacă e legat cablul. Spațiu ascultă. Delete scoate din listă, fișierul tău rămâne.
Cu Tab ajungi la Ce fac. Sunt patru feluri.
Un program, cu WAV-urile împărțite pe clape: pentru un instrument înregistrat pe mai multe note. Fiecare cântă în jurul notei lui.
Un program de tobe sau efecte: fiecare WAV stă doar pe clapa lui și sună la fel cum e înregistrat. Pornesc de la Do 2, la rând.
Câte un program din fiecare WAV.
Un combi, cu câte un timbru din fiecare WAV: toate cântă deodată, cel mult 16.
Mai jos scrii numele și alegi banca. La Model poți alege un program de-al tău, de la care ia efectele și reglajele. Altfel pornește de la un program gol, fără efecte.
Fă sunetul pune totul în locuri goale. Apoi salvezi cu Control S. Control Z scoate programul, dar sample-urile rămân în tabul Sample-uri, de unde le ștergi cu Delete.
WAV-urile stereo se fac mono. Dacă WAV-ul are buclă salvată în el, se păstrează. Dacă nu, nota se termină când se termină WAV-ul.
Sample-urile noi nu trec prin cablu. Ca să le auzi pe orgă, pui setul pe stick și îl încarci din Disk.
'''),
('adu', 'Adu din alt set', '''
Alegi setul, apoi Deschide setul ales. Alegi ce fel de sunete aduci și banca.
Bifezi cu Spațiu ce vrei. La fiecare auzi câți MB adaugă și cu ce împarte sample-uri.
Control L ascultă sunetul înainte să-l aduci.
La Kronos poți aduce și din set list-uri. La Ce aduc alegi Sloturi din set list, apoi alegi set list-ul. Control A le bifează pe toate.
La Pun în set list-ul alegi unde intră sloturile în setul tău. Se pun după ultimul slot ocupat, cu numele și volumul lor, iar sunetele lor vin în bănci. Un sunet care e deja la fel în setul tău nu se pune a doua oară.
Dacă set list-ul e gol și nu i-ai dat tu un nume, ia numele celui adus.
Adu în setul deschis pune totul în locuri libere, cu sample-uri cu tot. Nu calcă peste ce ai.
La Pa5 vin și ritmuri, performance-uri și paduri, cu sunetele lor.
'''),
('verificare', 'Verificarea setului', '''
Verifică setul caută legături stricate: timbre și sloturi care cer sunete goale, sample-uri lipsă.
Doar îți spune, nu schimbă nimic.
La Kronos, Sunete prea tari arată combi-urile și programele care pot distorsiona: prea multe timbre tari deodată, sau efecte care ridică volumul la sfârșit. Sunt puse de la cel mai tare. Enter te duce la sunet, ca să-l reglezi. E o socoteală din setări, deci la urmă hotărăște urechea.
La Pa4 și Pa3X ai și raport pe sample-uri și curățenie, care face un set nou fără sample-urile nefolosite.
'''),
('canta', 'Ascultă și cântă pe laptop', '''
Control L pe un sunet sau pe un ritm deschide fereastra de cântat.
Literele A până la L sunt clapele albe, rândul de sus cele negre. X urcă o octavă, Z coboară.
Poți cânta și de pe orice claviatură MIDI legată la laptop. Acordul din stânga schimbă ritmul.
La ritmuri: Spațiu pornește și oprește. F1 până la F4 variațiunile. F5 până la F8 break-urile. B pauză. I intro. R ending.
1 până la 7 aleg acordul, cu Alt e diez. M face minor, V septimă. Plus și minus schimbă tempoul.
Shift cu F1 până la F4 alege STS-ul. N și P trec la următorul și la cel dinainte.
La Kronos fereastra e alta: vezi Cântă pe laptop cu sunetele de Kronos.
Pe laptop nu sună chiar ca pe orgă. Lipsesc efectele și filtrele, iar sunetele din fabrică sunt înlocuite cu unele asemănătoare.
'''),
('canta_k', 'Cântă pe laptop cu sunetele de Kronos', '''
Control L pe un combi, pe un program sau pe un slot din set list îl cântă întreg: toate timbrele, oscilatoarele, filtrele, scala și efectele. Un sample singur îl asculți în tabul Sample-uri.
Cânți de pe orice claviatură MIDI legată la laptop, sau din litere: A până la L sunt clapele albe, rândul de sus cele negre. X urcă o octavă, Z coboară. Spațiu ține notele, ca pedala.
În lista Sunete, săgețile schimbă sunetul pe loc. N și P fac la fel din orice listă. Plus și minus schimbă volumul.
F3 spune locul sunetului. F4 spune ce claviatură e legată. F5 e scala: C comă, 1 până la 7 tonul, cu Alt diez, T terța. F6 e transpunerea. F7 și F8 sunt SW1 și SW2.
Cu Tab ajungi la lista Timbre. Acolo Spațiu oprește sau pornește timbrul, plus și minus îi schimbă volumul, iar M îl lasă doar pe el.
Programele mono sună mono, cu alunecarea dintre note dacă programul o are.
R pornește ribbon-ul pe touchpad. Mijlocul touchpad-ului e mijlocul ribbon-ului. La dreapta urcă, la stânga coboară, iar când ridici degetul revine la normal. Cu câte semitonuri, scrie în program; dacă programul nu folosește ribbon-ul, nu se aude nimic. Cât e pornit, mouse-ul nu merge în fereastra asta.
Shift R îți cere câți centimetri are ribbon-ul. Cu 0 folosește tot touchpad-ul.
B deschide ce face ribbon-ul la sunetul acesta, iar ce schimbi acolo intră în set. Restul schimbărilor din fereastra asta nu intră în set.
Setările sunt citite exact din set, dar filtrele și efectele sunt refăcute, deci poate suna puțin altfel. Sunetele din fabrică și cele EXi nu sunt în set: le ține locul unul asemănător, până le iei de pe Kronos cu Control Shift W.
Q schimbă de unde vine sunetul: din laptop sau de pe Kronos.
'''),('pa4', 'Pa4 și Pa3X: ce poți face', '''
Ai performance-uri, style-uri, sunete și pad-uri, bancă cu bancă. Le muți, le copiezi, le redenumești și le ștergi cu aceleași taste ca la Kronos.
Când muți un sunet, performance-urile, STS-urile, style-urile și pad-urile merg după el.
Enter pe un performance sau pe un style arată sunetele pe care le folosește.
Se deschid și seturile de Pa4X.
SongBook-ul nu urmează încă sunetele mutate.
'''),
('pa5', 'Pa5: Set List-uri, Matrix, Preferate și Foldere', '''
Set List-uri are piesele de pe butoanele Matrix, câte 12 pe pagină. Control N adaugă o piesă. Control R face o piesă nouă dintr-un ritm.
F3 spune pagina și butonul, F4 ritmul și tempoul. Control T deschide STS-urile piesei.
Matrix are cele trei seturi de pad-uri. Preferate are cele 11 performance-uri de pe butoane.
Foldere pune folderele cu performance-uri pe butoanele Piano, Organ, Strings și celelalte, cu Control B. Alt cu săgeți schimbă butonul.
'''),
('sts', 'STS-urile, la Pa4, Pa3X și Pa5', '''
Alegi banca sau folderul, apoi ritmul, apoi unul din cele patru STS-uri.
Enter alege performance-ul care intră în el. Control C și Control V copiază un STS în altul.
STS-ul e o copie. Dacă schimbi apoi performance-ul, STS-ul rămâne cum era.
La Pa5 te întreabă dacă schimbă și în piesele făcute din ritmul acela.
'''),
('ritm', 'Schimbă ritmul, la Pa4, Pa3X și Pa5', '''
Alegi ritmul, elementul, de exemplu Variațiunea 1, apoi pista. Enter merge mai adânc, Escape înapoi.
Pe pistă, Enter bate pas cu pas. Spațiu pune sau scoate bătaia, iar 1, 2 și 3 înseamnă încet, mediu și tare.
Control I pune un fișier MIDI pe pistă. Control U pune un WAV. F2 schimbă sunetul.
Pe element, Control C și V copiază, iar Control I ia elementul din alt ritm. Așa iei un intro sau un ending.
Pe ritm, Control D face o copie. Lucrează pe copie, ca să rămână și cel vechi.
Control L ascultă.
'''),
('pa_orga', 'Pa: cum duci setul pe orgă', '''
Salvezi cu Control S. Copiezi folderul setului pe un stick. Numele lui se termină în SET la Pa4 și Pa3X și în KST la Pa5. Nu-i schimba terminația și nu scoate nimic din el.
La Pa4 și Pa3X apeși Media, apoi fila Load, alegi stick-ul și setul și apeși Load.
La Pa5 apeși Menu, apoi Media, Load.
Atenție: încărcarea unui set întreg înlocuiește ce ai în memoria User. Salvează întâi setul de pe orgă, tot din Media, fila Save, cu Save All.
Lucrurile noi, mai ales cele de la Pa5, n-au fost încă probate pe o orgă adevărată. Păstrează mereu și setul vechi.
'''),
('fabrica', 'Sunetele din fabrică', '''
Sunetele din fabrică nu sunt în set, deci laptopul pune altele în locul lor.
Dacă legi orga la laptop, cu cablul USB și cu sunetul din ieșirea ei în intrarea laptopului, aplicația le poate înregistra. La Kronos, apeși Control Shift W și bifezi Înregistrează și sunetele din fabrică. La Pa, alegi Ia de pe orgă sunetele din fabrică, în fereastra de cântat.
Rămân doar pe laptopul tău.
'''),
('setari', 'Setările și actualizările', '''
În Setări alegi folderele unde aplicația caută seturi și unde pune seturile noi.
Tot acolo sunt canalul MIDI al Kronos-ului și memoria lui liberă.
Aplicația se actualizează singură. Caută la pornire și apoi la 30 de minute. Dacă ai ceva nesalvat, instalează abia când închizi.
'''),
('nu_merge', 'Când Kronos-ul refuză ceva', lambda: '''
Când trimiterea prin cablu nu merge, Kronos-ul dă un cod, iar aplicația îl spune în cuvinte.
%s
Dacă nu răspunde deloc: verifică pe Kronos, în Global, pagina MIDI, să fie bifat Enable Exclusive.
Dacă s-a rupt legătura în mijlocul lucrului, oprește și pornește Kronos-ul. Are iar ce era salvat.
''' % '\n'.join('Codul %d: %s.' % x for x in __import__('kronos_trimite').CODURI.items())),
]

# tabul -> secțiunea care îl explică (Shift+F1)
TABURI = {'Set list-uri': 'k_set', 'Combi-uri': 'k_set', 'Programe': 'k_set', 'Sample-uri': 'sample', 'Adu din alt set': 'adu', 'Verificare': 'verificare', 'Ascultă': 'canta', 'Global': 'k_global', 'Compară': 'k_compara', 'Favorite': 'k_favorite',
          'Performance-uri': 'pa4', 'Style-uri': 'pa4', 'Sunete': 'pa4', 'Pad-uri': 'pa4', 'STS-uri': 'sts', 'Schimbă ritmul': 'ritm',
          'Set List-uri': 'pa5', 'Matrix': 'pa5', 'Preferate': 'pa5', 'Foldere': 'pa5'}


def ajutorul_listei(s, lista, taste):
    """F1: ajutorul listei în care ești, într-o fereastră. Întâi tastele listei, apoi explicațiile locului."""
    sec = getattr(s, 'sec', None)
    cheie = getattr(s, 'sectiune_ajutor', None)
    if not cheie and sec:
        k = next((k for k, p in enumerate(sec.pagini) if p is s), None)
        cheie = TABURI.get(sec.nb.GetPageText(k)) if k is not None else None
    T = ['%s: %s.' % (spus(sc), t.rstrip('…')) for t, sc in taste if sc]
    x = next((x for x in SECTIUNI if x[0] == cheie), None)
    t = (['Tastele din lista %s:' % lista] + T + [''] if T else []) + ([x[1], x[2].strip()] if x else [])
    d = Fereastra(s, 'Ajutor, ' + lista, (640, 520))
    c = wx.TextCtrl(d, value='\n'.join(t) or 'Nu am încă ajutor pentru lista aceasta.', style=wx.TE_MULTILINE | wx.TE_READONLY)
    c.SetName('Ajutor')
    d.b.Add(c, 1, wx.EXPAND | wx.ALL, 6)
    d.butoane(('Închide', None))
    c.SetInsertionPoint(0)
    c.SetFocus()
    d.arata()


def spus(t):
    """Ctrl+Shift+W -> Control Shift W"""
    return t.replace('Ctrl', 'Control').replace('Left', 'Stânga').replace('+', ' ')


def taste_generale(cadru):
    out = []
    mb = cadru.GetMenuBar()
    for k in range(mb.GetMenuCount()):
        out.append('Meniul ' + mb.GetMenuLabelText(k))
        for it in mb.GetMenu(k).GetMenuItems():
            if not it.IsSeparator():
                t = it.GetItemLabel().replace('&', '').split('\t')
                out.append('%s: %s.' % (spus(t[1]), t[0].rstrip('…')) if len(t) > 1 else 'Fără tastă: %s.' % t[0].rstrip('…'))
        out.append('')
    return '\n'.join(out)


def taste_sectiune(sec):
    out = ['Alt cu cifra tabului îl deschide. Tastele merg când ești în lista lor. F1 într-o listă îi deschide ajutorul, Shift F10 comenzile.', '']
    for k, p in enumerate(sec.pagini):
        out.append('Tabul %s, Alt %d' % (sec.nb.GetPageText(k), (k + 1) % 10))
        for lista, L in getattr(p, 'toate_comenzile', []):
            L = [x for x in L if x[1]]
            if L:
                out.append('În listă:' if lista == 'Listă' else 'În lista %s:' % lista)
                out += ['%s: %s.' % (spus(sc), t.rstrip('…')) for t, sc in L]
        out.append('')
    if sec.fel == 'kronos':
        import timbre
        out.append('Fereastra cu timbrele unui combi')
        out += ['%s: %s.' % (spus(x[1]), x[0].rstrip('…')) for x in timbre.TASTE]
        import efecte
        for n, T in (('Fereastra Efecte, lista cu efecte', efecte.TASTE_E), ('Fereastra Efecte, lista cu timbre', efecte.TASTE_T)):
            out += ['', n] + ['%s: %s.' % (spus(x[1]), x[0].rstrip('…')) for x in T]
    return '\n'.join(out)


class Ajutor(wx.Panel):
    def __init__(s, parinte, cadru):
        super().__init__(parinte)
        s.cadru, s.cautat = cadru, ''
        s.S = [(k, n, t) for k, n, t in SECTIUNI]
        s.S.append(('taste', 'Comenzi rapide: peste tot', lambda: taste_generale(cadru)))
        for x in cadru.sectiuni:
            s.S.append(('taste_' + x.fel, 'Comenzi rapide: ' + x.nume, lambda x=x: taste_sectiune(x)))
        b = wx.BoxSizer(wx.VERTICAL)
        s.SetSizer(b)
        s.l = eticheta(s, b, 'Secțiuni, Enter citește:', lambda: wx.ListBox(s, choices=[x[1] for x in s.S]), 1)
        s.l.SetName('Secțiuni')
        s.t = eticheta(s, b, 'Textul:', lambda: wx.TextCtrl(s, style=wx.TE_MULTILINE | wx.TE_READONLY), 2)
        s.l.Bind(wx.EVT_LISTBOX, lambda e: s.pune())
        s.Bind(wx.EVT_CHAR_HOOK, s._tasta)
        s.l.SetSelection(0)

    def text(s, i):
        t = s.S[i][2]
        return (t() if callable(t) else t).strip()

    def pune(s):
        s.t.SetValue(s.text(max(0, s.l.GetSelection())))
        s.t.SetInsertionPoint(0)

    def arata(s):
        s.pune()

    def du_te(s, cheie):
        """cheie: secțiunea, sau (felul, tabul) din care ai apăsat Shift+F1."""
        if isinstance(cheie, tuple):
            cheie = TABURI.get(cheie[1])
        s.l.SetSelection(next((i for i, x in enumerate(s.S) if x[0] == cheie), 0))
        s.pune()
        s.l.SetFocus()

    def cauta(s):
        t = cere_text(s, 'Caută în ajutor:', s.cautat)
        if not t:
            return
        s.cautat = t
        R = [(i, j, r) for i in range(len(s.S)) for j, r in enumerate(s.text(i).split('\n')) if t.lower() in r.lower()]
        if not R:
            spune('Nu găsesc %s în ajutor' % t)
            return
        k = alege_din(s, 'Găsit în ajutor', ['%s: %s' % (s.S[i][1], r) for i, j, r in R])
        if k is not None:
            i, j, r = R[k]
            s.l.SetSelection(i)
            s.pune()
            s.t.SetInsertionPoint(s.t.XYToPosition(0, j))
            s.t.SetFocus()

    def _tasta(s, e):
        k, f = e.GetKeyCode(), wx.Window.FindFocus()
        if f is s.l and k in (wx.WXK_RETURN, wx.WXK_NUMPAD_ENTER):
            s.t.SetFocus()
        elif f is s.t and k == wx.WXK_ESCAPE:
            s.l.SetFocus()
        else:
            e.Skip()
