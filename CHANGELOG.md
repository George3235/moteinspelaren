# Ändringslogg

## [Opublicerad] – rättningar efter första testet

- Tal till text görs med KB-Whisper i Microsofts signerade ONNX Runtime i stället för whisper.cpp, så att Windows Smart appkontroll inte stoppar det. Tryck på Ladda ner i Inställningar för att hämta modellerna på nytt.
- Nivåerna Mellan och Stark använder nu samma modeller.
- Sammanfattningen använder llama.cpp:s signerade program, så att Windows Smart appkontroll inte stoppar dem. Tryck på Ladda ner i Inställningar för att hämta dem (cirka 27 MB).
- Stoppar Windows ett av appens program säger appen det, i stället för att föreslå att du stänger andra program.
- Appen fryser inte längre när ett dokument sparas som PDF, till exempel medan ett möte bearbetas.

## [Opublicerad] – fas 7: Installation och första start

- Guide vid första start: vad appen gör och vem som ansvarar, val av nivå, nedladdning, checklistan för GDPR och råd om kryptering av datorn. Den går att hoppa över och visa igen.
- Vyn Inställningar: byt nivå, ladda ner modellerna, se version och var allt sparas.
- Sök efter uppdatering i Inställningar frågar GitHub om det finns en ny version och öppnar sidan i webbläsaren. Aldrig automatiskt.
- Knappen Radera modeller som inte används i Inställningar tar bort modeller från andra nivåer, efter en fråga.
- Nedladdningen visar hur långt den har kommit, går att avbryta och fortsätter där den slutade. Appen säger till i förväg om disken är för full.
- Nytt möte visar en påminnelse så länge modellerna saknas. Det går att spela in ändå.
- Appen säger till före inspelningen om disken är för full, och stoppar och sparar om den blir full under mötet.
- En inspelning som avbröts av en krasch eller ett strömavbrott går att bearbeta nästa gång appen startar.
- Varning när mikrofonen är helt tyst.
- Kraschar grafikkortet under dokumentskrivningen fortsätter arbetet på processorn.
- Orsaken till att bearbetningen stannade står kvar i mötet, tillsammans med Försök igen.
- Tydliga meddelanden när WebView2 saknas, när appen inte kan starta och när ett möte är skadat på disken.
- Logga och ikon (Ljud-M) i fönstret, sidomenyn och aktivitetsfältet.
- README för den som ska använda appen: installation, varför Windows varnar, nivåer, mätvärden och ansvar. Manus till demovideon i `docs/demovideo.md`.
- Fönstret säger till när grafikkortet inte går att använda och processorn tar över.
- Rättat efter granskningen: webbläsaren stängs inte längre med appen, ett möte som sparats vid full disk kallas inte "för kort", texten till språkmodellen går aldrig via en proxy, en fil som släpps på fönstret öppnas inte, och "Ljudet finns kvar" står bara när det stämmer.
- Installationsprogram för Windows (PyInstaller och Inno Setup) utan administratör. Det frågar innan WebView2 hämtas från Microsoft, och avinstallationen frågar om möten och modeller ska raderas (Nej är förval).
- Microsofts Visual C++-filer följer med, så att whisper.cpp och llama.cpp startar också på en ny dator.
- Bara en kopia av appen kan köras. En andra start visar det fönster som redan är öppet.
- GitHub-flödet Build installer bygger installationsfilen och lägger den i ett utkast till en Release.
- Felmeddelandena hänvisar till Inställningar i stället för till kommandon.

## [Opublicerad] – fas 6: Fönstret (första utkast)

