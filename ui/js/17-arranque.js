/* AGRO · Primer dibujado de la interfaz.
 * Script clásico: comparte el ámbito global con los demás de ui/js, que se cargan en orden desde index.html. */
'use strict';

// ---------------------------------------------------------------------------
// 9. Initial render
// ---------------------------------------------------------------------------
// Primero se sabe qué proyecto está activo; después se dibuja lo que depende de él (notas, agenda, pizarra).
// Antes se dibujaba con el proyecto por defecto y podía pisar las notas guardadas del de verdad.
renderWorkspaceTabs();
updateWorkspaceLabels();
const workspaceReady = loadWorkspaces()
  .catch((error) => toast(`Error al cargar el proyecto: ${error.message}`, 'warn'))
  .then(() => { renderCalendar(); renderHomeNotes(); renderBoard(); });
renderMemoryGraph();
const flowStageInitial = $('#flowStage'); if (flowStageInitial) { flowStageInitial.style.width = '4400px'; flowStageInitial.style.height = '980px'; }
renderFlowNodes();
// Start with an unobstructed workflow canvas. Selecting a node opens its inspector.
// The initial selection highlight remains visible without forcing the drawer open.
renderProfiles();
renderProjectChatUI(false);
showPage('home');
renderHomeDeck();
const clock = $('#clock');
const updateClock = () => { if (clock) clock.textContent = new Date().toLocaleTimeString('es-ES', { hour: '2-digit', minute: '2-digit' }); };
updateClock();
window.setInterval(updateClock, 30_000);
