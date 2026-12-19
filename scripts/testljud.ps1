# Creates the Swedish test audio used for the measurements in README.md, with the
# built-in Windows voice "Bengt" (sv-SE). No internet needed, nobody's real voice.
# Saved as UTF-8 with BOM: Windows PowerShell 5.1 reads files without BOM as ANSI
# and would speak å, ä and ö as garbage.
# Usage: powershell -File scripts\testljud.ps1 [-Out testljud.wav]
# If the voice is missing: Settings > Time & language > Speech > Add voices > Svenska.
param([string]$Out = "testljud.wav")

$text = "Välkomna till styrelsemötet. Första punkten är budgeten för vårens aktiviteter. " +
        "Vi beslutar att lägga femtusen kronor på sommarlägret. Anna ansvarar för att boka " +
        "bussen senast den femte mars. Nästa möte blir den tolfte april klockan sex."

[Windows.Media.SpeechSynthesis.SpeechSynthesizer, Windows.Media.SpeechSynthesis, ContentType = WindowsRuntime] | Out-Null
Add-Type -AssemblyName System.Runtime.WindowsRuntime

$synth = New-Object Windows.Media.SpeechSynthesis.SpeechSynthesizer
$voice = [Windows.Media.SpeechSynthesis.SpeechSynthesizer]::AllVoices | Where-Object { $_.Language -eq "sv-SE" } | Select-Object -First 1
if (-not $voice) { throw "Ingen svensk röst hittades. Lägg till Svenska under Inställningar > Tid och språk > Tal." }
$synth.Voice = $voice

# PowerShell 5.1 cannot await WinRT calls directly, so convert to a .NET Task.
$asTask = [System.WindowsRuntimeSystemExtensions].GetMethods() | Where-Object {
    $_.Name -eq "AsTask" -and $_.GetParameters().Count -eq 1 -and
    $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncOperation`1'
} | Select-Object -First 1
$operation = $synth.SynthesizeTextToStreamAsync($text)
$stream = $asTask.MakeGenericMethod([Windows.Media.SpeechSynthesis.SpeechSynthesisStream]).Invoke($null, @($operation)).Result

$file = [IO.File]::Create([IO.Path]::GetFullPath($Out))
[System.IO.WindowsRuntimeStreamExtensions]::AsStreamForRead($stream).CopyTo($file)
$file.Close()
Write-Output "Sparade $Out ($($voice.DisplayName))"