- Kommandot `app` öppnar ett fönster (pywebview med WebView2, ingen webbserver).
- Vänster: alla möten med datum, längd och hur många dagar det är kvar tills anteckningarna raderas.
- Nytt möte: Samtal eller Fysiskt möte, mall, antal personer och Spela in. Under inspelningen syns tid, ljudnivå för mikrofon och datorljud, Paus, Känslig punkt och Stoppa.
- Bearbetningen startar när inspelningen stoppas och visas med en förloppsindikator. Försök igen om ett steg misslyckas.
- Talare får namn när de säger det var som helst i mötet ("Hej, det här är Anna", "Jag heter Bertil", "Cecilia här"), inte bara de första två minuterna.
- Export av sammanfattningen eller anteckningarna (med transkript) som Word, PDF eller Markdown, och Kopiera till Notion. Spara som-rutan börjar i Dokument. PDF:en sparas direkt av WebView2. Efter varje export visas att appen inte raderar filen.
- Vyn Mallar: kopiera, redigera, exportera, importera och radera egna mallar. Standardmallen Styrelsemöte går att visa och kopiera men inte ändra. Redigeraren har text och instruktioner för båda dokumenten och en lista över fälten.
- Byt mall på ett bearbetat möte och skriv om dokumenten från samma transkript.
- Appen går att starta utan terminal, till exempel från en genväg med `pythonw`.
- Försök igen visas också när bearbetningen inte blev klar, till exempel för att appen stängdes.
- llama-server och whisper avslutas alltid med appen, också om den stängs mitt i bearbetningen (Windows jobbobjekt).
- Raderingskontrollen körs varje timme medan appen är igång, också när den bara ligger i aktivitetsfältet.
- Radera möte byter först namn på mappen, så att en låst fil inte lämnar kvar halva mötet. Rester tas bort vid nästa kontroll.
- Vyn GDPR med förslag till styrelsebeslut, information till medlemmarna och samtyckespåminnelse, var och en med Kopiera. Samtyckespåminnelsen går också att kopiera i Nytt möte.
- Checklista i Nytt möte tills styrelsen har beslutat och medlemmarna är informerade. Inspelning går ändå.
- Kontakt för frågor om inspelning i vyn Föreningen.
- Radera möte: tar bort hela mötet direkt och loggar det.
- Redigera Sammanfattning och Anteckningar i appen. Exporten tar med ändringarna, och märkningen "AI-genererat utkast" finns alltid kvar.
- Radera repliker ur transkriptet, en i taget eller flera med Skift. De försvinner också ur anteckningarnas transkript, och raderingen loggas utan innehåll.
- Skriv om frågar först om dokumenten har rättats för hand.
- Ikon i aktivitetsfältet med meny (spela in, paus, känslig punkt, stoppa, avsluta). Den blir röd under inspelning.
- Ctrl+Alt+M startar en inspelning och pausar eller fortsätter sedan.
- Fönstret göms i stället för att stängas medan appen spelar in eller bearbetar.
- Windows-meddelanden när dokumenten är klara eller bearbetningen stannade, och 3 dagar innan anteckningarna raderas. Bara datum, inga namn.
- Vyn Föreningen: föreningens namn, styrelsen (namn och roll) och ordlistan. Sparas som de textfiler språkmodellen redan läser.
- Närvaro och dagordning i Nytt möte. Närvaron går att ändra i mötesvyn, och sedan skrivs dokumenten om. Ingen är förbockad.
- Dagordningen och närvaron raderas efter 15 dagar, tillsammans med anteckningarna.
- Kommandot `export` sparar ett dokument som Word eller Markdown från kommandoraden.
- PRODUCT.md beskriver användarna, löftena och principerna för gränssnittet.
- Ett möte visas i flikarna Sammanfattning, Anteckningar och Transkript. Talare får namn direkt i transkriptet, med förslag från styrelselistan, och Skriv om dokumenten skriver dem på nytt med namnen.

## [Opublicerad] – fas 5: Dokument och bearbetningskedja

- Kommandot `summarize` skriver `anteckningar.md` och `sammanfattning.md` med en lokal språkmodell (llama.cpp, `llama-server` bara på 127.0.0.1 med slumpad port och nyckel).
- Transkriptet tas i bitar på cirka 10 minuter. Varje bit blir punkter, beslut och att göra som JSON enligt ett schema. Namn och datum som inte sades blir "ej angivet", och varje tidsstämpel pekar på en riktig rad.
- Standardmallen Styrelsemöte. Egna mallar i `mallar\*.toml`.
- Kommandot `process` kör alla steg som inte är klara och raderar ljudet när alla har lyckats. `record` startar det när inspelningen stoppas.
- 15-dagarsraderingen av transkript, anteckningar och underlag, med `loggar\radering.log`.
- `dagordning.txt`, `--narvarande` och `installningar.toml` (föreningens namn).
- Talare får namn när de säger "Hej, det här är …" i början av mötet. `record --antal` anger hur många som är med. Språkmodellen får inte gissa vem en okänd talare är.
- Språkmodeller: Qwen3.5-4B (Lätt) och Ministral-3-8B (Mellan och Stark), valda efter test på ett påhittat möte med facit.

## [Opublicerad] – fas 4: Talare

