/* AGRO · Capacidades complementarias: recuerdos, favoritos, recientes y más.
 * Script clásico: comparte el ámbito global con los demás de ui/js, que se cargan en orden desde index.html. */
'use strict';

// ---------------------------------------------------------------------------
// 8.1 Complementary capabilities merged from Strata-Studio-Equipos
//     - Memory recall, favorites and recents
//     - Prompt-to-workflow builder and edge labels
//     - Sketch-to-workflow conversion
//     - Window gallery / quick preview
// ---------------------------------------------------------------------------

// Recall searches across structured memory, notes and recent/favourite references.
const memoryRecallStorageKey = 'agro-memory-recall-v20';
const memoryRecallRegistry = loadLocalJSON(memoryRecallStorageKey, {});
const recallBucket = () => memoryRecallRegistry[state.workspace] ||= { favorites: [], recent: [] };
const persistRecall = () => { try { localStorage.setItem(memoryRecallStorageKey, JSON.stringify(memoryRecallRegistry)); } catch (error) { console.warn('No se pudo guardar el historial de memoria:', error); } };
let recallFilter = 'all';
const collectRecallItems = () => {
  const bucket = recallBucket();
  const memoryItems = memoryNodes.map((node) => ({ id: node.id, kind: ['fuente', 'document'].includes(node.type) ? 'document' : 'memory', label: node.label, detail: node.desc || node.source || node.typeName, source: node.source || 'Memoria del proyecto', node }));
  const noteItems = homeNotes.map((note) => ({ id: `note:${note.id}`, kind: 'note', label: note.title || 'Nota rápida', detail: note.text, source: 'Post-it del inicio', note }));
  const all = [...memoryItems, ...noteItems];
  const query = ($('#memoryRecallQuery')?.value || '').trim().toLocaleLowerCase('es');
  return all.filter((item) => {
    const isFavorite = bucket.favorites.includes(item.id);
    const isRecent = bucket.recent.includes(item.id);
    const matchesFilter = recallFilter === 'all' || (recallFilter === 'notes' && item.kind === 'note') || (recallFilter === 'documents' && item.kind === 'document') || (recallFilter === 'favorites' && isFavorite) || (recallFilter === 'recent' && isRecent);
    const haystack = `${item.label} ${item.detail} ${item.source}`.toLocaleLowerCase('es');
    return matchesFilter && (!query || haystack.includes(query));
  }).sort((a, b) => {
    if (recallFilter === 'recent') return bucket.recent.indexOf(a.id) - bucket.recent.indexOf(b.id);
    if (recallFilter === 'favorites') return bucket.favorites.indexOf(a.id) - bucket.favorites.indexOf(b.id);
    return a.label.localeCompare(b.label, 'es');
  });
};
const renderMemoryRecallResults = () => {
  const target = $('#memoryRecallResults'); if (!target) return;
  const bucket = recallBucket(); const items = collectRecallItems();
  target.innerHTML = items.map((item) => {
    const favorite = bucket.favorites.includes(item.id);
    return `<article class="recall-result"><button class="recall-result-main" data-recall-open="${safeText(item.id)}"><span class="recall-result-icon">${item.kind === 'note' ? '▧' : item.kind === 'document' ? '▤' : '◈'}</span><span><b>${safeText(item.label)}</b><small>${safeText(item.detail || '')}</small><em>${safeText(item.source)}</em></span></button><button class="recall-star ${favorite ? 'is-favorite' : ''}" data-recall-star="${safeText(item.id)}" aria-label="${favorite ? 'Quitar favorito' : 'Guardar favorito'}" aria-pressed="${favorite}">${favorite ? '★' : '☆'}</button></article>`;
  }).join('') || '<div class="recall-empty"><span>⌕</span><b>No hay resultados</b><small>Prueba otra búsqueda o cambia de categoría.</small></div>';
  const count = $('#memoryRecallCount'); if (count) count.textContent = `${items.length} resultados`;
  $$('[data-recall-filter]').forEach((button) => { const active = button.dataset.recallFilter === recallFilter; button.classList.toggle('active', active); button.setAttribute('aria-pressed', String(active)); });
};
const openMemoryRecall = () => {
  recallFilter = 'all';
  showModal({ title: 'Buscar en memoria', body: `<div class="memory-recall-dialog"><p class="modal-body-copy">Busca en recuerdos estructurados, documentos, notas del inicio, favoritos y elementos consultados recientemente de <b>${safeText(state.workspace)}</b>.</p><input id="memoryRecallQuery" class="field-input" placeholder="Buscar decisiones, archivos, conceptos…" autocomplete="off"><div class="recall-filter-tabs" role="tablist"><button class="active" data-recall-filter="all">Todo</button><button data-recall-filter="notes">Notas</button><button data-recall-filter="documents">Documentos</button><button data-recall-filter="favorites">Favoritos</button><button data-recall-filter="recent">Recientes</button></div><div class="row spread"><small id="memoryRecallCount">0 resultados</small><small>Espacio aislado · ${safeText(state.workspace)}</small></div><div id="memoryRecallResults" class="memory-recall-results"></div></div>`, confirm: 'Cerrar', hideCancel: true, onConfirm: closeModal });
  renderMemoryRecallResults();
  window.setTimeout(() => $('#memoryRecallQuery')?.focus(), 30);
};
const rememberRecallVisit = (id) => {
  const bucket = recallBucket();
  bucket.recent = [id, ...bucket.recent.filter((item) => item !== id)].slice(0, 30);
  persistRecall();
};
const toggleRecallFavorite = (id) => {
  const bucket = recallBucket();
  bucket.favorites = bucket.favorites.includes(id) ? bucket.favorites.filter((item) => item !== id) : [id, ...bucket.favorites];
  persistRecall(); renderMemoryRecallResults();
};
const openRecallItem = (id) => {
  const note = id.startsWith('note:') ? homeNotes.find((item) => item.id === id.slice(5)) : null;
  rememberRecallVisit(id);
  closeModal();
  if (note) {
    showModal({ title: note.title || 'Nota rápida', body: `<p class="modal-body-copy">${safeText(note.text)}</p><small>Post-it del inicio · ${safeText(state.workspace)}</small>`, confirm: 'Cerrar', hideCancel: true, onConfirm: closeModal });
    return;
  }
  showPage('memory');
  selectMemoryNode(id);
};

