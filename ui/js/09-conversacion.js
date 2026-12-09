/* AGRO · Conversación de desarrollo y controles de AGRO.
 * Script clásico: comparte el ámbito global con los demás de ui/js, que se cargan en orden desde index.html. */
'use strict';

// ---------------------------------------------------------------------------
// 5. Development chat and agent controls
// ---------------------------------------------------------------------------
const appendMessage = (author, text, user = false) => {
  const messages = $('#chatMessages');
  const article = document.createElement('article');
  article.className = `message ${user ? 'user' : ''}`;
  const avatar = document.createElement('span');
  avatar.className = `agent-avatar ${user ? 'user-avatar' : ''}`;
  avatar.textContent = user ? 'P' : 'A';
  if (!user) avatar.dataset.agroAvatar = 'message';
  $('#devChatEmpty')?.remove();
  const content = document.createElement('div');
  const meta = document.createElement('div');
  meta.className = 'message-meta';
  const name = document.createElement('b'); name.textContent = author;
  const time = document.createElement('time'); time.textContent = new Date().toLocaleTimeString('es-ES', { hour: '2-digit', minute: '2-digit' });
  meta.append(name, time);
  const bubble = document.createElement('div');
  bubble.className = `bubble rich-text ${user ? 'user-bubble' : ''}`;
  if (user) bubble.textContent = text; else { bubble.innerHTML = renderRichText(text); meta.append(speakButton(text)); }
  content.append(meta, bubble);
  article.append(avatar, content);
  messages.append(article);
  messages.scrollTop = messages.scrollHeight;
};

$('#devComposer')?.addEventListener('submit', (event) => {
  event.preventDefault();
  const input = $('#devMessage');
  const message = input.value.trim();
  if (!message) return;
  sendAIPrompt(message, true);
});
$('#heroPromptForm')?.addEventListener('submit', (event) => {
  event.preventDefault();
  const value = $('#heroPrompt').value.trim();
  if (!value) return;
  $('#devMessage').value = value;
  showPage('development');
  $('#devComposer').requestSubmit();
});

const devTreeOpen = new Set();
const devTreeCache = new Map();
const fetchTree = async (path) => {
  if (!devTreeCache.has(path)) devTreeCache.set(path, await callApi(`/api/project/tree?path=${encodeURIComponent(path)}`));
  return devTreeCache.get(path);
};
const devTreeRows = async (path, depth) => {
  const filter = ($('#devTreeFilter')?.value || '').trim().toLowerCase();
  const { entries } = await fetchTree(path);
  const rows = [];
  for (const entry of entries) {
    if (depth === 0 && filter && !entry.name.toLowerCase().includes(filter)) continue;
    const indent = `style="padding-left:${8 + depth * 14}px"`;
    if (entry.dir) {
      const open = devTreeOpen.has(entry.path);
      rows.push(`<button class="tree-file tree-dir" data-dev-dir="${safeText(entry.path)}" ${indent}>${open ? '⌄' : '▸'} <b>${safeText(entry.name)}</b></button>`);
      if (open) rows.push(...await devTreeRows(entry.path, depth + 1));
    } else {
      rows.push(`<button class="tree-file" data-dev-file="${safeText(entry.path)}" ${indent}>▤ ${safeText(entry.name)}</button>`);
    }
  }
  return rows;
};
const renderDevTree = async () => {
  const tree = $('#devTree'); if (!tree) return;
  try {
    const rows = await devTreeRows('.', 0);
    tree.innerHTML = rows.join('') || '<p class="muted">Carpeta vacía.</p>';
  } catch (error) { tree.innerHTML = `<p class="muted">${safeText(error.message)}</p>`; }
};
const previewProjectFile = async (path) => {
  try {
    const file = await callApi(`/api/project/file?path=${encodeURIComponent(path)}`);
    showModal({ title: file.path, body: `<pre class="file-preview">${safeText(file.text)}</pre>` });
  } catch (error) { toast(error.message, 'warn'); }
};
const loadDevChanges = async () => {
  try {
    const changes = await callApi('/api/project/changes');
    $('#devChangesStatus').textContent = changes.error || changes.status.split('\n')[0] || 'Sin cambios';
    $('#devDiff').textContent = changes.diff || 'No hay cambios sin confirmar.';
  } catch (error) { $('#devDiff').textContent = error.message; }
};
const decisionLabels = { libre: 'sin preguntar', aprobada: 'aprobada', denegada: 'denegada', bloqueada: 'bloqueada' };
const loadDevActivity = async () => {
  try {
    const { entries } = await callApi('/api/agent/audit');
    const activity = $('#devActivity');
    activity.innerHTML = entries.length ? entries.slice(0, 40).map((entry) =>
      `<div><time>${safeText(entry.at.slice(11, 16))}</time><p><b>${safeText(entry.function)}</b> ${safeText(entry.target)}<br><small>${safeText(decisionLabels[entry.decision] || entry.decision)}</small></p></div>`).join('')
      : '<p class="muted">AGRO todavía no ha usado ninguna función en este proyecto.</p>';
    const commands = entries.filter((entry) => entry.function === 'run_command');
    $('#devCommands').textContent = commands.length
      ? commands.map((entry) => `[${entry.at}] ${entry.target}\n${entry.result}`).join('\n\n')
      : 'AGRO no ha ejecutado ninguna orden todavía.';
  } catch (error) { $('#devActivity').innerHTML = `<p class="muted">${safeText(error.message)}</p>`; }
};
const devChatEmptyHTML = $('#devChatEmpty')?.outerHTML || '';
const renderDevChat = () => {
  const container = $('#chatMessages'); if (!container) return;
  container.innerHTML = devChatEmptyHTML;
  activeProjectChat().messages.filter((message) => !String(message.meta || '').startsWith('Función'))
    .forEach((message) => appendMessage(message.role === 'user' ? 'Tú' : 'AGRO', message.text, message.role === 'user'));
};
const refreshDevelopment = () => {
  devTreeCache.clear();
  const profile = currentWorkspaceProfile();
  $('#devBranchLabel').textContent = profile.branch || 'sin git';
  $('#devRoot').textContent = profile.repo || '—';
  $('#devBrainPages').textContent = `${Math.max(0, memoryNodes.length - 1)} páginas`;
  renderDevTree(); loadDevActivity(); renderDevChat();
  if (state.devTab === 'changes') loadDevChanges();
};
$('#devTree')?.addEventListener('click', (event) => {
  const dir = event.target.closest('[data-dev-dir]');
  const file = event.target.closest('[data-dev-file]');
  if (dir) { const path = dir.dataset.devDir; devTreeOpen.has(path) ? devTreeOpen.delete(path) : devTreeOpen.add(path); renderDevTree(); }
  if (file) previewProjectFile(file.dataset.devFile);
});
$('#devTreeFilter')?.addEventListener('input', renderDevTree);

$$('[data-dev-tab]').forEach((button) => button.addEventListener('click', () => {
  state.devTab = button.dataset.devTab;
  $$('[data-dev-tab]').forEach((tab) => tab.classList.toggle('active', tab === button));
  $('#devChatPanel').classList.toggle('hidden', state.devTab !== 'chat');
  $('#devChangesPanel').classList.toggle('hidden', state.devTab !== 'changes');
  $('#devTerminalPanel').classList.toggle('hidden', state.devTab !== 'terminal');
  if (state.devTab === 'changes') loadDevChanges();
  if (state.devTab === 'terminal') loadDevActivity();
}));
