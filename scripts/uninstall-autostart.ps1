# Remove somente o atalho de inicializacao do PC Control LAN.
# Nao encerra um servidor que ja esteja rodando.
$ErrorActionPreference = "Stop"

$startupDir = [Environment]::GetFolderPath([Environment+SpecialFolder]::Startup)
if ([string]::IsNullOrWhiteSpace($startupDir)) {
    throw "Nao foi possivel encontrar a pasta Inicializar do Windows."
}
$shortcutPath = Join-Path $startupDir "PC Control LAN.lnk"

if (Test-Path -LiteralPath $shortcutPath -PathType Leaf) {
    Remove-Item -LiteralPath $shortcutPath -Force
    Write-Host "Inicializacao automatica desativada." -ForegroundColor Green
} else {
    Write-Host "Nao havia inicializacao automatica instalada."
}
Write-Host "O servidor atual (se aberto) nao foi encerrado."
