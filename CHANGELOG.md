# Changelog

Los cambios relevantes de cada versión. El formato sigue [Keep a Changelog](https://keepachangelog.com/es-ES/1.1.0/) y las versiones, [SemVer](https://semver.org/lang/es/).

## [Sin publicar]

### Añadido
- Encargos en paralelo: AGRO lanza órdenes, revisiones y delegaciones en segundo plano (`en_paralelo`) y sigue coordinando; lo que devuelve cada cuadrilla entra solo en la conversación. Dos construcciones a la vez solo si los archivos de sus órdenes no se pisan. Nueva función `encargos` para ver o esperar.
- En Automático, un turno sigue con nuevos tramos de pasos en vez de pararse a pedir «sigue», y no termina mientras queden cuadrillas trabajando.
- AGRO presenta el plan de un encargo grande, junta en una sola pregunta todo lo que necesita decidido y después reparte el trabajo.

### Cambiado
- La huella de lo revisado es el contenido del código de la orden: retocar documentación, hacer commit de lo revisado o cambios de otras órdenes ya no obligan a otra revisión.
- Si una revisora falla o deja el informe sin veredicto, la revisión pasa sola a la siguiente.
- Antigravity: en Automático construye en modo `auto` con su caja de seguridad (puede pasar pruebas); al revisar se le avisa de no lanzar órdenes y AGRO le da lectura de la carpeta del proyecto.
- Los commits de AGRO van siempre con rutas: `git_commit` exige `paths` y `run_command` rechaza `git add -A`, `git add .` y `git commit -a`. El botón Confirmar de la vista Repositorio sigue confirmando todo.
- Al enviar un mensaje, la conversación baja hasta él por encima de la caja de texto.

## [1.0.0] · 2026-12-09

Primera versión pública.

### Incluye
- Aplicación de escritorio para Windows (Rust + WebView2) con servidor local en Python sin dependencias externas.
- AGRO, asistente con herramientas reales (archivos, terminal, git, web, documentos, visión, voz y control del PC) y cuatro modos de permisos aplicados en código.
- Motor local llama.cpp con planificador de VRAM y RAM para modelos MoE, medición del coste real de cada arranque y proveedores por API opcionales.
- Cerebro compartido en Markdown con búsqueda híbrida (FTS5 y vectores), propuestas revisadas por el usuario y servidor MCP para agentes externos.
- Cuadrillas: Claude Code, Antigravity, Codex, OpenCode y Hermes, con reparto por especialidad, descanso automático al agotar el crédito y órdenes de trabajo con revisión independiente.
- Máquinas de trabajo: editor visual de flujos con programación, reanudación y revisiones humanas.
- Proyectos separados, cada uno con su carpeta y su cerebro; un producto nuevo nunca se construye dentro de la carpeta de AGRO.
- Conversación en la que se puede escribir mientras AGRO trabaja, con su razonamiento y sus pasos en vivo.
- Nombre del usuario configurable.
- Instalador que deja todo listo: Python, WebView2, llama.cpp según la tarjeta, modelo a elegir y acceso directo.

### Seguridad
- Token de sesión criptográfico, entregado solo al proceso que arranca la ventana y nunca heredado por los procesos hijos.
- Secretos en el Administrador de credenciales de Windows; auditoría de cada función y de cada cambio hecho desde la interfaz.
- Rutas protegidas y carpetas internas fuera del alcance de las herramientas, también con nombres especiales de Windows.
