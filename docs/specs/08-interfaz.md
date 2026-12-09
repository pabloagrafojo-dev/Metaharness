# Especificación 08 · Interfaz y botones

Cada rama conecta sus vistas. Código en `ui/`. Al tocar una vista se aplica el procedimiento de diseño del usuario (`diseno-frontend`).

## Marco fijo

### Barra superior
| Control | Función |
|---|---|
| Pestañas de proyecto | Cambiar, abrir carpeta, cerrar |
| Píldora de motor | Modelo y motor activos, tok/s reales; al pulsar abre el panel Motor |
| Selector de permisos | Solo lectura, Preguntar siempre, Aceptar ediciones, Automático |
| Conversar | Inicia o termina el modo conversación de voz |
| Detener todo | Corta respuesta, órdenes, flujos y arneses |
| Avisos | Aprobaciones, decisiones y dudas del cerebro pendientes, con contador |
| Buscar (Ctrl+K) | Archivos, páginas del cerebro, flujos, órdenes |

### Panel del asistente (derecha, siempre visible)
| Control | Función |
|---|---|
| Selector de hilo y Nuevo hilo | Conversaciones del proyecto |
| Cuadro de mensaje | Texto, pegar imágenes, arrastrar archivos |
| Adjuntar | Archivo, imagen, vídeo, captura de pantalla |
| Micrófono | Dictado |
| Enviar y Detener | Un mismo botón según el estado |
| Medidor de contexto | Porcentaje usado y botón Compactar |
| Fichas de función | Qué función está usando, desplegable con entrada y salida |
| Tarjeta de aprobación | Permitir una vez, Permitir en esta sesión, Denegar, Ver detalle |
| Tarjeta de decisión | Opciones, respuesta libre, Decidir después |
| Lista de tareas | Tareas de la petición en curso |
| Fuentes | Páginas del cerebro y archivos usados en la respuesta |

### Barra de estado
Rama de Git real, tokens de contexto reales, flujos en marcha, estado del cerebro (indexando, consolidando, al día).

## Vistas

### Inicio
Calendario y notas (ya existen), más: Continuar donde lo dejé (última sesión del cerebro), Decisiones pendientes, Flujos recientes, Actividad real.
Botones: Nuevo evento, Nueva nota, Abrir proyecto, Reanudar sesión.

### Desarrollo
Conversación de trabajo con plan y seguimiento.
Botones: Nueva tarea, Especificar (abre rondas de preguntas), Lanzar flujo, Ver plan, Ver informe.

### Editor
Monaco, árbol real, pestañas, terminal real, diff.
Botones: Guardar, Guardar todo, Deshacer cambio del asistente, Ver diff, Aceptar o Rechazar edición propuesta, Ejecutar tests, Nueva terminal, Preguntar sobre la selección.

### Memoria
Ver sección "Panel Memoria".

### Flujos
Lienzo, biblioteca de bloques, inspector, traza.
Botones: Nuevo, Desde plantilla, Crear desde texto, Guardar versión, Validar, Ejecutar, Detener, Reanudar, Versiones, Ver traza, Aceptar o Rechazar pieza propuesta, Exportar.
Inspector del bloque: quién lo ejecuta, skills, funciones permitidas, autonomía, evidencia, verificación, límites.
Pestaña Ejecuciones: lista con estado, paso actual, decisiones pendientes y coste.

### Pizarra
La actual. Botones nuevos: Enviar al asistente (real), Convertir en flujo (sobre el formato real).

### Agentes
Arneses y subagentes reales.
Botones por arnés: interruptor de permiso (Apagado, Solo lectura, Puede escribir), Encargar tarea, Ver salida, Detener, Configurar límites.

### Skills
Skills del cerebro.
Botones: Nueva skill, Importar carpeta de skills, Editar, Probar, Desactivar, Ver usos.

### Conectores
Conectores MCP. REA aparece separado, como conector que lanza el asistente.
Botones: Añadir conector, Probar conexión, Funciones permitidas, Desconectar.

### Repositorio
Git real.
Botones: Preparar, Descartar, Commit, Nueva rama, Cambiar de rama, Ver worktrees de flujos, Publicar (permiso explícito).

### Ajustes
| Sección | Contenido |
|---|---|
| General | Idioma, inicio, carpeta de proyectos |
| Motor | Especificación 01 |
| Modelos y API | Catálogo local, proveedores, claves, límites de gasto, papeles del enrutador |
| Permisos | Modo por defecto, carpetas y aplicaciones autorizadas, registro de auditoría |
| Cerebro | Carpeta común, qué entra directo y qué como propuesta, consolidación programada, modelo de vectores |
| Voz | Micrófono, altavoz, voz elegida, velocidad, prueba de escucha, atajo |
| Arneses | Fichas de permiso, tabla de reparto |
| Conectores | Lista y permisos |
| Apariencia | Tema, densidad, movimiento |
| Avanzado | Registros, copias de seguridad, restablecer |

## Panel Memoria
Es la cara del cerebro y una prioridad del proyecto (D-008). Debe verse vivo, como neuronas, no como un diagrama técnico.

### Vistas
| Vista | Muestra |
|---|---|
| Global | Todo el cerebro o lo filtrado |
| Foco | Una página y sus vecinos a 1 o 2 saltos |
| Revisión | Propuestas, dudas, contradicciones, huérfanas |
| Crecimiento | Línea de tiempo: se arrastra y el cerebro crece día a día |
| Lista | Las mismas páginas en tabla, para buscar rápido |

### Lo que significa cada rasgo
| Rasgo | Significado |
|---|---|
| Color | Tipo de página |
| Tamaño | Número de conexiones |
| Brillo | Uso reciente |
| Pulso | El asistente la está leyendo o escribiendo ahora |
| Borde discontinuo | Propuesta sin validar |
| Apagado | Obsoleta |
| Línea gruesa | Enlace usado muchas veces |
| Grupo aparte | Huérfanas |
| Halo de color | Cerebro al que pertenece (global o proyecto) |

Cuando el asistente consulta el cerebro durante una respuesta, las páginas usadas se iluminan en vivo. Así se ve qué sabe y de dónde lo saca.

### Controles
Buscar · Filtros (tipo, cerebro, estado, etiqueta, autor, fecha) · Ingerir fuente · Nueva página · Consolidar ahora · Limpieza · Propuestas (n) · Dudas (n) · Reconstruir índice · Exportar.

### Inspector de página
Título, tipo, estado y confianza; contenido; enlaces entrantes y salientes; fuente original; versiones con autor; veces usada y última vez; botones Editar, Enlazar, Fusionar con, Marcar obsoleta, Abrir original.

### Tarjeta de propuesta
Qué cambia (diff), de dónde sale, quién lo propone. Botones: Aceptar, Corregir, Rechazar, Aceptar todas las de este tipo.

### Rendimiento
Fluido con 5000 páginas: se dibuja en lienzo, se agrupan los nodos lejanos y se respeta la preferencia de movimiento reducido.

## Estados obligatorios
Todo control con datos tiene: vacío, cargando, error con causa, sin permiso y demo.
