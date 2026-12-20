# Mötesinspelaren – projektplan

Version 2 · 19 dec. 2026 · @George
Ersätter versionen från 13 dec. 2026. Alla beslut nedan är genomgångna och godkända (frågorna Q1–Q48).

## Mål och krav

Mötesinspelaren är en gratis Windows-app som spelar in föreningens styrelsemöten, både samtal (WhatsApp, Messenger, Discord, Teams med flera) och fysiska möten, och gör svenska mötesanteckningar, en sammanfattning och att-göra-listor, helt offline. Den ska kännas som Notions AI-mötesanteckningar: tryck på spela in, prata som vanligt och få färdiga dokument när mötet är slut.

Viktigast av allt: **appen kostar ingenting, för någon, någonsin.**

- **Gratis**: 0 kr. Inga betaltjänster, inga API-nycklar, inget konto, ingen server. Öppen källkod under MIT-licens.
- **Alla datorer**: Windows 10 och 11 (x64). Minst 8 GB RAM. Grafikkort behövs inte. Om det finns ett används det via Vulkan (AMD, NVIDIA och Intel).
- **Svenska först**: transkribering och dokument är anpassade för svenska. Appen förstår slang. Transkriptet återger exakt vad som sades, och dokumenten skrivs på vanlig svenska.
- **Offline**: inget ljud och ingen text lämnar datorn. Internet används bara i två fall, och bara när användaren själv trycker: när modellerna laddas ner första gången och vid **Sök efter uppdatering**, som frågar GitHub.
- **Integritet**: ljudet raderas direkt när dokumenten är klara. Mötesanteckningar och transkript raderas efter 15 dagar. Bara sammanfattningen sparas.
- **Två exporter per möte**: fullständiga mötesanteckningar med transkript, och en kort sammanfattning att dela med styrelsen.
- **Att-göra per person**: vem som ska göra vad och till när.
- **Användare**: utvecklaren först, men appen ska gå att installera för sekreteraren och andra föreningar utan hjälp.
- **Portfolio**: öppen källkod på GitHub med README, demovideo och uppmätta siffror.

Utanför första versionen: Mac, Linux, officiellt stöd för Windows på ARM (får fungera, men det är oprövat) och möten som helt hålls på ett annat språk än svenska.

## Hur appen fungerar

1. **Före mötet**: välj läge (Samtal eller Fysiskt möte) och mall, bocka för närvarande i styrelselistan, skriv dagordningen i fältet "Anteckningar före mötet" och klistra in samtyckespåminnelsen i chatten.
2. **Under mötet**: appen spelar bara in, så datorn belastas knappt. Paus, återuppta och **Känslig punkt** finns som knappar, i aktivitetsfältet och via kortkommandot Ctrl+Alt+M.
3. **Vid Stopp**: bearbetningen körs i bakgrunden, ett steg i taget: transkribering, talare, dokument. Varje steg sparas när det är klart, så bearbetningen fortsätter där den slutade om datorn stängs av. Ett Windows-meddelande visas när dokumenten är klara.
4. **När alla steg lyckats**: ljudet raderas direkt.
5. **Efter mötet**: läs igenom, rätta, döp om talare och exportera som Markdown, DOCX eller PDF, eller med **Kopiera till Notion**.
6. **Efter 15 dagar**: mötesanteckningar och transkript raderas. Sammanfattningen finns kvar i arkivet.

### Två lägen

| Läge | Spår | Talare |
| --- | --- | --- |
| **Samtal** | Mikrofon + datorljud (WASAPI-loopback), två separata spår | Talaruppdelning på båda spåren. En enda röst på mikrofonspåret får namnet "Du". Flera röster blir "Talare 1, 2 …". |
| **Fysiskt möte** | Bara mikrofon | Talaruppdelning på mikrofonspåret. Alla blir "Talare 1, 2 …" tills de döps om. |

Samtalsläget fungerar med alla samtalsappar, eftersom det spelar in datorns ljud. Ingen bot går med i samtalet.

## Prestandanivåer

Appen mäter RAM och grafikminne vid första start och föreslår en nivå. Användaren kan byta nivå i inställningarna. Bara den valda nivåns modeller laddas ner.

