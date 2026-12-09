/* AGRO · Memoria: el cerebro como grafo, búsqueda y detalle de páginas.
 * Script clásico: comparte el ámbito global con los demás de ui/js, que se cargan en orden desde index.html. */
'use strict';

// ---------------------------------------------------------------------------
// 3. Memory graph
// ---------------------------------------------------------------------------
// The memory field shows the shared brain (/api/brain/graph). The core node is the active project.
const CORE_ID = 'nucleo';
const BRAIN_TYPES = {
  concepto: { symbol: '◇', color: '#66aaff' }, decision: { symbol: '✧', color: '#f0ba67' },
  proceso: { symbol: '↗', color: '#4ad39b' }, arquitectura: { symbol: '⬡', color: '#a78bff' },
  skill: { symbol: '✦', color: '#57d6e8' }, herramienta: { symbol: '⌘', color: '#3fc9b0' },
  agente: { symbol: '☗', color: '#ffb35c' }, orden: { symbol: '▣', color: '#c7e86a' },
  preferencia: { symbol: '♥', color: '#ff8fb8' }, fuente: { symbol: '▤', color: '#9aa6b8' },
  sesion: { symbol: '◷', color: '#6f7a8c' }, pregunta: { symbol: '?', color: '#e8edf5' }
};
const memoryNodes = [];
const memoryEdges = [];
const brainInfo = { root: '', project: '', pending: 0, loadedAt: null };
const seededHash = (text) => { let h=2166136261; for (let i=0;i<text.length;i++) h=Math.imul(h ^ text.charCodeAt(i),16777619); return h>>>0; };
const seededRandom = (seed) => { let x=seed>>>0; return () => { x += 0x6D2B79F5; let t=x; t=Math.imul(t^(t>>>15),t|1); t^=t+Math.imul(t^(t>>>7),t|61); return ((t^(t>>>14))>>>0)/4294967296; }; };

const coreNode = () => ({
  id: CORE_ID, label: state.workspace, type: 'nucleo', typeName: 'Proyecto activo', status: 'validated',
  phase: .1, x: 380, y: 270, color: '#8c83ff', desc: 'Cerebro del proyecto activo, unido al cerebro global.',
  source: brainInfo.root || 'Cerebro compartido', relations: []
});

const brainNode = (page) => {
  const rnd = seededRandom(seededHash(page.key));
  return {
    id: page.key, label: page.title, type: page.type, typeName: page.typeName,
    status: page.status === 'validada' ? 'validated' : 'proposed', phase: rnd() * Math.PI * 2,
    x: 60 + rnd() * 650, y: 70 + rnd() * 440, color: BRAIN_TYPES[page.type]?.color || '#74aaff',
    desc: page.description || 'Sin descripción.', source: page.brain, uses: page.uses, updated: page.updated, relations: []
  };
};

const updateMemoryStats = () => {
  const pages = memoryNodes.length - 1;
  $('#memoryNodeStat') && ($('#memoryNodeStat').textContent = pages.toLocaleString('es'));
  $('#memoryEdgeStat') && ($('#memoryEdgeStat').textContent = memoryEdges.length.toLocaleString('es'));
  $('#memoryPendingStat') && ($('#memoryPendingStat').textContent = brainInfo.pending.toLocaleString('es'));
  $('#memorySyncStat') && ($('#memorySyncStat').textContent = brainInfo.loadedAt
    ? brainInfo.loadedAt.toLocaleTimeString('es', { hour: '2-digit', minute: '2-digit' }) : 'sin conexión');
};

