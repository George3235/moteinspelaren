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
