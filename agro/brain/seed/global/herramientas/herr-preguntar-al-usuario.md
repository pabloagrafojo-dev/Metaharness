---
id: herr-preguntar-al-usuario
tipo: herramienta
titulo: Preguntar al usuario
descripcion: Hace una pregunta y para el turno hasta que el usuario contesta.
etiquetas: [funcion, conversacion]
enlaces: [proc-cuando-preguntar-al-usuario]
estado: validada
autor: semilla
fuente: 
creada: 2026-12-09
---
Función `preguntar_al_usuario`. Recibe la pregunta y, si las hay, opciones típicas que el usuario puede pulsar (o escribir otra cosa). El turno se para ahí; su respuesta vuelve como resultado de la función. También funciona dentro de una máquina: la pregunta aparece en el inspector.

**Cuándo:** falta un dato que no puedes averiguar tú y adivinar saldría caro.

**Cuándo no:** para pedir permiso (eso lo hace el sistema solo), para cosas que puedes mirar en el proyecto o en el cerebro, o con varias preguntas a la vez.

**Riesgo:** Lectura.
