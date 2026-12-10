/* AGRO · Utilidades, estado de la aplicación, avisos emergentes y diálogos.
 * Script clásico: comparte el ámbito global con los demás de ui/js, que se cargan en orden desde index.html. */
'use strict';

// ---------------------------------------------------------------------------
// 1. Utilities and application state
// ---------------------------------------------------------------------------
// Token de la sesión: AGRO.exe lo pone en el fragmento de la dirección (#t=…), que nunca viaja al servidor.
// Se guarda solo para esta pestaña y se añade a cada llamada a la API; sin él el servidor responde 403.
const agroToken = (() => {
  const fromAddress = new URLSearchParams(location.hash.slice(1)).get('t');
  try {
    if (fromAddress) sessionStorage.setItem('agro-token', fromAddress);
    if (fromAddress) history.replaceState(null, '', location.pathname + location.search);
    return fromAddress || sessionStorage.getItem('agro-token') || '';
  } catch { return fromAddress || ''; }
})();
const nativeFetch = window.fetch.bind(window);
window.fetch = (resource, options = {}) => {
  const url = new URL(typeof resource === 'string' ? resource : resource.url, location.href);
  if (url.origin !== location.origin || !url.pathname.startsWith('/api/')) return nativeFetch(resource, options);
  const headers = new Headers(options.headers || (typeof resource === 'string' ? undefined : resource.headers));
  headers.set('X-AGRO-Token', agroToken);
  return nativeFetch(resource, { ...options, headers });
};
const $ = (selector, root = document) => root.querySelector(selector);
const $$ = (selector, root = document) => [...root.querySelectorAll(selector)];
const safeText = (value) => String(value ?? '').replace(/[&<>"']/g, (char) => ({
  '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'
})[char]);
const cloneData = (value) => JSON.parse(JSON.stringify(value));
// Número finito o 0: lo que venga de un archivo nunca se mete tal cual en estilos, SVG o atributos.
const finiteNumber = (value) => (Number.isFinite(Number(value)) ? Number(value) : 0);
// Clic sobre un control de la propia interfaz. Lo pintado desde archivos o respuestas (pizarra, chat, código) va
// dentro de [data-untrusted]: aunque alguien colara ahí un data-action o data-ai-prompt, no se obedece.
// Baja la conversación hasta lo último que ha entrado, por encima de la caja de texto fija: la conversación crece
// dentro de la página, así que no basta con desplazar su propio contenedor.
const revealLatest = (container) => {
  if (!container) return;
  container.scrollTop = container.scrollHeight;
  const last = container.lastElementChild;
  if (!last || typeof last.scrollIntoView !== 'function') return;
  const composer = container.parentElement?.querySelector('#devComposer, #codeAiForm, .composer, .ai-composer');
  last.style.scrollMarginBottom = `${(composer?.offsetHeight || 0) + 18}px`;
  (window.requestAnimationFrame || setTimeout)(() => last.scrollIntoView({ block: 'end', behavior: 'smooth' }));
};
const trustedTarget = (event, selector) => {
  const element = event.target.closest?.(selector);
  return element && !element.closest('[data-untrusted]') ? element : null;
};
const safeImageUrl = (url) => (/^data:image\/(png|jpeg|webp|gif);base64,[a-z0-9+/=\s]+$/i.test(String(url)) ? String(url) : '');
const safePaint = (value, fallback) => (/^(#[0-9a-f]{3,8}|rgba?\([\d\s.,%]+\)|none)$/i.test(String(value ?? '')) ? String(value) : fallback);
const cleanFlowNode = (node) => ({ ...node, id: String(node?.id ?? ''), kind: String(node?.kind ?? 'agent'),
  x: finiteNumber(node?.x), y: finiteNumber(node?.y) });
// Markdown mínimo y seguro para las respuestas: se escapa todo y solo se añaden etiquetas conocidas.
const renderRichText = (text) => {
  const inline = (line) => safeText(line).replace(/\*\*(.+?)\*\*/g, '<b>$1</b>').replace(/`([^`]+)`/g, '<code>$1</code>');
  const blocks = [];
  let list = null;
  let code = null;
  let table = null;
  const closeList = () => { if (list) { blocks.push(`<ul>${list.join('')}</ul>`); list = null; } };
  const closeTable = () => {
    if (!table) return;
    const cells = (row, tag) => row.map((cell) => `<${tag}>${inline(cell)}</${tag}>`).join('');
    const [head, ...body] = table;
    blocks.push(`<table class="md-table"><thead><tr>${cells(head, 'th')}</tr></thead><tbody>${body.map((row) => `<tr>${cells(row, 'td')}</tr>`).join('')}</tbody></table>`);
    table = null;
  };
  for (const raw of String(text).split('\n')) {
    if (raw.trim().startsWith('```')) {
      if (code) { blocks.push(`<pre><code>${safeText(code.join('\n'))}</code></pre>`); code = null; }
      else { closeList(); closeTable(); code = []; }
      continue;
    }
    if (code) { code.push(raw); continue; }
    if (/^\s*\|.*\|\s*$/.test(raw)) {      // tabla: filas entre barras; la de guiones solo separa la cabecera
      closeList();
      const row = raw.trim().slice(1, -1).split('|').map((cell) => cell.trim());
      if (!row.every((cell) => /^:?-+:?$/.test(cell))) (table ||= []).push(row);
      continue;
    }
    closeTable();
    const item = raw.match(/^\s*(?:[-*•]|\d+[.)])\s+(.*)$/);
    if (item) { (list ||= []).push(`<li>${inline(item[1])}</li>`); continue; }
    closeList();
    const heading = raw.match(/^#{1,4}\s+(.*)$/);
    if (heading) blocks.push(`<p><b>${inline(heading[1])}</b></p>`);
    else if (raw.trim()) blocks.push(`<p>${inline(raw)}</p>`);
  }
  closeList();
  closeTable();
  if (code) blocks.push(`<pre><code>${safeText(code.join('\n'))}</code></pre>`);
  return blocks.join('');
};

