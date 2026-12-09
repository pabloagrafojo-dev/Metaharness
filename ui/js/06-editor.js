/* AGRO · Editor de código con el chat de AGRO al lado.
 * Script clásico: comparte el ámbito global con los demás de ui/js, que se cargan en orden desde index.html. */
'use strict';

// ---------------------------------------------------------------------------
// 4b. Integrated code editor and persistent AI side dock
// ---------------------------------------------------------------------------
// Archivos abiertos en el editor, leídos del proyecto activo. Se guardan en disco con «Guardar».
const codeFileContents = {};

let activeCodeFile = '';
let openedCodeTabs = [];
const dirtyCodeFiles = new Set();
let codeFontSize = 13;
let bottomPanelOpen = true;

const LANGUAGES = { py: 'Python', js: 'JavaScript', ts: 'TypeScript', json: 'JSON', md: 'Markdown', rs: 'Rust',
  html: 'HTML', css: 'CSS', toml: 'TOML', bat: 'Batch', ps1: 'PowerShell', yaml: 'YAML', yml: 'YAML', txt: 'Texto' };
const fileExtension = (path) => (path.includes('.') ? path.split('.').pop().toLowerCase() : '');
const languageForFile = (path) => LANGUAGES[fileExtension(path)] || 'Texto';
const fileBaseName = (path) => path.split('/').pop();
const escapeCode = (text) => String(text).replace(/[&<>]/g, (char) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;' })[char]);
const highlightCode = (source) => {
  const tokenPattern = /(\/\/[^\n]*|\/\*[\s\S]*?\*\/)|("(?:\\.|[^"\\])*"|'(?:\\.|[^'\\])*'|`(?:\\.|[^`\\])*`)|(\b(?:import|from|export|interface|type|class|extends|implements|private|public|readonly|async|await|return|const|let|function|new|if|else|for|while|throw|try|catch|as|satisfies|true|false|null|undefined)\b)|(\b\d+(?:\.\d+)?\b)|(\b[A-Za-z_$][\w$]*(?=\s*\())/g;
  let output = '', cursor = 0, match;
  while ((match = tokenPattern.exec(source))) {
    output += escapeCode(source.slice(cursor, match.index));
    const token = match[0];
    const cls = match[1] ? 'tok-comment' : match[2] ? 'tok-string' : match[3] ? 'tok-keyword' : match[4] ? 'tok-number' : 'tok-function';
    output += `<span class="${cls}">${escapeCode(token)}</span>`;
    cursor = match.index + token.length;
  }
  output += escapeCode(source.slice(cursor));
  return output || ' ';
};
const renderCodeTabs = () => {
  const container = $('#codeEditorTabs');
  if (!container) return;
  container.querySelectorAll('.editor-tab').forEach((tab) => tab.remove());
  const add = container.querySelector('.editor-tab-add');
  openedCodeTabs.forEach((path) => {
    const tab = document.createElement('button');
    tab.className = `editor-tab ${path === activeCodeFile ? 'active' : ''}`;
    tab.dataset.codeFile = path;
    tab.innerHTML = `<i class="file-icon">${safeText(fileExtension(path).slice(0, 3).toUpperCase() || '·')}</i> ${safeText(fileBaseName(path))} <span class="dirty-dot ${dirtyCodeFiles.has(path) ? '' : 'hidden'}">●</span><span class="tab-close" data-close-code-tab="${safeText(path)}">×</span>`;
    container.insertBefore(tab, add);
  });
};
const updateCodeDecorations = () => {
  const source = $('#codeSource');
  if (!source) return;
  const text = source.value;
  const lines = text.split('\n');
  const prefix = text.slice(0, source.selectionStart);
  const activeLine = prefix.split('\n').length;
  const lineCount = Math.max(1, lines.length);
  $('#codeLineNumbers').innerHTML = Array.from({ length: lineCount }, (_, index) => `<span class="${index + 1 === activeLine ? 'active-line' : ''}">${index + 1}</span>`).join('');
  $('#codeHighlight').innerHTML = highlightCode(text) + (text.endsWith('\n') ? ' ' : '');
  $('#codeLineNumbers').scrollTop = source.scrollTop;
  $('#codeHighlight').scrollTop = source.scrollTop;
  $('#codeHighlight').scrollLeft = source.scrollLeft;
  drawCodeMinimap();
  const line = activeLine;
  const col = prefix.length - prefix.lastIndexOf('\n');
  $('#codeStatusCursor').textContent = `Ln ${line}, Col ${col}`;
  $('#codeStatusFile').textContent = languageForFile(activeCodeFile);
};
const renderCodeFile = (path) => {
  if (!path || codeFileContents[path] === undefined) return;
  activeCodeFile = path;
  const source = $('#codeSource');
  if (!source) return;
  source.value = codeFileContents[path];
  source.style.fontSize = `${codeFontSize}px`;
  $('#codeBreadcrumbFile').textContent = fileBaseName(path);
  $('#codeBreadcrumbDir').textContent = path.includes('/') ? path.slice(0, path.lastIndexOf('/') + 1) : '';
  $$('[data-code-file]').forEach((item) => item.classList.toggle('active', item.dataset.codeFile === path));
  renderCodeTabs();
  updateCodeDecorations();
};
const openCodeFile = async (path) => {
  if (codeFileContents[path] === undefined) {
    try { codeFileContents[path] = (await callApi(`/api/project/file?path=${encodeURIComponent(path)}`)).text; }
    catch (error) { return toast(error.message, 'warn'); }
  }
  if (!openedCodeTabs.includes(path)) openedCodeTabs.push(path);
  renderCodeFile(path);
};
const renderCodeTree = async () => {
  const tree = $('#codeTree'); if (!tree) return;
  const filter = ($('#codeFileSearch')?.value || '').trim().toLowerCase();
  const rows = async (path, depth) => {
    const { entries } = await fetchTree(path);
    const html = [];
    for (const entry of entries) {
      if (depth === 0 && filter && !entry.name.toLowerCase().includes(filter)) continue;
      const indent = `style="padding-left:${8 + depth * 14}px"`;
      if (entry.dir) {
        const open = codeTreeOpen.has(entry.path);
        html.push(`<button class="tree-folder ${open ? 'expanded' : ''}" data-code-dir="${safeText(entry.path)}" ${indent}><span>${open ? '⌄' : '▸'}</span> <b>${safeText(entry.name)}</b></button>`);
        if (open) html.push(...await rows(entry.path, depth + 1));
      } else {
        html.push(`<button class="code-file ${entry.path === activeCodeFile ? 'active' : ''}" data-code-file="${safeText(entry.path)}" ${indent}><i class="file-icon">${safeText(fileExtension(entry.name).slice(0, 3).toUpperCase() || '·')}</i><span>${safeText(entry.name)}</span></button>`);
      }
    }
    return html;
  };
  try { tree.innerHTML = (await rows('.', 0)).join('') || '<p class="muted">Carpeta vacía.</p>'; }
  catch (error) { tree.innerHTML = `<p class="muted">${safeText(error.message)}</p>`; }
};
const codeTreeOpen = new Set();
const drawCodeMinimap = () => {
  const canvas = $('#codeMinimap');
  if (!canvas) return;
  const ctx = canvas.getContext('2d');
  if (!ctx) return;
  const source = codeFileContents[activeCodeFile] || '';
  const lines = source.split('\n');
  ctx.clearRect(0, 0, canvas.width, canvas.height);
  lines.forEach((line, index) => {
    const width = Math.max(3, Math.min(canvas.width - 8, line.length * 1.55));
    const isComment = line.trim().startsWith('//') || line.trim().startsWith('*');
    ctx.fillStyle = isComment ? 'rgba(113,151,188,.45)' : line.includes('return') || line.includes('async') ? 'rgba(82,202,219,.60)' : 'rgba(121,158,213,.48)';
    ctx.fillRect(4, 5 + index * Math.max(1, (canvas.height - 10) / Math.max(1, lines.length)), width, 1.25);
  });
};
// ---------------------------------------------------------------------------
// Project-scoped assistant conversations (from the user prototype)
// ---------------------------------------------------------------------------
const projectChatStorageKey = 'agro-project-chats-v20';
const projectChatStore = (() => {
  try { return JSON.parse(localStorage.getItem(projectChatStorageKey) || '{}') || {}; }
  catch { return {}; }
})();
const saveProjectChatStore = () => {
  try { localStorage.setItem(projectChatStorageKey, JSON.stringify(projectChatStore)); }
  catch (error) { console.warn('No se pudieron guardar las conversaciones del proyecto:', error); }
};
const activeProjectChatBucket = () => {
  if (!projectChatStore[state.workspace]) {
    projectChatStore[state.workspace] = {
      active: 'main', nextId: 1,
      items: [{ id: 'main', title: 'Conversación principal', messages: [] }]
    };
    saveProjectChatStore();
  }
  return projectChatStore[state.workspace];
};
const activeProjectChat = () => {
  const bucket = activeProjectChatBucket();
  let current = bucket.items.find((item) => item.id === bucket.active);
  if (!current) { current = bucket.items[0]; bucket.active = current?.id || 'main'; }
  return current || { id: 'main', title: 'Conversación principal', messages: [] };
};
const taskIcons = { pendiente: '○', en_marcha: '◐', hecha: '●', bloqueada: '⊘' };
const agroTaskPanels = ['#codeAiMessages', '#chatMessages'].map((selector) => {
  const list = $(selector); if (!list) return null;
  const panel = document.createElement('section');
  panel.className = 'agro-tasks hidden'; panel.setAttribute('aria-label', 'Tareas de AGRO');
  list.before(panel); return panel;
}).filter(Boolean);
const renderAgroTasks = (tasks = []) => {
  const done = tasks.filter((task) => task.state === 'hecha').length;
  agroTaskPanels.forEach((panel) => {
    panel.classList.toggle('hidden', !tasks.length);
    panel.innerHTML = `<b>Tareas · ${done} de ${tasks.length}</b><ol>${tasks.map((task) => `<li class="task-${safeText(task.state)}"><i aria-hidden="true">${taskIcons[task.state] || '○'}</i>${safeText(task.text)}</li>`).join('')}</ol>`;
  });
};
const renderProjectChatUI = (renderMessages = true) => {
  const bucket = activeProjectChatBucket();
  const select = $('#codeChatSessionSelect');
  if (select) {
    select.innerHTML = bucket.items.map((item) => `<option value="${safeText(item.id)}" ${item.id === bucket.active ? 'selected' : ''}>${safeText(item.title)}</option>`).join('');
  }
  const current = activeProjectChat();
  const heading = $('#codeChatTitle');
  if (heading) heading.textContent = current.title;
  if (renderMessages) {
    const container = $('#codeAiMessages');
    if (container) {
      container.innerHTML = '';
      if (!current.messages.length) {
        container.innerHTML = '<div class="ai-empty-session"><b>Conversación nueva</b><p>Pregúntame por el archivo abierto o pídeme un cambio. Antes de tocar nada te pediré permiso según el modo elegido.</p></div>';
      } else current.messages.forEach((message) => appendAIMsg(message.role, message.text, message.meta, false));
      renderAgroTasks(current.tasks);
    }
  }
};
const switchProjectChat = (id) => {
  const bucket = activeProjectChatBucket();
  if (!bucket.items.some((item) => item.id === id)) return;
  bucket.active = id;
  saveProjectChatStore();
  renderProjectChatUI(true);
};
const createProjectChat = (title) => {
  const name = String(title || '').trim();
  if (!name) return toast('Escribe un nombre para el chat.', 'warn');
  const bucket = activeProjectChatBucket();
  const id = `chat-${bucket.nextId++}`;
  bucket.items.push({ id, title: name.slice(0, 65), messages: [] });
  bucket.active = id;
  saveProjectChatStore();
  renderProjectChatUI(true);
  toast(`Chat «${name}» creado en ${state.workspace}.`);
};
const clearProjectChat = () => {
  const current = activeProjectChat();
  current.messages = [];
  current.tasks = [];
  current.agentSession = null;          // AGRO empieza de cero: no arrastra lo hablado antes
  current.pendingPermission = null;
  saveProjectChatStore();
  renderProjectChatUI(true);
  toast('Conversación vaciada: AGRO empieza de cero en este chat.');
};

