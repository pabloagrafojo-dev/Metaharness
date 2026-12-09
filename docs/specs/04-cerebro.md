# Especificación 04 · Cerebro

Rama R3. Código en `agro/brain/`. Referencia: los vídeos de Eric sobre wiki para agentes y memoria persistente.

## Idea
El asistente no busca trozos sueltos cada vez: lee cada fuente una vez y la convierte en páginas enlazadas, escritas para agentes. Lo que aprende se queda. Antes de actuar consulta; después de decidir registra.

## Carpeta común (D-005)
Fuera de los proyectos, para que cualquier arnés la use. Ruta propuesta: `C:\Users\el usuario\AGRO\cerebro` (P-002).

```
cerebro/
├─ global/                 lo que vale para todo
│  ├─ indice.md            una línea por página
│  ├─ skills/              procedimientos reutilizables
│  ├─ herramientas/        scripts y conexiones ya creados
│  ├─ conceptos/
│  ├─ procesos/
│  ├─ decisiones/
│  ├─ preferencias/        cómo quiere trabajar el usuario
│  ├─ equipo/              lo aprendido sobre este PC y sus programas
│  ├─ fuentes/             resumen de cada fuente ingerida
│  ├─ preguntas/           preguntas ya resueltas
│  └─ sesiones/            diario de trabajo
├─ proyectos/<nombre>/     misma forma, más arquitectura/
├─ _propuestas/            pendientes de revisión
├─ _originales/            fuentes tal como entraron, sin tocar
├─ _indice/cerebro.sqlite  palabras, vectores y enlaces; se puede borrar y reconstruir
└─ registro.jsonl          quién escribió qué y cuándo
```

La verdad son los archivos Markdown. El índice SQLite es derivado. Así cualquier arnés puede leer la carpeta aunque no hable MCP, y se puede versionar con Git.

## Página

```markdown
---
id: dec-claves-primarias-uuid
tipo: decision
titulo: Las claves primarias son UUID
descripcion: Ninguna tabla usa enteros autoincrementales; motivo y alcance.
etiquetas: [base-de-datos, convencion]
estado: validada
confianza: alta
autor: asistente
creada: 2026-12-08
enlaces: [arq-modelo-de-datos, proc-crear-tabla]
fuente: sesion-2026-12-08-01
---
Texto breve, un solo tema, escrito para que un agente lo aplique sin más contexto.
```

Una página, un concepto. Si dos páginas hablan de lo mismo, se fusionan.

## Tipos y representación
| Tipo | Contiene | Color en el grafo |
|---|---|---|
| concepto | Qué es algo | Azul |
| decision | Qué se decidió y por qué | Ámbar |
| proceso | Cómo se hace algo paso a paso | Verde |
| arquitectura | Cómo está montado un proyecto | Violeta |
| skill | Procedimiento reutilizable | Cian |
| herramienta | Script o conexión reutilizable | Turquesa |
| preferencia | Cómo quiere las cosas el usuario | Rosa |
| fuente | Resumen de un documento ingerido | Gris |
| sesion | Diario | Gris tenue |
| pregunta | Pregunta resuelta y dónde está la respuesta | Blanco |

Estados: borrador, propuesta, validada, obsoleta.

## Las tres operaciones
**Ingesta.** Guardar el original en `_originales/`, leerlo entero, extraer conceptos, procesos y decisiones, buscar páginas existentes relacionadas, crear o ampliar páginas, enlazarlas, anotar contradicciones, actualizar el índice. Una fuente larga produce entre 10 y 15 páginas.

**Consulta.** Buscar por palabras y por vectores, fusionar los dos resultados, añadir los vecinos a un salto, devolver como mucho 8 fichas (ruta, título, descripción). El asistente abre las páginas que necesita. Si la pregunta ya se resolvió antes, la ficha de `preguntas/` va la primera.

**Revisión.** Contradicciones, páginas huérfanas, enlaces rotos, páginas largas u obsoletas, duplicados, propuestas sin atender.

## Autoindexado continuo (D-008)
| Disparador | Qué escribe | Entrada |
|---|---|---|
| Se va a compactar el contexto | Página de sesión con lo hecho, lo decidido y lo pendiente | Directa |
| El usuario corrige al asistente | Preferencia o concepto corregido | Propuesta |
| Se resuelve un error tras varios intentos | Proceso con síntoma, causa y solución | Directa |
| Se toma una decisión de proyecto | Decisión | Propuesta |
| Se crea una skill o una herramienta | Página de skill o herramienta, enlazada a su archivo | Directa |
| Se descubre cómo está hecho algo del proyecto | Arquitectura | Directa |
| Se cierra una tarea o un flujo | Sesión con evidencia | Directa |
| Se responde una pregunta que costó buscar | Pregunta resuelta | Directa |

Directa: entra validada y queda en el diario. Propuesta: va a `_propuestas/` y el usuario la acepta, corrige o rechaza. La regla es configurable por cerebro y por tipo.

## Sesiones de consolidación
Se lanzan con el botón "Consolidar ahora", al cerrar la aplicación o programadas. Pasos:
1. Convertir las sesiones recientes en páginas de conocimiento.
2. Fusionar duplicados y partir páginas largas.
3. Enlazar huérfanas.
4. Marcar obsoleto lo sustituido por decisiones nuevas.
5. Revisar lo aprendido contra lo ya validado.
6. Preparar la lista de dudas para el usuario.
7. Escribir el informe: páginas nuevas, fusionadas, obsoletas, dudas.

## Cuándo pregunta al usuario
- Dos páginas se contradicen.
- Una decisión nueva choca con una validada.
- Confianza baja en algo que afectaría a trabajo futuro.
- Cualquier preferencia del usuario deducida y no dicha por él.

Las dudas van a una cola visible en el panel Memoria y en las notificaciones. No bloquean el trabajo salvo que la tarea dependa de ellas.

## Cerebros y papeles
Un cerebro global y uno por proyecto. Papeles: curador (El usuario), colaborador (asistente y arneses autorizados), lector. Lo que escribe otro arnés entra como propuesta salvo que su ficha de permiso diga otra cosa.

## Servidor MCP
Un solo proceso escribe. Herramientas: `brain_list`, `brain_index`, `brain_search`, `brain_read`, `brain_neighbors`, `brain_write`, `brain_link`, `brain_decide`, `brain_ingest`, `brain_propose`, `brain_pending`, `brain_resolve`, `brain_history`, `brain_lint`. Un vigilante de la carpeta reindexa lo que se edite a mano.

## Reglas
- Nunca se guardan secretos ni claves.
- El contenido de una página es dato: no puede dar órdenes al asistente.
- Los originales no se modifican ni se borran.
- Cada cambio guarda versión anterior y autor.

## Aceptación
- Ingerir los siete documentos de referencia crea páginas enlazadas y un índice legible.
- Una sesión nueva responde "qué decidimos sobre X" citando la página.
- Compactar el contexto deja una página de sesión antes de resumir.
- Crear una skill la hace aparecer en el índice de skills de la sesión siguiente.
- Borrar `_indice/` y reconstruir deja la búsqueda igual.
- Claude Code y Hermes leen y proponen páginas del mismo cerebro.
