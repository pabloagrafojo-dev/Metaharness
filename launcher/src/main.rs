//! AGRO para Windows: ventana nativa que arranca el servidor local y muestra la interfaz.
#![windows_subsystem = "windows"]

mod applog;
mod pages;
mod server;
mod win;
mod window_state;

use std::path::{Path, PathBuf};
use std::sync::atomic::{AtomicBool, Ordering};

use server::Server;
use tao::dpi::LogicalSize;
use tao::event::{Event, WindowEvent};
use tao::event_loop::{ControlFlow, EventLoopBuilder};
use tao::platform::windows::{IconExtWindows, WindowExtWindows};
use tao::window::{Icon, Theme, WindowBuilder};
use wry::{WebContext, WebView, WebViewBuilder, WebViewBuilderExtWindows};

const TITLE: &str = "AGRO";
const ICON_RESOURCE: u16 = 1;
const MIN_WIDTH: f64 = 1100.0;
const MIN_HEIGHT: f64 = 700.0;
const TITLE_BAR_COLOR: (u8, u8, u8) = (10, 18, 31); // fondo de .topbar en ui/styles.css
/// Lo que delata a un navegador (recargar, buscar, menú contextual) solo se deja al compilar en depuración.
const BROWSER_FEATURES: bool = cfg!(debug_assertions);

enum AppEvent {
    ServerReady(String),
    ServerFailed(String),
}

fn main() {
    let root = project_root();
    let data = match &root {
        Ok(root) => root.join("data"),
        Err(_) => executable_folder().join("data"),
    };
    applog::write(&data, &format!("Arranque de AGRO.exe {}", env!("CARGO_PKG_VERSION")));
    if let Err(message) = root.and_then(|root| run(&root, &data)) {
        applog::write(&data, &format!("ERROR {}", message.replace('\n', " | ")));
        win::show_error(TITLE, &message);
    }
}

fn run(root: &Path, data: &Path) -> Result<(), String> {
    let Some(_instance) = win::single_instance(data) else {
        applog::write(data, "Ya había una ventana abierta: se trae al frente");
        return Ok(());
    };
    let server = Server::start(root, data)?;
    applog::write(data, &format!("Servidor iniciado con {} en el puerto {}", server.python.display(), server.port));
    let data = data.to_path_buf();

    let event_loop = EventLoopBuilder::<AppEvent>::with_user_event().build();
    let builder = WindowBuilder::new()
        .with_title(TITLE)
        .with_theme(Some(Theme::Dark))
        .with_window_icon(Icon::from_resource(ICON_RESOURCE, None).ok())
        .with_min_inner_size(LogicalSize::new(MIN_WIDTH, MIN_HEIGHT));
    let placement = window_state::load(&data);
    let window = window_state::apply(builder, placement, event_loop.available_monitors())
        .build(&event_loop)
        .map_err(|error| format!("No se pudo crear la ventana: {error}"))?;
    win::paint_title_bar(window.hwnd(), TITLE_BAR_COLOR);
    win::remember_window(&data, window.hwnd());

    let mut context = WebContext::new(Some(webview_folder(&data)));
    OWN_PAGE.store(true, Ordering::SeqCst); // la página de carga
    let webview = WebViewBuilder::new_with_web_context(&mut context)
        .with_html(pages::loading())
        .with_devtools(BROWSER_FEATURES)
        .with_browser_accelerator_keys(BROWSER_FEATURES)
        .with_default_context_menus(BROWSER_FEATURES)
        .with_navigation_handler(navigation_guard(&server))
        .with_new_window_req_handler(|_url, _features| wry::NewWindowResponse::Deny)
        .build(&window)
        .map_err(|error| format!("No se pudo crear la vista de la aplicación. Comprueba que Microsoft Edge WebView2 está instalado.\n\n{error}"))?;

    let proxy = event_loop.create_proxy();
    server.when_ready(move |outcome| {
        let event = match outcome {
            Ok(url) => AppEvent::ServerReady(url),
            Err(detail) => AppEvent::ServerFailed(detail),
        };
        // Si la ventana ya se ha cerrado no hay nadie a quien avisar.
        let _ = proxy.send_event(event);
    });

    event_loop.run(move |event, _, control_flow| {
        *control_flow = ControlFlow::Wait;
        let _ = &context; // el contexto de la vista vive lo mismo que la ventana
        match event {
            Event::UserEvent(AppEvent::ServerReady(url)) => {
                // El fragmento (#t=…) lleva el token de la sesión: no se escribe en el registro.
                let address = url.split('#').next().unwrap_or_default();
                applog::write(&data, &format!("Interfaz cargando desde {address}"));
                OWN_PAGE.store(false, Ordering::SeqCst);
                if let Err(error) = webview.load_url(&url) {
                    applog::write(&data, &format!("ERROR al cargar la interfaz: {error}"));
                    show_error_page(&webview, &error.to_string(), &server.log);
                }
            }
            Event::UserEvent(AppEvent::ServerFailed(detail)) => {
                applog::write(&data, &format!("ERROR del servidor: {}", detail.replace('\n', " | ")));
                show_error_page(&webview, &detail, &server.log);
            }
            Event::WindowEvent { event: WindowEvent::CloseRequested, .. } => {
                window_state::save(&data, &window);
                server.stop();
                applog::write(&data, "Ventana cerrada y servidor detenido");
                *control_flow = ControlFlow::Exit;
            }
            _ => {}
        }
    })
}

