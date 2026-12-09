---
id: agente-antigravity
tipo: agente
titulo: Antigravity
descripcion: Agente de Google con Gemini 4 Neon: audita y programa muy bien. Primer revisor del ciclo; cupo pequeño. Ficha y manual.
etiquetas: [agente, cuadrilla, antigravity]
enlaces: [proc-ciclo-de-obra, skill-orquestar-agentes, skill-crear-skills, skill-usar-mcp, skill-oficio-de-cuadrilla, proc-repartir-el-trabajo, proc-cuando-se-acaba-el-credito, proc-aprender-de-cada-encargo]
estado: validada
autor: semilla
fuente: https://antigravity.google/docs/cli/reference
creada: 2026-12-09
---
## Ficha
- **Especialidades:** revisar, programar, planificar, navegador, investigar. **Nivel:** 5/5. **Coste:** suscripción pequeña del usuario: se usa menos que Claude. Reservado para lo que importa.
- **Modelo:** Gemini 4 Neon (`--model gemini-4-neon-high`; hay también `-low`, `-medium` y `-xhigh`, según `agy models`), muy bueno auditando y programando. Tiene niveles de razonamiento (`--effort low|medium|high|xhigh`) y un modo Orchestrator (Neon planifica, Hydrogen ejecuta) que solo está en la app.
- **Al programar:** en última instancia y para cosas específicas (detrás de Claude Code y AGRO), por su cupo.
- **Papel en el ciclo:** primer revisor de lo que construye Claude Code (`proc-ciclo-de-obra`): audita en Solo lectura y entrega hallazgos con propuesta. Si se queda sin cupo, revisa Codex (ChatGPT). Nunca revisa lo suyo.
- **Conexión:** `agy -p "encargo" --mode plan` (revisar) o `--mode accept-edits`. Antes hay que haber iniciado sesión una vez a mano con `agy`. En Windows se cuelga si la entrada sigue abierta: AGRO la cierra. AGRO lo busca en el PATH y dentro de la app de Antigravity.

- **Comprobado en el PC (versión 1.5.27):** responde en unos 5 s. En `--mode plan` no puede ejecutar órdenes (ni `git diff`): AGRO le pasa los cambios dentro del encargo. `agy usage` enseña el cupo que queda.

## Manual
Antigravity es la plataforma de agentes de Google: la app Antigravity 2.0, el IDE y la CLI comparten el mismo motor. La CLI sustituye a Gemini CLI. Funciona con modelos Gemini y admite otros. Comprobado el 2026-12-09; `agy --help` manda.

## Llamada sin ventana (CLI)
- Ejecutable `agy`. `agy -p "encargo"` (también `--print` o `--prompt`) ejecuta una vez y saca la respuesta.
- `--output-format text | json | stream-json`, `--json-schema` para salida estructurada, `--print-timeout` para limitar el tiempo.
- Modos: `--mode accept-edits | auto | plan` (`auto` exige el sandbox de terminal). `--sandbox` corre en sandbox. `--dangerously-skip-permissions` lo aprueba todo: nunca sin permiso explícito del usuario.
- Por defecto (`request-review`) pregunta antes de escribir, ejecutar órdenes o usar la web.
- Configuración de la CLI: `~/.gemini/antigravity-cli/settings.json`.

## Personalización
- Por proyecto en `.agents/`: `rules/*.md`, `AGENTS.md` o `GEMINI.md`, `skills/<nombre>/SKILL.md`, `agents/<nombre>.md`, `hooks.json`, `mcp_config.json`.
- Para todos los proyectos en `~/.gemini/config/` (mismas carpetas) y `~/.gemini/AGENTS.md`.
- Las skills usan el mismo formato `SKILL.md` que Claude Code y Codex. Lee un nivel de profundidad: cada skill directamente dentro de `skills/`.
- MCP: `agy mcp add | remove | list | enable | disable` o el panel `/mcp`.

## Cuándo usarlo
- Trabajo que pide navegador o revisar planes y pruebas como artefactos (planes, diffs, capturas, grabaciones).
- Proyectos del ecosistema Google o cuando el usuario quiera Gemini.
