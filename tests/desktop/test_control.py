import json
import struct
import zlib

import pytest

from agro.agent import assistant
from agro.desktop import control, png
from agro.engine import client
from agro.policy.modes import Mode


class FakeDesktop:
    """Un escritorio de 2560×1440 con dos ventanas: un bloc de notas y la propia AGRO."""

    def __init__(self) -> None:
        self.events: list[tuple] = []
        self.pointer = (900, 500)
        self.front = {"handle": 1, "title": "Notas - Bloc de notas", "program": "notepad.exe",
                      "box": (0, 0, 800, 600), "minimized": False}
        self.agro = {"handle": 2, "title": "AGRO", "program": "AGRO.exe", "box": (1600, 0, 960, 1440),
                     "minimized": False}

    def screen(self, everything):
        return (0, 0, 2560, 1440)

    def monitors(self):
        return 2

    def capture(self, x, y, width, height, out_width, out_height):
        self.events.append(("capture", x, y, width, height, out_width, out_height))
        return bytes([10, 20, 30, 255]) * (out_width * out_height)

    def cursor(self):
        return self.pointer

    def move(self, x, y):
        self.events.append(("move", x, y))

    def button(self, name, down):
        self.events.append(("button", name, down))

    def wheel(self, clicks, horizontal):
        self.events.append(("wheel", clicks))

    def key(self, code, down, extended):
        self.events.append(("key", code, down))

    def unicode(self, unit, down):
        self.events.append(("unicode", chr(unit), down))

    def windows(self):
        return [self.front, self.agro]

    def window_at(self, x, y):
        return self.agro if x >= 1600 else self.front

    def foreground(self):
        return self.front

    def focus(self, handle):
        self.events.append(("focus", handle))

    def close(self, handle):
        self.events.append(("close", handle))

    def show(self, handle, how):
        self.events.append(("show", handle, how))

    def launch(self, target):
        self.events.append(("launch", target))


@pytest.fixture
def desktop(monkeypatch) -> FakeDesktop:
    fake = FakeDesktop()
    monkeypatch.setattr(control, "_backend", fake)
    monkeypatch.setattr(control, "SETTLE_S", 0)
    monkeypatch.setattr(control.time, "sleep", lambda seconds: None)
    control._views.clear()
    return fake


def test_png_encoding_is_valid_rgb() -> None:
    picture = png.from_bgra(bytes([1, 2, 3, 255, 4, 5, 6, 255]), 2, 1)
    assert picture.startswith(b"\x89PNG\r\n\x1a\n")
    width, height = struct.unpack(">II", picture[16:24])
    data_length = struct.unpack(">I", picture[33:37])[0]
    raw = zlib.decompress(picture[41:41 + data_length])
    assert (width, height) == (2, 1) and raw == bytes([0, 3, 2, 1, 6, 5, 4])


def test_coordinates_on_the_capture_map_to_real_pixels(desktop: FakeDesktop) -> None:
    _, view = control.look("s")
    assert (view.shown_width, view.shown_height) == (1280, 720)
    control.mouse("s", "clic", 400, 300)
    assert ("move", 800, 600) in desktop.events
    assert desktop.events[-2:] == [("button", "left", True), ("button", "left", False)]
    with pytest.raises(control.ControlError, match="fuera de la captura"):
        control.mouse("s", "clic", 1300, 10)


def test_zooming_into_a_region_keeps_coordinates_right(desktop: FakeDesktop) -> None:
    control.look("s")
    _, view = control.look("s", {"x": 100, "y": 100, "ancho": 200, "alto": 100})
    assert (view.x, view.y, view.width, view.height) == (200, 200, 400, 200)
    control.mouse("s", "mover", 0, 0)
    assert desktop.events[-1] == ("move", 200, 200)


def test_actions_need_a_capture_and_respect_the_brake_and_agro_window(desktop: FakeDesktop) -> None:
    with pytest.raises(control.ControlError, match="Mira primero"):
        control.mouse("otra", "clic", 1, 1)
    control.look("s")
    with pytest.raises(control.ControlError, match="ventana de AGRO"):
        control.mouse("s", "clic", 1000, 100)        # x real 2000: la ventana de AGRO
    desktop.pointer = (0, 0)
    with pytest.raises(control.ControlError, match="Freno"):
        control.keyboard("hola", into="bloc")


def test_typing_text_and_key_combinations(desktop: FakeDesktop) -> None:
    control.keyboard("añ\n", "ctrl+s", "bloc de notas")
    keys = [event for event in desktop.events if event[0] == "key"]
    assert keys[:4] == [("key", 0x11, True), ("key", ord("S"), True), ("key", ord("S"), False),
                        ("key", 0x11, False)]
    typed = [event[1] for event in desktop.events if event[0] == "unicode" and event[2]]
    assert typed == ["a", "ñ"] and ("key", 0x0D, True) in desktop.events
    with pytest.raises(control.ControlError, match="Tecla desconocida"):
        control.keyboard(keys="ctrl+cosa", into="bloc")


