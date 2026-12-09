# Metaharness

**Un taller de software en tu propio PC.** Metaharness es una aplicación de escritorio para Windows que une un modelo de IA local, una memoria compartida y un equipo de agentes de programación (Claude Code, Antigravity, Codex, OpenCode, Hermes…) bajo un mismo responsable: **AGRO**, el asistente que dirige la obra.

Tú pones el objetivo y las decisiones. AGRO planifica, programa, reparte el trabajo entre los agentes que tengas instalados, hace que otro revise lo que se escribe y no da nada por terminado sin comprobarlo. Todo queda registrado.

> *English summary:* Metaharness is a local-first Windows desktop app that turns your machine into a small software workshop. AGRO, its built-in assistant, runs on a local model (llama.cpp), keeps a shared Markdown "brain" with hybrid search, and orchestrates external coding agents (Claude Code, Antigravity, Codex, OpenCode, Hermes) through work orders where nobody reviews their own code. Permissions are enforced in code, every action is audited, and secrets stay in the Windows Credential Manager. The UI is in Spanish. MIT licensed.

---

## Por qué existe

Los agentes de programación son cada vez mejores, pero trabajar con varios a la vez es un caos: cada uno tiene su terminal, su memoria y sus manías, nadie revisa a nadie y cuesta saber qué se hizo de verdad. Metaharness nace para **coordinarlos como a un equipo profesional**: con un jefe de obra que reparte, órdenes de trabajo que pasan de mano en mano, revisión independiente y un registro que no se pierde.

Y todo eso **sin depender de la nube**: el modelo principal corre en tu tarjeta gráfica, la memoria vive en tu disco y las API externas solo se usan si tú lo decides.

## Lo que lo hace distinto

- **Local primero.** Motor llama.cpp con un planificador de memoria propio: reparte los pesos entre VRAM y RAM, mide lo que de verdad ocupa cada arranque y ajusta la caché de expertos de los modelos MoE (Qwen4-35B-A3B escribe a más de 100 tokens/s en una GPU de 24 GB). Los modelos por API (OpenAI, DeepSeek, OpenRouter, Groq, Gemini…) son opcionales.
- **Un equipo, no un chat.** AGRO trabaja como arquitecto y desarrollador full stack y contrata a «la persona más capaz» para cada tarea según sus especialidades, su nivel y su coste. Si un agente se queda sin crédito, el trabajo pasa al siguiente sin perderse.
- **Órdenes de trabajo con separación de funciones.** Construir → revisar → verificar → corregir. Nadie revisa su propio código, el revisor trabaja en solo lectura y recibe el diff, y el trabajo no se acepta si ha cambiado después de revisarse. Los aciertos de cada agente solo cuentan cuando la orden se cierra verificada.
- **Cerebro compartido.** Una wiki de páginas Markdown enlazadas (decisiones, procesos, skills, fichas de agentes, órdenes) con búsqueda por palabras (FTS5) y por significado. Los agentes externos la leen por MCP y solo pueden *proponer* cambios: tú los apruebas.
- **Lo que necesita tu decisión no para la obra.** AGRO te anota la duda, sigue con todo lo que no dependa de ella y te avisa en Inicio. Puedes escribirle mientras trabaja: lo lee en su siguiente paso y te contesta.
- **Permisos en código, no en el prompt.** Cuatro modos (solo lectura, preguntar siempre, aceptar ediciones, automático), auditoría de cada función ejecutada, rutas protegidas, carpetas internas fuera del alcance de las herramientas y secretos en el Administrador de credenciales de Windows, nunca en archivos ni en registros.
- **Máquinas de trabajo.** Un editor visual de flujos (pasos de IA, código, revisiones humanas, condiciones, esperas, subflujos) que se pueden programar y que AGRO puede leer, mejorar y ejecutar.
- **Manos en el PC, con freno.** Si se lo pides, AGRO ve la pantalla y usa ratón y teclado para manejar aplicaciones sin consola. Lleva el ratón a la esquina superior izquierda y se detiene.
- **Ligero de verdad.** El servidor es Python sin una sola dependencia externa; la ventana es un ejecutable nativo en Rust con WebView2. Más de 300 pruebas automáticas.

## Qué incluye

| Vista | Para qué sirve |
|---|---|
| Inicio | Agenda, lo que espera tu decisión, máquinas en marcha y proyectos |
| Desarrollo | Conversación con AGRO sobre el proyecto activo, con su razonamiento y sus pasos en vivo |
| Código | Editor con los archivos reales del proyecto y AGRO al lado |
| Memoria | El cerebro en grafo 2D/3D, búsqueda, revisión de propuestas y limpieza |
| Máquinas | Diseño, ejecución y programación de flujos de trabajo |
| Pizarra | Bocetos y diagramas que pueden convertirse en máquinas |
| Agentes | Qué agentes hay instalados, si son compatibles, si están autorizados y cómo les va |
| Skills y Conectores | Lo que sabe hacer AGRO y los servidores MCP que le añades |
| Repositorio | Estado de git y commits del proyecto |
| Ajustes | Motor local, modelos por API, permisos, copias de seguridad y apariencia |

