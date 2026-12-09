/* AGRO · Acciones de los botones y controles delegados.
 * Script clásico: comparte el ámbito global con los demás de ui/js, que se cargan en orden desde index.html. */
'use strict';

// ---------------------------------------------------------------------------
// 7. Dialog actions and delegated controls
// ---------------------------------------------------------------------------
const actionHandlers = {
  'dev-refresh': () => refreshDevelopment(),
  'memory-review': async () => {
    try {
      const [report, { pending }] = await Promise.all([callApi('/api/brain/review'), callApi('/api/brain/pending')]);
      homePendingItems = pending;
      const list = (items, render) => items.length ? `<ul>${items.map(render).join('')}</ul>` : '<p class="muted">Nada.</p>';
      showModal({ title: `Revisión del cerebro · ${report.pages} páginas`, hideCancel: true, confirm: 'Cerrar', body: `<div class="rich-text brain-page-body">
        <p><b>Propuestas por revisar</b></p>${pending.length ? pending.map((item, index) => `<button class="pending-row" data-proposal="${index}"><span><b>${safeText(item.title)}</b><small>${safeText(item.typeName)} · ${safeText(item.author)}</small></span><em>Revisar</em></button>`).join('') : '<p class="muted">Ninguna.</p>'}
        <p><b>Enlaces rotos</b></p>${list(report.broken_links, (item) => `<li>${safeText(item.page)} → ${safeText(item.link)}</li>`)}
        <p><b>Páginas huérfanas</b> (sin enlaces)</p>${list(report.orphans, (key) => `<li>${safeText(key)}</li>`)}
        <p><b>Posibles duplicados</b></p>${list(report.possible_duplicates, (item) => `<li>${safeText(item.a)} ≈ ${safeText(item.b)} (${Math.round(item.similarity * 100)} %)</li>`)}
        <p><b>Páginas demasiado largas</b></p>${list(report.long_pages, (key) => `<li>${safeText(key)}</li>`)}</div>` });
    } catch (error) { toast(error.message, 'warn'); }
  },
  'memory-add': () => showModal({
    title: 'Añadir al cerebro',
    body: '<div class="field"><label>Título</label><input id="newMemoryTitle" placeholder="Una idea por página"></div><div class="field"><label>Tipo</label><select id="newMemoryType"><option value="concepto">Concepto</option><option value="proceso">Proceso</option><option value="decision">Decisión</option><option value="arquitectura">Arquitectura</option><option value="skill">Skill</option><option value="herramienta">Herramienta</option><option value="agente">Agente</option><option value="preferencia">Preferencia</option><option value="pregunta">Pregunta resuelta</option></select></div><div class="field"><label>Ámbito</label><select id="newMemoryScope"><option value="proyecto">Este proyecto</option><option value="global">Global</option></select></div><div class="field"><label>Descripción (cuándo leerla)</label><input id="newMemoryDesc"></div><div class="field"><label>Contenido</label><textarea id="newMemoryBody" rows="6"></textarea></div>',
    confirm: 'Guardar',
    onConfirm: async () => {
      const title = $('#newMemoryTitle').value.trim();
      const body = $('#newMemoryBody').value.trim();
      if (!title || !body) return toast('Escribe el título y el contenido.', 'warn');
      const payload = { tipo: $('#newMemoryType').value, titulo: title, descripcion: $('#newMemoryDesc').value.trim(), contenido: body, ambito: $('#newMemoryScope').value };
      const response = await fetch('/api/brain/write', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(payload) });
      const answer = await response.json();
      if (!response.ok) return toast(answer.error || 'No se pudo guardar.', 'warn');
      closeModal(); showPage('memory'); state.selectedMemoryNode = answer.key; await loadBrain();
      toast(`Guardada en el cerebro: ${title}.`);
    }
  }),
  'memory-source': () => { const node = memoryNodes.find((item) => item.id === state.selectedMemoryNode); toast(node ? `Origen: ${node.source}` : 'Selecciona una página.'); },
  'flow-new': () => showModal({ title: 'Nueva máquina de trabajo', body: '<div class="field"><label>Nombre del perfil</label><input id="newFlowName" placeholder="Ej. Auditoría de seguridad"></div><div class="field"><label>Descripción</label><textarea id="newFlowDescription" rows="3" placeholder="Qué hará esta máquina…"></textarea></div>', confirm: 'Crear máquina', onConfirm: () => { const name = $('#newFlowName').value.trim(); if (!name) return toast('Escribe un nombre.', 'warn'); recordFlow(); currentFlowId = ''; state.flowName = name; state.flowNodes = [makeFlowNode('new-start','start',300,210,'Inicio','Recibir petición','Orquestador'),makeFlowNode('new-end','end',760,210,'Final','Cerrar y registrar resultado','QA')]; state.flowEdges = [['new-start','new-end']]; state.selectedFlowNode = 'new-start'; $('#flowNameLabel').textContent = name; closeModal(); renderFlowNodes(); selectFlowNode('new-start'); applyFlowZoom('fit'); toast(`Máquina «${name}» creada. Añade bloques desde la biblioteca.`); } }),
  'flow-connect': () => setFlowConnectMode(),
  'flow-auto-layout': autoLayoutFlow,
  'flow-save': saveFlowVersion,
  'flow-validate': openFlowValidation,
  'flow-versions': showFlowVersions,
  'flow-run': () => startFlowRun(),
  'flow-stop': () => stopFlowRun(),
  'flow-template': () => showFlowTemplates(),
  'flow-schedule': () => saveFlowSchedule(),
  'connector-add': () => editConnector(),
  'memory-activity': () => showBrainActivity(),
  'backup-now': async () => { try { renderBackups(await callApi('/api/backups/create', {})); toast('Copia hecha.'); } catch (error) { toast(error.message, 'warn'); } },
  'engine-save': () => saveEngineSettings(),
  'provider-save': async () => {
    try {
      await callApi('/api/providers/save', { name: $('#providerName').value, base_url: $('#providerUrl').value, model: $('#providerModel').value, key: $('#providerKey').value });
      $('#providerKey').value = '';
      toast('Proveedor guardado.'); renderProviders();
    } catch (error) { toast(error.message, 'warn'); }
  },
  'download-start': async () => {
    const extra = $('#dlExtra').value.trim();
    try { await callApi('/api/downloads/start', { repo: $('#dlRepo').value.trim(), folder: $('#dlFolder').value.trim(), extra: extra ? [extra] : [] }); renderDownloads(); }
    catch (error) { toast(error.message, 'warn'); }
  },
  'engine-panel': () => openEnginePanel(),
  'engine-restart': async () => {
    toast('Reiniciando el motor…');
    try { await callApi('/api/engine/restart', {}); toast('Motor listo con los ajustes guardados.'); refreshEngine(); renderSettings(); }
    catch (error) { toast(error.message, 'warn'); renderSettings(); }
  },
  'engine-measure': async () => {
    toast('Midiendo velocidad: tarda alrededor de un minuto…');
    try {
      const result = await callApi('/api/engine/measure', {});
      toast(`Escribe a ${result.write_tok_s} tok/s y lee a ${result.read_tok_s} tok/s.`);
      renderSettings();
    } catch (error) { toast(error.message, 'warn'); }
  },
  'skill-create': () => { actionHandlers['memory-add'](); $('#newMemoryType').value = 'skill'; },
  'repo-refresh': () => renderRepository(),
};

document.addEventListener('click', (event) => {
  const action = trustedTarget(event, '[data-action]');
  if (action && actionHandlers[action.dataset.action]) actionHandlers[action.dataset.action]();
  const staticToast = event.target.closest('[data-toast]');
  if (staticToast) toast(staticToast.dataset.toast);

  const profile = event.target.closest('[data-profile]');
  if (profile) openSavedFlow(profile.dataset.profile);
});

const renderProfiles = () => {
  $('#profileList').innerHTML = state.savedProfiles.length
    ? state.savedProfiles.map((flow) => `<button class="profile-row ${flow.name === state.flowName ? 'active' : ''}" data-profile="${safeText(flow.id)}">◈ ${safeText(flow.name)} <small>v${finiteNumber(flow.version)}</small></button>`).join('')
    : '<p class="muted">Todavía no hay máquinas guardadas en este proyecto.</p>';
};
