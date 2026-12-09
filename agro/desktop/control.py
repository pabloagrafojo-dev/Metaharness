"""Control del PC por encima de Windows: capturas escaladas, coordenadas, freno de emergencia y límites.

El modelo ve capturas reducidas y da coordenadas sobre ellas; aquí se traducen a píxeles reales con la
geometría de la última captura de esa conversación. Antes de cada acción se mira el freno: si el usuario lleva el
ratón a la esquina superior izquierda, AGRO para. Y AGRO nunca toca su propia ventana: ahí están los permisos."""
from __future__ import annotations

import re
import threading
import time
import unicodedata
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from . import png

MAX_WIDTH = 1280
BRAKE_PIXELS = 3
SETTLE_S = 0.35            # lo que tarda una ventana en reaccionar antes de volver a mirar
TYPE_PAUSE_S = 0.004
OWN_PROGRAMS = {"agro.exe"}
# La interfaz de AGRO abierta en un navegador se llama «AGRO» o «AGRO - Chrome»: tampoco se toca.
OWN_TITLE = re.compile(r"^\s*AGRO\s*(?:$|[-–—|·]\s)")
MAX_TYPED = 4_000
FORBIDDEN_KEYS = {frozenset(combo.split("+")) for combo in (
    "win+r", "win+x", "win+l", "win+e", "ctrl+alt+delete", "ctrl+alt+supr", "ctrl+alt+del", "alt+f4",
    "ctrl+shift+esc", "ctrl+shift+escape", "control+alt+delete", "control+alt+supr")}
KEYS = {"ctrl": (0x11, False), "control": (0x11, False), "shift": (0x10, False), "mayus": (0x10, False),
        "alt": (0x12, False), "win": (0x5B, True), "enter": (0x0D, False), "intro": (0x0D, False),
        "esc": (0x1B, False), "escape": (0x1B, False), "tab": (0x09, False), "backspace": (0x08, False),
        "retroceso": (0x08, False), "delete": (0x2E, True), "supr": (0x2E, True), "insert": (0x2D, True),
        "space": (0x20, False), "espacio": (0x20, False), "up": (0x26, True), "arriba": (0x26, True),
        "down": (0x28, True), "abajo": (0x28, True), "left": (0x25, True), "izquierda": (0x25, True),
        "right": (0x27, True), "derecha": (0x27, True), "home": (0x24, True), "inicio": (0x24, True),
        "end": (0x23, True), "fin": (0x23, True), "pageup": (0x21, True), "pagedown": (0x22, True),
        **{f"f{number}": (0x6F + number, False) for number in range(1, 13)}}


class ControlError(ValueError):
    """La acción no se puede hacer: falta una captura, se pide algo fuera de la pantalla o actuó el freno."""


@dataclass(frozen=True)
class View:
    """Qué zona real de la pantalla muestra una captura y a qué tamaño."""
    x: int
    y: int
    width: int
    height: int
    shown_width: int
    shown_height: int

    def to_screen(self, shown_x: float, shown_y: float) -> tuple[int, int]:
        if not (0 <= shown_x < self.shown_width and 0 <= shown_y < self.shown_height):
            raise ControlError(f"El punto ({shown_x}, {shown_y}) está fuera de la captura "
                               f"({self.shown_width}×{self.shown_height}).")
        return (self.x + round(shown_x * self.width / self.shown_width),
                self.y + round(shown_y * self.height / self.shown_height))


_views: dict[str, View] = {}
_lock = threading.Lock()
_backend: Any = None


def backend() -> Any:
    global _backend
    if _backend is None:
        try:
            from .windows import Windows
        except ImportError as error:
            raise ControlError("El control del PC solo funciona en Windows.") from error
        _backend = Windows()
    return _backend


def look(session_id: str, region: dict[str, float] | None = None, everything: bool = False) -> tuple[bytes, View]:
    """Captura la pantalla (o una zona de la última captura, para verla de cerca) y la guarda como vista actual."""
    desktop = backend()
    if region:
        previous = _view(session_id)
        left, top = previous.to_screen(region["x"], region["y"])
        right, bottom = previous.to_screen(min(region["x"] + region["ancho"], previous.shown_width - 1),
                                           min(region["y"] + region["alto"], previous.shown_height - 1))
        x, y, width, height = left, top, max(1, right - left), max(1, bottom - top)
    else:
        x, y, width, height = desktop.screen(everything)
    scale = min(1.0, MAX_WIDTH / width) if not region else min(MAX_WIDTH / width, 2.0)
    shown_width, shown_height = max(1, round(width * scale)), max(1, round(height * scale))
    pixels = desktop.capture(x, y, width, height, shown_width, shown_height)
    view = View(x, y, width, height, shown_width, shown_height)
    with _lock:
        _views[session_id] = view
    return png.from_bgra(pixels, shown_width, shown_height), view


