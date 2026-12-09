---
id: skill-blender
tipo: skill
titulo: Manejar Blender
descripcion: Cómo controlar Blender desde AGRO o una cuadrilla: línea de órdenes en segundo plano con Python (bpy) y el servidor MCP oficial de Blender Lab. Comprobado el 2026-12-09; el usuario aún no lo tiene instalado.
etiquetas: [aplicacion, 3d, blender, mcp, manual]
enlaces: [skill-usar-mcp, skill-orquestar-agentes, proc-actualizar-manuales]
estado: validada
autor: semilla
fuente: https://docs.blender.org/manual/en/latest/advanced/command_line/arguments.html
creada: 2026-12-09
---
**Estado**: antes de usarlo, comprueba si está instalado. Si lo está y el cerebro no lo sabe, apunta en el cerebro la versión y la ruta de `blender.exe`, y repasa esta skill con `proc-actualizar-manuales`. La última versión con soporte largo es la 5.2 LTS.

## Dos formas de controlarlo
**1. Línea de órdenes en segundo plano** (sin ventana; la más fiable para tareas repetibles):
- `blender -b archivo.blend --python script.py` abre el archivo sin interfaz y ejecuta el script.
- `--python-expr "…"` ejecuta una expresión; `--python-exit-code 1` hace que un error del script devuelva código distinto de 0 (úsalo siempre para saber si falló).
- Render: `-o //render_ -F PNG -f 1` (un fotograma) o `-a` (animación); `-E <motor>` elige el motor y `-- --cycles-device OPTIX` usa la RTX.
- La ejecución automática de Python del archivo viene desactivada (`-Y`): no la actives (`-y`) con archivos que no sean del usuario.
- Lánzalo con `run_command` en la carpeta del proyecto y guarda el script en el proyecto, no en temporales.

**2. Servidor MCP** (para trabajar en la sesión abierta, mirando la escena):
- Oficial de Blender Lab (versión 1.0, desde Blender 5.1): un complemento de Blender más un servidor MCP. Ejecuta el código Python que genera el modelo **sin protecciones**: puede borrar datos o mandarlos fuera.
- Por eso: solo con archivos guardados y copia, órdenes de lectura primero (describir la escena), y nada de leer o escribir fuera de la carpeta del proyecto.
- Hay servidores de la comunidad con otros puertos y herramientas: usa el oficial salvo que el usuario elija otro.

## Python de Blender (bpy), lo básico
- `import bpy`; datos en `bpy.data` (objetos, mallas, materiales), contexto en `bpy.context`, operadores en `bpy.ops` (dependen del contexto: en segundo plano mejor manipular `bpy.data` directamente).
- Guardar: `bpy.ops.wm.save_as_mainfile(filepath=…)`. Comprueba el resultado volviendo a abrirlo o renderizando una vista previa.
- La referencia oficial de la API de tu versión manda sobre lo que recuerdes.

## Ideas de encargos útiles
- Renders por lotes de varias cámaras o variantes de material.
- Limpiar y exportar modelos (FBX, glTF) con escala y nombres consistentes.
- Montar escenas base a partir de una descripción.
