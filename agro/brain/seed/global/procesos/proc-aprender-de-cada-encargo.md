---
id: proc-aprender-de-cada-encargo
tipo: proceso
titulo: Aprender de cada encargo
descripcion: Cómo AGRO convierte aciertos y errores en memoria: lecciones en el cerebro, máquinas para lo que funciona y el oficio común.
etiquetas: [aprendizaje, cerebro, orquestacion]
enlaces: [skill-oficio-de-cuadrilla, skill-usar-el-cerebro, proc-actualizar-manuales, agente-agro, agente-claude-code, agente-antigravity, agente-codex, agente-hermes, agente-opencode]
estado: validada
autor: semilla
fuente: 
creada: 2026-12-09
---
AGRO lleva las cuentas solo: cada encargo suma un acierto, un fallo o un «sin crédito» en las cifras de la cuadrilla, y esas cifras pesan al repartir. Lo que no son números lo apuntas tú:

1. **Al cerrar un encargo**, mira si dejó algo que valga para otra vez: una trampa del proyecto, una forma de pedir las cosas que funcionó, un fallo típico de esa cuadrilla, el «Para recordar» de su informe.
2. **Guárdalo en una línea** con `memoria_guardar`, tipo proceso, etiqueta `leccion`, enlazando el nodo del agente (`agente-…`) y el proyecto. Una idea por página; si ya existe, mejórala en vez de duplicarla.
3. **Lo que funciona y se repite** se convierte en una máquina (flujo) para no improvisarlo otra vez.
4. **Lo que valga para todas las cuadrillas** proponlo para el oficio común: enlázalo desde `skill-oficio-de-cuadrilla`. Cuando el usuario lo valida, viaja en cada encargo a todos los arneses.
5. **Lo que deje de ser cierto** (una opción que cambió, una cuadrilla que mejoró) márcalo obsoleto: el cerebro vale lo que vale su información más reciente.
