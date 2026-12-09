---
id: herr-poner-en-marcha-una-maquina
tipo: herramienta
titulo: Poner en marcha una máquina
descripcion: Ejecuta una máquina guardada con una petición, en segundo plano.
etiquetas: [funcion, maquinas]
enlaces: [herr-ver-como-va-una-maquina, herr-leer-una-maquina, proc-permisos-y-seguridad]
estado: validada
autor: semilla
fuente: 
creada: 2026-12-09
---
Función `maquina_ejecutar`. Arranca la última versión guardada con el modo de permisos de la conversación. Los pasos de revisión y los permisos se deciden en Máquinas, no en el chat.

**Cuándo:** cuando el usuario lo pide o acepta tu propuesta de usar esa máquina.

**Cuándo no:** por tu cuenta, ni con máquinas que tengan bloques sin ejecutor (la función te lo dirá).

**Riesgo:** Escritura. Pide permiso en «Preguntar siempre».