| Nivå | Dator | Tal till text | Språkmodell | Nedladdning |
| --- | --- | --- | --- | --- |
| **Lätt** | 8 GB RAM, inget grafikkort | KB-Whisper small (q5_0, 175 MB) | Qwen3.5-4B, Q4_K_M (2,7 GB) | ca 3 GB |
| **Mellan** | 16 GB RAM eller 6–8 GB grafikminne | KB-Whisper large q5_0 (1,08 GB) | Ministral-3-8B, Q4_K_M (5,2 GB) | ca 6,3 GB |
| **Stark** | 10 GB grafikminne eller mer | KB-Whisper large full (3,1 GB) | Ministral-3-8B, Q4_K_M (5,2 GB) | ca 8,4 GB |

- På nivån Lätt kan ett möte på 2 timmar ta flera timmar att bearbeta. Det är okej: bearbetningen går i bakgrunden och ska bli klar.
- Små språkmodeller skriver sämre svenska och missar oftare beslut. Modellerna valdes efter test i fas 5 (se docs/beslut.md). En 14B-modell fick inte plats i 12 GB grafikminne tillsammans med mötestexten, så Stark använder samma språkmodell som Mellan.
- AI-stegen körs aldrig samtidigt. Först transkribering, sedan frigörs minnet, sedan talaruppdelning och sist språkmodellen.

## Teknikval

Appen skrivs i Python, men de tunga AI-delarna är färdiga program som appen anropar. Då blir appen liten och fungerar på alla grafikkort via Vulkan, med processorn som reserv.

| Del | Verktyg | Varför |
| --- | --- | --- |
| Språk och paket | Python 3.12 + uv | Alla paket nedan stöder 3.12. uv sköter miljön och beroendena snabbt. |
| Ljudfångst | PyAudioWPatch | Spelar in datorns ljud via WASAPI-loopback och mikrofonen som två separata spår. |
| Tal till text | whisper.cpp, Vulkan- och CPU-version | Vulkan fungerar på AMD, NVIDIA och Intel. Inget PyTorch behövs. Det finns ingen officiell färdig Vulkan-version för Windows, så **vi bygger den själva från officiell källkod i GitHub Actions**. |
| Svensk modell | KB-Whisper (KBLab), ggml-format | Finns färdig för whisper.cpp i alla storlekar. small q5_0: 175 MB, large q5_0: 1,08 GB, large full: 3,1 GB. Apache 2.0. |
| Tystnadsfilter | Silero VAD (inbyggt i whisper.cpp, `--vad`) | Hoppar över tystnad: snabbare och mindre risk att Whisper hittar på text. |
| Talare | sherpa-onnx (Apache 2.0, CPU, inget konto) med pyannote segmentation 3.0 (MIT) och 3D-Speaker CAM++ (Apache 2.0) | Körs på varje spår för sig. Ersätter diarize och senko, som båda kräver PyTorch (beslut 2026-12-20, Q67). Modellerna hämtas från kopior som inte kräver Hugging Face-konto. |
| Språkmodell | llama.cpp (`llama-server`), officiell Vulkan- och CPU-version | Följer med appen, så användaren behöver inte installera Ollama. Lyssnar **bara på 127.0.0.1** på en slumpad port. Svar i JSON styrs med JSON-schema/grammatik. |
| Språkmodellfiler | GGUF, bara med tillåtande licens (Apache 2.0/MIT) | Valda i fas 5: Qwen3.5-4B (Lätt) och Ministral-3-8B (Mellan, Stark), båda Apache 2.0. Kontrollera licensen för varje fil innan den används. Gemma och Llama används inte, eftersom deras licenser har egna villkor. |
| Gränssnitt | pywebview + HTML/CSS/JS | Notion-lik design utan Electron. Använder WebView2, som installationsprogrammet installerar om det saknas (Windows 10). |
| Snabbstart | pystray + globalt kortkommando Ctrl+Alt+M (går att ändra) | Starta och stoppa inspelningen från aktivitetsfältet. Win+Alt+R är upptaget av Xbox Game Bar. |
| Lagring | SQLite med FTS5 + en mapp per möte i `%LOCALAPPDATA%\Moteinspelaren` | Andra Windows-konton kommer inte åt mappen. Lätt att söka i. |
| Export | Markdown, DOCX (python-docx), PDF via WebView2:s utskrift | Ingen AGPL-programvara (till exempel inte PyMuPDF). Markdown kan klistras rakt in i Notion. |
| Paketering | PyInstaller + Inno Setup | Ett vanligt installationsprogram med genväg i startmenyn och avinstallation. Båda är gratis. |
| Säkerhet i leveranskedjan | Låsta versioner + SHA-256-kontrollsummor + Dependabot | Varje nedladdad fil (modeller, whisper.cpp, llama.cpp) kontrolleras mot en kontrollsumma i koden. |

### Lagringsstruktur

