/* AGRO · Inicio: calendario, notas y pizarra.
 * Script clásico: comparte el ámbito global con los demás de ui/js, que se cargan en orden desde index.html. */
'use strict';

// ---------------------------------------------------------------------------
// 8.8 Calendar home and reusable visual board (front-end prototype)
// ---------------------------------------------------------------------------
const calendarState = {
  cursor: new Date(),
  selected: new Date(),
  view: 'month',
  events: []
};
const dayKey = (date) => `${date.getFullYear()}-${String(date.getMonth()+1).padStart(2,'0')}-${String(date.getDate()).padStart(2,'0')}`;

const formatDateLong = (date) => date.toLocaleDateString('es-ES', { weekday:'long', day:'numeric', month:'long', year:'numeric' });
const sameDate = (a,b) => dayKey(a) === dayKey(b);
const startOfWeek = (date) => { const d = new Date(date); d.setHours(0,0,0,0); d.setDate(d.getDate() - ((d.getDay()+6)%7)); return d; };
const renderAgendaEvents = () => {
  const selected = calendarState.selected;
  const events = calendarState.events.filter((item) => sameDate(item.date, selected)).sort((a,b) => a.date-b.date);
  $('#agendaSelectedDate') && ($('#agendaSelectedDate').textContent = selected.toLocaleDateString('es-ES',{weekday:'long',day:'numeric',month:'long'}));
  $('#agendaDayNumber') && ($('#agendaDayNumber').textContent = selected.getDate());
  const target = $('#agendaEvents');
  if (!target) return;
  target.innerHTML = events.length ? events.map((item) => `<div class="agenda-event ${safeText(item.type)}"><time>${item.date.toLocaleTimeString('es-ES',{hour:'2-digit',minute:'2-digit'})}</time><i class="agenda-event-line"></i><div><b>${safeText(item.title)}</b><small>${safeText(item.detail)}</small></div></div>`).join('') : '<div class="agenda-empty">No hay eventos programados. Es un buen momento para avanzar sin interrupciones.</div>';
};
const renderCalendar = () => {
  const grid = $('#calendarGrid');
  if (!grid) return;
  const cursor = calendarState.cursor;
  $('#calendarMonthLabel').textContent = cursor.toLocaleDateString('es-ES',{month:'long',year:'numeric'}).replace(/^./, (c) => c.toUpperCase());
  const today = new Date();
  $('#homeTodayLabel') && ($('#homeTodayLabel').textContent = today.toLocaleDateString('es-ES',{weekday:'short',day:'numeric',month:'short'}));
  $$('[data-calendar-view]').forEach((button) => button.classList.toggle('active', button.dataset.calendarView === calendarState.view));
  if (calendarState.view === 'agenda') {
    grid.className = 'calendar-agenda-view';
    const from = new Date(calendarState.selected); from.setHours(0,0,0,0);
    const to = new Date(from); to.setDate(to.getDate()+13);
    const events = calendarState.events.filter((item) => item.date >= from && item.date < to).sort((a,b)=>a.date-b.date);
    grid.innerHTML = events.length ? events.map((item) => `<button class="calendar-agenda-row" data-calendar-date="${dayKey(item.date)}"><time>${item.date.toLocaleDateString('es-ES',{weekday:'short',day:'numeric',month:'short'})} · ${item.date.toLocaleTimeString('es-ES',{hour:'2-digit',minute:'2-digit'})}</time><span><b>${safeText(item.title)}</b><small>${safeText(item.detail)}</small></span><i class="cal-dot ${safeText(item.type)}"></i></button>`).join('') : '<div class="agenda-empty">No hay eventos en los próximos 14 días.</div>';
    renderAgendaEvents(); return;
  }
  grid.className = `calendar-grid ${calendarState.view === 'week' ? 'week-view' : ''}`;
  const start = calendarState.view === 'week' ? startOfWeek(calendarState.selected) : (() => { const first = new Date(cursor.getFullYear(),cursor.getMonth(),1); const d = new Date(first); d.setDate(1-((first.getDay()+6)%7)); return d; })();
  const count = calendarState.view === 'week' ? 7 : 42;
  const fragment = document.createDocumentFragment();
  for (let index=0; index<count; index++) {
    const date = new Date(start); date.setDate(start.getDate()+index);
    const events = calendarState.events.filter((item) => sameDate(item.date,date)).sort((a,b)=>a.date-b.date);
    const day = document.createElement('button');
    day.type = 'button'; day.className = `calendar-day ${date.getMonth() !== cursor.getMonth() && calendarState.view === 'month' ? 'outside' : ''} ${sameDate(date,today) ? 'today' : ''} ${sameDate(date,calendarState.selected) ? 'selected' : ''}`;
    day.dataset.calendarDate = dayKey(date); day.setAttribute('role','gridcell');
    day.innerHTML = `<span class="day-number">${date.getDate()}</span>${events.slice(0,calendarState.view==='week'?8:2).map((item)=>`<span class="calendar-event-pill ${safeText(item.type)}">${calendarState.view==='week'?item.date.toLocaleTimeString('es-ES',{hour:'2-digit',minute:'2-digit'})+' · ':''}${safeText(item.title)}</span>`).join('')}${events.length>(calendarState.view==='week'?8:2)?`<span class="calendar-more">+${events.length-(calendarState.view==='week'?8:2)} más</span>`:''}`;
    fragment.append(day);
  }
  grid.replaceChildren(fragment);
  renderAgendaEvents();
};
const addCalendarEvent = () => showModal({
  title:'Añadir evento al calendario',
  body:`<div class="field"><label for="calEventTitle">Título del evento</label><input id="calEventTitle" maxlength="90" placeholder="Ej. Revisar arquitectura de memoria"></div><div class="field"><label for="calEventDate">Fecha</label><input id="calEventDate" type="date" value="${dayKey(calendarState.selected)}"></div><div class="field"><label for="calEventTime">Hora</label><input id="calEventTime" type="time" value="10:00"></div><div class="field"><label for="calEventDetail">Proyecto o descripción</label><input id="calEventDetail" maxlength="120" placeholder="Ej. Sistema ERP · Arquitectura"></div><div class="field"><label for="calEventType">Categoría</label><select id="calEventType"><option value="blue">Desarrollo</option><option value="violet">Revisión</option><option value="green">Entrega</option><option value="amber">Personal</option></select></div>`,
  confirm:'Crear evento',
  onConfirm:() => {
    const title=$('#calEventTitle').value.trim(), dateValue=$('#calEventDate').value, timeValue=$('#calEventTime').value;
    if(!title || !dateValue) return toast('Indica un título y una fecha.','warn');
    const [year,month,day]=dateValue.split('-').map(Number), [hour,minute]=timeValue.split(':').map(Number);
    const date=new Date(year,month-1,day,hour||0,minute||0);
    calendarState.events.push({id:`ev-${Date.now()}`,date,title,detail:$('#calEventDetail').value.trim()||state.workspace,type:$('#calEventType').value});
    calendarState.selected=date; calendarState.cursor=new Date(date.getFullYear(),date.getMonth(),1); closeModal(); renderCalendar(); toast('Evento añadido.');
  }
});

