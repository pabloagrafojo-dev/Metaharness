<#
.SYNOPSIS
    Instala Metaharness en Windows y lo deja listo para usar.

.DESCRIPTION
    Paso a paso, preguntando antes de descargar nada:
      1. uv y Python 3.12 (el servidor de Metaharness no necesita nada más).
      2. Microsoft Edge WebView2, para la ventana.
      3. Metaharness en %LOCALAPPDATA%\Programs\Metaharness (de la última versión publicada o de una carpeta local).
      4. llama.cpp, la versión que corresponde a tu tarjeta (CUDA si tienes una NVIDIA).
      5. Un modelo de Hugging Face, de los que caben en tu equipo.
      6. Tu nombre, la configuración del motor y los accesos directos del escritorio y del menú Inicio.
    Todo se descarga de las fuentes oficiales por HTTPS. Si vuelves a ejecutarlo, actualiza el programa y conserva
    tus datos.

.PARAMETER Origen
    Instala desde una carpeta local con el código y AGRO.exe compilado, en lugar de descargar la última versión.
.PARAMETER DatosDe
    Carpeta data de otra instalación: trae sus ajustes y conversaciones (nunca registros, cachés ni llaves).
.PARAMETER Destino
    Dónde se instala. Por defecto, %LOCALAPPDATA%\Programs\Metaharness.
.PARAMETER Nombre
    Cómo quieres que te llame AGRO.
.PARAMETER SinMotor
    No instala llama.cpp ni modelos (para usar solo modelos por API, o si ya los tienes).
.PARAMETER Silencioso
    Acepta las opciones por defecto sin preguntar.
#>
[CmdletBinding()]
param(
    [string]$Origen = "",
    [string]$DatosDe = "",
    [string]$Destino = (Join-Path $env:LOCALAPPDATA "Programs\Metaharness"),
    [string]$Nombre = "",
    [switch]$SinMotor,
    [switch]$Silencioso
)

