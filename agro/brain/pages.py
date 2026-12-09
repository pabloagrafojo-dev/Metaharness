"""Páginas del cerebro: Markdown con cabecera, una idea por página, escritas para que un agente las aplique."""
from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass, field, replace
from datetime import date

# tipo: (carpeta, nombre visible, prefijo del id)
TYPES = {
    "concepto": ("conceptos", "Concepto", "con"),
    "decision": ("decisiones", "Decisión", "dec"),
    "proceso": ("procesos", "Proceso", "proc"),
    "arquitectura": ("arquitectura", "Arquitectura", "arq"),
    "skill": ("skills", "Skill", "skill"),
    "herramienta": ("herramientas", "Herramienta", "herr"),
    "agente": ("agentes", "Agente", "agente"),
    "orden": ("ordenes", "Orden de trabajo", "orden"),
    "preferencia": ("preferencias", "Preferencia", "pref"),
    "fuente": ("fuentes", "Fuente", "fuente"),
    "sesion": ("sesiones", "Sesión", "sesion"),
    "pregunta": ("preguntas", "Pregunta resuelta", "preg"),
}
STATUSES = ("borrador", "propuesta", "validada", "obsoleta")
LIST_FIELDS = ("etiquetas", "enlaces")
HEADER = re.compile(r"\A---\n(.*?)\n---\n?(.*)\Z", re.DOTALL)
PAGE_ID = re.compile(r"[a-z0-9][a-z0-9-]{0,120}")
# Saltos de línea que partirían la cabecera: cualquiera de ellos en un valor inyectaría campos nuevos.
LINE_BREAKS = re.compile(r"[\r\n\v\f\x1c-\x1e\x85\u2028\u2029]+")


class PageError(ValueError):
    """La página no tiene un formato válido."""


@dataclass
class Page:
    id: str
    type: str
    title: str
    description: str = ""
    body: str = ""
    tags: list[str] = field(default_factory=list)
    links: list[str] = field(default_factory=list)
    status: str = "validada"
    author: str = "asistente"
    source: str = ""
    created: str = field(default_factory=lambda: date.today().isoformat())

    def __post_init__(self) -> None:
        if not PAGE_ID.fullmatch(self.id):
            raise PageError(f"Identificador de página no válido: {self.id!r} (minúsculas, cifras y guiones).")
        if self.type not in TYPES:
            raise PageError(f"Tipo de página desconocido: {self.type}")
        if self.status not in STATUSES:
            raise PageError(f"Estado desconocido: {self.status}")
        if not self.title.strip():
            raise PageError("La página necesita un título.")

    @property
    def folder(self) -> str:
        return TYPES[self.type][0]

    @property
    def type_name(self) -> str:
        return TYPES[self.type][1]


def slug(text: str, limit: int = 60) -> str:
    plain = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "-", plain).strip("-")[:limit].strip("-") or "pagina"


def new_page(type_: str, title: str, **values: object) -> Page:
    if type_ not in TYPES:
        raise PageError(f"Tipo de página desconocido: {type_}")
    return Page(id=f"{TYPES[type_][2]}-{slug(title)}", type=type_, title=title.strip(), **values)  # type: ignore[arg-type]


def render(page: Page) -> str:
    header = {
        "id": page.id, "tipo": page.type, "titulo": page.title, "descripcion": page.description,
        "etiquetas": page.tags, "enlaces": page.links, "estado": page.status, "autor": page.author,
        "fuente": page.source, "creada": page.created,
    }
    lines = [f"{key}: {_format(value)}" for key, value in header.items()]
    return "---\n" + "\n".join(lines) + "\n---\n" + page.body.strip() + "\n"


def parse(text: str) -> Page:
    match = HEADER.match(text.replace("\r\n", "\n"))
    if not match:
        raise PageError("Falta la cabecera entre líneas ---.")
    values: dict[str, object] = {}
    for line in match.group(1).split("\n"):
        key, separator, raw = line.partition(":")
        if not separator:
            continue
        if key.strip() in values:
            raise PageError(f"El campo {key.strip()} aparece dos veces en la cabecera.")
        values[key.strip()] = _value(key.strip(), raw.strip())
    try:
        return Page(id=str(values["id"]), type=str(values["tipo"]), title=str(values["titulo"]),
                    description=str(values.get("descripcion", "")), body=match.group(2).strip(),
                    tags=list(values.get("etiquetas", [])), links=list(values.get("enlaces", [])),  # type: ignore[arg-type]
                    status=str(values.get("estado", "validada")), author=str(values.get("autor", "")),
                    source=str(values.get("fuente", "")), created=str(values.get("creada", "")))
    except KeyError as missing:
        raise PageError(f"Falta el campo {missing} en la cabecera.") from missing


def with_links(page: Page, extra: list[str]) -> Page:
    return replace(page, links=sorted(set(page.links) | set(extra)))


def _format(value: object) -> str:
    """Una sola línea por campo. En las listas, la coma y los corchetes separan: dentro de un elemento no caben."""
    if isinstance(value, list):
        items = (re.sub(r"[,\[\]]", " ", _one_line(item)).strip() for item in value)
        return "[" + ", ".join(item for item in items if item) + "]"
    return _one_line(value)


def _one_line(value: object) -> str:
    return LINE_BREAKS.sub(" ", str(value))


def _value(key: str, raw: str) -> object:
    if key in LIST_FIELDS:
        inner = raw.strip("[]")
        return [item.strip() for item in inner.split(",") if item.strip()]
    return raw