/// La vista solo abre la interfaz local: un enlace o un script no pueden llevarla a otra web ni a una página
/// data: (que no tiene la política de contenido de AGRO). Las páginas propias de carga y error sí pasan.
fn navigation_guard(server: &Server) -> impl Fn(String) -> bool + 'static {
    let own = format!("http://127.0.0.1:{}/", server.port);
    move |url: String| {
        url.starts_with(&own)
            || url == "about:blank"
            || (url.starts_with("data:") && OWN_PAGE.swap(false, Ordering::SeqCst))
    }
}

/// Se pone justo antes de mostrar una página propia (carga o error): deja pasar esa navigación y nada más.
static OWN_PAGE: AtomicBool = AtomicBool::new(false);

/// Perfil de la vista (caché, almacenamiento local) fuera de la carpeta del proyecto, donde trabajan las
/// cuadrillas. La primera vez se copia el que había en data\webview, para no perder notas, pizarra ni chats.
fn webview_folder(data: &Path) -> PathBuf {
    let old = data.join("webview");
    let Some(local) = std::env::var_os("LOCALAPPDATA") else { return old };
    let target = PathBuf::from(local).join("AGRO").join("webview");
    if !target.exists() && old.is_dir() {
        if let Err(error) = copy_tree(&old, &target) {
            applog::write(data, &format!("No se pudo mover el perfil de la vista ({error}); se usa el de data"));
            let _ = std::fs::remove_dir_all(&target);
            return old;
        }
        applog::write(data, &format!("Perfil de la vista copiado a {}", target.display()));
    }
    target
}

fn copy_tree(from: &Path, to: &Path) -> std::io::Result<()> {
    std::fs::create_dir_all(to)?;
    for entry in std::fs::read_dir(from)? {
        let entry = entry?;
        let kind = entry.file_type()?;
        let destination = to.join(entry.file_name());
        if kind.is_dir() {
            copy_tree(&entry.path(), &destination)?;
        } else if kind.is_file() {
            std::fs::copy(entry.path(), destination)?;
        }
    }
    Ok(())
}

fn show_error_page(webview: &WebView, detail: &str, log: &Path) {
    OWN_PAGE.store(true, Ordering::SeqCst);
    if webview.load_html(&pages::error(detail, log)).is_err() {
        win::show_error(TITLE, detail);
    }
}

fn executable_folder() -> PathBuf {
    std::env::current_exe()
        .ok()
        .and_then(|executable| executable.parent().map(Path::to_path_buf))
        .unwrap_or_else(|| PathBuf::from("."))
}

/// Carpeta del proyecto: la primera, subiendo desde el ejecutable, que contiene el servidor.
fn project_root() -> Result<PathBuf, String> {
    let executable = std::env::current_exe().map_err(|error| format!("No se pudo localizar AGRO.exe: {error}"))?;
    executable
        .ancestors()
        .find(|folder| folder.join("agro").join("app").join("server.py").is_file())
        .map(Path::to_path_buf)
        .ok_or_else(|| format!("AGRO.exe debe estar en la carpeta del proyecto.\nEstá en {}", executable.display()))
}
