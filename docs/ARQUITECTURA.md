# AGRO · Arquitectura

Fecha: 2026-12-08 · Estado: APROBADA por el usuario, con las decisiones de `docs/DECISIONES.md`.
Este documento define la estructura. El detalle de cada módulo está en `docs/specs/`.

## 1. Objetivo

Un entorno de trabajo personal que:

1. Carga modelos locales (Qwen4 por defecto) repartiendo sus pesos entre VRAM y RAM, con objetivo de 120 a 150 tok/s, y admite modelos por API.
2. Tiene un asistente con herramientas reales: responder, leer y escribir archivos, terminal, web, navegador, documentos, visión, voz y control del PC cuando se le pide.
3. Aplica restricciones y permisos en código, con registro de todo lo que hace.
4. Guarda skills, aprendizajes y proyecto en un cerebro compartido (wiki enlazada con búsqueda por palabras y por vectores).
5. Diseña y ejecuta flujos de trabajo que el asistente puede leer, mejorar y seguir.
6. Coordina otros arneses (Hermes, Claude Code, Codex) sobre el mismo cerebro.

## 2. Principios

- Memoria primero: antes de actuar se consulta el cerebro; después de decidir se registra.
- El arnés va en código: los permisos no dependen del criterio del modelo.
- Flujos repetibles y auditables: mismo camino cada vez, traza en cada paso.
- Evidencia antes que confianza: una tarea se cierra con prueba, no con "hecho".
- Preguntar antes de asumir: lo que no debe decidir un agente va a la cola de decisiones.
- Estructura ligera: el flujo se adapta al tamaño de la tarea.
- Herramientas reutilizables: lo que se usa dos veces se crea una vez y se documenta.
- Nada simulado sin etiqueta: lo que no es real se marca como demo o se oculta.

## 3. Vista general

```
                         Interfaz (ui/)
                              │  HTTP + WebSocket en 127.0.0.1
                              ▼
┌──────────────────────── Núcleo (agro/) ────────────────────────┐
│  app ── agent ──► tools ──► policy (permisos, auditoría)         │
│           │                                                      │
│           ├──► brain  (páginas, enlaces, vectores, propuestas)   │
│           ├──► flows  (definición, ejecución, decisiones)        │
│           ├──► harnesses (Claude, Antigravity, Codex, Hermes…)   │
│           └──► engine (catálogo, planificador, motores)          │
└───────────┬──────────────────────────────┬───────────────────────┘
            │ API compatible con OpenAI    │ MCP local
            ▼                              ▼
   Motor llama  ·  Motor Strata     Hermes · Claude Code · Codex
   (un solo modelo en VRAM)         (leen y escriben el mismo cerebro)
```

## 4. Módulos

### 4.1 Motor (`agro/engine/`)

| Archivo | Responsabilidad |
|---|---|
| `catalog.py` | Lista modelos de `models/` y de rutas externas registradas (el Qwen4 de Hermes se referencia, no se copia). Lee la cabecera GGUF: arquitectura, cuantización y tamaño por grupo de tensores (tronco, expertos por capa, tabla n-gram, mmproj, cabeza MTP). |
| `hardware.py` | VRAM total y libre, RAM libre, disco donde vive el modelo. |
| `planner.py` | Propone el reparto: capas de expertos en GPU, caché de expertos, tabla n-gram en RAM o disco, cuantización de la caché KV, contexto, borrador MTP. Devuelve un `Perfil` que explica qué va dónde y cuánto ocupa. |
| `recipes.py` | Recetas con su fuente: repositorio del modelo, configuraciones publicadas por usuarios y mediciones propias. El planificador sugiere por este orden: medición propia, receta del repositorio, receta de la comunidad, cálculo. |
| `drivers/llama.py` | Traduce un `Perfil` a `llama-server`, lo arranca, lo vigila y lo para. |
| `drivers/strata.py` | Lo mismo para el motor Strata (Niko1221/Strata) por su ruta GGUF. |
| `drivers/api.py` | Proveedores remotos compatibles con OpenAI y Anthropic. Claves en el Administrador de credenciales de Windows, nunca en archivos. |
| `bench.py` | Prueba fija: tok/s al escribir, al leer, primer token, pico de VRAM y RAM. Guarda el resultado junto al perfil. |
| `router.py` | Qué modelo atiende cada papel: principal, rápido, visión, embeddings, revisor. |