```
%LOCALAPPDATA%\Moteinspelaren\
  moteinspelaren.db        SQLite: möten, sökindex (FTS5), inställningar, raderingslogg
  moten\<mötes-id>\
    meta.json              datum, läge, mall, närvaro, status per steg, raderingsdatum
    mic.wav, system.wav    ljud (16 kHz mono WAV), raderas när alla steg lyckats
    transkript.json        raderas efter 15 dagar
    anteckningar.md        raderas efter 15 dagar
    sammanfattning.md      sparas
  mallar\                  egna mallar (standardmallen ligger i appen och kan inte ändras)
  modeller\                nedladdade modeller för vald nivå
  bin\                     whisper.cpp och llama.cpp
  loggar\                  bara tekniska händelser, aldrig innehåll
```

## Svenska, slang och ordlista

- **Transkriptet** återger ordagrant vad som sades, slang också. Ord från andra språk skrivs ner som de låter och översätts inte.
- **Dokumenten** skrivs på enkel, vanlig svenska med vardagliga ord och korta meningar. Språkmodellen tolkar vad slangen betyder och skriver om det.
- **Ordlista** (valfri, redigeras i appen; till fas 6 som filen `ordlista.txt`, se beslut Q63): namn, slangord, förkortningar och föreningens egna ord, gärna med förklaring ("käka = äta"). Den skickas till språkmodellen som en del av instruktionerna. Whisper får den inte som startprompt, eftersom KB-Whisper då slutar dela upp texten i repliker (beslut 2026-12-19).
- **Styrelselista** (inställningar; till fas 6 som filen `styrelse.txt`, se beslut Q63): namn och roller (ordförande, sekreterare, kassör …). Den används för att snabbt döpa om "Talare 2" och som regel för språkmodellen: inga namn får användas som inte finns i listan eller i transkriptet. Vid varje möte bockar man för vilka som är med, så fylls Deltagare och Frånvarande i automatiskt.

## De två dokumenten och mallarna

Varje möte ger två dokument, byggda från samma underlag så att de aldrig säger emot varandra: **mötesanteckningar** (fullständiga, med transkript) och en **sammanfattning** att skicka till hela styrelsen.

### Mallar

En mall har två delar för vart och ett av de två dokumenten:

1. **Struktur**: Markdown med fält som `{organisation}`, `{datum}`, `{deltagare}`, `{franvarande}`, `{langd}`, `{dagordning}`.
2. **Instruktioner till språkmodellen**: fri text, till exempel "skriv kort", "nämn alltid vem som föreslog beslutet" eller "ta med ekonomiska belopp".

- Appen har standardmallen **Styrelsemöte**, som inte kan ändras men kan kopieras och redigeras.
- Man väljer mall när mötet startar. Det går att byta mall efteråt och skapa dokumenten igen utan att transkribera om, så länge transkriptet finns (15 dagar).
- Mallar exporteras och importeras som en fil, så att sekreteraren eller andra föreningar kan få dem.

### Standardmall: Mötesanteckningar

Följer svensk föreningsprotokollsmall. § börjar om från 1 vid varje möte. Den egna dagordningen fyller i punkterna i mitten.

```
# Styrelsemöte – {organisation} – {datum}
Deltagare: {namn} · Frånvarande: {namn} · Längd: {1 h 12 min}
> AI-genererat utkast – granska innan justering.

## §1 Mötets öppnande
## §2 Val av mötesordförande
## §3 Val av sekreterare
## §4 Val av justerare
## §5 Mötets behöriga utlysande
## §6 Godkännande av dagordningen
## §7 {dagordningspunkt}
Diskussion: {vad som togs upp och av vem} [00:12:40]
Beslut: {beslut} [00:18:05]
Att göra: {person} – {uppgift} – senast {datum} [00:19:30]
## §N Övriga frågor
## §N Nästa möte
## §N Mötets avslutande

Mötesordförande ____________  Sekreterare ____________  Justerare ____________

---
## Transkript
[00:00:12] Du: …
[00:00:20] Anna: …
```

Underskriftsraderna finns med i DOCX och PDF. Punkter som fördes utan inspelning visas som "[Punkten fördes utan inspelning]".

### Standardmall: Sammanfattning

En sida som alla kan läsa på två minuter:

```
# Sammanfattning – styrelsemöte {datum}
> AI-genererat utkast – granska innan justering.
I korthet: {3–5 meningar}

## Beslut
- {beslut}

## Att göra
| Vem | Vad | Senast |
| --- | --- | --- |
| {person} | {uppgift} | {datum eller "ej angivet"} |

## Öppna frågor
## Nästa möte
```