// Lectura en voz alta con las voces de Windows, hasta que llegue la voz local elegida (especificación 07).
let speakingButton = null;
const stopSpeaking = () => { window.speechSynthesis?.cancel(); speakingButton?.classList.remove('speaking'); speakingButton = null; agroMood('speaking-end'); };
const spanishVoice = () => (window.speechSynthesis?.getVoices() || []).find((voice) => voice.lang === 'es-ES') || (window.speechSynthesis?.getVoices() || []).find((voice) => voice.lang.startsWith('es'));
const speakText = async (text, button) => {
  if (!window.speechSynthesis) return toast('Esta ventana no tiene voces para leer en alto.', 'warn');
  const wasMe = speakingButton === button;
  stopSpeaking();
  if (wasMe) return;
  try {
    const { chunks } = await callApi('/api/voice/speech', { text });
    speakingButton = button; button.classList.add('speaking');
    agroMood('speaking', { base: true });
    chunks.forEach((chunk, index) => {
      const utterance = new SpeechSynthesisUtterance(chunk);
      utterance.lang = 'es-ES'; utterance.voice = spanishVoice() || null;
      utterance.onboundary = () => agroMood('word');          // el núcleo late con cada palabra
      if (index === chunks.length - 1) utterance.onend = () => { if (speakingButton === button) stopSpeaking(); };
      window.speechSynthesis.speak(utterance);
    });
  } catch (error) { toast(error.message, 'warn'); }
};
const speakButton = (text) => {
  const button = document.createElement('button');
  button.type = 'button'; button.className = 'text-btn speak-btn'; button.textContent = '🔊';
  button.title = 'Leer en alto'; button.setAttribute('aria-label', 'Leer en alto');
  button.addEventListener('click', () => speakText(text, button));
  return button;
};
const appendAIMsg = (role, text, meta = '', persist = true) => {
  if (persist) { const current = activeProjectChat(); current.messages.push({ role, text: String(text), meta: meta || '' }); if (current.messages.length > 120) current.messages.shift(); saveProjectChatStore(); }
  const container = $('#codeAiMessages');
  if (!container) return;
  const item = document.createElement('article');
  item.className = `ai-chat-message ${role}`;
  const avatar = document.createElement('span'); avatar.className = 'ai-mini-avatar'; avatar.textContent = role === 'user' ? 'P' : 'A';
  if (role !== 'user') avatar.dataset.agroAvatar = 'message';
  const body = document.createElement('div');
  const name = document.createElement('b'); name.textContent = role === 'user' ? 'Tú' : 'AGRO';
  const paragraph = document.createElement('div');
  paragraph.className = 'rich-text';
  if (role === 'user') paragraph.textContent = text; else paragraph.innerHTML = renderRichText(text);
  const small = document.createElement('small'); small.textContent = meta;
  body.append(name, paragraph, small);
  if (role !== 'user' && !meta.startsWith('Función')) small.append(' ', speakButton(text));
  item.append(avatar, body); container.append(item); container.scrollTop = container.scrollHeight;
};
const recentActions = new Map();
document.addEventListener('click', event => {
  const control = event.target.closest('button, [role="tab"]');
  if (!control) return;
  const actions = recentActions.get(state.workspace) || [];
  actions.push({ time: new Date().toISOString(), view: state.page,
    control: control.id || control.title || control.textContent.trim().slice(0, 100) });
  recentActions.set(state.workspace, actions.slice(-32));
}, true);

