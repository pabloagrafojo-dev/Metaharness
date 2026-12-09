/* AGRO · Máquinas: lienzo, bloques, conexiones, ejecución, programación y plantillas.
 * Script clásico: comparte el ámbito global con los demás de ui/js, que se cargan en orden desde index.html. */
'use strict';

// ---------------------------------------------------------------------------
// 4. Workflow canvas editor
// ---------------------------------------------------------------------------
const flowKindMeta = {
  start: { icon: '◎', label: 'Inicio', title: 'Nueva petición', subtitle: 'Recibir objetivo y contexto', agent: 'Orquestador' },
  trigger: { icon: 'ϟ', label: 'Disparador', title: 'Evento de entrada', subtitle: 'Iniciar por condición o evento', agent: 'Sistema' },
  condition: { icon: '◇', label: 'Condición', title: 'Evaluar condición', subtitle: 'Rama Sí / No', agent: 'Reglas' },
  parallel: { icon: '⑂', label: 'Paralelo', title: 'Ejecutar en paralelo', subtitle: 'Dividir tareas independientes', agent: 'Orquestador' },
  merge: { icon: '⋈', label: 'Unión', title: 'Consolidar resultados', subtitle: 'Unir ramas completadas', agent: 'Orquestador' },
  loop: { icon: '↻', label: 'Bucle', title: 'Repetir comprobación', subtitle: 'Iterar hasta cumplir condición', agent: 'Reglas' },
  wait: { icon: '◷', label: 'Esperar', title: 'Esperar respuesta', subtitle: 'Pausa con vencimiento', agent: 'Sistema' },
  end: { icon: '⚑', label: 'Final', title: 'Verificar y cerrar', subtitle: 'Guardar resultado y evidencias', agent: 'QA' },
  agent: { icon: '✧', label: 'Agente IA', title: 'Agente especialista', subtitle: 'Razonamiento acotado por tarea', agent: 'Developer' },
  skill: { icon: '▤', label: 'Skill', title: 'Ejecutar skill', subtitle: 'Capacidad reutilizable', agent: 'Skill' },
  tool: { icon: '⌘', label: 'Conector', title: 'Invocar herramienta', subtitle: 'Operación con permisos', agent: 'Conector' },
  code: { icon: '&lt;/&gt;', label: 'Código', title: 'Ejecutar verificación', subtitle: 'Paso determinista por código', agent: 'Runtime' },
  memory: { icon: '◉', label: 'Memoria', title: 'Recuperar contexto', subtitle: 'Consultar memoria del proyecto', agent: 'Memory' },
  prompt: { icon: '✎', label: 'Prompt', title: 'Definir instrucciones', subtitle: 'Prompt de sistema y plantilla de tarea', agent: 'Prompt Builder' },
  note: { icon: '▧', label: 'Nota', title: 'Anotación de proceso', subtitle: 'Contexto o aclaración para el equipo', agent: 'Documentador' },
  model: { icon: '◈', label: 'Modelo', title: 'Seleccionar modelo', subtitle: 'Modelo, parámetros y salida', agent: 'Runtime' },
  guard: { icon: '⬡', label: 'Guardrail', title: 'Comprobar límites', subtitle: 'Permisos, políticas y riesgo', agent: 'Policy Engine' },
  input: { icon: '⇥', label: 'Entrada', title: 'Normalizar entrada', subtitle: 'Validar payload y variables', agent: 'Runtime' },
  output: { icon: '⇤', label: 'Salida', title: 'Formatear resultado', subtitle: 'Contrato de salida y evidencias', agent: 'Runtime' },
  memory_write: { icon: '⌑', label: 'Escribir memoria', title: 'Proponer actualización', subtitle: 'Consolidar hechos y decisiones', agent: 'Memory' },
  notify: { icon: '♧', label: 'Notificar', title: 'Enviar notificación', subtitle: 'Avisar a usuario o canal', agent: 'Sistema' },
  retry: { icon: '↻', label: 'Reintentar', title: 'Política de reintentos', subtitle: 'Recuperar un paso fallido', agent: 'Runtime' },
  router: { icon: '⑃', label: 'Enrutador', title: 'Elegir ruta', subtitle: 'Distribuir según atributos', agent: 'Orquestador' },
  subflow: { icon: '▣', label: 'Subflujo', title: 'Ejecutar submáquina', subtitle: 'Invocar un perfil reutilizable', agent: 'Orquestador' },
  review: { icon: '✓', label: 'Revisión', title: 'Revisión humana', subtitle: 'Aprobación o corrección', agent: 'Usuario' }
};
// Quién puede hacer un paso: AGRO, AGRO con un modelo por API o una cuadrilla.
let apiExecutors = [];
let crewExecutors = ['Claude Code', 'Antigravity', 'Codex', 'Hermes', 'OpenCode'];   // hasta que conteste el servidor
const flowExecutors = () => ['AGRO', ...apiExecutors, ...crewExecutors];
const loadApiExecutors = async () => {
  try { apiExecutors = (await callApi('/api/providers')).providers.filter((item) => item.hasKey).map((item) => `API · ${item.name}`); }
  catch (error) { apiExecutors = []; }
  try { crewExecutors = (await callApi('/api/crews/names')).names; } catch (error) { /* se queda la lista conocida */ }
};
const makeFlowNode = (id, kind, x, y, title, subtitle, agent, extra = {}) => ({
  id, kind, x, y, title, subtitle, agent,
  autonomy: kind === 'review' ? 'human' : ['code', 'memory', 'memory_write', 'tool', 'prompt', 'input', 'output', 'guard'].includes(kind) ? 'auto' : 'review',
  timeout: kind === 'wait' ? 1440 : 300,
  retries: kind === 'code' ? 1 : 2,
  instructions: '',
  config: {},
  ...extra
});
// A new machine starts with a single start block; saved machines live in the project's flujos/ folder.
const blankFlow = () => ({ nodes: [makeFlowNode('inicio', 'start', 300, 260, 'Inicio', 'Recibir la petición', 'AGRO')], edges: [] });
state.flowNodes = blankFlow().nodes;
state.flowEdges = [];

