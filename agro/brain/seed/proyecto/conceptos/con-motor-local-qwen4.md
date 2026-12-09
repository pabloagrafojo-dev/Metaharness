---
id: con-motor-local-qwen4
tipo: concepto
titulo: Motor local Qwen4
descripcion: Modelo y reparto RAM/VRAM con el que trabaja AGRO por defecto, y cómo se gestiona.
etiquetas: [motor, qwen4]
enlaces: [arq-estructura-de-agro]
estado: validada
autor: semilla
fuente: 
creada: 2026-12-09
---
- Modelo predeterminado: Qwen4-35B-A3B UD-Q8_K_XL de Unsloth, en la caché de Hugging Face, con su módulo de visión (mmproj F16).
- Contexto de 147456 tokens (144K) con caché KV q8_0. Expertos en RAM (`--cpu-moe` con caché de expertos), tronco en VRAM, y se deja libre alrededor de 1 GB de VRAM.
- Lo arranca y lo para AGRO (`agro/engine/manager.py`) con llama-server en el puerto 8080. Si ya hay un motor escuchando, lo reutiliza sin pararlo.
- Solo hay un modelo local cargado a la vez. Los arneses externos usan API o este mismo servidor.
- La configuración descubierta se guarda en `data/motor.json`.