const localRequest = async (path, options) => {
  if (location.protocol === 'file:') throw new Error('Abre AGRO desde http://127.0.0.1:8765 con el servidor local iniciado.');
  const response = await fetch(path, options);
  if (!response.headers.get('content-type')?.includes('application/json')) {
    throw new Error('El servidor local de AGRO no está disponible.');
  }
  const result = await response.json();
  if (!response.ok) throw new Error(result.error || ('Error HTTP ' + response.status));
  return result;
};

const pendingChats = new Set();          // hilos con un turno en marcha (Set: hace falta su tamaño)
// Asistente con funciones: permisos, pasos ejecutados y tarjetas de aprobación.
const permissionLabels = { read_only: 'Solo lectura', ask: 'Preguntar siempre', accept_edits: 'Aceptar ediciones', auto: 'Automático' };
const riskLabels = { read: 'Lectura', memory: 'Escritura en el cerebro', write: 'Escritura en el proyecto', external: 'Orden con efecto fuera de los archivos', explicit: 'Permiso explícito' };
const permissionStorageKey = 'agro-permission-mode';
const permissionMode = () => $('#permissionMode')?.value || 'ask';
const agentRequest = (path, payload) => localRequest(path, { method: 'POST',
  headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(payload) });
const askPermission = (chat, pending, development) => {
  const answer = async (approved) => {
    if (pendingChats.has(chat)) return;          // ya se respondió (doble clic, o × y Esc a la vez)
    const forSession = Boolean($('#permissionForSession')?.checked);
    closeModal();
    chat.pendingPermission = null;
    pendingChats.add(chat);                      // mientras sigue trabajando, «Detener» tiene que poder pararlo
    const stopProgress = followProgress(chat.agentSession, development);
    try { showAgentTurn(chat, await agentRequest('/api/agent/approval', { session: chat.agentSession, approved, forSession }), development); }
    catch (error) { chat.pendingPermission = pending; toast(error.message, 'warn'); }
    finally { stopProgress(); pendingChats.delete(chat); }
  };
  const target = pending.target ? ' · <b>' + safeText(pending.target) + '</b>' : '';
  showModal({ title: 'Permiso: ' + pending.tool,
    body: '<p class="modal-body-copy">' + safeText(riskLabels[pending.risk] || pending.risk) + target + '</p><pre>' + safeText(JSON.stringify(pending.arguments, null, 2)) + '</pre>'
      + (pending.risk === 'explicit' ? '' : '<label class="permission-remember"><input type="checkbox" id="permissionForSession"> No volver a preguntar por ' + safeText(pending.tool) + ' en esta conversación</label>'),
    confirm: 'Permitir una vez', cancel: 'Denegar', onConfirm: () => answer(true), onCancel: () => answer(false) });
};
const showQuickReplies = (options, development) => {
  [development ? '#chatMessages' : '#codeAiMessages'].forEach((selector) => {
    const list = $(selector); if (!list) return;
    const row = document.createElement('div');
    row.className = 'quick-replies';
    options.forEach((option) => {
      const button = document.createElement('button');
      button.type = 'button'; button.className = 'btn small'; button.textContent = option;
      button.addEventListener('click', () => { row.remove(); sendAIPrompt(option, development); });
      row.append(button);
    });
    list.append(row); list.scrollTop = list.scrollHeight;
  });
};
// Cómo reacciona el avatar a la respuesta: pide permiso o pregunta → atento; habla → late; fallos → preocupado.
const showAvatarReaction = (turn) => {
  if (turn.pending || turn.question) return agroMood('asking');
  if ((turn.steps || []).some((step) => /error|fall|deneg|bloque/i.test(step.status || ''))) agroMood('concerned');
  else if (turn.reply) agroMood('speaking', { hold: Math.min(5000, Math.max(1500, turn.reply.length * 22)) });
  if (turn.reply) window.setTimeout(() => agroMood('hear', { text: turn.reply, who: 'agro' }), 900);
};
const showAgentTurn = (chat, turn, development) => {
  chat.agentSession = turn.session;
  chat.pendingPermission = turn.pending;
  turn.steps.forEach((step) => chat.messages.push({ role: 'assistant',
    text: step.tool + (step.target ? ' · ' + step.target : '') + '\n' + step.summary, meta: 'Función · ' + step.status }));
  if (turn.reply) chat.messages.push({ role: 'assistant', text: turn.reply, meta: turn.model || '' });
  if (turn.question) chat.messages.push({ role: 'assistant', text: turn.question.text, meta: 'Pregunta de AGRO · responde abajo' });
  chat.tasks = turn.tasks || [];
  saveProjectChatStore();
  showAvatarReaction(turn);
  if (activeProjectChat() === chat) {
    renderProjectChatUI(true);
    const said = turn.reply || turn.question?.text;
    if (development && said) appendMessage(`AGRO · ${turn.model || ''}`, said);
    if (turn.question?.options.length) showQuickReplies(turn.question.options, development);
    renderAgroTasks(chat.tasks);
  }
  if (turn.pending) askPermission(chat, turn.pending, development);
  if (turn.steps.some((step) => step.tool === 'proyecto_nuevo' && step.status === 'hecho')) followNewProject(chat);
  if (state.page === 'development') loadDevActivity();
  showContextUsage(turn.context);
  refreshEngine();
};
// AGRO ha creado y activado un proyecto: la interfaz pasa a él y la conversación en curso va con ella.
const followNewProject = async (chat) => {
  await loadWorkspaces();
  const bucket = activeProjectChatBucket();
  if (!bucket.items.includes(chat)) {
    chat.id = `traida-${Date.now()}`;
    bucket.items.unshift(chat);
  }
  bucket.active = chat.id;
  saveProjectChatStore();
  renderProjectChatUI(true);
  toast(`AGRO trabaja ahora en el proyecto «${state.workspace}»; la conversación sigue aquí.`);
};
const savedPermission = () => { try { return localStorage.getItem(permissionStorageKey) || 'ask'; } catch { return 'ask'; } };
const permissionSelect = (id) => {
  const select = document.createElement('select');
  select.id = id;
  select.className = 'permission-select';
  select.setAttribute('aria-label', 'Permisos de AGRO');
  Object.entries(permissionLabels).forEach(([value, label]) => select.add(new Option(label, value)));
  select.value = savedPermission();
  select.addEventListener('change', () => {
    try { localStorage.setItem(permissionStorageKey, select.value); } catch (error) { console.warn('No se pudo guardar el modo de permisos:', error); }
    $$('.permission-select').forEach((other) => { other.value = select.value; });
    toast('Permisos: ' + permissionLabels[select.value]);
  });
  return select;
};
$('#codeAiForm .ai-composer-foot')?.insertBefore(permissionSelect('permissionMode'), $('#codeAiForm button[type="submit"]'));
$('#devComposerTools')?.append(permissionSelect('devPermissionMode'));
const contextMeter = () => { const meter = document.createElement('span'); meter.className = 'context-meter'; meter.title = 'Contexto ocupado por esta conversación. Al 70 % AGRO la resume y guarda el resumen en el cerebro.'; return meter; };
$('#devComposerTools')?.append(contextMeter());
const stopButton = () => {
  const button = document.createElement('button');
  button.type = 'button'; button.className = 'text-btn stop-agro'; button.textContent = '■ Detener';
  button.title = 'Para a AGRO antes de su siguiente paso';
  button.addEventListener('click', async () => {
    const chat = activeProjectChat();
    if (!chat.agentSession || !pendingChats.has(chat)) return toast('AGRO no está trabajando ahora.', 'warn');
    try { await agentRequest('/api/agent/stop', { session: chat.agentSession }); toast('AGRO parará antes de su siguiente paso.', 'warn'); }
    catch (error) { toast(error.message, 'warn'); }
  });
  return button;
};
$('#devComposerTools')?.append(stopButton());
$('#codeAiForm .ai-composer-foot')?.insertBefore(stopButton(), $('#codeAiForm button[type="submit"]'));
$('#codeAiForm .ai-composer-foot')?.insertBefore(contextMeter(), $('#codeAiForm button[type="submit"]'));
const showContextUsage = (usage) => {
  if (!usage) return;
  const percent = Math.min(100, Math.round(usage.used / usage.limit * 100));
  $('#statusContext') && ($('#statusContext').textContent = `Contexto: ${Math.round(usage.used / 1000)}K de ${Math.round(usage.limit / 1000)}K tokens`);
  $$('.context-meter').forEach((meter) => { meter.textContent = `Contexto ${percent} % · ${Math.round(usage.used / 1000)}K de ${Math.round(usage.limit / 1000)}K`; meter.classList.toggle('warn', percent >= 60); });
};