// Build an editable machine from a natural-language outline. Prefixes let the
// author choose specialised node types without forcing a rigid syntax.
const flowPromptBuilder = () => showModal({
  title: 'Crear máquina desde una descripción',
  body: `<p class="modal-body-copy">Describe el objetivo y los pasos. El generador crea un borrador editable; no llama a un modelo externo. Puedes indicar el tipo de paso con prefijos.</p><div class="field"><label for="flowDraftName">Nombre de la máquina</label><input id="flowDraftName" maxlength="64" value="Nueva máquina de trabajo"></div><div class="field"><label for="flowDraftGoal">Objetivo y reglas globales</label><textarea id="flowDraftGoal" rows="3" maxlength="1600" placeholder="Qué debe conseguir la máquina, con qué límites y qué resultado debe entregar…"></textarea></div><div class="field"><label for="flowDraftSteps">Pasos · uno por línea</label><textarea id="flowDraftSteps" rows="8" maxlength="4000" placeholder="[memoria] Recuperar contexto y decisiones\n[prompt] Preparar instrucciones de implementación\n[agente] Analizar arquitectura y dependencias\n[código] Implementar cambios pequeños\n[paralelo] Ejecutar pruebas unitarias | revisar seguridad\n[revisión] Solicitar aprobación humana\n[skill] Documentar y actualizar memoria"></textarea><small class="muted">Prefijos: [prompt], [memoria], [agente], [skill], [conector], [código], [revisión], [decisión], [paralelo], [nota]. En [paralelo], separa ramas con |.</small></div>`,
  confirm: 'Generar borrador',
  onConfirm: () => {
    const name = $('#flowDraftName').value.trim() || 'Nueva máquina';
    const goal = $('#flowDraftGoal').value.trim();
    const lines = $('#flowDraftSteps').value.split('\n').map((line) => line.trim()).filter(Boolean);
    if (!goal && !lines.length) return toast('Describe el objetivo o añade al menos un paso.', 'warn');
    recordFlow();
    const id = () => `draft-${Date.now()}-${Math.random().toString(36).slice(2,7)}`;
    const nodes = []; const edges = []; let cursorX = 80; let centerY = 390;
    const start = makeFlowNode(id(), 'start', cursorX, centerY, 'Inicio', goal.slice(0, 90) || 'Recibir objetivo y contexto', 'Orquestador');
    nodes.push(start); let previous = [start.id]; cursorX += 390;
    const typeMap = { prompt: 'prompt', memoria: 'memory', agente: 'agent', skill: 'skill', conector: 'tool', código: 'code', revisión: 'review', decisión: 'router', nota: 'note' };
    const addNode = (kind, title, subtitle, x, y) => {
      const meta = flowKindMeta[kind] || flowKindMeta.agent;
      const node = makeFlowNode(id(), kind, x, y, title.slice(0, 60) || meta.title, subtitle.slice(0, 150) || meta.subtitle, meta.agent);
      if (kind === 'prompt') node.config = { systemPrompt: goal || 'Sigue las restricciones del flujo y produce una salida verificable.', userTemplate: 'Objetivo: {{task}}\nContexto: {{memory}}\nResultado anterior: {{previous_output}}\nEntrega evidencias, riesgos y próximos pasos.', responseFormat: 'Markdown', contextSources: ['memory','repository','skills'] };
      node.instructions = subtitle || (kind === 'note' ? goal : '');   // lo que el ejecutor leerá en este paso
      nodes.push(node); return node;
    };
    if (!lines.length) lines.push('[prompt] Planificar y definir criterios de aceptación', '[agente] Ejecutar el trabajo solicitado', '[revisión] Revisar resultado y evidencias');
    lines.forEach((line, index) => {
      const match = line.match(/^\[([^\]]+)\]\s*(.*)$/);
      const typeKey = match ? match[1].toLowerCase() : 'agente';
      const content = (match ? match[2] : line).trim();
      if (typeKey === 'paralelo') {
        const parts = content.split('|').map((item) => item.trim()).filter(Boolean);
        if (parts.length >= 2) {
          const split = addNode('parallel', 'Abrir ramas paralelas', 'Ejecutar ramas independientes', cursorX, centerY);
          previous.forEach((from) => edges.push([from, split.id]));
          const branches = parts.map((part, branchIndex) => addNode('agent', part, 'Rama paralela propuesta', cursorX + 390, centerY + (branchIndex - (parts.length - 1) / 2) * 190));
          branches.forEach((branch) => edges.push([split.id, branch.id]));
          const merge = addNode('merge', 'Consolidar ramas', 'Esperar y reunir resultados', cursorX + 780, centerY);
          branches.forEach((branch) => edges.push([branch.id, merge.id]));
          previous = [merge.id]; cursorX += 1170; return;
        }
      }
      const kind = typeMap[typeKey] || 'agent';
      const node = addNode(kind, content || flowKindMeta[kind].title, index === 0 ? goal : flowKindMeta[kind].subtitle, cursorX, centerY);
      previous.forEach((from) => edges.push([from, node.id])); previous = [node.id]; cursorX += 390;
      if (kind === 'condition') {
        node.subtitle = 'Rama Sí / No · conecta dos salidas antes de validar';
      }
    });
    const end = makeFlowNode(id(), 'end', cursorX, centerY, 'Final', 'Verificar resultado y registrar evidencias', 'QA');
    previous.forEach((from) => edges.push([from, end.id])); nodes.push(end);
    currentFlowId = ''; state.flowName = name; state.flowNodes = nodes; state.flowEdges = edges; flowEdgeLabels.clear(); state.selectedFlowNode = start.id;
    $('#flowNameLabel').textContent = name;
    closeModal(); renderProfiles(); showPage('flows'); renderFlowNodes(); renderFlowEdges();
    window.setTimeout(() => { applyFlowZoom('fit'); selectFlowNode(start.id); }, 80);
    toast(`Borrador «${name}» generado con ${nodes.length} bloques. Revisa y valida la topología.`);
  }
});

