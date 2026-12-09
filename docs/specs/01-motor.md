# Especificación 01 · Motor

Rama R1. Código en `agro/engine/`.

## Objetivo medible
Qwen4-35B-A3B escribiendo a 120 tok/s o más en la RTX 4090 (24 GB) con 64 GB de RAM, arrancado y parado desde AGRO, con el reparto visible en pantalla.

## Punto de partida (comprobado el 2026-12-08)
- llama.cpp build 13045 con CUDA en `C:\Users\el usuario\llama.cpp`.
- Lanzador `Qwen4-Hermes.ps1`: reparto estático con `--n-cpu-moe`, sin caché de expertos, tabla n-gram residente en RAM, sin MTP (su comentario cita un fallo de CUDA, llama.cpp #33673), contexto 131072, KV en q8_0.
- Medición del 7 de diciembre con ese lanzador: 108 tok/s.
- El modelo no está en disco (P-001).
- Existe `C:\Users\el usuario\.strata`: el motor Strata estuvo instalado. Hay que comprobar versión.

## Palancas de velocidad, por orden de prueba
1. Caché de expertos en GPU (`--moe-cache-mib`) con los expertos en RAM.
2. Cuantización que quepa entera en 24 GB con su contexto.
3. Borrador MTP, solo si el fallo de CUDA ya está resuelto en la versión instalada.
4. Tamaño de contexto y cuantización de la caché KV.
5. Motor Strata por su ruta GGUF con caché de expertos automática.

Cada opción se confirma con el `--help` del binario instalado antes de usarla.

## Datos

```python
@dataclass(frozen=True)
class Model:
    id: str                    # "qwen4-35b-a3b-q4_k_m"
    path: Path                 # primer fragmento GGUF
    architecture: str
    quantization: str
    tensor_groups: dict[str, int]   # MiB por grupo: trunk, experts, ngram_table, mmproj, mtp
    expert_layers: int
    context_max: int
    vision: bool

@dataclass(frozen=True)
class Profile:
    engine: Literal["llama", "strata"]
    model_id: str
    context: int
    expert_layers_on_cpu: int
    expert_cache_mib: int
    ngram_table: Literal["ram", "disk"]
    kv_cache_type: str
    mtp_draft_tokens: int
    vram_reserve_mib: int
    origin: Literal["measured", "model_repo", "community", "computed"]
    source_url: str | None

@dataclass(frozen=True)
class Measurement:
    profile: Profile
    write_tps: float
    read_tps: float
    first_token_ms: int
    vram_peak_mib: int
    ram_peak_mib: int
    engine_version: str
    measured_at: datetime
```

## Contrato de un driver

```python
class EngineDriver(Protocol):
    def version(self) -> str: ...
    def command(self, model: Model, profile: Profile) -> list[str]: ...
    def start(self, model: Model, profile: Profile) -> EngineProcess: ...
    def health(self) -> EngineHealth: ...
    def stop(self) -> None: ...
```

`start` no devuelve hasta que el servidor responde o falla, y si falla entrega las últimas líneas del registro del motor.

## Reglas
- Un solo modelo local cargado. Cambiar de modelo descarga el anterior.
- Motor predeterminado: llama. Strata pasa a predeterminado para un modelo cuando su mejor medición supera a la de llama en un 10 % o cuando llama no lo carga.
- El planificador nunca deja menos de `vram_reserve_mib` libres (1024 por defecto) y descuenta la reserva de voz si la voz usa GPU.
- Orden de sugerencia: medición propia, receta del repositorio del modelo, receta de la comunidad, cálculo.
- Una receta de la comunidad guarda su URL y el hardware en que se midió. Solo se sugiere si el hardware es comparable.
- Si falta un archivo del modelo, el arranque se detiene con un mensaje que dice qué archivo falta. No se reintenta en bucle.
- Los modelos propios van en `models/<nombre>/`. Los de otras carpetas se registran por ruta y no se copian.

## Banco de pruebas
Tres pasadas tras un calentamiento. Escritura: 600 tokens de respuesta. Lectura: prompt de unos 5000 tokens. Se guarda la mediana. La tabla comparativa muestra motor, perfil, tok/s, primer token, VRAM y RAM.

## Proveedores por API
Cualquier servicio compatible con OpenAI se añade con URL, clave y lista de modelos. Preajustes: OpenAI, DeepSeek, Google, OpenRouter (incluye modelos gratuitos), Anthropic. Cada proveedor declara coste por millón de tokens para poder poner límites de gasto.

Las suscripciones sin clave de API (ChatGPT, Antigravity) no son proveedores: entran como arneses (especificación 06).

## Papeles del enrutador
| Papel | Uso | Predeterminado |
|---|---|---|
| principal | Conversación y trabajo | Qwen4 local |
| rápido | Clasificar, titular, resumir | El mismo modelo local |
| visión | Capturas e imágenes | Qwen4 con su mmproj |
| embeddings | Vectores del cerebro | Modelo pequeño en CPU |
| revisor | Revisión con modelo distinto | Un modelo por API |

## Panel Motor (Ajustes)
- Selector de motor: llama, Strata.
- Selector de modelo, con origen (local, ruta externa, API).
- Tarjeta "Perfil sugerido" con su origen y enlace a la fuente.
- Mandos: contexto, capas de expertos en RAM, caché de expertos, tabla n-gram (RAM o disco), caché KV, borrador MTP, reserva de VRAM.
- Barras en vivo de VRAM y RAM con el desglose por grupo de tensores.
- Botones: Arrancar, Parar, Medir, Guardar perfil, Restaurar sugerido, Ver registro del motor.
- Tabla de mediciones guardadas.

## Aceptación
- Con el modelo en disco, Arrancar levanta Qwen4 en menos de 2 minutos y la barra superior muestra modelo, motor y tok/s reales.
- Medir produce la tabla con llama y con Strata.
- El perfil ganador queda como predeterminado y sobrevive a un reinicio.
- Hermes responde con Qwen4 usando el servidor que gestiona AGRO.
