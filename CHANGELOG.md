# Changelog

Los cambios relevantes de cada versión. El formato sigue [Keep a Changelog](https://keepachangelog.com/es-ES/1.1.0/) y las versiones, [SemVer](https://semver.org/lang/es/).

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
