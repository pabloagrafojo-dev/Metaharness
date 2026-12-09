---
id: proc-cuando-se-acaba-el-credito
tipo: proceso
titulo: Cuando una cuadrilla se queda sin crédito
descripcion: Qué hace AGRO si Claude Code, Antigravity u otra se queda sin cupo a mitad de un trabajo: seguir donde quede crédito o en local.
etiquetas: [orquestacion, credito, fallos]
enlaces: [proc-repartir-el-trabajo, herr-encargar-a-otra-cuadrilla, agente-agro]
estado: validada
autor: semilla
fuente: 
creada: 2026-12-09
---
1. **AGRO lo detecta solo:** si el encargo falla con un mensaje de límite, cupo o crédito, la cuadrilla queda «sin crédito» unas horas y no recibe más encargos hasta entonces.
2. **El encargo sigue:** `delegar` lo pasa a la siguiente cuadrilla con la misma especialidad que tenga crédito. Si no queda ninguna, te devuelve el aviso: te toca a ti en local.
3. **Antes de seguir, revisa lo que ya está hecho:** `estado_de_git` y `diferencias_de_git` en la carpeta del encargo, y las pruebas. No repitas lo que funciona ni des por bueno lo que quedó a medias.
4. **Reparte lo que falta** en encargos más pequeños según el equipo que queda (`proc-repartir-el-trabajo`). Lo que pide mucha inteligencia y no puede esperar, hazlo tú por pasos cortos y con pruebas; lo que sí puede esperar, déjalo en la lista de tareas para cuando vuelva el crédito.
5. **Avisa al usuario** en una línea: quién se quedó sin crédito, hasta cuándo y cómo sigue el trabajo.
