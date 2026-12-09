/* AGRO · Ajustes, paleta de órdenes, avisos y atajos de teclado.
 * Script clásico: comparte el ámbito global con los demás de ui/js, que se cargan en orden desde index.html. */
'use strict';

// ---------------------------------------------------------------------------
// 8. Settings, command palette, notifications, keyboard shortcuts
// ---------------------------------------------------------------------------
$$('[data-settings-tab]').forEach((button) => button.addEventListener('click', () => {
  $$('[data-settings-tab]').forEach((tab) => tab.classList.toggle('active', tab === button));
  $$('[data-settings-pane]').forEach((pane) => pane.classList.toggle('hidden', pane.dataset.settingsPane !== button.dataset.settingsTab));
}));

// Tema y barra lateral se recuerdan entre sesiones (en este equipo).
const savedLook = (key, fallback) => { try { return localStorage.getItem(key) ?? fallback; } catch { return fallback; } };
const saveLook = (key, value) => { try { localStorage.setItem(key, value); } catch { /* sin almacenamiento: solo esta sesión */ } };
const applyTheme = (theme) => { document.body.classList.toggle('light', theme === 'light'); if ($('#themeSelect')) $('#themeSelect').value = theme; };
const setSidebarCollapsed = (collapsed) => {
  $('#sidebar')?.classList.toggle('collapsed', collapsed);
  if ($('#compactSidebar')) $('#compactSidebar').checked = collapsed;
  saveLook('agro.sidebar', collapsed ? 'compacta' : 'normal');
};
$('#themeSelect')?.addEventListener('change', (event) => {
  applyTheme(event.target.value);
  saveLook('agro.theme', event.target.value);
  toast(`Tema ${event.target.value === 'light' ? 'claro' : 'oscuro'} activado.`);
});
$('#compactSidebar')?.addEventListener('change', (event) => setSidebarCollapsed(event.target.checked));
applyTheme(savedLook('agro.theme', 'dark'));
if (savedLook('agro.sidebar', 'normal') === 'compacta') setSidebarCollapsed(true);

