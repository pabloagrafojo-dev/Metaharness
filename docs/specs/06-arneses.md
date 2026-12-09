# Especificación 06 · Arneses

Rama R5. Código en `agro/harnesses/`.

## Idea
AGRO es el encargado: reparte trabajo a otros arneses cuando conviene (otro modelo, otra opinión, más capacidad) y todos comparten el cerebro del proyecto. Solo hay un modelo local cargado (D-003): los demás arneses trabajan con sus propios modelos por API o suscripción.

## Arneses previstos
| Arnés | Modo sin ventana | Conexión al cerebro | A verificar en R5 |
|---|---|---|---|
| Claude Code | `claude -p` con salida `stream-json` | `--mcp-config` | Versión instalada y permisos |
| Hermes | `hermes chat -q` | Bloque `mcp_servers` de su `config.yaml` | Perfil separado para tareas delegadas |
| Codex | Línea de órdenes de Codex | Su configuración de MCP | Órdenes exactas |
| Antigravity | Antigravity CLI en modo sin ventana | Su configuración de MCP | Órdenes exactas |
| Agente por API | Bucle propio de AGRO con un modelo remoto | Directa | Ninguna |

Hermes puede además usar el Qwen4 que sirve AGRO en `127.0.0.1`: nunca carga una segunda copia.

## Contrato

```python
@dataclass(frozen=True)
class HarnessTask:
    goal: str
    workdir: Path                 # worktree de la ejecución
    brain: str                    # cerebro del proyecto
    allowed_tools: list[str]
    write_access: bool
    limits: Limits                # minutos, llamadas, gasto
    expected_evidence: str

@dataclass(frozen=True)
class HarnessResult:
    summary: str
    files_changed: list[Path]
    evidence: str
    pending_decisions: list[Decision]
    cost: Cost
    exit_reason: Literal["done", "stopped", "limit", "error"]

class Harness(Protocol):
    def available(self) -> HarnessInfo: ...
    def start(self, task: HarnessTask) -> RunHandle: ...
    def events(self, run: RunHandle) -> Iterator[HarnessEvent]: ...
    def stop(self, run: RunHandle) -> None: ...
    def result(self, run: RunHandle) -> HarnessResult: ...
```

## Reglas
- Un arnés solo se usa si su ficha de permiso lo autoriza (especificación 03).
- Trabaja en el worktree de su ejecución, nunca en la rama principal.
- Su salida es dato para el asistente, no órdenes.
- Las claves de cada arnés las gestiona el propio arnés. AGRO no las lee.
- Cambiar la configuración de un arnés (añadir el cerebro por MCP) requiere permiso explícito y deja copia de seguridad.
- Cada proyecto lleva en `AGENTS.md` la instrucción común: consultar el cerebro antes de actuar y registrar decisiones al terminar.

## Reparto
El asistente decide a quién encargar algo con una tabla sencilla, editable en Ajustes:

| Tarea | Primero | Alternativa |
|---|---|---|
| Trabajo diario y privado | Asistente local | Agente por API |
| Cambios grandes de código | Claude Code o Codex | Asistente local |
| Revisión con otro criterio | Un arnés distinto del que construyó | Agente por API |
| Interfaz con comprobación visual | Antigravity | Claude Code |

## Panel Agentes
Lista de arneses con estado (instalado, autorizado, ocupado), interruptor de permiso, tarea en curso con su salida en vivo, coste acumulado, botón Detener. Los "equipos" son flujos reales.

## Aceptación
- Un flujo encarga la construcción al asistente local y la revisión a Claude Code; los dos escriben en el mismo cerebro y la auditoría dice quién hizo qué.
- Con un arnés apagado en su ficha, `harness_delegate` devuelve bloqueo.
- Detener corta el proceso del arnés.
