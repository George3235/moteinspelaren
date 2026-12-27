# Arkitektur

Läget efter fas 7. Filen uppdateras i varje fas.

```mermaid
flowchart LR
    cli[cli.py<br>kommandon] --> hardware[hardware.py<br>RAM och grafikminne]
    cli --> tiers[tiers.py<br>Lätt, Mellan, Stark]
    cli --> downloads[downloads.py<br>nedladdning + SHA-256]
    downloads --> manifest[(manifest.toml)]
    downloads --> paths[paths.py<br>%LOCALAPPDATA%]
    cli --> recording[recording.py<br>Recorder, Source, Track]
    cli --> transcribe[transcribe.py<br>whisper-cli per spår]
    transcribe --> filters[filters.py<br>påhitt och eko]
    transcribe --> downloads
    cli --> diarize[diarize.py<br>sherpa-onnx per spår]
    diarize --> transcribe
    diarize --> downloads
    cli --> pipeline[pipeline.py<br>hela kedjan, radera ljud]
    pipeline --> transcribe
    pipeline --> diarize
    pipeline --> summarize[summarize.py<br>underlag + kontroller]
    pipeline --> templates[templates.py<br>mallar, två dokument]
    summarize --> llm[llm.py<br>llama.cpp på 127.0.0.1]
    cli --> retention[retention.py<br>15-dagarsradering]
    cli --> app[app.py<br>fönstret, Api]
    app --> web[web/<br>index.html, app.css, app.js]
    app --> pipeline
    app --> recording
    app --> diarize
    app --> export[export.py<br>Markdown, Word]
    app --> association[association.py<br>namn, styrelse, ordlista]
    app --> editing[editing.py<br>rätta dokument, radera repliker]
    app --> gdpr[gdpr.py<br>texter, checklista]
    gdpr --> association
    app --> models[models.py<br>vald nivå, nedladdning]
    app --> updates[updates.py<br>frågar GitHub]
    models --> downloads
    app --> instance[instance.py<br>en kopia åt gången]
    transcribe --> runtime[runtime.py<br>Visual C++-filer]
    llm --> runtime
    transcribe --> children[children.py<br>avslutas med appen]
    llm --> children
    models --> association
    editing --> retention
    tray[tray.py<br>ikon, Ctrl+Alt+M, meddelanden] --> app
    tray --> retention
    cli --> export
    recording --> audio[audio.py<br>16 kHz mono, synk]
    recording --> devices[devices.py<br>Windows standardenheter]
    recording --> meetings[meetings.py<br>mötesmapp + meta.json]
    meetings --> paths
    gh[GitHub Actions<br>build-whisper.yml] -. bygger whisper.cpp CPU + Vulkan .-> manifest
    gh2[GitHub Actions<br>build-installer.yml] -. bygger installationsfilen .-> app
```

