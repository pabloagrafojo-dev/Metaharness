/* AGRO · Skills, conectores y repositorio.
 * Script clásico: comparte el ámbito global con los demás de ui/js, que se cargan en orden desde index.html. */
'use strict';

// ---------------------------------------------------------------------------
// 6. Skills, connectors, and repository
// ---------------------------------------------------------------------------
const riskNames = { read: 'Lectura', memory: 'Cerebro', write: 'Escritura', external: 'Efecto externo', explicit: 'Permiso explícito' };
const renderSkills = async () => {
  const grid = $('#skillGrid'); if (!grid) return;
  const search = ($('#skillSearch')?.value || '').trim().toLowerCase();
  try {
    const { pages } = await callApi(`/api/brain/list?tipo=skill&ambito=${encodeURIComponent($('#skillCategory')?.value || 'todo')}`);
    const visible = pages.filter((page) => `${page.title} ${page.description}`.toLowerCase().includes(search));
    $('#skillCount').textContent = `${pages.length} skills`;
    grid.innerHTML = visible.length ? visible.map((page) => `<article class="panel resource-card" data-brain-key="${safeText(page.key)}"><div class="resource-top"><span class="resource-icon">✦</span><span class="badge ${page.brain === 'global' ? 'good' : 'blue'}">${page.brain === 'global' ? 'Global' : 'Proyecto'}</span></div><h3>${safeText(page.title)}</h3><p>${safeText(page.description)}</p><div class="resource-foot"><small>${safeText(page.author || '')}</small><button class="btn small" data-open-brain="${safeText(page.key)}">Leer</button></div></article>`).join('')
      : '<div class="empty-state"><b>No hay skills que coincidan</b><small>Crea una o pide a AGRO que guarde un procedimiento que haya funcionado.</small></div>';
  } catch (error) { grid.innerHTML = `<p class="muted">${safeText(error.message)}</p>`; }
};
const openBrainPage = async (key) => {
  try {
    const page = await callApi(`/api/brain/page?key=${encodeURIComponent(key)}`);
    showModal({ title: page.title, body: `<p class="modal-body-copy">${safeText(page.typeName)} · ${safeText(page.brain)} · ${safeText(page.author)}</p><div class="rich-text brain-page-body">${renderRichText(page.body)}</div>` });
  } catch (error) { toast(error.message, 'warn'); }
};
$('#skillSearch')?.addEventListener('input', renderSkills);
$('#skillCategory')?.addEventListener('change', renderSkills);
$('#skillGrid')?.addEventListener('click', (event) => {
  const button = event.target.closest('[data-open-brain]');
  if (button) openBrainPage(button.dataset.openBrain);
});
const connectorStates = { conectado: 'Conectado', error: 'Con error', apagado: 'Sin arrancar' };
let connectorItems = [];
const renderConnectorList = (items) => {
  connectorItems = items;
  $('#connectorList').innerHTML = items.length ? items.map((item, index) => `<article class="panel connector-card"><div class="resource-top"><b>${safeText(item.name)}</b><span class="badge ${item.state === 'error' ? 'red' : item.state === 'conectado' ? 'green' : ''}">${safeText(connectorStates[item.state] || item.state)}</span></div><code>${safeText([item.command, ...item.args].join(' '))}</code>${item.env.length ? `<small>Variables (en el Administrador de credenciales): ${safeText(item.env.join(', '))}</small>` : ''}${item.error ? `<p class="muted">${safeText(item.error)}</p>` : ''}${item.tools.length ? `<ul class="connector-tools">${item.tools.map((tool) => `<li><b>${safeText(tool.name)}</b> ${safeText(tool.description.replace(/^\[Conector [^\]]+\]\s*/, ''))}</li>`).join('')}</ul>` : ''}<div class="panel-actions"><button class="btn small" data-connector-retry="${index}">Conectar</button><button class="btn small" data-connector-edit="${index}">Editar</button><button class="btn danger small" data-connector-remove="${index}">Quitar</button></div></article>`).join('')
    : '<div class="empty-state connectors-empty"><strong>⌁</strong><b>Ningún conector todavía</b><small>Añade un servidor MCP (por ejemplo, uno de GitHub o de tu calendario) y sus herramientas aparecerán aquí y en el inventario de AGRO.</small></div>';
};
const editConnector = (item = null) => showModal({ title: item ? `Conector ${item.name}` : 'Añadir conector MCP',
  body: `<div class="field"><label for="connectorName">Nombre</label><input id="connectorName" value="${safeText(item?.name || '')}" ${item ? 'readonly' : ''} placeholder="github"></div><div class="field"><label for="connectorCommand">Programa</label><input id="connectorCommand" value="${safeText(item?.command || '')}" placeholder="npx"></div><div class="field"><label for="connectorArgs">Argumentos (uno por línea)</label><textarea id="connectorArgs" rows="3" placeholder="-y\n@modelcontextprotocol/server-github">${safeText((item?.args || []).join('\n'))}</textarea></div><div class="field"><label for="connectorEnv">Variables secretas (NOMBRE=valor, una por línea)</label><textarea id="connectorEnv" rows="2" placeholder="GITHUB_TOKEN=…">${safeText((item?.env || []).map((name) => `${name}=`).join('\n'))}</textarea><small class="muted">Los valores van al Administrador de credenciales de Windows. Deja el valor vacío para conservar el guardado.</small></div>`,
  confirm: 'Guardar y conectar', onConfirm: async () => {
    const env = Object.fromEntries($('#connectorEnv').value.split('\n').map((line) => line.trim()).filter(Boolean).map((line) => line.includes('=') ? [line.slice(0, line.indexOf('=')).trim(), line.slice(line.indexOf('=') + 1)] : [line.trim(), '']));
    const payload = { name: $('#connectorName').value.trim(), command: $('#connectorCommand').value.trim(), args: $('#connectorArgs').value.split('\n').map((arg) => arg.trim()).filter(Boolean), env };
    try { closeModal(); toast('Conectando…'); renderConnectorList((await callApi('/api/connectors/save', payload)).connectors); }
    catch (error) { toast(error.message, 'warn'); }
  } });
