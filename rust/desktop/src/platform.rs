//! User-scoped desktop commands wake the retained editor independently of the media worker.
use crate::notifications::{Delivery, Notice, Post};
use eframe::egui;
use std::sync::{
    Arc, Mutex,
    atomic::{AtomicBool, Ordering},
    mpsc::{self, Receiver, SyncSender, TrySendError},
};

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub(crate) enum Command {
    Open,
    #[cfg(windows)]
    OpenMenu,
    #[cfg(target_os = "linux")]
    OpenOverview,
    #[cfg(target_os = "linux")]
    OpenConnection,
    #[cfg(windows)]
    OpenBalloon,
    Close,
    RestartWorker,
    Quit,
    TrayStatusChanged,
}
impl Command {
    pub(crate) fn opens_editor(self) -> bool {
        match self {
            Self::Open => true,
            #[cfg(windows)]
            Self::OpenMenu => true,
            _ => false,
        }
    }
}
#[derive(Clone)]
pub(crate) struct Control {
    send: SyncSender<Command>,
    main_thread: std::thread::Thread,
    wake: Arc<Mutex<Option<Wake>>>,
    delivery: Arc<Mutex<Delivery>>,
    hidden: Arc<AtomicBool>,
}
#[derive(Clone)]
struct Wake {
    context: egui::Context,
    window: std::sync::Weak<winit::window::Window>,
}

impl Control {
    pub(crate) fn channel() -> (Self, Receiver<Command>) {
        let (send, commands) = mpsc::sync_channel(32);
        (
            Self {
                send,
                main_thread: std::thread::current(),
                wake: Arc::default(),
                delivery: Arc::default(),
                hidden: Arc::default(),
            },
            commands,
        )
    }
    pub(crate) fn notify(&self) {
        self.wake_editor(false);
    }

    pub(crate) fn set_hidden(&self, hidden: bool) {
        self.hidden.store(hidden, Ordering::Release);
    }

    pub(crate) fn hidden(&self) -> bool {
        self.hidden.load(Ordering::Acquire)
    }

    #[cfg(windows)]
    pub(crate) fn editor_window(&self) -> Option<Arc<winit::window::Window>> {
        self.wake
            .lock()
            .expect("desktop repaint state")
            .as_ref()?
            .window
            .upgrade()
    }

    fn wake_editor(&self, activation: bool) {
        self.main_thread.unpark();
        let current = self.wake.lock().expect("desktop repaint state").clone();
        if let Some(wake) = current {
            // eframe defers ordinary repaints of hidden windows by 100 ms.
            // Ask the native loop to process a user activation promptly.
            // Only the lifecycle can authorize showing the window. Keep
            // the normal wake for platforms without hidden redraw events.
            if activation && let Some(window) = wake.window.upgrade() {
                window.request_redraw();
            }
            wake.context.request_repaint();
        }
    }
    pub(crate) fn request_notification(&self, notice: Notice, german: bool) -> Post {
        self.delivery
            .lock()
            .expect("notification delivery")
            .request(notice, german)
    }
    pub(crate) fn finish_notification(&self, post: Post, accepted: bool) {
        let changed = self
            .delivery
            .lock()
            .expect("notification delivery")
            .finish(post, accepted);
        if changed {
            self.notify();
        }
    }
    pub(crate) fn notification_failed(&self) -> bool {
        self.delivery.lock().expect("notification delivery").failed
    }
    pub(crate) fn send(&self, command: Command) -> Result<(), TrySendError<Command>> {
        let result = self.send.try_send(command);
        self.wake_editor(result.is_ok() && command.opens_editor());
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
        let (control, commands) = Control::channel();
        Ok(
            native::elect(profile, background, control.clone())?.map(|primary| Self {
                primary,
                commands,
                control,
            }),
        )
    }
    pub(crate) fn attach(&mut self, cc: &eframe::CreationContext<'_>) {
        *self.control.wake.lock().expect("desktop repaint state") = Some(Wake {
            context: cc.egui_ctx.clone(),
            window: cc.winit_window().map(Arc::downgrade).unwrap_or_default(),
        });
        self.primary.attach(cc);
    }
}