const labelWorkflowEdge = (edgeIndex) => {
  const [from, to] = state.flowEdges[edgeIndex] || [];
  if (!from || !to) return;
  const key = `${from}::${to}`;
  showModal({ title: 'Etiquetar conexión', body: `<p class="modal-body-copy">Añade una condición o descripción para esta transición.</p><div class="field"><label for="edgeLabelText">Etiqueta de la conexión</label><input id="edgeLabelText" maxlength="42" value="${safeText(flowEdgeLabels.get(key) || '')}" placeholder="Ej. Sí · Riesgo bajo · Éxito"></div>`, confirm: 'Guardar etiqueta', onConfirm: () => { const label = $('#edgeLabelText').value.trim(); if (label) flowEdgeLabels.set(key, label); else flowEdgeLabels.delete(key); closeModal(); renderFlowEdges(); toast('Conexión actualizada.'); } });
};
$('#flowEdges')?.addEventListener('dblclick', (event) => {
  const edge = event.target.closest('[data-edge]');
  if (edge) labelWorkflowEdge(Number(edge.dataset.edge));
});
$('#flowEdges')?.addEventListener('keydown', (event) => {
  const edge = event.target.closest('[data-edge]');
  if (edge && (event.key === 'Enter' || event.key === ' ')) { event.preventDefault(); labelWorkflowEdge(Number(edge.dataset.edge)); }
});