const loadLocalJSON = (key,fallback) => { try { const value=JSON.parse(localStorage.getItem(key)||'null'); return value ?? fallback; } catch { return fallback; } };
const homeNotesKey = (workspace = state.workspace) => `agro-home-postits-v21-${encodeURIComponent(workspace)}`;
let homeNotes = loadLocalJSON(homeNotesKey(), []);
const persistHomeNotes = () => { try { localStorage.setItem(homeNotesKey(),JSON.stringify(homeNotes)); } catch(error) { console.warn('No se pudieron guardar las notas:',error); } };
const renderHomeNotes = () => {
  const stack=$('#homePostitStack'); if(!stack) return;
  stack.innerHTML=homeNotes.slice(0,4).map(note=>`<button class="home-postit ${safeText(note.color)} ${note.done?'done':''}" data-home-note="${safeText(note.id)}" title="Abrir nota"><b>${safeText(note.title)}</b><small>${safeText(note.text)}</small><span class="home-postit-check">${note.done?'✓':'○'}</span></button>`).join('');
  if(!homeNotes.length) stack.innerHTML='<div class="agenda-empty">Aún no hay notas rápidas.</div>';
};
const addHomeNote = () => showModal({title:'Nueva nota adhesiva',body:'<div class="field"><label for="homeNoteTitle">Título</label><input id="homeNoteTitle" maxlength="50" placeholder="Ej. Idea para el proyecto"></div><div class="field"><label for="homeNoteText">Contenido</label><textarea id="homeNoteText" rows="4" maxlength="240" placeholder="Escribe una idea, recordatorio o decisión pendiente…"></textarea></div><div class="field"><label for="homeNoteColor">Color</label><select id="homeNoteColor"><option value="yellow">Amarillo</option><option value="blue">Azul</option><option value="green">Verde</option><option value="pink">Rosa</option></select></div>',confirm:'Añadir nota',onConfirm:()=>{const title=$('#homeNoteTitle').value.trim();const text=$('#homeNoteText').value.trim();if(!title&&!text)return toast('Escribe algo en la nota.','warn');homeNotes.unshift({id:`note-${Date.now()}`,title:title||'Idea rápida',text,color:$('#homeNoteColor').value,done:false});persistHomeNotes();renderHomeNotes();closeModal();toast('Nota adhesiva añadida.');}});

