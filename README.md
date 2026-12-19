# Mötesinspelaren

Spelar in föreningens styrelsemöten och skriver svenska mötesanteckningar, en sammanfattning och att-göra-listor. Allt körs på din egen dator. Inget ljud och ingen text lämnar den.

> **Status:** under utveckling, fas 1 av 7. Appen kan ännu inte spela in. Se [PLAN.md](PLAN.md).

## Varför

- **Gratis.** Inga konton, inga API-nycklar, ingen prenumeration. Öppen källkod (MIT).
- **Offline.** Internet används bara när du själv laddar ner modellerna, och när du trycker på Sök efter uppdatering.
- **Svenska.** Talet blir text med KB-Whisper från Kungliga biblioteket, som är tränad på svenska.
- **Alla datorer.** Fungerar med 8 GB RAM och utan grafikkort. Har datorn ett grafikkort (AMD, NVIDIA eller Intel) används det via Vulkan.

## Kom igång (för utvecklare)

Krav: Windows 10 eller 11 (x64) och [uv](https://docs.astral.sh/uv/).

```powershell
uv sync
uv run moteinspelaren --help
uv run moteinspelaren hardware
uv run moteinspelaren models list
uv run moteinspelaren models download
```

`hardware` visar datorns minne och föreslår en nivå. `models download` hämtar de program och modeller som nivån behöver till `%LOCALAPPDATA%\Moteinspelaren` och kontrollerar varje fil med SHA-256.

| Nivå | Dator | Tal till text | Nedladdning |
| --- | --- | --- | --- |
| Lätt | 8 GB RAM, inget grafikkort | KB-Whisper small (q5_0) | ca 0,25 GB |
| Mellan | 16 GB RAM eller 6–8 GB grafikminne | KB-Whisper large (q5_0) | ca 1,2 GB |
| Stark | 10 GB grafikminne eller mer | KB-Whisper large | ca 3,2 GB |

Språkmodellerna som skriver dokumenten kommer i fas 5 och gör nedladdningen större.

Tester:

```powershell
uv run pytest
uv run ruff check .
```

## Mätvärden

| Test | Dator | Resultat |
| --- | --- | --- |
| KB-Whisper small q5_0 + VAD, CPU | AMD Ryzen, 31 GB RAM | Rätt ord för ord. 4,3 s |
| KB-Whisper small q5_0 + VAD, Vulkan | AMD RX 7700 XT (12 GB) | Rätt ord för ord. 3,1 s |
| KB-Whisper large (full) + VAD, CPU | AMD Ryzen, 31 GB RAM | Rätt ord för ord. 22,7 s |
| KB-Whisper large (full) + VAD, Vulkan | AMD RX 7700 XT (12 GB) | Rätt ord för ord. 7,2 s |
| Nedladdning av nivån Lätt (ca 240 MB) med SHA-256-kontroll | | 14 s |
| Nedladdning av nivån Stark, fortsatt efter avbrott vid 1,8 av 3,1 GB | | 39 s |

Testljudet är en svensk mening på 18,8 s, inläst av Windows-rösten Bengt. Det skapas med `powershell -File scripts\testljud.ps1` (skriptet ger en något längre fil, 20,5 s, och mätningarna görs om med den efter nästa bygge). Tiderna inkluderar att modellen laddas, vilket dominerar på så kort ljud. Mätningar på riktiga möten på en timme kommer i fas 3.

## Ansvar och personuppgifter

Appen skickar ingen data till utvecklaren eller någon annan. Föreningen som använder appen är personuppgiftsansvarig för sina inspelningar. Programvaran levereras i befintligt skick, utan garanti (se [LICENSE](LICENSE)). Mer om radering och GDPR finns i [PLAN.md](PLAN.md#gdpr-ansvar-och-säkerhet).

## Dokumentation

- [PLAN.md](PLAN.md): hela planen och alla beslut
- [docs/arkitektur.md](docs/arkitektur.md): hur koden hänger ihop
- [docs/beslut.md](docs/beslut.md): beslutslogg
- [docs/ordlista.md](docs/ordlista.md): svenska begrepp och engelska kodnamn
- [CHANGELOG.md](CHANGELOG.md)
- [THIRD_PARTY_LICENSES](THIRD_PARTY_LICENSES)

English summary: [README.en.md](README.en.md)
