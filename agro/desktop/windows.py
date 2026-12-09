"""Acceso a Windows con ctypes: captura de pantalla (GDI), ratón y teclado (SendInput) y ventanas (user32).

Todas las funciones de Win32 se declaran con sus tipos: en 64 bits, un manejador sin tipo se corta y falla
sin avisar. Las coordenadas son píxeles físicos: el proceso se declara consciente del DPI al cargarse."""
from __future__ import annotations

import contextlib
import ctypes
import os
import sys
from ctypes import wintypes
from typing import Any

if sys.platform != "win32":
    raise ImportError("El control del PC solo existe en Windows.")

user32 = ctypes.WinDLL("user32", use_last_error=True)
gdi32 = ctypes.WinDLL("gdi32", use_last_error=True)
kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)

SM_CXSCREEN, SM_CYSCREEN = 0, 1
SM_XVIRTUALSCREEN, SM_YVIRTUALSCREEN, SM_CXVIRTUALSCREEN, SM_CYVIRTUALSCREEN = 76, 77, 78, 79
SRCCOPY, CAPTUREBLT, HALFTONE, BI_RGB, DIB_RGB_COLORS = 0x00CC0020, 0x40000000, 4, 0, 0
INPUT_MOUSE, INPUT_KEYBOARD = 0, 1
KEYEVENTF_EXTENDEDKEY, KEYEVENTF_KEYUP, KEYEVENTF_UNICODE = 0x0001, 0x0002, 0x0004
MOUSE_FLAGS = {("left", True): 0x0002, ("left", False): 0x0004, ("right", True): 0x0008,
               ("right", False): 0x0010, ("middle", True): 0x0020, ("middle", False): 0x0040}
MOUSEEVENTF_WHEEL, MOUSEEVENTF_HWHEEL, WHEEL_DELTA = 0x0800, 0x1000, 120
WM_CLOSE, SW_RESTORE, SW_MINIMIZE, SW_MAXIMIZE = 0x0010, 9, 6, 3
PROCESS_QUERY_LIMITED_INFORMATION, GA_ROOT, VK_MENU = 0x1000, 2, 0x12
MONITOR_DEFAULTTOPRIMARY, SM_CMONITORS = 1, 80


class BITMAPINFOHEADER(ctypes.Structure):
    _fields_ = [("biSize", wintypes.DWORD), ("biWidth", wintypes.LONG), ("biHeight", wintypes.LONG),
                ("biPlanes", wintypes.WORD), ("biBitCount", wintypes.WORD), ("biCompression", wintypes.DWORD),
                ("biSizeImage", wintypes.DWORD), ("biXPelsPerMeter", wintypes.LONG),
                ("biYPelsPerMeter", wintypes.LONG), ("biClrUsed", wintypes.DWORD),
                ("biClrImportant", wintypes.DWORD)]


class MONITORINFO(ctypes.Structure):
    _fields_ = [("cbSize", wintypes.DWORD), ("rcMonitor", wintypes.RECT), ("rcWork", wintypes.RECT),
                ("dwFlags", wintypes.DWORD)]


class BITMAPINFO(ctypes.Structure):
    _fields_ = [("bmiHeader", BITMAPINFOHEADER), ("bmiColors", wintypes.DWORD * 3)]


ULONG_PTR = ctypes.c_size_t


class MOUSEINPUT(ctypes.Structure):
    _fields_ = [("dx", wintypes.LONG), ("dy", wintypes.LONG), ("mouseData", wintypes.DWORD),
                ("dwFlags", wintypes.DWORD), ("time", wintypes.DWORD), ("dwExtraInfo", ULONG_PTR)]


class KEYBDINPUT(ctypes.Structure):
    _fields_ = [("wVk", wintypes.WORD), ("wScan", wintypes.WORD), ("dwFlags", wintypes.DWORD),
                ("time", wintypes.DWORD), ("dwExtraInfo", ULONG_PTR)]


class HARDWAREINPUT(ctypes.Structure):
    _fields_ = [("uMsg", wintypes.DWORD), ("wParamL", wintypes.WORD), ("wParamH", wintypes.WORD)]


class _INPUTUNION(ctypes.Union):
    _fields_ = [("mi", MOUSEINPUT), ("ki", KEYBDINPUT), ("hi", HARDWAREINPUT)]


