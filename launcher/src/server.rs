//! Servidor local de AGRO: busca Python, lo arranca sin consola y espera a que responda.
//!
//! El servidor recibe una tubería en su entrada estándar. Si AGRO.exe termina, aunque sea de golpe,
//! Windows cierra la tubería y el servidor se apaga solo: nunca quedan procesos huérfanos.

use std::fs::File;
use std::io::{Read, Write};
use std::net::{Ipv4Addr, SocketAddr, TcpListener, TcpStream};
use std::os::windows::process::CommandExt;
use std::path::{Path, PathBuf};
use std::process::{Child, ChildStdin, Command, Stdio};
use std::ffi::c_void;
use std::sync::{Arc, Mutex};
use std::thread;
use std::time::{Duration, Instant};

const HOST: Ipv4Addr = Ipv4Addr::LOCALHOST;
const PREFERRED_PORT: u16 = 8765;
const SPARE_PORTS: std::ops::RangeInclusive<u16> = 8766..=8775;
const CREATE_NO_WINDOW: u32 = 0x0800_0000;
const START_TIMEOUT: Duration = Duration::from_secs(60);
const POLL_INTERVAL: Duration = Duration::from_millis(200);
const PROBE_TIMEOUT: Duration = Duration::from_millis(800);
const MINIMUM_MINOR: u32 = 10;
const LOG_TAIL_CHARS: usize = 1500;
/// Tiempo para que el servidor se apague solo (cierra conectores, motor y base de datos) antes de forzarlo.
const GRACEFUL_STOP: Duration = Duration::from_secs(5);
/// Cierra servidores de AGRO que una versión anterior dejó escuchando en el puerto. No toca otros programas.
const STALE_SERVER_SCRIPT: &str = "Get-NetTCPConnection -LocalPort {port} -State Listen -ErrorAction SilentlyContinue | \
    Select-Object -ExpandProperty OwningProcess -Unique | ForEach-Object { \
    $p = Get-CimInstance Win32_Process -Filter \"ProcessId=$_\"; \
    if ($p.CommandLine -like '*agro.app*') { Stop-Process -Id $_ -Force } }";

const BCRYPT_USE_SYSTEM_PREFERRED_RNG: u32 = 0x0000_0002;

#[link(name = "bcrypt")]
extern "system" {
    fn BCryptGenRandom(algorithm: *mut c_void, buffer: *mut u8, size: u32, flags: u32) -> i32;
}

pub struct Server {
    child: Arc<Mutex<Child>>,
    parent_pipe: Mutex<Option<ChildStdin>>, // mientras exista, el servidor sigue vivo; cerrarla lo apaga
    token: String,
    pub python: PathBuf,
    pub port: u16,
    pub log: PathBuf,
}

impl Server {
    pub fn start(root: &Path, data: &Path) -> Result<Self, String> {
        let python = find_python(root).ok_or("No encuentro Python 3.10 o posterior.\n\nInstálalo y vuelve a abrir AGRO.")?;
        let port = choose_port()?;
        let log = data.join("servidor.log");
        let token = session_token()?;
        let output = File::create(&log).map_err(|error| format!("No se pudo crear {}: {error}", log.display()))?;
        let errors = output.try_clone().map_err(|error| format!("No se pudo preparar el registro: {error}"))?;
        let mut child = Command::new(&python)
            .args(["-B", "-m", "agro.app.server", "--parent-pipe"])
            .current_dir(root)
            .env("AGRO_PORT", port.to_string())
            .env("AGRO_TOKEN", &token)
            .env("PYTHONUTF8", "1")
            .stdin(Stdio::piped())
            .stdout(output)
            .stderr(errors)
            .creation_flags(CREATE_NO_WINDOW)
            .spawn()
            .map_err(|error| format!("No se pudo iniciar {}: {error}", python.display()))?;
        let pipe = child.stdin.take().ok_or("No se pudo abrir la tubería con el servidor.")?;
        Ok(Self { child: Arc::new(Mutex::new(child)), parent_pipe: Mutex::new(Some(pipe)), token, python, port, log })
    }

