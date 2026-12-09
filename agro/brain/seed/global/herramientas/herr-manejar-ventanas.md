---
id: herr-manejar-ventanas
tipo: herramienta
titulo: Manejar ventanas
descripcion: Lista las ventanas abiertas y abre, enfoca, minimiza, maximiza, restaura o cierra programas en el PC del usuario.
etiquetas: [funcion, control-del-pc]
enlaces: [skill-controlar-el-pc]
estado: validada
autor: semilla
fuente: 
creada: 2026-12-09
---
`ventanas` (lectura) lista título y programa de cada ventana visible, sin contar AGRO.

`ventana` (externo) hace una acción: `abrir` con `programa` (ruta, acceso directo o nombre registrado, como `notepad` o `blender`), o `enfocar`, `minimizar`, `maximizar`, `restaurar` y `cerrar` con `titulo` (parte del título o el nombre del programa). Si varias ventanas coinciden, te pide concretar. `cerrar` es como la X: el programa puede preguntar si guardar, y entonces decide el usuario.
