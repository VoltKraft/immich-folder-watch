//! User-scoped desktop commands wake the retained editor independently of the media worker.
use eframe::egui;
use std::path::PathBuf;
use std::sync::{
    Arc, OnceLock,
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
    wake: Arc<OnceLock<egui::Context>>,
}
impl Control {
    pub(crate) fn send(&self, command: Command) -> Result<(), TrySendError<Command>> {
        let result = self.send.try_send(command);
        if let Some(ctx) = self.wake.get() {
            ctx.request_repaint();
        }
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
    control: Control,
}
impl Desktop {
    pub(crate) fn elect(
        profile: &std::path::Path,
        background: bool,
    ) -> Result<Option<Self>, String> {
        let (send, commands) = mpsc::sync_channel(32);
        let control = Control {
            send,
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
        let _ = self.control.wake.set(cc.egui_ctx.clone());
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
