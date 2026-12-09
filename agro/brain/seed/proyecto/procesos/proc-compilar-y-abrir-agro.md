---
id: proc-compilar-y-abrir-agro
tipo: proceso
titulo: Compilar y abrir AGRO
descripcion: Cómo se compila la ventana nativa, cómo se prueban los cambios y dónde mirar si falla.
etiquetas: [agro, compilar]
enlaces: [arq-estructura-de-agro]
estado: validada
autor: semilla
fuente: 
creada: 2026-12-09
---
- Cambios en Python o en `ui/`: basta con cerrar y abrir `AGRO.exe`.
- Cambios en `launcher/` (Rust): ejecutar `launcher\compilar.bat`. Pasa las pruebas, compila en release, copia `AGRO.exe` y `WebView2Loader.dll` a la raíz del proyecto y abre la app. El resultado queda en `launcher\compilacion.log`.
- Sin `WebView2Loader.dll` junto al exe, la ventana no arranca (toolchain GNU).
- Pruebas del núcleo: `pytest` y `ruff check` desde la raíz.
- Si no abre: mirar `data/aplicacion.log` (ventana) y `data/servidor.log` (núcleo).
