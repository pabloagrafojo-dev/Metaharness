/* AGRO · Interfaz viva: campo del cursor y superficies magnéticas.
 * Script clásico: comparte el ámbito global con los demás de ui/js, que se cargan en orden desde index.html. */
'use strict';

// ---------------------------------------------------------------------------
// 8.5 Living interface: cursor field, magnetic surfaces and micro-feedback
// ---------------------------------------------------------------------------
const pointerAura = document.createElement('div');
pointerAura.className = 'pointer-aura';
pointerAura.setAttribute('aria-hidden', 'true');
document.body.append(pointerAura);
let pointerFrame = 0;
let pointerX = window.innerWidth * .5;
let pointerY = window.innerHeight * .35;
document.addEventListener('pointermove', (event) => {
  pointerX = event.clientX;
  pointerY = event.clientY;
  if (pointerFrame) return;
  pointerFrame = window.requestAnimationFrame(() => {
    document.documentElement.style.setProperty('--pointer-x', `${pointerX}px`);
    document.documentElement.style.setProperty('--pointer-y', `${pointerY}px`);
    pointerAura.style.transform = `translate3d(${pointerX - 130}px, ${pointerY - 130}px, 0)`;
    pointerFrame = 0;
  });
  const surface = event.target.closest?.('.panel, .hero, .quick-actions button');
  if (surface) {
    const rect = surface.getBoundingClientRect();
    surface.style.setProperty('--spot-x', `${event.clientX - rect.left}px`);
    surface.style.setProperty('--spot-y', `${event.clientY - rect.top}px`);
    if (surface.matches('.resource-card, .metric, .agent-card, .hero')) {
      const nx = (event.clientX - rect.left) / Math.max(1, rect.width) - .5;
      const ny = (event.clientY - rect.top) / Math.max(1, rect.height) - .5;
      surface.style.setProperty('--tilt-x', `${nx * 2.2}deg`);
      surface.style.setProperty('--tilt-y', `${-ny * 2.2}deg`);
      surface.classList.add('pointer-tilt');
    }
  }
}, { passive: true });
document.addEventListener('pointerout', (event) => {
  const surface = event.target.closest?.('.resource-card, .metric, .agent-card, .hero');
  if (surface && !surface.contains(event.relatedTarget)) {
    surface.style.setProperty('--tilt-x', '0deg');
    surface.style.setProperty('--tilt-y', '0deg');
    surface.classList.remove('pointer-tilt');
  }
});
document.addEventListener('pointerdown', (event) => {
  const control = event.target.closest?.('button, .nav-item, .workspace-tab');
  if (!control || control.disabled) return;
  const rect = control.getBoundingClientRect();
  control.style.setProperty('--ripple-x', `${event.clientX - rect.left}px`);
  control.style.setProperty('--ripple-y', `${event.clientY - rect.top}px`);
  control.classList.remove('ripple');
  void control.offsetWidth;
  control.classList.add('ripple');
  window.setTimeout(() => control.classList.remove('ripple'), 520);
}, { passive: true });

// Make related memory names in the inspector act as navigation shortcuts.
$('#memoryRelations')?.addEventListener('click', (event) => {
  const label = event.target.textContent.replace(/^→\s*/, '').trim();
  const match = memoryNodes.find((node) => node.label.toLowerCase() === label.toLowerCase());
  if (match) selectMemoryNode(match.id);
});