class INPUT(ctypes.Structure):
    _fields_ = [("type", wintypes.DWORD), ("u", _INPUTUNION)]


WNDENUMPROC = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)


def _declare(function: Any, result: Any, *arguments: Any) -> None:
    function.restype, function.argtypes = result, list(arguments)


_declare(user32.GetSystemMetrics, ctypes.c_int, ctypes.c_int)
_declare(user32.MonitorFromWindow, wintypes.HMONITOR, wintypes.HWND, wintypes.DWORD)
_declare(user32.GetMonitorInfoW, wintypes.BOOL, wintypes.HMONITOR, ctypes.POINTER(MONITORINFO))
_declare(user32.GetDC, wintypes.HDC, wintypes.HWND)
_declare(user32.ReleaseDC, ctypes.c_int, wintypes.HWND, wintypes.HDC)
_declare(gdi32.CreateCompatibleDC, wintypes.HDC, wintypes.HDC)
_declare(gdi32.CreateCompatibleBitmap, wintypes.HBITMAP, wintypes.HDC, ctypes.c_int, ctypes.c_int)
_declare(gdi32.SelectObject, wintypes.HGDIOBJ, wintypes.HDC, wintypes.HGDIOBJ)
_declare(gdi32.SetStretchBltMode, ctypes.c_int, wintypes.HDC, ctypes.c_int)
_declare(gdi32.SetBrushOrgEx, wintypes.BOOL, wintypes.HDC, ctypes.c_int, ctypes.c_int, ctypes.c_void_p)
_declare(gdi32.StretchBlt, wintypes.BOOL, wintypes.HDC, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int,
         wintypes.HDC, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int, wintypes.DWORD)
_declare(gdi32.GetDIBits, ctypes.c_int, wintypes.HDC, wintypes.HBITMAP, wintypes.UINT, wintypes.UINT,
         ctypes.c_void_p, ctypes.POINTER(BITMAPINFO), wintypes.UINT)
_declare(gdi32.DeleteObject, wintypes.BOOL, wintypes.HGDIOBJ)
_declare(gdi32.DeleteDC, wintypes.BOOL, wintypes.HDC)
_declare(user32.GetCursorPos, wintypes.BOOL, ctypes.POINTER(wintypes.POINT))
_declare(user32.SetCursorPos, wintypes.BOOL, ctypes.c_int, ctypes.c_int)
_declare(user32.SendInput, wintypes.UINT, wintypes.UINT, ctypes.POINTER(INPUT), ctypes.c_int)
_declare(user32.EnumWindows, wintypes.BOOL, WNDENUMPROC, wintypes.LPARAM)
_declare(user32.IsWindowVisible, wintypes.BOOL, wintypes.HWND)
_declare(user32.IsIconic, wintypes.BOOL, wintypes.HWND)
_declare(user32.GetWindowTextLengthW, ctypes.c_int, wintypes.HWND)
_declare(user32.GetWindowTextW, ctypes.c_int, wintypes.HWND, wintypes.LPWSTR, ctypes.c_int)
_declare(user32.GetWindowThreadProcessId, wintypes.DWORD, wintypes.HWND, ctypes.POINTER(wintypes.DWORD))
_declare(user32.GetWindowRect, wintypes.BOOL, wintypes.HWND, ctypes.POINTER(wintypes.RECT))
_declare(user32.GetForegroundWindow, wintypes.HWND)
_declare(user32.SetForegroundWindow, wintypes.BOOL, wintypes.HWND)
_declare(user32.ShowWindow, wintypes.BOOL, wintypes.HWND, ctypes.c_int)
_declare(user32.PostMessageW, wintypes.BOOL, wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM)
_declare(user32.WindowFromPoint, wintypes.HWND, wintypes.POINT)
_declare(user32.GetAncestor, wintypes.HWND, wintypes.HWND, wintypes.UINT)
_declare(kernel32.OpenProcess, wintypes.HANDLE, wintypes.DWORD, wintypes.BOOL, wintypes.DWORD)
_declare(kernel32.CloseHandle, wintypes.BOOL, wintypes.HANDLE)
_declare(kernel32.QueryFullProcessImageNameW, wintypes.BOOL, wintypes.HANDLE, wintypes.DWORD, wintypes.LPWSTR,
         ctypes.POINTER(wintypes.DWORD))


