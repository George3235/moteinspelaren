# Mötesinspelaren

Spelar in föreningens styrelsemöten och skriver svenska mötesanteckningar, en sammanfattning och att-göra-listor. Allt körs på din egen dator. Inget ljud och ingen text lämnar den.

> **Status:** version 0.1. Appen är färdigbyggd men inte provad på många datorer eller långa riktiga möten än. Granska alltid dokumenten.

- **Gratis.** Inga konton, inga API-nycklar, ingen prenumeration. Öppen källkod (MIT).
- **Offline.** Internet används bara när du själv laddar ner modellerna och när du trycker på Sök efter uppdatering. Saknar datorn WebView2 frågar installationen om den får hämta det från Microsoft.
- **Svenska.** Talet blir text med KB-Whisper från Kungliga biblioteket, som är tränad på svenska.
- **Vanliga datorer.** Gjord för Windows 10 och 11 med 8 GB RAM, även utan grafikkort. Har datorn ett grafikkort (AMD, NVIDIA eller Intel) används det (DirectML för talet, Vulkan för dokumenten).

Skillnaden mot de flesta mötesverktyg är att den är gjord för svenska styrelsemöten: en talmodell som klarar slang, anteckningar i protokollform med egna mallar, en tidsstämpel på varje beslut och radering enligt GDPR.

Styrelsemöten innehåller namn, ekonomi och ibland hälsa eller konflikter. Därför körs allt på datorn: då finns inget företag som tar emot ljudet, och föreningen behöver inget avtal med en molntjänst.

## Installera

