# Configura HTTPS na rede local com mkcert, sem compartilhar chaves privadas.
# Execute uma vez no PowerShell comum. Exige mkcert instalado previamente.
param([string]$LanIp = "")

$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
$envFile = Join-Path $root ".env"
$certDir = Join-Path $root "certs"
$certFile = Join-Path $certDir "server.pem"
$keyFile = Join-Path $certDir "server-key.pem"

if (-not (Test-Path -LiteralPath $envFile -PathType Leaf)) {
    throw "Arquivo .env nao encontrado. Inicie o PC Control LAN uma vez para criar a senha."
}
if (-not (Get-Command mkcert -ErrorAction SilentlyContinue)) {
    throw "mkcert nao encontrado. Instale com: winget install -e --id FiloSottile.mkcert. Abra novo PowerShell."
}

if ([string]::IsNullOrWhiteSpace($LanIp)) {
    Write-Host "IPv4 identificados no seu PC:"
    Get-NetIPAddress -AddressFamily IPv4 |
        Where-Object { $_.AddressState -eq "Preferred" -and $_.IPAddress -notlike "127.*" -and $_.IPAddress -notlike "169.254.*" } |
        Select-Object InterfaceAlias, IPAddress |
        Format-Table -AutoSize
    $LanIp = (Read-Host "Digite o IPv4 local do seu PC (o mesmo usado no iPhone)").Trim()
}

$parsed = $null
if (-not [System.Net.IPAddress]::TryParse($LanIp, [ref]$parsed) -or
    $parsed.AddressFamily -ne [System.Net.Sockets.AddressFamily]::InterNetwork) {
    throw "Informe um IPv4 valido."
}
$b = $parsed.GetAddressBytes()
$isPrivate = ($b[0] -eq 10) -or
             ($b[0] -eq 172 -and $b[1] -ge 16 -and $b[1] -le 31) -or
             ($b[0] -eq 192 -and $b[1] -eq 168)
if (-not $isPrivate) {
    throw "Use apenas o IPv4 privado da sua rede domestica (10.x, 172.16-31.x ou 192.168.x)."
}

New-Item -ItemType Directory -Path $certDir -Force | Out-Null
Write-Host "Instalando autoridade local confiavel somente neste PC..."
& mkcert -install
if ($LASTEXITCODE -ne 0) { throw "mkcert -install falhou." }

Write-Host "Criando certificado para localhost, 127.0.0.1 e $LanIp..."
& mkcert -cert-file $certFile -key-file $keyFile localhost 127.0.0.1 $LanIp
if ($LASTEXITCODE -ne 0) { throw "Falha na criacao do certificado HTTPS." }

# Mantenha a senha original e remova apenas configuracoes TLS anteriores.
$lines = @([System.IO.File]::ReadAllLines($envFile) | Where-Object {
    $_ -notmatch '^\s*PC_CONTROL_TLS_CERT\s*=' -and
    $_ -notmatch '^\s*PC_CONTROL_TLS_KEY\s*='
})
$lines += "PC_CONTROL_TLS_CERT=certs/server.pem"
$lines += "PC_CONTROL_TLS_KEY=certs/server-key.pem"
$utf8 = New-Object System.Text.UTF8Encoding($false)
[System.IO.File]::WriteAllLines($envFile, [string[]]$lines, $utf8)

$caRoot = (& mkcert -CAROOT | Select-Object -First 1).Trim()
Write-Host ""
Write-Host "HTTPS configurado!" -ForegroundColor Green
Write-Host "Reinicie o processo Python para aplicar as alteracoes."
Write-Host "Abra no iPhone: https://$($LanIp):8765"
Write-Host ""
Write-Host "Para o iPhone confiar neste certificado:"
Write-Host "Envie SOMENTE o arquivo rootCA.pem de $caRoot para o iPhone."
Write-Host "Instale o perfil no iPhone e ative a confianca SSL em Ajustes > Geral > Sobre > Ajustes de Confianca dos Certificados."
Write-Host ""
Write-Host "ATENCAO: NUNCA envie nem compartilhe rootCA-key.pem ou certs/server-key.pem."
Write-Host "Mantenha o firewall em redes privadas e nunca exponha a porta 8765 a internet."