// Converts board shapes and connector arrows into a first editable machine.
const createFlowFromBoard = () => {
  const shapes = boardState.objects.filter((obj) => ['rect','ellipse','diamond'].includes(obj.type));
  const notes = boardState.objects.filter((obj) => obj.type === 'sticky');
  const connectors = boardState.objects.filter((obj) => ['arrow','multiarrow','line'].includes(obj.type) && obj.points?.length >= 2);
  if (!shapes.length) return toast('Dibuja al menos un rectángulo, círculo o rombo para crear una máquina.', 'warn');
  const center = (obj) => { const b = boardObjectBounds(obj); return { x: b.x + b.w / 2, y: b.y + b.h / 2 }; };
  const nearestShape = (point) => shapes.map((obj) => { const c = center(obj); return { obj, dist: Math.hypot(c.x - point[0], c.y - point[1]) }; }).sort((a,b) => a.dist-b.dist)[0]?.obj;
  const flowNodes = [];
  const shapeToNode = new Map();
  const noteTexts = notes.map((note) => ({ note, point: center(note) }));
  const textObjects = boardState.objects.filter((obj) => obj.type === 'text');
  const minX = Math.min(...shapes.map((obj) => center(obj).x));
  const maxX = Math.max(...shapes.map((obj) => center(obj).x));
  const mapNode = (shape, index) => {
    const label = String(shape.text || '').trim().split('\n');
    const title = label[0] || `Paso ${index + 1}`;
    const nearbyNotes = noteTexts.filter(({point}) => Math.hypot(point.x-center(shape).x, point.y-center(shape).y) < 360).map(({note}) => note.text).filter(Boolean);
    const nearbyText = textObjects.filter((item) => Math.hypot(item.x-center(shape).x, item.y-center(shape).y) < 270).map((item) => item.text).filter(Boolean);
    const details = [label.slice(1).join(' '), ...nearbyNotes, ...nearbyText].filter(Boolean).join(' · ');
    let kind = shape.type === 'diamond' ? 'router' : shape.type === 'ellipse' ? 'agent' : 'agent';
    const lower = title.toLocaleLowerCase('es');
    if (/prompt|instrucci[oó]n/.test(lower)) kind = 'prompt';
    else if (/test|verific|prueba|lint/.test(lower)) kind = 'code';
    else if (/revis|aproba/.test(lower)) kind = 'review';
    else if (/investig|buscar|document/.test(lower)) kind = 'agent';
    const b = boardObjectBounds(shape);
    const x = 160 + Math.max(0, b.x - minX) * 1.45;
    const y = 160 + Math.max(0, b.y - 120) * .56;
    const node = makeFlowNode(`board-${index + 1}-${Date.now()}`, kind, x, y, title, details || flowKindMeta[kind].subtitle, kind === 'code' ? 'QA' : kind === 'review' ? 'Usuario' : flowKindMeta[kind].agent);
    if (kind === 'prompt') node.config = { systemPrompt: details || 'Interpreta el contexto del esquema y ejecuta el paso de forma acotada.', userTemplate: 'Objetivo: {{task}}\nContexto del esquema: {{memory}}\nResultado esperado: {{previous_output}}', responseFormat: 'Markdown', contextSources: ['memory','repository'] };
    flowNodes.push(node); shapeToNode.set(shape.id, node);
  };
  shapes.forEach(mapNode);
  const uniqueEdges = new Map();
  connectors.forEach((connector) => {
    const points = connector.points;
    const sourceShape = nearestShape(points[0]);
    const targetShape = nearestShape(points[points.length - 1]);
    const from = shapeToNode.get(sourceShape?.id)?.id;
    const to = shapeToNode.get(targetShape?.id)?.id;
    if (from && to && from !== to) uniqueEdges.set(`${from}::${to}`, [from, to]);
  });
  let edges = [...uniqueEdges.values()];
  if (!edges.length && flowNodes.length > 1) {
    const ordered = [...flowNodes].sort((a,b) => a.x-b.x || a.y-b.y);
    for (let index = 0; index < ordered.length - 1; index += 1) edges.push([ordered[index].id, ordered[index + 1].id]);
  }
  // Give every otherwise isolated shape a place in the route without inventing a cycle.
  const incoming = (id) => edges.some((edge) => edge[1] === id);
  const outgoing = (id) => edges.some((edge) => edge[0] === id);
  const startX = Math.max(40, Math.min(...flowNodes.map((node) => node.x)) - 390);
  const endX = Math.max(...flowNodes.map((node) => node.x)) + 390;
  const start = makeFlowNode(`board-start-${Date.now()}`, 'start', startX, 390, 'Inicio', 'Esquema convertido desde la pizarra', 'Orquestador');
  const end = makeFlowNode(`board-end-${Date.now()}`, 'end', endX, 390, 'Final', 'Revisar, documentar y cerrar', 'QA');
  flowNodes.forEach((node) => { if (!incoming(node.id)) edges.push([start.id, node.id]); if (!outgoing(node.id)) edges.push([node.id, end.id]); });
  const graph = { nodes: [start, ...flowNodes, end], edges };
  const draftName = `Desde pizarra · ${state.workspace}`;
  showModal({ title: 'Convertir esquema en máquina', body: `<p class="modal-body-copy">Se ha reconocido el esquema y preparado un borrador editable.</p><div class="conversion-stats"><div><b>${flowNodes.length}</b><small>bloques</small></div><div><b>${edges.length}</b><small>conexiones</small></div><div><b>${notes.length}</b><small>post-its usados como contexto</small></div></div><div class="field"><label for="boardFlowName">Nombre de la máquina</label><input id="boardFlowName" value="${safeText(draftName)}" maxlength="64"></div><p class="modal-body-copy">Las flechas conectan las formas más cercanas a sus extremos. Las notas se incorporan como contexto en los bloques próximos. Revisa la topología después de convertir.</p>`, confirm: 'Crear máquina', onConfirm: () => {
    const name = $('#boardFlowName').value.trim() || draftName;
    recordFlow(); currentFlowId = ''; state.flowName = name; state.flowNodes = graph.nodes; state.flowEdges = graph.edges; flowEdgeLabels.clear(); state.selectedFlowNode = start.id;
    $('#flowNameLabel').textContent = name; closeModal(); renderProfiles(); showPage('flows'); renderFlowNodes(); renderFlowEdges();
    window.setTimeout(() => { applyFlowZoom('fit'); selectFlowNode(start.id); }, 80);
    toast(`Máquina «${name}» creada desde la pizarra. Valida las ramas antes de ejecutar.`);
  } });
};

