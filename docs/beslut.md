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
| 2026-12-19 | numpy behålls (väntar på Georges ok) trots att hjulet innehåller libgfortran (GPL med GCC Runtime Library Exception) | Undantaget tillåter användning i program med vilken licens som helst. Står i THIRD_PARTY_LICENSES |
