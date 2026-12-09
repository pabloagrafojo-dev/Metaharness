---
id: agente-claude-code
tipo: agente
titulo: Claude Code
descripcion: El que más razona del equipo: planifica, escribe el código difícil y revisa. Cómo conectarse, ficha y manual.
etiquetas: [agente, cuadrilla, claude-code]
enlaces: [proc-ciclo-de-obra, skill-orquestar-agentes, skill-crear-skills, skill-usar-mcp, herr-encargar-a-otra-cuadrilla, skill-oficio-de-cuadrilla, proc-repartir-el-trabajo, proc-cuando-se-acaba-el-credito, proc-aprender-de-cada-encargo]
estado: validada
autor: semilla
fuente: https://code.claude.com/docs/en/headless
creada: 2026-12-09
---
## Ficha
- **Especialidades:** planificar, programar, revisar, documentar. **Nivel:** 5/5. **Coste:** suscripción del usuario (se puede usar mucho).
- **Para qué:** las tareas de peso que piden la IA más inteligente: planes, arquitectura, depurar algo difícil, cambios grandes. Lo de rutina va a AGRO en local.
- **Conexión:** `claude -p` sin ventana; AGRO lo busca en el PATH, en `~/.local/bin` y dentro de la app de escritorio de Claude. Si no está, se instala su programa de consola (con permiso del usuario).
- **Sin crédito:** su trabajo pasa a la siguiente cuadrilla de la especialidad o a AGRO en local (`proc-cuando-se-acaba-el-credito`).
- **Papel en el ciclo:** constructor de las tareas de peso. Lo revisa otra (Antigravity primero) y AGRO; las correcciones vuelven a él (`proc-ciclo-de-obra`).

## Manual
Claude Code es el agente de programación de Anthropic. AGRO lo usa con `delegar` (cuadrilla «Claude Code»). Manual comprobado el 2026-12-09 en la documentación oficial; si la ayuda instalada (`claude --help`) dice otra cosa, manda la ayuda.

## Llamada sin ventana
- `claude -p "encargo"` ejecuta una vez y termina. También lee el encargo por la entrada estándar (tope de 10 MB; para más, pásale la ruta de un archivo).
- Código de salida 0 si fue bien y distinto de 0 si falló.
- `--output-format text | json | stream-json`. Con `json` la respuesta trae `result`, `session_id` y el coste estimado. Con `--json-schema` la respuesta estructurada llega en `structured_output` (compruébalo antes de usarlo: puede faltar).
- `--append-system-prompt "…"` añade instrucciones sin quitar las suyas.
- `--bare` arranca sin cargar hooks, skills, MCP, memoria ni CLAUDE.md: más rápido y predecible. Lo que necesite se le pasa con `--mcp-config`, `--agents`, `--settings` o `--append-system-prompt-file`. En modo `--bare` no usa la sesión iniciada: hace falta `ANTHROPIC_API_KEY`.
- Sin `--bare`, carga los hooks y servidores MCP del proyecto aunque nunca se haya confiado en la carpeta: úsalo solo en proyectos del usuario.

## Permisos
- `--permission-mode` con `default`, `plan` (solo planifica), `acceptEdits` (edita sin preguntar; las órdenes de consola siguen necesitando permiso), `auto` (un clasificador revisa cada acción) o `dontAsk` (deniega todo lo que preguntaría).
- `--allowedTools "Read,Edit,Bash(git diff *)"` aprueba herramientas concretas. El espacio antes del `*` importa.
- Sin nadie que conteste, una llamada que necesita permiso se deniega; `--permission-prompts none` lo hace explícito.
- AGRO traduce sus modos: Solo lectura → `plan`, Preguntar → `manual`, Aceptar ediciones → `acceptEdits`, Automático → `auto` (un clasificador revisa cada acción: así puede pasar las pruebas). Comprobado con la versión 2.1.340.

## Sesiones
- Cada `claude -p` empieza de cero. Para seguir: `--continue` (la última) o `--resume <session_id>` (sácalo del JSON).
- Parar: SIGINT termina el turno limpio; SIGTERM sale con código 143 sin cerrar el turno.

## Skills, subagentes y memoria
- Skills: `~/.claude/skills/<nombre>/SKILL.md` (todas las carpetas) o `.claude/skills/<nombre>/SKILL.md` (el proyecto). Frontmatter con `name` y `description` (lo que decide cuándo se usa); opcionales `allowed-tools`, `disable-model-invocation`, `context: fork` para correr en un subagente. En `-p` se invocan empezando el encargo con `/nombre-de-skill`.
- Subagentes: archivos en `.claude/agents/`, o `--agents '{"revisor":{"description":"…","prompt":"…"}}'`.
- `CLAUDE.md` en el proyecto: reglas que lee siempre. Corto.
- MCP: `claude mcp add …` o `--mcp-config <archivo>`. AGRO le pasa su cerebro por MCP (`agro-cerebro`): lo que Claude escriba ahí entra como propuesta.

## Cómo pedirle bien las cosas
- Encargo completo (objetivo, contexto, límites, terminado cuando, entrega), como en `skill-orquestar-agentes`.
- Pídele que ejecute las pruebas y pegue la salida; luego compruébalo tú.
- Para revisar sin tocar: `--permission-mode plan` y pídele hallazgos con archivo y línea.
- Para trabajos largos, mejor varios encargos encadenados con `--resume` que uno gigante.