// A cinematic window browser complements, rather than replaces, workspace tabs.
const galleryViews = [
  ['home','⌂','Inicio','Calendario, agenda, notas rápidas y trabajo pendiente','#73b5e8'],
  ['development','⌘','Desarrollo','Conversación de ingeniería, plan y evidencias','#a5a0ff'],
  ['code','</>','Editor de código','IDE, explorador, terminal y asistente contextual','#6bd6cb'],
  ['memory','◉','Memoria neuronal','Mapa 3D, hechos, fuentes y relaciones del proyecto','#a78bfa'],
  ['flows','⑂','Máquinas de trabajo','Editor de nodos, prompts, ramas y ejecuciones','#69c8ef'],
  ['board','▧','Pizarra visual','Esquemas libres, post-its, flechas y conversión a flujo','#efbf78'],
  ['agents','✧','Agentes y equipos','Especialistas, rutas de trabajo y supervisión','#82d8ad'],
  ['skills','▤','Skills','Procedimientos reutilizables y versionados','#d4a7ff'],
  ['connectors','⌘','Conectores','MCP, servicios y herramientas autorizadas','#74c4d9'],
  ['repository','⌘','Repositorio','Archivos, ramas, commits y diferencias','#e2b67b'],
  ['settings','⚙','Configuración','Modelos, memoria, autonomía y apariencia','#a5b1c7'],
  ['help','?','Ayuda','Guía de uso, atajos y conceptos de AGRO','#9caec9']
];
let galleryIndex = 0, galleryPointerStart = null;
let windowPeekIndex = 0, windowPeekTimer = 0, windowPeekCloseTimer = 0;
const renderWindowPeek = () => {
  const item = galleryViews[windowPeekIndex]; if (!item) return;
  const [page, icon, title, description, accent] = item;
  $('#windowPeekTitle').textContent = title;
  $('#windowPeekDescription').textContent = description;
  $('#windowPeekPosition').textContent = `${String(windowPeekIndex+1).padStart(2,'0')} / ${galleryViews.length}`;
  $('#windowPeekArt').style.setProperty('--peek-accent', accent);
  $('#windowPeekArt').dataset.page = page;
  $('#windowPeekPrev').disabled = windowPeekIndex === 0;
  $('#windowPeekNext').disabled = windowPeekIndex === galleryViews.length - 1;
  $('#windowPeekOpen').dataset.openPage = page;
};
const showWindowPeek = () => {
  if (window.matchMedia('(pointer: coarse)').matches || document.body.classList.contains('gallery-open')) return;
  windowPeekIndex = Math.max(0, galleryViews.findIndex(([page]) => page === state.page));
  renderWindowPeek();
  $('#windowPeek')?.classList.remove('hidden');
};
const hideWindowPeek = (immediate = false) => {
  window.clearTimeout(windowPeekTimer); window.clearTimeout(windowPeekCloseTimer);
  if (immediate) $('#windowPeek')?.classList.add('hidden');
  else windowPeekCloseTimer = window.setTimeout(() => $('#windowPeek')?.classList.add('hidden'), 170);
};
const scheduleWindowPeek = () => { window.clearTimeout(windowPeekTimer); window.clearTimeout(windowPeekCloseTimer); windowPeekTimer = window.setTimeout(showWindowPeek, 260); };
$('#windowPeekAnchor')?.addEventListener('pointerenter', scheduleWindowPeek);
$('#windowPeekAnchor')?.addEventListener('pointerleave', () => hideWindowPeek(false));
$('#windowPeek')?.addEventListener('pointerenter', () => { window.clearTimeout(windowPeekCloseTimer); });
$('#windowPeek')?.addEventListener('pointerleave', () => hideWindowPeek(false));
$('#windowPeekPrev')?.addEventListener('click', () => { windowPeekIndex = Math.max(0, windowPeekIndex-1); renderWindowPeek(); });
$('#windowPeekNext')?.addEventListener('click', () => { windowPeekIndex = Math.min(galleryViews.length-1, windowPeekIndex+1); renderWindowPeek(); });
$('#windowPeekOpen')?.addEventListener('click', () => { const page = galleryViews[windowPeekIndex]?.[0]; hideWindowPeek(true); if (page) showPage(page); });
$('#windowPeek')?.addEventListener('wheel', (event) => { if (Math.abs(event.deltaY) < 8) return; event.preventDefault(); windowPeekIndex = Math.max(0, Math.min(galleryViews.length-1, windowPeekIndex + Math.sign(event.deltaY))); renderWindowPeek(); }, { passive:false });
const renderWindowGallery = () => {
  const track = $('#windowGalleryTrack'); if (!track) return;
  track.innerHTML = galleryViews.map(([page, icon, title, description, accent], index) => `<button class="window-gallery-card ${index === galleryIndex ? 'current' : ''}" data-gallery-page="${page}" style="--gallery-accent:${accent}" aria-current="${index === galleryIndex ? 'true' : 'false'}"><span class="gallery-card-top"><i>${icon}</i><small>${String(index + 1).padStart(2,'0')}</small></span><span class="gallery-card-art gallery-art-${page}"><i></i><i></i><i></i><i></i></span><b>${safeText(title)}</b><p>${safeText(description)}</p><span class="gallery-card-foot">${page === state.page ? 'VENTANA ABIERTA' : 'ABRIR ESPACIO'} <strong>↗</strong></span></button>`).join('');
  track.style.setProperty('--gallery-index', galleryIndex);
  const pos = $('#galleryPosition'); if (pos) pos.textContent = `${String(galleryIndex+1).padStart(2,'0')} / ${galleryViews.length}`;
  $('#galleryPrev')?.toggleAttribute('disabled', galleryIndex === 0);
  $('#galleryNext')?.toggleAttribute('disabled', galleryIndex === galleryViews.length - 1);
};
const openWindowGallery = () => {
  const overlay = $('#windowGallery'); if (!overlay) return;
  galleryIndex = Math.max(0, galleryViews.findIndex(([page]) => page === state.page));
  renderWindowGallery(); overlay.classList.remove('hidden'); document.body.classList.add('gallery-open'); overlay.focus();
};
const closeWindowGallery = () => { $('#windowGallery')?.classList.add('hidden'); document.body.classList.remove('gallery-open'); };
const moveGallery = (delta) => { galleryIndex = Math.max(0, Math.min(galleryViews.length - 1, galleryIndex + delta)); renderWindowGallery(); };
const openGalleryWindow = () => { const target = galleryViews[galleryIndex]?.[0]; closeWindowGallery(); if (target) showPage(target); };
$('#windowGalleryButton')?.addEventListener('click', openWindowGallery);
$('#windowGalleryClose')?.addEventListener('click', closeWindowGallery);
$('#galleryPrev')?.addEventListener('click', () => moveGallery(-1));
$('#galleryNext')?.addEventListener('click', () => moveGallery(1));
$('#galleryOpenActive')?.addEventListener('click', openGalleryWindow);
$('#galleryOpenPreview')?.addEventListener('click', () => { const item = galleryViews[galleryIndex]; toast(`${item[2]} · ${item[3]}`); });
$('#windowGalleryTrack')?.addEventListener('click', (event) => {
  const card = event.target.closest('[data-gallery-page]'); if (!card) return;
  const index = galleryViews.findIndex(([page]) => page === card.dataset.galleryPage);
  if (index >= 0) { if (index === galleryIndex) openGalleryWindow(); else { galleryIndex = index; renderWindowGallery(); } }
});
$('#windowGalleryTrack')?.addEventListener('pointerdown', (event) => { galleryPointerStart = { x: event.clientX, index: galleryIndex }; });
$('#windowGalleryTrack')?.addEventListener('pointerup', (event) => { if (!galleryPointerStart) return; const dx = event.clientX - galleryPointerStart.x; if (Math.abs(dx) > 44) moveGallery(dx < 0 ? 1 : -1); galleryPointerStart = null; });
$('#windowGallery')?.addEventListener('wheel', (event) => { if (Math.abs(event.deltaY) > 12 || Math.abs(event.deltaX) > 12) { event.preventDefault(); moveGallery((event.deltaX + event.deltaY) > 0 ? 1 : -1); } }, { passive: false });
$('#windowGallery')?.addEventListener('click', (event) => { if (event.target.id === 'windowGallery') closeWindowGallery(); });
document.addEventListener('keydown', (event) => {
  if ((event.ctrlKey || event.metaKey) && event.shiftKey && event.key.toLowerCase() === 'e') { event.preventDefault(); openWindowGallery(); }
  if ($('#windowGallery') && !$('#windowGallery').classList.contains('hidden')) {
    if (event.key === 'Escape') closeWindowGallery();
    if (event.key === 'ArrowRight' || event.key === 'ArrowDown') { event.preventDefault(); moveGallery(1); }
    if (event.key === 'ArrowLeft' || event.key === 'ArrowUp') { event.preventDefault(); moveGallery(-1); }
    if (event.key === 'Enter') { event.preventDefault(); openGalleryWindow(); }
  }
});