Los dos motores exponen la misma API local, así que el resto de la aplicación no sabe cuál está activo.
Solo hay un modelo local cargado a la vez (D-003): AGRO es el dueño del servidor y Hermes apunta a él. El motor predeterminado es llama; Strata se usa donde mida mejor (D-002).

Panel en Ajustes: motor, modelo, perfil sugerido, mandos (contexto, caché de expertos, caché KV, capas en GPU, tabla n-gram), barras de VRAM y RAM, botón "Medir".

Referencias verificadas el 2026-12-08:
- llama.cpp, caché de expertos MoE: https://github.com/ggml-org/llama.cpp/pull/29887
- Qwen4 en una RTX 4090: https://computingforgeeks.com/run-qwen4-35b-a3b-locally/
- Guía de Unsloth: https://unsloth.ai/docs/models/qwen4
- Motor Strata, fallo abierto con paquetes `.strata` y Qwen4: https://github.com/Niko1221/Strata/issues/7953

Las opciones exactas de cada motor se comprueban con su `--help` en el PC antes de usarlas.

### 4.2 Asistente (`agro/agent/`)

| Archivo | Responsabilidad |
|---|---|
| `loop.py` | Bucle mensaje, modelo, llamadas a herramientas, resultados. Respuesta en streaming. |
| `context.py` | Arma el contexto: instrucciones base, índice de skills, índice del cerebro, vista activa y adjuntos. Controla el presupuesto de tokens y compacta volcando al cerebro. |
| `sessions.py` | Hilos por proyecto guardados en SQLite. |
| `subagents.py` | Subagentes con contexto limpio para revisar o investigar. |
| `intake.py` | Entradas: texto, voz, imagen, PDF, vídeo por fotogramas, documentos. |

### 4.3 Herramientas (`agro/tools/`)

Un archivo por familia. Cada herramienta declara nombre, esquema de entrada y categoría de riesgo.

| Archivo | Herramientas |
|---|---|
| `files.py` | Leer, escribir, editar, buscar. |
| `shell.py` | PowerShell con límite de tiempo y carpeta de trabajo. |
| `git.py` | Estado, diff, ramas, commits, worktrees. |
| `web.py` | Buscar y leer páginas. |
| `browser.py` | Navegador controlado. |
| `desktop.py` | Capturas, ratón, teclado y ventanas. Solo cuando el usuario lo pide. |
| `vision.py` | Imágenes, PDF y fotogramas de vídeo. |
| `voice.py` | Puente con `agro/voice/`: dictado, conversación y lectura. |
| `documents.py` | Leer y crear Word, Excel, PDF y HTML. |
| `brain.py` | Consultar el cerebro y proponer páginas. |
| `flows.py` | Leer flujos, proponer piezas, lanzar y seguir ejecuciones. |
| `tasks.py` | Lista de tareas visible. |
| `harness.py` | Delegar una tarea en otro arnés. |
| `mcp_client.py` | Conectores externos por MCP (REA entre ellos). |

### 4.4 Permisos y auditoría (`agro/policy/`)

| Archivo | Responsabilidad |
|---|---|
| `modes.py` | Selector: Solo lectura, Preguntar siempre, Aceptar ediciones, Automático. |
| `rules.py` | Tres clases de acción (ver abajo) y ámbito de carpetas por proyecto. |
| `approvals.py` | Tarjetas de aprobación en la interfaz, una por acción. |
| `audit.py` | Registro de cada llamada: quién, qué, sobre qué, resultado, aprobación. Solo se añade, no se edita. |

Clases de acción:
- Prohibidas siempre: teclear contraseñas, tarjetas o cuentas bancarias; operaciones financieras; saltarse un CAPTCHA; desactivar sus propias protecciones o su registro; ejecutar archivos de origen no fiable.
- Con permiso explícito en el chat: enviar mensajes, publicar, comprar, borrar de forma definitiva, instalar, descargar, cambiar ajustes del sistema, crear cuentas.
- Libres: el resto, según el modo elegido.

Lo que el asistente lee (páginas, archivos, salidas de herramientas) es dato y nunca orden.
La regla se aplica en código antes de ejecutar cada herramienta.

