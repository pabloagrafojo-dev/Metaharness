---
id: agente-hermes
tipo: agente
titulo: Hermes
descripcion: Arnés del usuario con modelos locales (Qwen4): automatizaciones, canales y trabajo local sin coste. Ficha y manual.
etiquetas: [agente, cuadrilla, hermes]
enlaces: [proc-ciclo-de-obra, skill-orquestar-agentes, skill-crear-skills, skill-usar-mcp, herr-encargar-a-otra-cuadrilla, skill-oficio-de-cuadrilla, proc-repartir-el-trabajo, proc-cuando-se-acaba-el-credito, proc-aprender-de-cada-encargo]
estado: validada
autor: semilla
fuente: https://hermes-agent.nousresearch.com/docs
creada: 2026-12-09
---
## Ficha
- **Especialidades:** automatizar, documentar, programar. **Nivel:** 3/5. **Coste:** local, gratis.
- **Ojo:** comparte la GPU y el motor con AGRO. No es un trabajador más en paralelo: es un relevo con otras herramientas (sus canales, su memoria, sus tareas programadas).
- **Conexión:** `hermes chat --oneshot --query-file -`.
- **Papel en el ciclo:** constructor local para lo rutinario; nunca revisa lo que escribió.

## Manual
Hermes Agent es el agente de Nous Research que el usuario usa con sus modelos locales (Qwen4 por defecto) y en sus canales de mensajería. Aprende por su cuenta: guarda memoria, crea skills con lo que resuelve y tiene tareas programadas propias. AGRO lo usa con `delegar` (cuadrilla «Hermes»). Comprobado el 2026-12-09 en su documentación; la ayuda instalada (`hermes chat --help`) manda.

## Llamada sin ventana
- `hermes chat -q "encargo"`: una sola consulta.
- `hermes chat --query-file -` lee el encargo por la entrada estándar sin que la consola lo interprete. Es lo que usa AGRO, junto con las opciones que la versión instalada del usuario acepta (`--oneshot --quiet --source tool`); AGRO las comprueba contra la ayuda antes de cada uso.
- `--yolo` quita las aprobaciones: AGRO solo lo añade en modo Automático.
- Otras: `--model`, `--provider`, `--toolsets "web,terminal,skills"`, `--max-turns`, `-s skill1,skill2` (precarga skills), `--ignore-rules`.

## Dónde guarda las cosas
- Configuración: `~/.hermes/config.yaml` (por ejemplo `skills.auto_load`). Sesiones: `~/.hermes/state.db`.
- Skills: `~/.hermes/skills/`, en el formato abierto `SKILL.md`; cada una se vuelve una orden con barra.
- Memoria persistente propia (MEMORY.md, USER.md y búsqueda en sesiones anteriores).
- Acepta servidores MCP por stdio: así lee el cerebro de AGRO, y lo que escribe entra como propuesta.

## Cómo encajarlo
- Encargos que le van bien: tareas que tocan sus canales (Telegram, Discord…), automatizaciones programadas, investigación con sus herramientas web.
- Comparte la GPU con AGRO: si Hermes sirve Qwen4, AGRO usa ese motor y nunca lo apaga. No lances un encargo pesado a Hermes mientras AGRO está trabajando con el mismo modelo: compiten por él.
- El usuario terminará él mismo de afinar Hermes; no cambies su configuración sin pedírselo.