const snapshotFlow = () => ({ nodes: state.flowNodes.map((n) => ({ ...n })), edges: state.flowEdges.map((e) => [...e]) });
const recordFlow = () => {
  state.flowHistory.push(snapshotFlow());
  if (state.flowHistory.length > 50) state.flowHistory.shift();
  state.flowFuture = [];
};
const restoreFlow = (snapshot) => {
  state.flowNodes = snapshot.nodes.map(cleanFlowNode);
  state.flowEdges = snapshot.edges.map((e) => [...e]);
  renderFlowNodes();
  renderFlowEdges();
  selectFlowNode(state.selectedFlowNode);
};
const flowNodeWidth = 286;
const flowNodeHeight = 154;
const flowEdgeLabels = new Map();
const renderFlowNodes = () => {
  const layer = $('#flowNodesLayer');
  if (!layer) return;
  layer.innerHTML = state.flowNodes.map((node) => {
    const meta = flowKindMeta[node.kind] || flowKindMeta.agent;
    const autonomyLabel = node.autonomy === 'human' ? 'HUMANO' : node.autonomy === 'review' ? 'REVISIÓN' : 'AUTO';
    return `<article class="flow-node ${safeText(node.kind)} ${node.id === state.selectedFlowNode ? 'selected' : ''}" data-node="${safeText(node.id)}" tabindex="0" role="button" aria-label="${safeText(node.title)}" style="left:${finiteNumber(node.x)}px;top:${finiteNumber(node.y)}px">
      ${node.kind !== 'start' ? `<button type="button" class="in-port" data-node-port="in" title="Entrada: datos / contexto" aria-label="Conectar entrada"><span>IN</span></button>` : ''}
      ${node.kind !== 'end' ? `<button type="button" class="out-port" data-node-port="out" title="Salida: resultado / payload" aria-label="Conectar salida"><span>OUT</span></button>` : ''}
      <div class="node-head"><span class="node-kind-icon">${meta.icon}</span><span class="node-kind-label">${meta.label}</span><span class="node-state-led"></span></div>
      <b>${safeText(node.title)}</b><small>${safeText(node.subtitle)}</small>
      <div class="node-meta"><em>${safeText(node.agent || meta.agent)}</em><span>${autonomyLabel}</span></div>
      ${node.kind === 'prompt' ? `<div class="node-prompt-preview">${safeText((node.config?.systemPrompt || 'Prompt pendiente').slice(0, 64))}</div>` : ''}
    </article>`;
  }).join('');
  renderFlowEdges();
  renderFlowMinimap();
};
const renderFlowEdges = () => {
  const edgeLayer = $('#flowEdges');
  if (!edgeLayer) return;
  const edges = state.flowEdges.map(([fromId, toId], index) => {
    const from = state.flowNodes.find((node) => node.id === fromId);
    const to = state.flowNodes.find((node) => node.id === toId);
    if (!from || !to) return '';
    const x1 = from.x + flowNodeWidth, y1 = from.y + flowNodeHeight / 2;
    const x2 = to.x, y2 = to.y + flowNodeHeight / 2;
    const dx = x2 - x1;
    const tangent = Math.max(48, Math.min(150, Math.abs(dx) * .52));
    const c1 = x1 + (dx >= 0 ? tangent : 38);
    const c2 = x2 - (dx >= 0 ? tangent : 38);
    const path = `M ${x1} ${y1} C ${c1} ${y1}, ${c2} ${y2}, ${x2} ${y2}`;
    const midX = (x1 + x2) / 2, midY = (y1 + y2) / 2 - 10;
    const isBranch = from.kind === 'condition' || from.kind === 'parallel' || from.kind === 'router';
    const edgeKey = `${fromId}::${toId}`;
    const customLabel = flowEdgeLabels.get(edgeKey);
    const labelText = customLabel || (from.kind === 'condition' ? '¿Sí o No?' : from.kind === 'router' ? '¿Opción?' : isBranch ? (index % 2 === 0 ? 'RAMA A' : 'RAMA B') : '');
    const branchLabel = labelText ? `<g class="wire-label"><rect x="${midX-35}" y="${midY-10}" width="70" height="17" rx="8"/><text x="${midX}" y="${midY+2}">${safeText(labelText)}</text></g>` : '';
    const accent = from.kind === 'prompt' ? '#b9a1ff' : from.kind === 'memory' ? '#65d8e9' : from.kind === 'review' ? '#c49cff' : from.kind === 'parallel' ? '#5ce0cb' : '#83baff';
    return `<g class="flow-edge-group" data-edge="${index}" data-edge-key="${safeText(edgeKey)}" tabindex="0" role="button" aria-label="Conexión ${safeText(from.title)} a ${safeText(to.title)}. Doble clic para etiquetar."><path class="flow-edge-hit" d="${path}"/><path class="flow-edge-glow" d="${path}"/><path class="flow-edge" d="${path}" style="--wire-accent:${accent}"/><path class="flow-edge-core" d="${path}"/><circle class="flow-edge-pulse" r="3.5"><animateMotion dur="${2.8 + (index % 4) * .35}s" repeatCount="indefinite" path="${path}"/></circle>${branchLabel}</g>`;
  }).join('');
  edgeLayer.innerHTML = edges;
};
const renderFlowMinimap = () => {
  const edgeLayer = $('#flowMiniMapEdges'), nodeLayer = $('#flowMiniMapNodes');
  if (!edgeLayer || !nodeLayer) return;
  const maxX = Math.max(600, ...state.flowNodes.map((node) => node.x + flowNodeWidth + 30));
  const maxY = Math.max(440, ...state.flowNodes.map((node) => node.y + flowNodeHeight + 30));
  const sx = 142 / maxX, sy = 92 / maxY;
  edgeLayer.innerHTML = state.flowEdges.map(([a,b]) => {
    const from = state.flowNodes.find((node) => node.id === a), to = state.flowNodes.find((node) => node.id === b);
    if (!from || !to) return '';
    return `<path d="M ${(from.x + flowNodeWidth) * sx} ${(from.y + 48) * sy} L ${to.x * sx} ${(to.y + 48) * sy}"/>`;
  }).join('');
  nodeLayer.innerHTML = state.flowNodes.map((node) => `<circle data-mini-node="${safeText(node.id)}" cx="${(finiteNumber(node.x) + flowNodeWidth/2)*sx}" cy="${(finiteNumber(node.y) + 48)*sy}" r="${node.id === state.selectedFlowNode ? 3.6 : 2.5}" class="${safeText(node.kind)}"/>`).join('');
  const map = $('#flowMinimap');
  if (map) map.dataset.scale = `${sx},${sy}`;
};
const setFlowConnectMode = (enabled = !state.connectMode) => {
  state.connectMode = enabled;
  state.connectStart = null;
  $('#flowCanvas')?.classList.toggle('connecting', enabled);
  $('#flowCanvasHint').textContent = enabled ? 'Selecciona un puerto de salida y después uno de entrada' : 'Arrastra bloques · Conecta puertos · Selecciona para editar';
  toast(enabled ? 'Modo conexión: salida → entrada.' : 'Modo conexión desactivado.', 'warn');
};
const connectFlowNodes = (fromId, toId) => {
  if (!fromId || !toId || fromId === toId) return toast('No puedes conectar un bloque consigo mismo.', 'warn');
  if (state.flowEdges.some(([from,to]) => from === fromId && to === toId)) return toast('La conexión ya existe.', 'warn');
  recordFlow();
  state.flowEdges.push([fromId,toId]);
  if (state.flowNodes.find((node) => node.id === fromId)?.kind === 'condition') {
    const used = state.flowEdges.filter(([from]) => from === fromId).map(([from, to]) => flowEdgeLabels.get(`${from}::${to}`));
    flowEdgeLabels.set(`${fromId}::${toId}`, used.includes('Sí') ? 'No' : 'Sí');
  }
  state.connectMode = false;
  state.connectStart = null;
  $('#flowCanvas')?.classList.remove('connecting');
  $('#flowCanvasHint').textContent = 'Conexión creada · Puedes validar la máquina';
  renderFlowEdges();
  renderFlowMinimap();
  toast('Conexión creada.');
};
const selectFlowNode = (id) => {
  const node = state.flowNodes.find((item) => item.id === id);
  if (!node) return;
  state.selectedFlowNode = id;
  // The inspector is a contextual drawer: keep the canvas clean until a node is selected.
  const flowLayout = $('#flowLayout');
  const inspectorToggle = $('#flowInspectorToggle');
  if (flowLayout?.classList.contains('inspector-collapsed')) {
    flowLayout.classList.remove('inspector-collapsed');
    inspectorToggle?.classList.add('active');
    if (inspectorToggle) inspectorToggle.textContent = '☷ Inspector';
  }
  $$('.flow-node').forEach((element) => element.classList.toggle('selected', element.dataset.node === id));
  $('#nodeTypeBadge').textContent = (flowKindMeta[node.kind]?.label || node.kind).toUpperCase();
  const neighborsIn = state.flowEdges.filter(([,to]) => to === id).length;
  const neighborsOut = state.flowEdges.filter(([from]) => from === id).length;
  $('#nodeProperties').innerHTML = `
    <div class="node-inspector-summary"><span class="node-kind-icon">${flowKindMeta[node.kind]?.icon || '✧'}</span><div><b>${safeText(node.title)}</b><small>${safeText(flowKindMeta[node.kind]?.label || node.kind)} · ${safeText(node.id)}</small></div></div>
    <div class="field"><label for="nodeTitle">Nombre del bloque</label><input id="nodeTitle" value="${safeText(node.title)}" maxlength="64"></div>
    <div class="field"><label for="nodeSubtitle">Descripción breve</label><textarea id="nodeSubtitle" rows="2" maxlength="180">${safeText(node.subtitle)}</textarea></div>
    <div class="field"><label for="nodeAgent">Quién lo hace</label><select id="nodeAgent">${flowExecutors().map((name) => `<option ${(node.agent === name || (name === 'AGRO' && !flowExecutors().includes(node.agent))) ? 'selected' : ''}>${safeText(name)}</option>`).join('')}</select><small class="muted">«API · …» es AGRO con ese modelo por API solo en este paso. Una cuadrilla tiene que estar autorizada en Agentes; en «Preguntar siempre» pide tu visto bueno antes de empezar.</small></div>
    <div class="field"><label for="nodeAutonomy">Nivel de autonomía</label><select id="nodeAutonomy"><option value="auto" ${node.autonomy === 'auto' ? 'selected' : ''}>Automático · reversible</option><option value="review" ${node.autonomy === 'review' ? 'selected' : ''}>Preparar y revisar</option><option value="human" ${node.autonomy === 'human' ? 'selected' : ''}>Decisión humana obligatoria</option></select></div>
    <div class="field-grid-two"><div class="field"><label for="nodeTimeout">${node.kind === 'wait' ? 'Esperar (segundos)' : 'Tiempo máximo de una cuadrilla (s)'}</label><input type="number" id="nodeTimeout" min="1" max="86400" value="${Number(node.timeout || 300)}"></div><div class="field"><label for="nodeRetries">Reintentos si falla</label><input type="number" id="nodeRetries" min="0" max="10" value="${Number(node.retries || 0)}"></div></div>
    ${['agent','prompt','code','tool','skill','condition'].includes(node.kind) ? `<label class="permission-remember"><input type="checkbox" id="nodeFresh" ${node.fresh ? 'checked' : ''}> Contexto limpio: empieza sin ver lo hablado en la máquina (para revisar con ojos nuevos)</label>` : ''}
    ${node.kind === 'subflow' ? `<div class="field"><label for="nodeTarget">Máquina que ejecuta</label><select id="nodeTarget"><option value="">Elige una máquina guardada…</option>${(state.savedProfiles || []).filter((flow) => flow.id !== currentFlowId).map((flow) => `<option value="${safeText(flow.id)}" ${node.target === flow.id ? 'selected' : ''}>${safeText(flow.name)}</option>`).join('')}</select><small class="muted">Recibe la petición y el resultado del paso anterior. Esta máquina sigue cuando la otra termina.</small></div>` : ''}
    <div class="field"><label for="nodeInstructions">Instrucciones del bloque</label><textarea id="nodeInstructions" rows="4" placeholder="Define objetivo, entradas, límites y resultado esperado…">${safeText(node.instructions || '')}</textarea></div>
    ${node.kind === 'prompt' ? `<section class="prompt-node-config"><div class="prompt-config-head"><b>✎ Diseño del prompt</b><span class="badge purple-badge">Prompt template</span></div><div class="field"><label for="nodeSystemPrompt">Prompt de sistema</label><textarea id="nodeSystemPrompt" rows="5" placeholder="Define el rol, límites, tono y estrategia del agente…">${safeText(node.config?.systemPrompt || '')}</textarea></div><div class="field"><label for="nodeUserTemplate">Plantilla de entrada</label><textarea id="nodeUserTemplate" rows="5" placeholder="Usa variables como {{task}}, {{memory}}, {{previous_output}}…">${safeText(node.config?.userTemplate || '')}</textarea><small class="muted">Variables: {{task}} (la petición), {{memory}} (páginas del cerebro), {{previous_output}} (resultado del paso anterior), {{constraints}} (instrucciones del bloque), {{output_contract}} (formato de salida).</small></div><div class="field"><label for="nodeResponseFormat">Formato de salida</label><select id="nodeResponseFormat"><option ${node.config?.responseFormat === 'Texto libre' ? 'selected' : ''}>Texto libre</option><option ${node.config?.responseFormat === 'JSON estructurado' || !node.config?.responseFormat ? 'selected' : ''}>JSON estructurado</option><option ${node.config?.responseFormat === 'Patch / Diff' ? 'selected' : ''}>Patch / Diff</option><option ${node.config?.responseFormat === 'Markdown' ? 'selected' : ''}>Markdown</option></select></div><div class="prompt-context-options"><b>Fuentes de contexto</b><label><input type="checkbox" id="promptUseMemory" ${node.config?.contextSources?.includes('memory') !== false ? 'checked' : ''}> Memoria</label></div><button class="btn small full" type="button" id="promptPreviewButton">Vista previa del prompt ensamblado ↗</button></section>` : ''}
    <div class="node-connection-stats"><span>Entradas <b>${neighborsIn}</b></span><span>Salidas <b>${neighborsOut}</b></span><span>Posición <b>${Math.round(node.x)}, ${Math.round(node.y)}</b></span></div>
    <div class="panel-actions"><button class="btn danger small" id="deleteFlowNode" ${['n1','n12'].includes(node.id) ? 'disabled' : ''}>Eliminar</button><button class="primary-btn small" id="applyNodeProps">Aplicar cambios</button></div>`;
  $('#applyNodeProps')?.addEventListener('click', () => {
    recordFlow();
    node.title = $('#nodeTitle').value.trim() || node.title;
    node.subtitle = $('#nodeSubtitle').value.trim();
    node.agent = $('#nodeAgent').value;
    node.autonomy = $('#nodeAutonomy').value;
    node.timeout = Math.max(1, Math.min(86400, Number($('#nodeTimeout').value) || 300));
    node.retries = Math.max(0, Math.min(10, Number($('#nodeRetries').value) || 0));
    node.instructions = $('#nodeInstructions').value.trim();
    if ($('#nodeFresh')) node.fresh = $('#nodeFresh').checked;
    if ($('#nodeTarget')) node.target = $('#nodeTarget').value;
    if (node.kind === 'prompt') {
      node.config = { ...node.config,
        systemPrompt: $('#nodeSystemPrompt')?.value || '',
        userTemplate: $('#nodeUserTemplate')?.value || '',
        responseFormat: $('#nodeResponseFormat')?.value || 'JSON estructurado',
        contextSources: $('#promptUseMemory')?.checked ? ['memory'] : [],
      };
    }
    renderFlowNodes();
    selectFlowNode(node.id);
    toast('Propiedades del bloque actualizadas.');
  });
  $('#promptPreviewButton')?.addEventListener('click', () => {
    const system = $('#nodeSystemPrompt')?.value || '';
    const template = $('#nodeUserTemplate')?.value || '';
    showModal({ title: 'Vista previa del prompt', body: `<div class="prompt-preview-block"><small>SYSTEM</small><pre>${safeText(system)}</pre></div><div class="prompt-preview-block"><small>USER TEMPLATE</small><pre>${safeText(template)}</pre></div><p class="modal-body-copy">Las variables se resolverán en tiempo de ejecución con el contexto autorizado del espacio activo.</p>`, confirm: 'Cerrar', hideCancel: true, onConfirm: closeModal });
  });
  $('#deleteFlowNode')?.addEventListener('click', () => {
    if (['n1','n12'].includes(node.id)) return;
    recordFlow();
    state.flowNodes = state.flowNodes.filter((item) => item.id !== node.id);
    state.flowEdges = state.flowEdges.filter(([from,to]) => from !== node.id && to !== node.id);
    state.selectedFlowNode = state.flowNodes[0]?.id;
    renderFlowNodes();
    selectFlowNode(state.selectedFlowNode);
    toast('Bloque eliminado y conexiones asociadas retiradas.', 'warn');
  });
  renderFlowMinimap();
};

