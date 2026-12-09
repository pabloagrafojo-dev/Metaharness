---
id: skill-diseno-frontend
tipo: skill
titulo: Diseño frontend
descripcion: Procedimiento del usuario para crear, rediseñar o auditar interfaces que solo podrían ser de su proyecto.
etiquetas: [diseno, interfaz, usuario]
enlaces: [pref-codigo-claro-y-humano]
estado: validada
autor: usuario
fuente: skills-del-autor/01-diseno-frontend
creada: 2026-12-09
---
Origen: skill propia del autor del proyecto (`01-diseno-frontend`) (allí viven `dado.py` y `lint_diseno.py`). No es para backend ni para revisar código.

**Leyes.** Las palabras del usuario mandan. Cada decisión sale del tema, no de la moda. Jerarquía de 1 protagonista, 2 secundarios y fondo. Agrupar con espacio, tono y alineación antes que con cajas. Medir, no opinar. Restar antes que sumar, como mucho 2 cambios por iteración. No inventar datos: lo de ejemplo va etiquetado.

**Fases.** Reconocer el código existente (qué se conserva, qué se introduce, qué no se toca) → libro de la idea (frases literales, no negociables, anti-referencias) → mundo del tema (sustantivos, metáforas, sensaciones) → divergir con el dado en 3 direcciones → elegir por fidelidad y especificidad → composición → tokens con contraste medido (AA 4.5 texto, 3 elementos) → construir por capas con lint tras cada una → revisar con linter, matriz de fidelidad y crítica adversarial → entregar.

**Estados de componente obligatorios:** hover, foco visible, activo, desactivado, cargando, vacío, error y éxito. Movimiento con causa y respeto a `prefers-reduced-motion`.

**Estándares.** WCAG 2.2 AA, innerHTML solo saneado, nada de CDN ni telemetría. Lo no medido es NO VERIFICADO, nunca PASS.
