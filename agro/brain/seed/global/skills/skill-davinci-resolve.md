---
id: skill-davinci-resolve
tipo: skill
titulo: Manejar DaVinci Resolve
descripcion: Cómo controlar DaVinci Resolve desde AGRO o una cuadrilla (servidor MCP nativo, API de scripting) y qué permite cada edición. Comprobado el 2026-12-09 con Resolve 21.1; el usuario aún no lo tiene instalado.
etiquetas: [aplicacion, video, davinci-resolve, mcp, manual]
enlaces: [skill-usar-mcp, skill-orquestar-agentes, proc-actualizar-manuales]
estado: validada
autor: semilla
fuente: https://www.blackmagicdesign.com/support/content/readme/baf7c071c0524fbf8ccc961925c9f443
creada: 2026-12-09
---
**Estado**: antes de usarlo, comprueba si está instalado. Si lo está y el cerebro no lo sabe, lo primero es apuntar en el cerebro qué edición tiene (gratuita o Studio) y qué versión, y repasar esta skill con `proc-actualizar-manuales`.

## Lo que cambia según la edición (Resolve 21.1, septiembre de 2026)
- **Studio (de pago)**: trae un **servidor MCP nativo** para asistentes de IA. Se configura en Archivo › Setup AI Assistants; Blackmagic nombra Claude, Claude Code y Codex como clientes. También permite scripting externo en Python (Preferencias › General › External scripting using › Local).
- **Gratuita**: desde la 21.1 el scripting en Python pasó a Studio y un programa externo no puede conectarse a Resolve. Queda la consola interna y los scripts Lua del menú Workspace › Scripts. No hay servidor MCP nativo.
- Consecuencia: con la gratuita, AGRO no puede controlar Resolve por API. Dilo así si el usuario lo pide; no prometas automatizarlo.

## Con Studio: cómo trabajar
1. El usuario activa el servidor en Archivo › Setup AI Assistants y aprueba la conexión del cliente.
2. Conéctalo a una cuadrilla compatible (Claude Code o Codex) o, si expone un comando stdio, a AGRO en Conectores.
3. Primera orden siempre de lectura: describir el proyecto abierto, sus líneas de tiempo y la cola de render.
4. Trabaja sobre una copia o un proyecto de prueba hasta que el usuario dé por buena la forma de trabajar.
5. Antes de render o de borrar clips, confirma con el usuario: son acciones caras o irreversibles.

## API de scripting (Studio)
- Python de 64 bits; módulo `DaVinciResolveScript`, `resolve = dvr.scriptapp("Resolve")` (con la gratuita devuelve `None`).
- Variables en Windows: `RESOLVE_SCRIPT_API=%PROGRAMDATA%\Blackmagic Design\DaVinci Resolve\Support\Developer\Scripting`, `RESOLVE_SCRIPT_LIB=C:\Program Files\Blackmagic Design\DaVinci Resolve\fusionscript.dll` y `PYTHONPATH` con `%RESOLVE_SCRIPT_API%\Modules\`.
- Resolve tiene que estar abierto. La documentación oficial de la API se instala con la aplicación, en la carpeta `Developer\Scripting`: es la fuente que manda.
- Jerarquía: Resolve › ProjectManager › Project › MediaPool / Timeline › RenderJobs.

## Ideas de encargos útiles
- Organizar el material importado en bins por fecha o cámara.
- Montar un primer corte a partir de marcadores o de una transcripción.
- Preparar y lanzar la cola de render con un preset.