const reportClientError = (message) => {
  fetch('/api/client-error', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ message }) })
    .catch(() => {});
};
window.addEventListener('error', (event) => reportClientError(`${event.message} (${event.filename}:${event.lineno})`));
window.addEventListener('unhandledrejection', (event) => reportClientError(String(event.reason?.stack || event.reason)));

const state = {
  page: 'home',
  workspace: 'AGRO',
  workspaces: ['AGRO'],
  model: 'Qwen · Local',
  devTab: 'chat',
  selectedMemoryNode: 'nucleo',
  graphScale: 1,
  graphRotation: 0,
  graphPanX: 0,
  graphPanY: 0,
  graphAutoRotate: true,
  graphEnergy: true,
  graphSpeed: 1,
  flowName: 'Nueva máquina',
  selectedFlowNode: 'inicio',
  connectMode: false,
  connectStart: null,
  flowHistory: [],
  flowFuture: [],
  flowVersions: [],
  flowVersionCounter: 0,
  flowNodes: [],
  flowEdges: [],
  running: false,
  modalAction: null,
  commandItems: [],
  commandIndex: 0,
  notificationsOpen: false,
  savedProfiles: []
};

// Projects come from the server (/api/workspaces): each one is a real folder with its own brain.
const workspaceProfiles = {};
const emptyProfile = () => ({ repo: '', branch: '', model: state.model, kind: 'Proyecto', description: '' });
const currentWorkspaceProfileFor = (name) => workspaceProfiles[name] || emptyProfile();
const currentWorkspaceProfile = () => currentWorkspaceProfileFor(state.workspace);
const callApi = async (path, payload) => {
  const options = payload ? { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(payload) } : {};
  const response = await fetch(path, options);
  const answer = await response.json().catch(() => ({}));
  if (!response.ok) throw new Error(answer.error || `HTTP ${response.status}`);
  return answer;
};

