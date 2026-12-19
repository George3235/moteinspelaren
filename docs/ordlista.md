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