// Imágenes pegadas o soltadas en el cuadro de mensaje: viajan con el siguiente mensaje.
const MAX_PASTED_IMAGES = 4;
const pastedImages = { code: [], development: [] };
const renderPastedImages = (where) => {
  const strip = $(where === 'development' ? '#devPastedImages' : '#codePastedImages'); if (!strip) return;
  strip.innerHTML = pastedImages[where].map((url, index) => `<span class="pasted-image"><img src="${safeText(safeImageUrl(url))}" alt="Imagen pegada ${index + 1}"><button type="button" data-unpaste="${index}" aria-label="Quitar imagen">×</button></span>`).join('');
  strip.classList.toggle('hidden', !pastedImages[where].length);
};
const addPastedFiles = (where, files) => {
  [...files].filter((file) => /^image\/(png|jpeg|webp|gif)$/.test(file.type)).forEach((file) => {
    if (pastedImages[where].length >= MAX_PASTED_IMAGES) return toast(`Como mucho ${MAX_PASTED_IMAGES} imágenes por mensaje.`, 'warn');
    if (file.size > 6_000_000) return toast('Esa imagen pasa de 6 MB.', 'warn');
    const reader = new FileReader();
    reader.onload = () => { pastedImages[where].push(reader.result); renderPastedImages(where); };
    reader.readAsDataURL(file);
  });
};
[['#codeAiPrompt', 'code'], ['#devMessage', 'development']].forEach(([selector, where]) => {
  const box = $(selector); if (!box) return;
  const strip = document.createElement('div');
  strip.id = where === 'development' ? 'devPastedImages' : 'codePastedImages';
  strip.className = 'pasted-images hidden';
  box.before(strip);
  strip.addEventListener('click', (event) => { const button = event.target.closest('[data-unpaste]'); if (!button) return; pastedImages[where].splice(Number(button.dataset.unpaste), 1); renderPastedImages(where); });
  box.addEventListener('paste', (event) => { const files = event.clipboardData?.files; if (files?.length) { event.preventDefault(); addPastedFiles(where, files); } });
  box.addEventListener('dragover', (event) => event.preventDefault());
  box.addEventListener('drop', (event) => { if (event.dataTransfer?.files?.length) { event.preventDefault(); addPastedFiles(where, event.dataTransfer.files); } });
});
// Mientras AGRO trabaja: qué hace ahora (pensar o usar una función) y cuántos pasos lleva.
const newSessionId = () => (crypto.randomUUID ? crypto.randomUUID() : `${Date.now()}${Math.random()}`).replace(/[^0-9a-f]/g, '').padEnd(32, '0').slice(0, 32);
const PC_CONTROL_TOOLS = new Set(['ver_pantalla', 'raton', 'teclado', 'ventana']);
// Progreso en vivo: una línea con lo que hace y, al pincharla, un desplegable con su razonamiento, sus pasos y los
// mensajes del usuario que esperan a su siguiente paso. Se refresca mientras trabaja.
const renderProgressDetail = (live) => {
  const thoughts = (live.thoughts || []).map((item) => `<div class="agro-thought"><small>${finiteNumber(item.at)} s</small>${item.reasoning ? `<p class="agro-reasoning">${safeText(item.reasoning)}</p>` : ''}${item.said ? `<p>${safeText(item.said)}</p>` : ''}</div>`).join('');
  const steps = (live.steps || []).map((step) => `<li class="${step.status === 'hecho' ? '' : 'warn'}"><b>${safeText(step.tool)}</b>${step.target ? ` · ${safeText(step.target)}` : ''}<small>${safeText(String(step.summary || '').slice(0, 300))}</small></li>`).join('');
  const notes = (live.notes || []).map((note) => `<li>${safeText(note)}</li>`).join('');
  return (thoughts ? `<div class="label-caps">RAZONAMIENTO</div>${thoughts}` : '<p class="muted">Aún no hay razonamiento de este turno.</p>')
    + (steps ? `<div class="label-caps">PASOS</div><ol class="agro-steps">${steps}</ol>` : '')
    + (notes ? `<div class="label-caps">TUS MENSAJES (los lee en su siguiente paso)</div><ul class="agro-notes">${notes}</ul>` : '');
};
const followProgress = (sessionId, development) => {
  const holders = [development ? '#chatMessages' : '#codeAiMessages'].map((selector) => $(selector)).filter(Boolean);
  let open = false;
  const badges = holders.map((holder) => {
    const badge = document.createElement('div');
    badge.className = 'agro-working';
    badge.innerHTML = '<button type="button" class="agro-working-head" aria-expanded="false">AGRO piensa…</button><div class="agro-working-detail hidden"></div>';
    badge.querySelector('.agro-working-head').addEventListener('click', () => {
      open = !open;
      badges.forEach((item) => { item.querySelector('.agro-working-detail').classList.toggle('hidden', !open); item.querySelector('.agro-working-head').setAttribute('aria-expanded', String(open)); });
      tick(true);
    });
    holder.append(badge); holder.scrollTop = holder.scrollHeight; return badge;
  });
  let timer = 0;
  let stopped = false;
  const tick = async (once = false) => {
    try {
      const live = await callApi(`/api/agent/progress?session=${encodeURIComponent(sessionId)}`);
      if (stopped) return;
      const doing = live.state === 'funcion' ? `usa ${live.tool}${live.target ? ` · ${live.target}` : ''}` : 'piensa';
      const usingPC = PC_CONTROL_TOOLS.has(live.tool);
      agroMood(live.state === 'funcion' ? (usingPC ? 'controlling' : 'working') : 'thinking', { base: true });
      const count = live.steps.length ? ` · ${live.steps.length} ${live.steps.length === 1 ? 'paso hecho' : 'pasos hechos'}` : '';
      const controlling = PC_CONTROL_TOOLS.has(live.tool) || live.steps.some((step) => PC_CONTROL_TOOLS.has(step.tool));
      badges.forEach((badge) => {
        const head = badge.querySelector('.agro-working-head');
        head.textContent = `AGRO ${doing}…${count} · ${live.seconds} s ${open ? '▾' : '▸ ver razonamiento'}`;
        badge.classList.toggle('controlling', controlling);
        if (controlling) head.textContent += ' · Está usando tu PC: para frenarlo, lleva el ratón a la esquina superior izquierda o pulsa ■ Detener.';
        if (open) {
          const detail = badge.querySelector('.agro-working-detail');
          const atBottom = detail.scrollTop + detail.clientHeight >= detail.scrollHeight - 8;
          detail.innerHTML = renderProgressDetail(live);
          if (atBottom) detail.scrollTop = detail.scrollHeight;
        }
      });
    } catch (error) { /* sin progreso no pasa nada: la respuesta llega igual */ }
    if (!once && !stopped) timer = window.setTimeout(tick, 900);
  };
  timer = window.setTimeout(tick, 600);
  return () => { stopped = true; window.clearTimeout(timer); badges.forEach((badge) => badge.remove()); };
};

