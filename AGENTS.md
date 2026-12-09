# Metaharness · Instrucciones para quien programe

Vale para cualquier programador, persona o agente. Claude Code lee este archivo a través de `CLAUDE.md`.

## Antes de tocar nada
1. Lee `CONVENCIONES.md` y `docs/DECISIONES.md`.
2. Lee `docs/ARQUITECTURA.md` y la especificación de tu rama en `docs/specs/`.
3. Lee los archivos que vas a cambiar y dos o tres vecinos.
4. Di en una línea: "Estamos en X, el siguiente paso es Y".

## Cómo se trabaja
- Tarea por tarea, cada una en su rama.
- Cada tarea: leer, cambio mínimo, verificar, anotar la evidencia, marcar el estado.
- Una tarea solo es HECHA_VERIFICADA con la orden ejecutada y su resultado.
- Máximo tres intentos de arreglar lo mismo. Al tercero se revierte y se replantea.
- Se mueve y se parte el código existente. No se reescribe desde cero.
- Al cerrar cada rama: revisión con contexto limpio y el informe de cierre.

## Cuándo parar y preguntar al usuario
- Borrar archivos, datos o historial.
- Añadir una dependencia o cambiar el alcance.
- Tocar algo fuera de esta carpeta: configuración de Hermes u otros arneses, carpeta de modelos, carpeta común de memoria.
- Descargar o instalar algo.
- Una decisión de producto que no esté en `docs/DECISIONES.md`.

Lo que no bloquea se anota como decisión pendiente en `docs/DECISIONES.md` y se sigue con otra tarea.

## Informe de cierre de rama
Hecho · Pendiente · Riesgo · Evidencia · Siguiente paso.
