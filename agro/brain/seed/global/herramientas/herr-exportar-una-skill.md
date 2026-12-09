---
id: herr-exportar-una-skill
tipo: herramienta
titulo: Exportar una skill
descripcion: Copia una skill del cerebro como SKILL.md en el proyecto para que la usen Claude Code, Codex o Antigravity.
etiquetas: [funcion, skills, cuadrillas]
enlaces: [skill-crear-skills, skill-orquestar-agentes]
estado: validada
autor: semilla
fuente: 
creada: 2026-12-09
---
Función `exportar_skill`. Escribe la skill en formato abierto Agent Skills (`name`, `description` y las instrucciones) en `.claude/skills/<nombre>/SKILL.md` (Claude Code), en `.agents/skills/<nombre>/SKILL.md` (Codex y Antigravity) o en las dos. El nombre es el id de la página sin el prefijo `skill-`.

**Cuándo:** antes de encargar a una cuadrilla un trabajo para el que tienes una skill buena, o cuando el usuario quiera que sus arneses compartan un procedimiento.

**Cuándo no:** con skills a medio validar o que hablan de cosas privadas del usuario que no deben acabar en un repositorio público. Si el proyecto se sube a GitHub, esas carpetas van con él.

**Riesgo:** Escritura en el proyecto.