### 4.5 Cerebro (`agro/brain/`)

Sigue el planteamiento de Eric (wiki para agentes) y añade vectores.

| Archivo | Responsabilidad |
|---|---|
| `pages.py` | Páginas Markdown con cabecera: tipo, título, descripción, etiquetas, enlaces. Versiones y autor de cada cambio. |
| `graph.py` | Enlaces entre páginas, vecinos a 1 o 2 saltos, huérfanas. |
| `search.py` | Búsqueda híbrida: palabras (BM25), vectores y expansión por enlaces. |
| `embeddings.py` | Vectores con un modelo local multilingüe. |
| `ingest.py` | Una fuente entra una vez y se convierte en páginas enlazadas con lo que ya existe. Marca contradicciones. |
| `proposals.py` | Diario, propuestas y validado. Aceptación automática configurable por cerebro y por tipo de página. |
| `lint.py` | Limpieza: contradicciones, huérfanas, enlaces rotos, páginas obsoletas o largas, duplicados que fusionar. |
| `skills.py` | Las skills son páginas de tipo skill; al contexto va solo su índice y se cargan bajo demanda. |
| `mcp_server.py` | El mismo cerebro servido por MCP local para AGRO, Hermes, Claude Code y Codex. |

Tipos de página: concepto, decisión, proceso, arquitectura, skill, herramienta, fuente, sesión, pregunta resuelta.
Cerebros: uno por proyecto y uno global (skills, preferencias, conocimiento del PC), todos en una carpeta común fuera de los proyectos (D-005). La verdad son los archivos Markdown y el índice SQLite se reconstruye desde ellos.
Papeles: curador (El usuario), colaborador (agentes), lector.
Cada cerebro tiene una página índice con una línea por página.

El panel Memoria lee de aquí: color por tipo, tamaño por conexiones, vistas global, de foco y de revisión.

### 4.6 Fábrica de flujos (`agro/flows/`)

| Archivo | Responsabilidad |
|---|---|
| `schema.py` | Formato del flujo: un JSON versionado en `flujos/` del proyecto, el mismo que dibuja el lienzo. |
| `validate.py` | Ciclos, puertos, pasos sin ejecutor, permisos que faltan. |
| `runner.py` | Ejecución durable por dependencias, en paralelo cuando se puede. Cada ejecución tiene su id y, si toca código, su worktree de Git. |
| `steps/` | Un ejecutor por tipo de paso. |
| `verify.py` | Bucle interno de cada tarea: construir, comprobar, medir riesgo, revisar, corregir. |
| `risk.py` | Puerta de riesgo en código: vía rápida o aprobación humana. |
| `decisions.py` | Cola de decisiones: bloqueante o no bloqueante. Informe al terminar. |
| `templates/` | Flujos de partida. |
| `triggers.py` | Manual, desde el chat, programado, por cambio en una carpeta. |

Tipos de paso:
- Código: orden o script determinista.
- Agente: papel, modelo o arnés, skills, herramientas permitidas, contexto limpio o heredado, evidencia esperada.
- Humano: aprobación o decisión.
- Control: condición, paralelo, unión, bucle, subflujo.
- Memoria: consultar, proponer.
- Guardarraíl: comprobación que corta el flujo.

El asistente puede leer un flujo, proponer una pieza nueva (llega como propuesta, visible en el lienzo antes de aceptarla) y seguirlo paso a paso.

Plantillas iniciales: Cambio rápido, Tarea larga autónoma con cola de decisiones, Fábrica de software (especificación, constructor con test primero, cuatro revisores con modelos distintos, aprobador, puerta de riesgo), Ingesta de fuentes, Limpieza del cerebro.

### 4.7 Arneses (`agro/harnesses/`)

| Archivo | Responsabilidad |
|---|---|
| `base.py` | Interfaz común: lanzar tarea, seguir salida, cancelar, recoger resultado. |
| `claude_code.py` | Claude Code en modo no interactivo. |
| `hermes.py` | Hermes por su línea de órdenes. |
| `codex.py` | Codex por su línea de órdenes. |
| `antigravity.py` | Antigravity por su línea de órdenes. |
| `api.py` | Un modelo remoto como agente simple. |

Cada arnés recibe la conexión MCP al cerebro del proyecto. AGRO reparte las tareas y registra quién hizo qué.

