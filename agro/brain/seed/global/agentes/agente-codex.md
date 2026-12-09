---
id: agente-codex
tipo: agente
titulo: Codex
descripcion: Agente de OpenAI: segunda mirada para programar o revisar. Puede no estar todos los meses. Ficha y manual.
etiquetas: [agente, cuadrilla, codex]
enlaces: [proc-ciclo-de-obra, skill-orquestar-agentes, skill-crear-skills, skill-usar-mcp, herr-encargar-a-otra-cuadrilla, skill-oficio-de-cuadrilla, proc-repartir-el-trabajo, proc-cuando-se-acaba-el-credito, proc-aprender-de-cada-encargo]
estado: validada
autor: semilla
fuente: https://developers.openai.com/codex/noninteractive
creada: 2026-12-09
---
## Ficha
- **Especialidades:** programar, revisar. **Nivel:** 4/5. **Coste:** suscripción de ChatGPT del usuario, **que puede no renovarse**: compruébalo con `revisar_equipo` al empezar cada proyecto y no lo hagas imprescindible.
- **Para qué:** segunda opinión sobre lo que escribió Claude Code, tareas acotadas por lotes.
- **Conexión:** `codex exec` con el encargo por la entrada estándar.
- **Papel en el ciclo:** revisor de reserva cuando Antigravity no tiene cupo, o segunda opinión (`proc-ciclo-de-obra`).

## Manual
Codex es el agente de programación de OpenAI. AGRO lo usa con `delegar` (cuadrilla «Codex»). Comprobado el 2026-12-09; si `codex exec --help` dice otra cosa, manda la ayuda.

## Llamada sin ventana
- `codex exec "encargo"`: el encargo va como argumento (ojo: `-p` en Codex elige un perfil, no es el encargo).
- `-C <carpeta>` fija el directorio de trabajo.
- Por defecto corre en **solo lectura**. Para editar: `--sandbox workspace-write`. `danger-full-access` solo con permiso explícito del usuario y nunca por iniciativa propia.
- `--full-auto` está retirado (según la versión avisa o falla): usa `--sandbox workspace-write`.
- `--json` saca eventos JSON línea a línea; `-o <archivo>` (`--output-last-message`) guarda el mensaje final; `--output-schema <schema.json>` fuerza una respuesta estructurada (los objetos del esquema necesitan `additionalProperties: false`).
- El progreso sale por la salida de errores y el resultado por la estándar.
- Seguir una sesión: `codex exec resume --last "…"` o `codex exec resume <id>`; hereda carpeta y sandbox.
- Revisar cambios: `codex exec review --uncommitted` o `--base main`.

## Configuración
- `~/.codex/config.toml` (usuario) y `.codex/config.toml` en el proyecto (solo si el proyecto es de confianza). Claves útiles: `approval_policy`, `sandbox_mode`, `[sandbox_workspace_write] network_access = true` (la red viene cerrada), perfiles `[profiles.<nombre>]`.
- Cambios de una sola ejecución: `-c clave=valor` (el valor es TOML).
- AGRO traduce sus modos: Solo lectura → `read-only`; el resto → `workspace-write`.

## Instrucciones, skills y MCP
- `AGENTS.md`: reglas del proyecto; se juntan de `~/.codex/AGENTS.md`, la raíz del repositorio y la carpeta actual. Corto: lo que se repite en cada revisión.
- Skills: carpetas con `SKILL.md` en `.agents/skills` (de la carpeta actual hacia la raíz del repositorio) o en las del usuario. Se mencionan con `$nombre` o `/skills`.
- MCP: sección `[mcp_servers.<nombre>]` en `config.toml` o `codex mcp …`.

## Cuándo usarlo
- Segunda opinión: revisa lo que hizo otro con `--sandbox read-only`.
- Tareas acotadas y repetibles por lotes, con salida estructurada.
- No le encargues algo que necesite preguntar al usuario a mitad: en `exec` no puede preguntar; dale todo en el encargo.
