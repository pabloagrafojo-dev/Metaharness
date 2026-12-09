---
id: proc-actualizar-manuales
tipo: proceso
titulo: Actualizar los manuales de las herramientas
descripcion: Cómo mantener al día las skills de las cuadrillas y aplicaciones (Claude Code, Codex, Hermes, Antigravity, MCP, Resolve, Blender) sin inventar nada.
etiquetas: [manuales, mantenimiento, skills]
enlaces: [skill-orquestar-agentes, skill-crear-skills, agente-claude-code, agente-codex, agente-hermes, agente-antigravity, skill-usar-mcp, skill-davinci-resolve, skill-blender]
estado: validada
autor: semilla
fuente: 
creada: 2026-12-09
---
Las herramientas cambian cada pocas semanas. Un manual viejo hace que AGRO use opciones que ya no existen. La plantilla de máquina «Actualizar manuales» hace esto mismo; programada una vez por semana, lo mantiene solo.

1. **Primero lo instalado.** Para cada cuadrilla, la ayuda del programa del PC (`claude --help`, `codex exec --help`, `hermes chat --help`, `agy --help`) manda sobre cualquier web. Agentes ya la comprueba; si una opción que usa AGRO desaparece, la cuadrilla sale como incompatible.
2. **Luego la fuente oficial.** Lee con `web_fetch` la página que cita la skill en `fuente`. Solo fuentes oficiales: documentación del fabricante y notas de versión. Blogs y foros, solo como pista para buscar en la oficial.
3. **Compara.** Apunta qué cambió: opciones nuevas, retiradas o renombradas, rutas, versiones, límites. Si nada cambió, no toques la página.
4. **Propón, no impongas.** Enseña al usuario qué cambia en cada skill, con la fuente y la fecha, y actualiza las páginas solo con su visto bueno (en la máquina, el paso de revisión). Si afecta a cómo AGRO llama a una cuadrilla (las opciones de `agro/harnesses/crews.py`), anótalo como duda: eso es código y lo decide el usuario.
5. **Fecha.** Cada skill dice en su descripción cuándo se comprobó; actualízala al validarla.
6. **Aplicaciones nuevas.** Cuando el usuario instale DaVinci Resolve o Blender, apunta versión, edición y ruta, y repasa su skill con lo que haya de verdad en su PC.