const addFlowNode = (kind, point = null) => {
  const meta = flowKindMeta[kind] || flowKindMeta.agent;
  recordFlow();
  const id = `node-${Date.now().toString(36)}-${Math.random().toString(36).slice(2,5)}`;
  const canvas = $('#flowCanvas');
  const x = point?.x ?? Math.max(40, ((canvas?.scrollLeft || 0) + (canvas?.clientWidth || 700) * .42) / flowZoom);
  const y = point?.y ?? Math.max(70, ((canvas?.scrollTop || 0) + (canvas?.clientHeight || 500) * .38) / flowZoom);
  const node = makeFlowNode(id, kind, x, y, meta.title, meta.subtitle, meta.agent);
  if (kind === 'prompt') node.config = { systemPrompt: '', userTemplate: 'Objetivo: {{task}}\nContexto: {{memory}}\nRestricciones: {{constraints}}\nEntrega esperada: {{output_contract}}', responseFormat: 'JSON estructurado', contextSources: ['memory','repository','skills'] };
  state.flowNodes.push(node);
  state.selectedFlowNode = id;
  renderFlowNodes();
  selectFlowNode(id);
  toast(`Bloque «${meta.label}» añadido al lienzo.`);
};

// Canvas navigation: middle-drag or Space+left-drag pans the viewport;
// Shift+wheel scrolls horizontally. Nodes keep their own drag gesture.
let flowSpaceHeld = false;
document.addEventListener('keydown', (event) => {
  if (event.code === 'Space' && !event.target.closest('input,textarea,select,[contenteditable="true"]')) flowSpaceHeld = true;
});
document.addEventListener('keyup', (event) => { if (event.code === 'Space') flowSpaceHeld = false; });
window.addEventListener('blur', () => { flowSpaceHeld = false; });
$$('#flowCanvas').forEach((canvas) => {
  canvas.addEventListener('contextmenu', (event) => event.preventDefault());
  canvas.addEventListener('wheel', (event) => {
    const canScrollX = canvas.scrollWidth > canvas.clientWidth + 2;
    if (canScrollX && (event.shiftKey || Math.abs(event.deltaX) > Math.abs(event.deltaY) || canvas.scrollHeight <= canvas.clientHeight + 2)) {
      event.preventDefault();
      canvas.scrollLeft += event.shiftKey ? (event.deltaY || event.deltaX) : (event.deltaX || event.deltaY);
    }
  }, { passive:false });
  let viewportDrag = null;
  canvas.addEventListener('pointerdown', (event) => {
    const onNode = event.target.closest('.flow-node');
    const panGesture = event.button === 1 || (event.button === 0 && (flowSpaceHeld || event.shiftKey));
    if (!panGesture || onNode || event.target.closest('[data-node-port]')) return;
    event.preventDefault();
    viewportDrag = { pointerId:event.pointerId, x:event.clientX, y:event.clientY, left:canvas.scrollLeft, top:canvas.scrollTop };
    canvas.setPointerCapture?.(event.pointerId);
    canvas.classList.add('viewport-panning');
  });
  canvas.addEventListener('pointermove', (event) => {
    if (!viewportDrag || viewportDrag.pointerId !== event.pointerId) return;
    canvas.scrollLeft = viewportDrag.left - (event.clientX - viewportDrag.x);
    canvas.scrollTop = viewportDrag.top - (event.clientY - viewportDrag.y);
  });
  const stopViewportDrag = (event) => {
    if (!viewportDrag || (event?.pointerId !== undefined && viewportDrag.pointerId !== event.pointerId)) return;
    viewportDrag = null; canvas.classList.remove('viewport-panning');
  };
  canvas.addEventListener('pointerup', stopViewportDrag);
  canvas.addEventListener('pointercancel', stopViewportDrag);
  canvas.addEventListener('lostpointercapture', stopViewportDrag);
});

