# Arkitektur

Läget efter fas 1. Filen uppdateras i varje fas.

```mermaid
flowchart LR
    cli[cli.py<br>kommandon] --> hardware[hardware.py<br>RAM och grafikminne]
    cli --> tiers[tiers.py<br>Lätt, Mellan, Stark]
    cli --> downloads[downloads.py<br>nedladdning + SHA-256]
    downloads --> manifest[(manifest.toml)]
    downloads --> paths[paths.py<br>%LOCALAPPDATA%]
    gh[GitHub Actions<br>build-whisper.yml] -. bygger whisper.cpp CPU + Vulkan .-> manifest
```

| Modul | Ansvar |
| --- | --- |
| `cli.py` | Tolkar kommandon och skriver svenska meddelanden. Ingen logik utöver det. |
| `hardware.py` | Mäter RAM (`GlobalMemoryStatusEx`) och grafikkort (Windows-registret). |
| `tiers.py` | Nivåerna och regeln som föreslår en nivå. |
| `downloads.py` | Läser `manifest.toml`, laddar ner, fortsätter avbrutna nedladdningar, kontrollerar SHA-256 och packar upp zip. |
| `paths.py` | Var data ligger. `MOTEINSPELAREN_HOME` ändrar platsen i tester. |

Internet används bara av `downloads.py`, och bara när användaren kör `models download`.

## Datamappen

```
%LOCALAPPDATA%\Moteinspelaren\
  bin\       whisper-v1.9.6-b2-cpu, whisper-v1.9.6-b2-vulkan, llama-b13492-cpu, llama-b13492-vulkan
  modeller\  KB-Whisper och Silero VAD
```