1. Ladda ner `Moteinspelaren-<version>-installation.exe` från [Releases](https://github.com/George3235/moteinspelaren/releases).
2. Dubbelklicka på filen. Visar Windows den blå rutan "Windows skyddade datorn", läs avsnittet nedan och välj sedan **Mer information** och **Kör ändå**.
3. Följ installationen. Du behöver inte vara administratör.
4. Starta Mötesinspelaren från Startmenyn. En guide i fyra steg hjälper dig att välja nivå, ladda ner modellerna (2,9 eller 6,0 GB) och gå igenom en checklista för GDPR.

En ny version installerar du likadant, ovanpå den gamla. Möten, listor och modeller ligger kvar. **Sök efter uppdatering** i Inställningar visar om det finns en ny version och öppnar sidan där du hämtar den.

Avinstallera under Inställningar, Appar i Windows. Då får du frågan om möten, listor och modeller också ska raderas. Svarar du Nej ligger de kvar i `%LOCALAPPDATA%\Moteinspelaren`.

### Varför Windows varnar

Windows varnar för program som saknar digital signatur. En signatur kostar pengar varje år, och appen ska vara gratis för alla, så den är osignerad. Ladda bara ner filen från projektets egen sida på GitHub. Du kan också kontrollera att den är oförändrad:

```powershell
Get-FileHash .\Moteinspelaren-0.1.0-installation.exe
```

Bokstäverna och siffrorna ska vara desamma som SHA-256 på sidan där du laddade ner filen. En dator som sköts av en skola eller ett företag kan blockera osignerade program helt. Fråga i så fall den som sköter datorn.

På vissa nya datorer är Smart appkontroll påslagen. Den stoppar osignerade program utan att det går att göra ett undantag. Programmen som gör tal till text och skriver dokumenten är därför signerade, av Microsoft och Hugging Face. Appen själv är inte signerad, så en ny version kan ändå bli stoppad.

### Vilken nivå passar min dator?

Appen föreslår en nivå. Du kan byta senare i Inställningar.

| Nivå | Dator | Tal till text | Språkmodell | Nedladdning |
| --- | --- | --- | --- | --- |
| Lätt | 8 GB RAM, inget grafikkort | KB-Whisper small (q4) | Qwen3.5-4B | 2,9 GB |
| Mellan | 16 GB RAM eller 6–8 GB grafikminne | KB-Whisper large (q4) | Ministral-3-8B | 6,0 GB |
| Stark | 10 GB grafikminne eller mer | Samma som Mellan | Ministral-3-8B | 6,0 GB |

## Använda appen

I Nytt möte väljer du Samtal eller Fysiskt möte och trycker på Spela in. När du stoppar skrivs texten, talarna och dokumenten fram av sig själv. Möten du redan spelat in finns till vänster.

Låt alla säga sitt namn: "Hej, det här är Anna", "Jag heter Bertil" eller "Cecilia här". Då får de talarna namnet automatiskt. Det fungerar var som helst i mötet, till exempel om inspelningen startade sent eller någon kom in senare. Appen visar efteråt vilka namn den hittade, och du kan rätta dem i fliken Transkript.

I läget Samtal spelar appen in det som Windows standardenhet spelar upp. Ställ därför ljudutgången i samtalsappen (Discord, WhatsApp, Messenger) på **Standard**, och byt hörlurar eller högtalare via högtalarikonen i Windows. Väljer du en annan utgång inne i samtalsappen hör inte Mötesinspelaren de andra.

Går något fel säger appen vad du kan göra, och ljudet raderas aldrig förrän dokumenten är klara. Tryck på **Försök igen** i mötet. Kraschar datorn mitt i en inspelning finns det inspelade kvar nästa gång du startar appen.

Dokumenten är utkast som du ska granska. Tryck på **Redigera** i fliken Sammanfattning eller Anteckningar för att rätta texten (`#` blir rubrik, `-` blir punkt). Exporten tar med dina ändringar. Märkningen "AI-genererat utkast" går inte att ta bort. Skriver du om dokumenten senare frågar appen först, eftersom dina rättningar då försvinner. I fliken Transkript kan du radera repliker, till exempel en känslig punkt som kom med i inspelningen. Tryck på papperskorgen vid en replik, och håll ned Skift för att välja flera i rad. De raderas för alltid ur transkriptet och ur anteckningarnas transkript. Står något av det i punkterna rättar du det med Redigera.

Appen har en ikon nere till höger i aktivitetsfältet. Den blir röd medan du spelar in. Högerklicka på den för att spela in, pausa, markera en känslig punkt, stoppa eller avsluta. **Ctrl+Alt+M** startar en inspelning med det som är valt i Nytt möte. Under inspelningen pausar och fortsätter samma tangenter. Stoppa gör du med knappen eller i ikonens meny, så att du inte avslutar mötet av misstag. Stänger du fönstret medan appen spelar in eller bearbetar göms det bara, och arbetet fortsätter. Windows visar ett meddelande när dokumenten är klara och 3 dagar innan anteckningarna raderas. Meddelandena innehåller bara mötets datum, aldrig namn eller text från mötet.

Under **Föreningen** skriver du föreningens namn, styrelsen (namn och roll) och en ordlista med namn, slang och förkortningar. I Nytt möte bockar du sedan för vilka som är med och kan skriva dagordningen. Glömde du närvaron går den att ändra efteråt under Transkript, och sedan trycker du på Skriv om dokumenten. Bockar du inte för någon står bara de som sa sitt namn som deltagare. Närvaron och dagordningen raderas efter 15 dagar, tillsammans med anteckningarna.

Under **Mallar** bestämmer du hur dokumenten ser ut. Kopiera standardmallen, ändra texten eller instruktionerna till språkmodellen och spara. En mall kan exporteras som fil och importeras på en annan dator. På ett möte kan du välja en annan mall och trycka på Skriv om med mallen; transkriptet används igen, så det går fort.

Med Exportera sparar du dokumentet i den öppna fliken som Word, PDF eller Markdown, eller kopierar det till Notion. Anteckningarna tar med transkriptet. **Appen raderar inte exporterade filer.** Radera dem själv när protokollet är justerat.

Guiden från första starten går att ändra i efterhand under **Inställningar** och **GDPR**. En avbruten nedladdning fortsätter där den slutade. Byter du nivå ligger de gamla modellerna kvar tills du trycker på **Radera modeller som inte används**.

## Så fungerar det

```mermaid
flowchart LR
    A[Mikrofon och datorljud] --> B[KB-Whisper<br>tal till text]
    B --> C[sherpa-onnx<br>vem som talar]
    C --> D[Språkmodell<br>beslut och att göra]
    D --> E[Anteckningar och<br>sammanfattning]
    E --> F[Ljudet raderas]
```

Alla steg körs som lokala program på datorn. Hur modulerna hänger ihop står i [docs/arkitektur.md](docs/arkitektur.md).

## Telemetri

Appen har ingen egen telemetri eller kraschrapportering. Tal till text och talarindelningen använder Microsofts ONNX Runtime, och den kan lämna händelser till Windows eget diagnostiksystem. Appen stänger av det den kan, men en händelse kan hinna loggas när programmet startar, och talarindelningens kopia går inte att stänga av. Windows kan skicka sådant vidare till Microsoft beroende på datorns inställningar.

Ljud, transkript och dokument ingår inte. Det handlar om tekniska uppgifter om programmet och datorn, och där kan sökvägen till programmet ingå, med ditt Windows-användarnamn. Vad som faktiskt skickas har vi inte mätt. Vill du minska det, stäng av valfria diagnostikdata i Windows under Inställningar, Sekretess och säkerhet, Diagnostik och feedback.

## Mätvärden

Talet till text görs sedan 27 december 2026 med ONNX Runtime. Raderna nedan som nämner q5_0, "large (full)" eller Vulkan för tal mättes med det tidigare programmet, whisper.cpp.

| Test (ONNX Runtime) | Dator | Resultat |
| --- | --- | --- |
| 3 min 8 s påhittat tal, fem meningar tio gånger, Lätt | RX 7700 XT (DirectML) | Alla meningar med. 11 s |
| Samma, stora modellen | RX 7700 XT (DirectML) / bara processorn | Alla meningar med. 40 s / 70 s |
| Riksdagsdebatten UbU30, en timme riktigt tal (17 anföranden), skillnad mot protokollet | RX 7700 XT (DirectML) | Lätt 20,2 %, Mellan 18,2 %. Med whisper.cpp: Lätt 25,0 %, stora modellen 21,2–21,5 % |
| Samma, tid för en timme ljud | RX 7700 XT (DirectML) | Lätt 3 min, Mellan 12 min (whisper.cpp: 2 och 4 min) |
| Samma, bara processorn | AMD Ryzen | Lätt 5 min, Mellan 23 min (whisper.cpp: 7 och 28 min) |
| En minut brus utan tal | AMD Ryzen | Ingen text |
| Byggd app: hela kedjan på 18,8 s tal | RX 7700 XT | Lätt 17 s, Stark 25 s från ljud till färdiga dokument |

Riktigt tal och långa möten är inte mätta med ONNX Runtime än. På grafikkort är det långsammare än det tidigare programmet, eftersom bara halva modellen kan köras där.

| Test | Dator | Resultat |
| --- | --- | --- |
| KB-Whisper small q5_0 + VAD, CPU | AMD Ryzen, 31 GB RAM | Rätt ord för ord. 3,5 s |
| KB-Whisper small q5_0 + VAD, Vulkan | AMD RX 7700 XT (12 GB) | Rätt ord för ord. 0,8 s |
| KB-Whisper large (full) + VAD, CPU | AMD Ryzen, 31 GB RAM | Rätt ord för ord. 17,5 s |
| KB-Whisper large (full) + VAD, Vulkan | AMD RX 7700 XT (12 GB) | Rätt ord för ord. 4,2 s |
| Nedladdning av talmodellerna i nivån Lätt (ca 240 MB) med SHA-256-kontroll | | 14 s |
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
| Installationsfilen och det installerade programmet, utan modeller | | 27 MB och 91 MB |
| Installerad app: från start till att fönstret syns | AMD Ryzen, 31 GB RAM | 0,8 s |
| Installerad app: hela kedjan på 18,8 s tal, nivån Lätt | RX 7700 XT (Vulkan) | 32 s från ljud till färdiga dokument |

Raderna om dokumenten och hela kedjan mättes med llama.cpp b13492. Med de signerade byggena (b13719) tog ett kort prov på Qwen3.5-4B 12 s på grafikkortet (tidigare 7 s) och 38 s på processorn (tidigare 35 s).

Allt är mätt på utvecklarens dator. En dator med 8 GB RAM och riktiga styrelsemöten återstår att mäta. whisper.cpp var v1.9.6, eget bygge b2. Raderna "KB-Whisper … + VAD" mäter en svensk mening på 18,8 s, inläst av Windows-rösten Bengt (`powershell -File scripts\testljud.ps1`). På så kort ljud går det mesta av tiden till att ladda modellen.

## Ansvar och personuppgifter

Appen skickar ingen data till utvecklaren. Ett undantag som gäller Windows står under [Telemetri](#telemetri). Föreningen som använder appen är personuppgiftsansvarig för sina inspelningar. Programvaran levereras i befintligt skick, utan garanti (se [LICENSE](LICENSE)). Mer om radering och GDPR finns i [PLAN.md](PLAN.md#gdpr-ansvar-och-säkerhet).

Vill du kontrollera att inget skickas kan du slå på flygplansläge när modellerna är hämtade. Allt utom Sök efter uppdatering fungerar ändå. Du kan också följa nätverkstrafiken i Resursövervakaren i Windows, fliken Nätverk. När appen pratar med språkmodellen går det till `127.0.0.1`, som är datorn själv.

Anteckningarna ligger okrypterade på disken tills de raderas. Slå därför på BitLocker (eller Enhetskryptering) i Windows. Utan det kan den som hittar eller stjäl datorn läsa filerna från disken, även utan ditt lösenord.

Under **GDPR** i appen finns tre texter att kopiera: ett förslag till styrelsebeslut, information till medlemmarna och en samtyckespåminnelse att klistra in i chatten före varje möte. Texterna får föreningens namn och kontaktperson från vyn Föreningen. De är förslag, inte juridisk rådgivning. En checklista ("styrelsen har beslutat", "medlemmarna är informerade") visas i Nytt möte tills båda punkterna är ibockade. Knappen **Radera möte** längst ner i mötesvyn tar bort allt om mötet direkt, också sammanfattningen. Raderingen loggas som "hela mötet". Filer du har exporterat raderas inte.

## För utvecklare

Kräver Windows 10 eller 11 (x64) och [uv](https://docs.astral.sh/uv/).

```powershell
uv sync
uv run moteinspelaren app                # fönstret
uv run moteinspelaren --help
uv run moteinspelaren models download
uv run pytest
uv run ruff check .
```

Allt går också att göra från kommandoraden. Spela in ett möte (tryck P för paus, K för känslig punkt, S för stopp):

```powershell
uv run moteinspelaren record              # samtal: mikrofon + datorljud
uv run moteinspelaren record --lage fysiskt   # fysiskt möte: bara mikrofon
uv run moteinspelaren record --antal 3        # om du vet hur många som är med, du själv inräknad
```

`--antal` gör att bakgrundsljud inte blir egna talare.

Inspelningen sparas i `%LOCALAPPDATA%\Moteinspelaren\moten\<datum_tid>\` som `mic.wav`, `system.wav` och `meta.json`.

Gör om det senaste mötet till text (eller ange ett mötes-id):

```powershell
uv run moteinspelaren transcribe
uv run moteinspelaren transcribe 2026-12-19_1830 --niva mellan --cpu
```

Texten sparas som `transkript.json` i mötesmappen. KB-Whisper skriver ordagrant det som sägs och får ingen ordlista, så namn kan bli felstavade i transkriptet. Namnen rättas av språkmodellen när dokumenten skrivs, med hjälp av `styrelse.txt` och `ordlista.txt` i `%LOCALAPPDATA%\Moteinspelaren`, ett namn eller ord per rad (gärna med förklaring: `käka = äta`).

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

Ministral-3-14B testades för nivån Stark, men den fick inte plats i 12 GB grafikminne och blev för långsam.

I den installerade appen finns samma kommandon (`Moteinspelaren.exe process` och så vidare), men de skriver ingen text i terminalen eftersom programmet saknar konsol. Kör från koden när du vill se utskriften.

### Bygga installationsfilen

Kräver [Inno Setup 6](https://jrsoftware.org/isinfo.php).

```powershell
powershell -ExecutionPolicy Bypass -File installer\build.ps1
```

Filen hamnar i `dist`. För en ny version: ändra versionen i `pyproject.toml` och `src/moteinspelaren/__init__.py`, pusha, och kör **Actions → Build installer → Run workflow** på GitHub. Granska utkastet under Releases och tryck på Publish release.

## Dokumentation

- [PLAN.md](PLAN.md): hela planen och alla beslut
- [PRODUCT.md](PRODUCT.md): vem appen är till för och vad den lovar (underlag för designen)
- [docs/arkitektur.md](docs/arkitektur.md): hur koden hänger ihop
- [docs/beslut.md](docs/beslut.md): beslutslogg
- [docs/demovideo.md](docs/demovideo.md): manus till demovideon
- [docs/ordlista.md](docs/ordlista.md): svenska begrepp och engelska kodnamn
- [CHANGELOG.md](CHANGELOG.md)
- [THIRD_PARTY_LICENSES](THIRD_PARTY_LICENSES)

English summary: [README.en.md](README.en.md)
