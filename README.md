# Mötesinspelaren

Spelar in föreningens styrelsemöten och skriver svenska mötesanteckningar, en sammanfattning och att-göra-listor. Allt körs på din egen dator. Inget ljud och ingen text lämnar den.

> **Status:** under utveckling, fas 7 av 7. Appen kan spela in, skriva ut vad som sades, visa vem som sa det och skriva mötesanteckningar och en sammanfattning. Ett första utkast av fönstret finns (`uv run moteinspelaren app`). Se [PLAN.md](PLAN.md).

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

Öppna fönstret:

```powershell
uv run moteinspelaren app
```

Första gången visas en guide i fyra steg: vad appen gör, val av nivå, nedladdning av modellerna och en checklista för GDPR. Allt i guiden går att ändra senare under **Inställningar** och **GDPR**. Nedladdningen går att avbryta och fortsätter då där den slutade. Byter du nivå ligger de gamla modellerna kvar tills du trycker på **Radera modeller som inte används** i Inställningar.

I Nytt möte väljer du Samtal eller Fysiskt möte och trycker på Spela in. När du stoppar skrivs texten, talarna och dokumenten fram av sig själv. Möten du redan spelat in finns till vänster.

Går något fel säger appen vad du kan göra, och ljudet raderas aldrig förrän dokumenten är klara. Tryck på **Försök igen** i mötet. Kraschar datorn mitt i en inspelning finns det inspelade kvar nästa gång du startar appen.

Dokumenten är utkast som du ska granska. Tryck på **Redigera** i fliken Sammanfattning eller Anteckningar för att rätta texten (`#` blir rubrik, `-` blir punkt). Exporten tar med dina ändringar. Märkningen "AI-genererat utkast" går inte att ta bort. Skriver du om dokumenten senare frågar appen först, eftersom dina rättningar då försvinner. I fliken Transkript kan du radera repliker, till exempel en känslig punkt som kom med i inspelningen. Tryck på papperskorgen vid en replik, och håll ned Skift för att välja flera i rad. De raderas för alltid ur transkriptet och ur anteckningarnas transkript. Står något av det i punkterna rättar du det med Redigera.

Appen har en ikon nere till höger i aktivitetsfältet. Den blir röd medan du spelar in. Högerklicka på den för att spela in, pausa, markera en känslig punkt, stoppa eller avsluta. **Ctrl+Alt+M** startar en inspelning med det som är valt i Nytt möte. Under inspelningen pausar och fortsätter samma tangenter. Stoppa gör du med knappen eller i ikonens meny, så att du inte avslutar mötet av misstag. Stänger du fönstret medan appen spelar in eller bearbetar göms det bara, och arbetet fortsätter. Windows visar ett meddelande när dokumenten är klara och 3 dagar innan anteckningarna raderas. Meddelandena innehåller bara mötets datum, aldrig namn eller text från mötet.

Under **Föreningen** skriver du föreningens namn, styrelsen (namn och roll) och en ordlista med namn, slang och förkortningar. I Nytt möte bockar du sedan för vilka som är med och kan skriva dagordningen. Glömde du närvaron går den att ändra efteråt under Transkript, och sedan trycker du på Skriv om dokumenten. Bockar du inte för någon står bara de som sa sitt namn som deltagare. Närvaron och dagordningen raderas efter 15 dagar, tillsammans med anteckningarna.

Under **Mallar** bestämmer du hur dokumenten ser ut. Kopiera standardmallen, ändra texten eller instruktionerna till språkmodellen och spara. En mall kan exporteras som fil och importeras på en annan dator. På ett möte kan du välja en annan mall och trycka på Skriv om med mallen; transkriptet används igen, så det går fort.

Med Exportera sparar du dokumentet i den öppna fliken som Word, PDF eller Markdown, eller kopierar det till Notion. Anteckningarna tar med transkriptet. **Appen raderar inte exporterade filer.** Radera dem själv när protokollet är justerat.

Allt går också att göra från kommandoraden. Spela in ett möte (tryck P för paus, K för känslig punkt, S för stopp):

