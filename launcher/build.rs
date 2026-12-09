//! Enlaza el icono y los datos de versión ya compilados en `assets/`:
//! `agro.res` con el enlazador de Microsoft y `agro_res.o` con el de GNU, que no acepta `.res`.
//! Para regenerarlos: `zig rc assets/agro.rc assets/agro.res` (o, para cambiar solo el icono,
//! `python assets/ico2res.py assets/agro.ico assets/agro.res`) y
//! `python assets/res2coff.py assets/agro.res assets/agro_res.o`.

fn main() {
    let assets = std::path::Path::new(env!("CARGO_MANIFEST_DIR")).join("assets");
    let resources = match std::env::var("CARGO_CFG_TARGET_ENV").as_deref() {
        Ok("msvc") => assets.join("agro.res"),
        Ok("gnu") => assets.join("agro_res.o"),
        _ => return,
    };
    println!("cargo:rerun-if-changed={}", resources.display());
    println!("cargo:rustc-link-arg-bins={}", resources.display());
}