const loadBrain = async () => {
  let data;
  try {
    const response = await fetch('/api/brain/graph');
    if (!response.ok) throw new Error(`HTTP ${response.status}`);
    data = await response.json();
  } catch (error) {
    console.warn('No se pudo leer el cerebro:', error);
    memoryNodes.splice(0, memoryNodes.length, coreNode());
    memoryEdges.splice(0, memoryEdges.length);
    updateMemoryStats();
    return;
  }
  Object.assign(brainInfo, { root: data.root, project: data.project, pending: data.pending, loadedAt: new Date() });
  const nodes = [coreNode(), ...data.nodes.map(brainNode)];
  const byId = new Map(nodes.map((node) => [node.id, node]));
  const edges = data.edges.filter(([a, b]) => byId.has(a) && byId.has(b));
  nodes.filter((node) => node.source === data.project).forEach((node) => edges.push([CORE_ID, node.id]));
  edges.forEach(([a, b]) => {
    byId.get(a).relations.push(byId.get(b).label);
    byId.get(b).relations.push(byId.get(a).label);
  });
  nodes.forEach(placeMemoryNode);
  memoryNodes.splice(0, memoryNodes.length, ...nodes);
  memoryEdges.splice(0, memoryEdges.length, ...edges);
  if (!byId.has(state.selectedMemoryNode)) state.selectedMemoryNode = CORE_ID;
  updateMemoryStats();
  selectMemoryNode(state.selectedMemoryNode);
  renderMemory3D();
};