$('#connectorList')?.addEventListener('click', async (event) => {
  const button = event.target.closest('[data-connector-retry], [data-connector-edit], [data-connector-remove]'); if (!button) return;
  const item = connectorItems[Number(button.dataset.connectorRetry ?? button.dataset.connectorEdit ?? button.dataset.connectorRemove)];
  if (button.dataset.connectorEdit !== undefined) return editConnector(item);
  try {
    if (button.dataset.connectorRetry !== undefined) { toast('Conectando…'); renderConnectorList((await callApi('/api/connectors/connect', { name: item.name })).connectors); }
    else showModal({ title: `Quitar ${item.name}`, body: '<p class="modal-body-copy">Se quita el conector y se borran sus variables del Administrador de credenciales.</p>', confirm: 'Quitar', onConfirm: async () => { closeModal(); try { renderConnectorList((await callApi('/api/connectors/remove', { name: item.name })).connectors); } catch (error) { toast(error.message, 'warn'); } } });
  } catch (error) { toast(error.message, 'warn'); }
});
const renderConnectors = async () => {
  try { renderConnectorList((await callApi('/api/connectors')).connectors); } catch (error) { $('#connectorList').innerHTML = `<p class="muted">${safeText(error.message)}</p>`; }
  const grid = $('#connectorGrid'); if (!grid) return;
  try {
    const { tools } = await callApi('/api/agent/tools');
    grid.innerHTML = tools.map((tool) => `<article class="panel resource-card"><div class="resource-top"><span class="resource-icon">⌘</span><span class="badge">${safeText(riskNames[tool.risk] || tool.risk)}</span></div><h3>${safeText(tool.name)}</h3><p>${safeText(tool.description)}</p></article>`).join('');
  } catch (error) { grid.innerHTML = `<p class="muted">${safeText(error.message)}</p>`; }
};
const showBrainActivity = async () => {
  let data;
  try { data = await callApi('/api/brain/activity'); } catch (error) { return toast(error.message, 'warn'); }
  const top = Math.max(1, ...data.growth.map((day) => day.changes));
  const bars = data.growth.map((day) => `<span class="growth-bar" title="${safeText(day.day)}: ${day.changes} cambios"><i style="height:${Math.round(day.changes / top * 100)}%"></i><small>${safeText(day.day.slice(8))}</small></span>`).join('');
  const types = data.types.map((item) => `<span class="badge">${safeText(item.name)} · ${item.pages}</span>`).join(' ') || '<span class="muted">Sin páginas.</span>';
  const recent = data.recent.map((entry) => `<div class="activity"><i class="status-dot"></i><span><b>${safeText(entry.autor)}</b> ${safeText(entry.verb)} ${safeText(entry.pagina)} <small>${safeText(entry.cerebro)} · ${safeText(entry.at.replace('T', ' ').slice(0, 16))}</small></span></div>`).join('') || '<p class="muted">Aún no hay actividad.</p>';
  showModal({ title: 'Actividad del cerebro', body: `<div class="label-caps">CAMBIOS EN 14 DÍAS</div><div class="growth-chart">${bars}</div><div class="label-caps">PÁGINAS POR TIPO</div><p>${types}</p><div class="label-caps">ÚLTIMOS CAMBIOS</div><div class="brain-activity-list">${recent}</div>`, confirm: 'Cerrar', hideCancel: true, onConfirm: closeModal });
};
const reviewProposal = (item) => showModal({
  title: `Propuesta: ${item.title}`,
  body: `<p class="modal-body-copy">${safeText(item.typeName)} · ${safeText(item.brain)} · propuesta por ${safeText(item.author)}</p><div class="rich-text brain-page-body">${renderRichText(item.body)}</div>`,
  confirm: 'Aceptar', cancel: 'Rechazar',
  onConfirm: () => resolveProposal(item, true), onCancel: () => resolveProposal(item, false)
});
const resolveProposal = async (item, accept) => {
  closeModal();
  try {
    await callApi('/api/brain/resolve', { brain: item.brain, id: item.id, accept });
    toast(accept ? 'Propuesta aceptada: ya forma parte del cerebro.' : 'Propuesta rechazada.');
    renderHomeDeck(); loadBrain();
  } catch (error) { toast(error.message, 'warn'); }
};
let homePendingItems = [];
let homeDoubts = [];
const answerDoubt = (doubt) => showModal({ title: doubt.title,
  body: `<div class="rich-text">${renderRichText(doubt.body)}</div><div class="field"><label for="doubtAnswer">Tu respuesta</label><textarea id="doubtAnswer" rows="4"></textarea></div>`,
  confirm: 'Guardar respuesta', onConfirm: async () => {
    const answer = $('#doubtAnswer').value.trim();
    if (!answer) return toast('Escribe la respuesta.', 'warn');
    try { await callApi('/api/brain/doubts/answer', { brain: doubt.brain, id: doubt.id, answer }); closeModal(); toast('Respuesta guardada en el cerebro.'); renderHomeDeck(); loadBrain(); }
    catch (error) { toast(error.message, 'warn'); }
  } });