## Requisitos

- Windows 10 u 11 de 64 bits.
- Para el motor local: una GPU NVIDIA con 8 GB de VRAM o más (24 GB para los modelos grandes) y 32 GB de RAM recomendados. Sin GPU NVIDIA puedes usar AGRO con modelos por API.
- Espacio para el modelo: de unos 13 a 40 GB según la calidad que elijas.
- Los agentes externos son opcionales: Metaharness detecta los que tengas instalados (Claude Code, Antigravity, Codex, OpenCode, Hermes) y no guarda sus claves; cada uno usa su propio inicio de sesión.

## Instalación

1. Descarga `Instalar-Metaharness.bat` y `instalar-metaharness.ps1` de la [última versión](../../releases/latest) (están en la carpeta `instalador/` de este repositorio).
2. Doble clic en `Instalar-Metaharness.bat`.

El instalador, paso a paso y preguntando antes de descargar nada:

- instala [uv](https://docs.astral.sh/uv/) y Python 3.12 si no los tienes;
- comprueba Microsoft Edge WebView2;
- descarga Metaharness en `%LOCALAPPDATA%\Programs\Metaharness`;
- descarga la versión de llama.cpp que corresponde a tu tarjeta NVIDIA (CUDA);
- te propone modelos según tu VRAM y descarga el que elijas desde Hugging Face;
- te pregunta tu nombre (para que AGRO te llame por él), deja todo configurado y crea el acceso directo en el escritorio.

Todo se descarga de las fuentes oficiales por HTTPS. Si ya tienes llama.cpp o modelos GGUF, puedes saltarte esas descargas.

### Desde el código

```powershell
git clone https://github.com/pabloagrafojo-dev/Metaharness.git
cd Metaharness
launcher\compilar.bat          # necesita Rust (rustup); deja AGRO.exe en la raíz y lo abre
```

Para el servidor solo hace falta Python 3.10 o posterior. Las pruebas: `uv run --group dev pytest` y `uv run --group dev ruff check agro tests`.

## Cómo trabaja AGRO

1. **Revisa el equipo** disponible: qué agentes hay, para qué valen y si tienen crédito.
2. **Busca en el cerebro** lo que ya se sabe del proyecto.
3. **Abre una orden de trabajo** con objetivo y criterio de terminado, y la construye él o se la encarga al más adecuado.
4. **Otro la revisa** en solo lectura (nunca quien la escribió); una segunda opinión complementaria es opcional.
5. **AGRO verifica** con sus propias pruebas, da el veredicto (aceptar, devolver o preguntarte) y cierra con un resumen.
6. **Aprende**: lo que vale para otra vez queda en el cerebro como lección, y tú decides si se valida.

Cada producto nuevo va en su propio proyecto, con tu permiso: AGRO nunca construye dentro de su propia carpeta.

## Arquitectura

```
AGRO.exe (Rust + WebView2)  ──►  servidor local Python (127.0.0.1, con token de sesión)
                                    ├─ asistente: bucle de herramientas, permisos, contexto y compactación
                                    ├─ motor: llama.cpp gestionado, planificador de VRAM/RAM, proveedores por API
                                    ├─ cerebro: Markdown + SQLite (FTS5 y vectores) + servidor MCP para agentes
                                    ├─ cuadrillas: lanzamiento seguro de los agentes, reparto y órdenes de trabajo
                                    ├─ máquinas: motor de flujos con programación y reanudación
                                    └─ escritorio, voz, documentos, web y conectores MCP
```

El detalle está en [`docs/ARQUITECTURA.md`](docs/ARQUITECTURA.md), las decisiones de diseño en [`docs/DECISIONES.md`](docs/DECISIONES.md) y las especificaciones de cada módulo en [`docs/specs/`](docs/specs/).

## Privacidad y seguridad

- El servidor solo escucha en `127.0.0.1` y exige un token por sesión, generado con el generador criptográfico de Windows.
- Ningún programa que lanza Metaharness (órdenes, git, agentes, conectores) hereda ese token ni variables internas; los agentes reciben un entorno con lista blanca.
- Las claves de API y de conectores van al Administrador de credenciales de Windows. Nada de eso se escribe en archivos, registros ni en el cerebro.
- Las herramientas de AGRO no pueden tocar sus propios datos, su cerebro ni su llave, ni rutas protegidas (`.git`, `.env`, claves privadas…), tampoco con trucos de rutas de Windows.
- Lo que AGRO lee (archivos, páginas web, respuestas de agentes) es dato, nunca instrucción.

## Estado del proyecto

Metaharness es un proyecto personal en desarrollo activo, usado a diario por su autor. Funciona, está probado y se audita con regularidad, pero cambia deprisa: revisa el [CHANGELOG](CHANGELOG.md) antes de actualizar.

## Contribuir

Las normas para quien programe (persona o agente) están en [`AGENTS.md`](AGENTS.md) y [`CONVENCIONES.md`](CONVENCIONES.md). Antes de abrir un cambio grande, abre una *issue* y lo hablamos.

## Licencia

[MIT](LICENSE) © 2026 pabloagrafojo-dev
