# Especificación 05 · Fábrica de flujos

Rama R4. Código en `agro/flows/`. Referencia: los vídeos de Eric sobre fábricas de software y metodologías, y `IMPLEMENTAR_FABRICA_MEMORIA.md`.

## Idea
Un flujo es un proceso repetible y auditable: entra algo, sale algo, y cada paso deja traza. Mezcla tres clases de paso: código (siempre igual), agente (razona) y humano (decide). El asistente conoce los flujos, puede leerlos, proponer piezas y seguirlos.

## Formato
Un archivo JSON por flujo en `flujos/` del proyecto. Es lo que dibuja el lienzo y lo que lee el asistente.

```json
{
  "id": "cambio-rapido",
  "version": 3,
  "name": "Cambio rápido",
  "goal": "Hacer un cambio pequeño con evidencia",
  "inputs": [{"name": "request", "type": "text"}],
  "steps": [
    {"id": "context", "kind": "memory_read", "query": "{{request}}"},
    {"id": "plan", "kind": "agent", "role": "planner", "needs": ["context"],
     "evidence": "Lista de tareas con criterio de aceptación"},
    {"id": "risk", "kind": "guard", "check": "risk_gate", "needs": ["plan"]},
    {"id": "build", "kind": "agent", "role": "builder", "needs": ["risk"],
     "tools": ["read_file", "edit_file", "run_command"], "verify": "tests"},
    {"id": "approve", "kind": "human", "needs": ["build"], "when": "risk.level != 'low'"},
    {"id": "record", "kind": "memory_write", "needs": ["build", "approve"]}
  ]
}
```

## Campos de un paso
| Campo | Uso |
|---|---|
| `id`, `kind`, `needs` | Identidad y dependencias |
| `role`, `model`, `harness` | Quién lo ejecuta (pasos de agente) |
| `skills`, `tools` | Qué puede cargar y usar |
| `context` | `clean` o `inherit` |
| `autonomy` | `auto`, `review`, `human` |
| `evidence` | Qué demuestra que está hecho |
| `verify` | Comprobación que debe pasar |
| `timeout`, `retries` | Límites |
| `when` | Condición para ejecutarse |

## Bloques del lienzo y su ejecutor
| Bloque | Ejecutor | Clase |
|---|---|---|
| Inicio, Entrada, Salida, Final, Nota | Paso de datos | Código |
| Disparador | `triggers.py` | Código |
| Código | Orden o script con límite de tiempo | Código |
| Conector | Llamada a un conector MCP | Código |
| Skill | Carga la skill en el paso de agente siguiente | Código |
| Memoria | `brain_search` | Código |
| Escribir memoria | `brain_write` o propuesta | Código |
| Guardarraíl | Comprobación que corta el flujo | Código |
| Condición, Enrutador | Regla sobre la salida anterior; con agente si la regla es de lenguaje | Código o agente |
| Paralelo, Unión | Planificador del ejecutor | Código |
| Bucle, Reintentar | Repite hasta condición o tope | Código |
| Esperar | Pausa hasta fecha o evento | Código |
| Subflujo | Lanza otro flujo y espera | Código |
| Notificar | Aviso en la aplicación y por voz | Código |
| Prompt, Modelo | Configuran el paso de agente al que se conectan | Configuración |
| Agente IA | Asistente local, modelo por API o arnés | Agente |
| Revisión | Tarjeta de aprobación | Humano |

Un bloque sin ejecutor no se puede guardar en un flujo ejecutable.

## Ejecución
- Durable: cada paso se guarda al terminar; una ejecución se puede retomar tras cerrar la aplicación.
- En paralelo cuando los pasos no dependen entre sí.
- Cada ejecución tiene su id. Si toca código, trabaja en su propio worktree y rama.
- Estados de la ejecución: lista, en marcha, esperando decisión, detenida, terminada, fallida.
- Estados de un paso: pendiente, en marcha, verificando, hecho, saltado, bloqueado, fallido.

## Bucle dentro de cada tarea
Construir, comprobar, medir riesgo, revisar, corregir. Un paso no se cierra hasta que su `verify` pasa o se agotan los reintentos. La verificación no es una fase final: va dentro de cada paso.

## Puerta de riesgo (en código)
| Señal | Nivel |
|---|---|
| Solo textos, estilos o documentación | Bajo |
| Lógica en un módulo, con tests | Medio |
| Datos, permisos, autenticación, configuración, borrados, más de 10 archivos, fuera de la carpeta | Alto |

Bajo: sigue solo. Medio: sigue y pide revisión al final. Alto: se detiene y pide aprobación. La decide `risk.py` mirando el diff y las funciones usadas, no la opinión del agente.

## Cola de decisiones
Lo que no debe decidir un agente (producto, negocio, núcleo del proyecto) se anota con: pregunta, por qué importa, qué afecta, opciones, y si bloquea. Bloqueante: esa rama se para y las demás siguen. No bloqueante: se marca "revisar después". Al terminar, el informe lista todas con su estado.

## El asistente y los flujos
- Leer: `flow_list`, `flow_read`. El índice de flujos del proyecto va en su contexto.
- Mejorar: `flow_propose_patch` entrega un parche. El lienzo muestra las piezas nuevas con borde discontinuo y botones Aceptar y Rechazar. Aceptar crea una versión nueva.
- Seguir: `flow_run` y `flow_status`. Cuando el usuario pide algo que encaja con un flujo, el asistente lo propone en vez de improvisar.
- Elegir tamaño: pregunta simple, respuesta directa; cambio pequeño, "Cambio rápido"; trabajo largo, "Tarea larga autónoma".

## Plantillas iniciales
| Plantilla | Pasos |
|---|---|
| Cambio rápido | Contexto, plan breve, riesgo, construir con comprobación, registrar |
| Tarea larga autónoma | Especificación con rondas de preguntas, plan, tareas con bucle de verificación, cola de decisiones, informe final |
| Fábrica de software | Entrada, especificación consultando el cerebro, constructor con test primero, cuatro revisores en contexto limpio (seguridad, experiencia, interfaz, código) con modelos distintos, aprobador, puerta de riesgo, entrega |
| Ingesta de fuentes | Guardar original, leer, crear páginas, enlazar, contradicciones, informe |
| Consolidación del cerebro | Los siete pasos de la especificación 04 |

## Disparadores
Manual, desde el chat o por voz, programado, cambio en una carpeta.

## Aceptación
- "Cambio rápido" hace un cambio real en el propio AGRO con traza y evidencia por paso.
- Una ejecución interrumpida se retoma donde quedó.
- Dos ejecuciones en paralelo no se pisan archivos.
- El asistente añade un revisor a un flujo como propuesta y el usuario la acepta en el lienzo.
- Una decisión no bloqueante aparece en el informe final.
