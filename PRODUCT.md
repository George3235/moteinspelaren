# Product

<!-- impeccable:product-schema 1 -->

## Platform

web

Ett skrivbordsfönster i Windows 10 och 11 (pywebview med WebView2) som visar en lokal HTML-sida. Det finns ingen webbplats och ingen mobilversion.

## Users

Svenska föreningar, främst ungdomsföreningar. Den som använder appen är oftast sekreterare eller ordförande i styrelsen och är inte tekniskt kunnig. Personen spelar in styrelsemöten, antingen samtal (Discord, WhatsApp, Messenger) eller möten på plats. Efteråt vill hen ha mötesanteckningar, en sammanfattning och att-göra-listor utan att skriva dem själv.

## Product Purpose

Mötesinspelaren spelar in mötet och skriver svenska mötesanteckningar, en sammanfattning och att-göra-listor. Allt körs på användarens egen dator. Appen har lyckats när sekreteraren bara behöver granska och justera ett utkast i stället för att skriva protokollet från början.

## Positioning

- **Gratis:** inga konton, API-nycklar eller betaltjänster.
- **Offline:** inget ljud och ingen text lämnar datorn, vilket gör GDPR enkelt.
- **Svenska:** förstår svenska och slang med KB-Whisper.
- **Vanliga datorer:** fungerar med 8 GB RAM och utan grafikkort.

## Operating Context

- **Under mötet:** användaren är upptagen med mötet och tittar bara snabbt på fönstret.
- **Läget Samtal:** appen spelar in mikrofonen och datorljudet.
- **Läget Fysiskt möte:** appen spelar in bara mikrofonen.
- **Efter mötet:** appen tar fram texten och dokumenten på några minuter. Användaren ger talarna namn och granskar dokumenten.
- **Namn:** deltagarna kan säga sitt namn ("Hej, det här är Anna") när som helst under mötet.

## Capabilities and Constraints

- **Mötets steg:** inspelning med paus och känslig punkt, transkribering, talaruppdelning, dokument och export.
- **Radering:** ljudet raderas när alla steg har lyckats. Anteckningar och transkript raderas efter 15 dagar. Sammanfattningen sparas.
- **Ingen nätverkstrafik utom två knappar:** Ladda ner (modeller) och Sök efter uppdatering. Ingen telemetri.
- **Begränsningar:** ingen egen webbserver. Bara tillåtande licenser. Ingen text eller inga namn i loggar.
- **Märkning:** alla dokument märks "AI-genererat utkast – granska innan justering".
- **Påhitt:** språkmodellen får inte hitta på namn, beslut eller datum. Ett okänt datum skrivs "ej angivet".

## Brand Commitments

Namnet är Mötesinspelaren. All text i appen är på svenska och skriven för att vara lätt att förstå.

## Evidence on Hand

Det finns inga användarcitat, kunder eller mätningar från riktiga föreningar. Sådant får inte hittas på. Mätvärden från testmöten finns i README.md.

## Product Principles

1. Ingen data lämnar datorn.
2. Användaren behöver aldrig förstå tekniken.
3. Ett utkast att granska, aldrig ett färdigt protokoll.
4. Radera aldrig något som inte är säkert sparat.
5. Fungera på den svagaste datorn i föreningen.

## Accessibility & Inclusion

Appen ska uppfylla WCAG 2.2 AA. Det betyder kontrast på minst 4,5:1 och att allt går att använda med bara tangentbordet. All text i appen och i dokumenten ska vara så enkel att en 15-åring förstår den.