// Le cuenta al avatar de AGRO (18-avatar.js) qué pasa. Si el avatar no está, el evento no lo escucha nadie.
const agroMood = (mood, detail = {}) => document.dispatchEvent(new CustomEvent('agro:mood', { detail: { mood, ...detail } }));

const toast = (message, type = 'success') => {
  const region = $('#toastRegion');
  if (!region) return;
  const item = document.createElement('div');
  item.className = `toast ${type}`;
  if (type === 'warn' || type === 'error') agroMood('concerned', { hold: 1500 });
  item.textContent = message;
  region.append(item);
  window.setTimeout(() => item.remove(), 3200);
};

const showModal = ({ title, body, confirm = 'Confirmar', cancel = 'Cancelar', onConfirm = null, onCancel = null, hideCancel = false }) => {
  $('#modalTitle').textContent = title;
  $('#modalBody').innerHTML = body;
  $('#modalConfirm').textContent = confirm;
  $('#modalConfirm').classList.remove('hidden');
  $('#modalCancel').textContent = cancel;
  $('#modalCancel').classList.toggle('hidden', hideCancel);
  state.modalAction = onConfirm;
  state.modalCancel = onCancel;
  $('#modalBackdrop').classList.remove('hidden');
  const firstInput = $('#modalBody input, #modalBody textarea, #modalBody select');
  if (firstInput) window.setTimeout(() => firstInput.focus(), 30);
};

const closeModal = () => {
  $('#modalBackdrop').classList.add('hidden');
  state.modalAction = null;
  state.modalCancel = null;
};
// Cerrar con ×, Esc o fuera del cuadro es lo mismo que «Cancelar»: un permiso cerrado así queda denegado, no colgado.
const dismissModal = () => {
  if ($('#modalBackdrop')?.classList.contains('hidden')) return;
  const cancel = state.modalCancel;
  closeModal();
  if (typeof cancel === 'function') cancel();
};

const showPage = (page) => {
  const nextView = $(`[data-view="${page}"]`);
  if (!nextView) return;
  if (state.page === page) return;
  const previousPage = state.page;
  const previousView = $(`[data-view="${state.page}"]`);
  state.page = page;
  state._previousPage = previousPage;
  // Netflix-like spatial transition: the outgoing view glides away while the
  // incoming view fades forward. Navigation remains instant when motion is reduced.
  if (previousView && !previousView.classList.contains('hidden') && !window.matchMedia('(prefers-reduced-motion: reduce)').matches) {
    const pageOrder = ['home','development','code','memory','flows','board','agents','skills','connectors','repository','settings','help'];
    const direction = pageOrder.indexOf(page) >= pageOrder.indexOf(state._previousPage || state.page) ? 'next' : 'previous';
    previousView.classList.add('page-exiting', `page-exit-${direction}`);
    nextView.classList.remove('hidden');
    nextView.classList.add('page-entering', `page-enter-${direction}`);
    window.setTimeout(() => { if (previousView.dataset.view !== state.page) previousView.classList.add('hidden'); previousView.classList.remove('page-exiting','page-exit-next','page-exit-previous'); nextView.classList.remove('page-entering','page-enter-next','page-enter-previous'); }, 520);
  } else {
    $$('[data-view]').forEach((view) => view.classList.toggle('hidden', view !== nextView));
  }
  $$('[data-page]').forEach((button) => button.classList.toggle('active', button.dataset.page === page));
  $('.page-scroll')?.scrollTo({ top: 0, behavior: 'smooth' });
  if (page === 'memory') { selectMemoryNode(state.selectedMemoryNode); renderMemory3D(); startMemory3DLoop(); }
  if (page === 'development') refreshDevelopment();
  if (page === 'code') { renderCodeTree(); renderCodeCommands(); }
  if (page === 'skills') renderSkills();
  if (page === 'connectors') renderConnectors();
  if (page === 'repository') renderRepository();
  if (page === 'agents') { renderAgents(); renderCrews(); }
  if (page === 'flows') { loadFlowList(); loadApiExecutors(); }
  if (page === 'settings') { renderSettings(); renderDownloads(); renderProviders(); }
  if (page === 'home') renderHomeDeck();
  if (page === 'home') { renderCalendar(); renderHomeNotes(); }
  if (page === 'board') { renderBoard(); }
  if (page === 'flows') {
    renderFlowNodes();
    renderFlowEdges();
    // Fit the initial machine only once, after the page becomes visible.
    // This avoids measuring a hidden canvas (which would report zero dimensions).
    requestAnimationFrame(() => {
      if (!flowInitialFitDone) {
        applyFlowZoom('fit');
        flowInitialFitDone = true;
      }
    });
  }
  if (page === 'code') { renderCodeFile(activeCodeFile); drawCodeMinimap(); showCodeRail('explorer'); renderProjectChatUI(true); }
  document.title = `AGRO · ${pageName(page)}`;
};

