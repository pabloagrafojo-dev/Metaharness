"""Ver imágenes del proyecto: capturas, diseños, diagramas. El modelo las recibe con su módulo de visión."""
from __future__ import annotations

from typing import Any

from ..agent import images
from ..agent.sessions import ACTIVE_SESSION
from ..policy.modes import Risk
from ..workspace.project import Workspace
from .base import Tool, ToolError


def view_image(workspace: Workspace, args: dict[str, Any]) -> str:
    session = ACTIVE_SESSION.get()
    if session is None:
        raise ToolError("Ver imágenes solo funciona dentro de una conversación.")
    path = workspace.resolve(str(args["path"]))
    if not path.is_file():
        raise ToolError(f"No existe el archivo {args['path']}.")
    if path.suffix.lower() not in images.TYPES:
        raise ToolError(f"Formatos de imagen: {', '.join(sorted(images.TYPES))}.")
    if path.stat().st_size > images.MAX_BYTES:
        raise ToolError("La imagen pasa de 6 MB; pide al usuario una más pequeña.")
    session.attachments.append(images.message_for(path, workspace.relative(path)))
    return f"{args['path']}: la imagen te llega en el siguiente mensaje."


TOOLS = (
    Tool("ver_imagen", "Mira una imagen del proyecto (png, jpg, webp o gif, hasta 6 MB): capturas, diseños, "
         "diagramas, fotos de pizarra. Describe solo lo que ves; si no se distingue algo, dilo.",
         {"path": {"type": "string", "description": "Ruta relativa al proyecto"}}, ("path",), Risk.READ,
         view_image, "path"),
)