const openCommandPalette = () => {
  state.commandItems = [
    ...$$('[data-page]').map((button) => ({ label: `Abrir ${button.querySelector('b')?.textContent || button.dataset.page}`, page: button.dataset.page, kind: 'Pantalla' })),
    { label: 'Abrir proyecto', action: addWorkspace, kind: 'Acción' },
    { label: 'Crear nueva máquina', action: actionHandlers['flow-new'], kind: 'Acción' },
    { label: 'Guardar máquina', action: actionHandlers['flow-save'], kind: 'Acción' },
    { label: 'Añadir página al cerebro', action: actionHandlers['memory-add'], kind: 'Acción' },
    { label: 'Auto ordenar máquina', action: actionHandlers['flow-auto-layout'], kind: 'Acción' },
    { label: 'Crear máquina desde prompt', action: () => flowPromptBuilder(), kind: 'Acción' },
    { label: 'Buscar en memoria', action: () => openMemoryRecall(), kind: 'Acción' },
    { label: 'Explorar ventanas', action: () => openWindowGallery(), kind: 'Acción' },
    { label: 'Pausar rotación de memoria', action: () => $('#graphSpinToggle')?.click(), kind: 'Acción' }
  ];
  state.commandIndex = 0;
  $('#commandInput').value = '';
  renderCommandList('');
  $('#commandOverlay').classList.remove('hidden');
  $('#commandInput').focus();
};
const renderCommandList = (query) => {
  const filtered = state.commandItems.filter((item) => item.label.toLowerCase().includes(query.toLowerCase()));
  $('#commandList').innerHTML = filtered.map((item, index) => `<button class="command-item ${index === state.commandIndex ? 'active' : ''}" data-command-index="${index}"><span>${safeText(item.label)}</span><small>${safeText(item.kind)}</small></button>`).join('') || '<p class="modal-body-copy" style="padding:14px">No hay resultados.</p>';
  state.filteredCommands = filtered;
};
const runCommand = (index = state.commandIndex) => {
  const item = state.filteredCommands?.[index];
  if (!item) return;
  $('#commandOverlay').classList.add('hidden');
  if (item.page) showPage(item.page);
  if (item.action) item.action();
};
$('#commandButton')?.addEventListener('click', openCommandPalette);
$('#commandInput')?.addEventListener('input', (event) => { state.commandIndex = 0; renderCommandList(event.target.value); });
$('#commandList')?.addEventListener('click', (event) => {
  const item = event.target.closest('[data-command-index]');
  if (item) runCommand(Number(item.dataset.commandIndex));
});
const noticeIcons = { maquina: '⚙', duda: '?', propuesta: '✎' };
let notices = [];
const refreshNotices = async () => {
  try { notices = (await callApi('/api/notices')).notices; } catch (error) { return; }
  $('#notifications')?.classList.toggle('has-notices', notices.length > 0);
  $('#notifications')?.setAttribute('title', notices.length ? `Avisos (${notices.length})` : 'Avisos');
};
$('#notifications')?.addEventListener('click', async () => {
  await refreshNotices();
  const rows = notices.map((item, index) => `<button type="button" class="list-row" data-notice="${index}"><b>${noticeIcons[item.kind] || '•'} ${safeText(item.text)}</b><small>${safeText(item.detail)}</small></button>`).join('');
  showModal({ title: 'Avisos', body: rows || '<p class="modal-body-copy">No hay nada esperándote.</p>', confirm: 'Cerrar', hideCancel: true, onConfirm: closeModal });
});
$('#modalBody')?.addEventListener('click', async (event) => {
  const row = event.target.closest('[data-notice]'); if (!row) return;
  const item = notices[Number(row.dataset.notice)];
  closeModal();
  // La máquina puede ser de otro proyecto: primero se activa el suyo, si no se abriría la de igual nombre de este
  if (item.project && item.project !== state.workspace) await activateWorkspace(item.project);
  if (item.kind === 'maquina') { showPage('flows'); openSavedFlow(item.flow); } else showPage('home');
});
refreshNotices();
window.setInterval(refreshNotices, 60000);
$('#profileButton')?.addEventListener('click', () => showPage('settings'));
// Motor local: estado real, arranque y parada desde la píldora del modelo.
const engineLabels = { apagado: 'Motor apagado', arrancando: 'Motor arrancando…', listo: 'Motor listo', externo: 'Motor de otra aplicación', error: 'Motor con error' };
let engineTimer = 0;
const showEngineStatus = (status) => {
  const label = engineLabels[status.state] || status.state;
  state.model = status.model || 'Sin modelo';
  $('#modelName').textContent = state.model;
  $('#aiModelLabel').textContent = state.model;
  $('.engine-state').innerHTML = '<i class="status-dot' + (status.state === 'listo' || status.state === 'externo' ? '' : ' warn') + '"></i> ' + safeText(label);
  $('.engine-card b').textContent = label;
  $('#statusEngine') && ($('#statusEngine').textContent = `${label}${status.model ? ` · ${status.model}` : ''}`);
  $('.engine-card .status-dot').className = 'status-dot' + (status.state === 'listo' || status.state === 'externo' ? '' : ' warn');
  $('.engine-card small').textContent = status.whole_gpu ? 'llama.cpp · todo en la GPU'
    : status.expert_cache_mib ? 'llama.cpp · caché de expertos ' + Math.round(status.expert_cache_mib / 1024) + ' GB' : 'llama.cpp';
  window.clearTimeout(engineTimer);
  if (status.state === 'arrancando') engineTimer = window.setTimeout(refreshEngine, 2000);
};
const refreshEngine = async () => {
  try { showEngineStatus(await localRequest('/api/engine/status')); }
  catch (error) { showEngineStatus({ state: 'error', model: 'Sin conexión' }); }
};
const engineAction = async (action) => {
  closeModal();
  try { showEngineStatus(await localRequest('/api/engine/' + action, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: '{}' })); }
  catch (error) { toast(error.message, 'warn'); }
};
const openEnginePanel = async () => {
  let status;
  try { status = await localRequest('/api/engine/status'); } catch (error) { return toast(error.message, 'warn'); }
  showEngineStatus(status);
  const running = status.state === 'listo' || status.state === 'arrancando';
  const rows = [['Estado', engineLabels[status.state] || status.state], ['Modelo', status.model || '—'],
    ['Caché de expertos', status.expert_cache_mib ? status.expert_cache_mib + ' MiB' : '—'],
    ['VRAM libre', status.free_vram_mib == null ? '—' : status.free_vram_mib + ' MiB']];
  const body = '<dl class="engine-facts">' + rows.map(([key, value]) => '<dt>' + safeText(key) + '</dt><dd>' + safeText(value) + '</dd>').join('') + '</dl>'
    + (status.detail ? '<p class="modal-body-copy">' + safeText(status.detail) + '</p>' : '')
    + (status.state === 'externo' ? '<p class="modal-body-copy">Lo sirve otra aplicación (por ejemplo Hermes). AGRO lo usa, pero no lo apaga.</p>' : '');
  showModal({ title: 'Motor local', body, confirm: running ? 'Parar el motor' : 'Arrancar el motor', cancel: 'Cerrar',
    onConfirm: () => engineAction(running ? 'stop' : 'start'), hideCancel: false });
  if (status.state === 'externo') $('#modalConfirm').classList.add('hidden');
};
$('#modelButton')?.addEventListener('click', openEnginePanel);
refreshEngine();
// El motor también lo arrancan el asistente, las máquinas o otra aplicación: el estado se repasa solo.
window.setInterval(refreshEngine, 15000);
window.addEventListener('focus', refreshEngine);