// Escribir a AGRO mientras trabaja: el mensaje no se rechaza, lo lee en su siguiente paso y te contesta.
const sendWhileWorking = async (chat, value, development) => {
  appendAIMsg('user', value, 'Mientras trabaja');
  if (development) appendMessage('Tú', value, true);
  $(development ? '#devMessage' : '#codeAiPrompt').value = '';
  try {
    const turn = await agentRequest('/api/agent/message', { session: chat.agentSession, text: value, mode: permissionMode() });
    if (turn.queued) toast('AGRO lo leerá en su siguiente paso y te contestará.');
    else showAgentTurn(chat, turn, development);       // terminó justo antes: ha sido un turno normal
  } catch (error) { toast(error.message, 'warn'); }
};

const sendAIPrompt = async (prompt, development = false) => {
  const value = String(prompt || '').trim();
  if (!value) return toast('Escribe una pregunta para el asistente.', 'warn');
  const workspace = state.workspace;
  const chat = activeProjectChat();
  if (pendingChats.has(chat)) return chat.agentSession ? sendWhileWorking(chat, value, development) : toast('AGRO está empezando; escribe de nuevo en un momento.', 'warn');
  if (chat.pendingPermission) return askPermission(chat, chat.pendingPermission, development);
  pendingChats.add(chat);
  agroMood('hear', { text: value, who: 'usuario' });
  agroMood('thinking', { base: true });
  appendAIMsg('user', value, 'Proyecto · ' + workspace);
  if (development) appendMessage('Tú', value, true);
  $(development ? '#devMessage' : '#codeAiPrompt').value = '';
  const messages = chat.messages;
  try {
    const text = !development && activeCodeFile ? `${value}\n\n[Archivo abierto en el editor: ${activeCodeFile}]` : value;
    const where = development ? 'development' : 'code';
    const images = pastedImages[where].splice(0);
    renderPastedImages(where);
    chat.agentSession = chat.agentSession || newSessionId();
    const stopProgress = followProgress(chat.agentSession, development);
    let turn;
    try { turn = await agentRequest('/api/agent/message', { session: chat.agentSession, text, mode: permissionMode(), images }); }
    finally { stopProgress(); }
    if (chat.messages !== messages) return;
    showAgentTurn(chat, turn, development);
  } catch (error) {
    if (state.workspace === workspace) toast(error.message, 'warn');
  } finally {
    pendingChats.delete(chat);
    if (!pendingChats.size) agroMood('idle', { base: true });
  }
};

