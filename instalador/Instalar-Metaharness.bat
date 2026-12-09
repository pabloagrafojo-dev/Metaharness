@echo off
rem Instala Metaharness: abre el instalador de PowerShell que está junto a este archivo.
setlocal
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0instalar-metaharness.ps1" %*
if errorlevel 1 (
  echo.
  echo La instalacion no ha terminado. El detalle esta en %TEMP%\metaharness-instalador.log
)
pause
