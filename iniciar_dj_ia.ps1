# Lanzador inteligente y portable de DJ IA en Windows (ASCII puro para PowerShell 5.1/7+)
$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot

$py = Join-Path $PSScriptRoot ".venv\Scripts\python.exe"
if (-not (Test-Path $py)) {
    Write-Host "No se encontro el entorno virtual .venv. Ejecutando instalador portable..."
    & (Join-Path $PSScriptRoot "instalar_dj_ia.ps1")
}

# Verificar si DJ IA ya esta corriendo en 8000..8010
foreach ($p in 8000..8010) {
    try {
        $resp = Invoke-RestMethod -Uri "http://127.0.0.1:$p/api/health" -TimeoutSec 1 -ErrorAction Stop
        if ($resp.service -eq "dj-ia-local") {
            Write-Host "DJ IA ya esta activo en http://127.0.0.1:$p - abriendo navegador..."
            Start-Process "http://127.0.0.1:$p"
            exit 0
        }
    } catch {
        # No responde DJ IA en este puerto
    }
}

# Buscar primer puerto libre en 8000..8010
$port = $null
foreach ($p in 8000..8010) {
    $listener = $null
    try {
        $listener = [System.Net.Sockets.TcpListener]::new([System.Net.IPAddress]::Loopback, $p)
        $listener.Start()
        $port = $p
        break
    } catch {
        # Puerto ocupado por otro programa
    } finally {
        if ($listener) { $listener.Stop() }
    }
}

if (-not $port) {
    Write-Error "No hay puertos libres entre 8000 y 8010."
    exit 1
}

$url = "http://127.0.0.1:$port"
Write-Host "Iniciando DJ IA en $url ..."
Start-Process $url
& $py -m uvicorn backend.main:app --host 127.0.0.1 --port $port
