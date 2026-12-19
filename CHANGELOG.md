# Ändringslogg

## [Opublicerad] – fas 1: Grund

- Projektet uppsatt med uv, ruff och pytest.
- Kommandot `hardware` mäter RAM och grafikminne och föreslår nivån Lätt, Mellan eller Stark.
- Kommandot `models list|download` visar och laddar ner program och modeller för en nivå, kontrollerar SHA-256 och fortsätter avbrutna nedladdningar.
- GitHub Actions-flöde som bygger whisper.cpp (CPU och Vulkan) från samma officiella commit, så att det fungerar även på äldre processorer.
- Rättat: en avbruten uppackning repareras vid nästa körning, och en färdig men inte kontrollerad nedladdning fastnar inte längre (HTTP 416).
- Programmappar har versionen i namnet.
- `scripts/testljud.ps1` skapar svenskt testljud för mätningarna.
- whisper.cpp testat med KB-Whisper på både CPU och grafikkort (Vulkan). Se mätvärdena i README.
- Dependabot, MIT-licens, THIRD_PARTY_LICENSES och dokumentation.
