# Builds the installer: dist\Moteinspelaren-<version>-installation.exe
# Needs uv and Inno Setup 6. Used both by hand and by .github\workflows\build-installer.yml.
$ErrorActionPreference = "Stop"
Set-Location (Split-Path $PSScriptRoot)

function Invoke-Checked([scriptblock]$Command) {
    & $Command
    if ($LASTEXITCODE -ne 0) { throw "Failed: $Command" }
}

$iscc = @("$env:LOCALAPPDATA\Programs", ${env:ProgramFiles(x86)}, $env:ProgramFiles) |
    ForEach-Object { "$_\Inno Setup 6\ISCC.exe" } | Where-Object { Test-Path $_ } | Select-Object -First 1
if (-not $iscc) { throw "Inno Setup 6 is missing: winget install JRSoftware.InnoSetup" }

Invoke-Checked { uv run --locked --group build pyinstaller installer/moteinspelaren.spec --noconfirm --log-level WARN }

# Microsoft replaces this file without notice, so a fixed SHA-256 would break the build.
# Its digital signature proves instead that it comes from Microsoft and is unchanged.
$webview = "build\MicrosoftEdgeWebview2Setup.exe"
Invoke-WebRequest "https://go.microsoft.com/fwlink/p/?LinkId=2124703" -OutFile $webview -UseBasicParsing
$signature = Get-AuthenticodeSignature $webview
if ($signature.Status -ne "Valid" -or $signature.SignerCertificate.Subject -notmatch "O=Microsoft Corporation,") {
    Remove-Item $webview
    throw "The WebView2 installer is not signed by Microsoft"
}

$version = uv run --locked python -c "import moteinspelaren; print(moteinspelaren.__version__)"
Invoke-Checked { & $iscc /Qp "/DAppVersion=$version" installer\moteinspelaren.iss }

$file = Get-Item "dist\Moteinspelaren-$version-installation.exe"
$sha = (Get-FileHash $file -Algorithm SHA256).Hash.ToLower()
"$sha  $($file.Name)" | Out-File "dist\SHA256SUMS.txt" -Encoding ascii
"{0}: {1:N1} MB, SHA-256 {2}" -f $file.Name, ($file.Length / 1MB), $sha
