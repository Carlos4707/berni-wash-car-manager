# Build Windows (Lot 11) — à exécuter par le collègue sur son poste Windows.
# Même dépendance figée que Linux : pyside6==6.12.1 (D4.5).
$ErrorActionPreference = "Stop"
Set-Location (Split-Path -Parent $PSScriptRoot)

if (-not (Test-Path .env)) {
    Write-Error ".env absent (secrets d'exécution, non versionné)."
    exit 1
}

python -m venv .venv-build
& .\.venv-build\Scripts\python -m pip install --upgrade pip
& .\.venv-build\Scripts\python -m pip install -r requirements.txt -r requirements-gui.txt
& .\.venv-build\Scripts\python -m pip install pyinstaller

& .\.venv-build\Scripts\pyinstaller --clean --noconfirm --paths . packaging\windows\berni-wash.spec

Write-Host "Build Windows terminé dans dist\ (à tester sur le poste Windows)."