// Board objects are vector-like records. A renderer turns them into SVG so they
// remain sharp, selectable and editable at every zoom level.
const boardSeed = [
  {id:'b1',type:'rect',x:150,y:250,w:225,h:115,text:'Petición del usuario',color:'#76aaff',fill:'rgba(91,156,255,.10)',stroke:3},
  {id:'b2',type:'rect',x:500,y:250,w:225,h:115,text:'Planificar y consultar memoria',color:'#9a8bff',fill:'rgba(151,129,255,.10)',stroke:3},
  {id:'b3',type:'rect',x:870,y:120,w:225,h:115,text:'Investigar',color:'#62cba7',fill:'rgba(77,202,154,.10)',stroke:3},
  {id:'b4',type:'rect',x:870,y:390,w:225,h:115,text:'Implementar',color:'#69b6f5',fill:'rgba(89,170,242,.10)',stroke:3},
  {id:'b5',type:'rect',x:1230,y:250,w:225,h:115,text:'Verificar y entregar',color:'#e1b76e',fill:'rgba(221,174,94,.10)',stroke:3},
  {id:'b6',type:'arrow',points:[[375,307],[500,307]],color:'#83b7ff',stroke:3},
  {id:'b7',type:'arrow',points:[[725,290],[790,290],[790,177],[870,177]],color:'#62cba7',stroke:3},
  {id:'b8',type:'arrow',points:[[725,325],[790,325],[790,447],[870,447]],color:'#69b6f5',stroke:3},
  {id:'b9',type:'arrow',points:[[1095,177],[1150,177],[1150,290],[1230,290]],color:'#83b7ff',stroke:3},
  {id:'b10',type:'arrow',points:[[1095,447],[1150,447],[1150,325],[1230,325]],color:'#83b7ff',stroke:3},
  {id:'b11',type:'sticky',x:520,y:510,w:205,h:142,text:'La memoria aporta contexto; no sustituye al repositorio ni a las pruebas.',color:'#f3df9e',stroke:1},
  {id:'b12',type:'text',x:150,y:190,text:'MÁQUINA · DESARROLLO CON VERIFICACIÓN',color:'#9db8dc',fontSize:18,stroke:1}
];
const boardState = {
  tool:'select', color:'#72a9ff', stroke:3, fill:false, grid:true, selected:null,
  objects:loadLocalJSON(`agro-board-v14-${state.workspace}`,boardSeed),
  undo:[],redo:[],draft:null,drag:null,pan:null,multiPoints:[],zoom:1,spaceDown:false
};