    /// Espera en segundo plano a que el servidor responda y entrega la dirección o la causa del fallo.
    /// La dirección lleva el token de la sesión en el fragmento (#t=…): la interfaz lo lee y el navegador
    /// nunca lo envía al servidor ni lo deja en registros.
    pub fn when_ready(&self, notify: impl FnOnce(Result<String, String>) + Send + 'static) {
        let (child, port, log, token) = (Arc::clone(&self.child), self.port, self.log.clone(), self.token.clone());
        // El token solo se entrega si quien contesta en el puerto es el proceso que acabamos de arrancar: otro
        // programa que se hubiera adelantado a ocupar el puerto no lo recibe.
        thread::spawn(move || notify(wait_until_ready(&child, port, &log).map(|url| format!("{url}#t={token}"))));
    }

    /// Cierra la tubería para que el servidor se apague por su cuenta; solo si no lo hace a tiempo, se fuerza.
    pub fn stop(&self) {
        if let Ok(mut pipe) = self.parent_pipe.lock() {
            drop(pipe.take());
        }
        let deadline = Instant::now() + GRACEFUL_STOP;
        while Instant::now() < deadline {
            let finished = self.child.lock().map(|mut child| child.try_wait().ok().flatten().is_some()).unwrap_or(true);
            if finished {
                return;
            }
            thread::sleep(POLL_INTERVAL);
        }
        if let Ok(mut child) = self.child.lock() {
            let _ = child.kill();
            let _ = child.wait();
        }
    }
}

/// Token aleatorio de 256 bits para esta sesión, del generador criptográfico del sistema (BCryptGenRandom).
fn session_token() -> Result<String, String> {
    let mut bytes = [0u8; 32];
    // SAFETY: el búfer es nuestro, vive durante la llamada y su tamaño es el que se indica.
    let status = unsafe {
        BCryptGenRandom(std::ptr::null_mut(), bytes.as_mut_ptr(), bytes.len() as u32, BCRYPT_USE_SYSTEM_PREFERRED_RNG)
    };
    if status != 0 {
        return Err(format!("Windows no pudo generar la llave de la sesión (código {status:#x})."));
    }
    Ok(bytes.iter().map(|byte| format!("{byte:02x}")).collect())
}

fn wait_until_ready(child: &Mutex<Child>, port: u16, log: &Path) -> Result<String, String> {
    let deadline = Instant::now() + START_TIMEOUT;
    while Instant::now() < deadline {
        let exited = child.lock().map(|mut child| child.try_wait().ok().flatten()).unwrap_or(None);
        if let Some(status) = exited {
            return Err(format!("El servidor se cerró al arrancar ({status}).\n\n{}", log_tail(log)));
        }
        let pid = child.lock().map(|child| child.id()).unwrap_or(0);
        if answers(port, pid) {
            return Ok(format!("http://{HOST}:{port}/"));
        }
        thread::sleep(POLL_INTERVAL);
    }
    Err(format!("El servidor no respondió en {} segundos.\n\n{}", START_TIMEOUT.as_secs(), log_tail(log)))
}

/// Pregunta en /hola quién contesta: tiene que ser AGRO y con el número de proceso que arrancamos nosotros.
fn answers(port: u16, pid: u32) -> bool {
    let address = SocketAddr::from((HOST, port));
    let Ok(mut stream) = TcpStream::connect_timeout(&address, PROBE_TIMEOUT) else { return false };
    let request = format!("GET /hola HTTP/1.0\r\nHost: {HOST}:{port}\r\n\r\n");
    if stream.set_read_timeout(Some(PROBE_TIMEOUT)).is_err() || stream.write_all(request.as_bytes()).is_err() {
        return false;
    }
    let mut reply = Vec::new();
    let _ = stream.take(64 * 1024).read_to_end(&mut reply);
    let reply = String::from_utf8_lossy(&reply);
    is_our_server(&reply, pid)
}

fn is_our_server(reply: &str, pid: u32) -> bool {
    reply.starts_with("HTTP/1.0 200") && reply.contains("\"app\": \"AGRO\"") && reply.contains(&format!("\"pid\": {pid}}}"))
}

/// Puerto fijo para que la interfaz conserve sus datos entre arranques. Si lo ocupa un servidor
/// colgado de una versión anterior se cierra; si lo ocupa otro programa, se usa uno de reserva.
fn choose_port() -> Result<u16, String> {
    if is_free(PREFERRED_PORT) {
        return Ok(PREFERRED_PORT);
    }
    stop_stale_servers(PREFERRED_PORT);
    std::iter::once(PREFERRED_PORT)
        .chain(SPARE_PORTS)
        .find(|&port| is_free(port))
        .ok_or_else(|| format!("Los puertos {PREFERRED_PORT} a {} están ocupados.", SPARE_PORTS.end()))
}

