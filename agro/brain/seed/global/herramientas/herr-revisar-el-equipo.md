---
id: herr-revisar-el-equipo
tipo: herramienta
titulo: Revisar el equipo
descripcion: Lista las cuadrillas del PC con especialidades, nivel, coste, autorización, crédito y aciertos.
etiquetas: [funcion, cuadrillas]
enlaces: [proc-repartir-el-trabajo, herr-encargar-a-otra-cuadrilla]
estado: validada
autor: semilla
fuente: 
creada: 2026-12-09
---
Función `revisar_equipo`. Comprueba qué cuadrillas están instaladas (en el PATH o dentro de sus aplicaciones de escritorio), si su versión acepta las opciones que usa AGRO, si el usuario las ha autorizado, si están sin crédito y cuántos encargos han hecho bien o mal.

**Cuándo:** al empezar cada proyecto o plan, y antes de repartir trabajo si ha pasado tiempo.

**Riesgo:** Lectura (ejecuta la ayuda de cada programa, sin encargos).