// Memory recall dialog controls.
$('#modalBody')?.addEventListener('input', (event) => { if (event.target.id === 'memoryRecallQuery') renderMemoryRecallResults(); });
$('#modalBody')?.addEventListener('click', (event) => {
  const filter = event.target.closest('[data-recall-filter]');
  if (filter) { recallFilter = filter.dataset.recallFilter; renderMemoryRecallResults(); return; }
  const favorite = event.target.closest('[data-recall-star]');
  if (favorite) { toggleRecallFavorite(favorite.dataset.recallStar); return; }
  const item = event.target.closest('[data-recall-open]');
  if (item) openRecallItem(item.dataset.recallOpen);
});
document.addEventListener('click', (event) => {
  const action = trustedTarget(event, '[data-action]')?.dataset.action;
  if (action === 'memory-recall') openMemoryRecall();
  if (action === 'flow-prompt-builder') flowPromptBuilder();
});

// Project chat selector and creation dialog.
$('#codeChatSessionSelect')?.addEventListener('change', (event) => switchProjectChat(event.target.value));
$('#codeChatNew')?.addEventListener('click', () => showModal({ title: 'Nuevo chat del proyecto', body: '<div class="field"><label for="newProjectChatName">Nombre de la conversación</label><input id="newProjectChatName" maxlength="65" placeholder="Ej. Refactor del proveedor de memoria"></div><p class="modal-body-copy">Cada espacio mantiene sus propias conversaciones y sus historiales no se mezclan.</p>', confirm: 'Crear conversación', onConfirm: () => { const title = $('#newProjectChatName').value.trim(); if (!title) return toast('Escribe un nombre.', 'warn'); createProjectChat(title); closeModal(); } }));

// Persist workspace mutations after user actions (node edits, notes, flow changes,
// profile changes, resource installs, calendar navigation and whiteboard hand-offs).
document.addEventListener('click', (event) => {
  if (event.target.closest('#windowPeek')) return;
  scheduleWorkspaceAutosave();
}, true);