const selectMemoryNode = (id) => {
  const node = memoryNodes.find((item) => item.id === id);
  if (!node) return;
  state.selectedMemoryNode = id;
  $('#memorySymbol').textContent = BRAIN_TYPES[node.type]?.symbol || '◎';
  $('#memoryTitle').textContent = node.label;
  $('#memoryDescription').textContent = node.desc;
  $('#memoryType').textContent = node.typeName;
  $('#memorySource').textContent = node.source;
  $('#memoryUpdated') && ($('#memoryUpdated').textContent = node.updated ? new Date(node.updated).toLocaleString('es-ES', { day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit' }) : '—');
  const statusBadge = $('.memory-detail .badge');
  if (statusBadge) { statusBadge.textContent = node.status === 'proposed' ? 'Propuesto' : 'Validado'; statusBadge.className = `badge ${node.status === 'proposed' ? 'warn' : 'good'}`; }
  $('#memoryRelations').innerHTML = node.relations.length
    ? node.relations.map((relation) => `<span>→ ${safeText(relation)}</span>`).join('')
    : '<span class="muted">Sin relaciones todavía.</span>';
  renderMemoryGraph();
};

// The knowledge graph is intentionally rendered as an animated field, not a static diagram.
// Nodes remain semantic objects; animation is a visual projection of the stored relationships.
const graphRuntime = {
  nodeElements: new Map(),
  nodeParts: new Map(),
  neighbours: new Map(),
  heavy: false,
  edgeElements: [],
  particleElements: [],
  drag: null,
  hoverId: null,
  loopStarted: false,
  lastFrame: 0,
  raf: 0,
  lastPointer: { x: 0, y: 0 }
};

// Un tipo sin casilla (uno nuevo del cerebro) se ve igualmente: nunca desaparece nada por no tener filtro.
const graphEnabledFilters = () => {
  const boxes = $$('[data-filter]');
  const enabled = new Set(boxes.filter((input) => input.checked).map((input) => input.dataset.filter));
  const filtered = new Set(boxes.map((input) => input.dataset.filter));
  return { has: (type) => enabled.has(type) || !filtered.has(type) };
};
const graphEnabledStatuses = () => new Set($$('[data-status-filter]').filter((input) => input.checked).map((input) => input.dataset.statusFilter));
const graphNodePosition = (node, time = performance.now()) => {
  if (!state.graphEnergy || graphRuntime.drag?.id === node.id) return { x: node.x, y: node.y };
  const phase = (node.phase ?? 0) + time * .00042;
  const amplitude = node.id === CORE_ID ? 1.6 : 4.2;
  return {
    x: node.x + Math.cos(phase * .83) * amplitude,
    y: node.y + Math.sin(phase) * amplitude * .72
  };
};
const graphPointFromEvent = (event) => {
  const svg = $('#memoryGraph');
  if (!svg?.getScreenCTM()) return { x: 380, y: 280 };
  const point = new DOMPoint(event.clientX, event.clientY).matrixTransform(svg.getScreenCTM().inverse());
  const cx = 380 + state.graphPanX, cy = 280 + state.graphPanY;
  const dx = point.x - cx, dy = point.y - cy;
  const angle = -state.graphRotation * Math.PI / 180;
  const cosine = Math.cos(angle), sine = Math.sin(angle);
  return {
    x: 380 + (dx * cosine - dy * sine) / state.graphScale,
    y: 280 + (dx * sine + dy * cosine) / state.graphScale
  };
};
const graphSetViewport = () => {
  const viewport = $('#graphViewport');
  if (!viewport) return;
  viewport.setAttribute('transform', `translate(${380 + state.graphPanX} ${280 + state.graphPanY}) rotate(${state.graphRotation}) scale(${state.graphScale}) translate(-380 -280)`);
  const zoomLabel = $('#graphZoomValue');
  if (zoomLabel) zoomLabel.value = `${Math.round(state.graphScale * 100)}%`;
  if (zoomLabel) zoomLabel.textContent = `${Math.round(state.graphScale * 100)}%`;
  const panel = $('#memoryGraphPanel');
  if (panel) panel.style.setProperty('--graph-rotation', `${state.graphRotation}deg`);
};

const HEAVY_GRAPH_NODES = 400;          // a partir de aquí el grafo deja los adornos animados
const MAX_GRAPH_PARTICLE_EDGES = 300;   // partículas de energía solo en grafos pequeños
const renderMemoryGraph = () => {
  const svg = $('#memoryGraph');
  if (!svg) return;
  const enabled = graphEnabledFilters();
  const statuses = graphEnabledStatuses();
  const query = ($('#memorySearch')?.value || '').trim().toLowerCase();
  const visibleNodes = memoryNodes.filter((node) => (node.id === CORE_ID || enabled.has(node.type))
    && statuses.has(node.status || 'validated')
    && (!query || `${node.label} ${node.desc} ${node.source}`.toLowerCase().includes(query)));
  const visibleIds = new Set(visibleNodes.map((node) => node.id));
  const edges = memoryEdges.filter(([a, b]) => visibleIds.has(a) && visibleIds.has(b));
  $('#graphEdges').innerHTML = edges.map(([a, b], index) => `<path class="graph-edge ${a === state.selectedMemoryNode || b === state.selectedMemoryNode ? 'is-active' : ''}" data-edge-index="${index}" d="M0 0 L0 0"/>`).join('');
  const heavy = visibleNodes.length > HEAVY_GRAPH_NODES;
  graphRuntime.heavy = heavy;
  $('#graphEnergy').innerHTML = heavy || edges.length > MAX_GRAPH_PARTICLE_EDGES ? '' : edges.map((_, index) => [0, 1].map((lane) => `<circle class="energy-particle" data-particle-index="${index}" data-particle-lane="${lane}" r="${lane === 0 ? 2.8 : 1.8}"/>`).join('')).join('');
  $('#graphNodes').innerHTML = visibleNodes.map((node) => {
    const core = node.id === CORE_ID;
    const radius = core ? 26 : 18;
    const safeLabel = safeText(node.label);
    const stateClass = (node.status || 'validated') === 'proposed' ? 'proposed' : 'validated';
    return `<g class="graph-node ${core ? 'core-node' : ''} ${node.id === state.selectedMemoryNode ? 'selected' : ''} ${stateClass}" data-memory-node="${safeText(node.id)}" style="--node-color:${safePaint(node.color, '#72a9ff')};color:${safePaint(node.color, '#72a9ff')}" tabindex="0" role="button" aria-label="Abrir ${safeLabel}">
      <circle class="node-aura" r="${radius + 17}"/>
      <circle class="node-orbit" r="${radius + 9}"/>
      <circle class="node-halo" r="${radius}"/>
      <circle class="node-core" r="${core ? 10 : 6}"/>
      <circle class="node-specular" r="${core ? 3.2 : 2}"/>
      <path class="node-crosshair" d="M-${radius + 5} 0 H-${radius - 1} M${radius - 5} 0 H${radius - 1} M0 -${radius + 5} V-${radius - 1} M0 ${radius - 5} V${radius - 1}"/>
      <g class="node-copy"><text class="node-label" y="${radius + 24}">${safeLabel}</text><text class="node-sub" y="${radius + 38}">${safeText(node.typeName)}</text></g>
    </g>`;
  }).join('');
  graphRuntime.nodeElements = new Map($$('#graphNodes [data-memory-node]').map((element) => [element.dataset.memoryNode, element]));
  graphRuntime.nodeParts = new Map([...graphRuntime.nodeElements].map(([id, element]) => [id, { aura: element.querySelector('.node-aura'), orbit: element.querySelector('.node-orbit'), copy: element.querySelector('.node-copy') }]));
  graphRuntime.neighbours = new Map();
  memoryEdges.forEach(([a, b]) => {
    if (!graphRuntime.neighbours.has(a)) graphRuntime.neighbours.set(a, new Set());
    if (!graphRuntime.neighbours.has(b)) graphRuntime.neighbours.set(b, new Set());
    graphRuntime.neighbours.get(a).add(b); graphRuntime.neighbours.get(b).add(a);
  });
  graphRuntime.edgeElements = edges.map((edge, index) => ({ edge, element: $(`#graphEdges [data-edge-index="${index}"]`) }));
  graphRuntime.particleElements = $$('#graphEnergy [data-particle-index]');
  const count = $('#graphNodeCount');
  if (count) count.textContent = `${visibleNodes.length} nodos visibles · ${edges.length} vínculos`;
  graphSetViewport();
  updateGraphSelection();
  updateMemoryGraphFrame(performance.now());
};

const updateGraphSelection = () => {
  graphRuntime.nodeElements.forEach((element, id) => {
    element.classList.toggle('selected', id === state.selectedMemoryNode);
    const neighbour = Boolean(graphRuntime.hoverId && graphRuntime.neighbours?.get(graphRuntime.hoverId)?.has(id));
    element.classList.toggle('is-neighbour', Boolean(graphRuntime.hoverId && neighbour));
    element.classList.toggle('is-muted', Boolean(graphRuntime.hoverId && id !== graphRuntime.hoverId && !neighbour));
  });
  graphRuntime.edgeElements.forEach(({ edge, element }) => {
    const [a, b] = edge;
    const active = graphRuntime.hoverId ? (a === graphRuntime.hoverId || b === graphRuntime.hoverId)
      : (a === state.selectedMemoryNode || b === state.selectedMemoryNode);
    element?.classList.toggle('is-active', active);
    element?.classList.toggle('is-muted', Boolean(graphRuntime.hoverId && !active));
  });
};

const updateMemoryGraphFrame = (time) => {
  const svg = $('#memoryGraph');
  if (!svg || state.page !== 'memory') return;
  if (graphRuntime.lastFrame) {
    const delta = Math.min(40, time - graphRuntime.lastFrame);
    if (state.graphAutoRotate && !graphRuntime.drag) state.graphRotation = (state.graphRotation + delta * .0018 * state.graphSpeed) % 360;
  }
  graphRuntime.lastFrame = time;
  graphSetViewport();

  const positions = new Map();
  memoryNodes.forEach((node) => {
    const element = graphRuntime.nodeElements.get(node.id);
    if (!element) return;
    const pos = graphNodePosition(node, time);
    positions.set(node.id, pos);
    element.setAttribute('transform', `translate(${pos.x} ${pos.y})`);
    const { aura, orbit, copy } = graphRuntime.nodeParts.get(node.id) || {};
    copy?.setAttribute('transform', `rotate(${-state.graphRotation})`);
    if (graphRuntime.heavy) return;   // con muchos nodos, sin pulsos: lo importante es que se mueva fluido
    aura?.setAttribute('r', `${(node.id === CORE_ID ? 43 : 35) + Math.sin(time * .002 + (node.phase || 0)) * (state.graphEnergy ? 3.2 : .5)}`);
    orbit?.setAttribute('stroke-dashoffset', `${-time * .018 - (node.phase || 0) * 12}`);
  });

  graphRuntime.edgeElements.forEach(({ edge, element }, index) => {
    if (!element) return;
    const a = positions.get(edge[0]), b = positions.get(edge[1]);
    if (!a || !b) return;
    const midX = (a.x + b.x) / 2, midY = (a.y + b.y) / 2;
    const bend = ((index % 2) ? 1 : -1) * 15;
    element.setAttribute('d', `M${a.x} ${a.y} Q${midX + bend} ${midY - bend} ${b.x} ${b.y}`);
  });

  graphRuntime.particleElements.forEach((particle) => {
    const edgeIndex = Number(particle.dataset.particleIndex);
    const lane = Number(particle.dataset.particleLane || 0);
    const edge = graphRuntime.edgeElements[edgeIndex]?.edge;
    if (!edge) return;
    const a = positions.get(edge[0]), b = positions.get(edge[1]);
    if (!a || !b) return;
    const progress = ((time * (state.graphEnergy ? .000085 : .000025) + edgeIndex * .173 + lane * .5) % 1);
    const midX = (a.x + b.x) / 2 + ((edgeIndex % 2) ? 15 : -15);
    const midY = (a.y + b.y) / 2 - ((edgeIndex % 2) ? 15 : -15);
    const inv = 1 - progress;
    const x = inv * inv * a.x + 2 * inv * progress * midX + progress * progress * b.x;
    const y = inv * inv * a.y + 2 * inv * progress * midY + progress * progress * b.y;
    particle.setAttribute('cx', x);
    particle.setAttribute('cy', y);
    particle.style.opacity = state.graphEnergy ? String(.42 + Math.sin(time * .01 + edgeIndex + lane) * .34) : '.2';
  });
};

const startMemoryGraphLoop = () => {
  if (graphRuntime.loopStarted || window.matchMedia('(prefers-reduced-motion: reduce)').matches) return;
  graphRuntime.loopStarted = true;
  const tick = (time) => {
    if (!graphRuntime.loopStarted || state.page !== 'memory') { graphRuntime.loopStarted = false; return; }
    updateMemoryGraphFrame(time);
    graphRuntime.raf = window.requestAnimationFrame(tick);
  };
  graphRuntime.raf = window.requestAnimationFrame(tick);
};

const graphSetHover = (id, event) => {
  if (graphRuntime.hoverId === id) return;
  graphRuntime.hoverId = id;
  updateGraphSelection();
  const tooltip = $('#graphTooltip');
  if (!tooltip) return;
  if (!id) {
    tooltip.classList.remove('visible');
    return;
  }
  const node = memoryNodes.find((item) => item.id === id);
  if (!node) return;
  tooltip.innerHTML = `<b>${safeText(node.label)}</b><span>${safeText(node.typeName)} · ${node.status === 'proposed' ? 'Propuesto' : 'Validado'}</span><small>${safeText(node.source)}</small>`;
  tooltip.classList.add('visible');
  graphMoveTooltip(event);
};
const graphMoveTooltip = (event) => {
  const panel = $('#memoryGraphPanel'), tooltip = $('#graphTooltip');
  if (!panel || !tooltip || !event) return;
  const rect = panel.getBoundingClientRect();
  const left = Math.max(10, Math.min(rect.width - 220, event.clientX - rect.left + 18));
  const top = Math.max(62, Math.min(rect.height - 92, event.clientY - rect.top + 16));
  tooltip.style.left = `${left}px`;
  tooltip.style.top = `${top}px`;
};

const memoryGraph = $('#memoryGraph');
memoryGraph?.addEventListener('pointermove', (event) => {
  graphMoveTooltip(event);
  if (!graphRuntime.drag) {
    const nodeEl = event.target.closest?.('[data-memory-node]');
    graphSetHover(nodeEl?.dataset.memoryNode || null, event);
    return;
  }
  const point = graphPointFromEvent(event);
  const drag = graphRuntime.drag;
  const dx = event.clientX - drag.startClientX, dy = event.clientY - drag.startClientY;
  if (Math.abs(dx) + Math.abs(dy) > 4) drag.moved = true;
  if (!drag.moved) return;
  if (drag.kind === 'node') {
    const node = memoryNodes.find((item) => item.id === drag.id);
    if (!node) return;
    node.x = Math.max(42, Math.min(718, point.x + drag.offsetX));
    node.y = Math.max(78, Math.min(510, point.y + drag.offsetY));
    const pos = graphNodePosition(node, event.timeStamp);
    graphRuntime.nodeElements.get(node.id)?.setAttribute('transform', `translate(${pos.x} ${pos.y})`);
    // Update the selected node's incident links immediately while dragging.
    graphRuntime.edgeElements.forEach(({ edge, element }, index) => {
      const a = graphRuntime.nodeElements.get(edge[0]), b = graphRuntime.nodeElements.get(edge[1]);
      if (edge[0] !== node.id && edge[1] !== node.id) return;
      const nodeA = memoryNodes.find((n) => n.id === edge[0]), nodeB = memoryNodes.find((n) => n.id === edge[1]);
      if (!nodeA || !nodeB) return;
      const pa = graphNodePosition(nodeA, event.timeStamp), pb = graphNodePosition(nodeB, event.timeStamp);
      const midX = (pa.x + pb.x) / 2, midY = (pa.y + pb.y) / 2, bend = index % 2 ? 15 : -15;
      element?.setAttribute('d', `M${pa.x} ${pa.y} Q${midX + bend} ${midY - bend} ${pb.x} ${pb.y}`);
    });
  } else {
    state.graphPanX = drag.originPanX + (event.clientX - drag.startClientX) * 760 / Math.max(1, memoryGraph.clientWidth);
    state.graphPanY = drag.originPanY + (event.clientY - drag.startClientY) * 560 / Math.max(1, memoryGraph.clientHeight);
    graphSetViewport();
  }
});
memoryGraph?.addEventListener('pointerdown', (event) => {
  if (event.button !== 0) return;
  const nodeEl = event.target.closest?.('[data-memory-node]');
  if (nodeEl) {
    const node = memoryNodes.find((item) => item.id === nodeEl.dataset.memoryNode);
    if (!node) return;
    const point = graphPointFromEvent(event), visual = graphNodePosition(node);
    graphRuntime.drag = { kind: 'node', id: node.id, startClientX: event.clientX, startClientY: event.clientY, offsetX: node.x - visual.x, offsetY: node.y - visual.y, moved: false };
    selectMemoryNode(node.id);
  } else {
    graphRuntime.drag = { kind: 'pan', startClientX: event.clientX, startClientY: event.clientY, originPanX: state.graphPanX, originPanY: state.graphPanY, moved: false };
  }
  memoryGraph.classList.add('is-dragging');
  memoryGraph.setPointerCapture?.(event.pointerId);
});
const endGraphDrag = () => {
  if (!graphRuntime.drag) return;
  const moved = graphRuntime.drag.moved;
  graphRuntime.drag = null;
  memoryGraph?.classList.remove('is-dragging');
  if (moved) {
    memoryGraph.dataset.dragged = 'true';
    window.setTimeout(() => delete memoryGraph.dataset.dragged, 80);
    toast('Vista de memoria reorganizada.');
  }
};
memoryGraph?.addEventListener('pointerup', endGraphDrag);
memoryGraph?.addEventListener('pointercancel', endGraphDrag);
memoryGraph?.addEventListener('pointerleave', () => { if (!graphRuntime.drag) graphSetHover(null); });
memoryGraph?.addEventListener('click', (event) => {
  if (memoryGraph.dataset.dragged === 'true') return;
  const nodeEl = event.target.closest?.('[data-memory-node]');
  if (nodeEl) selectMemoryNode(nodeEl.dataset.memoryNode);
});
memoryGraph?.addEventListener('keydown', (event) => {
  if ((event.key === 'Enter' || event.key === ' ') && event.target.matches('[data-memory-node]')) selectMemoryNode(event.target.dataset.memoryNode);
});
memoryGraph?.addEventListener('wheel', (event) => {
  event.preventDefault();
  state.graphScale = Math.max(.55, Math.min(2.15, state.graphScale + (event.deltaY < 0 ? .07 : -.07)));
  graphSetViewport();
}, { passive: false });

$('#memorySearch')?.addEventListener('input', renderMemoryGraph);
$$('[data-filter], [data-status-filter]').forEach((input) => input.addEventListener('change', renderMemoryGraph));
$('#graphZoomIn')?.addEventListener('click', () => { state.graphScale = Math.min(2.15, state.graphScale + .12); graphSetViewport(); });
$('#graphZoomOut')?.addEventListener('click', () => { state.graphScale = Math.max(.55, state.graphScale - .12); graphSetViewport(); });
$('#graphRotateLeft')?.addEventListener('click', () => { state.graphRotation -= 15; graphSetViewport(); });
$('#graphRotateRight')?.addEventListener('click', () => { state.graphRotation += 15; graphSetViewport(); });
$('#graphSpinToggle')?.addEventListener('click', (event) => {
  state.graphAutoRotate = !state.graphAutoRotate;
  event.currentTarget.classList.toggle('active', state.graphAutoRotate);
  event.currentTarget.setAttribute('aria-pressed', String(state.graphAutoRotate));
  toast(state.graphAutoRotate ? 'Rotación orbital activada.' : 'Rotación automática pausada.');
});
$('#graphSpeedRange')?.addEventListener('input', (event) => {
  state.graphSpeed = Number(event.target.value);
  const label = $('#graphSpeedLabel');
  if (label) label.textContent = `${state.graphSpeed.toFixed(1)}×`;
});
$('#graphFullscreen')?.addEventListener('click', (event) => {
  const panel = $('#memoryGraphPanel');
  const expanded = panel.classList.toggle('graph-fullscreen');
  document.body.classList.toggle('graph-fullscreen-active', expanded);
  event.currentTarget.classList.toggle('active', expanded);
  event.currentTarget.title = expanded ? 'Salir de pantalla ampliada' : 'Expandir red';
  toast(expanded ? 'Red de memoria ampliada.' : 'Vista normal restaurada.');
});
$('#homeLivingGraph')?.addEventListener('click', () => showPage('memory'));
$('#homeLivingGraph')?.addEventListener('keydown', (event) => {
  if (event.key === 'Enter' || event.key === ' ') { event.preventDefault(); showPage('memory'); }
});
$('#graphEnergyToggle')?.addEventListener('click', (event) => {
  state.graphEnergy = !state.graphEnergy;
  event.currentTarget.classList.toggle('active', state.graphEnergy);
  event.currentTarget.setAttribute('aria-pressed', String(state.graphEnergy));
  toast(state.graphEnergy ? 'Campo eléctrico intensificado.' : 'Animaciones reducidas.');
});
$('#graphReset')?.addEventListener('click', () => {
  state.graphScale = 1; state.graphRotation = 0; state.graphPanX = 0; state.graphPanY = 0; state.graphAutoRotate = true; state.graphEnergy = true; state.graphSpeed = 1;
  $('#memorySearch').value = '';
  $$('[data-filter], [data-status-filter]').forEach((input) => { input.checked = true; });
  $('#graphSpinToggle')?.classList.add('active'); $('#graphEnergyToggle')?.classList.add('active');
  if ($('#graphSpeedRange')) $('#graphSpeedRange').value = '1';
  if ($('#graphSpeedLabel')) $('#graphSpeedLabel').textContent = '1.0×';
  renderMemoryGraph(); renderMemory3D(); toast('Campo neuronal centrado.');
});
