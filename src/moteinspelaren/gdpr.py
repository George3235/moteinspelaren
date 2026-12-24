"""The GDPR package (PLAN.md): texts the board can use, and the first-start checklist.

The texts are suggestions, not legal advice. They are filled in with the
association's name and contact, and the user copies them where they are needed.
"""

from moteinspelaren import association

CHECKLIST = {
    "gdpr_beslut": "Styrelsen har beslutat att använda inspelning.",
    "gdpr_informerade": "Medlemmarna har fått informationen.",
}


def checklist() -> dict:
    settings = association.read_settings()
    return {key: settings.get(key) is True for key in CHECKLIST}


def tick(key: str, done: bool) -> dict:
    if key not in CHECKLIST:
        raise ValueError(key)
    association.update_settings({key: bool(done)})
    return checklist()


def texts() -> dict:
    settings = association.read_settings()
    name = settings.get("organisation") or "[föreningens namn]"
    contact = settings.get("kontakt") or "[kontaktperson]"
    return {
        "beslut": DECISION.format(organisation=name, kontakt=contact),
        "information": INFORMATION.format(organisation=name, kontakt=contact),
        "samtycke": CONSENT,
    }


DECISION = """\
Förslag till beslut: inspelning av styrelsemöten

Styrelsen i {organisation} beslutar att spela in sina möten med appen Mötesinspelaren, \
som underlag för protokollet.

- Syfte: att skriva protokoll och sammanfattning av mötet. Inspelningen används inte till \
något annat.
- Rättslig grund: berättigat intresse. Föreningen behöver korrekta protokoll, och inspelningen \
gör det lättare att skriva dem.
- Vad som sparas och hur länge: ljudet raderas när dokumenten är klara. Transkriptet och \
mötesanteckningarna raderas efter 15 dagar. Sammanfattningen sparas tills styrelsen raderar mötet.
- Var: allt finns bara på den dator som spelade in. Inget skickas till någon molntjänst.
- Vem som har tillgång: den som spelar in och styrelsen.
- Vetorätt: säger någon nej spelas mötet inte in. Känsliga punkter pausas eller raderas ur \
transkriptet i efterhand.
- Exporterade filer raderas inte automatiskt. Den som exporterar raderar filen när \
protokollet är justerat.
- Kontakt för frågor: {kontakt}.
"""

INFORMATION = """\
Information till medlemmarna i {organisation}: vi spelar in styrelsemötena

Styrelsen spelar in sina möten för att det ska bli lättare att skriva protokoll. Det här gäller:

- Vi spelar bara in styrelsens möten, och alla som är med vet om det.
- Inspelningen används bara för att skriva protokoll och en sammanfattning.
- Allt sparas på en dator hos styrelsen, inte i någon molntjänst.
- Ljudet raderas när texten är klar. Den utskrivna texten raderas efter 15 dagar. Bara \
sammanfattningen sparas.
- Filer som någon exporterar från appen raderas inte automatiskt. De raderas för hand när \
protokollet är justerat.
- Den som är med på mötet kan säga nej. Då spelas mötet inte in.
- Du har rätt att få veta vad som finns sparat om dig och att be oss radera det.

Frågor? Kontakta {kontakt}.
"""

CONSENT = """\
Hej! Vi spelar in det här mötet för att kunna skriva protokollet. Ljudet raderas när texten är \
klar, och texten raderas efter 15 dagar. Säg till om du inte vill att vi spelar in, så gör vi \
inte det. Ska vi prata om något känsligt pausar vi inspelningen med knappen Känslig punkt.
"""
