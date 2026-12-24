# Instalador portable de 1 clic para DJ IA en cualquier PC Windows ($0, ASCII puro)
$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot

Write-Host "=== Instalador Portable DJ IA ==="

# 1. Verificar o instalar FFmpeg
$ffmpeg = Get-Command ffmpeg -ErrorAction SilentlyContinue
if (-not $ffmpeg) {
    $found = Get-ChildItem -Path "$env:LocalAppData\Microsoft\WinGet\Packages" -Filter "ffmpeg.exe" -Recurse -ErrorAction SilentlyContinue | Select-Object -First 1
    if (-not $found) {
        Write-Host "Instalando FFmpeg via winget..."
        winget install --id Gyan.FFmpeg -e --accept-package-agreements --accept-source-agreements --silent
    } else {
        Write-Host "FFmpeg encontrado: $($found.FullName)"
    }
} else {
    Write-Host "FFmpeg ya disponible en PATH."
}

# 2. Crear entorno virtual .venv con Python 3.11/3.12 (fallback python)
$venvPy = Join-Path $PSScriptRoot ".venv\Scripts\python.exe"
if (-not (Test-Path $venvPy)) {
    Write-Host "Creando entorno virtual .venv..."
    $py311 = (& py -3.11 -c "import sys; print(sys.executable)" 2>$null)
    if ($py311) {
        & $py311 -m venv (Join-Path $PSScriptRoot ".venv")
    } else {
        python -m venv (Join-Path $PSScriptRoot ".venv")
    }
}

Write-Host "Instalando dependencias Python ($0)..."
& $venvPy -m pip install --upgrade pip --quiet
& $venvPy -m pip install -r (Join-Path $PSScriptRoot "requirements.txt") --quiet

# 3. Compilar frontend si falta frontend/dist/index.html
$distIndex = Join-Path $PSScriptRoot "frontend\dist\index.html"
if (-not (Test-Path $distIndex)) {
    Write-Host "Compilando interfaz web (React + Vite)..."
    Push-Location (Join-Path $PSScriptRoot "frontend")
    try {
        npm.cmd install --no-audit --no-fund
        npm.cmd run build
    } finally {
        Pop-Location
    }
}

Write-Host "Instalacion completa. Ejecuta .\iniciar_dj_ia.ps1 para abrir DJ IA."