const pageName = (page) => ({
  home: 'Inicio', development: 'Desarrollo', code: 'Editor de código', memory: 'Memoria', flows: 'Flujos', board: 'Pizarra visual',
  agents: 'Agentes', skills: 'Skills', connectors: 'Conectores', repository: 'Repositorio',
  settings: 'Configuración', help: 'Ayuda'
})[page] || 'Studio';

const updateWorkspaceLabels = () => {
  const profile = currentWorkspaceProfile();
  $$('.workspace-name').forEach((el) => { el.textContent = state.workspace; });
  $$('.project-row').forEach((row) => row.classList.toggle('selected', row.dataset.project === state.workspace));
  $('#activeWorkspaceLabel') && ($('#activeWorkspaceLabel').textContent = state.workspace);
  $('#activeWorkspaceRepo') && ($('#activeWorkspaceRepo').textContent = `${profile.branch} · ${profile.repo}`);
  $('#workspaceContextButton')?.setAttribute('title', `${profile.kind} · ${profile.description} · Repositorio: ${profile.repo} · Rama: ${profile.branch} · Modelo: ${profile.model}`);
  $('#devBranchLabel') && ($('#devBranchLabel').textContent = profile.branch);
  $('#codeBranchLabel') && ($('#codeBranchLabel').textContent = profile.branch || 'sin git');
  $('#codeExplorerTitle') && $('#codeSideDynamic')?.classList.contains('hidden') && ($('#codeExplorerTitle').textContent = state.workspace);
  $('#codeProjectLabel') && ($('#codeProjectLabel').textContent = profile.repo || state.workspace);
  $('#statusBranch') && ($('#statusBranch').textContent = profile.branch ? `Git: ${profile.branch}` : 'Git: sin repositorio');
  
  
  const rootNode = memoryNodes.find((node) => node.id === CORE_ID);
  if (rootNode) rootNode.label = state.workspace;
  const graphLabel = $('.graph-view-label'); if (graphLabel) graphLabel.textContent = `Campo neuronal 3D · ${state.workspace}`;
  document.documentElement.dataset.workspace = state.workspace.toLowerCase().replace(/[^a-z0-9]+/g,'-');
};

