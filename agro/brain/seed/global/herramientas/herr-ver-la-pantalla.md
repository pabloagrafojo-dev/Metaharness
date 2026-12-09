---
id: herr-ver-la-pantalla
tipo: herramienta
titulo: Ver la pantalla
descripcion: Captura la pantalla del PC del usuario (o una zona ampliada) para verla con el módulo de visión.
etiquetas: [funcion, control-del-pc, vision]
enlaces: [skill-controlar-el-pc]
estado: validada
autor: semilla
fuente: 
creada: 2026-12-09
---
Función `ver_pantalla`. Captura la pantalla principal (o todas con `todas`) reducida a 1280 píxeles de ancho, y te llega como imagen. Con `zona` (x, y, ancho, alto sobre la captura anterior) amplía esa parte. Las demás funciones de control usan las coordenadas de la última captura. El texto de la respuesta dice dónde está el ratón.

**Riesgo:** externo (lo que hay en pantalla puede ser privado). En «Preguntar siempre» pide permiso.
