//! Posición y tamaño de la ventana entre sesiones, guardados en `data/ventana.txt`.

use std::fs;
use std::path::Path;

use tao::dpi::{LogicalSize, PhysicalPosition, PhysicalSize};
use tao::monitor::MonitorHandle;
use tao::window::{Window, WindowBuilder};

const FILE_NAME: &str = "ventana.txt";
const DEFAULT_WIDTH: f64 = 1500.0;
const DEFAULT_HEIGHT: f64 = 900.0;
const SMALLEST: u32 = 600;
const LARGEST: u32 = 16_000;
const VISIBLE_MARGIN: i64 = 80; // parte de la ventana que debe caer dentro de un monitor
const FARTHEST: i32 = 1_000_000; // ningún escritorio llega tan lejos: un valor así es un archivo roto

#[derive(Clone, Copy, Debug, PartialEq)]
pub struct Placement {
    x: i32,
    y: i32,
    width: u32,
    height: u32,
    maximized: bool,
}

pub fn load(data: &Path) -> Option<Placement> {
    parse(&fs::read_to_string(data.join(FILE_NAME)).ok()?)
}

/// Minimizada no se guarda nada (Windows la manda a -32000). Maximizada se guarda el tamaño normal de antes,
/// para que al desmaximizar no quede del tamaño de la pantalla.
pub fn save(data: &Path, window: &Window) {
    if window.is_minimized() {
        return;
    }
    let maximized = window.is_maximized();
    let previous = load(data);
    let line = match (maximized, previous) {
        (true, Some(before)) => format!("{} {} {} {} 1", before.x, before.y, before.width, before.height),
        _ => {
            let Ok(position) = window.outer_position() else { return };
            let size = window.inner_size();
            format!("{} {} {} {} {}", position.x, position.y, size.width, size.height, u8::from(maximized))
        }
    };
    // Perder la posición no impide cerrar: se usará la de por defecto.
    let _ = fs::write(data.join(FILE_NAME), line);
}

/// Aplica la posición guardada si sigue cayendo en algún monitor; si no, tamaño por defecto y maximizada.
pub fn apply(builder: WindowBuilder, placement: Option<Placement>, monitors: impl Iterator<Item = MonitorHandle>) -> WindowBuilder {
    let usable = placement.filter(|saved| is_visible(saved, monitors));
    let Some(saved) = usable else {
        return builder.with_inner_size(LogicalSize::new(DEFAULT_WIDTH, DEFAULT_HEIGHT)).with_maximized(true);
    };
    builder
        .with_position(PhysicalPosition::new(saved.x, saved.y))
        .with_inner_size(PhysicalSize::new(saved.width, saved.height))
        .with_maximized(saved.maximized)
}

fn is_visible(saved: &Placement, monitors: impl Iterator<Item = MonitorHandle>) -> bool {
    let areas = monitors.map(|monitor| {
        let (origin, size) = (monitor.position(), monitor.size());
        (i64::from(origin.x), i64::from(origin.y), i64::from(size.width), i64::from(size.height))
    });
    inside_any(saved, areas)
}

/// En `i64`: una posición enorme sumada al margen no se desborda.
fn inside_any(saved: &Placement, mut areas: impl Iterator<Item = (i64, i64, i64, i64)>) -> bool {
    let (x, y) = (i64::from(saved.x) + VISIBLE_MARGIN, i64::from(saved.y) + VISIBLE_MARGIN);
    areas.any(|(left, top, width, height)| x >= left && y >= top && x < left + width && y < top + height)
}

fn parse(text: &str) -> Option<Placement> {
    let fields: Vec<&str> = text.split_whitespace().collect();
    let [x, y, width, height, maximized] = fields.as_slice() else { return None };
    let placement = Placement {
        x: x.parse().ok()?,
        y: y.parse().ok()?,
        width: width.parse().ok()?,
        height: height.parse().ok()?,
        maximized: *maximized == "1",
    };
    let sane = |side: u32| (SMALLEST..=LARGEST).contains(&side);
    let near = |coordinate: i32| (-FARTHEST..=FARTHEST).contains(&coordinate);
    (sane(placement.width) && sane(placement.height) && near(placement.x) && near(placement.y)).then_some(placement)
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn reads_a_saved_placement() {
        let expected = Placement { x: -8, y: 12, width: 1600, height: 950, maximized: true };
        assert_eq!(parse("-8 12 1600 950 1\n"), Some(expected));
    }

    #[test]
    fn rejects_broken_or_absurd_values() {
        assert_eq!(parse(""), None);
        assert_eq!(parse("1 2 3"), None);
        assert_eq!(parse("0 0 10 10 0"), None);
        assert_eq!(parse("a b c d e"), None);
        assert_eq!(parse("2147483647 0 1600 950 0"), None);
    }

    #[test]
    fn huge_positions_do_not_overflow_the_visibility_check() {
        let far = Placement { x: i32::MAX, y: i32::MAX, width: 1600, height: 950, maximized: false };
        assert!(!inside_any(&far, [(0, 0, 2560, 1440)].into_iter()));
        let near = Placement { x: 100, y: 100, width: 1600, height: 950, maximized: false };
        assert!(inside_any(&near, [(0, 0, 2560, 1440)].into_iter()));
    }
}
