//! Product menu labels and their desktop actions.
use super::{Actions, Command};
use desktop_tray::linux::menu::Menu;
use std::sync::{Arc, Mutex};

pub(super) fn new(actions: Actions, language: Arc<Mutex<(u32, bool)>>) -> Menu {
    Menu::new(
        move || {
            let (revision, german) = *language.lock().expect("tray menu labels");
            let labels: &[&str] = if german {
                &["GUI öffnen", "Neustart", "Beenden"]
            } else {
                &["Open GUI", "Restart", "Quit"]
            };
            (revision, labels)
        },
        move |id| {
            actions.send(match id {
                1 => Command::Open,
                2 => Command::RestartWorker,
                3 => Command::Quit,
                _ => return Ok(()),
            })
        },
    )
}
