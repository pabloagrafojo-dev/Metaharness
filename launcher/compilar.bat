@echo off
rem Compila AGRO.exe y lo deja en la carpeta del proyecto. Resultado en compilacion.log.
setlocal
cd /d "%~dp0"
set "LOG=%~dp0compilacion.log"
if exist "%USERPROFILE%\.cargo\bin\cargo.exe" set "PATH=%USERPROFILE%\.cargo\bin;%PATH%"

> "%LOG%" echo Compilacion de AGRO.exe, %date% %time%
>>"%LOG%" echo.
>>"%LOG%" echo == Herramientas
where cargo >>"%LOG%" 2>&1 || goto :no_cargo
cargo --version >>"%LOG%" 2>&1
rustc -vV >>"%LOG%" 2>&1
>>"%LOG%" echo.
>>"%LOG%" echo == WebView2
reg query "HKLM\SOFTWARE\WOW6432Node\Microsoft\EdgeUpdate\Clients\{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}" /v pv >>"%LOG%" 2>&1

>>"%LOG%" echo.
>>"%LOG%" echo == Pruebas
cargo test --release --color never >>"%LOG%" 2>&1 || goto :failed
>>"%LOG%" echo.
>>"%LOG%" echo == Compilacion
cargo build --release --color never >>"%LOG%" 2>&1 || goto :failed
rem Una ventana abierta bloquearia la copia del ejecutable.
taskkill /f /im AGRO.exe >nul 2>&1
timeout /t 1 /nobreak >nul
copy /y "target\release\agro.exe" "..\AGRO.exe" >>"%LOG%" 2>&1 || goto :failed
rem Con la cadena GNU, la vista web necesita WebView2Loader.dll junto al ejecutable.
set "LOADER="
for /d %%d in ("target\release\build\webview2-com-sys-*") do if exist "%%d\out\x64\WebView2Loader.dll" set "LOADER=%%d\out\x64\WebView2Loader.dll"
if defined LOADER copy /y "%LOADER%" "..\WebView2Loader.dll" >>"%LOG%" 2>&1 || goto :failed
>>"%LOG%" echo.
>>"%LOG%" echo RESULTADO: OK
rem Abre la aplicacion recien compilada para comprobarla.
start "" "..\AGRO.exe"
exit /b 0

:no_cargo
>>"%LOG%" echo No se encuentra cargo. Instala Rust desde https://rustup.rs
:failed
>>"%LOG%" echo.
>>"%LOG%" echo RESULTADO: FALLO
exit /b 1
