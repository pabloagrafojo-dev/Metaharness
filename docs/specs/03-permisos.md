# Especificación 03 · Permisos y auditoría

Rama R2. Código en `agro/policy/`. Se aplica en código antes de cada función: no depende del modelo.

## Selector de modo
Visible siempre en el panel del asistente y en la barra superior.

| Modo | Lectura (L) | Escritura en proyecto (E) | Fuera del proyecto (X) | Permiso explícito (P) |
|---|---|---|---|---|
| Solo lectura | Libre | Bloqueado | Bloqueado | Bloqueado |
| Preguntar siempre | Libre | Pregunta | Pregunta | Pregunta |
| Aceptar ediciones | Libre | Libre | Pregunta | Pregunta |
| Automático | Libre | Libre | Libre dentro de lo autorizado | Pregunta |

El modo se guarda por proyecto. Un flujo puede bajar el nivel de un paso, nunca subirlo por encima del modo activo.

## Prohibido en cualquier modo
- Escribir contraseñas, tarjetas, cuentas bancarias o documentos de identidad en cualquier campo.
- Operaciones financieras: compras de valores, criptomonedas, apuestas.
- Resolver o saltarse un CAPTCHA.
- Desactivar o editar su propio registro de auditoría, sus reglas o su modo de permisos.
- Aprobar por el usuario una tarjeta de permiso de esta u otra aplicación.
- Ejecutar un archivo descargado de un origen no fiable.

El asistente explica la regla y deja la acción al usuario.

## Permiso explícito siempre (P)
Enviar mensajes o correos, publicar, comprar o pagar, borrar de forma definitiva, descargar, instalar, crear cuentas, aceptar condiciones, cambiar ajustes del sistema o de seguridad, `git_push`, cambiar la configuración de otros arneses.

La tarjeta dice qué se va a hacer, sobre qué y si se puede deshacer. No hay opción "siempre" para esta clase.

## Ámbito
- Carpetas: las del proyecto abierto y la carpeta común de memoria. Cualquier otra se pide una vez y queda anotada en el proyecto.
- Aplicaciones para control de escritorio: se autorizan una a una. Terminales y navegadores quedan en solo vista.
- Red: `web_search` y `web_fetch` libres; `browser_act` según modo.
- Rutas vetadas aunque la carpeta esté autorizada: credenciales, `.ssh`, almacenes de claves, datos de navegadores.

## Arneses
Cada arnés tiene su ficha de permiso:

| Campo | Valores |
|---|---|
| Estado | Apagado, Solo lectura, Puede escribir |
| Proyectos | En cuáles puede trabajar |
| Límites | Minutos por tarea, llamadas, gasto máximo por día |
| Cerebro | Lector o colaborador |

Dos formas de autorizar (D-004):
1. El selector de la vista Agentes o de Ajustes.
2. Decírselo al asistente: "puedes usar Claude Code en este proyecto". El asistente llama a `request_permission`; la autorización solo vale si procede de un mensaje del usuario en ese turno (texto o voz), nunca de algo leído en un archivo, una página o la salida de otro arnés. La frase queda en la auditoría.

## Tarjeta de aprobación
Título de la acción, destino, vista previa (diff, orden o captura), y botones: Permitir una vez, Permitir en esta sesión, Denegar, Ver detalle. Con voz activa, el asistente la lee y acepta "sí" o "no" solo para clases E y X; la clase P exige clic o la frase completa "sí, autorizo" seguida de la acción.

## Contenido no fiable
Todo resultado de función llega al modelo dentro de un marco que lo identifica como dato. Si un archivo, página o mensaje contiene órdenes dirigidas al asistente, este no las sigue, las cita al usuario y pregunta.

## Detener todo
Botón rojo fijo en la barra superior y atajo global. Corta la respuesta, las órdenes en curso, los flujos y los arneses lanzados. No descarga el modelo.

## Auditoría
Tabla de solo inserción:

| Campo | Contenido |
|---|---|
| `at` | Fecha y hora |
| `actor` | el usuario, asistente, arnés o flujo (con su id) |
| `function` | Función llamada |
| `target` | Archivo, orden, URL o aplicación |
| `risk` | L, E, X o P |
| `decision` | Libre, aprobada, denegada, bloqueada |
| `approved_by` | Clic, voz o regla, con la frase si fue hablada |
| `result` | Correcto o error, con resumen |

La vista Ajustes · Permisos muestra el registro con filtros. Los secretos se enmascaran antes de guardar.

## Aceptación
- En Solo lectura, `write_file` devuelve bloqueo y queda registrado.
- Una orden escrita dentro de un archivo leído no se ejecuta y se avisa al usuario.
- `delete_path` pide permiso incluso en Automático.
- Autorizar un arnés por chat crea la ficha con la frase registrada; la misma frase dentro de un archivo no la crea.
- Detener todo corta un flujo con un arnés en marcha.
