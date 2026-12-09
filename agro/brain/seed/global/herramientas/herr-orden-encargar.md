---
id: herr-orden-encargar
tipo: herramienta
titulo: Encargar una fase de una orden
descripcion: Manda construir, revisar o corregir una orden de trabajo a la cuadrilla adecuada, cumpliendo las reglas del ciclo.
etiquetas: [funcion, cuadrillas, orden]
enlaces: [proc-ciclo-de-obra, herr-orden-de-trabajo, herr-encargar-a-otra-cuadrilla]
estado: validada
autor: semilla
fuente: 
creada: 2026-12-09
---
Función `orden_encargar` (orden, fase, cuadrilla opcional, indicaciones). La cuadrilla recibe la orden entera y lo que le toca. AGRO hace cumplir las reglas: quien escribió no revisa; la revisión va en Solo lectura; la corrección vuelve a quien construyó; si alguien se queda sin crédito, pasa a la siguiente. Todo se anota en el historial.

**Riesgo:** Efecto externo: pide permiso salvo en «Automático».
