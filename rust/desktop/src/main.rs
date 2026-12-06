#![cfg_attr(windows, windows_subsystem = "windows")]
#![deny(unsafe_code)]

mod app;
mod appearance;
mod autostart;
mod controller;
mod language;
mod login_settings;
mod model;
mod notifications;
mod picker;
mod platform;
#[cfg(target_os = "linux")]
mod platform_linux;
#[cfg(windows)]
mod platform_windows;
mod startup;
mod window;

use eframe::egui;
use std::path::PathBuf;
use std::sync::Arc;

fn main() -> Result<(), Box<dyn std::error::Error>> {
    let mut args = std::env::args_os().skip(1);
    let mut selected = None;
    let mut background = false;
    let mut expected = None;
    while let Some(option) = args.next() {
        if option == "--profile" && selected.is_none() {
            selected = Some(PathBuf::from(
                args.next().ok_or("--profile needs a directory")?,
            ));
        } else if option == "--expect-profile" && expected.is_none() {
            expected = Some(
                args.next()
                    .and_then(|v| v.into_string().ok())
                    .ok_or("--expect-profile needs a selection")?,
            );
        } else if option == "--background" || option == "--autostart" {
            background = true;
        } else {
            return Err("Usage: immich-folder-watch [--profile DIRECTORY] [--background]".into());
        }
    }
    let worker = std::env::current_exe()?.with_file_name(if cfg!(windows) {
        "immich-folder-watch-worker.exe"
    } else {
        "immich-folder-watch-worker"
    });
    let scheduled = background;
    let mut election = None;
    let (profile, desktop, login_update) = loop {
        let controller::StartupSelection {
            profile,
            offer,
            warning,
        } = match controller::select_profile(
            &worker,
            selected.as_deref(),
            expected.as_deref(),
            scheduled,
        ) {
            Ok(selection) => selection,
            Err(error) => {
                if !startup::retry(error)? {
                    return Ok(());
                }
                background = false;
                continue;
            }
        };
        // A foreground launch of the updated package may activate the old
        // editor in the tray. Retarget before election so the next sign-in
        // still opens the chosen package. Scheduled starts never retarget.
        let login_update = if !scheduled && offer.is_none() && warning.is_none() {
            autostart::relocate(&profile).err()
        } else {
            None
        };
        let desktop = match election.take() {
            Some((path, desktop)) if path == profile.path => desktop,
            old => {
                drop(old);
                let Some(desktop) = platform::Desktop::elect(&profile.path, background)? else {
                    if let Some(error) = login_update
                        && startup::retry_login(error)?
                    {
                        continue;
                    }
                    return Ok(());
                };
                desktop
            }
        };
        if offer.is_none() && warning.is_none() {
            break (profile, desktop, login_update);
        }
        let (action, desktop) = startup::import(&worker, offer, warning, desktop)?;
        match action {
            startup::ImportDecision::Quit => return Ok(()),
            startup::ImportDecision::Continue => {
                let update = (!scheduled)
                    .then(|| autostart::relocate(&profile).err())
                    .flatten();
                break (profile, desktop, update);
            }
            startup::ImportDecision::Review => {}
            startup::ImportDecision::Imported(destination, token) => {
                selected = Some(destination);
                expected = Some(token);
            }
        }
        election = Some((profile.path, desktop));
    };
    let visible = !background || !desktop.primary.tray_available();
    let initial = egui::Context::default();
    let mut app = app::App::new(initial.clone(), worker, Some(profile), desktop, background);
    if let Some(error) = login_update {
        app.notice(error, true);
    }
    app.suspended = !visible;
    let app = std::rc::Rc::new(std::cell::RefCell::new(app));
    loop {
        if !app.borrow_mut().wait_hidden(&initial) {
            break;
        }
        let mut options = eframe::NativeOptions {
            viewport: egui::ViewportBuilder::default()
                .with_title("Immich Folder Watch")
                .with_app_id("immich-folder-watch-prototype")
                .with_inner_size([820., 630.])
                .with_min_inner_size([420., 350.]),
            persist_window: false,
            ..Default::default()
        };
        let mailbox = Arc::new(std::sync::atomic::AtomicBool::new(false));
        #[cfg(target_os = "linux")]
        window::configure_surface(&mut options, mailbox.clone());
        let state = app.clone();
        eframe::run_native(
            "Immich Folder Watch",
            options,
            Box::new(move |cc| {
                use raw_window_handle::{HasWindowHandle, RawWindowHandle};
                let wayland = cc
                    .window_handle()
                    .is_ok_and(|h| matches!(h.as_raw(), RawWindowHandle::Wayland(_)));
                state.borrow_mut().mapped(cc, wayland);
                configure_window(cc);
                Ok(Box::new(window::Window(
                    state,
                    wayland && mailbox.load(std::sync::atomic::Ordering::Acquire),
                )))
            }),
        )?;
        if !app.borrow().suspended {
            break;
        }
    }
    Ok(())
}

fn configure_window(cc: &eframe::CreationContext<'_>) {
    #[cfg(windows)]
    platform_windows::install_appearance(cc);
    let ctx = &cc.egui_ctx;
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