$$('#flowCanvas').forEach((canvas) => {
  let suppressPortClick = false;
  canvas.addEventListener('click', (event) => {
    if (suppressPortClick && event.target.closest('[data-node-port]')) {
      suppressPortClick = false; event.preventDefault(); event.stopPropagation(); return;
    }
    const port = event.target.closest('[data-node-port]');
    const nodeEl = event.target.closest('.flow-node');
    if (port && nodeEl) {
      event.stopPropagation();
      const nodeId = nodeEl.dataset.node;
      if (port.dataset.nodePort === 'out') {
        state.connectStart = nodeId;
        state.connectMode = true;
        canvas.classList.add('connecting');
        $('#flowCanvasHint').textContent = 'Ahora pulsa un puerto de entrada';
        toast(`Salida de «${state.flowNodes.find((n) => n.id === nodeId)?.title || 'bloque'}» seleccionada.`);
      } else if (state.connectStart) {
        connectFlowNodes(state.connectStart, nodeId);
      } else {
        state.connectMode = true;
        toast('Selecciona primero un puerto de salida.', 'warn');
      }
      return;
    }
    if (!nodeEl) return;
    const id = nodeEl.dataset.node;
    if (state.connectMode && state.connectStart && state.connectStart !== id) connectFlowNodes(state.connectStart, id);
    else if (state.connectMode && !state.connectStart) { state.connectStart = id; toast('Bloque origen seleccionado. Pulsa el destino.'); }
    else selectFlowNode(id);
  });
  canvas.addEventListener('pointerdown', (event) => {
    const port = event.target.closest('[data-node-port]');
    if (port?.dataset.nodePort === 'out') {
      const nodeEl = port.closest('.flow-node');
      const source = state.flowNodes.find((item) => item.id === nodeEl?.dataset.node);
      if (!source) return;
      event.preventDefault(); event.stopPropagation();
      const origin = { x: source.x + flowNodeWidth + 7, y: source.y + flowNodeHeight / 2 };
      const preview = document.createElementNS('http://www.w3.org/2000/svg', 'path');
      preview.setAttribute('class', 'flow-wire-preview'); preview.setAttribute('id', 'flowWirePreview');
      $('#flowEdges')?.append(preview);
      canvas.setPointerCapture?.(event.pointerId);
      $('#flowCanvasHint').textContent = 'Suelta sobre un puerto IN para completar la conexión';
      const drawPreview = (moveEvent) => {
        const rect = canvas.getBoundingClientRect();
        const x = (moveEvent.clientX - rect.left + canvas.scrollLeft) / flowZoom;
        const y = (moveEvent.clientY - rect.top + canvas.scrollTop) / flowZoom;
        const dx = x - origin.x, curve = Math.max(50, Math.min(145, Math.abs(dx) * .55));
        preview.setAttribute('d', `M ${origin.x} ${origin.y} C ${origin.x + curve} ${origin.y}, ${x - curve} ${y}, ${x} ${y}`);
      };
      const moveWire = (moveEvent) => drawPreview(moveEvent);
      const finishWire = (upEvent) => {
        window.removeEventListener('pointermove', moveWire);
        window.removeEventListener('pointerup', finishWire);
        preview.remove();
        const targetPort = document.elementFromPoint(upEvent.clientX, upEvent.clientY)?.closest('[data-node-port="in"]');
        const targetNode = targetPort?.closest('.flow-node');
        if (targetNode && targetNode.dataset.node !== source.id) {
          connectFlowNodes(source.id, targetNode.dataset.node);
          suppressPortClick = true;
          window.setTimeout(() => { suppressPortClick = false; }, 220);
        } else {
          $('#flowCanvasHint').textContent = 'Arrastra un puerto OUT hasta otro puerto IN para conectar';
        }
      };
      window.addEventListener('pointermove', moveWire);
      window.addEventListener('pointerup', finishWire, { once: true });
      return;
    }
    const nodeEl = event.target.closest('.flow-node');
    if (!nodeEl || event.target.closest('[data-node-port]') || state.connectMode) return;
    const node = state.flowNodes.find((item) => item.id === nodeEl.dataset.node);
    if (!node) return;
    const startX = event.clientX, startY = event.clientY, originX = node.x, originY = node.y;
    let moved = false;
    nodeEl.setPointerCapture?.(event.pointerId);
    const move = (moveEvent) => {
      const dx = (moveEvent.clientX - startX) / flowZoom;
      const dy = (moveEvent.clientY - startY) / flowZoom;
      if (Math.abs(dx) + Math.abs(dy) > 3) moved = true;
      if (!moved) return;
      node.x = Math.max(8, originX + dx);
      node.y = Math.max(8, originY + dy);
      nodeEl.style.left = `${node.x}px`;
      nodeEl.style.top = `${node.y}px`;
      renderFlowEdges();
      renderFlowMinimap();
    };
    const up = () => {
      window.removeEventListener('pointermove', move);
      window.removeEventListener('pointerup', up);
      if (moved) {
        state.flowHistory.push({ nodes: state.flowNodes.map((item) => ({ ...item, ...(item.id === node.id ? { x: originX, y: originY } : {}) })), edges: state.flowEdges.map((edge) => [...edge]) });
        state.flowFuture = [];
        selectFlowNode(node.id);
      }
    };
    window.addEventListener('pointermove', move);
    window.addEventListener('pointerup', up, { once: true });
  });
  canvas.addEventListener('dragover', (event) => event.preventDefault());
  canvas.addEventListener('drop', (event) => {
    event.preventDefault();
    const kind = event.dataTransfer?.getData('application/x-agro-node');
    if (!kind) return;
    const stageRect = $('#flowStage').getBoundingClientRect();
    addFlowNode(kind, { x: Math.max(8, (event.clientX - stageRect.left) / flowZoom), y: Math.max(8, (event.clientY - stageRect.top) / flowZoom) });
  });
});