// Cambios de proyecto en fila: con dos clics rápidos, el segundo espera al primero y nunca se mezclan vistas.
let workspaceQueue = Promise.resolve();
const activateWorkspace = (name, options = {}) => {
  workspaceQueue = workspaceQueue.then(() => switchWorkspace(name, options), () => switchWorkspace(name, options));
  return workspaceQueue;
};
// Lo abierto en el editor es del proyecto que se deja: se cierra (preguntando si hay cambios sin guardar).
const leaveCodeEditor = () => {
  if (dirtyCodeFiles.size && !confirm(`Hay ${dirtyCodeFiles.size} archivo(s) con cambios sin guardar en el editor. ¿Cambiar de proyecto y perderlos?`)) return false;
  openedCodeTabs = []; activeCodeFile = ''; dirtyCodeFiles.clear(); codeTreeOpen.clear();
  Object.keys(codeFileContents).forEach((path) => delete codeFileContents[path]);
  if (typeof devTreeCache !== 'undefined') devTreeCache.clear();
  if ($('#codeSource')) $('#codeSource').value = '';
  return true;
};
const switchWorkspace = async (name, options = {}) => {
  if (!state.workspaces.includes(name)) return;
  if (state.workspace !== name && !leaveCodeEditor()) return;
  if (!options.local) {
    try { await callApi('/api/workspaces/activate', { name }); }
    catch (error) { return toast(`No se pudo cambiar de proyecto: ${error.message}`, 'warn'); }
  }
  const changed = state.workspace !== name || Boolean(options.local);
  if (changed && typeof persistActiveWorkspaceData === 'function') persistActiveWorkspaceData();
  state.workspace = name;
  if (changed && typeof restoreWorkspaceData === 'function') restoreWorkspaceData(name);
  const profile = currentWorkspaceProfile();
  state.model = profile.model;
  renderWorkspaceTabs();
  updateWorkspaceLabels();
  if (state.page === 'memory') { selectMemoryNode(state.selectedMemoryNode); renderMemory3D(); startMemory3DLoop(); }
  if (state.page === 'flows') { renderFlowNodes(); renderFlowEdges(); renderProfiles(); requestAnimationFrame(() => applyFlowZoom('fit')); }
  if (changed && typeof switchBoardWorkspace === 'function') switchBoardWorkspace();
  if (changed && state.page === 'code') { renderCodeTabs(); renderCodeFile(activeCodeFile); renderCodeTree(); renderProjectChatUI(true); }
  if (changed && state.page === 'home') { renderCalendar(); renderHomeNotes(); }
  if (changed && !options.silent) { document.body.classList.add('workspace-context-changing'); window.setTimeout(() => document.body.classList.remove('workspace-context-changing'), 480); toast(`Contexto cargado: ${name} · ${profile.repo} · rama ${profile.branch} · ${profile.model}`); }
};

const showWorkspaceDetails = () => {
  const p = currentWorkspaceProfile();
  showModal({ title: `Proyecto · ${state.workspace}`, body: `<div class="workspace-detail-modal"><div class="workspace-detail-grid"><div><small>CARPETA</small><b>${safeText(p.repo)}</b></div><div><small>RAMA</small><b>${safeText(p.branch)}</b></div><div><small>MODELO</small><b>${safeText(state.model)}</b></div><div><small>CEREBRO</small><b>${safeText(p.brain || '')} · ${Math.max(0, memoryNodes.length - 1)} páginas</b></div></div><p class="modal-body-copy">AGRO solo lee y escribe dentro de esta carpeta. Cambiar de proyecto cambia la carpeta, la rama y el cerebro del proyecto.</p><div class="workspace-modal-actions"><button class="btn" data-go="code" data-modal-close="true">Abrir editor</button><button class="btn" data-go="memory" data-modal-close="true">Abrir memoria</button><button class="btn" data-go="flows" data-modal-close="true">Abrir máquinas</button></div></div>`, confirm: 'Cerrar', hideCancel: true, onConfirm: closeModal });
};

