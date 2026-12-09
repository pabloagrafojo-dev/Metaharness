---
id: skill-crear-skills
tipo: skill
titulo: Crear skills
descripcion: Cómo escribir una skill que funcione en AGRO y en todas las cuadrillas (formato abierto SKILL.md), cuándo crearla y dónde guardarla.
etiquetas: [skills, metodo, manual]
enlaces: [skill-orquestar-agentes, skill-usar-el-cerebro, herr-exportar-una-skill]
estado: validada
autor: semilla
fuente: https://agentskills.io/specification
creada: 2026-12-09
---
Una skill es un procedimiento que se repite, escrito para que otro agente lo aplique sin contexto. Claude Code, Codex, Antigravity y Hermes leen el mismo formato abierto **Agent Skills** (`SKILL.md`), así que una skill bien hecha sirve para todos.

## Cuándo crear una
- Has hecho lo mismo tres veces, o el usuario te ha corregido dos veces en lo mismo.
- Hay una forma correcta y frágil de hacer algo (una herramienta con trampas, un formato exacto).
- No crees skills para cosas de una vez ni para lo que ya dice otra página: amplía la existente.

## Formato
- Carpeta con el nombre de la skill (minúsculas, números y guiones, hasta 64 caracteres) y dentro `SKILL.md`.
- Arriba, entre `---`, `name` (igual que la carpeta) y `description` (hasta 1024 caracteres): **qué hace y cuándo usarla**. Es lo único que el agente ve al principio y lo que decide si la carga, así que nombra las situaciones y palabras que la activan.
- Debajo, las instrucciones: pasos concretos, ejemplos breves, trampas conocidas. Menos de 500 líneas.
- Material largo en archivos aparte (`references/`, `scripts/`, `assets/`), enlazados desde `SKILL.md` a un nivel de profundidad. Se leen solo cuando hacen falta.
- Nada de etiquetas con ángulos tipo XML en el texto: pueden colarse como instrucciones.

## Dónde vive
- **En AGRO**: página `skill` del cerebro (`memoria_guardar` con tipo skill). Global si vale para todo; del proyecto si solo vale ahí.
- **Para las cuadrillas**: `exportar_skill` la escribe como `SKILL.md` en el proyecto: `.claude/skills/` para Claude Code y `.agents/skills/` para Codex y Antigravity. Hermes las lee de `~/.hermes/skills/` (eso lo instala el usuario).

## Probarla
- Pide a un agente con contexto limpio (`investigar` o una cuadrilla) que haga la tarea con la skill y mira si la sigue sin preguntar.
- Si se equivoca siempre en el mismo punto, el fallo está en la skill: corrígela ahí.