### Regler för språkmodellen

- Skriv på vanlig svenska och följ mallen och dagordningen från fältet "Anteckningar före mötet".
- Hitta aldrig på namn, beslut eller datum. Namn får bara komma från styrelselistan eller transkriptet. Sades inget datum står det "ej angivet".
- Varje beslut och att-göra får en tidsstämpel som länkar till rätt rad i transkriptet. Efter 15 dagar, när transkriptet är raderat, blir tidsstämplarna vanlig text.
- Alla dokument märks "AI-genererat utkast – granska innan justering". Sekreteraren läser igenom och rättar innan protokollet justeras.

## Funktioner

| Funktion | Version | Detalj |
| --- | --- | --- |
| Spela in i två lägen | MVP | Samtal (mikrofon och datorljud) och Fysiskt möte (mikrofon). Knapp i appen, ikon i aktivitetsfältet och Ctrl+Alt+M. Paus och återuppta. |
| Känslig punkt | MVP | Pausar inspelningen. I dokumenten står "[Punkten fördes utan inspelning]". |
| Hörlurstips och ekofilter | MVP | Tips om hörlurar när inspelningen startar. Mikrofonrader som nästan har samma text som datorljudet inom ±2 s tas bort. |
| Byte av ljudenhet | MVP | Märker när hörlurar byts mitt i mötet och startar om inspelningsströmmen automatiskt. |
| Anteckningar före mötet | MVP | Fält för dagordning. Närvaro bockas för i styrelselistan. |
| Ordlista och styrelselista | MVP | Se avsnittet Svenska, slang och ordlista. |
| Mallar | MVP | Standardmallen Styrelsemöte plus egna mallar. Byt mall och skapa om. Exportera och importera mallar. |
| Automatisk bearbetning i bakgrunden | MVP | Startar vid Stopp. Sparpunkt per steg, statusrad och Windows-meddelande när den är klar. |
| Transkript med talare | MVP | Tidsstämplar per rad. Döp om "Talare 2" en gång, så uppdateras alla dokument. |
| Käll-länkar | MVP | Klicka på en tidsstämpel och hoppa till raden i transkriptet (så länge transkriptet finns). |
| Redigera i appen | MVP | Rätta dokumenten innan export. Radera delar av transkriptet i efterhand. |
| Export | MVP | Markdown, DOCX och PDF, plus Kopiera till Notion. En varning om att exporterade filer inte raderas automatiskt. |
| Mötesarkiv med sök | MVP | Sök i transkript under 15 dagar och i sammanfattningar därefter. |
| Importera ljudfil | MVP | Bearbeta en befintlig inspelning. Den importerade filen raderas inte av appen, bara appens egen kopia. |
| Automatisk radering | MVP | Se avsnittet Radering. |
| GDPR-paket | MVP | Förslag till styrelsebeslut, informationstext till medlemmarna, samtyckespåminnelse och checklista vid första start. |
| Nivåval och nedladdning | MVP | Maskinvarukontroll, föreslagen nivå och nedladdning först när användaren trycker. |
| Sök efter uppdatering | MVP | En knapp som frågar GitHub. Aldrig automatiskt. |
| Röstprofiler | Senare | Känner igen styrelsemedlemmarna på rösten och sätter namn automatiskt. |
| Att-göra-uppföljning | Senare | Förra mötets att-göra visas inför nästa möte (från sammanfattningen). |
| Fråga dina möten | Senare | Frågor som "vad bestämde vi om budgeten i oktober?". Använder bara sammanfattningar. |
| Upptäck samtal | Senare | Föreslår inspelning när ett samtal börjar. |
| Live-transkript | Senare | Text under mötet med en mindre modell. Kostar mer beräkningskraft under mötet. |
| Mac och Linux | Senare | Koden hålls så att inspelningsdelen kan bytas ut per operativsystem. |

## Radering

| Vad | När | Detalj |
| --- | --- | --- |
| Ljud (mic.wav, system.wav) | Direkt när **alla** steg har lyckats: transkript, talare och båda dokumenten | Misslyckas något steg ligger ljudet kvar så att bearbetningen kan försöka igen. Mötet visar då "Ljudet raderas när bearbetningen lyckats." |
| Mötesanteckningar och transkript | 15 dagar efter mötet | Går inte att förlänga. Nedräkningen ("Raderas om 9 dagar") syns på mötet och ett Windows-meddelande visas 3 dagar innan. Sökindexet för transkriptet raderas samtidigt. |
| Sammanfattning | Sparas | Tidsstämplarna blir vanlig text när transkriptet är raderat. |
| Hela mötet | När användaren trycker **Radera möte** | Tar bort ljud, transkript, dokument och sökindex direkt. |
| Exporterade filer | Raderas inte av appen | Vid export visas en varning om att filen inte raderas automatiskt och att användaren ska radera den själv när protokollet är justerat. |