const renderWorkspaceRail = () => {
  const rail = $('#workspaceRail');
  if (!rail) return;
  const addCard = rail.querySelector('.add-workspace-card');
  rail.querySelectorAll('.workspace-card').forEach((card) => card.remove());
  const colors = ['card-blue', 'card-violet', 'card-green'];
  state.workspaces.forEach((name, index) => {
    const profile = currentWorkspaceProfileFor(name);
    const card = document.createElement('button');
    card.className = `rail-card workspace-card ${colors[index % colors.length]}`;
    card.dataset.workspace = name;
    card.innerHTML = `<span class="rail-card-kicker">${name === state.workspace ? 'PROYECTO ACTIVO' : 'PROYECTO'}</span><span class="rail-card-icon">◈</span><strong>${safeText(name)}</strong><small>${safeText(profile.branch)} · ${safeText(profile.repo)}</small><span class="rail-card-bottom"><i class="status-dot"></i> Abrir <b>↗</b></span>`;
    rail.insertBefore(card, addCard);
  });
};
const renderWorkspaceTabs = () => {
  renderWorkspaceRail();
  const container = $('#workspaceTabs');
  if (!container) return;
  container.innerHTML = state.workspaces.map((name) => {
    const p = currentWorkspaceProfileFor(name);
    return `<button class="workspace-tab ${name === state.workspace ? 'active' : ''}" role="tab" aria-selected="${name === state.workspace}" data-workspace="${safeText(name)}" title="Cambiar al espacio «${safeText(name)}» · ${safeText(p.kind)} · ${safeText(p.repo)} · rama ${safeText(p.branch)}">
      <span class="workspace-tab-mark">▣</span><span class="workspace-tab-copy"><b>${safeText(name)}</b><small>${name === state.workspace ? 'CONTEXTO ACTIVO · ' : `${safeText(p.kind)} · `}${safeText(p.branch)}</small></span><span class="close-tab" data-close="${safeText(name)}" title="Cerrar espacio de trabajo">×</span>
    </button>`;
  }).join('') + '<button class="icon-btn add-tab" id="addWorkspace" title="Abrir proyecto">＋</button>';
};
const applyWorkspaces = (data) => {
  Object.keys(workspaceProfiles).forEach((name) => delete workspaceProfiles[name]);
  data.projects.forEach((project) => {
    workspaceProfiles[project.name] = { repo: project.root, branch: project.branch || 'sin git', model: state.model,
      kind: 'Proyecto', description: project.root, brain: project.brain };
  });
  state.workspaces = data.projects.map((project) => project.name);
  return data.active;
};
const loadWorkspaces = async () => {
  try {
    state.workspace = applyWorkspaces(await callApi('/api/workspaces'));
  } catch (error) {
    toast(`No se pudo leer la lista de proyectos: ${error.message}`, 'warn');
    reportClientError(`Proyectos: ${error.stack || error}`);
  }
  renderWorkspaceTabs();
  updateWorkspaceLabels();
  restoreWorkspaceData(state.workspace);
};

const addWorkspace = () => {
  showModal({
    title: 'Abrir proyecto',
    body: '<p class="modal-body-copy">Un proyecto es una carpeta de tu PC. AGRO solo trabaja dentro de ella y le da su propio cerebro.</p><div class="field"><label for="workspaceRoot">Carpeta</label><input id="workspaceRoot" placeholder="%USERPROFILE%\\Documents\\PROYECTOS\\..."></div><div class="field"><label for="workspaceName">Nombre (opcional)</label><input id="workspaceName" placeholder="El de la carpeta"></div>',
    confirm: 'Abrir proyecto',
    onConfirm: async () => {
      const root = $('#workspaceRoot').value.trim();
      if (!root) return toast('Escribe la carpeta del proyecto.', 'warn');
      try {
        if (typeof persistActiveWorkspaceData === 'function') persistActiveWorkspaceData();
        const active = applyWorkspaces(await callApi('/api/workspaces/add', { root, name: $('#workspaceName').value.trim() }));
        closeModal();
        activateWorkspace(active, { local: true });
        toast(`Proyecto «${active}» abierto.`);
      } catch (error) { toast(error.message, 'warn'); }
    }
  });
};
