#![cfg_attr(windows, windows_subsystem = "windows")]
#![deny(unsafe_code)]

mod app;
mod autostart;
mod controller;
mod model;
mod picker;
mod platform;
#[cfg(target_os = "linux")]
mod platform_linux;
#[cfg(windows)]
mod platform_windows;

use eframe::egui;
use std::path::PathBuf;
use std::sync::Arc;

fn main() -> Result<(), Box<dyn std::error::Error>> {
    let mut args = std::env::args_os().skip(1);
    let mut selected = None;
    let mut background = false;
    while let Some(option) = args.next() {
        if option == "--profile" && selected.is_none() {
            selected = Some(PathBuf::from(
                args.next().ok_or("--profile needs a directory")?,
            ));
        } else if option == "--background" || option == "--autostart" {
            background = true;
        } else {
            return Err("Usage: immich-folder-watch [--profile DIRECTORY] [--background]".into());
        }
    }
    let path = selected
        .or_else(platform::profile_path)
        .ok_or("No per-user data directory")?;
    let path = std::path::absolute(path)?;
    let Some(mut desktop) = platform::Desktop::elect(&path, background)? else {
        return Ok(());
    };
    let visible = !background || !desktop.primary.tray_available();
    let worker = std::env::current_exe()?.with_file_name(if cfg!(windows) {
        "immich-folder-watch-worker.exe"
    } else {
        "immich-folder-watch-worker"
    });
    let options = eframe::NativeOptions {
        viewport: egui::ViewportBuilder::default()
            .with_visible(visible)
            .with_title("Immich Folder Watch")
            .with_app_id("immich-folder-watch-prototype")
            .with_inner_size([820.0, 630.0])
            .with_min_inner_size([420.0, 350.0]),
        persist_window: false,
        ..Default::default()
    };
    eframe::run_native(
        "Immich Folder Watch",
        options,
        Box::new(move |cc| {
            desktop.attach(cc);
            install_fonts(&cc.egui_ctx);
            Ok(Box::new(app::App::new(
                cc.egui_ctx.clone(),
                worker,
                Some(path),
                desktop,
                background,
            )))
        }),
    )?;
    Ok(())
}

fn install_fonts(ctx: &egui::Context) {
    use egui::FontFamily::{Monospace, Proportional};
    let mut fonts = egui::FontDefinitions::empty();
    for (name, bytes, families) in [
        (
            "Noto Sans",
            include_bytes!("../../assets/fonts/NotoSans-Regular.ttf").as_slice(),
            &[Proportional][..],
        ),
        (
            "Noto Sans Mono",
            include_bytes!("../../assets/fonts/NotoSansMono-Regular.ttf").as_slice(),
            &[Monospace][..],
        ),
        (
            "Noto Sans Symbols 2",
            include_bytes!(
                "../../../tools/rust-qa/gui/artifacts/fonts/NotoSansSymbols2-Regular.ttf"
            )
            .as_slice(),
            &[Proportional, Monospace][..],
        ),
        (
            "Noto Sans Arabic",
            include_bytes!("../../../tools/rust-qa/gui/artifacts/fonts/NotoSansArabic-Regular.ttf")
                .as_slice(),
            &[Proportional, Monospace][..],
        ),
        (
            "Noto Sans CJK JP",
            include_bytes!("../../../tools/rust-qa/gui/artifacts/fonts/NotoSansCJKjp-Regular.otf")
                .as_slice(),
            &[Proportional, Monospace][..],
        ),
    ] {
        fonts
            .font_data
            .insert(name.into(), Arc::new(egui::FontData::from_static(bytes)));
        for family in families {
            fonts
                .families
                .entry(family.clone())
                .or_default()
                .push(name.into());
        }
    }
    ctx.set_fonts(fonts);
}
