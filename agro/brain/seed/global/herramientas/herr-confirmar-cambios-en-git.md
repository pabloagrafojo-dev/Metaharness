---
id: herr-confirmar-cambios-en-git
tipo: herramienta
titulo: Confirmar cambios en git
descripcion: Prepara y confirma cambios del proyecto con un mensaje.
etiquetas: [funcion, git]
enlaces: [proc-permisos-y-seguridad, skill-forja-ingenieria]
estado: validada
autor: semilla
fuente: 
creada: 2026-12-09
---
Función `git_commit`. Prepara los archivos indicados (o todos los cambios) y hace commit.

**Cuándo:** al cerrar una tarea verificada, después de revisar el diff con `git_diff`.

**Cuándo no:** con pruebas en rojo, con cambios que no has revisado o mezclando tareas distintas en un mismo commit.

**Riesgo:** Escritura. Pide permiso en «Preguntar siempre».
