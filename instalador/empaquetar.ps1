<#
.SYNOPSIS
    Prepara el paquete de una versión de Metaharness (Metaharness-win64.zip) para publicarlo en GitHub Releases.
.DESCRIPTION
    Toma los archivos versionados en git (HEAD) y les añade AGRO.exe y WebView2Loader.dll compilados con
    launcher\compilar.bat. No incluye datos, registros ni compilaciones intermedias.
#>
$ErrorActionPreference = "Stop"
$raiz = Split-Path -Parent $PSScriptRoot
Push-Location $raiz
try {
    if (-not (Test-Path "AGRO.exe")) { throw "Falta AGRO.exe: ejecuta antes launcher\compilar.bat." }
    $salida = Join-Path $raiz "dist"
    New-Item -ItemType Directory -Force -Path $salida | Out-Null
    $paquete = Join-Path $salida "Metaharness-win64.zip"
    if (Test-Path $paquete) { Remove-Item $paquete }
    git archive --format=zip -o $paquete HEAD
    if ($LASTEXITCODE -ne 0) { throw "git archive falló." }
    $extra = @("AGRO.exe") + @(Get-ChildItem "WebView2Loader.dll" -ErrorAction SilentlyContinue | ForEach-Object Name)
    Compress-Archive -Path $extra -DestinationPath $paquete -Update
    $huella = (Get-FileHash $paquete -Algorithm SHA256).Hash
    Set-Content -Path "$paquete.sha256" -Value "$huella  Metaharness-win64.zip" -Encoding ascii
    Write-Host "Paquete listo: $paquete"
    Write-Host "SHA-256: $huella"
} finally { Pop-Location }
