---
id: proc-repartir-el-trabajo
tipo: proceso
titulo: Repartir el trabajo entre el equipo
descripcion: Al empezar cada proyecto o plan: repasar qué cuadrillas hay hoy y dar a cada una lo que mejor hace. Léelo antes de delegar.
etiquetas: [orquestacion, reparto, cuadrillas]
enlaces: [proc-normas-de-la-obra, skill-orquestar-agentes, herr-revisar-el-equipo, herr-encargar-a-otra-cuadrilla, agente-agro, agente-claude-code, agente-antigravity, agente-codex, agente-hermes, agente-opencode]
estado: validada
autor: semilla
fuente: 
creada: 2026-12-09
---
El equipo cambia de un mes a otro (una suscripción se acaba, se instala un programa nuevo). Por eso no se reparte de memoria.

**Esto son referencias, no normas absolutas.** Cada proyecto puede tener las suyas en su página `proc-reparto-del-proyecto` (con la misma sección «Orden de preferencia»), y mandan sobre estas. Las normas que no cambian están en `proc-normas-de-la-obra`.

1. **Repasa el equipo** con `revisar_equipo` al empezar cada proyecto o cada plan grande: quién está instalado, autorizado, con crédito y cómo le ha ido.
2. **Parte el trabajo** en encargos con criterio de terminado comprobable (ver `skill-orquestar-agentes`).
3. **Reparte por especialidad**, no por costumbre:
   - **Código:** Claude Code (lo de peso y lo que pide la IA más inteligente: planes, arquitectura, depurar lo difícil), AGRO (arquitectura y desarrollo full stack) y, en última instancia, Antigravity con Neon para cosas específicas.
   - **Automatizaciones y canales:** Hermes.
   - **Revisar** lo importante: Antigravity (cupo pequeño, solo lo que importa) o Codex si está este mes. Nunca revisa quien lo escribió.
   - **Buscar información, referencias, resúmenes**: OpenCode (tareas menores y material de apoyo).
   - **Aplicaciones** (Blender, Godot…): la cuadrilla de esa aplicación.
4. **Si no sabes a quién**, usa `delegar` con la especialidad y deja que AGRO elija: ordena por nivel si es exigente y por coste si no, y tiene en cuenta los aciertos de cada una.
5. **Cada entrega se comprueba** (pruebas, diff) antes de integrarla. Dos fallos seguidos en lo mismo: cambia de cuadrilla o de enfoque.

## Orden de preferencia
AGRO lee esta lista al repartir (de izquierda a derecha; los que no salen van detrás). Solo nombres del equipo.
- planificar: Claude Code, Antigravity, AGRO
- programar: Claude Code, AGRO, Antigravity
- revisar: Antigravity, Codex, Claude Code, OpenCode
- investigar: OpenCode, AGRO, Antigravity
- documentar: AGRO, Claude Code, Hermes
- automatizar: Hermes, AGRO
- navegador: Antigravity