| Modul | Ansvar |
| --- | --- |
| `cli.py` | Tolkar kommandon och skriver svenska meddelanden. Ingen logik utöver det. |
| `hardware.py` | Mäter RAM (`GlobalMemoryStatusEx`) och grafikkort (Windows-registret). |
| `tiers.py` | Nivåerna och regeln som föreslår en nivå. |
| `downloads.py` | Läser `manifest.toml`, laddar ner, fortsätter avbrutna nedladdningar, kontrollerar SHA-256 och packar upp zip. |
| `models.py` | Vilken nivå som är vald (`niva` i `installningar.toml`, annars den föreslagna) och `Downloader`, som laddar ner det som saknas i en bakgrundstråd med förlopp och avbryt. Raderar modeller som den valda nivån inte använder (`delete_unused`). Kontrollerar först att disken har plats. |
| `updates.py` | Sök efter uppdatering. Läser listan över Releases på GitHub, räknar bara versioner som heter `v1.2.3` och bygger själv länken som öppnas i webbläsaren. |
| `recording.py` | Öppnar mikrofon och datorljud (WASAPI-loopback) med PyAudioWPatch, skriver WAV-spåren, hanterar paus och byte av ljudenhet. Kollar ledigt utrymme (`DiskFullError`) och gör klart inspelningar som en krasch avbröt (`recover_interrupted`). `PyAudioBackend` byts mot en påhittad i testerna. |
| `devices.py` | Frågar Windows (MMDevice via comtypes) vilka ljudenheter som är standard, så att ett byte märks mitt i en inspelning. |
| `transcribe.py` | Kör `whisper-cli.exe` på varje spår (Vulkan först, CPU som reserv), läser dess JSON, filtrerar, slår ihop i tidsordning och sparar `transkript.json`. Whispers egen JSON raderas direkt, så transkriptet bara finns på ett ställe. stdout från whisper (som innehåller texten) kastas. |
| `diarize.py` | Kör sherpa-onnx (pyannote segmentation + CAM++-röstavtryck) på varje spår och ger varje replik den talare som hörs mest under repliken. En enda röst på mikrofonen i Samtal blir "Du". Döper om talare: namnen sparas som `"namn": {"Talare 1": "Anna Ek"}` i `transkript.json`, så etiketten på varje replik ändras aldrig. |
| `pipeline.py` | Kör de steg som inte är klara (transkribering, talare, dokument), skriver dokumenten och raderar ljudet först när alla steg är klara. Fyller i datum, längd, deltagare och frånvarande. |
| `summarize.py` | Delar transkriptet i bitar på cirka 10 minuter, ber språkmodellen om punkter, beslut och att göra som JSON enligt ett schema, kontrollerar namn, datum och tider och sparar `underlag.json`. Sist en kort sammanfattning av alla punkter. |
| `app.py` | Öppnar fönstret med pywebview och ger sidan klassen `Api`, det enda sättet för JavaScript att nå Python. Inspelning och bearbetning körs i bakgrundstrådar; sidan frågar efter läget några gånger i sekunden. Fel som användaren kan rätta kommer tillbaka som `{"fel": "..."}`; andra fel loggas utan innehåll. |
| `children.py` | Lägger llama.cpp:s server och whisper i ett Windows-jobbobjekt, så att de avslutas när appen avslutas. Webbläsaren som visar uppdateringssidan ligger utanför och påverkas inte. |
| `instance.py` | Ser till att bara en kopia av appen körs. En andra start tar fram det öppna fönstret. |
| `runtime.py` | Lägger Microsofts Visual C++-filer bredvid `whisper-cli` i den installerade appen. |
| `gdpr.py` | GDPR-paketet: tre texter med föreningens namn och kontakt, och checklistan (sparas i `installningar.toml`). |
| `editing.py` | Rättningar från fönstret: sparar ett dokuments text (anteckningarnas transkript och märkningen behålls) och raderar repliker ur transkriptet och ur anteckningarnas transkript. Raderingen loggas via `retention.log_deletion`. |
| `tray.py` | Ikonen i aktivitetsfältet (Windows NotifyIcon via pythonnet), Ctrl+Alt+M (RegisterHotKey) och Windows-meddelanden. Skickar menyval och kortkommandot till sidan (`window.trayAction`), så att de gör samma sak som knapparna. Gömmer fönstret i stället för att stänga det när `Api.is_busy()`. |
| `association.py` | Föreningens namn (`installningar.toml`), styrelsen (`styrelse.txt`, "Namn, roll" per rad) och ordlistan (`ordlista.txt`). Läser och skriver alla tre; kontrollerar allt innan något skrivs. |
| `templates.py` (redigeraren) | `listed`, `source`, `save`, `copy`, `delete`, `export_to` och `import_from` för egna mallar i `mallar\`. En malls id är filnamnet; namnet som visas står i filen (`namn`). Standardmallens id är reserverat, så den kan aldrig skrivas över. Allt kontrolleras innan något skrivs. |
| `export.py` | Läser ett dokument och sparar det som Markdown (en tom rad mellan raderna, så att Notion och andra läsare inte slår ihop dem) eller Word med python-docx (rubriker, listor, tabeller, tidsstämplar i grått). PDF görs i `app.py`: sidan visar dokumentet i en dold utskriftsvy och WebView2 skriver ut den till fil med `PrintToPdfAsync`. |
| `web/` | Sidan: `index.html`, `app.css` och `app.js`, och loggan (`logo.svg`, och `.ico`-filerna som `scripts/make_icons.py` ritar). Laddas som en lokal fil, med en Content-Security-Policy som stoppar allt utifrån. Text från möten sätts in med `textContent`, aldrig som HTML. |
| `llm.py` | Startar llama.cpp:s server (`llama.exe serve-child`) på 127.0.0.1 med slumpad port och nyckel (Vulkan först, CPU som reserv), ställer frågor och stänger servern. Kraschar den på grafikkortet mitt i startas den om på processorn. |
| `templates.py` | Läser mallar (TOML) och fyller i `anteckningar.md` och `sammanfattning.md`. |
| `retention.py` | Raderar transkript, anteckningar och underlag 15 dagar efter mötet och skriver det i `loggar\radering.log`. Körs vid varje kommando, varje timme medan appen är öppen och när möteslistan läses in. |
| `filters.py` | Rena funktioner: tar bort kända påhittade rader och ekorader på mikrofonen. |
| `audio.py` | Rena funktioner: omvandling till 16 kHz mono, synk mot inspelningsklockan, nivåmätare. |
| `meetings.py` | Skapar mötesmappen och läser och skriver `meta.json` (säker skrivning via temporär fil). |
| `paths.py` | Var data ligger. `MOTEINSPELAREN_HOME` ändrar platsen i tester. |

`transcribe.py` äger också läsning och skrivning av `transkript.json` (`read_transcript`, `write_transcript`), som `diarize.py` använder.

Internet används bara av `downloads.py` (när användaren trycker på Ladda ner eller kör `models download`) och `updates.py` (när användaren trycker på Sök efter uppdatering).

## Från kod till installationsfil

`installer/build.ps1` gör allt: PyInstaller (`moteinspelaren.spec`) bygger mappen `dist/Moteinspelaren`, och Inno Setup (`moteinspelaren.iss`) gör den till `Moteinspelaren-<version>-installation.exe`. GitHub-flödet `build-installer.yml` startas för hand, kör testerna och samma skript, och lägger filen i ett utkast till en Release. Programmet installeras i `%LOCALAPPDATA%\Programs\Moteinspelaren`, skilt från datamappen.

## Datamappen

```
%LOCALAPPDATA%\Moteinspelaren\
  bin\       whisper-v1.9.6-b2-cpu, whisper-v1.9.6-b2-vulkan, llama-b13719-vulkan, llama-b13719-cpu, llama-b13719-cpu-basic, unzstd-b13719.exe
  modeller\  KB-Whisper, Silero VAD, pyannote segmentation och CAM++
  moten\
    2026-12-19_1830\  mic.wav, system.wav (raderas när alla steg lyckats), meta.json,
                      transkript.json, underlag.json, anteckningar.md (raderas efter 15 dagar),
                      sammanfattning.md (sparas), dagordning.txt (valfri, raderas efter 15 dagar)
  mallar\    egna mallar (*.toml)
  loggar\    moteinspelaren.log (bara tekniska händelser), radering.log (datum och filtyp)
  styrelse.txt, ordlista.txt   valfria, ett namn eller ord per rad
  installningar.toml           föreningens namn och kontakt, vald nivå, GDPR-checklistan, om guiden är klar
  webview\                     fönstrets cache, töms när appen stängs
```

## Om något går fel

En ljudenhet som försvinner mitt i mötet gör att inspelaren försöker öppna standardenheten igen varje sekund. Under tiden fylls spåren med tystnad. `Recorder.stop()` stänger alltid filerna, och `Track` skriver om WAV-huvudet var 10:e sekund, så en krasch kostar högst de sista 10 sekunderna. Fel som användaren kan åtgärda (ingen mikrofon) är `RecordingError` med text på svenska.

## Hur spåren hålls i synk

Ljudkällornas callback-trådar lägger bara data i en kö. Var 100:e ms flyttar `Recorder.tick()` datan till spåren. `audio.fit_to_clock` ser till att varje spår slutar högst 50 ms från inspelningsklockan: ligger spåret efter fylls det på med tystnad, ligger det före kastas det nyaste. Därför ligger de två spåren alltid inom 0,1 s från varandra, även när ljudkortens klockor driver isär eller en enhet byts.
