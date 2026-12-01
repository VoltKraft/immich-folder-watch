//! A failed import selection has no profile of its own for tray or IPC election.
use eframe::egui;
use std::{cell::Cell, rc::Rc};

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
    let options = eframe::NativeOptions {
        viewport: egui::ViewportBuilder::default()
            .with_title("Immich Folder Watch")
            .with_app_id("immich-folder-watch-prototype")
            .with_inner_size([540., 210.]),
        persist_window: false,
        ..Default::default()
    };
    #[cfg(target_os = "linux")]
    let options = {
        let mut options = options;
        crate::window::configure_surface(&mut options, Default::default());
        options
    };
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
