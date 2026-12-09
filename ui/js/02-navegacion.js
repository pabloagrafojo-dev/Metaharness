/* AGRO · Navegación entre vistas y proyectos.
 * Script clásico: comparte el ámbito global con los demás de ui/js, que se cargan en orden desde index.html. */
'use strict';

// ---------------------------------------------------------------------------
// 2. Navigation and workspaces
// ---------------------------------------------------------------------------
document.addEventListener('click', (event) => {
  const nav = event.target.closest('[data-page]');
  if (nav) showPage(nav.dataset.page);

  const go = trustedTarget(event, '[data-go]');
  if (go) showPage(go.dataset.go);

  const tab = event.target.closest('[data-workspace]');
  if (tab) {
    const close = event.target.closest('[data-close]');
    if (close) {
      event.stopPropagation();
      const targetName = close.dataset.close;
      if (state.workspaces.length === 1) return toast('Tiene que quedar al menos un proyecto.', 'warn');
      closeWorkspaceTab(targetName);
    } else { activateWorkspace(tab.dataset.workspace); }
  }

  if (event.target.closest('#addWorkspace') || event.target.closest('[data-action="add-workspace"]')) addWorkspace();
  if (event.target.closest('#workspaceContextButton')) showWorkspaceDetails();
  const projectCard = event.target.closest('[data-project]');
  if (projectCard) activateWorkspace(projectCard.dataset.project);
  const railScroll = event.target.closest('[data-rail-scroll]');
  if (railScroll) { const track = $(`#${railScroll.dataset.railScroll}`); if (track) track.scrollBy({ left: Number(railScroll.dataset.direction || 1) * track.clientWidth * .78, behavior: 'smooth' }); }
  if (event.target.closest('[data-modal-close]')) closeModal();
  if (event.target.closest('#sidebarToggle')) setSidebarCollapsed(!$('#sidebar').classList.contains('collapsed'));
});

// Quitar un proyecto de la lista: primero lo confirma el servidor; si falla, la interfaz no cambia. Va en la misma
// fila que los cambios de proyecto, para no cruzarse con uno a medias.
const closeWorkspaceTab = (targetName) => { workspaceQueue = workspaceQueue.then(async () => {
      const wasActive = state.workspace === targetName;
      if (wasActive && !leaveCodeEditor()) return;
      if (wasActive && typeof persistActiveWorkspaceData === 'function') persistActiveWorkspaceData();
      try { await callApi('/api/workspaces/remove', { name: targetName }); }
      catch (error) { return toast(error.message, 'warn'); }
      state.workspaces = state.workspaces.filter((item) => item !== targetName);
      delete workspaceProfiles[targetName];
      if (wasActive) {
        state.workspace = state.workspaces[0];
        if (typeof restoreWorkspaceData === 'function') restoreWorkspaceData(state.workspace);
        if (typeof switchBoardWorkspace === 'function') switchBoardWorkspace();
      }
      renderWorkspaceTabs();
      updateWorkspaceLabels();
      if (wasActive) {
        if (state.page === 'home') { renderCalendar(); renderHomeNotes(); }
        if (state.page === 'memory') { selectMemoryNode(state.selectedMemoryNode); renderMemory3D(); }
        if (state.page === 'flows') { renderFlowNodes(); renderFlowEdges(); renderProfiles(); requestAnimationFrame(() => applyFlowZoom('fit')); }
        if (state.page === 'code') { renderCodeFile(activeCodeFile); renderProjectChatUI(true); }
      }
      toast(`Proyecto «${targetName}» quitado de la lista. Su carpeta y su cerebro siguen intactos.`);
}); };