$('#codeSource')?.addEventListener('input', () => {
  codeFileContents[activeCodeFile] = $('#codeSource').value;
  dirtyCodeFiles.add(activeCodeFile);
  updateCodeDecorations();
  renderCodeTabs();
});
$('#codeSource')?.addEventListener('scroll', updateCodeDecorations);
$('#codeSource')?.addEventListener('click', updateCodeDecorations);
$('#codeSource')?.addEventListener('keyup', updateCodeDecorations);
$('#codeTree')?.addEventListener('click', (event) => {
  const file = event.target.closest('[data-code-file]');
  const folder = event.target.closest('[data-code-dir]');
  if (file) openCodeFile(file.dataset.codeFile);
  if (folder) { const path = folder.dataset.codeDir; codeTreeOpen.has(path) ? codeTreeOpen.delete(path) : codeTreeOpen.add(path); renderCodeTree(); }
});
$('#codeEditorTabs')?.addEventListener('click', (event) => {
  const close = event.target.closest('[data-close-code-tab]');
  if (close) {
    event.stopPropagation();
    const path = close.dataset.closeCodeTab;
    if (dirtyCodeFiles.has(path) && !confirm(`«${fileBaseName(path)}» tiene cambios sin guardar. ¿Cerrar de todos modos?`)) return;
    openedCodeTabs = openedCodeTabs.filter((item) => item !== path);
    dirtyCodeFiles.delete(path);
    delete codeFileContents[path];
    if (!openedCodeTabs.length) { activeCodeFile = ''; $('#codeSource').value = ''; $('#codeBreadcrumbFile').textContent = 'Ningún archivo abierto'; $('#codeBreadcrumbDir').textContent = ''; updateCodeDecorations(); renderCodeTabs(); }
    else if (activeCodeFile === path) renderCodeFile(openedCodeTabs[openedCodeTabs.length - 1]); else renderCodeTabs();
    return;
  }
  const tab = event.target.closest('[data-code-file]');
  if (tab) openCodeFile(tab.dataset.codeFile);
});
$('#codeFileSearch')?.addEventListener('input', () => renderCodeTree());
$('#codeAiForm')?.addEventListener('submit', (event) => { event.preventDefault(); sendAIPrompt($('#codeAiPrompt').value); });
// Intro envía; Mayús+Intro hace un salto de línea (y no se envía a mitad de escribir con acentos o IME).
[['#devMessage', '#devComposer'], ['#codeAiPrompt', '#codeAiForm']].forEach(([field, form]) => {
  $(field)?.addEventListener('keydown', (event) => {
    if (event.key !== 'Enter' || event.shiftKey || event.isComposing || event.ctrlKey || event.metaKey) return;
    event.preventDefault();
    $(form)?.requestSubmit();
  });
});
// Los botones [data-ai-prompt] los atiende el escuchador general de clics (más abajo): uno solo, o se enviaría dos veces.
$$('[data-ai-tab]').forEach((button) => button.addEventListener('click', () => {
  $$('[data-ai-tab]').forEach((tab) => tab.classList.toggle('active', tab === button));
  $$('[data-ai-pane]').forEach((pane) => pane.classList.toggle('hidden', pane.dataset.aiPane !== button.dataset.aiTab));
  if (button.dataset.aiTab === 'changes') {
    callApi('/api/project/changes').then((changes) => {
      $('#aiDockChangesStatus').textContent = changes.error || changes.status || 'Sin cambios.';
      $('#aiDockDiff').textContent = changes.diff || '';
    }).catch((error) => { $('#aiDockChangesStatus').textContent = error.message; });
  }
}));
const showCodeRail = (mode) => {
  const dynamic = $('#codeSideDynamic');
  const tree = $('#codeTree');
  const search = $('.code-search-field');
  if (!dynamic || !tree) return;
  const labels = { explorer: 'EXPLORADOR', search: 'BÚSQUEDA GLOBAL', git: 'CONTROL DE CÓDIGO FUENTE', outline: 'ESTRUCTURA DEL ARCHIVO', settings: 'AJUSTES DEL EDITOR' };
  $('#codeExplorerTitle').textContent = mode === 'explorer' ? state.workspace : labels[mode] || state.workspace;
  const showDynamic = mode !== 'explorer';
  dynamic.classList.toggle('hidden', !showDynamic);
  tree.classList.toggle('hidden', showDynamic);
  if (search) search.classList.toggle('hidden', mode !== 'explorer');
  if (!showDynamic) return;
  if (mode === 'search') {
    dynamic.innerHTML = `<h4>Buscar en el proyecto</h4><label class="dynamic-search"><span>⌕</span><input id="projectSearchInput" placeholder="Texto que buscar…"><kbd>↵</kbd></label><div id="projectSearchResults"></div>`;
    $('#projectSearchInput')?.focus();
  } else if (mode === 'git') {
    dynamic.innerHTML = '<h4>Cambios del proyecto</h4><pre class="git-status" id="codeGitStatus">Leyendo git…</pre>';
    callApi('/api/project/changes').then((changes) => { $('#codeGitStatus').textContent = changes.error || changes.status || 'Sin cambios.'; })
      .catch((error) => { $('#codeGitStatus').textContent = error.message; });
  } else if (mode === 'outline') {
    const source = codeFileContents[activeCodeFile] || '';
    const pattern = /\b(?:export\s+)?(?:default\s+)?(?:async\s+)?(class|interface|type|function|const|enum)\s+([A-Za-z_$][\w$]*)/g;
    const symbols = [...source.matchAll(pattern)].map((match) => ({ kind: match[1], name: match[2], line: source.slice(0, match.index).split('\n').length }));
    dynamic.innerHTML = `<h4>${safeText(fileBaseName(activeCodeFile))}</h4><div class="dynamic-meta">${symbols.length} símbolos detectados</div>${symbols.length ? symbols.map((item) => `<button class="dynamic-row" data-outline-line="${item.line}"><span class="outline-kind">${safeText(item.kind.slice(0,2).toUpperCase())}</span><span>${safeText(item.name)}</span><em>${item.line}</em></button>`).join('') : '<p class="muted">No se han detectado símbolos en este archivo.</p>'}`;
  } else if (mode === 'settings') {
    dynamic.innerHTML = `<h4>Preferencias del editor</h4><div class="field"><label>Tamaño de fuente</label><div class="settings-inline"><button class="btn small" data-sidebar-action="font-down">A−</button><b>${codeFontSize}px</b><button class="btn small" data-sidebar-action="font-up">A+</button></div></div><label class="settings-check"><input type="checkbox" id="codeWrapToggle"> Ajuste de línea</label><p class="muted">Duran mientras AGRO esté abierto.</p>`;
  }
};
let projectSearchTimer = 0;
const renderProjectSearch = (query) => {
  const target = $('#projectSearchResults');
  if (!target) return;
  window.clearTimeout(projectSearchTimer);
  if (query.trim().length < 2) { target.innerHTML = '<p class="muted">Escribe al menos 2 caracteres.</p>'; return; }
  projectSearchTimer = window.setTimeout(async () => {
    try {
      const { hits } = await callApi(`/api/project/search?q=${encodeURIComponent(query.trim())}`);
      target.innerHTML = hits.length ? `<div class="dynamic-meta">${hits.length} coincidencia(s)</div>${hits.map((hit) => `<button class="search-hit" data-open-code="${safeText(hit.path)}" data-search-line="${hit.line}"><b>${safeText(hit.path)}:${hit.line}</b><small>${safeText(hit.text)}</small></button>`).join('')}` : '<p class="muted">Sin coincidencias.</p>';
    } catch (error) { target.innerHTML = `<p class="muted">${safeText(error.message)}</p>`; }
  }, 250);
};
$$('[data-code-rail]').forEach((button) => button.addEventListener('click', () => {
  $$('[data-code-rail]').forEach((item) => item.classList.toggle('active', item === button));
  showCodeRail(button.dataset.codeRail);
}));
$('#codeSideDynamic')?.addEventListener('input', (event) => {
  if (event.target.id === 'projectSearchInput') renderProjectSearch(event.target.value);
});
$('#codeSideDynamic')?.addEventListener('click', async (event) => {
  const open = event.target.closest('[data-open-code]');
  if (open) {
    await openCodeFile(open.dataset.openCode);
    if (open.dataset.searchLine) {
      const line = Number(open.dataset.searchLine);
      const editor = $('#codeSource');
      const index = editor.value.split('\n').slice(0, line - 1).join('\n').length + (line > 1 ? 1 : 0);
      editor.focus(); editor.setSelectionRange(index, index); editor.scrollTop = Math.max(0, (line - 3) * 22); updateCodeDecorations();
    }
    return;
  }
  const outline = event.target.closest('[data-outline-line]');
  if (outline) {
    const line = Number(outline.dataset.outlineLine);
    const editor = $('#codeSource');
    const index = editor.value.split('\n').slice(0, line - 1).join('\n').length + (line > 1 ? 1 : 0);
    editor.focus(); editor.setSelectionRange(index, index); editor.scrollTop = Math.max(0, (line - 3) * 22); updateCodeDecorations();
    return;
  }
  const action = event.target.closest('[data-sidebar-action]')?.dataset.sidebarAction;
  if (action === 'font-up') { codeActions['font-up'](); showCodeRail('settings'); }
  if (action === 'font-down') { codeActions['font-down'](); showCodeRail('settings'); }
});
$('#codeSideDynamic')?.addEventListener('change', (event) => {
  if (event.target.id === 'codeWrapToggle') $('#codeSource').classList.toggle('word-wrap', event.target.checked), $('#codeHighlight').classList.toggle('word-wrap', event.target.checked);
});
const renderCodeCommands = async () => {
  const content = $('#codeBottomContent'); if (!content) return;
  try {
    const { entries } = await callApi('/api/agent/audit');
    const commands = entries.filter((entry) => entry.function === 'run_command');
    content.innerHTML = commands.length
      ? commands.map((entry) => `<div class="terminal-line"><span class="terminal-prompt">${safeText(entry.at.slice(11, 16))}</span> ${safeText(entry.target)}</div><div class="terminal-line muted-terminal">${safeText(entry.result)}</div>`).join('')
      : '<div class="terminal-line muted-terminal">AGRO no ha ejecutado ninguna orden todavía.</div>';
  } catch (error) { content.innerHTML = `<div class="terminal-line muted-terminal">${safeText(error.message)}</div>`; }
};
$$('[data-bottom-tab]').forEach((button) => button.addEventListener('click', renderCodeCommands));
$('#codeMinimap')?.addEventListener('click', (event) => {
  const canvas = event.currentTarget;
  const rect = canvas.getBoundingClientRect();
  const ratio = Math.max(0, Math.min(1, (event.clientY - rect.top) / rect.height));
  const source = $('#codeSource');
  source.scrollTop = ratio * Math.max(0, source.scrollHeight - source.clientHeight);
  updateCodeDecorations();
});
$('#codeSource')?.addEventListener('keydown', (event) => {
  const editor = event.currentTarget;
  if (event.key === 'Tab') {
    event.preventDefault();
    const start = editor.selectionStart, end = editor.selectionEnd;
    editor.setRangeText('  ', start, end, 'end');
    editor.dispatchEvent(new Event('input'));
  }
  if ((event.ctrlKey || event.metaKey) && event.key === '/') {
    event.preventDefault();
    const start = editor.selectionStart;
    const lineStart = editor.value.lastIndexOf('\n', start - 1) + 1;
    editor.setRangeText('// ', lineStart, lineStart, 'start');
    editor.dispatchEvent(new Event('input'));
  }
});