def mouse(session_id: str, action: str, x: float, y: float, to_x: float | None = None, to_y: float | None = None,
          clicks: int = 3) -> str:
    desktop = backend()
    _check_brake()
    view = _view(session_id)
    target = view.to_screen(x, y)
    _refuse_own_window(desktop.window_at(*target))
    desktop.move(*target)
    if action == "mover":
        pass
    elif action in ("clic", "doble_clic", "clic_derecho", "clic_central"):
        button = {"clic_derecho": "right", "clic_central": "middle"}.get(action, "left")
        for _ in range(2 if action == "doble_clic" else 1):
            desktop.button(button, True)
            desktop.button(button, False)
    elif action == "arrastrar":
        if to_x is None or to_y is None:
            raise ControlError("Para arrastrar hace falta el punto de destino (x2, y2).")
        end = view.to_screen(to_x, to_y)
        _refuse_own_window(desktop.window_at(*end))      # tampoco se suelta nada sobre AGRO
        desktop.button("left", True)
        try:
            _glide(desktop, target, end)
        finally:      # el botón nunca se queda pulsado
            desktop.button("left", False)
    elif action == "rueda":
        desktop.wheel(-clicks, False)     # positivo: bajar la página, como la rueda hacia ti
    else:
        raise ControlError(f"Acción de ratón desconocida: {action}.")
    time.sleep(SETTLE_S)
    return f"{action} en ({x}, {y}) de la captura"


def keyboard(text: str = "", keys: str = "", into: str = "") -> str:
    """Escribe o pulsa teclas en la ventana del frente. Con `into` (parte del título), solo si la del frente es
    esa: así no acaba en un documento del usuario lo que iba para otra ventana."""
    desktop = backend()
    _check_brake()
    if not into.strip():
        raise ControlError("Di en «ventana» el título (o parte) de la ventana donde va lo que escribes.")
    if len(into.strip()) < 3:
        raise ControlError("Di en «ventana» al menos tres letras del título: con menos, casa con cualquier ventana.")
    if len(text) > MAX_TYPED:
        raise ControlError(f"Como mucho {MAX_TYPED} caracteres por vez: para más, guarda un archivo y ábrelo.")
    if frozenset(_plain(keys.replace(" ", "")).split("+")) in FORBIDDEN_KEYS:
        raise ControlError(f"La combinación {keys} no la pulsa AGRO (abre ejecutar, sesión o cierra programas).")
    title = _front_matching(desktop, into)
    if keys:
        _press(desktop, keys)
        if text:      # una tecla como alt+tab cambia de ventana: antes de escribir se vuelve a comprobar
            title = _front_matching(desktop, into)
    for index, character in enumerate(text):
        if index % 20 == 19:
            _check_brake()      # el freno también corta un texto largo a medias
            _front_matching(desktop, into)       # y si otra ventana se pone delante, se deja de escribir
        if character == "\n":
            _tap(desktop, *KEYS["enter"])
        elif character == "\t":
            _tap(desktop, *KEYS["tab"])
        else:
            encoded = character.encode("utf-16-le")
            for index in range(0, len(encoded), 2):
                unit = int.from_bytes(encoded[index:index + 2], "little")
                desktop.unicode(unit, True)
                desktop.unicode(unit, False)
        time.sleep(TYPE_PAUSE_S)
    time.sleep(SETTLE_S)
    done = [f"teclas {keys}"] if keys else []
    done += [f"{len(text)} caracteres escritos"] if text else []
    return (", ".join(done) or "nada que pulsar") + (f" en «{title}»" if title else "")


def _front_matching(desktop: Any, into: str) -> str:
    front = desktop.foreground()
    _refuse_own_window(front)
    title = (front or {}).get("title", "")
    if _plain(into) not in _plain(title):
        raise ControlError(f"Al frente está «{title or 'ninguna ventana'}», no «{into}»: no he escrito nada. "
                           "Enfoca antes la ventana correcta con la función ventana.")
    return title


# Lo que «abrir» no lanza: rutas de red (filtran la identidad de Windows), direcciones y protocolos (el
# navegador va por sus funciones web) y guiones o instaladores, que ejecutarían código sin pasar por run_command.
RISKY_SUFFIXES = {".bat", ".cmd", ".ps1", ".psm1", ".vbs", ".vbe", ".js", ".jse", ".wsf", ".wsh", ".hta", ".scr",
                  ".msi", ".msp", ".reg", ".cpl", ".inf", ".pif", ".com", ".jar", ".url", ".library-ms",
                  ".settingcontent-ms", ".appref-ms"}


def launchable(target: str) -> str:
    target = target.strip().strip('"')
    if target.startswith(("\\\\", "//")) or "\\\\?\\" in target:
        raise ControlError("No se abren rutas de red ni rutas especiales de Windows.")
    if re.match(r"^[a-z][a-z0-9+.-]{1,}:", target, re.IGNORECASE):
        raise ControlError("No se abren direcciones ni protocolos desde aquí; para la web usa sus funciones.")
    if Path(target.rstrip(" .")).suffix.lower() in RISKY_SUFFIXES:
        raise ControlError("No se abren guiones, instaladores ni accesos web: si hace falta ejecutar algo, con "
                           "run_command y el permiso del usuario.")
    return target


