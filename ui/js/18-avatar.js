/* AGRO · Avatar vivo: una esfera índigo con una ceja de luz y un núcleo cian que mira, piensa y reacciona.
 * Script clásico. Se pinta en cualquier elemento con [data-agro-avatar]. El resto de la interfaz le cuenta lo
 * que pasa con agroMood() (01-base.js) sin depender de él: si este archivo faltara, nada se rompe.
 *
 * Estados de fondo (lo que AGRO está haciendo): idle, thinking, working, controlling, speaking, sleepy.
 * Reacciones breves (lo que acaba de pasar): listening, happy, concerned, asking, curious, word.
 * Todo se dibuja en un único bucle de animación; los avatares fuera de pantalla o antiguos no se animan. */
'use strict';

const agroAvatar = (() => {
  const SVG = 'http://www.w3.org/2000/svg';
  const reducedMotion = window.matchMedia?.('(prefers-reduced-motion: reduce)')?.matches ?? false;
  const SLEEP_AFTER_MS = 4 * 60 * 1000;
  const FOLLOW_RADIUS = 560;            // px: más allá, el puntero no le llama la atención
  const CORE = { x: 59, y: 47.5, r: 7.4 };
  const ORBIT_LENGTH = 293.7;           // perímetro de la elipse de la órbita, en unidades del dibujo
  const ORBIT_REST = -10;               // así los trozos de órbita quedan abajo a la derecha
  const ORBIT_TRAVELS = 14;             // a partir de esta velocidad (en % de vuelta por segundo) gira entera

  // Cada estado mueve los mismos mandos: ceja (alzada, inclinación, curva), núcleo, órbita y cuerpo.
  const MOODS = {
    idle: { lift: 0.15, tilt: 0, curve: 0, core: 1, glow: 0.55, orbit: 5, pulse: 0, sway: 0.25 },
    listening: { lift: 0.6, tilt: 0.12, curve: 0.6, core: 1.08, glow: 0.7, orbit: 2.5, pulse: 0, sway: 0, gaze: [0.05, 0.7] },
    thinking: { lift: 0.05, tilt: -0.45, curve: -0.3, core: 0.94, glow: 0.6, orbit: 20, pulse: 0.35, pulseRate: 1.1, sway: 0.4, wander: [-0.55, -0.55] },
    working: { lift: 0.3, tilt: -0.15, curve: 0, core: 1.08, glow: 0.8, orbit: 34, pulse: 0.2, pulseRate: 2.6, sway: 0.1, wander: [0.2, 0.55] },
    controlling: { lift: 0.75, tilt: 0, curve: 0.4, core: 1.16, glow: 1, orbit: 52, pulse: 0.3, pulseRate: 3.4, sway: 0, gaze: [0, 0] },
    speaking: { lift: 0.42, tilt: 0.05, curve: 0.4, core: 1.1, glow: 0.85, orbit: 9, pulse: 0.55, pulseRate: 4.2, sway: 0.5, gaze: [0, 0.05] },
    happy: { lift: 1.15, tilt: 0.1, curve: 1.6, core: 1.18, glow: 1, orbit: 16, pulse: 0.15, pulseRate: 2, sway: 0.8, hop: 1 },
    concerned: { lift: -0.35, tilt: -0.95, curve: -0.9, core: 0.84, glow: 0.45, orbit: 3, pulse: 0, sway: 0, shake: 1 },
    asking: { lift: 0.95, tilt: 0.7, curve: 0.9, core: 1.06, glow: 0.8, orbit: 7, pulse: 0.12, pulseRate: 1.4, sway: 0.6, gaze: [0, -0.05] },
    curious: { lift: 0.85, tilt: 0.55, curve: 0.8, core: 1.1, glow: 0.8, orbit: 8, pulse: 0, sway: 0.3 },
    sleepy: { lift: -0.7, tilt: 0, curve: -0.4, core: 0.62, glow: 0.3, orbit: 1.2, pulse: 0.2, pulseRate: 0.35, sway: 0.15, gaze: [0, 0.35] },
  };
  const TRANSIENT = { listening: 1600, happy: 2400, concerned: 2000, asking: 9000, curious: 1400 };
  const QUIPS = ['¿Sí, jefe?', 'Aquí estoy.', 'Dime qué construimos.', 'Atento.', 'Tengo el cerebro a mano.',
    'Las cuadrillas, listas.', '¿Repasamos el equipo?', 'Sin prisa, pero sin pausa.'];

  const instances = new Set();
  let base = 'idle';
  let reaction = null;                 // { mood, until }
  let pointer = null;                  // { x, y, at }
  let lastActivity = performance.now();
  let wordPulse = 0;
  let serial = 0;
  let frame = 0;
  let previous = performance.now();

  // ---------------------------------------------------------------------------------------------------------------
  // Dibujo
  // ---------------------------------------------------------------------------------------------------------------
  const DEFS = `
    <radialGradient id="agro-sphere" cx="58%" cy="54%" r="60%">
      <stop offset="0" stop-color="#0e1348"/><stop offset=".5" stop-color="#151f6e"/>
      <stop offset=".82" stop-color="#2443c4"/><stop offset="1" stop-color="#3a7cf5"/>
    </radialGradient>
    <linearGradient id="agro-shade" x1=".15" y1=".1" x2=".9" y2=".95">
      <stop offset=".45" stop-color="#493cc4" stop-opacity="0"/><stop offset="1" stop-color="#493cc4" stop-opacity=".62"/>
    </linearGradient>
    <linearGradient id="agro-shell-top" x1=".1" y1=".1" x2=".7" y2=".75">
      <stop offset="0" stop-color="#58a9ff" stop-opacity=".42"/><stop offset="1" stop-color="#58a9ff" stop-opacity="0"/>
    </linearGradient>
    <linearGradient id="agro-shell-low" x1=".2" y1=".3" x2=".8" y2="1">
      <stop offset="0" stop-color="#2f62f0" stop-opacity=".6"/><stop offset=".65" stop-color="#3546d8" stop-opacity=".5"/>
      <stop offset="1" stop-color="#493cc4" stop-opacity=".65"/>
    </linearGradient>
    <linearGradient id="agro-brow" x1="0" y1="0" x2="1" y2="0">
      <stop offset="0" stop-color="#58a9ff" stop-opacity=".35"/><stop offset=".35" stop-color="#8fd3ff"/>
      <stop offset=".72" stop-color="#b5e9ff"/><stop offset="1" stop-color="#7cc4ff" stop-opacity=".8"/>
    </linearGradient>
    <radialGradient id="agro-core" cx="42%" cy="38%" r="62%">
      <stop offset="0" stop-color="#f4feff"/><stop offset=".38" stop-color="#a6f2ff"/>
      <stop offset=".78" stop-color="#2fd2f6"/><stop offset="1" stop-color="#1aa9e0"/>
    </radialGradient>
    <linearGradient id="agro-orbit" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0" stop-color="#6a5cf2"/><stop offset="1" stop-color="#493cc4"/>
    </linearGradient>
    <filter id="agro-glow" x="-30%" y="-60%" width="160%" height="220%">
      <feGaussianBlur stdDeviation="1.5" result="blur"/>
      <feMerge><feMergeNode in="blur"/><feMergeNode in="SourceGraphic"/></feMerge>
    </filter>
    <filter id="agro-core-glow" x="-80%" y="-80%" width="260%" height="260%">
      <feGaussianBlur stdDeviation="2.4" result="blur"/>
      <feMerge><feMergeNode in="blur"/><feMergeNode in="SourceGraphic"/></feMerge>
    </filter>
    <clipPath id="agro-clip"><circle cx="50" cy="50" r="42.5"/></clipPath>`;

  // Gradientes y filtros compartidos: un solo <defs> para todos los avatares de la página.
  const ensureDefs = () => {
    if (document.getElementById('agro-avatar-defs')) return;
    const holder = document.createElementNS(SVG, 'svg');
    holder.id = 'agro-avatar-defs';
    holder.setAttribute('aria-hidden', 'true');
    holder.setAttribute('width', '0'); holder.setAttribute('height', '0');
    holder.style.cssText = 'position:absolute;width:0;height:0;overflow:hidden;pointer-events:none';
    holder.innerHTML = `<defs>${DEFS}</defs>`;
    document.body.prepend(holder);
  };

  // La ceja es una media luna: dos curvas que se juntan en las puntas. Se recalcula en cada cuadro.
  const browPath = (lift, tilt, curve, thickness = 4.4) => {
    const left = [13, 57 - lift * 2 + tilt * 3];
    const right = [86.5, 38 - lift * 3.2 - tilt * 3.4];
    const control = [55, 21.5 - lift * 4.6 - curve * 3.4];
    const tip = [right[0] - 3.4, right[1] + 1.4];         // la punta derecha se recoge un poco, como en el dibujo
    const inner = [control[0] + 1.5, control[1] + thickness * 2];
    return `M${left[0].toFixed(2)} ${left[1].toFixed(2)}Q${control[0].toFixed(2)} ${control[1].toFixed(2)} `
      + `${right[0].toFixed(2)} ${right[1].toFixed(2)}Q${(right[0] - 1).toFixed(2)} ${(right[1] + 2.4).toFixed(2)} `
      + `${tip[0].toFixed(2)} ${tip[1].toFixed(2)}Q${inner[0].toFixed(2)} ${inner[1].toFixed(2)} `
      + `${left[0].toFixed(2)} ${left[1].toFixed(2)}Z`;
  };

  const markup = () => `
    <svg class="agro-avatar-svg" viewBox="0 0 100 100" aria-hidden="true" focusable="false">
      <ellipse class="ag-orbit" cx="51" cy="52" rx="47.5" ry="46" transform="rotate(-10 51 52)" fill="none"
        stroke="url(#agro-orbit)" stroke-width="2.3" stroke-linecap="round"
        stroke-dasharray="13 6 22 6 30 ${(ORBIT_LENGTH - 77).toFixed(1)}" stroke-dashoffset="${ORBIT_REST}"/>
      <g class="ag-body">
        <circle cx="50" cy="50" r="42.5" fill="url(#agro-sphere)"/>
        <circle cx="50" cy="50" r="42.5" fill="url(#agro-shade)"/>
        <g clip-path="url(#agro-clip)">
          <path class="ag-shell-top" d="M7 50C8 22 30 6 54 7.5C38 13 22 30 19 58Z" fill="url(#agro-shell-top)"/>
          <path class="ag-shell-low" d="M9 47C22 78 64 86 91 66C88 86 70 96 50 96C25 96 9 76 9 47Z" fill="url(#agro-shell-low)"/>
          <path d="M9 47C22 78 64 86 91 66" fill="none" stroke="#58a9ff" stroke-opacity=".45" stroke-width=".7"/>
          <path d="M19 58C22 30 38 13 54 7.5" fill="none" stroke="#7cc0ff" stroke-opacity=".35" stroke-width=".6"/>
        </g>
        <circle cx="50" cy="50" r="42.1" fill="none" stroke="#58a9ff" stroke-opacity=".5" stroke-width=".8"/>
        <path class="ag-brow" d="${browPath(0.15, 0, 0)}" fill="url(#agro-brow)" filter="url(#agro-glow)"/>
        <g class="ag-core" transform="translate(${CORE.x} ${CORE.y})">
          <circle class="ag-core-halo" r="${CORE.r + 3.4}" fill="#2fd2f6" opacity=".16"/>
          <circle class="ag-core-ball" r="${CORE.r}" fill="url(#agro-core)" filter="url(#agro-core-glow)"/>
          <circle class="ag-core-glint" cx="-2.3" cy="-2.5" r="1.25" fill="#ffffff" opacity=".6"/>
        </g>
      </g>
    </svg>`;

  // ---------------------------------------------------------------------------------------------------------------
  // Instancias
  // ---------------------------------------------------------------------------------------------------------------
  const mount = (host) => {
    if (!host || host.__agroAvatar) return host?.__agroAvatar;
    ensureDefs();
    host.classList.add('agro-avatar');
    host.textContent = '';
    host.insertAdjacentHTML('beforeend', markup());
    const svg = host.querySelector('svg');
    const instance = {
      id: ++serial, host, svg,
      body: svg.querySelector('.ag-body'), brow: svg.querySelector('.ag-brow'),
      coreGroup: svg.querySelector('.ag-core'), ball: svg.querySelector('.ag-core-ball'),
      halo: svg.querySelector('.ag-core-halo'), glint: svg.querySelector('.ag-core-glint'),
      orbit: svg.querySelector('.ag-orbit'),
      still: host.dataset.agroAvatar === 'still',
      chatty: host.dataset.agroAvatar === 'chatty',
      phase: Math.random() * 10,
      gaze: [0, 0], gazeTarget: [0, 0], nextGlance: 0,
      lift: 0.15, tilt: 0, curve: 0, core: 1, glow: 0.55, orbitOffset: ORBIT_REST,
      blink: 0, nextBlink: performance.now() + 2000 + Math.random() * 4000,
      hop: 0, hover: 0, hovering: false, poke: 0,
    };
    host.__agroAvatar = instance;
    host.addEventListener('pointerenter', () => { instance.hovering = true; });
    host.addEventListener('pointerleave', () => { instance.hovering = false; });
    host.addEventListener('click', (event) => {
      if (host.closest('a, button')) return;            // en la marca, el clic es para navegar
      event.stopPropagation();
      poke(instance);
    });
    if (!instance.still) instances.add(instance);
    const list = host.dataset.agroAvatar === 'message' && host.closest('#chatMessages, #codeAiMessages, .flow-ai-thread');
    if (list) settleOlder(list);
    if (instance.still) paint(instance, 0, 0, MOODS.idle, true);
    start();
    return instance;
  };

  /** Pinta un avatar nuevo dentro de `host`. `still` = sin animación (avatares de mensajes antiguos). */
  const into = (host, still = false) => {
    if (!host) return null;
    host.dataset.agroAvatar = still ? 'still' : (host.dataset.agroAvatar || 'live');
    return mount(host);
  };

  // Solo el último mensaje de AGRO de cada lista se mueve; los anteriores quedan quietos (y no gastan).
  const settleOlder = (container) => {
    const avatars = [...container.querySelectorAll('.agro-avatar[data-agro-avatar="message"]')];
    avatars.slice(0, -1).forEach((host) => {
      const instance = host.__agroAvatar;
      if (!instance || instance.still) return;
      instance.still = true;
      instances.delete(instance);
      paint(instance, 0, 0, MOODS.idle, true);
    });
  };

  const poke = (instance) => {
    instance.hop = 1;
    instance.poke = performance.now();
    react('curious');
    wake();
    if (!instance.chatty) return;
    const old = instance.host.querySelector('.agro-quip');
    old?.remove();
    const bubble = document.createElement('span');
    bubble.className = 'agro-quip';
    bubble.textContent = QUIPS[Math.floor(Math.random() * QUIPS.length)];
    instance.host.append(bubble);
    window.setTimeout(() => bubble.remove(), 2200);
  };

  // ---------------------------------------------------------------------------------------------------------------
  // Estado de ánimo
  // ---------------------------------------------------------------------------------------------------------------
  const react = (mood, hold) => {
    if (!MOODS[mood]) return;
    const now = performance.now();
    reaction = { mood, start: reaction?.mood === mood ? reaction.start : now, until: now + (hold ?? TRANSIENT[mood] ?? 1500) };
  };
  const setBase = (mood) => {
    if (mood === 'speaking-end') { if (base === 'speaking') base = 'idle'; return; }
    if (MOODS[mood]) base = mood;
  };
  const wake = () => { lastActivity = performance.now(); };

  // Reacciones a lo que se dice: palabras sencillas, sin pretender entender más de lo que entiende.
  const hear = (text, who = 'usuario') => {
    const said = String(text || '').toLowerCase();
    if (!said) return;
    if (who === 'usuario') {
      if (/\b(gracias|genial|perfecto|bien hecho|buen trabajo|crack|me encanta|guay)\b|👍|❤/.test(said)) return react('happy');
      if (/\b(borra|borrar|elimina|eliminar|formatea|machaca)\b/.test(said)) return react('concerned', 1400);
      if (/\b(error|falla|fallo|roto|rota|no funciona|bug|peta|crash|se cuelga)\b/.test(said)) return react('concerned', 1300);
      if (/\?\s*$/.test(said)) return react('curious');
      return;
    }
    if (/\b(hecho y comprobado|todas las pruebas pasan|listo|terminad[oa]|funciona)\b|✓/.test(said)) return react('happy', 1800);
    if (/\b(no he podido|ha fallado|falló|bloquead[oa]|sin permiso|no lo sé)\b/.test(said)) return react('concerned', 1600);
  };

  const currentMood = (now) => {
    if (reaction && now < reaction.until) return reaction.mood;
    reaction = null;
    if (base === 'idle' && now - lastActivity > SLEEP_AFTER_MS) return 'sleepy';
    return base;
  };

  // ---------------------------------------------------------------------------------------------------------------
  // Animación
  // ---------------------------------------------------------------------------------------------------------------
  const ease = (current, target, rate, dt) => current + (target - current) * (1 - Math.exp(-rate * dt));

  const visible = (instance) => {
    if (!instance.host.isConnected) { instances.delete(instance); return false; }
    if (instance.host.offsetParent === null && getComputedStyle(instance.host).position !== 'fixed') return false;
    const box = instance.host.getBoundingClientRect();
    return box.bottom > 0 && box.right > 0 && box.top < innerHeight && box.left < innerWidth;
  };

  const chooseGaze = (instance, mood, spec, now) => {
    const box = instance.host.getBoundingClientRect();
    const cx = box.left + box.width / 2;
    const cy = box.top + box.height / 2;
    if (pointer && now - pointer.at < 6000 && mood !== 'sleepy') {
      const dx = pointer.x - cx;
      const dy = pointer.y - cy;
      const distance = Math.hypot(dx, dy);
      if (distance < FOLLOW_RADIUS || instance.hovering) {
        const reach = Math.min(1, distance / Math.max(60, box.width * 2.2));
        return [dx / (distance || 1) * reach, dy / (distance || 1) * reach * 0.9];
      }
    }
    if (spec.gaze) return spec.gaze;
    if (now > instance.nextGlance) {      // pequeños vistazos para que no parezca una foto
      const [wx, wy] = spec.wander || [0, 0];
      instance.glance = [wx + (Math.random() - 0.5) * 0.7, wy + (Math.random() - 0.5) * 0.5];
      instance.nextGlance = now + (mood === 'working' ? 450 + Math.random() * 700 : 1800 + Math.random() * 3800);
    }
    return instance.glance || [0, 0];
  };

  const paint = (instance, t, dt, spec, still = false) => {
    const now = performance.now();
    const k = still ? 1e6 : 1;
    // mandos que persiguen su objetivo con suavidad
    instance.lift = ease(instance.lift, spec.lift + (instance.hovering ? 0.35 : 0), 6 * k, dt || 1);
    instance.tilt = ease(instance.tilt, spec.tilt, 5 * k, dt || 1);
    instance.curve = ease(instance.curve, spec.curve, 5 * k, dt || 1);
    instance.core = ease(instance.core, spec.core + (instance.hovering ? 0.06 : 0), 7 * k, dt || 1);
    instance.glow = ease(instance.glow, spec.glow + (instance.hovering ? 0.2 : 0), 5 * k, dt || 1);
    instance.hover = ease(instance.hover, instance.hovering ? 1 : 0, 8 * k, dt || 1);
    if (!still) {
      instance.gazeTarget = chooseGaze(instance, currentMood(now), spec, now);
      instance.gaze[0] = ease(instance.gaze[0], instance.gazeTarget[0], 9, dt);
      instance.gaze[1] = ease(instance.gaze[1], instance.gazeTarget[1], 9, dt);
    }
    // parpadeo: la ceja baja y el núcleo se aplasta un instante
    if (!still && now > instance.nextBlink) {
      instance.blink = 1;
      instance.nextBlink = now + 2600 + Math.random() * 5200 + (Math.random() < 0.18 ? -2200 : 0);  // a veces doble
    }
    instance.blink = Math.max(0, instance.blink - dt * 7.5);
    const blink = Math.sin(instance.blink * Math.PI);
    instance.hop = Math.max(0, instance.hop - dt * 2.4);
    const hop = instance.hop > 0 ? Math.sin((1 - instance.hop) * Math.PI) : 0;     // salto al tocarlo

    const phase = t + instance.phase;
    const breathe = still ? 0 : Math.sin(phase * (2 * Math.PI / 4.6));
    const sway = still ? 0 : Math.sin(phase * 0.9) * (spec.sway || 0) * 2.2;
    const shaking = spec.shake && reaction && !still ? Math.max(0, 1 - (now - reaction.start) / 560) : 0;
    const shake = Math.sin(phase * 38) * shaking * 1.3;                            // un «no» corto al preocuparse
    const happyHop = spec.hop && !still ? Math.abs(Math.sin(phase * 5.2)) * 1.6 : 0;
    const lean = -3 + instance.gaze[0] * 3.5 + sway + shake;        // inclinado hacia delante, hacia quien mira
    const lift = -(hop * 7 + happyHop) + breathe * 0.55;
    const squash = 1 - hop * 0.05 + breathe * 0.008;
    instance.body.setAttribute('transform',
      `translate(${(instance.gaze[0] * 0.9).toFixed(2)} ${lift.toFixed(2)}) rotate(${lean.toFixed(2)} 50 52) `
      + `translate(50 52) scale(${(1 + (1 - squash) * 0.6).toFixed(4)} ${squash.toFixed(4)}) translate(-50 -52)`);

    const browLift = instance.lift + instance.gaze[1] * -0.35 - blink * 0.55 + instance.hover * 0.1;
    instance.brow.setAttribute('d', browPath(browLift, instance.tilt, instance.curve));
    instance.brow.setAttribute('opacity', (0.78 + instance.glow * 0.22).toFixed(3));

    const pulse = spec.pulse ? (Math.sin(phase * (spec.pulseRate || 1) * Math.PI) * 0.5 + 0.5) * spec.pulse : 0;
    wordPulse = Math.max(0, wordPulse - dt * 4);
    const scale = instance.core * (1 + pulse * 0.09 + wordPulse * 0.12);
    const x = CORE.x + instance.gaze[0] * 8.5;
    const y = CORE.y + instance.gaze[1] * 6.5 + blink * 1.2;
    instance.coreGroup.setAttribute('transform',
      `translate(${x.toFixed(2)} ${y.toFixed(2)}) scale(${scale.toFixed(3)} ${(scale * (1 - blink * 0.78)).toFixed(3)})`);
    instance.halo.setAttribute('opacity', (0.08 + instance.glow * 0.16 + pulse * 0.12 + wordPulse * 0.15).toFixed(3));
    instance.glint.setAttribute('opacity', (0.55 + instance.glow * 0.35).toFixed(3));

    // Con trabajo, la órbita gira entera; en calma, vuelve atrás de la esfera y solo se mece un poco.
    const turn = ORBIT_LENGTH / 100;
    if (spec.orbit >= ORBIT_TRAVELS) instance.orbitOffset -= dt * spec.orbit * turn * (1 + instance.hover * 0.6);
    else {
      const rest = ORBIT_REST + Math.round((instance.orbitOffset - ORBIT_REST) / ORBIT_LENGTH) * ORBIT_LENGTH;
      const wobble = still ? 0 : Math.sin(phase * 0.7) * (1.2 + spec.orbit * 0.25 + instance.hover * 2) * turn;
      instance.orbitOffset = ease(instance.orbitOffset, rest + wobble, 2.5 * k, dt || 1);
    }
    instance.orbit.setAttribute('stroke-dashoffset', instance.orbitOffset.toFixed(2));
    instance.orbit.setAttribute('opacity', (0.62 + instance.glow * 0.3).toFixed(3));
    instance.host.style.setProperty('--agro-glow', (0.25 + instance.glow * 0.45 + pulse * 0.2).toFixed(3));
  };

  const tick = (now) => {
    frame = 0;
    const dt = Math.min(0.05, (now - previous) / 1000);
    previous = now;
    if (!document.hidden) {
      const mood = currentMood(now);
      const spec = MOODS[mood];
      if (document.documentElement.dataset.agroMood !== mood) document.documentElement.dataset.agroMood = mood;
      instances.forEach((instance) => { if (visible(instance)) paint(instance, now / 1000, dt, spec); });
    }
    if (instances.size) frame = requestAnimationFrame(tick);
  };

  const start = () => {
    if (frame || reducedMotion) {
      if (reducedMotion) instances.forEach((instance) => paint(instance, 0, 0, MOODS[base], true));
      return;
    }
    previous = performance.now();
    frame = requestAnimationFrame(tick);
  };

  // ---------------------------------------------------------------------------------------------------------------
  // Señales de la interfaz
  // ---------------------------------------------------------------------------------------------------------------
  document.addEventListener('agro:mood', (event) => {
    const { mood, base: asBase, hold, text, who } = event.detail || {};
    if (mood === 'hear') return hear(text, who);
    if (mood === 'word') { wordPulse = 1; return; }
    if (asBase || mood === 'speaking-end') setBase(mood); else react(mood, hold);
    wake();
  });
  window.addEventListener('pointermove', (event) => { pointer = { x: event.clientX, y: event.clientY, at: performance.now() }; wake(); },
    { passive: true });
  document.addEventListener('keydown', wake, { passive: true });
  const COMPOSERS = '#devMessage, #codeAiPrompt, #heroPrompt, #flowAIPrompt, textarea[data-agro-listens]';
  document.addEventListener('input', (event) => {
    if (event.target.matches?.(COMPOSERS) && event.target.value.trim()) react('listening');
  });
  document.addEventListener('focusin', (event) => { if (event.target.matches?.(COMPOSERS)) react('curious', 900); });

  const scan = (root = document) => root.querySelectorAll?.('[data-agro-avatar]').forEach((host) => mount(host));
  new MutationObserver((records) => records.forEach((record) => record.addedNodes.forEach((node) => {
    if (node.nodeType !== 1) return;
    if (node.matches('[data-agro-avatar]')) mount(node);
    scan(node);
  }))).observe(document.body, { childList: true, subtree: true });
  scan();

  return { into, settleOlder, react, hear, setBase, markup, browPath };
})();
