/* AGRO · Fondo animado de la portada y luz que sigue al puntero.
 * Script clásico: comparte el ámbito global con los demás de ui/js, que se cargan en orden desde index.html. */
'use strict';

// ---------------------------------------------------------------------------
// 4d. Hero neural field and global pointer lighting
// ---------------------------------------------------------------------------
const heroCanvas = $('#heroNetworkCanvas');
if (heroCanvas) {
  const ctx = heroCanvas.getContext('2d');
  const particles = Array.from({ length: 42 }, (_, index) => ({
    x: Math.random(), y: Math.random(), vx: (Math.random() - .5) * .00045, vy: (Math.random() - .5) * .00045,
    phase: Math.random() * Math.PI * 2, size: 1 + Math.random() * 1.5, index
  }));
  let heroPointer = { x: .5, y: .5 };
  const resizeHero = () => {
    const rect = heroCanvas.getBoundingClientRect();
    const dpr = Math.min(window.devicePixelRatio || 1, 1.6);
    heroCanvas.width = Math.max(1, rect.width * dpr);
    heroCanvas.height = Math.max(1, rect.height * dpr);
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  };
  const heroRect = () => heroCanvas.getBoundingClientRect();
  window.addEventListener('resize', resizeHero); resizeHero();
  heroCanvas.parentElement.addEventListener('pointermove', (event) => {
    const rect = heroRect(); heroPointer = { x: (event.clientX - rect.left) / rect.width, y: (event.clientY - rect.top) / rect.height };
  });
  const animateHero = (time) => {
    if (!ctx) return;
    const rect = heroRect(); const width = rect.width, height = rect.height;
    ctx.clearRect(0, 0, width, height);
    const reducedMotion = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
    particles.forEach((p) => {
      if (!reducedMotion) { p.x += p.vx; p.y += p.vy; }
      const dx = p.x - heroPointer.x, dy = p.y - heroPointer.y, distance = Math.hypot(dx, dy);
      if (distance < .22 && !reducedMotion) { p.x += dx * .00018; p.y += dy * .00018; }
      if (p.x < 0 || p.x > 1) p.vx *= -1;
      if (p.y < 0 || p.y > 1) p.vy *= -1;
    });
    for (let i = 0; i < particles.length; i++) {
      const a = particles[i];
      for (let j = i + 1; j < particles.length; j++) {
        const b = particles[j]; const d = Math.hypot(a.x - b.x, a.y - b.y);
        if (d < .19) {
          const alpha = (1 - d / .19) * .24;
          ctx.strokeStyle = `rgba(78,164,255,${alpha})`; ctx.lineWidth = .7;
          ctx.beginPath(); ctx.moveTo(a.x * width, a.y * height); ctx.lineTo(b.x * width, b.y * height); ctx.stroke();
        }
      }
      const pulse = .65 + Math.sin(time * .0016 + a.phase) * .35;
      ctx.beginPath(); ctx.arc(a.x * width, a.y * height, a.size * pulse, 0, Math.PI * 2);
      ctx.fillStyle = `rgba(102,205,255,${.3 + pulse * .5})`; ctx.shadowColor = '#51bfff'; ctx.shadowBlur = 8; ctx.fill(); ctx.shadowBlur = 0;
    }
    requestAnimationFrame(animateHero);
  };
  requestAnimationFrame(animateHero);
}
document.addEventListener('pointermove', (event) => {
  document.documentElement.style.setProperty('--pointer-x', `${event.clientX}px`);
  document.documentElement.style.setProperty('--pointer-y', `${event.clientY}px`);
}, { passive: true });
