---
id: herr-guardar-una-maquina
tipo: herramienta
titulo: Guardar una máquina
descripcion: Crea una máquina nueva o mejora una existente subiendo su versión.
etiquetas: [funcion, maquinas]
enlaces: [herr-leer-una-maquina, proc-permisos-y-seguridad]
estado: validada
autor: semilla
fuente: 
creada: 2026-12-09
---
Función `maquina_guardar`. Recibe nombre, objetivo y pasos con `id`, `tipo`, `titulo`, `instrucciones`, `necesita` y `autonomia`. Coloca los bloques en el lienzo por capas y guarda una versión nueva; la anterior queda en el historial de git del proyecto.

**Cuándo:** cuando el usuario pide montar un proceso repetible, o cuando al ejecutar una máquina ves un paso que sobra, falta o falla siempre.

**Cuándo no:** sin leer antes la versión actual. Mejorar es conservar lo que funciona y tocar lo justo; explica al usuario qué cambiaste y por qué.

**Riesgo:** Escritura. Pide permiso en «Preguntar siempre».