def _be_dpi_aware() -> None:
    """Coordenadas en píxeles físicos, iguales a las de la captura, aunque Windows escale la pantalla."""
    with contextlib.suppress(AttributeError, OSError):
        if user32.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4)):    # por monitor, versión 2 (Windows 10+)
            return
    with contextlib.suppress(AttributeError, OSError):
        user32.SetProcessDPIAware()


_be_dpi_aware()


class Windows:
    """El escritorio real del usuario."""

    def screen(self, everything: bool) -> tuple[int, int, int, int]:
        if everything:
            metrics = (SM_XVIRTUALSCREEN, SM_YVIRTUALSCREEN, SM_CXVIRTUALSCREEN, SM_CYVIRTUALSCREEN)
            x, y, width, height = (user32.GetSystemMetrics(metric) for metric in metrics)
            return x, y, width, height
        info = MONITORINFO(cbSize=ctypes.sizeof(MONITORINFO))     # la pantalla donde está la ventana activa
        monitor = user32.MonitorFromWindow(user32.GetForegroundWindow(), MONITOR_DEFAULTTOPRIMARY)
        if monitor and user32.GetMonitorInfoW(monitor, ctypes.byref(info)):
            rect = info.rcMonitor
            return rect.left, rect.top, rect.right - rect.left, rect.bottom - rect.top
        return 0, 0, user32.GetSystemMetrics(SM_CXSCREEN), user32.GetSystemMetrics(SM_CYSCREEN)

    def monitors(self) -> int:
        return max(1, user32.GetSystemMetrics(SM_CMONITORS))

    def capture(self, x: int, y: int, width: int, height: int, out_width: int, out_height: int) -> bytes:
        """Píxeles BGRA de una zona de la pantalla, escalada por Windows al tamaño pedido."""
        screen_dc = user32.GetDC(None)
        memory_dc = gdi32.CreateCompatibleDC(screen_dc)
        bitmap = gdi32.CreateCompatibleBitmap(screen_dc, out_width, out_height)
        previous = gdi32.SelectObject(memory_dc, bitmap)
        try:
            gdi32.SetStretchBltMode(memory_dc, HALFTONE)
            gdi32.SetBrushOrgEx(memory_dc, 0, 0, None)
            if not gdi32.StretchBlt(memory_dc, 0, 0, out_width, out_height, screen_dc, x, y, width, height,
                                    SRCCOPY | CAPTUREBLT):
                raise OSError(f"Windows no dejó copiar la pantalla (error {ctypes.get_last_error()}).")
            info = BITMAPINFO()
            info.bmiHeader = BITMAPINFOHEADER(ctypes.sizeof(BITMAPINFOHEADER), out_width, -out_height, 1, 32,
                                              BI_RGB, 0, 0, 0, 0, 0)    # alto negativo: de arriba abajo
            pixels = ctypes.create_string_buffer(out_width * out_height * 4)
            if gdi32.GetDIBits(memory_dc, bitmap, 0, out_height, pixels, ctypes.byref(info), DIB_RGB_COLORS) == 0:
                raise OSError("Windows no devolvió los píxeles de la captura.")
            return pixels.raw
        finally:
            gdi32.SelectObject(memory_dc, previous)
            gdi32.DeleteObject(bitmap)
            gdi32.DeleteDC(memory_dc)
            user32.ReleaseDC(None, screen_dc)

    def cursor(self) -> tuple[int, int]:
        point = wintypes.POINT()
        user32.GetCursorPos(ctypes.byref(point))
        return point.x, point.y

    def move(self, x: int, y: int) -> None:
        if not user32.SetCursorPos(x, y):
            raise OSError("Windows no dejó mover el ratón.")

    def button(self, name: str, down: bool) -> None:
        self._send(INPUT(INPUT_MOUSE, _INPUTUNION(mi=MOUSEINPUT(0, 0, 0, MOUSE_FLAGS[(name, down)], 0, 0))))

    def wheel(self, clicks: int, horizontal: bool) -> None:
        flags = MOUSEEVENTF_HWHEEL if horizontal else MOUSEEVENTF_WHEEL
        amount = (clicks * WHEEL_DELTA) & 0xFFFFFFFF      # DWORD: un giro negativo va en complemento a dos
        self._send(INPUT(INPUT_MOUSE, _INPUTUNION(mi=MOUSEINPUT(0, 0, amount, flags, 0, 0))))

    def key(self, virtual_key: int, down: bool, extended: bool) -> None:
        flags = (0 if down else KEYEVENTF_KEYUP) | (KEYEVENTF_EXTENDEDKEY if extended else 0)
        self._send(INPUT(INPUT_KEYBOARD, _INPUTUNION(ki=KEYBDINPUT(virtual_key, 0, flags, 0, 0))))

    def unicode(self, code_unit: int, down: bool) -> None:
        flags = KEYEVENTF_UNICODE | (0 if down else KEYEVENTF_KEYUP)
        self._send(INPUT(INPUT_KEYBOARD, _INPUTUNION(ki=KEYBDINPUT(0, code_unit, flags, 0, 0))))

    def windows(self) -> list[dict[str, Any]]:
        found: list[dict[str, Any]] = []

        def visit(handle: int, _parameter: int) -> bool:
            if user32.IsWindowVisible(handle) and user32.GetWindowTextLengthW(handle) > 0:
                found.append(self._describe(handle))
            return True
        user32.EnumWindows(WNDENUMPROC(visit), 0)
        return found

    def window_at(self, x: int, y: int) -> dict[str, Any] | None:
        handle = user32.WindowFromPoint(wintypes.POINT(x, y))
        root = user32.GetAncestor(handle, GA_ROOT) if handle else None
        return self._describe(root) if root else None

    def foreground(self) -> dict[str, Any] | None:
        handle = user32.GetForegroundWindow()
        return self._describe(handle) if handle else None

    def focus(self, handle: int) -> None:
        if user32.IsIconic(handle):
            user32.ShowWindow(handle, SW_RESTORE)
        self.key(VK_MENU, True, False)        # Windows solo cede el primer plano tras una pulsación de teclado
        self.key(VK_MENU, False, False)
        if not user32.SetForegroundWindow(handle):
            raise OSError("Windows no dejó traer esa ventana al frente.")

    def show(self, handle: int, how: str) -> None:
        user32.ShowWindow(handle, {"minimizar": SW_MINIMIZE, "maximizar": SW_MAXIMIZE, "restaurar": SW_RESTORE}[how])

    def close(self, handle: int) -> None:
        """Pide cerrar como lo haría la X: el programa puede preguntar si guardar."""
        if not user32.PostMessageW(handle, WM_CLOSE, 0, 0):
            raise OSError("Windows no aceptó cerrar esa ventana.")

    def launch(self, target: str) -> None:
        os.startfile(target)        # como el menú Inicio: rutas, accesos directos o programas registrados

    def _send(self, event: INPUT) -> None:
        if user32.SendInput(1, ctypes.byref(event), ctypes.sizeof(INPUT)) != 1:
            raise OSError("Windows bloqueó la entrada de ratón o teclado (puede que haya una ventana de "
                          "administrador delante).")

    def _describe(self, handle: int) -> dict[str, Any]:
        length = user32.GetWindowTextLengthW(handle)
        title = ctypes.create_unicode_buffer(length + 1)
        user32.GetWindowTextW(handle, title, length + 1)
        process_id = wintypes.DWORD()
        user32.GetWindowThreadProcessId(handle, ctypes.byref(process_id))
        box = wintypes.RECT()
        user32.GetWindowRect(handle, ctypes.byref(box))
        return {"handle": int(handle), "title": title.value, "program": _program(process_id.value),
                "box": (box.left, box.top, box.right - box.left, box.bottom - box.top),
                "minimized": bool(user32.IsIconic(handle))}


def _program(process_id: int) -> str:
    process = kernel32.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, process_id)
    if not process:
        return ""
    try:
        size = wintypes.DWORD(1024)
        path = ctypes.create_unicode_buffer(size.value)
        ok = kernel32.QueryFullProcessImageNameW(process, 0, path, ctypes.byref(size))
        return os.path.basename(path.value) if ok else ""
    finally:
        kernel32.CloseHandle(process)