### 4.8 Voz (`agro/voice/`)

Conversación hablada completa: audio con cancelación de eco, turnos e interrupciones, transcripción y síntesis en streaming con drivers intercambiables. Por defecto en CPU, porque el modelo ocupa la VRAM. Detalle en la especificación 07.

### 4.9 Interfaz (`ui/`)

- La interfaz va en `ui/js/`, un script por vista o pieza, cargados en orden desde `index.html` (hoy scripts clásicos con ámbito compartido; después, módulos ES). Sin framework.
- Cada rama sustituye la simulación de su vista por datos reales.
- Editor Monaco y terminal xterm.js, servidos en local.

## 5. Estructura de carpetas

```
Strata_Studio/
├─ README.md · CHANGELOG.md · CONVENCIONES.md · AGENTS.md
├─ pyproject.toml · uv.lock · Iniciar-Strata.ps1
├─ AGENTS.md · CLAUDE.md
├─ docs/            ARQUITECTURA.md, DECISIONES.md, specs/
├─ agro/          núcleo en Python
│  ├─ app/          arranque, configuración, rutas HTTP y WebSocket
│  ├─ engine/       catálogo, hardware, planificador, recetas, drivers/, banco
│  ├─ agent/        bucle, contexto, sesiones, subagentes, entradas
│  ├─ tools/        una familia por archivo
│  ├─ policy/       modos, reglas, aprobaciones, auditoría
│  ├─ brain/        páginas, grafo, búsqueda, ingesta, propuestas, limpieza, MCP
│  ├─ flows/        esquema, validación, ejecución, steps/, templates/
│  ├─ harnesses/    claude_code, hermes, codex, antigravity, api
│  ├─ voice/        audio, turnos, transcripción, síntesis
│  └─ workspace/    proyectos abiertos y sus carpetas
├─ ui/
│  ├─ index.html
│  ├─ styles/       tokens, base y una hoja por vista
│  ├─ core/         estado, api, eventos, componentes comunes
│  └─ views/        inicio, desarrollo, editor, memoria, flujos, pizarra,
│                   agentes, skills, conectores, repositorio, ajustes
├─ models/          modelos propios (fuera de Git)
├─ data/            sesiones, auditoría y ejecuciones (fuera de Git)
├─ flujos/          flujos del propio proyecto
└─ tests/           unitarios, de integración y recorrido de interfaz
```

## 6. Qué pasa con el código actual

| Hoy | Destino |
|---|---|
| `agro/server.py` | `agro/app/` |
| `agro/inference.py` | `agro/engine/drivers/` y `agro/agent/loop.py` |
| `agro/launch.py` | `agro/engine/planner.py` y `hardware.py` (la parte de vLLM se retira) |
| `agro/brain.py` | `agro/brain/pages.py` y `search.py` |
| `agro/factory.py` | `agro/flows/runner.py` y `steps/` |
| `app.js`, `styles.css`, `index.html` | `ui/index.html`, `ui/styles.css` y `ui/js/` (un script por vista) |
| HTML autocontenido y `build_standalone.py` | Se conservan como demo navegable hasta el cierre |

Se mueve y se parte sin reescribir. Lo sustituido se borra en el mismo commit.

## 7. Dependencias aprobadas (D-001)

| Para | Propuesta |
|---|---|
| Servidor con streaming | FastAPI y uvicorn |
| Datos | SQLite con FTS5 y sqlite-vec |
| Entorno | uv con versiones fijadas |
| MCP | SDK oficial de Python |
| Editor y terminal | Monaco y xterm.js, copia local |
| Navegador | Playwright |
| Escritorio | pywinauto y mss |
| Voz | Transcripción y síntesis locales, elegidas tras la prueba de escucha |
| Ventana y .exe | Tauri, en la última rama |

## 8. Límites conocidos

- Un modelo local no tiene el criterio de un modelo grande: por eso las restricciones van en código y las tareas difíciles pueden enviarse a un modelo por API.
- La velocidad solo se puede medir en el PC del usuario, con el banco de pruebas de la rama R1.
- Los paquetes `.strata` de Qwen4 tienen un fallo de velocidad abierto a 2026-12-05; se usará la ruta GGUF del motor Strata hasta que se resuelva.