def test_windows_are_listed_without_agro_and_managed_by_title(desktop: FakeDesktop) -> None:
    assert [item["program"] for item in control.windows()] == ["notepad.exe"]
    control.window("enfocar", "bloc de notas")
    control.window("cerrar", "notepad.exe")
    control.window("abrir", target="blender")
    assert {("focus", 1), ("close", 1), ("launch", "blender")} <= set(desktop.events)
    with pytest.raises(control.ControlError, match="ninguna ventana"):
        control.window("cerrar", "AGRO")


def test_agro_looks_clicks_and_sees_the_result(desktop: FakeDesktop, tmp_path, monkeypatch) -> None:
    monkeypatch.setenv("AGRO_WORKSPACE", str(tmp_path))
    histories = []
    replies = iter([
        {"role": "assistant", "content": "", "tool_calls": [{"id": "a", "type": "function", "function": {
            "name": "ver_pantalla", "arguments": "{}"}}]},
        {"role": "assistant", "content": "", "tool_calls": [{"id": "b", "type": "function", "function": {
            "name": "raton", "arguments": json.dumps({"accion": "clic", "x": 100, "y": 50})}}]},
        {"role": "assistant", "content": "He pulsado Archivo."}])

    def chat(history, tools=None, **_):
        histories.append(history)
        return next(replies)
    monkeypatch.setattr(client, "chat", chat)
    turn = assistant.send("Abre el menú Archivo", Mode.AUTO)
    assert turn["reply"] == "He pulsado Archivo."
    assert histories[1][-1]["content"][1]["image_url"]["url"].startswith("data:image/png;base64,")
    assert "Pantalla después de actuar" in histories[2][-1]["content"][0]["text"]
    assert ("move", 200, 100) in desktop.events


def test_in_ask_mode_controlling_the_pc_needs_permission(desktop: FakeDesktop, tmp_path, monkeypatch) -> None:
    monkeypatch.setenv("AGRO_WORKSPACE", str(tmp_path))
    look = {"id": "a", "type": "function", "function": {"name": "ver_pantalla", "arguments": "{}"}}
    monkeypatch.setattr(client, "chat", lambda history, tools=None, **_: {"role": "assistant", "content": "",
                                                                          "tool_calls": [look]})
    turn = assistant.send("Mira mi pantalla", Mode.ASK)
    assert turn["pending"]["tool"] == "ver_pantalla" and not desktop.events


def test_typing_only_goes_to_the_window_named(desktop: FakeDesktop) -> None:
    with pytest.raises(control.ControlError, match="no he escrito nada"):
        control.keyboard("borrar todo", into="Guardar como")
    assert not [event for event in desktop.events if event[0] in ("unicode", "key")]
    assert control.keyboard("hola", into="bloc de notas").endswith("en «Notas - Bloc de notas»")


def test_key_names_with_accents_are_understood(desktop: FakeDesktop) -> None:
    control.keyboard(keys="ctrl+Mayús+Fin", into="bloc")
    assert ("key", 0x10, True) in desktop.events and ("key", 0x23, True) in desktop.events


def test_typing_needs_the_target_window_and_n_with_tilde_is_not_n(desktop: FakeDesktop) -> None:
    with pytest.raises(control.ControlError, match="ventana"):
        control.keyboard("hola")
    with pytest.raises(control.ControlError, match="Tecla desconocida"):
        control.keyboard(keys="ctrl+ñ", into="bloc")
    assert not [event for event in desktop.events if event[0] == "key" and event[2]]


def test_a_key_that_fails_midway_leaves_nothing_pressed(desktop: FakeDesktop, monkeypatch) -> None:
    real = desktop.key

    def flaky(code, down, extended):
        if code == ord("S") and down:
            raise OSError("SendInput falló")
        real(code, down, extended)
    monkeypatch.setattr(desktop, "key", flaky)
    with pytest.raises(OSError):
        control.keyboard(keys="ctrl+s", into="bloc")
    assert ("key", 0x11, False) in desktop.events


def test_the_brake_also_works_in_the_corner_of_a_monitor_on_the_left(desktop: FakeDesktop, monkeypatch) -> None:
    monkeypatch.setattr(desktop, "screen", lambda everything: (-1920, 0, 4480, 1440) if everything
                        else (0, 0, 2560, 1440))
    desktop.pointer = (-1919, 1)
    with pytest.raises(control.ControlError, match="Freno"):
        control.window("enfocar", "bloc")


@pytest.mark.parametrize("target", [r"\\servidor\recurso\x.exe", "//servidor/x", "https://ejemplo.com",
                                    "ms-settings:privacy", r"C:\temp\instala.bat", "script.ps1", "c:\\a\\b.vbs ."])
def test_open_refuses_network_paths_protocols_and_scripts(target: str) -> None:
    from agro.desktop.control import ControlError, launchable
    with pytest.raises(ControlError):
        launchable(target)


def test_open_accepts_programs_and_documents() -> None:
    from agro.desktop.control import launchable
    assert launchable("notepad") == "notepad" and launchable(r"C:\docs\plano.blend") == r"C:\docs\plano.blend"
