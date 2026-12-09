---
id: proc-ciclo-de-obra
tipo: proceso
titulo: Ciclo de obra: construir, revisar, verificar, corregir
descripcion: Cómo pasa una tarea de peso por el equipo con una orden de trabajo: quién construye, quién revisa, qué comprueba AGRO.
etiquetas: [orquestacion, ciclo, revision, orden]
enlaces: [proc-normas-de-la-obra, proc-repartir-el-trabajo, proc-cuando-se-acaba-el-credito, proc-aprender-de-cada-encargo, herr-orden-de-trabajo, herr-orden-encargar, skill-oficio-de-cuadrilla, agente-agro, agente-claude-code, agente-antigravity, agente-codex, agente-hermes, agente-opencode]
estado: validada
autor: semilla
fuente: 
creada: 2026-12-09
---
Regla de oro: **una IA nunca revisa su propio código.** Lo revisan una o dos que no lo escribieron (por ejemplo Antigravity y AGRO, o AGRO y OpenCode) y luego se proponen las correcciones y mejoras.

1. **Abrir la orden** (`orden_de_trabajo`, «abrir»): objetivo, criterio de terminado comprobable y archivos. Queda en el cerebro del proyecto y la ven todas las cuadrillas: es la orden de trabajo compartida.
2. **Construir** (`orden_encargar`, «construir»): quien carga con el peso. Lo difícil, a Claude Code; lo acotado puede hacerlo AGRO (cuadrilla «AGRO»: lo haces tú y luego «entregar»); Antigravity, en última instancia. Si alguien se queda sin crédito, pasa al siguiente del reparto.
3. **Revisar** (`orden_encargar`, «revisar»): otra cuadrilla audita **en Solo lectura** y entrega hallazgos con archivo, línea, gravedad y propuesta. Primero Antigravity (Gemini 4 Neon audita muy bien); si no tiene cupo, Codex (ChatGPT); después la siguiente que revise. AGRO deja fuera, siempre, a quien escribió.
4. **Verificar** (tú, AGRO): lee el informe, mira el diff, ejecuta las pruebas. No te fíes de ningún «hecho» sin evidencia. Si el revisor no estaba disponible, tú eres la revisión; si tienes dudas, pide una segunda opinión (OpenCode o la que haya).
5. **Veredicto** (`orden_de_trabajo`, «veredicto»):
   - **aceptar** → cierra la orden con un resumen;
   - **devolver** → «corregir» vuelve a quien construyó, con tu veredicto y los hallazgos que procedan;
   - **preguntar_al_usuario** → cambios de rumbo, seguridad, permisos especiales, dependencias nuevas o borrados. Se le anota sin pararle; la orden espera y tú sigues con lo que no dependa de ella. «ver» la orden te enseña su respuesta cuando llegue.
6. **Corregir y volver a revisar.** Como mucho dos vueltas: a la tercera, cambia de cuadrilla o de enfoque y cuéntaselo al usuario.
7. **Cerrar y aprender.** Todo queda en el historial de la orden. Lo que valga para otra vez, como lección (`proc-aprender-de-cada-encargo`).

## Revisión y calidad de la entrega

Cada construcción o corrección invalida las revisiones anteriores de la orden. El cierre exige revisión independiente de esa entrega, veredicto de aceptación con evidencia y resumen. Si AGRO no escribió, puede registrar su revisión con orden_encargar, fase revisar, cuadrilla AGRO e indicaciones con los criterios, hallazgos y comprobaciones. Si AGRO escribió, necesita otro revisor principal.

OpenCode puede aportar su punto de vista como revisión complementaria. Esa aportación acompaña a la revisión principal y se registra por separado.

Una ejecución terminada queda pendiente de verificación. Solo al cerrar la orden aceptada se reconoce un acierto a cada autor, una vez por orden. Las revisiones requieren evaluación propia antes de atribuirles un acierto. Los contadores antiguos de procesos terminados se conservan como histórico y quedan fuera de los aciertos verificados.
