---
id: agente-opencode
tipo: agente
titulo: OpenCode
descripcion: Agente con un modelo gratuito de NVIDIA: buscar información, referencias y resúmenes. Tareas menores y revisiones complementarias. Ficha.
etiquetas: [agente, cuadrilla, opencode]
enlaces: [proc-ciclo-de-obra, skill-orquestar-agentes, skill-oficio-de-cuadrilla, proc-repartir-el-trabajo, proc-cuando-se-acaba-el-credito, proc-aprender-de-cada-encargo]
estado: validada
autor: semilla
fuente: https://opencode.ai/docs
creada: 2026-12-09
---
## Ficha
- **Especialidades:** investigar, revisar. Busca, reúne referencias y resume; en revisión, solo de apoyo. **Nivel:** 2/5. **Coste:** gratis (modelos de NVIDIA para evaluar y prototipar).
- **Para qué:** reunir información y referencias para un proyecto, resumir documentación, primeras búsquedas. **Revisa complementariamente** y aporta su punto de vista; las tareas principales y las decisiones requieren otro responsable: lo que entregue es material de partida que AGRO o Claude Code comprueban.
- **Conexión:** `opencode run "encargo"`; en Solo lectura con `--agent plan`. El modelo se elige en su configuración (`~/.config/opencode/opencode.jsonc`) o con `--model proveedor/modelo`. AGRO lo busca en el PATH y dentro de la app de escritorio de OpenCode.
- **Rarezas:** los modelos gratuitos a veces tardan mucho o no contestan: dale límites de tiempo cortos y no hagas depender nada urgente de él.
- **Si no responde o no hay crédito:** se pasa a la siguiente cuadrilla que investigue o lo hace AGRO con `buscar_en_internet` e `investigar`.
- **Papel en el ciclo:** revisión complementaria junto a AGRO (revisor de nivel 2: sus hallazgos se comprueban todos).
