//! User-scoped desktop commands wake the retained editor independently of the media worker.
use crate::notifications::{Delivery, Notice, Post};
use std::sync::{
    Arc, Mutex,
    atomic::{AtomicBool, Ordering},
    mpsc::{self, Receiver, SyncSender, TrySendError},
};

/// Windows system colors in the native COLORREF layout.
#[cfg(any(windows, test))]
#[derive(Clone, Copy, PartialEq, Eq)]
pub(crate) struct SystemColors {
    pub(crate) window: u32,
    pub(crate) text: u32,
    pub(crate) highlight: u32,
    pub(crate) highlight_text: u32,
    pub(crate) button: u32,
    pub(crate) button_text: u32,
    pub(crate) disabled_text: u32,
    pub(crate) link: u32,
}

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
    wake: Arc<Mutex<Option<Arc<dyn EditorWake>>>>,
    delivery: Arc<Mutex<Delivery>>,
    hidden: Arc<AtomicBool>,
}
pub(crate) trait EditorWake: Send + Sync {
    fn repaint(&self, activation: bool);
    #[cfg(windows)]
    fn restore_from_menu(&self, receiver: usize);
}

impl Control {
    pub(crate) const CAPACITY: usize = 32;

    pub(crate) fn channel() -> (Self, Receiver<Command>) {
        let (send, commands) = mpsc::sync_channel(Self::CAPACITY);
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

    pub(crate) fn attach(&self, editor: Arc<dyn EditorWake>) {
        *self.wake.lock().expect("desktop repaint state") = Some(editor);
    }

    pub(crate) fn editor(&self) -> Option<Arc<dyn EditorWake>> {
        self.wake.lock().expect("desktop repaint state").clone()
    }

    fn wake_editor(&self, activation: bool) {
        self.main_thread.unpark();
        if let Some(editor) = self.editor() {
            editor.repaint(activation);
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

    // The single notification listener awaits each accepted click before
    // taking another. Only the full-queue path needs a blocking sender.
    // Keep both the desktop thread and the D-Bus executor free to drain.
    #[cfg(target_os = "linux")]
    pub(crate) async fn notification_action(&self, command: Command) {
        if let Err(TrySendError::Full(command)) = self.send(command) {
            let sender = self.send.clone();
            if blocking::unblock(move || sender.send(command))
                .await
                .is_ok()
            {
                self.notify();
            }
        }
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
}

#[cfg(test)]
mod tests {
    use super::*;

    #[cfg(target_os = "linux")]
    #[test]
    fn a_notification_click_waits_behind_queued_commands_and_wakes_the_editor() {
        use futures_lite::future;

        for action in [Command::OpenConnection, Command::OpenOverview] {
            let (control, commands) = Control::channel();
            let surface = Arc::new(Surface::default());
            control.attach(surface.clone());
            for _ in 0..Control::CAPACITY {
                control.send(Command::Open).unwrap();
            }
            future::block_on(async {
                let mut click = std::pin::pin!(control.notification_action(action));
                assert!(future::poll_once(&mut click).await.is_none());
                assert_eq!(commands.try_recv(), Ok(Command::Open));
                click.await;
            });
            let mut expected = vec![Command::Open; Control::CAPACITY - 1];
            expected.push(action);
            assert_eq!(commands.try_iter().collect::<Vec<_>>(), expected);
            assert!(surface.0.lock().unwrap().ends_with(&[false, false]));
        }
    }

    #[cfg(target_os = "linux")]
    #[test]
    fn a_waiting_notification_is_released_when_the_editor_exits() {
        use futures_lite::future;

        let (control, commands) = Control::channel();
        for _ in 0..Control::CAPACITY {
            control.send(Command::Open).unwrap();
        }
        future::block_on(async {
            let mut click = std::pin::pin!(control.notification_action(Command::OpenOverview));
            assert!(future::poll_once(&mut click).await.is_none());
            drop(commands);
            click.await;
        });
    }

    #[derive(Default)]
    struct Surface(Mutex<Vec<bool>>);
    impl EditorWake for Surface {
        fn repaint(&self, activation: bool) {
            self.0.lock().unwrap().push(activation);
        }

        #[cfg(windows)]
        fn restore_from_menu(&self, _: usize) {
            panic!("An ordinary notification must not restore the window");
        }
    }

    #[test]
    fn pending_callbacks_wake_only_the_latest_surface() {
        let (control, commands) = Control::channel();
        let callback = control.clone();
        let first = Arc::new(Surface::default());
        control.attach(first.clone());
        callback.notify();
        let next = Arc::new(Surface::default());
        control.attach(next.clone());
        callback.notify();
        callback.send(Command::Open).unwrap();
        callback.send(Command::Quit).unwrap();
        assert_eq!(*first.0.lock().unwrap(), [false]);
        assert_eq!(*next.0.lock().unwrap(), [false, true, false]);
        assert_eq!(
            commands.try_iter().collect::<Vec<_>>(),
            [Command::Open, Command::Quit]
        );
    }
}