- Kontrollen av vad som ska raderas körs varje gång appen startar och en gång per dygn medan den är igång. Det som har passerat gränsen raderas direkt. Ingen schemalagd uppgift läggs i Windows.
- Varje radering loggas med datum och vad som raderades (till exempel "ljud", "transkript"), aldrig med innehåll.

## GDPR, ansvar och säkerhet

> Det här är en genomtänkt plan, inte juridisk rådgivning. Ingen app kan ta bort allt ansvar, men den kan göra ansvaret litet och tydligt.

### Vem ansvarar för vad

- **Utvecklaren**: appen ges ut under MIT-licens, som säger att programvaran levereras "i befintligt skick" utan garanti. Ingen data skickas till utvecklaren och ingen server finns, så utvecklaren behandlar aldrig någon annans personuppgifter.
- **Föreningen**: styrelsen är personuppgiftsansvarig för sina inspelningar. Den tar ett protokollfört beslut om att använda verktyget: syfte (underlag för protokollet), rättslig grund (berättigat intresse), lagringstid (enligt avsnittet Radering) och vem som har tillgång.
- Det här står tydligt i README och visas i appen vid första start.

### GDPR-paketet i appen

1. Förslag till **styrelsebeslut** om att börja använda inspelning.
2. **Informationstext till medlemmarna**: vad som spelas in, varför, hur länge det sparas, att exporterade filer inte raderas automatiskt och vem man kontaktar.
3. **Samtyckespåminnelse** att klistra in i chatten före varje möte. Den säger att alla har vetorätt och tipsar om knappen Känslig punkt.
4. **Checklista vid första start** som användaren bockar av: "styrelsen har beslutat" och "medlemmarna är informerade".

### Regler

- **Vetorätt**: säger någon nej spelas mötet inte in. Det gäller alla, oavsett ålder.
- **Känsliga punkter** (konflikter, hälsa, avstängning): pausa med Känslig punkt. Delar av transkriptet kan raderas i efterhand.
- Att spela in ett samtal man själv deltar i är tillåtet i Sverige. Inspelningarna är ändå personuppgifter, och reglerna ovan gäller.

### Teknisk säkerhet

- `llama-server` lyssnar bara på 127.0.0.1 på en slumpad port, aldrig på nätverket. Gränssnittet använder pywebviews JS-brygga, ingen egen webbserver.
- Appen kontaktar internet bara när användaren trycker Ladda ner eller Sök efter uppdatering. Ingen telemetri och ingen kraschrapportering.
- Loggar innehåller aldrig transkripttext, namn eller ljud, bara tekniska händelser.
- Data sparas i `%LOCALAPPDATA%\Moteinspelaren`. Appen har ingen egen kryptering (ett glömt lösenord skulle låsa ute alla möten). I stället rekommenderar den enhetskryptering/BitLocker vid första start, och README förklarar varför.
- Alla beroenden och nedladdningar har låsta versioner och SHA-256-kontrollsummor. Dependabot varnar för säkerhetshål.
- whisper.cpp byggs i vårt eget GitHub Actions-flöde från officiell källkod. Inga binärfiler från okända källor.

### Licenser och kostnader

- Bara tillåtande licenser (MIT, Apache 2.0, BSD) i allt som följer med appen eller laddas ner av den. Ingen GPL eller AGPL, och inga modeller med egna användarvillkor.
- Filen `THIRD_PARTY_LICENSES` listar alla komponenter och modeller med licens och källa.
- Kostnader: GitHub (öppet repo, Actions, Releases), Hugging Face och Inno Setup är gratis. Ingen domän, inget kodsigneringscertifikat och ingen server. Windows SmartScreen visar därför en varning första gången, och README förklarar hur man går förbi den.
- Utvecklingsverktygen (Claude, Antigravity) är utvecklarens egen sak och påverkar inte appen eller användarna.

## Arbetsplan i faser

Projektet byggs i sju faser. Fas 1–5 byggs som ett Python-bibliotek med ett kommandoradsverktyg, och gränssnittet läggs ovanpå i fas 6. Då kan varje del testas för sig, och **efter fas 5 går appen att använda på riktiga möten från kommandoraden**. Gör en git-gren per fas (`fas-1`, `fas-2` …) och gå vidare först när kraven under "Klart när" är uppfyllda. Det finns ingen fast deadline.

