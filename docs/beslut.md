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
