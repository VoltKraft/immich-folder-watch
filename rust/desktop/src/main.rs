#![cfg_attr(windows, windows_subsystem = "windows")]
#![deny(unsafe_code)]

mod app;
mod appearance;
#[cfg(target_os = "linux")]
#[path = "platform_linux/appearance_style.rs"]
mod appearance_style;
mod autostart;
mod controller;
mod graphics;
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
#[cfg(all(windows, target_arch = "x86_64"))]
#[path = "../../apps/immich-folder-watch/src/service_default.rs"]
mod service_default;
#[cfg(target_os = "linux")]
mod session_monitor;
mod startup;
mod window;

use eframe::egui;
use std::ffi::OsString;
use std::path::PathBuf;
use std::sync::Arc;

#[derive(Debug, Default, PartialEq, Eq)]
struct LaunchOptions {
    profile: Option<PathBuf>,
    expected: Option<String>,
    background: bool,
}

impl LaunchOptions {
    fn parse(mut args: impl Iterator<Item = OsString>) -> Result<Self, &'static str> {
        let mut options = Self::default();
        while let Some(option) = args.next() {
            if option == "--profile" && options.profile.is_none() {
                options.profile = Some(PathBuf::from(
                    args.next().ok_or("--profile needs a directory")?,
                ));
            } else if option == "--expect-profile" && options.expected.is_none() {
                options.expected = Some(
                    args.next()
                        .and_then(|v| v.into_string().ok())
                        .ok_or("--expect-profile needs a selection")?,
                );
            } else if option.eq_ignore_ascii_case("--background")
                || option.eq_ignore_ascii_case("--autostart")
            {
                options.background = true;
            } else {
                return Err(
                    "Usage: immich-folder-watch [--profile DIRECTORY] [--expect-profile TOKEN] [--background | --autostart]",
                );
            }
        }
        Ok(options)
    }
}

fn main() -> Result<(), Box<dyn std::error::Error>> {
    let args: Vec<_> = std::env::args_os().skip(1).collect();
    #[cfg(all(windows, target_arch = "x86_64"))]
    if args.len() == 1 && args[0].eq_ignore_ascii_case("--migrate-legacy-user") {
        let worker = std::env::current_exe()?.with_file_name("immich-folder-watch-worker.exe");
        controller::migrate_legacy_user(&worker)?;
        return Ok(());
    }
    #[cfg(target_os = "linux")]
    let options = if args == ["--portal-login"] {
        let Some(profile) = autostart::portal::launch_profile()? else {
            return Ok(());
        };
        LaunchOptions {
            profile: Some(profile.path),
            expected: profile.selection,
            background: true,
        }
    } else {
        LaunchOptions::parse(args.into_iter())?
    };
    #[cfg(not(target_os = "linux"))]
    let options = LaunchOptions::parse(args.into_iter())?;
    let LaunchOptions {
        profile: mut selected,
        mut expected,
        mut background,
    } = options;
    let worker = std::env::current_exe()?.with_file_name(if cfg!(windows) {
        "immich-folder-watch-worker.exe"
    } else {
        "immich-folder-watch-worker"
    });
    let mut windows = graphics::Windows::default();
    let scheduled = background;
    let mut election = None;
    let (profile, desktop, login_update, _default_reservation) = loop {
        let choose = || {
            controller::select_profile(&worker, selected.as_deref(), expected.as_deref(), scheduled)
        };
        #[cfg(all(windows, target_arch = "x86_64"))]
        let selection = service_default::select(
            choose,
            |s| s.profile.path.as_path(),
            |path| service_default::share(path).map_err(|error| error.to_string()),
        );
        #[cfg(not(all(windows, target_arch = "x86_64")))]
        let selection = choose().map(|value| (value, ()));
        let (
            controller::StartupSelection {
                profile,
                offer,
                warning,
            },
            reservation,
        ) = match selection {
            Ok(selection) => selection,
            Err(error) => {
                if !startup::retry(&mut windows, error)? {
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
                        && startup::retry_login(&mut windows, error)?
                    {
                        continue;
                    }
                    return Ok(());
                };
                desktop
            }
        };
        if offer.is_none() && warning.is_none() {
            break (profile, desktop, login_update, reservation);
        }
        let (action, desktop) = startup::import(&mut windows, &worker, offer, warning, desktop)?;
        match action {
            startup::ImportDecision::Quit => return Ok(()),
            startup::ImportDecision::Continue => {
                let update = (!scheduled)
                    .then(|| autostart::relocate(&profile).err())
                    .flatten();
                break (profile, desktop, update, reservation);
            }
            startup::ImportDecision::Review => {}
            startup::ImportDecision::Imported(destination, token) => {
                selected = Some(destination);
                expected = Some(token);
            }
        }
        election = Some((profile.path, desktop));
    };
    #[cfg(windows)]
    let control = desktop.control.clone();
    let initial = egui::Context::default();
    let mut app = app::App::new(initial.clone(), worker, Some(profile), desktop, background);
    if let Some(error) = login_update {
        app.notice(error, true);
    }
    let mut retained = app.suspended;
    let app = std::rc::Rc::new(std::cell::RefCell::new(app));
    let mut retry = false;
    let mut focus = None;
    loop {
        if !app.borrow_mut().wait_hidden(&initial) {
            break;
        }
        let options = eframe::NativeOptions {
            viewport: window::viewport()
                .with_inner_size([820., 630.])
                .with_min_inner_size([420., 350.]),
            persist_window: false,
            ..Default::default()
        };
        let mailbox = Arc::new(std::sync::atomic::AtomicBool::new(false));
        #[cfg(target_os = "linux")]
        let options = {
            let mut options = options;
            window::configure_surface(&mut options, mailbox.clone());
            options
        };
        let surface_config = options.wgpu_options.surface;
        let state = app.clone();
        #[cfg(windows)]
        let activation = windows
            .activation()
            .inspect_err(|_| app.borrow_mut().drain_after_window_failure(&initial))?;
        #[cfg(windows)]
        let wake = activation.clone();
        let outcome = windows.run_with_close(
            options,
            Box::new(move |cc| {
                use raw_window_handle::HasWindowHandle;
                let surface = window::editor_surface(
                    cc.window_handle().ok().map(|h| h.as_raw()),
                    mailbox.load(std::sync::atomic::Ordering::Acquire),
                    surface_config,
                );
                state.borrow_mut().mapped(
                    cc,
                    surface.recreate_on_hide,
                    #[cfg(windows)]
                    wake,
                );
                configure_window(cc);
                if let Some(id) = focus {
                    cc.egui_ctx.memory_mut(|m| m.request_focus(id));
                }
                Ok(Box::new(window::Window(state, surface.presentation)))
            }),
            &|ctx| {
                app.try_borrow_mut()
                    .is_ok_and(|mut editor| editor.hide_on_native_close(ctx))
            },
            #[cfg(windows)]
            Some(graphics::TrayEditor {
                wake: &activation,
                activate: &|| {
                    app.try_borrow_mut()
                        .is_ok_and(|mut editor| editor.activate_retained())
                },
                control: &control,
            }),
        );
        match outcome {
            Ok(graphics::Outcome::Lost {
                focus: previous,
                closed,
                recovered,
            }) => {
                retained = true;
                focus = if recovered {
                    previous
                } else {
                    previous.or(focus)
                };
                retry = app.borrow_mut().graphics_lost(retry && !recovered, closed);
                continue;
            }
            Err(eframe::Error::AppCreation(_)) if retained => {
                // A failed replacement must not drop the worker or the unsaved draft.
                retry = app.borrow_mut().graphics_lost(true, false);
                continue;
            }
            Err(error) => {
                app.borrow_mut().drain_after_window_failure(&initial);
                return Err(error.into());
            }
            Ok(graphics::Outcome::Closed) => {}
        }
        retry = false;
        focus = None;
        if !app.borrow().suspended {
            break;
        }
        retained = true;
    }
    Ok(())
}

