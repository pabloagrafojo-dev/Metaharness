# Especificación 02 · Asistente y funciones

Rama R2 (base) y R6 (PC completo). Código en `agro/agent/` y `agro/tools/`.

## Bucle
1. Llega un mensaje del usuario (texto, voz ya transcrita, adjuntos).
2. `context.py` arma el contexto.
3. El modelo responde en streaming: texto o llamadas a funciones.
4. Cada llamada pasa por `policy`: se ejecuta, se pide aprobación o se bloquea.
5. El resultado vuelve al modelo marcado como dato.
6. Se repite hasta que el modelo responde sin llamadas, el usuario pulsa Detener o se agota el límite de pasos.

Llamadas a funciones: formato nativo del servidor (compatible con OpenAI). Si el modelo devuelve la llamada como texto o dentro de un bloque de código, un lector tolerante la recupera. Una llamada mal formada vuelve al modelo como error, nunca se muestra al usuario como respuesta.

## Contexto, en este orden
1. Instrucciones base del asistente (qué es, cómo trabaja, restricciones).
2. Modo de permisos activo y carpetas autorizadas.
3. Índice de skills (nombre y una línea).
4. Índice del cerebro del proyecto y resultados de la consulta automática sobre el mensaje.
5. Estado de la aplicación: vista, archivo abierto, selección, flujo en marcha.
6. Historial del hilo.
7. Mensaje actual y adjuntos.

Al llegar al 70 % de la ventana se compacta: se resume el hilo, y antes de descartar nada se ejecuta el autoindexado (especificación 04). La interfaz muestra el porcentaje usado.

## Catálogo de funciones

Riesgo: L lectura, E escritura dentro del proyecto, X efecto fuera del proyecto, P permiso explícito siempre.

| Familia | Función | Qué hace | Riesgo |
|---|---|---|---|
| Archivos | `read_file` | Lee un archivo o un tramo | L |
| | `list_dir` | Lista una carpeta | L |
| | `find_files` | Busca por nombre | L |
| | `search_text` | Busca texto en el proyecto | L |
| | `write_file` | Crea o sustituye un archivo | E |
| | `edit_file` | Cambia un fragmento exacto y único | E |
| | `move_path` | Mueve o renombra | E |
| | `delete_path` | Envía a la papelera | P |
| Terminal | `run_command` | Ejecuta una orden en PowerShell con límite de tiempo | X |
| Git | `git_status`, `git_diff`, `git_log` | Consulta | L |
| | `git_commit`, `git_branch`, `git_worktree` | Cambios locales | E |
| | `git_push` | Publica | P |
| Web | `web_search` | Busca | L |
| | `web_fetch` | Lee una página | L |
| Navegador | `browser_open`, `browser_read` | Abre y lee | L |
| | `browser_act` | Pulsa y escribe en una página | X |
| Escritorio | `screen_capture` | Captura la pantalla o una ventana | X |
| | `mouse`, `keyboard` | Actúa en una aplicación autorizada | X |
| | `open_app` | Abre una aplicación | X |
| Visión | `view_image`, `view_video` | Mira una imagen o fotogramas | L |
| Documentos | `read_document` | PDF, Word, Excel, PowerPoint | L |
| | `create_document` | Crea Word, Excel, PDF o HTML | E |
| Cerebro | `brain_search`, `brain_read`, `brain_neighbors` | Consulta | L |
| | `brain_write`, `brain_link`, `brain_decide` | Escribe o propone | E |
| | `brain_ingest` | Ingiere una fuente | E |
| | `brain_pending` | Propuestas y dudas abiertas | L |
| Skills | `skill_load` | Carga una skill completa | L |
| | `skill_create`, `tool_register` | Guarda una skill o herramienta nueva | E |
| Flujos | `flow_list`, `flow_read`, `flow_status` | Consulta | L |
| | `flow_propose_patch` | Propone piezas o cambios | E |
| | `flow_run`, `flow_stop`, `flow_answer` | Lanza, detiene, responde una decisión | E |
| Arneses | `harness_list`, `harness_status` | Consulta | L |
| | `harness_delegate` | Encarga una tarea a otro arnés | X |
| Tareas | `task_create`, `task_update` | Lista de tareas visible | L |
| Usuario | `ask_user` | Pregunta con opciones | L |
| | `request_permission` | Pide una autorización concreta | L |
| Programación | `schedule_create`, `schedule_list`, `schedule_delete` | Tareas programadas | E |
| Conectores | `mcp_call` | Llama a una herramienta de un conector | según conector |

Cada función declara nombre, descripción en español, esquema de entrada, categoría de riesgo y límite de tiempo. El registro vive en `agro/tools/registry.py`.

Herramientas reutilizables: cuando el asistente escribe un script que resuelve algo repetible, lo guarda con `tool_register` (script en `herramientas/` del proyecto y página en el cerebro). La próxima vez lo busca antes de escribir otro.

## Subagentes
Contexto limpio, tarea acotada, lista de funciones reducida y solo lectura por defecto. Devuelven un informe, no su historial.

## Entradas
| Entrada | Tratamiento |
|---|---|
| Texto | Directo |
| Voz | Especificación 07 |
| Imagen | Al modelo con visión |
| PDF y documentos | Texto extraído; páginas como imagen si hace falta |
| Vídeo | Fotogramas a intervalos y transcripción del audio |
| Captura de pantalla | Botón en el panel del asistente |

## Aceptación
- El asistente lee, propone un cambio, pide permiso, escribe, ejecuta los tests y corrige si fallan.
- Una llamada dentro de un bloque de código se ejecuta igual.
- Detener corta la respuesta y las órdenes en curso en menos de 2 segundos.
- Cada llamada aparece en el registro de auditoría.
