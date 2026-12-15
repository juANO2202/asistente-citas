<#
Deja la app lista para abrirla desde el celular (en desarrollo): levanta PostgreSQL, el backend y el
frontend escuchando en la red local y muestra la direccion para abrir en el telefono.

    .\scripts\celular.ps1             # levanta todo
    .\scripts\celular.ps1 -Detener    # apaga el backend y el frontend

El celular tiene que estar en la misma red Wi-Fi que la PC. Cualquiera en esa red puede abrir la app
mientras este encendida: usalo en tu casa, no en una red publica.
#>
param([switch]$Detener)

$ErrorActionPreference = "Stop"
$raiz = Split-Path -Parent $PSScriptRoot
$logs = Join-Path $env:TEMP "citas-celular"
$regla = "Asistente citas (celular)"

function Detener-Puerto($puerto) {
    $c = Get-NetTCPConnection -LocalPort $puerto -State Listen -ErrorAction SilentlyContinue | Select-Object -First 1
    if (-not $c) { return }
    $p = Get-CimInstance Win32_Process -Filter "ProcessId=$($c.OwningProcess)"
    # Solo se apaga lo que es de este proyecto: otro programa en ese puerto no se toca.
    if ($p.CommandLine -notlike "*asistente-citas*") { Write-Host "El puerto $puerto lo usa otro programa; no lo toco."; return }
    $padre = Get-CimInstance Win32_Process -Filter "ProcessId=$($p.ParentProcessId)" -ErrorAction SilentlyContinue
    Stop-Process -Id $p.ProcessId -Force -ErrorAction SilentlyContinue
    if ($padre -and $padre.CommandLine -like "*asistente-citas*") { Stop-Process -Id $padre.ProcessId -Force -ErrorAction SilentlyContinue }
    Write-Host "Puerto $puerto apagado."
}

if ($Detener) {
    Detener-Puerto 8000
    Detener-Puerto 3000
    return
}

# 1) La direccion de la PC en la red local.
$red = Get-NetIPConfiguration | Where-Object { $_.IPv4DefaultGateway -and $_.NetAdapter.Status -eq "Up" } | Select-Object -First 1
if (-not $red) { throw "No encuentro una red conectada. Conecta la PC al Wi-Fi e intentalo otra vez." }
$ip = $red.IPv4Address.IPAddress

# 2) El firewall de Windows bloquea las conexiones entrantes: hace falta abrir los dos puertos una vez.
if (-not (Get-NetFirewallRule -DisplayName $regla -ErrorAction SilentlyContinue)) {
    Write-Host ""
    Write-Host "Falta abrir los puertos 3000 y 8000 en el firewall (una sola vez). Ejecuta esto en un PowerShell" -ForegroundColor Yellow
    Write-Host "abierto como administrador, y vuelve a correr este script:" -ForegroundColor Yellow
    Write-Host ""
    Write-Host "New-NetFirewallRule -DisplayName '$regla' -Direction Inbound -Action Allow -Protocol TCP -LocalPort 3000,8000 -RemoteAddress LocalSubnet -Profile Any"
    Write-Host ""
    Write-Host "(Solo deja pasar conexiones de tu misma red local, no de internet.)"
    Write-Host ""
}

# 3) Base de datos, backend y frontend.
New-Item -ItemType Directory -Force $logs | Out-Null
Push-Location $raiz
# Docker escribe sus avisos por la salida de errores; con cmd no los confunde con un fallo.
cmd /c "docker compose up -d db >nul 2>&1"
if ($LASTEXITCODE -ne 0) { throw "No pude levantar PostgreSQL. Abre Docker Desktop y vuelve a intentarlo." }
Pop-Location

if (-not (Get-NetTCPConnection -LocalPort 8000 -State Listen -ErrorAction SilentlyContinue)) {
    Start-Process -FilePath (Join-Path $raiz "backend\.venv\Scripts\python.exe") `
        -ArgumentList "-m", "uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000" `
        -WorkingDirectory (Join-Path $raiz "backend") -WindowStyle Hidden `
        -RedirectStandardOutput (Join-Path $logs "backend.log") -RedirectStandardError (Join-Path $logs "backend.err.log")
}
if (-not (Get-NetTCPConnection -LocalPort 3000 -State Listen -ErrorAction SilentlyContinue)) {
    Start-Process -FilePath "cmd.exe" -ArgumentList "/c", "npm run dev:red" `
        -WorkingDirectory (Join-Path $raiz "frontend") -WindowStyle Hidden `
        -RedirectStandardOutput (Join-Path $logs "frontend.log") -RedirectStandardError (Join-Path $logs "frontend.err.log")
}

# 4) Espera a que respondan.
foreach ($puerto in 8000, 3000) {
    $listo = $false
    for ($i = 0; $i -lt 60 -and -not $listo; $i++) {
        $listo = [bool](Get-NetTCPConnection -LocalPort $puerto -State Listen -ErrorAction SilentlyContinue)
        if (-not $listo) { Start-Sleep -Seconds 1 }
    }
    if (-not $listo) { Write-Host "El puerto $puerto no arranco. Mira los registros en $logs" -ForegroundColor Red }
}

Write-Host ""
Write-Host "Listo. En el celular (misma red Wi-Fi) abre:" -ForegroundColor Green
Write-Host "    http://${ip}:3000"
Write-Host "    http://${ip}:3000/panel      (panel del negocio)"
Write-Host "    http://${ip}:3000/demo       (chat de las demos)"
Write-Host ""
Write-Host "Registros: $logs      Para apagar: .\scripts\celular.ps1 -Detener"