$$('[data-add-node]').forEach((button) => {
  button.setAttribute('draggable', 'true');
  button.addEventListener('click', () => addFlowNode(button.dataset.addNode));
  button.addEventListener('dragstart', (event) => event.dataTransfer?.setData('application/x-agro-node', button.dataset.addNode));
});
$('#flowPaletteSearch')?.addEventListener('input', (event) => {
  const query = event.target.value.toLowerCase().trim();
  $$('[data-add-node]').forEach((button) => button.classList.toggle('hidden', !`${button.textContent} ${button.dataset.addNode}`.toLowerCase().includes(query)));
});
$('#flowMinimap')?.addEventListener('click', (event) => {
  if (event.target.closest('[data-mini-node]')) {
    const node = state.flowNodes.find((item) => item.id === event.target.closest('[data-mini-node]').dataset.miniNode);
    if (node) selectFlowNode(node.id);
  }
  const canvas = $('#flowCanvas');
  if (!canvas) return;
  const rect = $('#flowMiniMapSvg').getBoundingClientRect();
  const sx = Number($('#flowMinimap').dataset.scale?.split(',')[0] || 0.1);
  const sy = Number($('#flowMinimap').dataset.scale?.split(',')[1] || 0.1);
  const targetX = (event.clientX - rect.left) / sx * flowZoom;
  const targetY = (event.clientY - rect.top) / sy * flowZoom;
  canvas.scrollTo({ left: Math.max(0, targetX - canvas.clientWidth / 2), top: Math.max(0, targetY - canvas.clientHeight / 2), behavior: 'smooth' });
});


const buildFlowTopology = () => {
  const incoming = new Map(state.flowNodes.map((node) => [node.id, 0]));
  const outgoing = new Map(state.flowNodes.map((node) => [node.id, []]));
  state.flowEdges.forEach(([from,to]) => {
    if (!incoming.has(from) || !incoming.has(to)) return;
    incoming.set(to, incoming.get(to) + 1);
    outgoing.get(from).push(to);
  });
  const remainingIncoming = new Map(incoming);
  const queue = [...state.flowNodes.filter((node) => remainingIncoming.get(node.id) === 0).map((node) => node.id)];
  const layers = new Map(queue.map((id) => [id, 0]));
  let visited = 0;
  while (queue.length) {
    const id = queue.shift();
    visited += 1;
    outgoing.get(id).forEach((next) => {
      layers.set(next, Math.max(layers.get(next) || 0, (layers.get(id) || 0) + 1));
      remainingIncoming.set(next, remainingIncoming.get(next) - 1);
      if (remainingIncoming.get(next) === 0) queue.push(next);
    });
  }
  return { incoming, outgoing, layers, hasCycle: visited !== state.flowNodes.length };
};
const autoLayoutFlow = () => {
  if (!state.flowNodes.length) return;
  recordFlow();
  const { layers } = buildFlowTopology();
  const groups = new Map();
  state.flowNodes.forEach((node) => {
    const layer = layers.has(node.id) ? layers.get(node.id) : Math.max(0, ...layers.values()) + 1;
    if (!groups.has(layer)) groups.set(layer, []);
    groups.get(layer).push(node);
  });
  groups.forEach((nodes, layer) => {
    nodes.forEach((node, index) => {
      node.x = 48 + layer * 228;
      node.y = 82 + index * 152;
    });
  });
  const stage = $('#flowStage');
  if (stage) {
    stage.style.width = `${Math.max(1800, 160 + Math.max(...[...groups.keys(), 0]) * (flowNodeWidth + 112) + flowNodeWidth + 180)}px`;
    stage.style.height = `${Math.max(820, 160 + Math.max(...[...groups.values()].map((nodes) => nodes.length), 1) * (flowNodeHeight + 82))}px`;
  }
  renderFlowNodes();
  selectFlowNode(state.selectedFlowNode);
  toast('Máquina reorganizada por dependencias.');
};

