# Reverte o servidor para o modo HTTP local (sessoes de 8 horas).
# Nao remove os certificados nem a autoridade confiavel do iPhone.
$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
$envFile = Join-Path $root ".env"
if (-not (Test-Path -LiteralPath $envFile -PathType Leaf)) {
    throw "Arquivo .env nao encontrado."
}
$lines = @([System.IO.File]::ReadAllLines($envFile) | Where-Object {
    $_ -notmatch '^\s*PC_CONTROL_TLS_CERT\s*=' -and
    $_ -notmatch '^\s*PC_CONTROL_TLS_KEY\s*='
})
$utf8 = [System.Text.UTF8Encoding]::new($false)
[System.IO.File]::WriteAllLines($envFile, [string[]]$lines, $utf8)
Write-Host "HTTPS desativado no .env. Reinicie o servidor para aplicar." -ForegroundColor Yellow
Write-Host "Lembrete: HTTP nao criptografa senhas. O login persistente so funciona em HTTPS."