Agenterna committar och pushar aldrig. De föreslår ett commit-meddelande, och George committar själv. Viktiga beslut ställs som en fråga med alternativ (se CLAUDE.md).

### Dokumentation

Skrivs löpande, i samma ändring som koden:

| Fil | Innehåll |
| --- | --- |
| `README.md` | På svenska: vad appen gör, installation, användning, mätvärden och ansvarsfördelning |
| `README.en.md` | Kort engelsk version för portfolion |
| `docs/arkitektur.md` | Modulerna och hur de hänger ihop, med Mermaid-bild |
| `docs/beslut.md` | Beslutslogg: datum, beslut och varför |
| `docs/ordlista.md` | Svenska begrepp ↔ engelska kodnamn |
| `CHANGELOG.md` | Vad som ändrats i varje version |

Det blir ingen webbsida. GitHub-sidan räcker.

### Verktyg under utvecklingen

Skills som används och när står i CLAUDE.md. I korthet: Matt Pococks skills (`codebase-design`, `tdd`, `domain-modeling`, `code-review`, `grilling`), `/security-review` i slutet av varje fas, `impeccable` och `emil-design-eng` med Notions DESIGN.md för gränssnittet, `modern-web-guidance` för HTML/CSS/JS och `humanizer` för texter. För att spara tokens installerar George ponytail (mindre kod) och rtk (kortare utdata från terminalen). Moln-AI, claude-mem, graphify, React-komponenter och 3D-verktyg används inte.

1. **Grund**: repo, uv, src-layout, ruff, pytest, MIT-licens, `THIRD_PARTY_LICENSES`, Dependabot, en skiss av README och README.en, och de första versionerna av `docs/arkitektur.md`, `docs/beslut.md`, `docs/ordlista.md` och `CHANGELOG.md`. Kommandoradsverktyget får kommandona `record`, `transcribe`, `diarize`, `summarize`, `export`, `hardware` och `models` (tomma än så länge). Maskinvarukontrollen mäter RAM och grafikminne och föreslår en nivå. GitHub Actions bygger whisper.cpp (Vulkan och CPU) från officiell källkod och publicerar den som en Release. Ett nedladdningsskript hämtar filerna för vald nivå (KB-Whisper, Silero VAD, whisper.cpp, llama.cpp) och kontrollerar varje fil mot en kontrollsumma.
   - Klart när: `uv run moteinspelaren --help` fungerar, `moteinspelaren hardware` föreslår rätt nivå, och whisper.cpp transkriberar en svensk testfil både med Vulkan på grafikkortet och på processorn, med mätt tid för båda.
2. **Inspelning**: lägena Samtal (mikrofon och datorljud som två spår) och Fysiskt möte (bara mikrofon). 16 kHz mono, sparat som WAV i en mapp per möte (Q55: ljudet raderas ändå efter bearbetningen, och FLAC-biblioteket soundfile är LGPL). Start, paus, Känslig punkt och stopp. Automatisk omstart av strömmen när ljudenheten byts.
   - Klart när: ett 10 minuter långt WhatsApp-samtal spelas in, båda spåren hörs, de är i synk inom 0,1 s, appen använder under 5 % av processorn, ett byte av hörlurar mitt i tappar högst 2 s ljud, och ett fysiskt möte spelas in i det andra läget.
3. **Transkribering**: whisper.cpp med KB-Whisper och VAD på varje spår. Whisper får ingen startprompt. Ett filter tar bort kända påhittade fraser ("Tack för att ni tittade" o.d.), och ekofiltret tar bort dubbla mikrofonrader. Resultatet blir JSON med tidsstämplar, och spåren slås ihop i tidsordning.
   - Klart när: ett 60 minuter långt möte transkriberas på varje nivå med mätt tid, felprocenten (WER) är mätt på 5 minuter som rättats för hand (KB-Whisper small q5_0, large q5_0 och large full), och ekofiltret är testat på en inspelning gjord med högtalare.
4. **Talare**: sherpa-onnx på båda spåren. En enda röst på mikrofonen i Samtal-läget blir "Du". Talare kan döpas om, med förslag från styrelselistan. Kommandot `rename` döper om talare tills gränssnittet finns.
   - Klart när: ett testsamtal och ett fysiskt testmöte med minst 3 talare får rätt talare på minst 9 av 10 rader. Mäts på en riksdagsdebatt med kända talartider (Q72).