const validateWorkflow = () => {
  const topology = buildFlowTopology();
  const starts = state.flowNodes.filter((node) => node.kind === 'start');
  const ends = state.flowNodes.filter((node) => node.kind === 'end');
  const issues = [];
  const warnings = [];
  if (starts.length !== 1) issues.push(`Debe existir exactamente un bloque de inicio (actual: ${starts.length}).`);
  if (!ends.length) issues.push('Falta al menos un bloque final.');
  if (topology.hasCycle) issues.push('Se ha detectado un ciclo. Añade un límite de iteraciones o corrige la conexión.');
  const notRunnable = [...new Set(state.flowNodes.map((node) => node.kind).filter((kind) => state.runnableKinds && !state.runnableKinds.includes(kind)))];
  if (notRunnable.length) issues.push(`Estos bloques aún no se pueden ejecutar: ${notRunnable.map((kind) => flowKindMeta[kind]?.label || kind).join(', ')}. Quítalos o cámbialos por otro.`);
  state.flowNodes.filter((node) => ['condition', 'router'].includes(node.kind)).forEach((node) => {
    const exits = (topology.outgoing.get(node.id) || []);
    if (exits.some((target) => !flowEdgeLabels.get(`${node.id}::${target}`))) issues.push(`Pon nombre a cada salida de «${node.title || node.kind}» (doble clic en la conexión).`);
  });
  const reachable = new Set();
  const visit = (id) => { if (reachable.has(id)) return; reachable.add(id); (topology.outgoing.get(id) || []).forEach(visit); };
  if (starts[0]) visit(starts[0].id);
  const unreachable = state.flowNodes.filter((node) => !reachable.has(node.id));
  if (unreachable.length) issues.push(`${unreachable.length} bloque(s) no son alcanzables desde el inicio: ${unreachable.map((node) => node.title).join(', ')}.`);
  const noExit = state.flowNodes.filter((node) => node.kind !== 'end' && !(topology.outgoing.get(node.id) || []).length);
  if (noExit.length) warnings.push(`${noExit.length} bloque(s) no tienen salida: ${noExit.map((node) => node.title).join(', ')}.`);
  state.flowNodes.filter((node) => node.kind === 'condition' || node.kind === 'parallel').forEach((node) => {
    const count = (topology.outgoing.get(node.id) || []).length;
    if (count < 2) issues.push(`«${node.title}» necesita al menos dos salidas.`);
  });
  state.flowNodes.filter((node) => node.kind === 'merge').forEach((node) => {
    const count = topology.incoming.get(node.id) || 0;
    if (count < 2) warnings.push(`«${node.title}» solo recibe ${count} rama(s).`);
  });
  return { issues, warnings, reachable: reachable.size };
};
const openFlowValidation = () => {
  const { issues, warnings, reachable } = validateWorkflow();
  const all = [...issues.map((item) => `<li class="validation-error">${safeText(item)}</li>`), ...warnings.map((item) => `<li class="validation-warning">${safeText(item)}</li>`)];
  showModal({
    title: issues.length ? 'La máquina necesita ajustes' : warnings.length ? 'Máquina válida con avisos' : 'Validación superada',
    body: `<div class="validation-summary ${issues.length ? 'has-errors' : 'is-valid'}"><strong>${issues.length ? `${issues.length} errores` : 'Estructura correcta'}</strong><span>${reachable}/${state.flowNodes.length} nodos alcanzables</span></div>${all.length ? `<ul class="validation-list">${all.join('')}</ul>` : '<p class="modal-body-copy">El grafo tiene un único inicio, al menos un final, no contiene ciclos y todos los bloques son alcanzables.</p>'}<p class="modal-body-copy">La validación estructural no sustituye las pruebas reales de las herramientas o agentes conectados.</p>`,
    confirm: 'Volver al editor', hideCancel: true, onConfirm: closeModal
  });
};
const saveFlowVersion = async () => {
  try {
    const labels = Object.fromEntries([...flowEdgeLabels].filter(([key]) => state.flowEdges.some(([a, b]) => `${a}::${b}` === key)));
    const saved = await callApi('/api/flows/save', { name: state.flowName, nodes: snapshotFlow().nodes, edges: snapshotFlow().edges, labels });
    state.flowVersionCounter = saved.version;
    currentFlowId = saved.id;
    state.flowVersions.unshift({ id: saved.version, name: state.flowName, createdAt: new Date().toLocaleString('es-ES'), snapshot: snapshotFlow() });
    state.flowVersions = state.flowVersions.slice(0, 20);
    await loadFlowList();
    toast(`Máquina guardada en ${saved.path} (versión ${saved.version}).`);
  } catch (error) { toast(error.message, 'warn'); }
};
const loadFlowList = async () => {
  try {
    const { flows, runnable } = await callApi('/api/flows');
    state.savedProfiles = flows;
    state.runnableKinds = runnable || state.runnableKinds;
  } catch (error) { state.savedProfiles = []; }
  renderProfiles();
  const rail = $('#machineRail');
  if (rail && state.savedProfiles.length) {
    rail.innerHTML = state.savedProfiles.map((flow) => `<button class="rail-card machine-card card-blue" data-go="flows" data-profile="${safeText(flow.id)}"><span class="rail-card-kicker">${finiteNumber(flow.steps)} PASOS · V${finiteNumber(flow.version)}</span><strong>${safeText(flow.name)}</strong><small>flujos/${safeText(flow.id)}.json</small><span class="rail-card-bottom"><i class="status-dot"></i> Abrir <b>↗</b></span></button>`).join('');
  }
};
let currentFlowId = '';
let flowRunId = '';
let flowRunTimer = 0;
const stepStateClass = { en_marcha: 'is-running', esperando: 'is-running', hecho: 'is-complete', fallido: 'is-failed', omitido: 'is-skipped' };
const runStatusText = { en_marcha: 'En marcha', esperando: 'En pausa', terminada: 'Terminada', fallida: 'Fallida', detenida: 'Detenida', interrumpida: 'Interrumpida al cerrar AGRO' };
const renderFlowRun = (run) => {
  $$('.flow-node').forEach((node) => node.classList.remove('is-running', 'is-complete', 'is-failed', 'is-skipped'));
  run.steps.forEach((step) => { const cls = stepStateClass[step.state]; if (cls) $(`.flow-node[data-node="${CSS.escape(step.id)}"]`)?.classList.add(cls); });
  $('#flowRunStatus').innerHTML = `<i class="status-dot ${run.status === 'fallida' ? 'danger' : run.status === 'esperando' ? 'warn' : ''}"></i><b>${safeText(runStatusText[run.status] || run.status)}</b>`;
  $('#flowRunLog').innerHTML = run.steps.map((step) => `<div class="runtime-log-item"><i></i><span><b>${safeText(step.title || step.kind)}</b> · ${safeText(step.state)}${step.branch ? ` · rama ${step.branch === 'si' ? 'Sí' : step.branch === 'no' ? 'No' : safeText(step.branch)}` : ''}${step.output ? `<br><small>${safeText(step.output.slice(0, 400))}</small>` : ''}</span></div>`).join('');
  const waiting = run.waiting;
  const resumable = run.status === 'interrumpida' || run.status === 'fallida';
  const reviewing = waiting?.type === 'revision';
  const reviewText = waiting?.when === 'antes' ? `${safeText(waiting.reason)} ¿Empieza?` : waiting?.when === 'despues' ? 'Revisa el resultado de este paso antes de seguir.' : 'Bloque de revisión: ¿sigue la máquina?';
  const waitingUntil = waiting?.type === 'espera' ? new Date(waiting.until).toLocaleString('es-ES', { hour: '2-digit', minute: '2-digit', day: 'numeric', month: 'short' }) : '';
  $('#flowRunDecision').innerHTML = waiting?.type === 'subflujo'
    ? `<p class="modal-body-copy">Esperando a la submáquina «${safeText(waiting.name)}». Ábrela para ver cómo va.</p>` : waiting?.type === 'espera'
    ? `<p class="modal-body-copy">En espera hasta ${safeText(waitingUntil)}.</p><div class="panel-actions"><button class="btn danger small" data-flow-decide="no">Parar la máquina</button><button class="primary-btn small" data-flow-decide="si">Seguir ya</button></div>` : resumable ? `<div class="panel-actions"><button class="primary-btn small" data-flow-resume>${run.status === 'fallida' ? 'Reintentar el paso' : 'Reanudar'}</button></div>` : !waiting ? '' : reviewing
    ? `<p class="modal-body-copy">${reviewText}</p><textarea id="flowRunNotes" rows="2" placeholder="Notas para AGRO (opcional): qué aplicar, qué no…"></textarea><div class="panel-actions"><button class="btn danger small" data-flow-decide="no">${waiting.when === 'antes' ? 'No, parar' : 'Rechazar'}</button><button class="primary-btn small" data-flow-decide="si">${waiting.when === 'antes' ? 'Empezar' : 'Aprobar y seguir'}</button></div>` : waiting.type === 'pregunta'
    ? `<p class="modal-body-copy"><b>AGRO pregunta:</b> ${safeText(waiting.question.text)}</p><div class="quick-replies flush">${waiting.question.options.map((option) => `<button type="button" class="btn small" data-flow-answer="${safeText(option)}">${safeText(option)}</button>`).join('')}</div><div class="field"><input id="flowRunAnswer" placeholder="Tu respuesta…"></div><div class="panel-actions"><button class="primary-btn small" data-flow-answer>Responder</button></div>`
    : `<p class="modal-body-copy">Permiso: <b>${safeText(waiting.pending.tool)}</b> ${safeText(waiting.pending.target || '')}</p><pre>${safeText(JSON.stringify(waiting.pending.arguments, null, 2))}</pre><div class="panel-actions"><button class="btn danger small" data-flow-decide="no">Denegar</button><button class="primary-btn small" data-flow-decide="si">Permitir</button></div>`;
};
const pollFlowRun = async () => {
  window.clearTimeout(flowRunTimer);
  if (!flowRunId) return;
  try {
    const run = await callApi(`/api/flows/run?id=${encodeURIComponent(flowRunId)}`);
    renderFlowRun(run);
    if (run.status === 'en_marcha') flowRunTimer = window.setTimeout(pollFlowRun, 1500);
    else if (['espera', 'subflujo'].includes(run.waiting?.type)) flowRunTimer = window.setTimeout(pollFlowRun, 10000);   // lo despierta el reloj
  } catch (error) { toast(error.message, 'warn'); }
};
const startFlowRun = async () => {
  if (!currentFlowId) return toast('Guarda la máquina antes de ejecutarla.', 'warn');
  $('[data-flow-inspector="run"]')?.click();
  const request = $('#flowRunRequest').value.trim();
  if (!request) { $('#flowRunRequest').focus(); return toast('Escribe la petición para la máquina.', 'warn'); }
  try {
    const run = await callApi('/api/flows/run', { id: currentFlowId, request, mode: permissionMode() });
    flowRunId = run.id; renderFlowRun(run); pollFlowRun();
  } catch (error) { toast(error.message, 'warn'); }
};
const stopFlowRun = async () => {
  if (!flowRunId) return toast('No hay ninguna ejecución en marcha.', 'warn');
  try { renderFlowRun(await callApi('/api/flows/run/stop', { run: flowRunId })); } catch (error) { toast(error.message, 'warn'); }
};
$('#flowRunDecision')?.addEventListener('click', async (event) => {
  const answerButton = event.target.closest('[data-flow-answer]');
  if (answerButton) {
    const text = answerButton.dataset.flowAnswer || $('#flowRunAnswer')?.value.trim();
    if (!text) return toast('Escribe la respuesta.', 'warn');
    try { renderFlowRun(await callApi('/api/flows/run/answer', { run: flowRunId, text })); pollFlowRun(); } catch (error) { toast(error.message, 'warn'); }
    return;
  }
  if (event.target.closest('[data-flow-resume]')) {
    try { renderFlowRun(await callApi('/api/flows/run/resume', { run: flowRunId })); pollFlowRun(); } catch (error) { toast(error.message, 'warn'); }
    return;
  }
  const button = trustedTarget(event, '[data-flow-decide]'); if (!button) return;
  const notes = $('#flowRunNotes')?.value.trim() || '';
  try { renderFlowRun(await callApi('/api/flows/run/decide', { run: flowRunId, approved: button.dataset.flowDecide === 'si', notes })); pollFlowRun(); }
  catch (error) { toast(error.message, 'warn'); }
});
const showLatestFlowRun = async (flowId) => {
  window.clearTimeout(flowRunTimer);
  flowRunId = '';
  $('#flowRunLog').innerHTML = ''; $('#flowRunDecision').innerHTML = '';
  $('#flowRunStatus').innerHTML = '<i class="status-dot"></i><b>Lista para ejecutar</b>';
  try {
    const { runs } = await callApi(`/api/flows/runs?flow=${encodeURIComponent(flowId)}`);
    if (!runs.length) return;
    flowRunId = runs[0].id; renderFlowRun(runs[0]);
    if (runs[0].status === 'en_marcha' || ['espera', 'subflujo'].includes(runs[0].waiting?.type)) pollFlowRun();
  } catch (error) { toast(error.message, 'warn'); }
};
const dayNames = ['lunes', 'martes', 'miércoles', 'jueves', 'viernes', 'sábado', 'domingo'];
const describeSchedule = (item) => item.kind === 'al_cambiar' ? `al cambiar ${item.folder || 'el proyecto'}` : item.kind === 'cada_horas' ? `cada ${item.hours} h`
  : `${item.kind === 'diaria' ? 'cada día' : item.days.map((day) => dayNames[day]).join(', ')} a las ${item.time}`;
