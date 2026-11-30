//! User-scoped desktop commands wake the retained editor independently of the media worker.
use eframe::egui;
use std::path::PathBuf;
use std::sync::{
    Arc, Mutex,
    mpsc::{self, Receiver, SyncSender, TrySendError},
};

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub(crate) enum Command {
    Open,
    Close,
    RestartWorker,
    Quit,
    TrayStatusChanged,
}
#[derive(Clone)]
pub(crate) struct Control {
    send: SyncSender<Command>,
    main_thread: std::thread::Thread,
    wake: Arc<Mutex<Option<egui::Context>>>,
}
impl Control {
    pub(crate) fn notify(&self) {
        self.main_thread.unpark();
        if let Some(ctx) = self.wake.lock().expect("desktop repaint state").as_ref() {
            ctx.request_repaint();
        }
    }
    pub(crate) fn send(&self, command: Command) -> Result<(), TrySendError<Command>> {
        let result = self.send.try_send(command);
        self.notify();
        result
    }
}
#[cfg(target_os = "linux")]
use crate::platform_linux as native;
#[cfg(windows)]
use crate::platform_windows as native;

pub(crate) struct Desktop {
    pub(crate) primary: native::Primary,
    pub(crate) commands: Receiver<Command>,
    pub(crate) control: Control,
}
impl Desktop {
    pub(crate) fn elect(
        profile: &std::path::Path,
        background: bool,
    ) -> Result<Option<Self>, String> {
        let (send, commands) = mpsc::sync_channel(32);
        let control = Control {
            send,
            main_thread: std::thread::current(),
            wake: Arc::default(),
        };
        Ok(
            native::elect(profile, background, control.clone())?.map(|primary| Self {
                primary,
                commands,
                control,
            }),
        )
    }
    pub(crate) fn attach(&mut self, cc: &eframe::CreationContext<'_>) {
        *self.control.wake.lock().expect("desktop repaint state") = Some(cc.egui_ctx.clone());
        self.primary.attach(cc);
    }
}

pub(crate) fn profile_path() -> Option<PathBuf> {
    #[cfg(windows)]
    let base = std::env::var_os("LOCALAPPDATA").map(PathBuf::from);
    #[cfg(target_os = "linux")]
    let base = std::env::var_os("XDG_DATA_HOME")
        .map(PathBuf::from)
        .filter(|path| path.is_absolute())
        .or_else(|| std::env::var_os("HOME").map(|home| PathBuf::from(home).join(".local/share")));
    base.filter(|path| path.is_absolute())
        .map(|path| path.join("immich-folder-watch-prototype"))
}
