//! Lo que tao y wry no cubren: una sola instancia y mensajes de error del sistema.

use std::ffi::{c_void, OsStr};
use std::fs;
use std::os::windows::ffi::OsStrExt;
use std::path::Path;
use std::ptr::null;

type Handle = *mut c_void;

const MUTEX_NAME: &str = "Local\\AGRO";
const INSTANCE_FILE: &str = "ventana.instancia"; // proceso y ventana de la instancia abierta
const ERROR_ALREADY_EXISTS: u32 = 183;
const SW_RESTORE: i32 = 9;
const MB_ICONERROR: u32 = 0x10;
const DWMWA_USE_IMMERSIVE_DARK_MODE: u32 = 20;
const DWMWA_CAPTION_COLOR: u32 = 35;

#[link(name = "kernel32")]
extern "system" {
    fn CreateMutexW(attributes: *const c_void, initial_owner: i32, name: *const u16) -> Handle;
    fn GetLastError() -> u32;
    fn CloseHandle(handle: Handle) -> i32;
    fn GetCurrentProcessId() -> u32;
}

#[link(name = "dwmapi")]
extern "system" {
    fn DwmSetWindowAttribute(window: Handle, attribute: u32, value: *const c_void, size: u32) -> i32;
}

#[link(name = "user32")]
extern "system" {
    fn IsWindow(window: Handle) -> i32;
    fn GetWindowThreadProcessId(window: Handle, process_id: *mut u32) -> u32;
    fn IsIconic(window: Handle) -> i32;
    fn ShowWindow(window: Handle, command: i32) -> i32;
    fn SetForegroundWindow(window: Handle) -> i32;
    fn MessageBoxW(window: Handle, text: *const u16, caption: *const u16, kind: u32) -> i32;
}

/// Marca de instancia única. Windows la libera al terminar el proceso.
pub struct InstanceGuard(#[allow(dead_code)] Handle);

/// Devuelve `None` si AGRO ya estaba abierto, después de traer su ventana al frente.
///
/// La ventana se busca por el proceso y la ventana que dejó apuntados la primera instancia, nunca por el
/// título: otra ventana cualquiera llamada «AGRO» (una carpeta, por ejemplo) no se confunde con esta.
pub fn single_instance(data: &Path) -> Option<InstanceGuard> {
    let name = wide(MUTEX_NAME);
    // SAFETY: `name` termina en cero y vive durante la llamada; GetLastError se lee justo después.
    let (handle, error) = unsafe { (CreateMutexW(null(), 0, name.as_ptr()), GetLastError()) };
    if handle.is_null() || error != ERROR_ALREADY_EXISTS {
        return Some(InstanceGuard(handle)); // sin marca no se bloquea el arranque
    }
    // SAFETY: `handle` es una marca válida que esta instancia no va a usar: se suelta en vez de dejarla abierta.
    unsafe { CloseHandle(handle) };
    if let Some(window) = open_window(data) {
        // SAFETY: `window` es una ventana viva del proceso apuntado (comprobado en `open_window`).
        unsafe {
            if IsIconic(window) != 0 {
                ShowWindow(window, SW_RESTORE);
            }
            SetForegroundWindow(window);
        }
    }
    None
}

/// Apunta el proceso y la ventana de esta instancia, para que otra que se abra después la traiga al frente.
pub fn remember_window(data: &Path, window: isize) {
    // SAFETY: sin argumentos; devuelve el número de este proceso.
    let process = unsafe { GetCurrentProcessId() };
    // Si no se puede apuntar, la segunda instancia simplemente no encontrará la ventana.
    let _ = fs::write(data.join(INSTANCE_FILE), format!("{process} {window}"));
}

fn open_window(data: &Path) -> Option<Handle> {
    let text = fs::read_to_string(data.join(INSTANCE_FILE)).ok()?;
    let mut fields = text.split_whitespace();
    let process: u32 = fields.next()?.parse().ok()?;
    let window = fields.next()?.parse::<isize>().ok()? as Handle;
    let mut owner: u32 = 0;
    // SAFETY: IsWindow acepta cualquier valor; GetWindowThreadProcessId escribe en `owner`, que vive aquí.
    let alive = unsafe { IsWindow(window) != 0 && GetWindowThreadProcessId(window, &mut owner) != 0 };
    (alive && owner == process).then_some(window)
}

/// Barra de título oscura y del color de fondo de la interfaz (el color solo existe en Windows 11).
pub fn paint_title_bar(window: isize, (red, green, blue): (u8, u8, u8)) {
    let dark: i32 = 1;
    let color = u32::from(red) | u32::from(green) << 8 | u32::from(blue) << 16;
    let handle = window as Handle;
    // SAFETY: `handle` es la ventana viva de tao; los valores son de 4 bytes y viven durante la llamada.
    // Si el sistema no admite un atributo, la llamada falla sin efecto.
    unsafe {
        DwmSetWindowAttribute(handle, DWMWA_USE_IMMERSIVE_DARK_MODE, (&dark as *const i32).cast(), 4);
        DwmSetWindowAttribute(handle, DWMWA_CAPTION_COLOR, (&color as *const u32).cast(), 4);
    }
}

pub fn show_error(title: &str, text: &str) {
    let (title, text) = (wide(title), wide(text));
    // SAFETY: cadenas terminadas en cero que viven durante la llamada.
    unsafe { MessageBoxW(std::ptr::null_mut(), text.as_ptr(), title.as_ptr(), MB_ICONERROR) };
}

fn wide(text: &str) -> Vec<u16> {
    OsStr::new(text).encode_wide().chain(Some(0)).collect()
}
