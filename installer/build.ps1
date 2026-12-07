# Build the Windows installer by hand (the release workflow does the same on GitHub).
# Needs: Python 3.12+, Inno Setup 6 (iscc.exe on PATH or in its default folder).
# Run from the repository root:  powershell -ExecutionPolicy Bypass -File installer\build.ps1 -Version 1.0.0
param([string]$Version = "1.0.0")
$ErrorActionPreference = "Stop"

python -m venv .venv-build
.\.venv-build\Scripts\python -m pip install --upgrade pip
.\.venv-build\Scripts\python -m pip install -r requirements-dev.txt

# tests first: they use the stand-in model, so they cost nothing
.\.venv-build\Scripts\python -m pytest -q

Remove-Item -Recurse -Force build, dist -ErrorAction SilentlyContinue
.\.venv-build\Scripts\pyinstaller --noconfirm installer\price_change_explainer.spec

# safety check: nothing secret may be inside the build
if (Get-ChildItem -Recurse dist\PriceChangeExplainer -Filter ".env") { throw ".env found in the build" }
if (Select-String -Path (Get-ChildItem -Recurse -File dist\PriceChangeExplainer -Include *.txt,*.json,*.py,*.csv).FullName -Pattern "sk-[A-Za-z0-9_-]{20,}" -Quiet) { throw "Something that looks like an API key is in the build" }

$iscc = (Get-Command iscc -ErrorAction SilentlyContinue).Source
if (-not $iscc) {
  $iscc = @("$env:LOCALAPPDATA\Programs\Inno Setup 6\ISCC.exe",
            "${env:ProgramFiles(x86)}\Inno Setup 6\ISCC.exe",
            "$env:ProgramFiles\Inno Setup 6\ISCC.exe") | Where-Object { Test-Path $_ } | Select-Object -First 1
}
if (-not $iscc) { throw "Inno Setup 6 not found. Install it: winget install JRSoftware.InnoSetup" }
& $iscc "/DAppVersion=$Version" installer\setup.iss
Write-Host "Installer: dist\PriceChangeExplainer-Setup-$Version.exe"
