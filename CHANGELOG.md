# Ändringslogg

## [Opublicerad] – fas 6: Fönstret (första utkast)

- Kommandot `app` öppnar ett fönster (pywebview med WebView2, ingen webbserver).
- Vänster: alla möten med datum, längd och hur många dagar det är kvar tills anteckningarna raderas.
- Nytt möte: Samtal eller Fysiskt möte, mall, antal personer och Spela in. Under inspelningen syns tid, ljudnivå för mikrofon och datorljud, Paus, Känslig punkt och Stoppa.
- Bearbetningen startar när inspelningen stoppas och visas med en förloppsindikator. Försök igen om ett steg misslyckas.
- Talare får namn när de säger det var som helst i mötet ("Hej, det här är Anna", "Jag heter Bertil", "Cecilia här"), inte bara de första två minuterna.
- Export av sammanfattningen eller anteckningarna (med transkript) som Word, PDF eller Markdown, och Kopiera till Notion. Spara som-rutan börjar i Dokument. PDF:en sparas direkt av WebView2. Efter varje export visas att appen inte raderar filen.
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
