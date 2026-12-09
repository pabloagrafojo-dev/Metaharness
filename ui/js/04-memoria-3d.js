/* AGRO · Memoria: campo neuronal en tres dimensiones.
 * Script clásico: comparte el ámbito global con los demás de ui/js, que se cargan en orden desde index.html. */
'use strict';

// ---------------------------------------------------------------------------
// 3.1. Three-dimensional neural memory field
// ---------------------------------------------------------------------------
// A lightweight canvas renderer keeps the prototype dependency-free while
// providing true 3D camera rotation, perspective, depth sorting and picking.
const memory3D = {
  canvas: $('#memoryGraph3D'), ctx: null, raf: 0, running: false, last: 0,
  yaw: 0, pitch: -.18, roll: 0, zoom: 1, panX: 0, panY: 0,
  drag: null, hover: null, projected: new Map(), width: 0, height: 0, angularVelocity: 0,
  reducedMotion: window.matchMedia('(prefers-reduced-motion: reduce)').matches,
  dust: Array.from({ length: 96 }, (_, index) => { const rnd=seededRandom(seededHash(`dust-${index}`)); return { x:rnd(), y:rnd(), z:rnd(), size:.35+rnd()*1.4, phase:rnd()*Math.PI*2, drift:.00008+rnd()*.0002 }; })
};
const memory3DSeed = (value) => {
  let hash = 2166136261;
  for (let i = 0; i < value.length; i += 1) hash = Math.imul(hash ^ value.charCodeAt(i), 16777619);
  return (hash >>> 0) / 4294967295;
};
function placeMemoryNode(node) {
  if (node.id === CORE_ID) { node.p3 = { x: 0, y: 0, z: 0 }; return; }
  const rnd = seededRandom(seededHash(node.id));
  const y = rnd() * 2 - 1;
  const angle = rnd() * Math.PI * 2;
  const radial = Math.sqrt(Math.max(0, 1 - y * y));
  const shell = 250 + rnd() * 430;
  node.p3 = { x: Math.cos(angle) * radial * shell, y: y * shell * .82, z: Math.sin(angle) * radial * shell };
  node.drift = { x: 7 + rnd()*11, y: 9 + rnd()*13, z: 7 + rnd()*12, phase: rnd()*Math.PI*2, speed: .00045 + rnd()*.00065 };
  node.size = 6 + Math.min(6, Math.log2(2 + (node.uses || 0)) * 2) + rnd() * 2;
}
const memory3DFilters = () => {
  const enabled = graphEnabledFilters();
  const statuses = graphEnabledStatuses();
  const query = ($('#memorySearch')?.value || '').trim().toLowerCase();
  return memoryNodes.filter((node) => (node.id === CORE_ID || enabled.has(node.type)) && statuses.has(node.status || 'validated')
    && (!query || `${node.label} ${node.desc} ${node.source}`.toLowerCase().includes(query)));
};
const memory3DResize = () => {
  const canvas = memory3D.canvas;
  if (!canvas) return;
  const rect = canvas.getBoundingClientRect();
  const dpr = Math.min(2, window.devicePixelRatio || 1);
  memory3D.width = Math.max(1, rect.width); memory3D.height = Math.max(1, rect.height);
  canvas.width = Math.round(memory3D.width * dpr); canvas.height = Math.round(memory3D.height * dpr);
  memory3D.ctx = canvas.getContext('2d');
  memory3D.ctx?.setTransform(dpr, 0, 0, dpr, 0, 0);
};
const memory3DRotate = (point) => {
  const cy = Math.cos(memory3D.yaw), sy = Math.sin(memory3D.yaw);
  const cp = Math.cos(memory3D.pitch), sp = Math.sin(memory3D.pitch);
  const cr = Math.cos(memory3D.roll), sr = Math.sin(memory3D.roll);
  const x1 = point.x * cy + point.z * sy;
  const z1 = -point.x * sy + point.z * cy;
  const y2 = point.y * cp - z1 * sp;
  const z2 = point.y * sp + z1 * cp;
  return { x: x1 * cr - y2 * sr, y: x1 * sr + y2 * cr, z: z2 };
};
const memory3DProject = (node, time) => {
  if (!node.p3) node.p3 = { x: (node.x - 380) * .58, y: (node.y - 280) * .58, z: (memory3DSeed(node.id) - .5) * 150 };
  const drift = node.drift || { x:4, y:6, z:4, phase:node.phase||0, speed:.0007 };
  const breathe = memory3D.drag?.id === node.id || !state.graphEnergy ? 0 : 1;
  const phase = time * drift.speed + drift.phase;
  const world = memory3DRotate({ x: node.p3.x + Math.sin(phase*.83)*drift.x*breathe, y: node.p3.y + Math.sin(phase)*drift.y*breathe, z: node.p3.z + Math.cos(phase*.71)*drift.z*breathe });
  const focal = 900;
  const perspective = focal / (focal + world.z + 300);
  const cx = memory3D.width * .5 + memory3D.panX + state.graphPanX;
  const cy = memory3D.height * .54 + memory3D.panY + state.graphPanY;
  const scale = state.graphScale * memory3D.zoom;
  return { x: cx + world.x * perspective * scale, y: cy + world.y * perspective * scale, z: world.z, perspective, radius: (node.id === CORE_ID ? 21 : (node.size || 8)) * perspective * scale };
};
const memory3DPath = (ctx, a, b, bend = .13) => {
  const mx = (a.x + b.x) / 2, my = (a.y + b.y) / 2;
  const dx = b.x - a.x, dy = b.y - a.y;
  const nx = -dy, ny = dx, length = Math.max(1, Math.hypot(nx, ny));
  const lift = Math.min(36, Math.hypot(dx, dy) * bend) * (a.z < b.z ? 1 : -1);
  ctx.beginPath(); ctx.moveTo(a.x, a.y);
  ctx.quadraticCurveTo(mx + nx / length * lift, my + ny / length * lift, b.x, b.y);
};
const memory3DRender = (time) => {
  const canvas = memory3D.canvas, ctx = memory3D.ctx;
  if (!canvas || !ctx || state.page !== 'memory') return;
  const w = memory3D.width, h = memory3D.height;
  canvas.dataset.cameraYaw = memory3D.yaw.toFixed(3);
  canvas.dataset.cameraPitch = memory3D.pitch.toFixed(3);
  ctx.clearRect(0, 0, w, h);
  const cx = w * .5 + memory3D.panX + state.graphPanX, cy = h * .54 + memory3D.panY + state.graphPanY;
  // Soft volumetric field, subtle scan arcs and a central energy well.
  const field = ctx.createRadialGradient(cx, cy, 8, cx, cy, Math.max(w, h) * .55);
  field.addColorStop(0, 'rgba(35,125,205,.15)'); field.addColorStop(.44, 'rgba(34,85,156,.055)'); field.addColorStop(1, 'rgba(6,15,29,0)');
  ctx.fillStyle = field; ctx.fillRect(0, 0, w, h);
  const visible = memory3DFilters();
  const visibleIds = new Set(visible.map((node) => node.id));
  const edges = memoryEdges.filter(([a, b]) => visibleIds.has(a) && visibleIds.has(b));
  const projected = new Map(visible.map((node) => [node.id, memory3DProject(node, time)]));
  memory3D.projected = projected;
  // A quiet volumetric dust field replaces decorative grids and scanning rays.
  memory3D.dust.forEach((mote, index) => {
    const driftX = Math.sin(time * mote.drift + mote.phase) * 7;
    const driftY = Math.cos(time * mote.drift * .73 + mote.phase) * 6;
    const x = mote.x * w + driftX, y = mote.y * h + driftY;
    const alpha = .12 + (Math.sin(time*.001 + mote.phase)+1)*.12;
    ctx.beginPath(); ctx.arc(x, y, mote.size, 0, Math.PI*2);
    ctx.fillStyle = `rgba(151,205,255,${state.graphEnergy ? alpha : alpha*.35})`;
    ctx.shadowColor = '#54baff'; ctx.shadowBlur = state.graphEnergy ? 5 : 0; ctx.fill(); ctx.shadowBlur = 0;
  });
  // The neural web stays readable: the full random topology is present, but
  // distant links are quiet filaments; energy concentrates around focus nodes.
  const orderedEdges = edges.map((edge, index) => ({ edge, index, a: projected.get(edge[0]), b: projected.get(edge[1]) }))
    .filter((item) => item.a && item.b)
    .sort((a, b) => (a.a.z + a.b.z) - (b.a.z + b.b.z));
  orderedEdges.forEach(({ edge, index, a, b }) => {
    const hoveredLink = memory3D.hover === edge[0] || memory3D.hover === edge[1];
    const selectedLink = state.selectedMemoryNode === edge[0] || state.selectedMemoryNode === edge[1];
    // LOD prevents the root's many relationships from becoming a bright sunburst.
    // Every edge remains in the model; only a sparse subset receives animated current.
    const focusLink = hoveredLink || (selectedLink && index % 5 === 0);
    const frontness = Math.max(0, Math.min(1, (360 - (a.z + b.z) * .5) / 780));
    ctx.save();
    memory3DPath(ctx, a, b, .12);
    ctx.strokeStyle = hoveredLink ? 'rgba(145,241,255,1)' : selectedLink ? 'rgba(103,200,245,.42)' : `rgba(103,190,245,${.105 + frontness * .15})`;
    ctx.lineWidth = hoveredLink ? 2.7 : focusLink ? 1.35 : .72 + frontness * .18;
    ctx.shadowColor = '#4bcfff';
    ctx.shadowBlur = state.graphEnergy && hoveredLink ? 24 : state.graphEnergy && selectedLink ? 5 : 0;
    ctx.stroke();
    if (state.graphEnergy && (hoveredLink || (selectedLink && index % 7 === 0) || index % 6 === 0)) {
      const lanes = hoveredLink ? 3 : (selectedLink ? 2 : 1);
      for (let lane = 0; lane < lanes; lane += 1) {
        const t = ((time * (.000105 + lane * .00005) * state.graphSpeed + index * .137 + lane * .31) % 1);
        const inv = 1 - t, curve = Math.min(38, Math.hypot(b.x - a.x, b.y - a.y) * .13);
        const mx = (a.x + b.x) / 2, my = (a.y + b.y) / 2;
        const dx = b.x - a.x, dy = b.y - a.y, len = Math.max(1, Math.hypot(dx, dy));
        const cx2 = mx - dy / len * curve, cy2 = my + dx / len * curve;
        const px = inv * inv * a.x + 2 * inv * t * cx2 + t * t * b.x;
        const py = inv * inv * a.y + 2 * inv * t * cy2 + t * t * b.y;
        ctx.beginPath(); ctx.arc(px, py, hoveredLink ? 2.8 : 1.35, 0, Math.PI * 2);
        ctx.fillStyle = hoveredLink ? '#eaffff' : 'rgba(116,207,255,.58)';
        ctx.shadowColor = '#45c6ff'; ctx.shadowBlur = hoveredLink ? 18 : 5; ctx.fill();
      }
    }
    ctx.restore();
  });
  // Back-to-front nodes: 3D depth changes apparent size and glow.
  // Labels are collected and laid out afterwards to avoid collisions in dense clusters.
  const labelCandidates = [];
  [...visible].sort((a, b) => projected.get(a.id).z - projected.get(b.id).z).forEach((node) => {
    const p = projected.get(node.id), hovered = memory3D.hover === node.id, selected = state.selectedMemoryNode === node.id;
    const radius = Math.max(3.5, p.radius * (hovered || selected ? 1.23 : 1));
    const alpha = Math.max(.36, Math.min(1, .68 + (300 - p.z) / 850));
    ctx.save(); ctx.globalAlpha = alpha;
    const halo = ctx.createRadialGradient(p.x, p.y, 0, p.x, p.y, radius * (hovered ? 5.3 : 4.2));
    halo.addColorStop(0, `${node.color}66`); halo.addColorStop(.28, `${node.color}25`); halo.addColorStop(1, `${node.color}00`);
    ctx.fillStyle = halo; ctx.beginPath(); ctx.arc(p.x, p.y, radius * 4.3, 0, Math.PI * 2); ctx.fill();
    ctx.beginPath(); ctx.arc(p.x, p.y, radius * (hovered ? 1.95 : 1.65), 0, Math.PI * 2);
    ctx.strokeStyle = `${node.color}${selected ? 'ee' : '88'}`; ctx.lineWidth = selected ? 1.8 : 1; ctx.setLineDash([4, 5]); ctx.lineDashOffset = -time * .012 - (node.phase || 0) * 8; ctx.shadowColor = node.color; ctx.shadowBlur = state.graphEnergy ? 12 : 2; ctx.stroke(); ctx.setLineDash([]);
    const core = ctx.createRadialGradient(p.x - radius * .35, p.y - radius * .4, 1, p.x, p.y, radius);
    core.addColorStop(0, '#f0fdff'); core.addColorStop(.23, node.color); core.addColorStop(1, '#162b53');
    ctx.fillStyle = core; ctx.beginPath(); ctx.arc(p.x, p.y, radius * (node.id === CORE_ID ? 1.0 : .84), 0, Math.PI * 2); ctx.fill();
    ctx.strokeStyle = 'rgba(226,248,255,.8)'; ctx.lineWidth = .8; ctx.stroke();
    ctx.beginPath(); ctx.arc(p.x - radius * .23, p.y - radius * .28, Math.max(1.1, radius * .14), 0, Math.PI * 2); ctx.fillStyle = '#fff'; ctx.fill();
    if (node.id === CORE_ID || node.isLandmark || hovered || selected) {
      labelCandidates.push({ node, p, radius, hovered, selected, priority: node.id === CORE_ID ? 100 : selected ? 95 : hovered ? 90 : 20 });
    }
    ctx.restore();
  });
  // Collision-aware labels keep the living graph readable without hiding nodes.
  const occupiedLabels = [];
  labelCandidates.sort((a,b) => b.priority - a.priority).forEach(({ node, p, radius, hovered, selected }, labelIndex) => {
    if (labelIndex > 22 && !hovered && !selected && node.id !== CORE_ID) return;
    const fontSize = node.id === CORE_ID ? 13.5 : hovered || selected ? 12.5 : 11.5;
    ctx.font = `${node.id === CORE_ID || hovered || selected ? 700 : 560} ${fontSize}px Inter, system-ui, sans-serif`;
    const labelWidth = Math.min(190, ctx.measureText(node.label).width);
    const labelHeight = hovered || selected ? 28 : 17;
    const gap = radius * 2.05 + 5;
    const candidates = [
      { x: p.x, y: p.y + gap, align: 'center' },
      { x: p.x, y: p.y - gap - labelHeight, align: 'center' },
      { x: p.x + radius * 2.5 + labelWidth / 2, y: p.y - labelHeight / 2, align: 'center' },
      { x: p.x - radius * 2.5 - labelWidth / 2, y: p.y - labelHeight / 2, align: 'center' }
    ];
    let chosen = null;
    for (const candidate of candidates) {
      const rect = { x: candidate.x - labelWidth / 2 - 6, y: candidate.y - 3, w: labelWidth + 12, h: labelHeight + 6 };
      if (rect.x < 6 || rect.y < 6 || rect.x + rect.w > w - 6 || rect.y + rect.h > h - 6) continue;
      const collision = occupiedLabels.some((other) => rect.x < other.x + other.w + 7 && rect.x + rect.w + 7 > other.x && rect.y < other.y + other.h + 5 && rect.y + rect.h + 5 > other.y);
      if (!collision) { chosen = { ...candidate, rect }; break; }
    }
    if (!chosen) return;
    occupiedLabels.push(chosen.rect);
    ctx.save();
    ctx.textAlign = 'center'; ctx.textBaseline = 'top';
    ctx.fillStyle = selected || hovered ? 'rgba(7,16,31,.88)' : 'rgba(7,16,31,.60)';
    ctx.strokeStyle = selected || hovered ? `${node.color}a8` : 'rgba(160,196,231,.13)';
    ctx.lineWidth = 1;
    const rect = chosen.rect;
    ctx.beginPath();
    if (ctx.roundRect) ctx.roundRect(rect.x, rect.y, rect.w, rect.h, 5); else ctx.rect(rect.x, rect.y, rect.w, rect.h);
    ctx.fill(); ctx.stroke();
    ctx.shadowColor = '#07101e'; ctx.shadowBlur = 5;
    ctx.fillStyle = selected || hovered ? '#f4fbff' : 'rgba(211,232,251,.88)';
    ctx.fillText(node.label, chosen.x, chosen.y, 180);
    if (hovered || selected) { ctx.font = '9px Inter, system-ui, sans-serif'; ctx.fillStyle = 'rgba(143,190,226,.95)'; ctx.fillText(node.typeName, chosen.x, chosen.y + 14, 180); }
    ctx.restore();
  });
  // Core rings pulse like a living neural nucleus.
  const core = projected.get(CORE_ID);
  if (core && state.graphEnergy) {
    for (let ring = 0; ring < 2; ring += 1) {
      const r = 25 + ring * 18 + (Math.sin(time * .0018 + ring) + 1) * 5;
      ctx.beginPath(); ctx.arc(core.x, core.y, r * core.perspective * state.graphScale * memory3D.zoom, 0, Math.PI * 2);
      ctx.strokeStyle = `rgba(104,192,255,${.12 - ring * .025})`; ctx.lineWidth = 1; ctx.setLineDash([2, 12]); ctx.lineDashOffset = -time * (.015 + ring * .004); ctx.stroke();
    }
  }
  const count = $('#graphNodeCount'); if (count) count.textContent = `${visible.length} nodos visibles · ${edges.length} conexiones 3D`;
};
const renderMemory3D = () => { memory3DResize(); memory3DRender(performance.now()); };
const shuffleMemoryNetwork = () => {
  // New spatial arrangement only: relations always come from the brain.
  memoryNodes.forEach((node) => {
    if (node.id === CORE_ID) { node.p3 = { x:0, y:0, z:0 }; return; }
    const u = Math.random() * 2 - 1, angle = Math.random() * Math.PI * 2;
    const radial = Math.sqrt(1 - u * u), radius = 250 + Math.random() * 510;
    node.p3 = { x:Math.cos(angle) * radial * radius, y:u * radius * .82, z:Math.sin(angle) * radial * radius };
  });
  memory3D.yaw = 0; memory3D.pitch = -.18; memory3D.roll = 0; memory3D.panX = 0; memory3D.panY = 0;
  state.graphScale = 1; state.graphPanX = 0; state.graphPanY = 0;
  renderMemory3D();
  toast(`Red redistribuida: ${memoryNodes.length - 1} páginas y ${memoryEdges.length} relaciones.`);
};
$('#graphShuffle')?.addEventListener('click', shuffleMemoryNetwork);
const startMemory3DLoop = () => {
  if (memory3D.running || !memory3D.canvas) return;
  memory3D.running = true;
  const tick = (time) => {
    if (!memory3D.running || state.page !== 'memory') { memory3D.running = false; return; }
    const delta = Math.min(40, time - (memory3D.last || time)); memory3D.last = time;
    if (!memory3D.drag) {
      if (state.graphAutoRotate && !memory3D.reducedMotion) memory3D.yaw += delta * .00011 * state.graphSpeed;
      else if (Math.abs(memory3D.angularVelocity) > .00001) { memory3D.yaw += memory3D.angularVelocity * delta; memory3D.angularVelocity *= .92; }
    }
    memory3DRender(time); memory3D.raf = requestAnimationFrame(tick);
  };
  memory3D.raf = requestAnimationFrame(tick);
};
const memory3DHitTest = (event) => {
  const rect = memory3D.canvas.getBoundingClientRect();
  const x = event.clientX - rect.left, y = event.clientY - rect.top;
  let best = null, bestDistance = 26;
  memory3D.projected.forEach((point, id) => {
    const distance = Math.hypot(point.x - x, point.y - y);
    const threshold = Math.max(17, point.radius * 2.1);
    if (distance < Math.max(bestDistance, threshold)) { best = id; bestDistance = distance; }
  });
  return best;
};
// Direct manipulation model:
// - Left drag on any empty space = orbit (so dense graphs never block rotation).
// - Middle drag = orbit; right drag / Shift+drag = pan.
// - Click on a node = select; Alt+drag on a node = reposition it.
// - Wheel = zoom around the cursor.
memory3D.canvas?.addEventListener('contextmenu', (event) => event.preventDefault());
memory3D.canvas?.addEventListener('auxclick', (event) => { if (event.button === 1) event.preventDefault(); });
memory3D.canvas?.addEventListener('pointerdown', (event) => {
  const hit = event.button === 0 ? memory3DHitTest(event) : null;
  if (event.button === 2 || (event.button === 0 && event.shiftKey)) {
    memory3D.drag = { type:'pan', x:event.clientX, y:event.clientY, panX:memory3D.panX, panY:memory3D.panY, pointerId:event.pointerId, moved:false };
  } else if (event.button === 1) {
    event.preventDefault();
    memory3D.drag = { type:'orbit', x:event.clientX, y:event.clientY, yaw:memory3D.yaw, pitch:memory3D.pitch, pointerId:event.pointerId, moved:false };
  } else if (event.button === 0) {
    if (hit && event.altKey) {
      const node = memoryNodes.find((item) => item.id === hit);
      memory3D.drag = { type:'node', id:hit, x:event.clientX, y:event.clientY, original:{...node.p3}, moved:false, pointerId:event.pointerId };
    } else {
      memory3D.drag = { type:'orbit', x:event.clientX, y:event.clientY, yaw:memory3D.yaw, pitch:memory3D.pitch, pointerId:event.pointerId, moved:false, clickId:hit };
    }
  } else return;
  event.preventDefault();
  memory3D.canvas.focus({ preventScroll:true });
  memory3D.canvas.setPointerCapture?.(event.pointerId);
  memory3D.canvas.classList.add(`drag-${memory3D.drag.type}`);
}, { capture:true });
memory3D.canvas?.addEventListener('pointermove', (event) => {
  const drag = memory3D.drag;
  if (!drag) {
    const id = memory3DHitTest(event);
    if (memory3D.hover !== id) { memory3D.hover = id; graphSetHover(id, event); }
    else if (id) graphMoveTooltip(event);
    memory3D.canvas.classList.toggle('node-hover', Boolean(id));
    return;
  }
  if (drag.pointerId !== undefined && event.pointerId !== drag.pointerId) return;
  const dx = event.clientX - drag.x, dy = event.clientY - drag.y;
  drag.moved = drag.moved || Math.abs(dx) + Math.abs(dy) > 3;
  if (drag.type === 'orbit') {
    memory3D.yaw = drag.yaw + dx * .0075;
    memory3D.pitch = Math.max(-1.42, Math.min(1.42, drag.pitch + dy * .0075));
    memory3D.angularVelocity = dx * .000025;
  } else if (drag.type === 'pan') {
    memory3D.panX = drag.panX + dx; memory3D.panY = drag.panY + dy;
  } else if (drag.type === 'node') {
    const node = memoryNodes.find((item) => item.id === drag.id);
    if (node && drag.moved) {
      node.p3.x = drag.original.x + dx/(state.graphScale*memory3D.zoom);
      node.p3.y = drag.original.y + dy/(state.graphScale*memory3D.zoom);
    }
  }
  memory3D.canvas.classList.toggle('drag-orbit', drag.type==='orbit');
  memory3D.canvas.classList.toggle('drag-pan', drag.type==='pan');
  memory3D.canvas.classList.toggle('drag-node', drag.type==='node');
}, { capture:true });
const finishMemory3DDrag = (event) => {
  const drag = memory3D.drag; if (!drag) return;
  if (event?.pointerId !== undefined && drag.pointerId !== undefined && event.pointerId !== drag.pointerId) return;
  if (drag.type === 'orbit' && !drag.moved && drag.clickId) {
    selectMemoryNode(drag.clickId);
    const layout = $('.memory-layout');
    layout?.classList.remove('details-collapsed');
    const detailsToggle = $('#memoryDetailsToggle');
    detailsToggle?.classList.add('active');
    detailsToggle?.setAttribute('aria-pressed', 'true');
  }
  if (drag.type === 'node' && drag.moved) toast('Nodo recolocado en el espacio 3D.');
  memory3D.drag = null;
  memory3D.canvas?.classList.remove('drag-orbit','drag-pan','drag-node');
};
memory3D.canvas?.addEventListener('pointerup', finishMemory3DDrag, { capture:true });
memory3D.canvas?.addEventListener('pointercancel', finishMemory3DDrag, { capture:true });
memory3D.canvas?.addEventListener('lostpointercapture', finishMemory3DDrag);
memory3D.canvas?.addEventListener('pointerleave', () => { if (!memory3D.drag) { memory3D.hover=null; graphSetHover(null); memory3D.canvas?.classList.remove('node-hover'); } });
memory3D.canvas?.addEventListener('keydown', (event) => {
  const step = event.shiftKey ? .18 : .08;
  if (event.key === 'ArrowLeft') memory3D.yaw -= step;
  else if (event.key === 'ArrowRight') memory3D.yaw += step;
  else if (event.key === 'ArrowUp') memory3D.pitch = Math.max(-1.42, memory3D.pitch - step);
  else if (event.key === 'ArrowDown') memory3D.pitch = Math.min(1.42, memory3D.pitch + step);
  else if (event.key === '+' || event.key === '=') state.graphScale = Math.min(3.2, state.graphScale * 1.1);
  else if (event.key === '-') state.graphScale = Math.max(.4, state.graphScale * .9);
  else if (event.key === 'Home') { memory3D.yaw=0; memory3D.pitch=-.18; memory3D.panX=0; memory3D.panY=0; state.graphScale=1; }
  else return;
  event.preventDefault(); const output=$('#graphZoomValue'); if(output) output.textContent=`${Math.round(state.graphScale*100)}%`; renderMemory3D();
});
memory3D.canvas?.addEventListener('wheel', (event) => {
  event.preventDefault();
  const rect=memory3D.canvas.getBoundingClientRect();
  const px=event.clientX-rect.left-rect.width/2, py=event.clientY-rect.top-rect.height*.54;
  const old=state.graphScale;
  const next=Math.max(.4,Math.min(3.2,old*(event.deltaY<0?1.12:.89)));
  const ratio=next/old;
  memory3D.panX -= px*(ratio-1); memory3D.panY -= py*(ratio-1);
  state.graphScale=next;
  const output=$('#graphZoomValue'); if(output) output.textContent=`${Math.round(state.graphScale*memory3D.zoom*100)}%`;
}, { passive:false, capture:true });
window.addEventListener('resize', () => { if (state.page === 'memory') renderMemory3D(); });
$('#graphPitchUp')?.addEventListener('click', () => { memory3D.pitch = Math.max(-1.3, memory3D.pitch - .14); renderMemory3D(); });
$('#graphPitchDown')?.addEventListener('click', () => { memory3D.pitch = Math.min(1.3, memory3D.pitch + .14); renderMemory3D(); });
$('#graphRotateLeft')?.addEventListener('click', () => { memory3D.yaw -= .26; renderMemory3D(); });
$('#graphRotateRight')?.addEventListener('click', () => { memory3D.yaw += .26; renderMemory3D(); });
$('#graphReset')?.addEventListener('click', () => { memory3D.yaw = 0; memory3D.pitch = -.18; memory3D.roll = 0; memory3D.zoom = 1; memory3D.panX = 0; memory3D.panY = 0; state.graphScale = 1; state.graphPanX = 0; state.graphPanY = 0; renderMemory3D(); });
$('#memoryExplorerToggle')?.addEventListener('click', (event) => {
  const layout = $('.memory-layout');
  const collapsed = layout.classList.toggle('explorer-collapsed');
  event.currentTarget.classList.toggle('active', !collapsed);
  event.currentTarget.setAttribute('aria-pressed', String(!collapsed));
  toast(collapsed ? 'Explorador de memoria oculto.' : 'Explorador de memoria visible.');
});
$('#memoryDetailsToggle')?.addEventListener('click', (event) => {
  const layout = $('.memory-layout');
  const collapsed = layout.classList.toggle('details-collapsed');
  event.currentTarget.classList.toggle('active', !collapsed);
  event.currentTarget.setAttribute('aria-pressed', String(!collapsed));
  toast(collapsed ? 'Detalle de memoria oculto.' : 'Detalle de memoria visible.');
});
$('#memorySearch')?.addEventListener('input', renderMemory3D);
$$('[data-filter], [data-status-filter]').forEach((input) => input.addEventListener('change', renderMemory3D));
