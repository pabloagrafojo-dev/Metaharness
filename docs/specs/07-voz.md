# Especificación 07 · Voz

Rama R6. Código en `agro/voice/`.

## Objetivo (D-007)
Hablar con el asistente como con un encargado: se pulsa un botón, se conversa con sus rondas de preguntas y respuestas, y cuando está claro se pone a trabajar. Voz natural, rápida y expresiva.

Metas medibles:
- Menos de 1 segundo entre que el usuario calla y empieza a sonar la respuesta.
- El usuario puede interrumpir y el asistente calla en menos de 300 ms.
- Voz elegida por el usuario en una prueba de escucha, no por una tabla.

## Cadena
Micrófono, cancelación de eco, detector de voz, detector de fin de turno, transcripción en streaming, asistente en streaming, troceado por frases, síntesis en streaming, altavoz.

| Archivo | Responsabilidad |
|---|---|
| `audio.py` | Entrada y salida de audio, cancelación de eco |
| `turns.py` | Detector de voz y de fin de turno, interrupciones |
| `stt.py` | Transcripción, con drivers intercambiables |
| `tts.py` | Síntesis, con drivers intercambiables |
| `speech_text.py` | Convierte la respuesta en texto para hablar |
| `session.py` | Estado de la conversación de voz |

## Restricción de hardware
Qwen4 ocupa casi toda la VRAM. Por defecto la voz corre en CPU. Si el motor de voz elegido necesita GPU, el planificador del motor le reserva VRAM y lo descuenta del modelo (especificación 01).

## Candidatos a probar en el PC del usuario
| Pieza | Candidatos | Nota |
|---|---|---|
| Transcripción | Parakeet TDT, faster-whisper | Los dos funcionan en CPU |
| Voz | Qwen3-TTS, Chatterbox Multilingual, PocketTTS, Kokoro | De más expresivo y pesado a más ligero |
| Voz por API | Un proveedor en tiempo real | Solo si el usuario lo aprueba (P-003) |

Prueba de escucha: cinco frases en español (una pregunta, una explicación, una cifra, un aviso, una frase larga) con cada candidato, sin decir cuál es cuál. El usuario puntúa naturalidad y se mide la latencia. Gana la mejor nota que cumpla la meta de tiempo.

## Modos
| Modo | Cómo se activa | Comportamiento |
|---|---|---|
| Dictado | Botón de micrófono del chat, o mantener una tecla | Transcribe al cuadro de texto |
| Conversación | Botón Conversar, o atajo global | Manos libres, por turnos, con interrupción |
| Lectura | Botón de altavoz en una respuesta | Lee esa respuesta |

Estados visibles del botón Conversar: en reposo, escuchando, pensando, hablando, trabajando.

## Cómo conversa
- Respuestas habladas cortas, como una persona. El detalle queda en pantalla.
- No lee código, tablas ni rutas: dice qué ha dejado en pantalla.
- Rondas de preguntas: una pregunta cada vez, las importantes primero.
- Antes de trabajar resume lo entendido en una frase y espera el visto bueno.
- Mientras trabaja guarda silencio. Habla al terminar, al necesitar una decisión o si el usuario pregunta cómo va.
- Se puede hablar mientras trabaja: "para", "cómo vas", "cambia esto".
- Lo dicho por voz es un mensaje del usuario a todos los efectos, también para permisos (especificación 03).

## Texto para hablar
La respuesta escrita y la hablada no son el mismo texto. `speech_text.py` quita el formato, convierte cifras, siglas y unidades a español hablado, y parte por frases para que la voz empiece antes de que el modelo termine.

## Aceptación
- Una conversación de cinco turnos sin tocar el teclado termina con el asistente lanzando un flujo.
- Interrumpirle a mitad de frase le hace callar y escuchar.
- Con Qwen4 cargado, la voz no provoca falta de VRAM.
- Una orden que exige permiso explícito no se ejecuta con un "sí" suelto.
