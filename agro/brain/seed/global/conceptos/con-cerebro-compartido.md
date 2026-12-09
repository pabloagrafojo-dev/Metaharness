---
id: con-cerebro-compartido
tipo: concepto
titulo: Cerebro compartido
descripcion: Qué es el cerebro, dónde vive, cómo se organiza y quién escribe en él.
etiquetas: [memoria]
enlaces: [skill-usar-el-cerebro]
estado: validada
autor: semilla
fuente: 
creada: 2026-12-09
---
Wiki de páginas Markdown enlazadas, escritas para agentes, en `%USERPROFILE%\AGRO\cerebro`. La comparten AGRO y los arneses autorizados (Claude Code, Hermes, Codex).

- `global/` vale para todo; `proyectos/<nombre>/` para un proyecto.
- Una página, una idea. Tipos: concepto, decisión, proceso, arquitectura, skill, herramienta, preferencia, fuente, sesión y pregunta resuelta.
- Los archivos son la verdad. El índice (`_indice/`) se borra y se reconstruye solo.
- Decisiones y preferencias que escribe un agente entran como propuesta en `_propuestas/` hasta que el usuario las valida.
- Cada cambio guarda la versión anterior en `_versiones/` y queda en `registro.jsonl`.
- Los originales de las fuentes ingeridas se guardan sin tocar en `_originales/`.
