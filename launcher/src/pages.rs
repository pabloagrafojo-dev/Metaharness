//! Páginas propias de la ventana: arranque y error. Se muestran antes de que exista el servidor.

use std::path::Path;

const STYLE: &str = r#"
  :root { color-scheme: dark; }
  * { box-sizing: border-box; margin: 0; }
  body {
    height: 100vh; display: grid; place-items: center;
    background: radial-gradient(1200px 700px at 50% 35%, #172238 0%, #0b1020 60%, #070a14 100%);
    color: #e7ecf7; font: 15px/1.5 "Segoe UI Variable Text", "Segoe UI", system-ui, sans-serif;
    user-select: none;
  }
  main { display: grid; justify-items: center; gap: 22px; max-width: 720px; padding: 32px; text-align: center; }
  .mark {
    width: 72px; height: 72px; border-radius: 18px; display: grid; place-items: center;
    background: linear-gradient(180deg, #3b82f6, #7c5cff); color: #fff;
    font: 700 40px/1 "Segoe UI", system-ui, sans-serif; box-shadow: 0 18px 50px -12px #4f6bff80;
  }
  h1 { font-size: 22px; font-weight: 600; letter-spacing: .01em; }
  p { color: #a9b3c9; }
  .bar { width: 220px; height: 3px; border-radius: 3px; background: #ffffff14; overflow: hidden; }
  .bar i { display: block; width: 40%; height: 100%; border-radius: 3px; background: #6d8bff;
           animation: slide 1.1s ease-in-out infinite alternate; }
  @keyframes slide { from { transform: translateX(-10%); } to { transform: translateX(160%); } }
  @media (prefers-reduced-motion: reduce) { .bar i { animation: none; width: 100%; opacity: .5; } }
  pre {
    width: 100%; max-height: 42vh; overflow: auto; text-align: left; padding: 14px 16px; border-radius: 10px;
    background: #0000004d; border: 1px solid #ffffff14; color: #d5dcee; font: 12.5px/1.5 Consolas, monospace;
    white-space: pre-wrap; user-select: text;
  }
  code { color: #c7d2fe; user-select: text; }
"#;

pub fn loading() -> String {
    page("<main><div class=\"mark\">S</div><h1>AGRO</h1><div class=\"bar\" role=\"progressbar\" aria-label=\"Arrancando\"><i></i></div><p>Arrancando el servidor local…</p></main>")
}

pub fn error(detail: &str, log: &Path) -> String {
    let body = format!(
        "<main><div class=\"mark\">S</div><h1>AGRO no ha podido arrancar</h1><pre>{}</pre>\
         <p>Registro completo: <code>{}</code></p><p>Cierra la ventana y vuelve a abrir AGRO.exe.</p></main>",
        escape(detail),
        escape(&log.display().to_string())
    );
    page(&body)
}

fn page(body: &str) -> String {
    format!("<!doctype html><html lang=\"es\"><head><meta charset=\"utf-8\"><title>AGRO</title><style>{STYLE}</style></head><body>{body}</body></html>")
}

fn escape(text: &str) -> String {
    text.replace('&', "&amp;").replace('<', "&lt;").replace('>', "&gt;").replace('"', "&quot;")
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn error_text_is_escaped() {
        let html = error("<script>alert(1)</script>", Path::new("C:\\datos\\servidor.log"));
        assert!(html.contains("&lt;script&gt;") && !html.contains("<script>"));
    }
}
