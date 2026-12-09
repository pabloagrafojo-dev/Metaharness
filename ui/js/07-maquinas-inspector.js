/* AGRO · Máquinas: controles del inspector y zoom del lienzo.
 * Script clásico: comparte el ámbito global con los demás de ui/js, que se cargan en orden desde index.html. */
'use strict';

// ---------------------------------------------------------------------------
// 4c. Workflow inspector controls and canvas zoom
// ---------------------------------------------------------------------------
$$('[data-flow-inspector]').forEach((button) => button.addEventListener('click', () => {
  $$('[data-flow-inspector]').forEach((tab) => tab.classList.toggle('active', tab === button));
  $$('[data-flow-inspector-pane]').forEach((pane) => pane.classList.toggle('hidden', pane.dataset.flowInspectorPane !== button.dataset.flowInspector));
}));
let flowZoom = 1;
let flowInitialFitDone = false;
const applyFlowZoom = (action) => {
  const canvas = $('#flowCanvas');
  const stage = $('#flowStage');
  if (!canvas || !stage) return;
  if (action === 'fit') {
    const width = Math.max(900, ...state.flowNodes.map((node) => node.x + flowNodeWidth + 70));
    const height = Math.max(760, ...state.flowNodes.map((node) => node.y + flowNodeHeight + 90));
    stage.style.width = `${width}px`;
    stage.style.height = `${height}px`;
    // Fit the graph vertically, not horizontally. A long machine remains
    // readable at node scale and is explored with the horizontal filmstrip-like canvas.
    flowZoom = Math.max(.90, Math.min(1.02, (canvas.clientHeight - 34) / height));
    canvas.scrollTo({ left: 0, top: 0, behavior: 'auto' });
  } else {
    flowZoom = Math.max(.45, Math.min(1.4, flowZoom + (action === 'in' ? .1 : -.1)));
  }
  stage.style.transform = `scale(${flowZoom})`;
  const flowSvg = $('#flowLines');
  if (flowSvg) flowSvg.setAttribute('viewBox', `0 0 ${parseFloat(stage.style.width) || stage.offsetWidth} ${parseFloat(stage.style.height) || stage.offsetHeight}`);
  $('#flowZoomLabel').textContent = `${Math.round(flowZoom * 100)}%`;
  canvas.style.backgroundSize = `${20 * flowZoom}px ${20 * flowZoom}px, auto`;
};
$$('[data-flow-zoom]').forEach((button) => button.addEventListener('click', () => {
  applyFlowZoom(button.dataset.flowZoom);
}));
$('#flowPaletteToggle')?.addEventListener('click', (event) => {
  const layout = $('#flowLayout');
  const collapsed = layout.classList.toggle('palette-collapsed');
  event.currentTarget.classList.toggle('active', !collapsed);
  event.currentTarget.textContent = collapsed ? '▦ Mostrar bloques' : '▦ Bloques';
  toast(collapsed ? 'Biblioteca de bloques oculta.' : 'Biblioteca de bloques visible.');
});
$('#flowInspectorToggle')?.addEventListener('click', (event) => {
  const layout = $('#flowLayout');
  const collapsed = layout.classList.toggle('inspector-collapsed');
  event.currentTarget.classList.toggle('active', !collapsed);
  event.currentTarget.textContent = collapsed ? '☷ Mostrar inspector' : '☷ Inspector';
  toast(collapsed ? 'Inspector oculto: lienzo ampliado.' : 'Inspector visible.');
});
$('#flowFullscreenToggle')?.addEventListener('click', (event) => {
  const layout = $('#flowLayout');
  const expanded = layout.classList.toggle('flow-fullscreen');
  document.body.classList.toggle('flow-fullscreen-active', expanded);
  event.currentTarget.classList.toggle('active', expanded);
  event.currentTarget.title = expanded ? 'Salir de pantalla ampliada' : 'Expandir editor';
  event.currentTarget.textContent = expanded ? '×' : '⛶';
  requestAnimationFrame(() => applyFlowZoom('fit'));
});