```powershell
uv run moteinspelaren record              # samtal: mikrofon + datorljud
uv run moteinspelaren record --lage fysiskt   # fysiskt möte: bara mikrofon
uv run moteinspelaren record --antal 3        # om du vet hur många som är med, du själv inräknad
```

Låt alla säga sitt namn: "Hej, det här är Anna", "Jag heter Bertil" eller "Cecilia här". Då får de talarna namnet automatiskt. Det fungerar var som helst i mötet, till exempel om inspelningen startade sent eller någon kom in senare. Appen visar efteråt vilka namn den hittade, och du kan rätta dem med `rename`. `--antal` gör att bakgrundsljud inte blir egna talare.

I läget Samtal spelar appen in det som Windows standardenhet spelar upp. Ställ därför ljudutgången i samtalsappen (Discord, WhatsApp, Messenger) på **Standard**, och byt hörlurar eller högtalare via högtalarikonen i Windows. Väljer du en annan utgång inne i samtalsappen hör inte Mötesinspelaren de andra.

Inspelningen sparas i `%LOCALAPPDATA%\Moteinspelaren\moten\<datum_tid>\` som `mic.wav`, `system.wav` och `meta.json`.

Gör om det senaste mötet till text (eller ange ett mötes-id):

```powershell
uv run moteinspelaren transcribe
uv run moteinspelaren transcribe 2026-12-19_1830 --niva mellan --cpu
```

Texten sparas som `transkript.json` i mötesmappen. Whisper skriver ordagrant det som sägs och får ingen ordlista, så namn kan bli felstavade i transkriptet. Namnen rättas av språkmodellen när dokumenten skrivs, med hjälp av `styrelse.txt` och `ordlista.txt` i `%LOCALAPPDATA%\Moteinspelaren`, ett namn eller ord per rad (gärna med förklaring: `käka = äta`).

Dela sedan upp texten per talare och ge talarna namn:

```powershell
uv run moteinspelaren diarize              # eller: diarize 2026-12-19_1830 --antal 5
uv run moteinspelaren rename               # visar talarna
uv run moteinspelaren rename "Talare 2"    # visar förslag från styrelse.txt
uv run moteinspelaren rename "Talare 2" "Anna Ek"
```

Varje replik får en talare. I läget Samtal heter du själv "Du" om bara en röst hörs i mikrofonen; alla andra blir "Talare 1, 2 …". Om du vet hur många som var med kan du ange det med `--antal`, annars räknar programmet ut det. Samma person kan ibland delas upp i två talare; ge då båda samma namn. Namnen sparas i `transkript.json` och gäller i hela transkriptet.

Spara ett dokument från kommandoraden (PDF går bara i fönstret):

```powershell
uv run moteinspelaren export                                   # anteckningarna som Word i Dokument
uv run moteinspelaren export --dokument sammanfattning --format md --till C:\Protokoll
```

Skriv mötesanteckningar och sammanfattning:

```powershell
uv run moteinspelaren summarize                    # senaste mötet med transkript
uv run moteinspelaren summarize --narvarande "Anna Ek, Bertil Holm"
uv run moteinspelaren process                      # alla steg som inte är klara
```

`summarize` skriver `anteckningar.md` och `sammanfattning.md` i mötesmappen. `process` gör transkribering, talare och dokument i tur och ordning, och raderar ljudet när alla steg har lyckats. `record` kör `process` automatiskt när du trycker S. Misslyckas ett steg finns ljudet kvar, och du kan köra `process` igen.

Språkmodellen får aldrig hitta på namn eller datum. Ett namn som inte sades och inte står i `styrelse.txt`, eller ett datum som inte sades, blir "ej angivet". Varje beslut och att-göra har en tidsstämpel, så du kan kontrollera det i transkriptet. Båda dokumenten märks "AI-genererat utkast – granska innan justering".

Valfria filer (allt detta går också att ändra i fönstret):

- `dagordning.txt` i mötesmappen: en punkt per rad. Anteckningarna följer då dagordningen.
- `installningar.toml` i `%LOCALAPPDATA%\Moteinspelaren`: `organisation = "Föreningens namn"`.
- Egna mallar: `%LOCALAPPDATA%\Moteinspelaren\mallar\<namn>.toml`, välj med `--mall <namn>`. Kopiera standardmallen `src\moteinspelaren\mallar\styrelsemote.toml` som utgångspunkt.

Utan `--narvarande` blir Deltagare de som talade och fick namn, och Frånvarande "ej angivet". Transkript, anteckningar och underlag raderas 15 dagar efter mötet; sammanfattningen sparas.

`hardware` visar datorns minne och föreslår en nivå. `models download` hämtar de program och modeller som nivån behöver till `%LOCALAPPDATA%\Moteinspelaren` och kontrollerar varje fil med SHA-256.

| Nivå | Dator | Tal till text | Språkmodell | Nedladdning |
| --- | --- | --- | --- | --- |
| Lätt | 8 GB RAM, inget grafikkort | KB-Whisper small (q5_0) | Qwen3.5-4B | ca 3 GB |
| Mellan | 16 GB RAM eller 6–8 GB grafikminne | KB-Whisper large (q5_0) | Ministral-3-8B | ca 6,3 GB |
| Stark | 10 GB grafikminne eller mer | KB-Whisper large | Ministral-3-8B | ca 8,4 GB |

Bland annat Ministral-3-14B testades för Stark, men den fick inte plats i 12 GB grafikminne och blev för långsam.

Tester:

```powershell
uv run pytest
uv run ruff check .
```

## Bygga installationsfilen

Kräver [Inno Setup 6](https://jrsoftware.org/isinfo.php).

```powershell
powershell -ExecutionPolicy Bypass -File installer\build.ps1
```

Filen hamnar i `dist`. För en ny version: ändra versionen i `pyproject.toml` och `src/moteinspelaren/__init__.py`, pusha, och kör **Actions → Build installer → Run workflow** på GitHub. Granska utkastet under Releases och tryck på Publish release.

## Mätvärden

| Test | Dator | Resultat |
| --- | --- | --- |
| KB-Whisper small q5_0 + VAD, CPU | AMD Ryzen, 31 GB RAM | Rätt ord för ord. 3,5 s |
| KB-Whisper small q5_0 + VAD, Vulkan | AMD RX 7700 XT (12 GB) | Rätt ord för ord. 0,8 s |
| KB-Whisper large (full) + VAD, CPU | AMD Ryzen, 31 GB RAM | Rätt ord för ord. 17,5 s |
| KB-Whisper large (full) + VAD, Vulkan | AMD RX 7700 XT (12 GB) | Rätt ord för ord. 4,2 s |
| Nedladdning av nivån Lätt (ca 240 MB) med SHA-256-kontroll | | 14 s |
| Inspelning, läget Samtal, 11 min 40 s (podd som datorljud) | AMD Ryzen, Razer BlackShark V2 Pro (trådlöst) | 0,1 % av processorn. Båda spåren 700,4 s. Förskjutning +105 ms i början och +84 ms i slutet (inklusive ljudets väg genom det trådlösa headsetet) |
| Byte av ljudenhet mitt i en inspelning (via Windows högtalarikon) | Razer-headset, två skärmar, Realtek USB | Tre snabba byten på 7 s. Varje byte upptäcktes och inspelningen fortsatte från rätt enhet inom 1–3 s |
| Transkribering av 60 min möte, två spår, 39 min tal (syntetisk svensk röst, förhandsmätning) | RX 7700 XT (Vulkan) | Lätt (small q5_0): 1 min 25 s. Stark (large): 3 min 20 s |
| Samma, bara processorn (`--cpu`, 8 trådar) | AMD Ryzen | Lätt: 4 min 50 s. Stark: 22 min 12 s |
| Felprocent (WER) på samma timme, siffror borträknade ("femtusen" blir "5000") | | Lätt 9,5 %, Stark 9,5 %. Uppblåst av att några repliker hamnar i fel ordning. |
| Transkribering av riksdagsdebatt, 60 min riktigt tal (UbU30, 13 aug 2026), ett spår | RX 7700 XT (Vulkan) | Lätt: 1 min 40 s. Stark: 3 min 47 s. 630–716 repliker |
| Samma, bara processorn (`--cpu`, 8 trådar) | AMD Ryzen | Lätt: 6 min 31 s. Stark: 27 min 39 s |
| Skillnad mot riksdagens protokoll, hela timmen (5 min-utdrag inom parentes) | | Lätt 25,0 % (30,4 %), Stark 21,2–21,5 % (25 %). Protokollet är redigerat (utfyllnadsord borttagna, "man" blir "de"), så Whisper gör färre fel än så. Riktig felprocent kräver en ordagrann handrättad text |
| Talaruppdelning, riksdagsdebatten som fysiskt möte (60 min, ett spår, 5 talare + talmän) | AMD Ryzen, CPU | 4 min 57 s. 600 av 602 repliker hos rätt person (99,7 %). 7 talare hittades: de 5 ledamöterna och två talmän |
| Samma debatt som samtal (en ledamot på mikrofonen, övriga på datorljudet) | AMD Ryzen, CPU | 4 min 53 s. 99,7 % rätt. Ledamoten på mikrofonen blev "Du" |
| Inspelning, läget Samtal, 25 s | AMD Ryzen, Razer-headset | 0,19 % av processorn. Spåren 24,81 s och 24,80 s. Uppspelat tal hittas av whisper på rätt sekund |
| Nedladdning av nivån Stark, fortsatt efter avbrott vid 1,8 av 3,1 GB | | 39 s |
| Dokument från ett påhittat styrelsemöte på 11 min med facit (4 beslut, 5 att göra, slang), Qwen3.5-4B | RX 7700 XT (Vulkan) / CPU | 4/4 beslut, 5/5 att göra, inga påhittade namn. 33 s / 2 min 54 s |
| Samma, Ministral-3-8B | RX 7700 XT (Vulkan) / CPU | 4/4 beslut, 5/5 att göra, inga påhittade namn, ingen slang kvar på grafikkortet. 62 s / 5 min 15 s. På CPU räknades ett uppskjutet förslag som beslut |
| Hela kedjan med `process --niva stark`: samma möte uppläst av Windows-rösten (7 min, fysiskt möte) | RX 7700 XT (Vulkan) | 2 min 3 s från ljud till dokument. Alla beslut och datum rätt. Ljudet raderat efter sista steget |

whisper.cpp v1.9.6, eget bygge b2. Testljudet är en svensk mening på 18,8 s, inläst av Windows-rösten Bengt, och skapas med `powershell -File scripts\testljud.ps1`. Tiderna inkluderar att modellen laddas, vilket dominerar på så kort ljud. Mätningar på riktiga möten på en timme kommer i fas 3.

## Ansvar och personuppgifter

Appen skickar ingen data till utvecklaren eller någon annan. Föreningen som använder appen är personuppgiftsansvarig för sina inspelningar. Programvaran levereras i befintligt skick, utan garanti (se [LICENSE](LICENSE)). Mer om radering och GDPR finns i [PLAN.md](PLAN.md#gdpr-ansvar-och-säkerhet).

Under **GDPR** i appen finns tre texter att kopiera: ett förslag till styrelsebeslut, information till medlemmarna och en samtyckespåminnelse att klistra in i chatten före varje möte. Texterna får föreningens namn och kontaktperson från vyn Föreningen. De är förslag, inte juridisk rådgivning. En checklista ("styrelsen har beslutat", "medlemmarna är informerade") visas i Nytt möte tills båda punkterna är ibockade. Knappen **Radera möte** längst ner i mötesvyn tar bort allt om mötet direkt, också sammanfattningen. Raderingen loggas som "hela mötet". Filer du har exporterat raderas inte.

## Dokumentation

- [PLAN.md](PLAN.md): hela planen och alla beslut
- [PRODUCT.md](PRODUCT.md): vem appen är till för och vad den lovar (underlag för designen)
- [docs/arkitektur.md](docs/arkitektur.md): hur koden hänger ihop
- [docs/beslut.md](docs/beslut.md): beslutslogg
- [docs/ordlista.md](docs/ordlista.md): svenska begrepp och engelska kodnamn
- [CHANGELOG.md](CHANGELOG.md)
- [THIRD_PARTY_LICENSES](THIRD_PARTY_LICENSES)

English summary: [README.en.md](README.en.md)
