//! A failed import selection has no profile of its own for tray or IPC election.
use crate::{
    appearance::EditorUi as _,
    controller::ImportOffer,
    platform::{Command, Desktop},
};
use eframe::egui;
use std::{
    cell::{Cell, RefCell},
    path::{Path, PathBuf},
    rc::Rc,
    sync::mpsc::{self, Receiver, TryRecvError},
};

struct Problem {
    title: &'static str,
    help: &'static str,
    detail: String,
    retry: Rc<Cell<bool>>,
    german: bool,
}

impl eframe::App for Problem {
    fn ui(&mut self, ui: &mut egui::Ui, _frame: &mut eframe::Frame) {
        let text = |s| crate::language::text(self.german, s);
        egui::CentralPanel::default().show(ui, |ui| {
            ui.heading(text(self.title));
            ui.label(text(&self.detail));
            ui.label(text(self.help));
            ui.horizontal(|ui| {
                if ui.button(text("Try again")).clicked() {
                    self.retry.set(true);
                    ui.ctx().send_viewport_cmd(egui::ViewportCommand::Close);
                }
                if ui.button(text("Quit")).clicked() {
                    ui.ctx().send_viewport_cmd(egui::ViewportCommand::Close);
                }
            });
        });
    }
}

pub(super) fn retry(
    windows: &mut crate::graphics::Windows,
    detail: String,
) -> Result<bool, eframe::Error> {
    retry_dialog(
        windows,
        "Could not open the saved profile",
        "Check the registered import and its original location, then try again.",
        detail,
    )
}

pub(super) fn retry_login(
    windows: &mut crate::graphics::Windows,
    detail: String,
) -> Result<bool, eframe::Error> {
    retry_dialog(
        windows,
        "Could not update login startup",
        "Check the existing login entry and open the updated application again.",
        detail,
    )
}

fn retry_dialog(
    windows: &mut crate::graphics::Windows,
    title: &'static str,
    help: &'static str,
    detail: String,
) -> Result<bool, eframe::Error> {
    let decision = Rc::new(Cell::new(false));
    let retry = decision.clone();
    let options = dialog_options([540., 210.]);
    windows.dialog(
        options,
        Box::new(move |cc| {
            crate::configure_window(cc);
            Ok(Box::new(Problem {
                title,
                help,
                detail,
                retry,
                german: crate::language::system_german(),
            }))
        }),
    )?;
    Ok(decision.get())
}

fn dialog_options(size: [f32; 2]) -> eframe::NativeOptions {
    let options = eframe::NativeOptions {
        viewport: crate::window::viewport().with_inner_size(size),
        persist_window: false,
        ..Default::default()
    };
    #[cfg(target_os = "linux")]
    let options = {
        let mut options = options;
        crate::window::configure_surface(&mut options, Default::default());
        options
    };
    options
}

#[derive(Default)]
pub(super) enum ImportDecision {
    #[default]
    Quit,
    Continue,
    Review,
    Imported(PathBuf, String),
}

#[derive(Default)]
struct ImportProgress {
    pending: Option<Receiver<Result<String, String>>>,
    quitting: bool,
}

impl ImportProgress {
    // eframe runs logic even when the compositor withholds frames from a hidden window.
    fn advance(
        &mut self,
        ctx: &egui::Context,
        commands: impl Iterator<Item = Command>,
    ) -> Option<Result<String, String>> {
        use egui::ViewportCommand as Window;
        if ctx.input(|i| i.viewport().close_requested()) && self.pending.is_some() {
            self.quitting = true;
            ctx.send_viewport_cmd(Window::CancelClose);
        }
        for command in commands {
            match command {
                Command::Open => {
                    ctx.send_viewport_cmd(Window::Visible(true));
                    ctx.send_viewport_cmd(Window::Minimized(false));
                    ctx.send_viewport_cmd(Window::Focus);
                }
                Command::Quit | Command::Close => self.quitting = true,
                _ => {}
            }
        }
        let result = match self.pending.as_ref().map(Receiver::try_recv) {
            Some(Ok(result)) => Some(result),
            Some(Err(TryRecvError::Disconnected)) => {
                Some(Err("The import worker stopped unexpectedly".into()))
            }
            None | Some(Err(TryRecvError::Empty)) => None,
        };
        if result.is_some() {
            self.pending = None;
        }
        let result = if self.quitting { None } else { result };
        if result.as_ref().is_some_and(Result::is_ok) {
            self.quitting = true;
        }
        if self.quitting && self.pending.is_none() {
            ctx.send_viewport_cmd(Window::Close);
        }
        result
    }
}

