# Este script e executado silenciosamente pelo atalho da pasta Inicializar.
# Nunca usa caminho fixo de usuario nem requer admin.
$ErrorActionPreference = "Stop"

$root = Split-Path -Parent $PSScriptRoot
$pythonExe = Join-Path $root ".venv\Scripts\python.exe"
$mainFile = Join-Path $root "main.py"
$envFile = Join-Path $root ".env"
$logDir = Join-Path $env:LOCALAPPDATA "PCControlLAN\logs"

if (-not (Test-Path -LiteralPath $logDir)) {
    New-Item -ItemType Directory -Path $logDir -Force | Out-Null
}
$launcherLog = Join-Path $logDir "launcher.log"
$stdoutLog = Join-Path $logDir "server-out.log"
$stderrLog = Join-Path $logDir "server-error.log"

try {
    if (-not (Test-Path -LiteralPath $pythonExe -PathType Leaf)) {
        throw "python.exe nao encontrado: $pythonExe"
    }
    if (-not (Test-Path -LiteralPath $mainFile -PathType Leaf)) {
        throw "main.py nao encontrado: $mainFile"
    }
    if (-not (Test-Path -LiteralPath $envFile -PathType Leaf)) {
        throw "Arquivo .env nao encontrado. Execute o servidor manualmente uma vez."
    }

    # Evita tentar iniciar um segundo servidor quando a porta ja esta em uso.
    $portInUse = $false
    $tcp = New-Object System.Net.Sockets.TcpClient
    try {
        $pending = $tcp.BeginConnect("127.0.0.1", 8765, $null, $null)
        if ($pending.AsyncWaitHandle.WaitOne(400)) {
            try {
                $tcp.EndConnect($pending)
                $portInUse = $true
            } catch {
                $portInUse = $false
            }
        }
        $pending.AsyncWaitHandle.Close()
    } finally {
        $tcp.Close()
    }

    if ($portInUse) {
        Add-Content -LiteralPath $launcherLog -Value "[$(Get-Date -Format s)] Porta 8765 ocupada; inicializacao ignorada."
        exit 0
    }

    # O Python fica em segundo plano depois que este PowerShell termina.
    # Registros sao gravados fora do repositorio, em AppData\Local.
    Start-Process -FilePath $pythonExe -ArgumentList ('"' + $mainFile + '"') -WorkingDirectory $root -WindowStyle Hidden -RedirectStandardOutput $stdoutLog -RedirectStandardError $stderrLog | Out-Null

    Add-Content -LiteralPath $launcherLog -Value "[$(Get-Date -Format s)] Inicializacao solicitada."
} catch {
    try {
        Add-Content -LiteralPath $launcherLog -Value "[$(Get-Date -Format s)] ERRO: $($_.Exception.Message)"
    } catch { }
    exit 1
}