5. **Dokument och bearbetningskedja**: `llama-server` startas på 127.0.0.1 med slumpad port och stängs efteråt. Transkriptet delas i bitar på cirka 10 minuter. Varje bit blir JSON (punkter, beslut, att-göra med tidsstämpel) styrt av ett JSON-schema, och bitarna slås ihop till de två dokumenten enligt vald mall. Mallsystemet med standardmallen Styrelsemöte. Hela kedjan körs automatiskt med sparpunkter per steg. Ljudet raderas när alla steg lyckats, och 15-dagarsraderingen läggs till. Jämför 2–3 språkmodeller med tillåtande licens per nivå.
   - Klart när: båda dokumenten skapas för testmötet på varje nivå, varje beslut och att-göra har en tidsstämpel, inga namn eller datum är påhittade (kontrollerat mot styrelselistan och transkriptet), slang i transkriptet blir vanlig svenska i dokumenten, ljudet raderas efter en lyckad körning men inte efter en misslyckad, 15-dagarsraderingen är testad med fejkad klocka, och ett riktigt möte kan bearbetas helt från kommandoraden.
6. **Gränssnitt och export**: möteslista med nedräkning till radering, inspelningsknapp med timer, val av läge och mall, knappen Känslig punkt, flikarna Sammanfattning, Anteckningar och Transkript, redigering, namnbyte på talare, redigerare för mallar, ordlista och styrelselista med närvaro, export (Markdown, DOCX, PDF via WebView2) med varningen om exporterade filer, Kopiera till Notion, GDPR-paketet, ikon i aktivitetsfältet, Ctrl+Alt+M och Windows-meddelanden.
   - Klart när: du kan spela in, bearbeta och exportera båda dokumenten utan att öppna terminalen.
7. **Färdigställning**: PyInstaller och Inno Setup (som också installerar WebView2 vid behov), guide vid första start (nivå, nedladdning, GDPR-checklista, råd om BitLocker), Sök efter uppdatering, felhantering med begripliga svenska felmeddelanden, tester och README med demovideo, mätvärden, ansvarsfördelning och förklaring av SmartScreen-varningen.
   - Klart när: någon annan kan installera och använda appen på en annan Windows-dator, både på en dator med grafikkort och på en med 8 GB RAM utan grafikkort.

## Prompter till Claude och Antigravity

Låt en agent bygga en fas i taget på en egen gren och den andra granska den. Om båda ändrar samma kod samtidigt blir det konflikter.

Förberedelse:
1. Den här filen ligger som `PLAN.md` i repots rot.
2. Reglerna finns i `CLAUDE.md` (Claude läser den automatiskt). Lägg samma text som regel i Antigravitys inställningar.

### Startprompt (fas 1)

```
Läs PLAN.md och CLAUDE.md. Vi börjar med fas 1: Grund.
1. Föreslå mappstrukturen för Python-paketet moteinspelaren (src-layout) och vänta på mitt ok.
2. Sätt upp uv, ruff, pytest, MIT-licens, THIRD_PARTY_LICENSES, Dependabot, dokumentationsfilerna och ett kommandoradsverktyg med kommandona record, transcribe, diarize, summarize, export, hardware och models (tomma än så länge, utom hardware).
3. Skriv maskinvarukontrollen som mäter RAM och grafikminne och föreslår nivån Lätt, Mellan eller Stark enligt PLAN.md.
4. Skriv ett GitHub Actions-flöde som bygger whisper.cpp med Vulkan och för CPU för Windows x64 från officiell källkod, i en låst version, och publicerar resultatet som en Release med SHA-256.
5. Skriv nedladdningen för vald nivå: KB-Whisper i ggml-format från KBLab på Hugging Face, Silero VAD för whisper.cpp, vår whisper.cpp-version och den officiella llama.cpp-versionen med Vulkan. Varje fil kontrolleras mot en kontrollsumma i koden.
6. Visa att whisper.cpp kör på grafikkortet och på processorn med en svensk testfil, och hur lång tid det tog.
```

### Prompt för varje ny fas

```
Läs PLAN.md och CLAUDE.md. Nu gör vi fas {N}: {namn}.
Börja med en kort plan (filer, funktioner, tester) och vänta på mitt ok innan du skriver kod.
Följ kraven under "Klart när" för fasen. När du är klar: kör testerna, visa mätvärdena och skriv hur jag testar fasen själv.
```

### Granskningsprompt (till den andra agenten)