$('#modalClose')?.addEventListener('click', dismissModal);
$('#modalCancel')?.addEventListener('click', dismissModal);
$('#modalBackdrop')?.addEventListener('click', (event) => { if (event.target.id === 'modalBackdrop') dismissModal(); });
$('#modalConfirm')?.addEventListener('click', () => { if (typeof state.modalAction === 'function') state.modalAction(); else closeModal(); });

document.addEventListener('keydown', (event) => {
  if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === 'k') { event.preventDefault(); openCommandPalette(); }
  if ((event.ctrlKey || event.metaKey) && event.key === 'Enter' && state.page === 'development') { event.preventDefault(); $('#devComposer')?.requestSubmit(); }
  if (event.key === 'Escape') {
    dismissModal(); $('#commandOverlay').classList.add('hidden');
    if ($('#memoryGraphPanel')?.classList.contains('graph-fullscreen')) { $('#memoryGraphPanel').classList.remove('graph-fullscreen'); document.body.classList.remove('graph-fullscreen-active'); $('#graphFullscreen')?.classList.remove('active'); }
  }
  if (!$('#commandOverlay').classList.contains('hidden')) {
    if (event.key === 'ArrowDown') { event.preventDefault(); state.commandIndex = Math.min((state.filteredCommands?.length || 1) - 1, state.commandIndex + 1); renderCommandList($('#commandInput').value); }
    if (event.key === 'ArrowUp') { event.preventDefault(); state.commandIndex = Math.max(0, state.commandIndex - 1); renderCommandList($('#commandInput').value); }
    if (event.key === 'Enter') { event.preventDefault(); runCommand(); }
  }
});

const downloadJSON = (data, filename) => {
  const blob = new Blob([JSON.stringify(data, null, 2)], { type: 'application/json' });
  const url = URL.createObjectURL(blob);
  const link = document.createElement('a');
  link.href = url;
  link.download = filename;
  link.click();
  URL.revokeObjectURL(url);
  toast(`Archivo ${filename} preparado.`);
};

// Nombre del dueño: lo usa AGRO para llamarte por tu nombre (data/perfil.json).
const loadOwnerName = async () => { try { const field = $('#ownerName'); if (field) field.value = (await callApi('/api/profile')).nombre || ''; } catch (error) { /* sin nombre, AGRO dice «tú» */ } };
document.querySelector('[data-settings-tab="appearance"]')?.addEventListener('click', loadOwnerName);
$('#ownerName')?.addEventListener('change', async (event) => {
  try { const saved = await callApi('/api/profile/save', { nombre: event.target.value }); toast(saved.nombre ? `AGRO te llamará ${saved.nombre}.` : 'Sin nombre: AGRO te tratará de tú.'); }
  catch (error) { toast(error.message, 'warn'); }
});
