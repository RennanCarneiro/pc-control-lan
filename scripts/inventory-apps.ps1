# Inventario local de aplicativos do ECHO.
# Apenas leitura: nao inicia aplicativos, nao altera registro e nao envia dados.
# Execute na pasta do projeto:
# powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\inventory-apps.ps1

$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$output = Join-Path $root 'app-inventory.json'

$records = New-Object 'System.Collections.Generic.List[object]'

function Add-Entry {
    param(
        [string]$Source,
        [string]$Name,
        [string]$Executable = '',
        [string]$AppId = ''
    )
    if ([string]::IsNullOrWhiteSpace($Name)) { return }
    $records.Add([PSCustomObject]@{
        source = $Source
        name = $Name.Trim()
        executable = $Executable
        app_id = $AppId
    })
}

# 1. Programas publicados no Menu Iniciar, inclusive aplicativos da Store.
if (Get-Command Get-StartApps -ErrorAction SilentlyContinue) {
    foreach ($item in @(Get-StartApps -ErrorAction SilentlyContinue)) {
        Add-Entry -Source 'Menu Iniciar' -Name $item.Name -AppId $item.AppID
    }
}

# 2. Atalhos de programas instalados para o usuario e para todos os usuarios.
$startMenuDirs = @(
    [Environment]::GetFolderPath('StartMenu'),
    [Environment]::GetFolderPath('CommonStartMenu')
) | Where-Object { $_ -and (Test-Path -LiteralPath $_) } | Select-Object -Unique

try {
    $shell = New-Object -ComObject WScript.Shell
    foreach ($dir in $startMenuDirs) {
        foreach ($link in @(Get-ChildItem -LiteralPath $dir -Filter '*.lnk' -Recurse -File -ErrorAction SilentlyContinue)) {
            try {
                $shortcut = $shell.CreateShortcut($link.FullName)
                $target = [string]$shortcut.TargetPath
                $exe = ''
                if ($target -and ([System.IO.Path]::GetExtension($target) -ieq '.exe')) {
                    $exe = [System.IO.Path]::GetFileName($target)
                }
                Add-Entry -Source 'Atalho' -Name $link.BaseName -Executable $exe
            }
            catch {
                # Atalhos quebrados nao devem interromper o inventario.
            }
        }
    }
}
catch {
    Write-Warning 'Nao foi possivel examinar alguns atalhos do Menu Iniciar.'
}

# 3. Programas Win32 listados em Adicionar/Remover Programas.
$uninstallKeys = @(
    'HKCU:\Software\Microsoft\Windows\CurrentVersion\Uninstall\*',
    'HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall\*',
    'HKLM:\SOFTWARE\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall\*'
)
foreach ($registryKey in $uninstallKeys) {
    foreach ($item in @(Get-ItemProperty -Path $registryKey -ErrorAction SilentlyContinue)) {
        if (-not $item.DisplayName -or $item.SystemComponent -eq 1) { continue }
        $displayName = [string]$item.DisplayName
        if ($displayName -match '^Update for|^Security Update|^Hotfix|^KB[0-9]+') { continue }

        $exe = ''
        if ($item.DisplayIcon) {
            $icon = [string]$item.DisplayIcon
            $match = [regex]::Match($icon, '(?i)([^\\/",]+\.exe)(?=\s*[,"]|\s*$)')
            if ($match.Success) { $exe = $match.Groups[1].Value }
        }
        Add-Entry -Source 'Programas instalados' -Name $displayName -Executable $exe
    }
}

# Nao inclui caminhos completos, nomes de usuario, arquivos pessoais ou senhas.
$unique = @($records |
    Sort-Object -Property source, name, executable, app_id -Unique)

$report = [ordered]@{
    report_version = 1
    generated_at = (Get-Date).ToString('yyyy-MM-dd HH:mm:ss')
    note = 'Lista local para revisar; os itens nao foram automaticamente aprovados para controle remoto.'
    app_count = $unique.Count
    apps = $unique
}

$json = ConvertTo-Json -InputObject $report -Depth 5
[System.IO.File]::WriteAllText($output, $json, (New-Object System.Text.UTF8Encoding($false)))

Write-Host ''
Write-Host 'Inventario de programas concluido.' -ForegroundColor Green
Write-Host ("Registros encontrados: {0}" -f $unique.Count)
Write-Host ("Arquivo criado: {0}" -f $output)
Write-Host ''
Write-Host 'Abra e revise o arquivo antes de compartilha-lo.'
Write-Host 'Nenhum aplicativo foi aberto, instalado ou enviado pela rede.'