$ErrorActionPreference = "Stop"
$ProgressPreference = "SilentlyContinue"          # Invoke-WebRequest va mucho más rápido sin barra
[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12

$Repo = "pabloagrafojo-dev/Metaharness"
$Paquete = "Metaharness-win64.zip"
$UvDir = Join-Path $env:USERPROFILE ".local\bin"
$LlamaDir = Join-Path $env:USERPROFILE "llama.cpp"
$Temporal = Join-Path $env:TEMP "metaharness-instalador"
$Registro = Join-Path $env:TEMP "metaharness-instalador.log"

function Paso([string]$texto) { Write-Host ""; Write-Host "== $texto" -ForegroundColor Cyan; Add-Content $Registro "== $texto" }
function Info([string]$texto) { Write-Host "   $texto"; Add-Content $Registro $texto }
function Aviso([string]$texto) { Write-Host "   $texto" -ForegroundColor Yellow; Add-Content $Registro "AVISO $texto" }

function Preguntar([string]$pregunta, [string]$porDefecto = "s") {
    if ($Silencioso) { return $porDefecto -eq "s" }
    $opciones = if ($porDefecto -eq "s") { "[S/n]" } else { "[s/N]" }
    $respuesta = Read-Host "   $pregunta $opciones"
    if ([string]::IsNullOrWhiteSpace($respuesta)) { $respuesta = $porDefecto }
    return $respuesta.Trim().ToLower().StartsWith("s")
}

function Descargar([string]$url, [string]$archivo) {
    Info "Descargando $url"
    Invoke-WebRequest -Uri $url -OutFile $archivo -UseBasicParsing -Headers @{ "User-Agent" = "Metaharness-instalador" }
}

function Ultima-Version([string]$repositorio) {
    $url = "https://api.github.com/repos/$repositorio/releases/latest"
    return Invoke-RestMethod -Uri $url -UseBasicParsing -Headers @{ "User-Agent" = "Metaharness-instalador" }
}

# ---------------------------------------------------------------------------------------------------------------
Write-Host ""
Write-Host "  Metaharness · instalador" -ForegroundColor Green
Write-Host "  Instala en: $Destino"
Write-Host "  Registro:   $Registro"
Set-Content $Registro "Instalación de Metaharness, $(Get-Date -Format s)"

if (-not [Environment]::Is64BitOperatingSystem) { throw "Metaharness necesita Windows de 64 bits." }
New-Item -ItemType Directory -Force -Path $Temporal | Out-Null

# 1. uv y Python ------------------------------------------------------------------------------------------------
Paso "uv y Python 3.12"
$uv = (Get-Command uv -ErrorAction SilentlyContinue).Source
if (-not $uv -and (Test-Path (Join-Path $UvDir "uv.exe"))) { $uv = Join-Path $UvDir "uv.exe" }
if (-not $uv) {
    if (-not (Preguntar "No está uv (gestor de Python de Astral). ¿Lo descargo de GitHub?")) { throw "Sin uv no se puede seguir." }
    $zip = Join-Path $Temporal "uv.zip"
    Descargar "https://github.com/astral-sh/uv/releases/latest/download/uv-x86_64-pc-windows-msvc.zip" $zip
    New-Item -ItemType Directory -Force -Path $UvDir | Out-Null
    Expand-Archive -Path $zip -DestinationPath $UvDir -Force
    $uv = Join-Path $UvDir "uv.exe"
    $rutaUsuario = [Environment]::GetEnvironmentVariable("Path", "User")
    if ($rutaUsuario -notlike "*$UvDir*") { [Environment]::SetEnvironmentVariable("Path", "$rutaUsuario;$UvDir", "User") }
}
Info "uv: $uv"
& $uv python install 3.12
if ($LASTEXITCODE -ne 0) { throw "uv no pudo instalar Python 3.12." }
$python = (& $uv python find 3.12).Trim()
if (-not (Test-Path $python)) { throw "No se encontró Python 3.12 después de instalarlo." }
Info "Python: $python"

# 2. WebView2 ---------------------------------------------------------------------------------------------------
Paso "Microsoft Edge WebView2"
$claveWebView = "{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}"
$hayWebView = @(
    "HKLM:\SOFTWARE\WOW6432Node\Microsoft\EdgeUpdate\Clients\$claveWebView",
    "HKLM:\SOFTWARE\Microsoft\EdgeUpdate\Clients\$claveWebView",
    "HKCU:\SOFTWARE\Microsoft\EdgeUpdate\Clients\$claveWebView"
) | Where-Object { (Test-Path $_) -and (Get-ItemProperty $_ -ErrorAction SilentlyContinue).pv } | Select-Object -First 1
if ($hayWebView) {
    Info "Ya está instalado."
} elseif (Preguntar "Falta WebView2 (lo usa la ventana de Metaharness). ¿Lo instalo desde Microsoft?") {
    $bootstrap = Join-Path $Temporal "MicrosoftEdgeWebview2Setup.exe"
    Descargar "https://go.microsoft.com/fwlink/p/?LinkId=2124703" $bootstrap
    Start-Process -FilePath $bootstrap -ArgumentList "/silent", "/install" -Wait
} else {
    Aviso "Sin WebView2 la ventana no abrirá."
}

# 3. Metaharness ------------------------------------------------------------------------------------------------
Paso "Metaharness"
New-Item -ItemType Directory -Force -Path $Destino | Out-Null
if ($Origen) {
    $Origen = (Resolve-Path $Origen).Path.TrimEnd('\')        # robocopy toma \" final como comilla escapada
    if (-not (Test-Path (Join-Path $Origen "AGRO.exe"))) { throw "En $Origen falta AGRO.exe: compílalo antes con launcher\compilar.bat." }
    Info "Copiando desde $Origen (sin datos, registros, pruebas ni compilaciones)"
    $fuera = @(".git", "data", "launcher", ".venv", ".ruff_cache", ".pytest_cache", "__pycache__", "tests", "flujos")
    robocopy $Origen $Destino /E /NFL /NDL /NJH /NJS /NP /XD $fuera /XF *.log *.pyc uv.lock | Out-Null
    if ($LASTEXITCODE -ge 8) { throw "robocopy falló copiando Metaharness (código $LASTEXITCODE)." }
} else {
    $zip = Join-Path $Temporal $Paquete
    Descargar "https://github.com/$Repo/releases/latest/download/$Paquete" $zip
    $extraido = Join-Path $Temporal "metaharness"
    if (Test-Path $extraido) { Remove-Item -Recurse -Force $extraido }
    Expand-Archive -Path $zip -DestinationPath $extraido -Force
    robocopy $extraido $Destino /E /NFL /NDL /NJH /NJS /NP | Out-Null     # data\ no viene en el paquete: se conserva
    if ($LASTEXITCODE -ge 8) { throw "No se pudo copiar Metaharness (código $LASTEXITCODE)." }
}
$AgroExe = Join-Path $Destino "AGRO.exe"
if (-not (Test-Path $AgroExe)) { throw "La instalación no tiene AGRO.exe." }
Info "Instalado en $Destino"

function Instalar-Paso([string[]]$argumentos) {
    Push-Location $Destino
    try {
        # El progreso se enseña según llega; la última línea (JSON) es el resultado
        $lineas = @(& $python -B -m agro.app.instalar @argumentos | ForEach-Object {
            if ($_ -notmatch '^\{') { Write-Host "   $_" }
            $_
        })
        if ($LASTEXITCODE -ne 0) { throw "Falló: agro.app.instalar $($argumentos -join ' ')" }
        return ($lineas | Select-Object -Last 1)
    } finally { Pop-Location }
}

if ($DatosDe) {
    Paso "Tus datos"
    $traido = Instalar-Paso @("migrar", (Resolve-Path $DatosDe).Path.TrimEnd('\')) | ConvertFrom-Json
    Info "Traído: $($traido.traido -join ', ')"
}

# 4 y 5. Motor y modelo -----------------------------------------------------------------------------------------
$servidor = ""
$modelo = ""
$motorGuardado = Join-Path $Destino "data\motor.json"
if (Test-Path $motorGuardado) {
    $guardado = Get-Content $motorGuardado -Raw | ConvertFrom-Json
    if ($guardado.server -and (Test-Path $guardado.server)) { $servidor = $guardado.server }
    if ($guardado.model -and (Test-Path $guardado.model)) { $modelo = $guardado.model }
}
if (-not $servidor -and (Test-Path (Join-Path $LlamaDir "llama-server.exe"))) { $servidor = Join-Path $LlamaDir "llama-server.exe" }

if (-not $SinMotor) {
    Paso "Motor local (llama.cpp)"
    $nvidia = (Get-Command nvidia-smi -ErrorAction SilentlyContinue).Source
    if ($servidor) {
        Info "Ya tienes llama.cpp: $servidor"
    } elseif (-not $nvidia) {
        Aviso "No hay GPU NVIDIA: el motor local de Metaharness la necesita. Podrás usar modelos por API (Ajustes > Modelos por API)."
    } elseif (Preguntar "¿Descargo la última versión de llama.cpp para tu tarjeta?") {
        $cudaDriver = [double]((& nvidia-smi | Select-String "CUDA Version:\s*([\d.]+)").Matches[0].Groups[1].Value)
        $version = Ultima-Version "ggml-org/llama.cpp"
        $cudas = $version.assets | Where-Object { $_.name -match "^llama-.*-bin-win-cuda-([\d.]+)-x64\.zip$" } |
            ForEach-Object { [pscustomobject]@{ Asset = $_; Cuda = [double]([regex]::Match($_.name, "cuda-([\d]+\.[\d]+)").Groups[1].Value) } } |
            Where-Object { $_.Cuda -le $cudaDriver } | Sort-Object Cuda -Descending
        if (-not $cudas) { throw "No hay una versión de llama.cpp para tu controlador (CUDA $cudaDriver). Actualiza el controlador de NVIDIA." }
        $elegida = $cudas[0]
        $runtime = $version.assets | Where-Object { $_.name -like "cudart-llama-bin-win-cuda-$($elegida.Cuda.ToString('0.0', [cultureinfo]::InvariantCulture))*-x64.zip" } | Select-Object -First 1
        New-Item -ItemType Directory -Force -Path $LlamaDir | Out-Null
        foreach ($asset in @($elegida.Asset, $runtime) | Where-Object { $_ }) {
            $zip = Join-Path $Temporal $asset.name
            Descargar $asset.browser_download_url $zip
            Expand-Archive -Path $zip -DestinationPath $LlamaDir -Force
        }
        $servidor = (Get-ChildItem $LlamaDir -Recurse -Filter llama-server.exe | Select-Object -First 1).FullName
        if (-not $servidor) { throw "El paquete de llama.cpp no trae llama-server.exe." }
        Info "llama.cpp $($version.tag_name) (CUDA $($elegida.Cuda)) en $LlamaDir"
    }

    Paso "Modelo"
    if ($modelo) {
        Info "Ya tienes modelo: $modelo"
    } elseif ($nvidia -or $servidor) {
        $propuesta = Instalar-Paso @("proponer") | ConvertFrom-Json
        Info ("Tu equipo: {0:N0} MiB de VRAM y {1:N0} MiB de RAM." -f $propuesta.vram_mib, $propuesta.ram_mib)
        $modelos = @($propuesta.modelos)
        if ($modelos.Count -eq 0) {
            Aviso "No he podido consultar los modelos en Hugging Face. Podrás descargar uno desde Ajustes > Motor."
        } else {
            for ($i = 0; $i -lt $modelos.Count; $i++) {
                $m = $modelos[$i]
                $marca = if ($m.recommended) { " (recomendado)" } elseif (-not $m.fits) { " (no cabe bien en tu equipo)" } else { "" }
                Write-Host ("   {0}. {1} · {2} GiB{3}" -f ($i + 1), $m.label, $m.gib, $marca)
            }
            Write-Host "   0. Ninguno por ahora"
            $porDefecto = [array]::IndexOf($modelos, ($modelos | Where-Object { $_.recommended } | Select-Object -First 1)) + 1
            $eleccion = if ($Silencioso) { "$porDefecto" } else { Read-Host "   ¿Cuál descargo? [$porDefecto]" }
            if ([string]::IsNullOrWhiteSpace($eleccion)) { $eleccion = "$porDefecto" }
            $indice = [int]$eleccion - 1
            if ($indice -ge 0 -and $indice -lt $modelos.Count) {
                $m = $modelos[$indice]
                Info "Descargando $($m.label) de $($m.repo) (se puede reanudar si se corta: vuelve a ejecutar el instalador)"
                $hecho = Instalar-Paso @("descargar", $m.repo, $m.folder, "--vision", $m.vision) | ConvertFrom-Json
                $modelo = $hecho.modelo
            }
        }
    }
}

# 6. Configuración y accesos directos ---------------------------------------------------------------------------
Paso "Configuración"
if (-not $Nombre -and -not $Silencioso) { $Nombre = Read-Host "   ¿Cómo quieres que te llame AGRO? (Intro para dejarlo sin nombre)" }
$argumentos = @("configurar")
if ($Nombre) { $argumentos += @("--nombre", $Nombre) }
if ($servidor) { $argumentos += @("--servidor", $servidor) }
if ($modelo) { $argumentos += @("--modelo", $modelo) }
$final = Instalar-Paso $argumentos | ConvertFrom-Json
Info "Usuario: $(if ($final.nombre) { $final.nombre } else { '(sin nombre)' }) · Motor: $(if ($final.servidor) { $final.servidor } else { '(sin configurar)' }) · Modelo: $(if ($final.modelo) { $final.modelo } else { '(sin modelo)' })"

Paso "Accesos directos"
$shell = New-Object -ComObject WScript.Shell
$sitios = @([Environment]::GetFolderPath("Desktop"), (Join-Path ([Environment]::GetFolderPath("Programs")) ""))
foreach ($sitio in $sitios) {
    $acceso = $shell.CreateShortcut((Join-Path $sitio "Metaharness.lnk"))
    $acceso.TargetPath = $AgroExe
    $acceso.WorkingDirectory = $Destino
    $acceso.IconLocation = "$AgroExe,0"
    $acceso.Description = "Metaharness: tu taller de software con AGRO"
    $acceso.Save()
    Info "Acceso directo en $sitio"
}

Remove-Item -Recurse -Force $Temporal -ErrorAction SilentlyContinue
Write-Host ""
Write-Host "  Metaharness está listo. Ábrelo con el icono del escritorio." -ForegroundColor Green
if (-not $Silencioso) { if (Preguntar "¿Lo abro ahora?") { Start-Process -FilePath $AgroExe -WorkingDirectory $Destino } }
