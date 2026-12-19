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
| Möte | `meeting` | Kommer i fas 2 |
| Spår | `track` | Kommer i fas 2: mikrofon eller datorljud |