struct ImportDialog {
    offer: Option<ImportOffer>,
    detail: Option<String>,
    worker: PathBuf,
    progress: ImportProgress,
    decision: Rc<RefCell<ImportDecision>>,
    desktop: Rc<RefCell<Desktop>>,
    german: bool,
}

impl eframe::App for ImportDialog {
    fn logic(&mut self, ctx: &egui::Context, _frame: &mut eframe::Frame) {
        let desktop = self.desktop.borrow();
        match self.progress.advance(ctx, desktop.commands.try_iter()) {
            Some(Ok(token)) => {
                let destination = self
                    .offer
                    .as_ref()
                    .expect("confirmed offer")
                    .destination
                    .clone();
                *self.decision.borrow_mut() = ImportDecision::Imported(destination, token);
            }
            Some(Err(error)) => self.detail = Some(error),
            None => {}
        }
    }

    fn ui(&mut self, ui: &mut egui::Ui, _frame: &mut eframe::Frame) {
        if self.progress.quitting && self.progress.pending.is_none() {
            return;
        }
        let text = |s| crate::language::text(self.german, s);
        egui::CentralPanel::default().show(ui, |ui| {
            let resume = self.offer.as_ref().is_some_and(|offer| offer.resume);
            let portable = self.offer.as_ref().is_some_and(|offer| offer.requires_portable);
            let previous = self.offer.as_ref().and_then(|offer| offer.previous_destination.as_ref());
            let (title, confirm) = if portable {
                ("Open your .NET profile in the portable application", "")
            } else if resume {
                ("Finish your .NET profile import?", "Finish import")
            } else if previous.is_some() {
                ("Import the updated .NET profile?", "Import updated profile")
            } else {
                ("Import your .NET profile?", "Import profile")
            };
            ui.heading(text(title));
            let action_space = ui.spacing().interact_size.y * 2. + ui.spacing().item_spacing.y * 4.;
            egui::ScrollArea::vertical().max_height((ui.available_height() - action_space).max(40.)).show(ui, |ui| {
                if let Some(offer) = &self.offer {
                    ui.label(text("Existing .NET profile"));
                    ui.label(offer.source.display().to_string());
                    if portable {
                        ui.add_space(8.);
                        ui.label(text("Quit Immich Folder Watch in all sessions and uninstall the Flatpak, keeping its app data. Open the portable Rust application and choose Import profile."));
                    } else {
                        if let Some(previous) = previous {
                            ui.label(text("Previous Rust profile"));
                            ui.label(previous.display().to_string());
                        }
                        ui.label(text("Rust profile destination"));
                        ui.label(offer.destination.display().to_string());
                        ui.add_space(8.);
                        ui.label(text(if offer.prepared_flatpak {
                            "The update preserved your original .NET profile. Rust will copy its settings and sync history to the destination above and start monitoring its folders."
                        } else if previous.is_some() {
                            "Continue if the .NET profile contains the sync history you want to use. Quit and uninstall the .NET app, keeping its data. Rust will start monitoring its folders. Your previous Rust settings, history and backups stay in the folder shown above."
                        } else {
                            "Quit the .NET app in all sessions and uninstall it, keeping its app data. Rust will open a writable copy of its settings and sync history and monitor its configured folders."
                        }));
                        if offer.prepared_flatpak && previous.is_some() {
                            ui.label(text("Your previous Rust profile and its backups stay in the folder shown above."));
                        }
                    }
                }
                if let Some(error) = &self.detail {
                    ui.colored_label(ui.visuals().error_fg_color, crate::language::text(self.german, error));
                }
            });
            if self.progress.pending.is_some() { ui.spinner(); ui.label(text("Importing profile…")); }
            ui.available_ui(self.progress.pending.is_none(), |ui| ui.horizontal_wrapped(|ui| {
                if let Some(offer) = &self.offer
                    && !offer.requires_portable
                    && ui.button(text(confirm)).clicked() {
                    let (send, receive) = mpsc::channel();
                    let offer = offer.clone();
                    let worker = self.worker.clone();
                    let wake = ui.ctx().clone();
                    self.progress.pending = Some(receive);
                    self.detail = None;
                    std::thread::spawn(move || {
                        let _ = send.send(offer.confirm(&worker));
                        wake.request_repaint();
                    });
                }
                if self.detail.is_some() && ui.button(text("Review paths again")).clicked() {
                    *self.decision.borrow_mut() = ImportDecision::Review;
                    ui.ctx().send_viewport_cmd(egui::ViewportCommand::Close);
                }
                if !resume && previous.is_none() && ui.button(text("Continue without importing")).clicked() {
                    *self.decision.borrow_mut() = ImportDecision::Continue;
                    ui.ctx().send_viewport_cmd(egui::ViewportCommand::Close);
                }
                if ui.button(text("Quit")).clicked() {
                    ui.ctx().send_viewport_cmd(egui::ViewportCommand::Close);
                }
            }));
        });
    }
}

