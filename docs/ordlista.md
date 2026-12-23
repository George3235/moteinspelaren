# Ordlista

Svenska begrepp i appen och planen, och vad de heter i koden.

| Svenska | I koden | Betydelse |
| --- | --- | --- |
| Nivå (Lätt, Mellan, Stark) | `Tier` (`LATT`, `MELLAN`, `STARK`) | Hur stora modeller datorn klarar |
| Grafikminne | `vram_bytes` | Minnet på grafikkortet |
| Manifest | `manifest.toml`, `ManifestFile` | Listan över filer appen får ladda ner |
| Kontrollsumma | `sha256` | Fingeravtryck som visar att filen inte ändrats |
| Datamapp | `paths.data_dir()` | `%LOCALAPPDATA%\Moteinspelaren` |
| Modeller | `paths.models_dir()` | Mappen `modeller` |
| Program | `paths.bin_dir()` | Mappen `bin` (whisper.cpp, llama.cpp) |
| Möte, mötesmapp | `meetings.new_meeting()` | En mapp per möte under `moten\` |
| Läge (samtal, fysiskt) | `mode` | Samtal = mikrofon + datorljud, fysiskt = bara mikrofon |
| Spår | `Track` (`mic`, `system`) | `mic.wav` och `system.wav` |
| Standardenhet | `devices.default_device_ids()` | Den mikrofon och de högtalare som är valda i Windows |
| Ljudkälla | `Source` | En öppen ljudström från en enhet |
| Datorljud | `system`, WASAPI-loopback | Det som datorn spelar upp, t.ex. de andra i samtalet |
| Inspelare | `Recorder` | Startar, pausar och stoppar en inspelning |
| Paus, känslig punkt | `pause(sensitive=…)`, `pauser` i meta.json | Tid som inte spelas in |
| Inspelningsklocka | `Recorder.elapsed_s` | Inspelad tid utan pauser. Spåren följer den |
| Transkript | `transkript.json`, `transcribe_meeting()` | Ordagrann text med tidsstämplar |
| Replik | `Segment` (`start_s`, `slut_s`, `spar`, `text`) | En rad i transkriptet |
| Steg, status per steg | `steg` i meta.json | `väntar`, `pågår`, `klar`, `misslyckades` |
| Påhittad rad | `drop_hallucinations()` | Text som Whisper hittat på |
| Eko, ekofilter | `drop_echo()` | Mikrofonen hör högtalarna, så samma rad kommer två gånger |
| Ordlista, styrelselista | `ordlista.txt`, `styrelse.txt` | Används av språkmodellen i fas 5, inte av Whisper |
| Felprocent | WER, `scripts/wer.py` | Andel fel ord jämfört med en handrättad text |
| Talare, talaruppdelning | `talare` i transkript.json, `diarize_meeting()` | Vem som säger vad. "Talare 1, 2 …" eller "Du" |
| Du | `YOU` | Den enda rösten på mikrofonen i läget Samtal |
| Namnbyte | `rename()`, `namn` i transkript.json | Ge "Talare 2" ett riktigt namn |
| Talartur | `Turn` | En tid då en röst hörs på ett spår |
| Röstavtryck | embedding (CAM++) | Siffror som beskriver en röst, används för att gruppera talare |
| Mötesanteckningar | `anteckningar.md`, `templates.NOTES` | Fullständiga anteckningar med transkript, raderas efter 15 dagar |
| Sammanfattning | `sammanfattning.md`, `templates.SUMMARY` | En sida till hela styrelsen, sparas |
| Underlag | `underlag.json`, `summarize_meeting()` | Språkmodellens punkter, beslut och att göra, före mallen |
| Bit | `pieces()` | Cirka 10 minuter av transkriptet, som språkmodellen tar i taget |
| Punkt (§) | `punkter`, `rubrik` | Ett ämne på mötet |
| Beslut | `beslut` | Det mötet tydligt bestämde, med tidsstämpel |
| Att göra | `att_gora` (`vem`, `vad`, `senast`) | En uppgift med ansvarig och datum |
| Mall | `Template`, `mallar/*.toml` | Text och instruktioner för de två dokumenten |
| Språkmodell | `LlmServer`, `llama-server` | Skriver dokumenten |
| Bearbetningskedja | `pipeline.process()` | Transkribering, talare och dokument i tur och ordning |
| 15-dagarsradering | `retention.purge_expired()` | Raderar transkript, anteckningar och underlag |
| Ej angivet | `UNKNOWN` | Står där namn eller datum inte sades |
| Presentation | `names_from_intros()` | När någon säger sitt namn, var som helst i mötet |
| Antal personer | `antal` i `meta.json`, `--antal` | Hur många som är med, används vid talaruppdelningen |
| Fönstret | `app.py`, `Api`, `web/` | Det grafiska gränssnittet |
| Känslig punkt | `Api.sensitive()` | Pausar inspelningen; punkten fördes utan inspelning |
| Skriv om dokumenten | `Api.process()` | Kör dokumentsteget igen, till exempel efter namnbyte |
| Export | `export.py`, `Api.export()` | Spara ett dokument som Word, PDF eller Markdown |
| Kopiera till Notion | `Api.document()`, `navigator.clipboard` | Dokumentet som Markdown i urklipp |
| Egen mall | `templates.save()`, `mallar\<id>.toml` | En mall användaren har kopierat, importerat eller skrivit |
| Skriv om med mallen | `Api.rewrite()` | Dokumenten skrivs igen med en annan mall från samma transkript |
| Föreningen | `association.py` | Föreningens namn, styrelsen och ordlistan |
| Styrelselista | `styrelse.txt`, `association.board()` | Namn och roll för varje styrelseledamot |
| Närvaro | `narvaro` i `meta.json`, `Api.set_attendance()` | Vilka som var med på mötet |
| Dagordning | `dagordning.txt` | Punkterna som skrevs före mötet |
| Ikonen i aktivitetsfältet | `tray.py`, `Tray` | Ikonen nere till höger med menyn |
| Kortkommando | `HOTKEY_TEXT`, `Tray._hotkey_loop()` | Ctrl+Alt+M |
| Windows-meddelande | `Tray.notify()` | Meddelandet i hörnet av skärmen |
| Påminnelse om radering | `retention.reminders_due()`, `paminnelse` i `meta.json` | Meddelandet 3 dagar innan anteckningarna raderas |
| Redigera (dokument) | `editing.save_document()`, `Api.save_document()` | Rätta texten i Sammanfattning eller Anteckningar |
| Radera repliker | `editing.delete_lines()`, `Api.delete_lines()` | Ta bort delar av transkriptet i efterhand |
| Rättad för hand | `redigerad` i `meta.json` | Dokument som ändrats i appen |
| GDPR-paketet | `gdpr.py` | Förslag till beslut, informationstext och samtyckespåminnelse |
| Checklista | `gdpr.checklist()`, `gdpr_beslut`, `gdpr_informerade` | Styrelsen har beslutat, medlemmarna är informerade |
| Kontakt | `kontakt` i `installningar.toml` | Vem man frågar om inspelningen |
| Radera möte | `retention.delete_meeting()`, `Api.delete_meeting()` | Ta bort allt om ett möte direkt |
| Guiden | `guide_klar` i `installningar.toml`, `Api.finish_guide()` | De fyra stegen vid första start |
| Vald nivå | `niva`, `models.active_tier()` | Nivån användaren valt, annars den föreslagna |
| Modeller som inte används | `models.unused_files()`, `Api.delete_unused_models()` | Filer på disken från andra nivåer än den valda |
| Nedladdning | `models.Downloader` | Hämtar den valda nivåns modeller i bakgrunden |
| Sök efter uppdatering | `updates.newer_version()`, `Api.check_update()` | Frågar GitHub om en nyare version finns |
| Jobbobjekt | `children.end_with_this_process()` | Gör att barnprogrammen avslutas med appen |
