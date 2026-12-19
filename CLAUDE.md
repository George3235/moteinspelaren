# Regler för projektet

## Arbetssätt
- Läs PLAN.md innan du börjar. Följ teknikvalen där och fråga innan du byter verktyg, bibliotek eller modell.
- En fas i taget, på en egen git-gren (`fas-1`, `fas-2` …). Börja varje fas med en kort plan och vänta på ok.
- Ändra inte filer utanför fasen utan att fråga.
- Skriv tester för varje modul (pytest). Kör ruff och pytest innan du säger att något är klart.
- Avsluta varje fas med: vad som gjordes, hur jag testar det själv, och mätvärden.

## Git
- Du får köra `git init`, skapa grenar och visa diffen.
- Du får **aldrig** köra commit eller push. Efter varje avslutad del föreslår du ett commit-meddelande på engelska, och George committar själv.

## Beslut
- Viktiga beslut tar du aldrig själv. Ställ en fråga med 2–3 alternativ och din rekommendation, och vänta på svar. Viktigt är:
  - nya beroenden och modeller
  - mappstruktur och dataformat
  - allt som rör radering, säkerhet, GDPR och nätverk
  - gränssnittets design
  - allt som avviker från PLAN.md.
- Småsaker (namn på funktioner, interna detaljer) bestämmer du själv och skriver ner i `docs/beslut.md`.

## Kod
- Överkomplicera inte. Skriv enkel, modulär kod som en annan människa lätt kan sätta sig in i: små moduler med tydliga gränssnitt, inga onödiga abstraktioner och ingen kod "för framtiden".
- Kod, namn, docstrings och kommentarer på engelska. Kommentarer förklarar varför, inte vad.

## Dokumentation
Håll dokumentationen uppdaterad i samma ändring som koden:
- `README.md` (svenska): vad appen gör, installation, användning, mätvärden och ansvarsfördelning.
- `README.en.md` (engelska): kort version för portfolion.
- `docs/arkitektur.md`: modulerna och hur de hänger ihop, med Mermaid-bild.
- `docs/beslut.md`: beslutslogg med datum, beslut och varför.
- `docs/ordlista.md`: svenska begrepp ↔ engelska kodnamn (möte = `meeting`).
- `CHANGELOG.md`.
- Ingen webbsida.

## Verktyg (skills) och när de används
- `mattpocock-skills:codebase-design`: när en modul och dess gränssnitt designas.
- `mattpocock-skills:tdd`: när en modul skrivs.
- `mattpocock-skills:domain-modeling`: för att hålla `docs/ordlista.md` och `docs/beslut.md` uppdaterade.
- `mattpocock-skills:grilling`: frågerunda när en fas är oklar.
- `mattpocock-skills:code-review` och `/security-review`: i slutet av varje fas, innan George committar.
- `impeccable` + `emil-design-eng`: gränssnittet i fas 6, med Notions DESIGN.md från awesome-design-md som grund.
- `modern-web-guidance`: all HTML/CSS/JS i gränssnittet.
- `humanizer`: README och texter i appen.
- ponytail (om installerat): skriv så lite kod som möjligt.
- Använd inte: moln-AI (t.ex. freellmapi), claude-mem, React-komponenter.

## Miljö
- Windows 10 och 11 (x64), Python 3.12, uv.
- Måste fungera på en dator med 8 GB RAM utan grafikkort. Grafikkort används via Vulkan (AMD, NVIDIA, Intel) med CPU som reserv. Ingen CUDA, ingen ROCm, inget PyTorch i appen.
- Utvecklarens dator: AMD RX 7700 XT (12 GB). Testa också på CPU.
- Tal till text: whisper.cpp + KB-Whisper. Språkmodell: llama.cpp (`llama-server`). Inte Ollama.

## Gratis
- Allt ska vara gratis för alla: inga betaltjänster, inga API-nycklar, inga konton.
- Bara tillåtande licenser (MIT, Apache 2.0, BSD) i beroenden och modeller. Ingen GPL/AGPL. Inga modeller med egna användarvillkor (t.ex. Gemma, Llama).
- Lägg till varje ny komponent eller modell i `THIRD_PARTY_LICENSES`.

## Offline och integritet
- Inga molntjänster, ingen telemetri, ingen kraschrapportering.
- Internet bara när användaren trycker Ladda ner (modeller) eller Sök efter uppdatering (GitHub). Aldrig automatiskt.
- Lokala servrar (`llama-server`) lyssnar bara på 127.0.0.1 på en slumpad port. Ingen egen webbserver för gränssnittet.
- Loggar och felmeddelanden får aldrig innehålla transkripttext, namn eller ljud.
- Data sparas bara i `%LOCALAPPDATA%\Moteinspelaren`.
- Radering enligt PLAN.md: ljud raderas när alla bearbetningssteg lyckats, mötesanteckningar och transkript efter 15 dagar, sammanfattningen sparas. Radera aldrig ljud om ett steg misslyckats. Testa radering med fejkad klocka.
- Varje nedladdad fil kontrolleras mot en SHA-256-kontrollsumma i koden. Låsta versioner.

## Språk
- All text i appen och i dokumenten är på svenska. Kod, variabelnamn, kommentarer och commit-meddelanden på engelska.
- Transkriptet återger ordagrant vad som sades. Dokumenten skrivs på vanlig svenska.
- Språkmodellen får aldrig hitta på namn, beslut eller datum. Namn bara från styrelselistan eller transkriptet. Okänt datum = "ej angivet".
- Alla dokument märks "AI-genererat utkast – granska innan justering".
