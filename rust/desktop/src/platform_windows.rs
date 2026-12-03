//! Windows notification-area integration and per-profile desktop election.
#![allow(unsafe_code)]
pub(crate) mod appearance;
mod instance;
mod tray;

pub(crate) fn install_appearance(cc: &eframe::CreationContext<'_>) {
    if let Err(error) = appearance::attach(cc) {
        eprintln!("Windows contrast observation unavailable: {error}");
    }
    cc.egui_ctx
        .add_plugin(crate::appearance::Contrast::default());
}

pub(crate) fn system_german() -> bool {
    instance::german()
}

use crate::platform::Control;
use std::{
    io,
    os::windows::io::OwnedHandle,
    path::Path,
    sync::{
        Arc, Mutex,
        atomic::{AtomicBool, AtomicUsize, Ordering},
        mpsc,
    },
    thread::{self, JoinHandle},
    time::Duration,
};

pub(crate) struct Primary {
    stop: Arc<OwnedHandle>,
    thread: Option<JoinHandle<()>>,
    window: Arc<AtomicUsize>,
    available: Arc<AtomicBool>,
    german: Arc<AtomicBool>,
    tooltip: Arc<Mutex<String>>,
}
impl Primary {
    pub(crate) fn set_tooltip(&self, text: String) {
        let mut tooltip = self.tooltip.lock().expect("tray tooltip");
        if *tooltip != text {
            *tooltip = text;
            drop(tooltip);
            tray::wake(self.window.load(Ordering::Acquire));
        }
    }
    pub(crate) fn notify(&self, notice: crate::notifications::Notice, german: bool) {
        if self.tray_available() {
            tray::notify(
                self.window.load(Ordering::Acquire),
                notice.text(german),
                notice != crate::notifications::Notice::Completed,
            );
        }
    }
    pub(crate) fn attach(&mut self, _cc: &eframe::CreationContext<'_>) {}
    pub(crate) fn tray_available(&self) -> bool {
        self.available.load(Ordering::Acquire)
    }
    pub(crate) fn set_german(&self, yes: bool) {
        self.german.store(yes, Ordering::Release);
    }
}
impl Drop for Primary {
    fn drop(&mut self) {
        let _ = instance::signal(&self.stop);
        if let Some(thread) = self.thread.take() {
            while !thread.is_finished() {
                tray::dismiss_menu(self.window.load(Ordering::Acquire));
                thread::sleep(Duration::from_millis(20));
            }
            let _ = thread.join();
        }
    }
}

pub(crate) fn elect(
    profile: &Path,
    background: bool,
    control: Control,
) -> Result<Option<Primary>, String> {
    election(profile, background, control).map_err(|e| e.to_string())
}
fn election(profile: &Path, background: bool, control: Control) -> io::Result<Option<Primary>> {
    let (open, primary, title) = instance::elect(profile)?;
    if !primary {
        if !background {
            tray::grant_foreground(&title);
            instance::signal(&open)?;
        }
        return Ok(None);
    }
    let stop = Arc::new(instance::shutdown_event()?);
    let available = Arc::new(AtomicBool::new(false));
    let window = Arc::new(AtomicUsize::new(0));
    let german = Arc::new(AtomicBool::new(instance::german()));
    let tooltip = Arc::new(Mutex::new(
        crate::model::TrayStatus::new(german.load(Ordering::Relaxed), None, false, None, 0).text(),
    ));
    let (ready, started) = mpsc::sync_channel(1);
    let owner = tray::Owner {
        stop: stop.clone(),
        open,
        available: available.clone(),
        window: window.clone(),
        german: german.clone(),
        tooltip: tooltip.clone(),
        control,
    };
    let thread = thread::Builder::new()
        .name("windows-notification-area".into())
        .spawn(move || {
            if let Err(error) = owner.run(&title, ready.clone()) {
                eprintln!("Windows notification area unavailable: {error}");
                owner.serve_without_tray(ready);
            }
        })?;
    let primary = Primary {
        thread: Some(thread),
        stop,
        available,
        window,
        german,
        tooltip,
    };
    started
        .recv()
        .map_err(|_| io::Error::other("Windows desktop message receiver could not start"))?;
    Ok(Some(primary))
}