const codeActions = {
  save: async () => {
    if (!activeCodeFile) return toast('No hay ningún archivo abierto.', 'warn');
    try {
      await callApi('/api/project/save', { path: activeCodeFile, text: codeFileContents[activeCodeFile] });
      dirtyCodeFiles.delete(activeCodeFile); renderCodeTabs();
      toast(`${fileBaseName(activeCodeFile)} guardado.`);
    } catch (error) { toast(error.message, 'warn'); }
  },
  'font-up': () => { codeFontSize = Math.min(19, codeFontSize + 1); $('#codeSource').style.fontSize = `${codeFontSize}px`; $('#codeHighlight').style.fontSize = `${codeFontSize}px`; },
  'font-down': () => { codeFontSize = Math.max(10, codeFontSize - 1); $('#codeSource').style.fontSize = `${codeFontSize}px`; $('#codeHighlight').style.fontSize = `${codeFontSize}px`; },
  format: () => { const editor = $('#codeSource'); editor.value = editor.value.split('\n').map((line) => line.replace(/[\t ]+$/g, '')).join('\n'); editor.dispatchEvent(new Event('input')); toast('Espacios al final de las líneas eliminados.'); },
  find: () => { showModal({ title: 'Buscar en archivo', body: '<div class="field"><label>Texto a buscar</label><input id="codeFindQuery" placeholder="Nombre de función, símbolo o texto…"></div><p class="modal-body-copy">La búsqueda se limita al archivo abierto.</p>', confirm: 'Buscar', onConfirm: () => { const q = $('#codeFindQuery').value; const editor = $('#codeSource'); const at = editor.value.toLowerCase().indexOf(q.toLowerCase()); closeModal(); if (at >= 0) { editor.focus(); editor.setSelectionRange(at, at + q.length); updateCodeDecorations(); toast(`Coincidencia encontrada en ${fileBaseName(activeCodeFile)}.`); } else toast('No se han encontrado coincidencias.', 'warn'); } }); },
  'toggle-bottom': () => { bottomPanelOpen = !bottomPanelOpen; $('#codeBottomPanel').classList.toggle('collapsed', !bottomPanelOpen); },
  'word-wrap': () => { const enabled = $('#codeSource').classList.toggle('word-wrap'); $('#codeHighlight').classList.toggle('word-wrap', enabled); toast(enabled ? 'Ajuste de línea activado.' : 'Ajuste de línea desactivado.'); },
  'ai-clear': () => clearProjectChat(),
  'new-file': () => showModal({ title: 'Nuevo archivo', body: '<div class="field"><label>Ruta dentro del proyecto</label><input id="newCodePath" placeholder="carpeta/archivo.py"></div>', confirm: 'Crear', onConfirm: async () => {
    const path = $('#newCodePath').value.trim().replaceAll('\\', '/');
    if (!path) return toast('Escribe la ruta del archivo.', 'warn');
    try {
      await callApi('/api/project/save', { path, text: '', create: true });
      closeModal(); devTreeCache.clear(); renderCodeTree(); openCodeFile(path);
    } catch (error) { toast(error.message, 'warn'); }
  } }),
  'refresh-tree': () => { devTreeCache.clear(); renderCodeTree(); },
};
document.addEventListener('click', (event) => {
  const button = event.target.closest('[data-code-action]');
  if (button && codeActions[button.dataset.codeAction]) codeActions[button.dataset.codeAction]();
  const prompt = trustedTarget(event, '[data-ai-prompt]');
  if (prompt) sendAIPrompt(prompt.dataset.aiPrompt);
});
// Resizable AI dock: preserves the VS Code-like workbench layout while keeping the assistant visible.
const codeWorkbench = $('#codeWorkbench');
const codeAiResizer = $('#codeAiResizer');
let aiDockResize = null;
codeAiResizer?.addEventListener('pointerdown', (event) => {
  if (window.innerWidth <= 1020 || !codeWorkbench) return;
  event.preventDefault();
  const dockWidth = $('#codeAiDock')?.getBoundingClientRect().width || 326;
  const columns = getComputedStyle(codeWorkbench).gridTemplateColumns.split(' ');
  aiDockResize = { startX: event.clientX, startWidth: dockWidth, first: columns[0] || '42px', second: columns[1] || '224px' };
  codeAiResizer.classList.add('dragging');
  document.body.classList.add('resizing-code-dock');
  codeAiResizer.setPointerCapture?.(event.pointerId);
});
codeAiResizer?.addEventListener('pointermove', (event) => {
  if (!aiDockResize || !codeWorkbench) return;
  const width = Math.max(270, Math.min(520, aiDockResize.startWidth + aiDockResize.startX - event.clientX));
  codeWorkbench.style.setProperty('grid-template-columns', `${aiDockResize.first} ${aiDockResize.second} minmax(300px, 1fr) 6px ${width}px`, 'important');
});
const finishAiDockResize = () => {
  if (!aiDockResize) return;
  aiDockResize = null; codeAiResizer?.classList.remove('dragging'); document.body.classList.remove('resizing-code-dock');
};
codeAiResizer?.addEventListener('pointerup', finishAiDockResize);
codeAiResizer?.addEventListener('pointercancel', finishAiDockResize);
codeAiResizer?.addEventListener('keydown', (event) => {
  if (!codeWorkbench || window.innerWidth <= 1020 || !['ArrowLeft','ArrowRight'].includes(event.key)) return;
  event.preventDefault();
  const columns = getComputedStyle(codeWorkbench).gridTemplateColumns.split(' ');
  const current = $('#codeAiDock')?.getBoundingClientRect().width || 326;
  const next = Math.max(270, Math.min(520, current + (event.key === 'ArrowLeft' ? 20 : -20)));
  codeWorkbench.style.setProperty('grid-template-columns', `${columns[0]} ${columns[1]} minmax(300px, 1fr) 6px ${next}px`, 'important');
});

document.addEventListener('keydown', (event) => {
  if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === 's' && state.page === 'code') { event.preventDefault(); codeActions.save(); }
  if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === 'p' && state.page === 'code') { event.preventDefault(); showCodeRail('explorer'); $('#codeFileSearch').focus(); }
  if ((event.ctrlKey || event.metaKey) && event.shiftKey && event.key.toLowerCase() === 'f' && state.page === 'code') { event.preventDefault(); $('[data-code-rail="search"]')?.click(); }
  if ((event.ctrlKey || event.metaKey) && event.key === '`' && state.page === 'code') { event.preventDefault(); codeActions['toggle-bottom'](); }
  if ((event.ctrlKey || event.metaKey) && event.key === 'Enter' && state.page === 'code') { event.preventDefault(); $('#codeAiForm')?.requestSubmit(); }
});