fn is_free(port: u16) -> bool {
    TcpListener::bind((HOST, port)).is_ok()
}

fn stop_stale_servers(port: u16) {
    let script = STALE_SERVER_SCRIPT.replace("{port}", &port.to_string());
    // Si no se puede limpiar, choose_port pasa a un puerto de reserva.
    let _ = Command::new("powershell")
        .args(["-NoProfile", "-NonInteractive", "-Command", &script])
        .creation_flags(CREATE_NO_WINDOW)
        .status();
}

/// Python incluido junto a AGRO (runtime\python), el de uv (la versión 3.x más alta) o, si no hay, el primero
/// del PATH que sea 3.10 o posterior y no sea el atajo de la Tienda.
fn find_python(root: &Path) -> Option<PathBuf> {
    let bundled = root.join("runtime").join("python").join("python.exe");
    if bundled.is_file() && python_minor(&bundled).is_some_and(|minor| minor >= MINIMUM_MINOR) {
        return Some(bundled);
    }
    uv_python().or_else(path_python)
}

fn python_minor(python: &Path) -> Option<u32> {
    let output = Command::new(python)
        .args(["-c", "import sys; print(sys.version_info[0] * 1000 + sys.version_info[1])"])
        .stdin(Stdio::null())
        .creation_flags(CREATE_NO_WINDOW)
        .output()
        .ok()?;
    let number: u32 = String::from_utf8_lossy(&output.stdout).trim().parse().ok()?;
    (number / 1000 == 3).then_some(number % 1000)
}

fn uv_python() -> Option<PathBuf> {
    let folder = PathBuf::from(std::env::var_os("APPDATA")?).join("uv").join("python");
    std::fs::read_dir(folder)
        .ok()?
        .flatten()
        .filter_map(|entry| Some((minor_version(&entry.file_name().to_string_lossy())?, entry.path().join("python.exe"))))
        .filter(|(minor, python)| *minor >= MINIMUM_MINOR && python.is_file())
        .max_by_key(|(minor, _)| *minor)
        .map(|(_, python)| python)
}

fn path_python() -> Option<PathBuf> {
    std::env::split_paths(&std::env::var_os("PATH")?)
        .map(|folder| folder.join("python.exe"))
        .filter(|python| python.is_file() && !python.to_string_lossy().contains("WindowsApps"))
        .find(|python| python_minor(python).is_some_and(|minor| minor >= MINIMUM_MINOR))
}

/// `cpython-3.14-windows-x86_64-none` o `cpython-3.14.0-windows...` → 14.
fn minor_version(folder_name: &str) -> Option<u32> {
    let rest = folder_name.strip_prefix("cpython-3.")?;
    let digits: String = rest.chars().take_while(char::is_ascii_digit).collect();
    digits.parse().ok()
}

fn log_tail(log: &Path) -> String {
    let text = std::fs::read_to_string(log).unwrap_or_default();
    let start = text.char_indices().rev().nth(LOG_TAIL_CHARS).map_or(0, |(index, _)| index);
    text[start..].trim().to_owned()
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn reads_the_minor_version_from_uv_folders() {
        assert_eq!(minor_version("cpython-3.14-windows-x86_64-none"), Some(14));
        assert_eq!(minor_version("cpython-3.10.11-windows-x86_64-none"), Some(10));
        assert_eq!(minor_version("pypy-3.10"), None);
    }

    #[test]
    fn session_tokens_are_long_and_different() {
        let (first, second) = (session_token().unwrap(), session_token().unwrap());
        assert_eq!(first.len(), 64);
        assert_ne!(first, second);
        assert!(first.chars().all(|character| character.is_ascii_hexdigit()));
    }

    #[test]
    fn a_closed_port_does_not_answer() {
        let port = TcpListener::bind((HOST, 0)).unwrap().local_addr().unwrap().port();
        assert!(!answers(port, 1));
    }

    #[test]
    fn only_our_own_process_counts_as_the_server() {
        let reply = "HTTP/1.0 200 OK\r\nContent-Type: application/json\r\n\r\n{\"app\": \"AGRO\", \"pid\": 1234}";
        assert!(is_our_server(reply, 1234));
        assert!(!is_our_server(reply, 123));
        assert!(!is_our_server(reply, 12345));
        assert!(!is_our_server("HTTP/1.0 200 OK\r\n\r\n<title>AGRO</title>", 1234));
    }
}