fn configure_window(cc: &eframe::CreationContext<'_>) {
    #[cfg(windows)]
    {
        if let Err(error) = platform_windows::appearance::attach(cc) {
            eprintln!("Windows contrast observation unavailable: {error}");
        }
        cc.egui_ctx.add_plugin(appearance::Contrast::default());
    }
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

#[cfg(test)]
mod launch_options_tests {
    use super::{LaunchOptions, OsString, PathBuf};

    fn parse<const N: usize>(args: [&str; N]) -> Result<LaunchOptions, &'static str> {
        LaunchOptions::parse(args.into_iter().map(OsString::from))
    }

    #[test]
    fn background_aliases_ignore_ascii_case_and_preserve_profile_and_token() {
        for alias in ["--autostart", "--AuToStArT", "--background", "--BaCkGrOuNd"] {
            let expected = LaunchOptions {
                profile: Some(PathBuf::from("Portable Größe 50%=Fotos")),
                expected: Some("KeEp-CaSe".into()),
                background: true,
            };
            assert_eq!(
                parse([
                    alias,
                    "--profile",
                    "Portable Größe 50%=Fotos",
                    "--expect-profile",
                    "KeEp-CaSe"
                ]),
                Ok(expected)
            );
            assert!(
                parse(["--profile", "A", "--expect-profile", "Token", alias])
                    .unwrap()
                    .background
            );
        }
    }

    #[test]
    fn only_a_complete_option_changes_the_launch_mode() {
        assert_eq!(parse([]), Ok(LaunchOptions::default()));
        let values = parse([
            "--profile",
            "--AUTOSTART",
            "--expect-profile",
            "--Background",
        ])
        .unwrap();
        assert_eq!(values.profile, Some(PathBuf::from("--AUTOSTART")));
        assert_eq!(values.expected.as_deref(), Some("--Background"));
        assert!(!values.background);
        for unknown in ["--autostart-extra", "--background=true"] {
            assert!(parse([unknown]).is_err());
        }
        assert!(parse(["--profile"]).is_err());
        assert!(parse(["--expect-profile"]).is_err());
        assert!(parse(["--profile", "A", "--profile", "B"]).is_err());
    }
}