const renderHomeDeck = async () => {
  try {
    const [{ pending }, { doubts }] = await Promise.all([callApi('/api/brain/pending'), callApi('/api/brain/doubts')]);
    homePendingItems = pending; homeDoubts = doubts;
    const total = pending.length + doubts.length;
    $('#homePendingCount').textContent = total ? `${total} pendientes` : 'Todo al día';
    $('#homePending').innerHTML = total
      ? doubts.map((item, index) => `<button class="pending-row" data-doubt="${index}"><span class="pending-priority high"></span><span><b>${safeText(item.title)}</b><small>Duda de AGRO · ${safeText(item.brain)}</small></span><em>Contestar</em><b>↗</b></button>`).join('')
        + pending.map((item, index) => `<button class="pending-row" data-proposal="${index}"><span class="pending-priority medium"></span><span><b>${safeText(item.title)}</b><small>${safeText(item.typeName)} · ${safeText(item.brain)}</small></span><em>Revisar</em><b>↗</b></button>`).join('')
      : '<p class="muted">No hay nada esperando tu revisión.</p>';
  } catch (error) { $('#homePending').innerHTML = `<p class="muted">${safeText(error.message)}</p>`; }
  try {
    const { entries } = await callApi('/api/agent/audit');
    $('#activityRail').innerHTML = entries.length ? entries.slice(0, 12).map((entry) => `<article class="activity-tile"><span class="activity-tile-time">${safeText(entry.at.slice(11, 16))} · ${safeText(entry.actor.toUpperCase())}</span><b>${safeText(entry.function)}</b><p>${safeText(entry.target)}</p><span class="badge">${safeText(entry.decision)}</span></article>`).join('')
      : '<p class="muted">Sin actividad todavía.</p>';
  } catch (error) { $('#activityRail').innerHTML = `<p class="muted">${safeText(error.message)}</p>`; }
};
$('#modalBody')?.addEventListener('click', (event) => {
  const row = event.target.closest('[data-proposal]');
  if (row) { closeModal(); reviewProposal(homePendingItems[Number(row.dataset.proposal)]); }
});
$('#homePending')?.addEventListener('click', (event) => {
  const doubt = event.target.closest('[data-doubt]');
  if (doubt) return answerDoubt(homeDoubts[Number(doubt.dataset.doubt)]);
  const row = event.target.closest('[data-proposal]');
  if (row) reviewProposal(homePendingItems[Number(row.dataset.proposal)]);
});
const megabytes = (bytes) => `${(bytes / 1048576).toFixed(1)} MB`;
const renderBackups = (data) => {
  $('#backupFacts').innerHTML = `<dt>Carpeta</dt><dd>${safeText(data.folder)}</dd><dt>Copias</dt><dd>${data.copies.length} · ${megabytes(data.bytes)}</dd>`;
  $('#backupList').innerHTML = data.copies.slice(0, 15).map((copy) => `<div class="schedule-row"><span><b>${safeText(copy.at.replace('T', ' '))}</b><small>${safeText(copy.name)}</small></span><small>${megabytes(copy.bytes)}</small></div>`).join('') || '<p class="muted">Aún no hay copias.</p>';
};
const loadBackups = async () => { try { renderBackups(await callApi('/api/backups')); } catch (error) { $('#backupList').innerHTML = `<p class="muted">${safeText(error.message)}</p>`; } };
document.querySelector('[data-settings-tab="backups"]')?.addEventListener('click', loadBackups);
const settingFields = { setServer: 'server', setModel: 'model', setVision: 'vision', setContext: 'context', setReserve: 'reserve_mib', setThreads: 'threads', setPort: 'port', setMtpTokens: 'mtp_tokens', setCpuMask: 'cpu_mask', setUbatch: 'ubatch', setMoeShare: 'moe_cpu_share' };
const renderSettings = async () => {
  try {
    const data = await callApi('/api/settings');
    Object.entries(settingFields).forEach(([id, key]) => { $(`#${id}`).value = data.engine[key]; });
    $('#setMtp').checked = Boolean(data.engine.mtp);
    const choice = $('#setModelChoice');
    choice.innerHTML = data.models.map((model) => `<option value="${safeText(model.path)}" data-vision="${safeText(model.vision)}">${safeText(model.name)}</option>`).join('')
      + (data.models.some((model) => model.path === data.engine.model) ? '' : '<option value="" selected>Otro (ruta escrita abajo)</option>');
    choice.value = data.models.some((model) => model.path === data.engine.model) ? data.engine.model : '';
    $('#engineMeasurements').innerHTML = data.measurements.length
      ? `<table class="permission-table"><thead><tr><th>Fecha</th><th>MTP</th><th>Contexto</th><th>Escribir tok/s</th><th>Leer tok/s</th><th>Aciertos borrador</th><th>VRAM libre</th></tr></thead><tbody>${data.measurements.map((item) => `<tr><td>${safeText(item.at.slice(5, 16).replace('T', ' '))}</td><td>${item.mtp ? `sí${item.mtp_tokens ? ' · ' + finiteNumber(item.mtp_tokens) : ''}` : 'no'}</td><td>${finiteNumber(item.context)}</td><td><b>${finiteNumber(item.write_tok_s)}</b></td><td>${finiteNumber(item.read_tok_s)}</td><td>${item.draft_acceptance == null ? '—' : Math.round(item.draft_acceptance * 100) + ' %'}</td><td>${item.free_vram_mib == null ? '—' : finiteNumber(item.free_vram_mib)} MiB</td></tr>`).join('')}</tbody></table>`
      : '<p class="muted">Todavía no hay mediciones.</p>';
    $('#engineStateLine').textContent = `${engineLabels[data.engineState.state] || data.engineState.state} · ${data.engineState.model || 'sin modelo'}`;
    const names = { datos: 'Datos de AGRO', cerebro: 'Cerebro', registroServidor: 'Registro del servidor', registroMotor: 'Registro del motor' };
    $('#settingsPaths').innerHTML = Object.entries(data.paths).map(([key, value]) => `<dt>${safeText(names[key] || key)}</dt><dd>${safeText(value)}</dd>`).join('');
    const slot = $('#settingsPermissionSlot');
    if (slot && !slot.firstChild) slot.append(permissionSelect('settingsPermissionMode'));
  } catch (error) { toast(error.message, 'warn'); }
};
$('#setModelChoice')?.addEventListener('change', (event) => {
  const option = event.target.selectedOptions[0];
  if (!option?.value) return;
  $('#setModel').value = option.value;
  $('#setVision').value = option.dataset.vision || '';
});
let downloadTimer = 0;
const renderDownloads = async () => {
  window.clearTimeout(downloadTimer);
  try {
    const { downloads } = await callApi('/api/downloads');
    const gb = (bytes) => (bytes / 1e9).toFixed(1);
    $('#downloadList').innerHTML = downloads.map((item) => `<div class="setting-row"><div><b>${safeText(item.id)}</b><small>${safeText(item.state)}${item.detail ? ' · ' + safeText(item.detail) : ''}</small></div><span>${gb(item.received)} / ${gb(item.total)} GB</span></div>`).join('');
    if (downloads.some((item) => ['preparando', 'descargando', 'verificando'].includes(item.state)) && state.page === 'settings') downloadTimer = window.setTimeout(renderDownloads, 3000);
  } catch (error) { $('#downloadList').textContent = error.message; }
};
const renderProviders = async () => {
  try {
    const data = await callApi('/api/providers');
    $('#providerPrincipal').innerHTML = `<option value="local">Local (motor de este PC)</option>` + data.providers.map((item) => `<option value="${safeText(item.name)}" ${item.hasKey ? '' : 'disabled'}>${safeText(item.name)} · ${safeText(item.model)}</option>`).join('');
    $('#providerPrincipal').value = data.principal;
    $('#providerPreset').innerHTML = '<option value="">Elegir…</option>' + Object.entries(data.presets).map(([name, url]) => `<option value="${safeText(url)}">${safeText(name)}</option>`).join('');
    $('#providerList').innerHTML = data.providers.length ? data.providers.map((item) => `<div class="setting-row"><div><b>${safeText(item.name)}</b><small>${safeText(item.base_url)} · ${safeText(item.model)} · ${item.hasKey ? 'clave guardada' : 'sin clave'}</small></div><span><button class="btn small" data-provider-test="${safeText(item.name)}">Probar</button> <button class="btn small danger" data-provider-remove="${safeText(item.name)}">Quitar</button></span></div>`).join('')
      : '<p class="muted">Ningún proveedor todavía.</p>';
  } catch (error) { toast(error.message, 'warn'); }
};
$('#providerPreset')?.addEventListener('change', (event) => {
  const option = event.target.selectedOptions[0];
  if (!option?.value) return;
  $('#providerUrl').value = option.value;
  if (!$('#providerName').value) $('#providerName').value = option.textContent;
});
$('#providerPrincipal')?.addEventListener('change', async (event) => {
  try { await callApi('/api/providers/principal', { name: event.target.value }); toast(`Modelo principal: ${event.target.selectedOptions[0].textContent}.`); }
  catch (error) { toast(error.message, 'warn'); }
  renderProviders();
});
$('#providerList')?.addEventListener('click', async (event) => {
  const test = event.target.closest('[data-provider-test]')?.dataset.providerTest;
  const remove = event.target.closest('[data-provider-remove]')?.dataset.providerRemove;
  try {
    if (test) { const result = await callApi('/api/providers/test', { name: test }); toast(`${test} responde: «${result.reply}».`); }
    if (remove) { await callApi('/api/providers/remove', { name: remove }); toast(`${remove} quitado, con su clave.`); renderProviders(); }
  } catch (error) { toast(error.message, 'warn'); }
});
const saveEngineSettings = async () => {
  const payload = Object.fromEntries(Object.entries(settingFields).map(([id, key]) => [key, $(`#${id}`).value]));
  payload.mtp = $('#setMtp').checked;
  try { await callApi('/api/settings/engine', payload); toast('Motor guardado. Se aplicará al próximo arranque.'); renderSettings(); }
  catch (error) { toast(error.message, 'warn'); }
};
const renderCrews = async () => {
  try {
    const { crews } = await callApi('/api/crews');
    $('#crewList').innerHTML = crews.map((crew) => {
      const stateText = !crew.installed ? 'No instalada en este PC' : !crew.compatible ? `Versión no compatible: faltan ${crew.missing.join(', ')}` : crew.authorized ? 'Autorizada' : 'Instalada, sin autorizar';
      const toggle = crew.installed && crew.compatible ? `<label class="crew-toggle"><input type="checkbox" data-crew="${safeText(crew.name)}" ${crew.authorized ? 'checked' : ''}> Autorizada</label>` : '';
      return `<div class="setting-row"><div><b>${safeText(crew.name)}</b><small>${safeText(crew.description)}<br>${safeText(stateText)}</small></div>${toggle}</div>`;
    }).join('');
  } catch (error) { $('#crewList').innerHTML = `<p class="muted">${safeText(error.message)}</p>`; }
};
$('#crewList')?.addEventListener('change', async (event) => {
  const box = event.target.closest('[data-crew]'); if (!box) return;
  try { await callApi('/api/crews/authorize', { name: box.dataset.crew, allowed: box.checked }); toast(`${box.dataset.crew}: ${box.checked ? 'autorizada' : 'sin autorización'}.`); }
  catch (error) { toast(error.message, 'warn'); }
  renderCrews();
});
const renderAgents = async () => {
  const card = $('#agroAgentCard'); if (!card) return;
  try {
    const [engine, tools] = await Promise.all([callApi('/api/engine/status'), callApi('/api/agent/tools')]);
    const facts = [['Modelo', engine.model || '—'], ['Motor', engineLabels[engine.state] || engine.state],
      ['Permisos', permissionLabels[savedPermission()]], ['Funciones', String(tools.tools.length)]];
    card.querySelector('.agent-facts').innerHTML = facts.map(([key, value]) => `<dt>${safeText(key)}</dt><dd>${safeText(value)}</dd>`).join('');
  } catch (error) { card.querySelector('.agent-facts').innerHTML = `<dd>${safeText(error.message)}</dd>`; }
};
const renderRepository = async () => {
  try {
    const repository = await callApi('/api/project/repository');
    if (repository.error) { $('#repoStatus').textContent = repository.error; return; }
    const [head, ...changed] = repository.status.split('\n');
    $('#repoBranchBadge').textContent = head.replace(/^## /, '⑂ ');
    $('#repoStatus').textContent = changed.length ? changed.join('\n') : 'Sin cambios pendientes.';
    $('#repoHistory').innerHTML = repository.commits.map((commit) => `<div class="commit-row"><i></i><div><b>${safeText(commit.message)}</b><small>${safeText(commit.hash)}</small></div></div>`).join('') || '<p class="muted">Sin commits.</p>';
    $('#repoBranches').innerHTML = repository.branches.map((line) => `<div class="commit-row"><i class="${line.startsWith('*') ? 'green-dot' : ''}"></i><div><b>${safeText(line.slice(2))}</b><small>${line.startsWith('*') ? 'Rama actual' : ''}</small></div></div>`).join('');
    const changes = await callApi('/api/project/changes');
    $('#repoDiff').textContent = changes.diff || 'Sin diferencias.';
  } catch (error) { $('#repoStatus').textContent = error.message; }
};

$('#repoCommitForm')?.addEventListener('submit', async (event) => {
  event.preventDefault();
  const message = $('#repoCommitMessage').value.trim();
  if (!message) return toast('Escribe qué cambia y por qué.', 'warn');
  try { await callApi('/api/project/commit', { message }); $('#repoCommitMessage').value = ''; toast('Cambios confirmados.'); renderRepository(); }
  catch (error) { toast(error.message, 'warn'); }
});
$$('[data-repo-tab]').forEach((button) => button.addEventListener('click', () => {
  $$('[data-repo-tab]').forEach((tab) => tab.classList.toggle('active', tab === button));
  $$('[data-repo-pane]').forEach((pane) => pane.classList.toggle('hidden', pane.dataset.repoPane !== button.dataset.repoTab));
}));