pub(super) fn import(
    windows: &mut crate::graphics::Windows,
    worker: &Path,
    offer: Option<ImportOffer>,
    detail: Option<String>,
    desktop: Desktop,
) -> Result<(ImportDecision, Desktop), eframe::Error> {
    let decision = Rc::new(RefCell::new(ImportDecision::Quit));
    let desktop = Rc::new(RefCell::new(desktop));
    let dialog = ImportDialog {
        offer,
        detail,
        worker: worker.to_owned(),
        progress: ImportProgress::default(),
        decision: decision.clone(),
        desktop: desktop.clone(),
        german: crate::language::system_german(),
    };
    windows.dialog(
        dialog_options([660., 350.]),
        Box::new(move |cc| {
            crate::configure_window(cc);
            dialog.desktop.borrow_mut().attach(cc);
            Ok(Box::new(dialog))
        }),
    )?;
    let result = decision.take();
    let desktop = Rc::try_unwrap(desktop)
        .ok()
        .expect("closed import window")
        .into_inner();
    Ok((result, desktop))
}

#[cfg(test)]
mod tests {
    use super::*;
    use egui::{Context, RawInput, ViewportCommand as Window, ViewportEvent, ViewportId};

    #[test]
    fn hidden_dialog_handles_open_and_waits_for_the_confirmed_import_before_quitting() {
        let ctx = Context::default();
        let root = ViewportId::ROOT;
        let mut input = RawInput::default();
        let (send, receive) = mpsc::channel();
        let mut progress = ImportProgress {
            pending: Some(receive),
            quitting: false,
        };
        input.viewports.get_mut(&root).unwrap().occluded = Some(true);
        let reopened = ctx.run_logic(&input, |ctx| {
            assert!(progress.advance(ctx, [Command::Open].into_iter()).is_none());
        });
        assert_eq!(
            reopened.viewport_commands[&root],
            [
                Window::Visible(true),
                Window::Minimized(false),
                Window::Focus
            ]
        );
        input
            .viewports
            .get_mut(&root)
            .unwrap()
            .events
            .push(ViewportEvent::Close);
        let waiting = ctx.run_logic(&input, |ctx| {
            assert!(progress.advance(ctx, std::iter::empty()).is_none());
        });
        assert_eq!(waiting.viewport_commands[&root], [Window::CancelClose]);
        assert!(progress.pending.is_some());
        send.send(Ok("test selection".into())).unwrap();
        input.viewports.get_mut(&root).unwrap().events.clear();
        let drained = ctx.run_logic(&input, |ctx| {
            assert!(progress.advance(ctx, std::iter::empty()).is_none());
        });
        assert_eq!(drained.viewport_commands[&root], [Window::Close]);
        assert!(progress.pending.is_none());
    }
}