```
Granska grenen fas-{N} mot PLAN.md och CLAUDE.md. Leta efter:
- buggar
- allt som kontaktar internet utan att användaren tryckt på en knapp
- servrar som lyssnar på något annat än 127.0.0.1
- loggar eller felmeddelanden som kan innehålla transkripttext eller namn
- data som inte raderas enligt avsnittet Radering
- beroenden eller modeller utan tillåtande licens, eller som kostar pengar
- text i appen eller i dokumenten som inte är på svenska
- kod som är onödigt tung för en dator med 8 GB RAM.
Ändra ingenting: lista fynden med fil och rad, viktigast först.
```

## Risker

Den största risken är ljudet, inte AI:n. Dåligt eller dubbelt ljud ger dåliga anteckningar oavsett modell.

| Risk | Åtgärd |
| --- | --- |
| Eko: med högtalare hör mikrofonen även de andra, så deras repliker hamnar två gånger | Hörlurstips vid start och ekofiltret i fas 3. |
| Samtalsappen (t.ex. Discord) skickar ljudet till en annan enhet än Windows standardenhet, så datorljudet blir tyst | Appen följer Windows standardenhet och visar ett tips om att sätta samtalsappens utgång på Standard (beslut 2026-12-19). Test 3 (byte via Windows) godkänt 2026-12-19 |
| WhatsApp använder Windows kommunikationsenhet i stället för standardenheten, så fel ljud spelas in | Testas vid första riktiga samtalet. Behövs det spelar appen in från kommunikationsenheten |
| Hörlurarna byts mitt i mötet och inspelningen tappar ljudet | Appen märker bytet och startar om inspelningsströmmen automatiskt. |
| Whisper hittar på text i tysta partier | VAD före transkribering plus ett filter för kända påhittade fraser. |
| Långsam bearbetning på svaga datorer | Nivån Lätt med mindre modeller, bakgrundsbearbetning och sparpunkter. |
| Små språkmodeller skriver dålig svenska eller missar beslut | Test av 2–3 modeller per nivå i fas 5. Tidsstämplarna gör fel lätta att hitta. Alla dokument märks som utkast. |
| Slang tolkas fel | Ordlistan med förklaringar. Transkriptet är ordagrant så att man kan kontrollera. |
| Vulkan-drivrutinen saknas eller är trasig | Automatisk övergång till CPU-versionen med ett tydligt meddelande. |
| Talaruppdelningen blir fel med många talare | Samma person kan delas upp i två talare. Ange antalet med `--antal` om du vet det, och namnbytet rättar resten. |
| sherpa-onnx kan sluta underhållas | Versionen och modellerna är låsta, och modellerna är vanliga ONNX-filer. |
| Underlaget raderas innan protokollet är justerat | Nedräkning och ett meddelande 3 dagar innan. Användaren kan exportera själv. |
| Någon misstänker att appen skickar data | Öppen källkod, ingen nätverkstrafik utan knapptryck, och README förklarar hur man kan kontrollera det. |

## Portfolio

- Visa mätvärden: felprocent för KB-Whisper small q5_0, large q5_0 och large full på eget testljud, minuter bearbetning per mötestimme på varje nivå (RX 7700 XT med Vulkan, och en dator utan grafikkort), appens storlek och processoranvändning under inspelning.
- Berätta vad som skiljer appen från Meetily, ett öppet mötesverktyg som också körs lokalt i Windows: svensk modell som förstår slang, fungerar på alla grafikkort och utan grafikkort, styrelseformat med mallar, två exporter, tidsstämplar på varje beslut och inbyggd GDPR-radering.
- Spela in demon med vänner som gått med på det, aldrig ett riktigt styrelsemöte.
- README med arkitekturbild, GIF eller kort video, mätvärden, varför allt körs offline och hur ansvaret är fördelat.

## Källor

- KB-Whisper large, filer och storlekar: https://huggingface.co/KBLab/kb-whisper-large
- KB-Whisper small, ggml-filer: https://huggingface.co/KBLab/kb-whisper-small
- whisper.cpp (byggs med `-DGGML_VULKAN=1`): https://github.com/ggml-org/whisper.cpp
- llama.cpp, officiella versioner med Vulkan: https://github.com/ggml-org/llama.cpp/releases
- PyAudioWPatch: https://github.com/s0d3s/PyAudioWPatch
- sherpa-onnx: https://github.com/k2-fsa/sherpa-onnx
- Inno Setup: https://jrsoftware.org/isinfo.php
- Notion, AI-mötesanteckningar: https://www.notion.com/help/ai-meeting-notes
- IMY, Integritetsskyddsmyndigheten (vägledning för föreningar): https://www.imy.se
