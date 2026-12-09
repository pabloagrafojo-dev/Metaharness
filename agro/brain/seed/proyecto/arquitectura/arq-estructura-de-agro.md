---
id: arq-estructura-de-agro
tipo: arquitectura
titulo: Estructura de AGRO
descripcion: Qué hace cada parte del programa y dónde vive. Leer antes de tocar código de AGRO.
etiquetas: [agro]
enlaces: [proc-compilar-y-abrir-agro, con-motor-local-qwen4, global/pref-codigo-claro-y-humano]
estado: validada
autor: semilla
fuente: 
creada: 2026-12-09
---
Aplicación de escritorio para Windows. Tres piezas:

1. **Ventana nativa** (`launcher/`, Rust con tao y wry sobre WebView2). Arranca el servidor de Python, muestra la interfaz y, al cerrarse, lo para todo. Una sola instancia. Registro en `data/aplicacion.log`.
2. **Núcleo** (`agro/`, Python solo con la biblioteca estándar), servidor HTTP en 127.0.0.1:
   - `app/` servidor y configuración; `engine/` motor local (catálogo GGUF, planificador, llama-server con Job Object); `agent/` asistente con funciones; `tools/` funciones; `policy/` permisos y auditoría; `brain/` cerebro; `flows/` flujos; `workspace/` límites de la carpeta del proyecto.
3. **Interfaz** (`ui/`): HTML, CSS y JavaScript sin dependencias; parte del prototipo del usuario.

La documentación manda: `docs/ARQUITECTURA.md`, `docs/DECISIONES.md`, `docs/specs/`, `TAREAS.md` y `ESTADO.md` (la realidad verificada). Las reglas de trabajo están en `AGENTS.md` y `CONVENCIONES.md`.
