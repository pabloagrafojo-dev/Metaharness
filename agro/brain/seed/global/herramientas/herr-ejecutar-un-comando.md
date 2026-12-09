---
id: herr-ejecutar-un-comando
tipo: herramienta
titulo: Ejecutar un comando
descripcion: Ejecuta un comando de PowerShell en la carpeta del proyecto, con tiempo límite.
etiquetas: [funcion]
enlaces: [proc-permisos-y-seguridad]
estado: validada
autor: semilla
fuente: 
creada: 2026-12-09
---
Función `run_command`. Ejecuta un comando de PowerShell en la carpeta del proyecto, con tiempo límite.

**Cuándo:** Para pruebas, compilación, lint y comprobaciones.

**Cuándo no:** Para leer o editar archivos: hay funciones propias. Nunca para borrar sin permiso.

**Riesgo:** Efecto externo. Pide permiso salvo en «Automático».