def windows() -> list[dict[str, Any]]:
    return [window for window in backend().windows()
            if window["program"].lower() not in OWN_PROGRAMS and not OWN_TITLE.match(window.get("title", ""))]


def window(action: str, title: str = "", target: str = "") -> str:
    desktop = backend()
    _check_brake()
    if action == "abrir":
        if not target:
            raise ControlError("Di qué programa o archivo abrir.")
        desktop.launch(launchable(target))
        time.sleep(1.5)
        front = desktop.foreground()
        now = f" Al frente está ahora «{front['title']}» ({front['program']})." if front else ""
        return (f"Abierto {target}.{now} Algunos programas reabren documentos del usuario: comprueba en qué ventana "
                "estás antes de escribir.")
    chosen = _find(title or target)      # por título o por programa, como dice la función
    if action == "enfocar":
        desktop.focus(chosen["handle"])
    elif action == "cerrar":
        desktop.close(chosen["handle"])
    elif action in ("minimizar", "maximizar", "restaurar"):
        desktop.show(chosen["handle"], action)
    else:
        raise ControlError(f"Acción de ventana desconocida: {action}.")
    time.sleep(SETTLE_S)
    return f"{action}: «{chosen['title']}» ({chosen['program']})"


def forget(session_id: str) -> None:
    with _lock:
        _views.pop(session_id, None)


def _view(session_id: str) -> View:
    with _lock:
        view = _views.get(session_id)
    if view is None:
        raise ControlError("Mira primero la pantalla con ver_pantalla: las coordenadas se dan sobre esa captura.")
    return view


def _check_brake() -> None:
    """Esquina superior izquierda de la pantalla principal o de todo el escritorio (con un monitor a la
    izquierda o encima, el escritorio empieza en coordenadas negativas)."""
    desktop = backend()
    x, y = desktop.cursor()
    left, top, _width, _height = desktop.screen(True)
    corners = ((0, 0), (left, top))
    if any(abs(x - cx) <= BRAKE_PIXELS and abs(y - cy) <= BRAKE_PIXELS for cx, cy in corners):
        raise ControlError("Freno de emergencia: el usuario ha llevado el ratón a la esquina superior izquierda. "
                           "Para y pregúntale antes de seguir.")


def _refuse_own_window(found: dict[str, Any] | None) -> None:
    if found and (found["program"].lower() in OWN_PROGRAMS or OWN_TITLE.match(found.get("title", ""))):
        raise ControlError("Esa es la ventana de AGRO. No la toco: los permisos y decisiones los da el usuario ahí.")


def _find(title: str) -> dict[str, Any]:
    wanted = title.strip().lower()
    if not wanted:
        raise ControlError("Di el título (o parte) de la ventana.")
    matches = [item for item in windows() if wanted in item["title"].lower() or wanted == item["program"].lower()]
    if not matches:
        raise ControlError(f"No hay ninguna ventana abierta con «{title}». Mira la lista con ventanas.")
    if len(matches) > 1 and not any(item["title"].lower() == wanted for item in matches):
        names = "; ".join(f"{item['title']} ({item['program']})" for item in matches[:6])
        raise ControlError(f"Hay varias ventanas con «{title}»: {names}. Sé más concreto.")
    return next((item for item in matches if item["title"].lower() == wanted), matches[0])


def _press(desktop: Any, combination: str) -> None:
    names = [part.strip().lower() for part in combination.replace(" ", "").split("+") if part.strip()]
    codes = []
    for name in names:
        if _plain(name) in KEYS:
            codes.append(KEYS[_plain(name)])
        elif len(name) == 1 and name.isascii() and name.isalnum():   # «ñ» no es la tecla N
            codes.append((ord(name.upper()), False))
        else:
            raise ControlError(f"Tecla desconocida: {name}. Para escribir letras como ñ, usa texto.")
    pressed = []
    try:
        for code, extended in codes:
            desktop.key(code, True, extended)
            pressed.append((code, extended))
    finally:        # aunque falle a mitad, ninguna tecla (ctrl, alt…) se queda pulsada
        for code, extended in reversed(pressed):
            desktop.key(code, False, extended)


def _tap(desktop: Any, code: int, extended: bool) -> None:
    desktop.key(code, True, extended)
    desktop.key(code, False, extended)


def _glide(desktop: Any, start: tuple[int, int], end: tuple[int, int], steps: int = 12) -> None:
    """Arrastre en varios pasos: muchas aplicaciones no reconocen un salto directo como arrastre."""
    for step in range(1, steps + 1):
        if step % 4 == 0:
            _check_brake()
        desktop.move(start[0] + (end[0] - start[0]) * step // steps, start[1] + (end[1] - start[1]) * step // steps)
        time.sleep(0.01)


def _plain(text: str) -> str:
    """Minúsculas y sin tildes, para comparar nombres de teclas y títulos («Mayús» = «mayus»)."""
    return "".join(char for char in unicodedata.normalize("NFD", text.lower()) if unicodedata.category(char) != "Mn")