const renderFlowSchedules = async () => {
  const box = $('#flowSchedules'); if (!box) return;
  if (!currentFlowId) { box.innerHTML = ''; return; }
  try {
    const { schedules } = await callApi(`/api/flows/schedules?flow=${encodeURIComponent(currentFlowId)}`);
    box.innerHTML = schedules.map((item) => `<div class="schedule-row"><span><b>${safeText(describeSchedule(item))}</b><small>${safeText(item.request.slice(0, 80))} · ${safeText(permissionLabels[item.mode] || item.mode)}${item.last_run ? ` · última: ${safeText(item.last_run.replace('T', ' ').slice(0, 16))}` : ''}</small></span><button class="text-btn" data-schedule-remove="${safeText(item.id)}">Quitar</button></div>`).join('');
  } catch (error) { box.innerHTML = `<p class="muted">${safeText(error.message)}</p>`; }
};
$('#scheduleKind')?.addEventListener('change', (event) => {
  const kind = event.target.value;
  $('#scheduleTimeField').classList.toggle('hidden', kind === 'cada_horas' || kind === 'al_cambiar');
  $('#scheduleFolderField').classList.toggle('hidden', kind !== 'al_cambiar');
  $('#scheduleHoursField').classList.toggle('hidden', kind !== 'cada_horas');
  $('#scheduleDays').classList.toggle('hidden', kind !== 'semanal');
});
const saveFlowSchedule = async () => {
  if (!currentFlowId) return toast('Guarda la máquina antes de programarla.', 'warn');
  const request = $('#flowRunRequest').value.trim();
  if (!request) { $('#flowRunRequest').focus(); return toast('Escribe la petición con la que arrancará.', 'warn'); }
  const days = $$('#scheduleDays input:checked').map((box) => Number(box.value));
  try {
    const saved = await callApi('/api/flows/schedules/save', { flow: currentFlowId, request, mode: permissionMode(), kind: $('#scheduleKind').value, folder: $('#scheduleFolder').value.trim(), time: $('#scheduleTime').value, hours: Number($('#scheduleHours').value), days });
    toast(`Programada: ${describeSchedule(saved)}.`); renderFlowSchedules();
  } catch (error) { toast(error.message, 'warn'); }
};
$('#flowSchedules')?.addEventListener('click', async (event) => {
  const button = event.target.closest('[data-schedule-remove]'); if (!button) return;
  try { await callApi('/api/flows/schedules/remove', { id: button.dataset.scheduleRemove }); toast('Programación quitada.'); renderFlowSchedules(); }
  catch (error) { toast(error.message, 'warn'); }
});
// Diseñar con AGRO: una conversación propia del lienzo, sobre la máquina guardada que está abierta.
const flowDesigner = { agentSession: null, flowId: '' };
const flowAIMessage = (who, text, extra = '') => {
  const list = $('#flowAIMessages'); if (!list) return;
  const item = document.createElement('div');
  item.className = 'flow-ai-message';
  item.innerHTML = `<b>${safeText(who)}</b><div class="rich-text">${who === 'Tú' ? safeText(text) : renderRichText(text)}</div>${extra}`;
  list.append(item); list.scrollTop = list.scrollHeight;
};
const showDesignerTurn = (turn) => {
  flowDesigner.agentSession = turn.session;
  showAvatarReaction(turn);
  turn.steps.forEach((step) => flowAIMessage('Función', `${step.tool}${step.target ? ` · ${step.target}` : ''}: ${step.summary}`));
  if (turn.reply) flowAIMessage('AGRO', turn.reply);
  if (turn.question) flowAIMessage('AGRO', turn.question.text, '<small class="muted">Contesta abajo.</small>');
  if (turn.steps.some((step) => step.tool === 'maquina_guardar' && step.status === 'hecho')) openSavedFlow(currentFlowId);
  if (turn.pending) {
    const decide = async (approved) => {
      closeModal();
      try { showDesignerTurn(await agentRequest('/api/agent/approval', { session: flowDesigner.agentSession, approved })); } catch (error) { toast(error.message, 'warn'); }
    };
    showModal({ title: `Permiso: ${turn.pending.tool}`, body: `<p class="modal-body-copy">${safeText(riskLabels[turn.pending.risk] || turn.pending.risk)}${turn.pending.target ? ` · <b>${safeText(turn.pending.target)}</b>` : ''}</p><pre>${safeText(JSON.stringify(turn.pending.arguments, null, 2))}</pre>`,
      confirm: 'Permitir', cancel: 'Denegar', onConfirm: () => decide(true), onCancel: () => decide(false) });
  }
};
const askFlowDesigner = async (request) => {
  if (!currentFlowId) return toast('Guarda la máquina antes de pedir cambios a AGRO.', 'warn');
  if (flowDesigner.flowId !== currentFlowId) { flowDesigner.agentSession = null; flowDesigner.flowId = currentFlowId; }
  flowAIMessage('Tú', request);
  const text = `${request}\n\n[Máquina abierta en el lienzo: ${currentFlowId}. Léela con maquina_leer antes de cambiarla; explica en pocas líneas qué cambias y guárdala con maquina_guardar conservando lo que funciona.]`;
  agroMood('hear', { text: request, who: 'usuario' });
  agroMood('thinking', { base: true });
  try { showDesignerTurn(await agentRequest('/api/agent/message', { session: flowDesigner.agentSession, text, mode: permissionMode() })); }
  catch (error) { toast(error.message, 'warn'); }
  finally { agroMood('idle', { base: true }); }
};
$('#flowAIForm')?.addEventListener('submit', (event) => {
  event.preventDefault();
  const request = $('#flowAIPrompt').value.trim();
  if (!request) return toast('Escribe qué quieres cambiar.', 'warn');
  $('#flowAIPrompt').value = '';
  askFlowDesigner(request);
});
$$('[data-flow-ai-prompt]').forEach((button) => button.addEventListener('click', () => askFlowDesigner(button.dataset.flowAiPrompt)));
const showFlowTemplates = async () => {
  try {
    const { templates } = await callApi('/api/flows/templates');
    showModal({ title: 'Nueva máquina desde plantilla', body: `<p class="modal-body-copy">Se copia al proyecto como máquina nueva; luego la adaptas a tu gusto.</p>${templates.map((item) => `<button type="button" class="list-row" data-flow-template="${safeText(item.id)}"><b>${safeText(item.name)}</b><small>${safeText(item.goal)} · ${finiteNumber(item.steps)} pasos</small></button>`).join('')}`, confirm: 'Cerrar', hideCancel: true, onConfirm: closeModal });
  } catch (error) { toast(error.message, 'warn'); }
};
document.addEventListener('click', async (event) => {
  const button = event.target.closest('[data-flow-template]'); if (!button) return;
  try {
    const created = await callApi('/api/flows/from-template', { template: button.dataset.flowTemplate });
    closeModal(); await loadFlowList(); await openSavedFlow(created.id);
  } catch (error) { toast(error.message, 'warn'); }
});
const openSavedFlow = async (id) => {
  try {
    const flow = await callApi(`/api/flows/read?id=${encodeURIComponent(id)}`);
    recordFlow();
    state.flowName = flow.name;
    currentFlowId = flow.id;
    state.flowNodes = flow.canvas.nodes.map(cleanFlowNode);
    state.flowEdges = flow.canvas.edges.map((edge) => [...edge]);
    flowEdgeLabels.clear();
    Object.entries(flow.canvas.labels || {}).forEach(([key, value]) => flowEdgeLabels.set(key, value));
    state.selectedFlowNode = state.flowNodes[0]?.id;
    state.flowVersions = [];
    $('#flowNameLabel').textContent = flow.name;
    renderFlowNodes(); renderFlowEdges(); renderProfiles();
    requestAnimationFrame(() => applyFlowZoom('fit'));
    toast(`Máquina «${flow.name}» abierta (versión ${flow.version}).`);
    showLatestFlowRun(flow.id);
    renderFlowSchedules();
  } catch (error) { toast(error.message, 'warn'); }
};
const showFlowVersions = () => {
  const versions = state.flowVersions.length ? state.flowVersions : [{ id: 0, name: state.flowName, createdAt: 'Sin guardar todavía', snapshot: snapshotFlow() }];
  const rows = versions.map((version) => `<div class="version-row"><div><b>${safeText(version.name)} · v${finiteNumber(version.id) || 'base'}</b><small>${safeText(version.createdAt)} · ${version.snapshot.nodes.length} bloques · ${version.snapshot.edges.length} conexiones</small></div><button class="btn small" data-flow-restore="${finiteNumber(version.id)}">Restaurar</button></div>`).join('');
  showModal({ title: 'Historial de versiones', body: `<div class="version-list">${rows}</div><p class="modal-body-copy">Son las versiones guardadas desde que abriste AGRO. Cada «Guardar máquina» deja una versión numerada en la carpeta flujos del proyecto.</p>`, confirm: 'Cerrar', hideCancel: true, onConfirm: closeModal });
};
document.addEventListener('click', (event) => {
  const restore = event.target.closest('[data-flow-restore]');
  if (!restore) return;
  const version = state.flowVersions.find((item) => item.id === Number(restore.dataset.flowRestore));
  if (!version) return toast('No se ha encontrado esa versión.', 'warn');
  recordFlow();
  restoreFlow(version.snapshot);
  closeModal();
  toast(`Versión v${version.id} restaurada.`);
});

// «Pizarra» lleva a la Pizarra visual; «Diagrama» es este lienzo.
const setFlowMode = () => {
  $$('[data-flow-mode]').forEach((button) => button.classList.toggle('active', button.dataset.flowMode === 'nodes'));
};
$$('[data-flow-mode]').forEach((button) => button.addEventListener('click', () => { if (button.dataset.flowMode === 'sketch') showPage('board'); else setFlowMode(); }));

$('#flowUndo')?.addEventListener('click', () => {
  if (!state.flowHistory.length) return toast('No hay acciones para deshacer.', 'warn');
  state.flowFuture.push(snapshotFlow());
  restoreFlow(state.flowHistory.pop());
  toast('Último cambio deshecho.');
});
$('#flowRedo')?.addEventListener('click', () => {
  if (!state.flowFuture.length) return toast('No hay acciones para rehacer.', 'warn');
  state.flowHistory.push(snapshotFlow());
  restoreFlow(state.flowFuture.pop());
  toast('Cambio restaurado.');
});
