# Instala PC Control LAN na pasta Inicializar do usuario atual.
# Nao requer administrador e nao altera Firewall, Registro ou servicos.
$ErrorActionPreference = "Stop"

$root = Split-Path -Parent $PSScriptRoot
$mainFile = Join-Path $root "main.py"
$pythonExe = Join-Path $root ".venv\Scripts\python.exe"
$launcher = Join-Path $PSScriptRoot "start-server.ps1"
$envFile = Join-Path $root ".env"

if (-not (Test-Path -LiteralPath $mainFile -PathType Leaf)) {
    throw "main.py nao encontrado em $root"
}
if (-not (Test-Path -LiteralPath $pythonExe -PathType Leaf)) {
    throw "Ambiente Python nao encontrado. Crie o .venv e instale as dependencias primeiro."
}
if (-not (Test-Path -LiteralPath $launcher -PathType Leaf)) {
    throw "Script de inicializacao nao encontrado: $launcher"
}
if (-not (Test-Path -LiteralPath $envFile -PathType Leaf)) {
    throw "Arquivo .env nao encontrado. Execute main.py manualmente uma vez e configure a senha."
}

$startupDir = [Environment]::GetFolderPath([Environment+SpecialFolder]::Startup)
if ([string]::IsNullOrWhiteSpace($startupDir)) {
    throw "Nao foi possivel encontrar a pasta Inicializar do Windows."
}
if (-not (Test-Path -LiteralPath $startupDir)) {
    New-Item -Path $startupDir -ItemType Directory -Force | Out-Null
}

$shortcutPath = Join-Path $startupDir "PC Control LAN.lnk"
$powershellExe = Join-Path $PSHOME "powershell.exe"
if (-not (Test-Path -LiteralPath $powershellExe)) {
    throw "Windows PowerShell nao encontrado: $powershellExe"
}

$wsh = New-Object -ComObject WScript.Shell
$shortcut = $wsh.CreateShortcut($shortcutPath)
$shortcut.TargetPath = $powershellExe
$shortcut.Arguments = '-NoProfile -NonInteractive -WindowStyle Hidden -ExecutionPolicy Bypass -File "' + $launcher + '"'
$shortcut.WorkingDirectory = $root
$shortcut.WindowStyle = 7
$shortcut.Description = "Inicia o PC Control LAN ao entrar no Windows."
$shortcut.Save()

Write-Host ""
Write-Host "Inicializacao automatica configurada!" -ForegroundColor Green
Write-Host "O PC Control LAN iniciara ao entrar na sua conta do Windows."
Write-Host "Sem necessidade de abrir o VS Code e sem permissao de administrador."
Write-Host "Atalho: $shortcutPath"
Write-Host "O script respeita um servidor que ja estiver usando a porta 8765."
Write-Host ""
Write-Host "Para desfazer: powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\uninstall-autostart.ps1"
