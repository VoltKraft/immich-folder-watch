//! A failed import selection has no profile of its own for tray or IPC election.
use crate::{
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
    detail: String,
    retry: Rc<Cell<bool>>,
    german: bool,
}

impl eframe::App for Problem {
    fn ui(&mut self, ui: &mut egui::Ui, _frame: &mut eframe::Frame) {
        let text = |s| crate::language::text(self.german, s);
        egui::CentralPanel::default().show(ui, |ui| {
            ui.heading(text("Could not open the saved profile"));
            ui.label(&self.detail);
            ui.label(text(
                "Check the registered import and its original location, then try again.",
            ));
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

pub(super) fn retry(detail: String) -> Result<bool, eframe::Error> {
    let decision = Rc::new(Cell::new(false));
    let retry = decision.clone();
    let options = dialog_options([540., 210.]);
    eframe::run_native(
        "Immich Folder Watch",
        options,
        Box::new(move |cc| {
            crate::install_fonts(&cc.egui_ctx);
            Ok(Box::new(Problem {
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
        viewport: egui::ViewportBuilder::default()
            .with_title("Immich Folder Watch")
            .with_app_id("immich-folder-watch-prototype")
            .with_inner_size(size),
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

struct ImportDialog {
    offer: Option<ImportOffer>,
    detail: Option<String>,
    worker: PathBuf,
    pending: Option<Receiver<Result<String, String>>>,
    decision: Rc<RefCell<ImportDecision>>,
    desktop: Rc<RefCell<Desktop>>,
    german: bool,
    quitting: bool,
}

impl eframe::App for ImportDialog {
    fn ui(&mut self, ui: &mut egui::Ui, _frame: &mut eframe::Frame) {
        let close = || ui.ctx().send_viewport_cmd(egui::ViewportCommand::Close);
        if ui.ctx().input(|i| i.viewport().close_requested()) && self.pending.is_some() {
            self.quitting = true;
            ui.ctx()
                .send_viewport_cmd(egui::ViewportCommand::CancelClose);
        }
        while let Ok(command) = self.desktop.borrow().commands.try_recv() {
            match command {
                Command::Open => ui.ctx().send_viewport_cmd(egui::ViewportCommand::Focus),
                Command::Quit | Command::Close => self.quitting = true,
                _ => {}
            }
        }
        if let Some(pending) = &self.pending {
            match pending.try_recv() {
                Ok(Ok(token)) => {
                    if !self.quitting {
                        *self.decision.borrow_mut() = ImportDecision::Imported(
                            self.offer
                                .as_ref()
                                .expect("confirmed offer")
                                .destination
                                .clone(),
                            token,
                        );
                    }
                    self.pending = None;
                    close();
                    return;
                }
                Err(TryRecvError::Empty) => (),
                result => {
                    self.detail = Some(
                        result
                            .ok()
                            .and_then(Result::err)
                            .unwrap_or_else(|| "The import worker stopped unexpectedly".into()),
                    );
                    self.pending = None;
                }
            }
        }
        if self.quitting && self.pending.is_none() {
            close();
            return;
        }
        let text = |s| crate::language::text(self.german, s);
        egui::CentralPanel::default().show(ui, |ui| {
            let resume = self.offer.as_ref().is_some_and(|offer| offer.resume);
            ui.heading(text(if resume { "Finish your .NET profile import?" } else { "Import your .NET profile?" }));
            if let Some(offer) = &self.offer {
                ui.label(text("Existing .NET profile"));
                ui.label(offer.source.display().to_string());
                ui.label(text("Rust profile destination"));
                ui.label(offer.destination.display().to_string());
                ui.add_space(8.);
                ui.label(text("Quit the .NET app in all sessions and uninstall it, keeping its app data. Rust will open a writable copy of its settings and sync history and monitor its configured folders."));
            }
            if let Some(error) = &self.detail { ui.colored_label(ui.visuals().error_fg_color, error); }
            if self.pending.is_some() { ui.spinner(); ui.label(text("Importing profile…")); }
            ui.add_enabled_ui(self.pending.is_none(), |ui| ui.horizontal_wrapped(|ui| {
                if let Some(offer) = &self.offer
                    && ui.button(text(if resume { "Finish import" } else { "Import profile" })).clicked() {
                    let (send, receive) = mpsc::channel();
                    let offer = offer.clone();
                    let worker = self.worker.clone();
                    let wake = ui.ctx().clone();
                    self.pending = Some(receive);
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
                if !resume && ui.button(text("Continue without importing")).clicked() {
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
        pending: None,
        decision: decision.clone(),
        desktop: desktop.clone(),
        german: crate::language::system_german(),
        quitting: false,
    };
    eframe::run_native(
        "Immich Folder Watch",
        dialog_options([660., 350.]),
        Box::new(move |cc| {
            crate::install_fonts(&cc.egui_ctx);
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