- Kommandot `diarize` ger varje replik en talare med sherpa-onnx (pyannote segmentation 3.0 och 3D-Speaker CAM++), helt på processorn och utan PyTorch.
- I läget Samtal blir en enda röst på mikrofonen "Du". Övriga heter "Talare 1, 2 …". `--antal` anger hur många som talade.
- Kommandot `rename` döper om en talare i hela transkriptet, med förslag från `styrelse.txt`.
- Två nya modeller i nedladdningen (36 MB) med SHA-256-kontroll.
- `meta.json` får steget `talare`.

## [Opublicerad] – fas 3: Transkribering

- Kommandot `transcribe` gör om ett mötes spår till text med whisper.cpp, KB-Whisper och Silero VAD. Vulkan på grafikkortet först, processorn som reserv (`--cpu` tvingar processorn).
- Spåren slås ihop i tidsordning till `transkript.json` med tidsstämplar.
- Kända påhittade rader ("Tack för att ni tittade", textningskrediter, "[MUSIK]") tas bort.
- Ett möte som spelas in just nu kan inte transkriberas. Ctrl+C stoppar även whisper, och rester från en krasch städas bort.
- Ekofiltret tar bort mikrofonrader (minst tre ord) som upprepar datorljudet och slutar inom ±2 s från det.
- Whisper får ingen startprompt: med prompt delade KB-Whisper inte upp texten i repliker.
- `meta.json` får status per steg (`"steg": {"transkribering": "klar"}`).
- Tekniska händelser loggas i `loggar\moteinspelaren.log`, aldrig transkripttext.
- `scripts/wer.py` mäter felprocent mot en handrättad text.
- Starttider rättas med ordens egna tider, eftersom whisper.cpp 1.9.6 med VAD ger fel starttid efter långa tystnader. Ekofiltret jämför sluttider, som alltid är rätt.

## [Opublicerad] – fas 2: Inspelning

- Kommandot `record` spelar in i läget Samtal (mikrofon + datorljud via WASAPI-loopback) eller Fysiskt möte (bara mikrofon), som 16 kHz mono WAV.
- Båda spåren följer samma klocka och hålls i synk: tystnad fyller luckor och drift mellan ljudkort rättas.
- Paus och Känslig punkt (P och K) sparas i `meta.json`. Ljud under en paus sparas aldrig.
- Byte av ljudenhet mitt i mötet upptäcks inom 1 s och inspelningen fortsätter. Går den nya enheten inte att öppna direkt försöker appen igen varje sekund.
- Ljudfilerna går att läsa även om appen eller datorn kraschar: längden i filhuvudet uppdateras var 10:e sekund.
- Fel med ljudenheten avslutar inspelningen ordentligt och visas på svenska. Saknas mikrofon eller högtalare sägs det tydligt.
- K under en paus markerar pausen som känslig punkt.
- Namn på ljudenheter skrivs inte ut, eftersom de kan innehålla en persons namn.
- `scripts/synk.py` mäter hur väl spåren ligger i synk.
- Nya beroenden: numpy (BSD), PyAudioWPatch (Apache-2.0) och comtypes (MIT).
- Test 3: byte av ljudenhet via Windows upptäcks och inspelningen fortsätter från den nya enheten.
- I läget Samtal visas ett tips om att ställa samtalsappens ljudutgång på Standard, eftersom appen bara hör Windows standardenhet.
- Rättat efter test 3: byte av ljudenhet upptäcks nu via Windows eget ljud-API (`devices.py`), eftersom PortAudio inte läser om enhetslistan medan en inspelning pågår.

## [Opublicerad] – fas 1: Grund

- Projektet uppsatt med uv, ruff och pytest.
- Kommandot `hardware` mäter RAM och grafikminne och föreslår nivån Lätt, Mellan eller Stark.
- Kommandot `models list|download` visar och laddar ner program och modeller för en nivå, kontrollerar SHA-256 och fortsätter avbrutna nedladdningar.
- GitHub Actions-flöde som bygger whisper.cpp (CPU och Vulkan) från samma officiella commit, så att det fungerar även på äldre processorer.
- Rättat: en avbruten uppackning repareras vid nästa körning, och en färdig men inte kontrollerad nedladdning fastnar inte längre (HTTP 416).
- Programmappar har versionen i namnet.
- `scripts/testljud.ps1` skapar svenskt testljud för mätningarna.
- whisper.cpp testat med KB-Whisper på både CPU och grafikkort (Vulkan). Se mätvärdena i README.
- Dependabot, MIT-licens, THIRD_PARTY_LICENSES och dokumentation.
