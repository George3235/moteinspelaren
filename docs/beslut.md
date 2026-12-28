# Beslutslogg

Stora beslut finns i PLAN.md (frågorna Q1–Q54). Här loggas besluten under bygget.

| Datum | Beslut | Varför |
| --- | --- | --- |
| 2026-12-19 | Platta moduler i `src/moteinspelaren/`, delas upp först när en fil passerar ca 300 rader (Q49) | Enkelt att hitta i |
| 2026-12-19 | `argparse`, `urllib`, `tomllib`, `winreg` och `ctypes` i stället för extra paket (Q50–Q53) | Inga beroenden, mindre .exe |
| 2026-12-19 | Grafikminne läses från registret (`HardwareInformation.qwMemorySize`) och dubbletter tas bort | WMI visar max 4 GB, och gamla drivrutiner lämnar dubbla poster |
| 2026-12-19 | Nivågränser: Stark ≥ 10 GB grafikminne, Mellan ≥ 6 GB grafikminne eller ≥ 15 GB RAM, annars Lätt | En "16 GB"-dator rapporterar lite under 16 GB |
| 2026-12-19 | Tal till text per nivå: Lätt = small q5_0, Mellan = large q5_0, Stark = large (full) | Mäts och kan ändras i fas 3 |
| 2026-12-19 | Silero VAD v6.2.0 | Nyaste versionen för whisper.cpp |
| 2026-12-19 | Både CPU- och Vulkan-versionen av whisper.cpp och llama.cpp laddas ner på alla nivåer | CPU-versionen är reserv om Vulkan inte fungerar. De är små (10–30 MB) |
| 2026-12-19 | Zip-filer behålls efter uppackning | Enkelt bevis på att installationen är kontrollerad. Kan ändras om diskplats blir ett problem |
| 2026-12-19 | Vulkan SDK 1.4.357.0 i bygget, samma som llama.cpp använder | Beprövad version |
| 2026-12-19 | Bygget av whisper.cpp körs bara för hand (workflow_dispatch) | Inga oväntade releaser |
| 2026-12-19 | Granskning av fas 1: uppackning sker i en tillfällig mapp som byter namn när den är klar, och en färdig `.part` används utan ny nedladdning | En avbruten uppackning eller nedladdning ska aldrig se klar ut eller fastna |
| 2026-12-19 | whisper.cpp byggs i vårt flöde i två versioner, CPU och Vulkan, från samma commit (v1.9.6, `96ec4d98`), med `GGML_NATIVE=OFF` och `GGML_CPU_ALL_VARIANTS=ON` | Samma version i båda, och det fungerar på äldre processorer. Det första bygget var optimerat för GitHubs byggdator |
| 2026-12-19 | Programmapparna har versionen i namnet (t.ex. `bin/whisper-v1.9.6-b2-cpu`) | En ny version packas inte upp över en gammal |
| 2026-12-19 | Testljudet skapas med `scripts/testljud.ps1` (Windows-rösten Bengt) | Mätningarna ska gå att upprepa utan att ljudfiler läggs i repot |
| 2026-12-19 | Vulkan SDK-installationsprogrammet i bygget kontrolleras inte med SHA-256, och `actions/checkout` är låst till en tagg | Påverkar bara byggmaskinen. Det som når användarna är låst med SHA-256 i manifestet. Dependabot uppdaterar actions |
| 2026-12-19 | Ljud sparas som WAV i stället för FLAC (Q55) | Ljudet raderas efter bearbetningen, och soundfile för FLAC är LGPL |
| 2026-12-19 | numpy och PyAudioWPatch som beroenden (Q56) | Snabb omvandling till 16 kHz mono. numpy behövs även i fas 4 |
| 2026-12-19 | Mötesmapp `moten/ÅÅÅÅ-MM-DD_TTMM` med `meta.json` med svenska nycklar (Q57) | Läsbart för användaren |
| 2026-12-19 | Pauser räknas inte in i ljudets längd och sparas som `{"start_s", "kanslig"}` (Q58) | Dokumenten kan visa var punkter fördes utan inspelning |
| 2026-12-19 | Flaggan heter `--lage` (inte `--läge`) | Lättare att skriva i alla terminaler |
| 2026-12-19 | Synk: båda spåren hålls inom 50 ms från inspelningsklockan (`audio.fit_to_clock`), och datorn spelar tystnad så att loopback aldrig står still | Loopback ger ingen data vid tystnad, och ljudkortens klockor driver isär ungefär 0,4 s per timme |
| 2026-12-19 | Byte av ljudenhet upptäcks genom att standardenheterna kontrolleras var 3:e sekund | PortAudio meddelar inte byten. Kontrollen kostar nästan ingen processorkraft |
| 2026-12-19 | Alla tester använder en tillfällig datamapp (`tests/conftest.py`) | Ett test spelade av misstag in på riktigt i den riktiga mappen. Inspelningen raderades |
| 2026-12-19 | Synktestet (11 min 40 s) gav +105 ms i början och +84 ms i slutet. Det godtas | Spåren driver bara isär 21 ms på 11 min, och det är det inspelningen styr. Den fasta skillnaden på ca 0,1 s är ljudets väg genom det trådlösa headsetet och luften, och den spelar ingen roll när repliker på flera sekunder läggs ihop i fas 3 |
| 2026-12-19 | Standardenheterna läses från Windows ljud-API (MMDevice) via comtypes (MIT) | Test 3 visade att PortAudio bara läser enhetslistan en gång per process, så ett byte av hörlurar upptäcktes aldrig |
| 2026-12-19 | Datorljudet följer Windows standardenhet. I läget Samtal visas ett tips om att sätta samtalsappens utgång på Standard | Test 3 visade att Discord kan skicka ljud till en egen utgång som appen inte hör. Att spela in alla utgångar eller en vald app (process-loopback) är mer kod. Test 3 är inte omgjort än |
| 2026-12-19 | Synken +105 ms i början godkänns av George trots kravet 0,1 s | Spåren drev bara 21 ms. Resten är fast fördröjning i det trådlösa headsetet |
| 2026-12-19 | Status per bearbetningssteg i `meta.json` bestäms i fas 3 | Formatet beror på hur stegen ser ut. Nu finns bara `spelar in` och `inspelad` |
| 2026-12-19 | Ljudenheterna kontrolleras varje sekund i stället för var 3:e | Kravet är att högst 2 s ljud tappas vid byte. Kontrollen kostar nästan ingen processorkraft |
| 2026-12-19 | WAV-huvudet skrivs om var 10:e sekund (egen `Track` i stället för modulen `wave`) | `wave` skriver längden först vid stängning, så en krasch gav en fil som såg tom ut |
| 2026-12-19 | Misslyckas starten tas mötesmappen bort med `rmdir`, och bara om den saknar ljud | Ingen tom mapp blir kvar. `rmdir` vägrar om något annat än meta.json finns, så ljud raderas aldrig här |
| 2026-12-19 | Namn på ljudenheter skrivs inte ut vid byte | En enhet kan heta t.ex. "Annas AirPods", och appen får aldrig visa namn i loggar eller fel |
| 2026-12-19 | numpy godkänns av George trots att hjulet innehåller libgfortran (GPL med GCC Runtime Library Exception) | Undantaget tillåter användning i program med vilken licens som helst. Står i THIRD_PARTY_LICENSES |
| 2026-12-19 | `transkript.json` med svenska nycklar: `modell` och `segment` med `start_s`, `slut_s`, `spar`, `text` (Q60) | Samma stil som meta.json. Fas 4 lägger till `talare` |
| 2026-12-19 | Status per steg i meta.json: `"steg": {"transkribering": "klar"}` med `väntar`, `pågår`, `klar`, `misslyckades` (Q61) | Raderingen i fas 5 tittar på stegen |
| 2026-12-19 | Vulkan först, CPU som reserv om whisper-cli misslyckas (Q62) | Fungerar på alla grafikkort, och på datorer där Vulkan krånglar |
| 2026-12-19 | Ordlista och styrelselista som textfiler (`ordlista.txt`, `styrelse.txt`) tills SQLite kommer i fas 6 (Q63, avviker tillfälligt från PLAN.md) | Enklast nu. Filerna används av språkmodellen i fas 5 |
| 2026-12-19 | `transcribe` väljer modell efter föreslagen nivå, `--niva` byter (Q64) | Samma nivåer som `models download` |
| 2026-12-19 | Riksdagsdebatt för 60-minutersmätningen och WER (Q65), egen WER-funktion utan beroende | Öppna data utan hemligheter. WER är 15 rader kod |
| 2026-12-19 | Transkriberingen startas för hand i fas 3 (Q66) | Den automatiska kedjan kommer i fas 5 |
| 2026-12-19 | Whispers egen JSON-fil raderas direkt efter inläsning, och whispers stdout kastas | Transkripttexten ska bara finnas i `transkript.json`, aldrig i loggar |
| 2026-12-19 | Ekofilter: mikrofonrad tas bort om en datorljudsrad börjar inom ±2 s och texterna liknar varandra till minst 80 % (difflib) | Standardbiblioteket räcker. Ett simulerat eko togs bort helt |
| 2026-12-19 | Loggfil `loggar\moteinspelaren.log` startas bara av kommandon som behöver den | `models list` ska inte skapa filer |
| 2026-12-19 | Flaggan `--cpu` för `transcribe` | Behövs för att mäta processorn på en dator med grafikkort |
| 2026-12-19 | Granskning fas 3: whisper avbryts med `kill()` om transkriberingen avbryts | Utan konsol får whisper aldrig Ctrl+C och skulle annars skriva text efter städningen |
| 2026-12-19 | Ett möte med status `spelar in` transkriberas inte | WAV-huvudet är inte klart, och två processer skulle skriva över varandras meta.json |
| 2026-12-19 | Ordlisterader "ord = förklaring": bara ordet skickas till Whisper. Taket 150 räknar ord, inte rader | Planen tillåter förklaringar. Whisper tar bara ungefär 220 token |
| 2026-12-19 | Textningskrediter känns igen med hela ord (`amara`, `undertexter från`, `svensktextning`, `medietext`), "musik" tas inte längre bort, och bara rader som helt är ett ljud inom klamrar tas bort | Undvik att ta bort riktigt tal som "Tamara har ordet" |
| 2026-12-19 | Ekofiltret rör inte mikrofonrader med färre än tre ord | "Ja." på båda spåren är oftast två personer som håller med |
| 2026-12-19 | Saknas Vulkan-versionen används CPU-versionen. Loggen får bara whispers slutkod, inte dess felutskrift | Felutskriften kan innehålla sökvägar med användarens namn |
| 2026-12-19 | Mötes-id från användaren får inte innehålla `\`, `/` eller `..` (`meetings.find`) | Data får bara läsas inom `moten\` |
| 2026-12-19 | `whisper.json`- och `.tmp`-rester tas bort när ett möte transkriberas igen | Transkripttexten ska bara finnas i `transkript.json` |
| 2026-12-19 | VAD-tidsstämplar kontrollerade: med `--vad` pekar whispers tider på rätt ställe i originalljudet | Talet som spelades upp efter 3 s fick tiden 3,17 s i fas 2-testet |
| 2026-12-19 | Starttid = sluttid minus ordens tidsspann (`-ojf`) när whispers egen starttid är tidigare | whisper.cpp 1.9.6 med `--vad` ger en replik efter lång tystnad samma starttid som slutet på repliken före (upp till 60 s fel). Sluttiden är rätt. Efter rättningen: 92 % av replikerna inom 1 s, de övriga upp till 14 s fel |
| 2026-12-19 | Ekofiltret jämför sluttider i stället för starttider | Sluttiderna är pålitliga, starttiderna inte alltid |
| 2026-12-19 | Förhandsmätning med syntetisk svensk röst (Windows-rösten Bengt, 60 min) | Kunde göras utan George. Riktig mätning görs på en riksdagsdebatt |
| 2026-12-19 | whisper-cli körs i datamappen med relativa sökvägar | whisper-cli läser argument som cp1252, så sökvägar med tecken utanför teckentabellen skulle inte fungera |
| 2026-12-19 | Whisper får ingen startprompt; namn stavas rätt av språkmodellen i fas 5 med styrelselistan (Georges val A, avviker från PLAN.md som nu är uppdaterad) | Med startprompt delar KB-Whisper inte upp texten i repliker utan ger en rad per ungefär 30 s, vilket försämrar tidsstämplar, ekofiltret och talaruppdelningen i fas 4 |
| 2026-12-20 | Felprocenten på riktigt tal mättes mot riksdagens protokoll för debatten UbU30 (öppna data), inte mot en ordagrann text | George bad mig göra mätningen själv. Protokollet är redigerat, så siffran visar skillnaden mot protokollet och är en övre gräns för felen |
| 2026-12-20 | Talaruppdelning med sherpa-onnx 2.0.4 i stället för diarize (Q67, avviker från PLAN.md som nu är uppdaterad) | diarize och reserven senko kräver båda PyTorch, som CLAUDE.md förbjuder. sherpa-onnx är Apache 2.0, ca 21 MB och kör ONNX Runtime på processorn |
| 2026-12-20 | Modeller: pyannote segmentation 3.0 (MIT, 6 MB) och 3D-Speaker CAM++ VoxCeleb (Apache 2.0, 30 MB), på alla nivåer (Q68) | Små och snabba på processorn. Kopiorna hos sherpa-onnx kräver inget Hugging Face-konto |
| 2026-12-20 | Varje replik får `"talare"`, namnen sparas i `"namn": {"Talare 1": "Anna Ek"}` i `transkript.json` (Q69) | Etiketten ändras aldrig, så ett namnbyte gäller överallt och kan ångras |
| 2026-12-20 | Antal talare räknas ut automatiskt, `--antal` kan anges. I Samtal räknar mikrofonen själv, datorljudet får antal − 1 (Q70) | Mikrofonen är oftast bara användaren, och då ska "Du" fungera |
| 2026-12-20 | Gränsvärde 0,7 för när två röster räknas som olika personer | Riksdagsdebatten, 5 personer: 0,5 gav 11 talare, 0,7 gav 7 talare och 99,7 % rätt, 0,9 slog ihop personer (80 % rätt) |
| 2026-12-20 | Kommandot `rename [gammalt] [nytt] --mote ID` (Q71). Mötet anges med `--mote`, eftersom två fria argument annars blir tvetydiga | Utan nytt namn visas talarna och förslag från `styrelse.txt`. Felmeddelandet nämner inga namn |
| 2026-12-20 | En replik får den talare som hörs längst under den, och delas inte upp (Q73). Hörs ingen alls, den närmaste | Enkelt; enstaka fel rättas med namnbyte |
| 2026-12-20 | `meetings.latest()` tar vilken fil mötet ska ha; `rename` letar efter `transkript.json` | Ljudet raderas när alla steg är klara, men namnbyte ska fungera även efter det |
| 2026-12-20 | Testmöten för talare byggs av riksdagsdebatten med kända talartider (Q72) | George har ingen att testa med. Samtal: en ledamot på mikrofonspåret, övriga på datorljudet |
| 2026-12-20 | Granskning fas 4: namnen nollställs när talaruppdelningen körs igen | Nya etiketter kan peka på andra personer, och då skulle ett gammalt namn hamna på fel person |
| 2026-12-20 | `--antal` måste vara 1–20; ett fel i sherpa-onnx blir ett svenskt meddelande | Annars engelsk felutskrift eller att alla slås ihop till en talare |
| 2026-12-20 | Ett nytt namn får inte vara en befintlig etikett ("Talare 2", "Du"). Två talare får dela namn, och namnbyte via namn ändrar alla med det namnet | Samma person kan delas upp i två talare; då ska båda kunna heta samma sak |
| 2026-12-20 | `diarize` väljer senaste mötet med `transkript.json` | Ett möte som inte är transkriberat ska inte dölja ett som är det |
| 2026-12-20 | sherpa-onnx testad med modeller i en mapp som heter "Åsa test": fungerar | Granskningen befarade fel med icke-ASCII-sökvägar, som för whisper-cli. Ingen åtgärd behövs |
| 2026-12-20 | Språkmodeller att jämföra: Qwen3.5-4B och Ministral-3-3B (Lätt), Qwen3.5-9B, EuroLLM-9B-2512 och Ministral-3-8B (Mellan), Ministral-3-14B (Stark), alla Apache 2.0, Q4_K_M (Q74) | Nyare än kandidaterna i PLAN.md. Qwen3.5-27B och Qwen4-35B ryms inte i 12 GB grafikminne |
| 2026-12-20 | Testmöte: ett påhittat styrelsemöte med slang, 4 beslut, 5 att-göra och ett förslag som inte beslutas, med facit (Q75) | Riksdagsdebatten har inga beslut. Språkmodellen testas direkt på transkriptet, så att fel från Whisper inte blandas in |
| 2026-12-20 | Kommandona `summarize` och `process`; `record` kör `process` när inspelningen stoppas (Q76) | PLAN.md: bearbetningen startar vid Stopp. Ctrl+C avbryter och ljudet finns kvar |
| 2026-12-20 | `anteckningar.md`, `sammanfattning.md` och `underlag.json`; mallar som TOML med text och instruktioner per dokument (Q77) | `underlag.json` gör att en avbruten körning fortsätter med nästa bit. Den bär en nyckel (transkript, mall, modell) och används bara om nyckeln stämmer |
| 2026-12-20 | `dagordning.txt` i mötesmappen och `--narvarande`; utan närvarolista blir Frånvarande "ej angivet" (Q78) | En tyst ledamot får aldrig stå som frånvarande av misstag |
| 2026-12-20 | `installningar.toml` med `organisation` tills SQLite kommer i fas 6 (Q79) | Enklast nu |
| 2026-12-20 | 15-dagarsraderingen körs vid varje kommando; den raderar transkript, anteckningar och underlag, loggar bara datum och filtyp (Q80) | PLAN.md, Radering. `sammanfattning.md` och `meta.json` sparas |
| 2026-12-20 | Tankeläget är av (Q81) | 2–5 gånger snabbare. Schemat och kontrollerna i koden håller svaret i schack |
| 2026-12-20 | `llama-server` får en slumpad nyckel (`--api-key`), `--no-webui` och `--offline`; dess utskrifter kastas | Inget annat program på datorn ska kunna använda servern eller se prompten, som innehåller transkripttext |
| 2026-12-20 | Kontroller i koden efter språkmodellen: "vem" måste ha sagts eller stå i styrelselistan, ett datum räknas bara om dag och månad sades tillsammans (räkneord som "femtonde" = 15), annars "ej angivet". Varje tid flyttas till närmaste riktiga rad | CLAUDE.md: språkmodellen får aldrig hitta på namn, beslut eller datum. Modellerna skrev t.ex. "20:01:10" i stället för "00:01:10" |
| 2026-12-20 | Punkter med samma rubrik slås ihop, och modellen får bara ta med det som togs upp i just den biten | I första testet skrev modellen "Nästa möte: inget beslut togs" i första biten, eftersom mallen räknar upp rubrikerna |
| 2026-12-20 | En känslig paus blir en egen § där den hände, ordnad efter punkternas tid | PLAN.md: "[Punkten fördes utan inspelning]" |
| 2026-12-20 | Språkmodeller: Qwen3.5-4B för Lätt, Ministral-3-8B för Mellan och Stark | Testmötet (4 beslut, 5 att göra): båda hittade alla beslut och att-göra utan påhittade namn. Ministral-3-8B skrev bäst svenska. Ministral-3-3B räknade "inget beslut" som beslut, Qwen3.5-9B skrev engelska ord, EuroLLM-9B klarade inte JSON-schemat i llama.cpp och Ministral-3-14B gick i 9 token/s på 12 GB grafikminne och fastnade i en loop. De förlorande filerna raderades |
| 2026-12-20 | Temperatur 0, högst 4096 token per svar, en ny fråga med temperatur 0,5 om svaret blev avklippt eller inte är JSON | Samma transkript ska ge samma dokument. Utan gräns kan en modell skriva mellanslag i JSON i det oändliga |
| 2026-12-20 | Datum visas som de sades: "2024-05-01" blir "1 maj", en klocktid som inte sades tas bort | Modellerna gissade årtal och gjorde "klockan sex" till "16.00" |
| 2026-12-20 | Efter granskningen: en ny transkribering sätter Talare och Dokument till "väntar" | Annars kunde ljudet raderas medan talarsteget hörde till det gamla transkriptet |
| 2026-12-20 | Nyckeln för att fortsätta en avbruten körning omfattar styrelselista, ordlista, dagordning och hela mallen | En ändrad lista eller mall ska ge nya dokument |
| 2026-12-20 | Ett årtal som inte sades tas bort ur datum. Namn i fritext (diskussion, beslut) styrs bara av prompten | Att kontrollera alla namn i fri text kräver en språkanalys som inte finns offline i liten skala. Tidsstämplarna gör det lätt att granska |
| 2026-12-20 | Mallen fylls i på en gång (inte fält för fält), etiketten "AI-genererat utkast" läggs till om en egen mall saknar den, och sammanfattningen får inte innehålla `{transkript}` eller `{punkter}` | Modelltext som "{transkript}" ska inte fyllas i. Sammanfattningen sparas efter 15 dagar och får inte bära det som sades |
| 2026-12-20 | Raderingen tar även kvarlämnade `*.whisper.json` och hoppar över en fil som är öppen i ett annat program (nytt försök vid nästa kommando) | Annars kraschade varje kommando om en fil var låst |
| 2026-12-20 | Nyckeln till `llama-server` skickas i miljövariabeln `LLAMA_API_KEY`, inte på kommandoraden | Andra program kan läsa processlistan. Kvar finns ett mycket kort ögonblick då en annan lokal process skulle kunna ta porten innan servern startar; godtas, eftersom det kräver skadlig kod som redan körs på datorn |
| 2026-12-20 | Ett möte där inget tal hittades räknas som klart: dokumenten får texten "Inget tal hittades i inspelningen" och ljudet raderas (George valde A) | Annars blev steget aldrig klart och ljudet låg kvar för alltid |
| 2026-12-20 | Talare får namn från presentationsrundan: "det här är …", "jag heter …", "det är … här" under mötets första 2 minuter. Säger samma talare två olika namn får den inget (Q82) | Första samtalstestet: Anna nämndes men var inte med. Ett namn som personen själv sa är säkert, och `rename` rättar resten |
| 2026-12-20 | `record --antal` sparas i `meta.json` och används av talaruppdelningen (Q83) | I samtalstestet blev 3 personer 9 talare, eftersom bakgrundsljud blev egna talare |
| 2026-12-20 | Ljudet raderas fortfarande direkt när alla steg är klara (Q84) | Med Q82 och Q83 blir talaruppdelningen sällan fel, och snabb radering är bättre för GDPR |
| 2026-12-20 | Språkmodellen får regeln att aldrig gissa vem "Talare N" är, och koden tar bort "Talare 4 (Anna)" och "Anna (Talare 4)" | Modellen kopplade en okänd talare till ett namn som bara nämndes |
| 2026-12-20 | Dokumenten skrivs med enkla, vardagliga ord och korta meningar, inte formell svenska | George: modellen skrev svåra ord som "anekdoter" och "hypotetisk". Föreningen har unga medlemmar |
| 2026-12-20 | Varje punkt får en starttid från modellen (flyttad till närmaste riktiga rad, aldrig efter punktens första beslut), och punkterna sorteras efter den | Punkter utan beslut fick bitens första tid och hamnade i fel ordning |
| 2026-12-20 | Nyckeln för att återanvända svar bygger på hela instruktionen till modellen och schemat, inte på enskilda delar | Ändrade regler gav annars gamla dokument |
| 2026-12-20 | Fönstret med pywebview 6.2 och WebView2, utan webbserver (`http_server=False`, sidan som absolut filsökväg), `private_mode` och WebView2-data i `%LOCALAPPDATA%\Moteinspelaren\webview` | Följer PLAN.md; ingen port öppnas och inget sparas utanför datamappen |
| 2026-12-20 | Sidan öppnas med en `file:///`-adress, inte en vanlig sökväg | pywebview startade annars sin inbyggda webbserver på 127.0.0.1 trots `http_server=False` (upptäckt i test). Ett test vaktar detta |
| 2026-12-20 | Sidan frågar Python om läget (inspelning var 250 ms, bearbetning var 700 ms) i stället för att Python skickar till sidan | Enklare, och tråden i Python behöver aldrig vänta på fönstret |
| 2026-12-20 | Dokumenten visas med en egen liten Markdown-läsare som bara bygger element med `textContent` | Inget bibliotek behövs, och text från mötet kan aldrig bli HTML eller skript |
| 2026-12-20 | Typsnitt: Windows egna Segoe UI Variable, ingen nedladdad font | Inget att ladda ner eller licensiera. George valde detta framför Inter (OFL) 2026-12-21 |
| 2026-12-20 | Färger och mått efter Notions DESIGN.md (awesome-design-md): varmvitt, varma gråtoner, lila för huvudknappen och rött bara under inspelning. Grå text mörkades till #6b6963 för kontrast 4,5:1 | Lugnt och lätt att läsa; impeccable-kontrollen hittade inga fel |
| 2026-12-20 | Den röda punkten under inspelning blinkar inte | Tiden som räknas upp visar redan att det spelar in; lugnare |
| 2026-12-21 | typing-extensions (PSF-2.0) godkänns som beroende till pywebview | Tillåtande licens; George sa ja |
| 2026-12-21 | Exe-filen i fas 7 öppnar fönstret direkt; kommandona finns kvar för felsökning | George valde rekommendationen |
| 2026-12-21 | Resten av fas 6 i ordningen: export, mallredigerare, ordlistor, ikon i aktivitetsfältet, Ctrl+Alt+M, notiser | George valde rekommendationen |
| 2026-12-21 | Namn hittas var som helst i mötet, inte bara de första två minuterna. "Jag heter X" och "mitt namn är X" räknas överallt. "Det här är X", "det är X", "jag är X" och "X här" räknas bara först i en mening (efter en hälsning som "hej" eller "okej"), eftersom de annars kan handla om någon annan | Ska fungera när inspelningen startar mitt i mötet eller någon kommer in senare (George) |
| 2026-12-21 | Ljud från andra appar i datorljudet ("daddy cool"): ingen ändring | George valde att låta det vara |
| 2026-12-21 | Export: PDF sparas direkt av WebView2 (`PrintToPdfAsync`), via en Spara som-ruta som börjar i Dokument, och det som exporteras är dokumentet i den öppna fliken. Anteckningarna tar med transkriptet | George valde rekommendationerna. Inget extra bibliotek för PDF, samma utseende på alla datorer |
| 2026-12-21 | python-docx 1.2 (MIT) för Word, med lxml (BSD) | Står i PLAN.md |
| 2026-12-21 | Kopiera till Notion lägger Markdown i urklipp från sidan (`navigator.clipboard`) | Notion gör om Markdown till rubriker, listor och tabeller när man klistrar in |
| 2026-12-21 | Exportmenyn byggs med popover, `commandfor` och `focusgroup` enligt modern-web-guidance, med pilknappar för hand om WebView2 saknar focusgroup | Inbyggt beteende för att stänga och flytta fokus; inget bibliotek |
| 2026-12-21 | Fönstret sparas i `Api._window` (privat) | pywebview ger sidan tillgång till alla publika attribut; ett publikt fönsterobjekt gav oändlig rekursion och hade gett sidan mer än den behöver |
| 2026-12-21 | `moteinspelaren export` klarar bara Markdown och Word | PDF kräver fönstret |
| 2026-12-21 | Mallar: en egen vy med kopiera, redigera, exportera, importera och radera. Redigeraren har fyra textrutor (text och instruktioner för båda dokumenten) och en fältlista. Mall byts i mötesvyn med Skriv om med mallen. Egna mallar raderas efter en bekräftelse i raden; standardmallen kan inte raderas | George valde rekommendationerna |
| 2026-12-21 | En malls id är filnamnet, som bestäms när mallen skapas och sedan står kvar när den döps om | Möten som använder mallen hittar den fortfarande |
| 2026-12-21 | Mallfiler skrivs som TOML med flerradiga strängar, och citattecken och snedstreck skyddas | Filen går att läsa och ändra för hand när den delas |
| 2026-12-21 | Radering av egen mall frågar i själva raden (Radera mallen? Radera / Avbryt), inte i en dialogruta | Lugnare och lika tydligt |
| 2026-12-21 | En trasig mallfil visas som "Går inte att läsa" och kan raderas | Annars fastnar den i listan |
| 2026-12-21 | Ordlista, styrelselista och föreningens namn stannar som textfiler; ingen SQLite (ersätter "tills SQLite kommer" i Q63 och Q79, avviker från PLAN.md) | George valde det: enkelt, går att läsa och säkerhetskopiera. Sökning (FTS5) tas upp igen om den behövs |
| 2026-12-21 | Vyn Föreningen: namn, styrelsen som rader (namn och roll) och ordlistan som textruta | George valde rekommendationen |
| 2026-12-21 | Närvaro och dagordning fylls i i Nytt möte; närvaron kan ändras i mötesvyn och dokumenten skrivas om. Ingen är förbockad. Närvaron sparas i `meta.json` (`narvaro`) bara när någon är ibockad | George valde rekommendationerna. Ingen ibockad betyder "okänt" (Q78), så appen påstår aldrig att någon var med |
| 2026-12-21 | `dagordning.txt` och `narvaro` i `meta.json` raderas efter 15 dagar med anteckningarna och loggas som "dagordning" och "närvaro" | George valde det. Utan transkript behövs de inte, och mindre persondata sparas |
| 2026-12-21 | Ett namn i styrelsen får inte innehålla komma eller likhetstecken | De skiljer namn från roll i `styrelse.txt` |
| 2026-12-21 | Ikonen i aktivitetsfältet byggs med Windows egen NotifyIcon via pythonnet och kortkommandot med RegisterHotKey, inte pystray (avviker från PLAN.md) | pystray är LGPL-3.0, och licensregeln tillåter bara MIT, Apache 2.0 och BSD. pythonnet finns redan genom pywebview, så inget nytt beroende behövs. George valde det |
| 2026-12-21 | Ctrl+Alt+M startar en inspelning med valen i Nytt möte och pausar och fortsätter sedan. Stopp bara med knapp eller meny. Tangenten går inte att ändra än | George valde det, så att ingen avslutar mötet av misstag. Att kunna byta tangent tas upp i fas 7 om det behövs |
| 2026-12-21 | När fönstret stängs medan appen spelar in eller bearbetar göms det. Annars stängs appen. Avsluta i menyn stoppar och sparar en pågående inspelning | George valde det |
| 2026-12-21 | Windows-meddelanden när dokumenten är klara eller bearbetningen stannade, och en gång per möte 3 dagar innan anteckningarna raderas (`paminnelse` i `meta.json`). Bara datum, inga namn | PLAN.md och George. Ett meddelande kan synas på låsskärmen, så det får inte innehålla något från mötet |
| 2026-12-21 | Ikonen ritas när appen startar (lila prick, röd under inspelning) | Ingen ikonfil behövs. Den riktiga ikonen kommer med installationsprogrammet i fas 7 |
| 2026-12-21 | Menyval och Ctrl+Alt+M går via sidan (`window.trayAction`) | Valen (läge, mall, närvaro) finns i fönstret, och då gör ikonen exakt samma sak som knapparna |
| 2026-12-21 | Dokumenten rättas med knappen Redigera i en textruta med Markdown, inte direkt i den formaterade visningen | George valde det. Enkelt, och exporten får exakt samma text |
| 2026-12-21 | Anteckningarnas transkriptdel visas inte i textrutan och sätts tillbaka när man sparar. Märkningen "AI-genererat utkast" läggs alltid till | Transkriptet rättas i fliken Transkript. Märkningen krävs i CLAUDE.md |
| 2026-12-21 | Repliker raderas med en papperskorg per replik (Skift väljer flera i rad) och en bekräftelse i en `<dialog>` | George valde det. Raderingen går inte att ångra |
| 2026-12-21 | En raderad replik tas bort ur `transkript.json` och ur anteckningarnas transkript, men punkterna skrivs inte om. Loggas som "transkriptrader" | George valde det. Punkterna rättar man själv med Redigera, så egna rättningar inte försvinner |
| 2026-12-21 | Fönstret skickar replikens text med vid radering, och Python kontrollerar den | Ett fönster som visar en gammal version får aldrig radera fel replik |
| 2026-12-21 | `redigerad` i `meta.json` listar dokument som rättats för hand. Skriv om frågar då först, och fältet tas bort när dokumenten skrivs om | George valde "fråga först" |
| 2026-12-21 | GDPR-paketet i en egen vy GDPR. Varje text har Kopiera, och samtyckespåminnelsen kan också kopieras i Nytt möte | George valde det |
| 2026-12-21 | Checklistan visas som en ruta i Nytt möte tills båda punkterna är ibockade. Den spärrar inte inspelning och sparas som `gdpr_beslut` och `gdpr_informerade` i `installningar.toml` | George valde det. Guiden vid första start i fas 7 kan använda samma checklista |
| 2026-12-21 | Kontakt för frågor (`kontakt` i `installningar.toml`) fylls i under Föreningen. Är fältet tomt står "[kontaktperson]" i texten | George valde det |
| 2026-12-21 | Radera möte tar bort hela mötesmappen med `shutil.rmtree`, bara om den ligger direkt i `moten`, och inte medan mötet spelas in eller bearbetas. Loggas som "hela mötet" | PLAN.md, Radering. George valde att ta med den nu |
| 2026-12-21 | `installningar.toml` skrivs av `association.update_settings` under ett lås, och andra nycklar behålls | Varje anrop från fönstret körs i en egen tråd. Två snabba bockar skrev över varandra innan låset fanns |
| 2026-12-21 | GDPR-texterna ligger i koden (`gdpr.py`) och går inte att redigera i appen | Användaren kopierar dem och ändrar där de klistras in. Enklast |
| 2026-12-21 | Felmeddelanden om styrelsen innehåller inga namn ("Samma namn står två gånger") | CLAUDE.md: felmeddelanden får aldrig innehålla namn. Hittades i kodgranskningen |
| 2026-12-21 | Kontrolltecken tas bort ur föreningens namn, kontakt, namn och roller innan de sparas | Ett inklistrat DEL-tecken gjorde `installningar.toml` oläslig, och då försvann checklistan. Hittades i säkerhetsgranskningen |
| 2026-12-21 | `.claude/launch.json` tas ur git och läggs i `.gitignore` | Det är ett lokalt testverktyg som pekar på en temporär mapp |
| 2026-12-21 | Radera möte byter namn på mappen till `.raderas-<id>` innan den tas bort. Rester tas bort vid nästa raderingskontroll | Annars kunde en låst fil lämna transkript eller ljud kvar utan `meta.json`, och då raderades de aldrig. Hittades i säkerhetsgranskningen |
| 2026-12-21 | Dagordningen skrivs först när inspelningen har startat | En misslyckad start lämnade annars kvar dagordningen i en mapp som aldrig raderades |
| 2026-12-21 | Appen läggs i ett Windows-jobbobjekt med "kill on job close" (`children.py`, ctypes) | Om appen stängs mitt i bearbetningen avslutas annars inte `llama-server`. Inget nytt beroende |
| 2026-12-21 | Raderingskontrollen och påminnelserna körs varje timme medan appen är igång | PLAN.md vill ha en gång per dygn. En gång i timmen är enklare och kostar nästan inget |
| 2026-12-21 | Försök igen visas för varje möte som inte är färdigbearbetat och har ljud kvar, när det inte spelas in eller bearbetas just nu | En bearbetning som avbröts när appen stängdes kunde annars aldrig slutföras |
| 2026-12-21 | Installationsprogrammet installerar bara för den inloggade användaren, utan administratör | George valde det. Fungerar på fler datorer, och all data ligger ändå under användarens konto |
| 2026-12-21 | Installationsprogrammet byggs med GitHub Actions som startas för hand och blir ett utkast till en Release som George publicerar | George valde det. Alla kan se hur filen byggdes, och inget publiceras av misstag |
| 2026-12-21 | Sök efter uppdatering visar om en ny version finns och öppnar GitHub-sidan i webbläsaren. Appen laddar inte ner eller startar installationsfilen själv | George valde det. Mindre kod och mindre risk, eftersom appen inte är signerad |
| 2026-12-21 | Avinstallationen frågar om möten, listor och modeller ska raderas, med Nej som förval | George valde det. Ingen förlorar sammanfattningar av misstag |
| 2026-12-21 | PyInstaller (GPL med undantag för byggda appar) används bara vid bygget. Installationsprogrammet hämtar WebView2 från Microsoft om det saknas, efter en fråga | George godkände det med planen för fas 7. Appen förblir MIT, och Windows 11 har redan WebView2 |
| 2026-12-21 | Vald nivå (`niva`) och `guide_klar` sparas i `installningar.toml`. Kommandona använder samma nivå som fönstret | En enda plats för inställningar |
| 2026-12-21 | Fönstret kontrollerar storleken på modellerna, inte hela kontrollsumman, när det visar vad som finns | SHA-256 på flera GB tar för lång tid varje gång. Summan kontrolleras alltid vid nedladdningen |
| 2026-12-24 | Modeller från en nivå man bytt bort ligger kvar tills användaren trycker på "Radera modeller som inte används" i Inställningar. Appen frågar först och raderar bara filer som står i manifestet | George valde det. Inget försvinner av misstag, och modellerna går att ladda ner igen |
| 2026-12-24 | Appens versioner på GitHub ska heta `v1.2.3`. Andra Releases (whisper-byggena) och förhandsversioner räknas inte | Samma repo har redan Releases med whisper.cpp, så "senaste release" kan peka på fel sak |
| 2026-12-24 | Inspelningen kräver 1 GB ledigt för att starta och stoppas av appen själv när det är mindre än 0,2 GB kvar. Det inspelade sparas och bearbetas | Utan stoppet såg appen ut att spela in fast inget sparades |
| 2026-12-24 | Inspelningar som avbröts av en krasch görs klara när appen startar, så att de går att bearbeta | De fastnade annars på "spelas in just nu" för alltid |
| 2026-12-24 | Slutar språkmodellen svara på grafikkortet körs resten på processorn | Försök igen hade misslyckats på samma sätt igen |
| 2026-12-24 | Är mikrofonen helt tyst i 15 sekunder säger appen till. Inspelningen fortsätter | En avstängd mikrofon märks annars först efter mötet |
| 2026-12-24 | Loggan är Ljud-M: fem ljudstaplar som bildar ett M. Ikonen i aktivitetsfältet är samma logga, röd under inspelning | George valde den bland tre förslag |
| 2026-12-24 | Ikonfilerna ritas av `scripts/make_icons.py` med Windows egen System.Drawing och sparas i `web/` | Inget nytt beroende. Skriptet körs bara när loggan ändras |
| 2026-12-24 | Microsofts Visual C++-filer skickas med installationen, fast licensen är Microsofts egen | George valde det. whisper.cpp och llama.cpp startar inte utan dem, en ny dator kan sakna dem, och Microsofts eget paket kräver administratör |
| 2026-12-24 | Appen kopierar Visual C++-filerna till mappen för varje program den startar | Windows letar först där, så en gammal version på datorn stör inte |
| 2026-12-24 | Microsofts lilla installationsprogram för WebView2 följer med i installationsfilen. Bygget kontrollerar Microsofts digitala signatur i stället för en fast SHA-256 | Microsoft byter ut filen utan förvarning, så en fast summa skulle stoppa bygget |
| 2026-12-24 | Bara en kopia av appen kan köras åt gången | Två kopior kunde bearbeta samma möte, och installationen behöver veta om appen är öppen |
| 2026-12-24 | Bygget ligger i mappen `installer/` | Håller isär det som bygger programmet och själva koden |
| 2026-12-24 | Frågorna till `llama-server` går aldrig via Windows proxyinställning | De innehåller transkriptet. En kontorsdator kan skicka även 127.0.0.1 till en proxy |
| 2026-12-24 | Bara `llama-server` och whisper avslutas tillsammans med appen | Tidigare stängdes också en webbläsare som appen startat, kanske mitt i en uppdatering |
| 2026-12-24 | Installationen föreslår en genväg på skrivbordet, som går att bocka av | De flesta letar där först |
| 2026-12-24 | Kommandona i den installerade appen skriver ingen text i terminalen | Med en konsol skulle ett svart fönster synas vid varje start |
| 2026-12-24 | pywebviews egna fel skrivs inte i loggen | De innehåller sökvägar med användarens namn |
| 2026-12-24 | Ctrl+Alt+M går inte att ändra (avviker från PLAN.md) | George valde det. Byggs om någon får en krock med ett annat program |
| 2026-12-24 | Appen frågar WebView2 med korta mellanrum om PDF:en är klar, i högst 60 sekunder | Att vänta på `.Result` låser all Python, även fönstret som PDF:en behöver. Appen frös så i Georges första test |
| 2026-12-27 | llama.cpp byts till de signerade byggena från llama.app (b13719), hämtade från huggingface.co (avviker från PLAN.md: `llama-server.exe` blir `llama.exe`) | Smart appkontroll stoppade de osignerade filerna på en vanlig laptop. George valde bytet |
| 2026-12-27 | Servern startas med `llama.exe serve-child`, inte `serve` | `serve` startar en bakgrundstjänst som lever kvar och lyssnar på mer än appen ber om. `serve-child` är internt och kan ändras, men versionen är låst |
| 2026-12-27 | Två processorbyggen: AVX2 först, det enklaste som reserv | Det enkla tog 161 s mot 38 s för AVX2 i samma prov, men går på alla x64-processorer |
| 2026-12-27 | Programmen packas upp med `unzstd.exe` från samma källa | Python 3.12 kan inte läsa .zst, och så behövs inget nytt beroende. Filen kontrolleras mot sin SHA-256 före varje körning |
| 2026-12-27 | De gamla llama-mapparna raderas inte automatiskt | Cirka 150 MB ligger kvar. Radering beslutas för sig |
| 2026-12-27 | Tal till text: KB-Whisper (ONNX, q4) i `onnxruntime-directml` 1.24.4 ersätter whisper.cpp (avviker från PLAN.md) | whisper.cpp stoppades av Smart appkontroll. George valde bytet |
| 2026-12-27 | Bara avlyssningsdelen (encodern) körs på grafikkortet | Skrivdelen gav skräptext på DirectML. Det kostar fart: 40 s mot 12 s för stora modellen på 3 min ljud |
| 2026-12-27 | Efter varje punkt tvingas modellen skriva en tid | Stora modellen skrev annars 20 sekunder som en replik, och då går det inte att säga vem som sa vad |
| 2026-12-27 | ONNX Runtimes telemetri stängs av innan någon modell laddas | Den är på som standard i Microsofts Windows-bygge. Anropet räcker troligen inte helt: en händelse kan loggas redan när programmet laddas, och talarindelningens egen kopia stängs inte av. George godkände den risken, om README beskriver den |
| 2026-12-27 | `build-whisper.yml` och `runtime.py` tas bort | De behövdes bara för whisper.cpp. Utgåvan `whisper-v1.9.6-b2` ska vara kvar för version 0.1.0 |
| 2026-12-27 | Visual C++-filerna i installationen tas från Windows, inte från byggdatorns PATH | Granskningen visade att de annars kom med Javas äldre kopior |
| 2026-12-28 | Kvaliteten med ONNX Runtime mättes om på samma riksdagsdebatt som tidigare | Lätt 20,2 % och Mellan 18,2 % mot protokollet, bättre än whisper.cpp (25,0 och 21,2–21,5 %). Grafikkortet är långsammare, processorn snabbare |
| 2026-12-27 | `DirectML.dll` får följa med, trots Microsofts egna licensvillkor | George godkände undantaget. Utan den går tal till text bara på processorn |
