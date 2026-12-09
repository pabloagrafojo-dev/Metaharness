---
id: proc-normas-de-la-obra
tipo: proceso
titulo: Normas de la obra
descripcion: Lo que no cambia de un proyecto a otro, a diferencia del reparto: registro de todo, decisiones del usuario sin parar la obra, nadie revisa lo suyo.
etiquetas: [normas, orquestacion, registro, decisiones]
enlaces: [proc-repartir-el-trabajo, proc-ciclo-de-obra, proc-cuando-preguntar-al-usuario, herr-anotar-una-duda, proc-aprender-de-cada-encargo]
estado: validada
autor: semilla
fuente: 
creada: 2026-12-09
---
El reparto (quién hace qué) es una referencia que se adapta a cada proyecto. Estas normas, no:

1. **Todo queda registrado.** Cada orden guarda su historial (quién construyó, quién revisó, qué se decidió) y cada día del proyecto tiene su registro de obra (`sesion-registro-de-obra-AAAA-MM-DD`), que AGRO rellena solo con cada encargo, fase y veredicto. Las decisiones importantes, además, como página de decisión.
2. **Las decisiones del usuario no paran la obra.** Lo que tenga que decidir él se le anota (`anotar_duda`, o «preguntar_al_usuario» en la orden: le sale en Inicio sin interrumpirle) y se sigue con todo lo que no dependa de esa respuesta. Solo se para del todo, con `preguntar_al_usuario`, si no queda nada que hacer sin ella o si es urgente.
3. **Nadie revisa su propio código.** Lo revisan una o dos IAs que no lo escribieron, y AGRO lo verifica. Si AGRO lo escribió, hace falta la revisión de otra cuadrilla (o del usuario) para aceptarlo.
4. **Permisos y rumbo son del usuario.** Cambios de dirección, seguridad, permisos especiales, dependencias nuevas o borrados se le consultan siempre (`proc-cuando-preguntar-al-usuario`).
5. **Nada se da por hecho sin comprobarlo** (pruebas, diff, el archivo abierto).
