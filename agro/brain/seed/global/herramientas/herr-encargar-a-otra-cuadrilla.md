---
id: herr-encargar-a-otra-cuadrilla
tipo: herramienta
titulo: Encargar a otra cuadrilla
descripcion: Encarga un trabajo a una cuadrilla concreta o a la mejor para una especialidad, con relevo automático si se queda sin crédito.
etiquetas: [funcion, cuadrillas]
enlaces: [proc-permisos-y-seguridad, proc-repartir-el-trabajo, proc-cuando-se-acaba-el-credito, herr-revisar-el-equipo]
estado: validada
autor: semilla
fuente: 
creada: 2026-12-09
---
Función `delegar`. Di la `cuadrilla` o solo la `especialidad` (planificar, programar, revisar, investigar, documentar, automatizar, navegador); con `exigente` elige la que más razona. Antepone al encargo el contrato fijo y el oficio común (`skill-oficio-de-cuadrilla`). Si la elegida se queda sin crédito, pasa sola a la siguiente; si no queda ninguna, devuelve el aviso para que sigas en local.

**Cuándo:** trabajos largos, paralelos o que otra cuadrilla hace mejor, con la cuadrilla autorizada por el usuario.

**Cuándo no:** para lo que AGRO puede hacer en pocos pasos, o sin revisar después lo que haya cambiado.

**Riesgo:** Efecto externo: pide permiso salvo en «Automático». La cuadrilla trabaja con, como mucho, los permisos que tenga AGRO.
