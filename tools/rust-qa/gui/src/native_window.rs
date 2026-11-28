//! Own eframe callbacks and renderer teardown on the UI thread across native window lifetimes.
use super::{Control, HostCommand, Model, Shutdown, WindowIntent};
use std::cell::RefCell;
use std::error::Error;
use std::panic::{AssertUnwindSafe, catch_unwind, resume_unwind};
use std::sync::Arc;
use std::time::{Duration, Instant};
use winit::application::ApplicationHandler;
use winit::event::{DeviceEvent, DeviceId, Ime, StartCause, WindowEvent};
use winit::event_loop::{ActiveEventLoop, ControlFlow, EventLoop};
use winit::platform::run_on_demand::EventLoopExtRunOnDemand;
use winit::window::{Window, WindowId};

struct Handler<'a> {
    eframe: Option<eframe::EframeWinitApplication<'a>>,
    releasing: Option<PendingRoot>,
    model: &'a RefCell<Model>,
    control: &'a Control,
    initial_pass: u64,
    mapping_events: Vec<WindowEvent>,
    repaint_after_map: bool,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
enum ReleaseProgress {
    Waiting,
    Destroyed,
    Flushed,
    TimedOut,
}

struct PendingRoot {
    id: WindowId,
    deadline: Instant,
    progress: ReleaseProgress,
}

impl PendingRoot {
    fn observe(&mut self, id: WindowId, event: &WindowEvent) -> bool {
        if self.progress == ReleaseProgress::Waiting
            && self.id == id
            && matches!(event, WindowEvent::Destroyed)
        {
            self.progress = ReleaseProgress::Destroyed;
            return true;
        }
        false
    }

    fn finished_waiting(&mut self, now: Instant) -> bool {
        self.progress = match self.progress {
            ReleaseProgress::Destroyed => ReleaseProgress::Flushed,
            ReleaseProgress::Waiting if now >= self.deadline => ReleaseProgress::TimedOut,
            progress => progress,
        };
        matches!(
            self.progress,
            ReleaseProgress::Flushed | ReleaseProgress::TimedOut
        )
    }
}

impl<'a> Handler<'a> {
    #[cfg(windows)]
    fn focus_if_requested(&self, event_loop: &ActiveEventLoop) {
        if event_loop.exiting() || self.model.borrow().graphics.lost() {
            return;
        }
        // eframe shows a newly created root after its first render. Take the request
        // only once that HWND is visible, and release the model before calling User32.
        let window = {
            let mut model = self.model.borrow_mut();
            let Model {
                foreground,
                root_window,
                ..
            } = &mut *model;
            foreground.take_visible(|| {
                root_window
                    .upgrade()
                    .filter(|w| w.is_visible() == Some(true))
            })
        };
        if let Some(window) = window {
            native_gui_assessment::focus_owned_window(&window);
        }
    }

    fn root_id(&self) -> Option<WindowId> {
        self.control
            .window
            .lock()
            .expect("window wake mutex poisoned")
            .as_ref()
            .and_then(|wake| wake.root_id)
    }

    fn shutdown_renderer(&mut self, event_loop: &ActiveEventLoop) {
        if let Some(renderer) = self.eframe.as_mut() {
            self.model.borrow().graphics.drain_lost_device();
            renderer.exiting(event_loop);
        }
    }

    fn leave_lost_renderer(&mut self, event_loop: &ActiveEventLoop) {
        if self.releasing.is_some() {
            return;
        }
        #[cfg(target_os = "linux")]
        let deferred = winit::platform::wayland::ActiveEventLoopExtWayland::is_wayland(event_loop);
        #[cfg(windows)]
        let deferred = true;
        let hidden = {
            let model = self.model.borrow();
            model.lifecycle.shutdown() == Shutdown::Running
                && model.lifecycle.window_intent() == WindowIntent::HiddenByUser
        };
        if deferred
            && hidden
            && let Some(id) = self.root_id()
        {
            // Both backends deliver the last window drop through this owner thread.
            // Keep its dispatcher alive after dropping every eframe reference.
            let deadline = Instant::now() + Duration::from_secs(2);
            self.releasing = Some(PendingRoot {
                id,
                deadline,
                progress: ReleaseProgress::Waiting,
            });
            self.shutdown_renderer(event_loop);
            self.eframe = None;
            event_loop.set_control_flow(ControlFlow::WaitUntil(deadline));
        } else {
            event_loop.exit();
        }
    }

    fn dispatch(
        &mut self,
        event_loop: &ActiveEventLoop,
        run: impl FnOnce(&mut eframe::EframeWinitApplication<'a>),
    ) {
        if self.model.borrow().graphics.lost() {
            self.leave_lost_renderer(event_loop);
            return;
        }
        let Some(renderer) = self.eframe.as_mut() else {
            return;
        };
        if let Err(panic) = catch_unwind(AssertUnwindSafe(|| run(renderer))) {
            let message = panic
                .downcast_ref::<String>()
                .map(String::as_str)
                .or_else(|| panic.downcast_ref::<&str>().copied());
            // Pinned egui-wgpu 0.37 uses a panic for this failed staging allocation.
            // A matching message alone cannot turn an unconfirmed UI failure into device recovery.
            if self.model.borrow().graphics.lost()
                && message.is_some_and(|m| {
                    m.starts_with("Failed to create staging buffer for index data. Index count: ")
                })
            {
                println!("GRAPHICS_RENDER_INTERRUPTED");
                self.leave_lost_renderer(event_loop);
            } else {
                resume_unwind(panic);
            }
            #[cfg(windows)]
            return;
        }
        #[cfg(windows)]
        self.focus_if_requested(event_loop);
    }
    fn x11_root(&self) -> Option<Arc<Window>> {
        self.control
            .window
            .lock()
            .expect("window wake mutex poisoned")
            .as_ref()
            .and_then(|wake| wake.x11.as_ref())
            .cloned()
    }

    fn hide(window: &Window) {
        window.set_visible(false);
        println!("WINDOW_HIDDEN");
    }

    fn controls_allow_redraw(&self, event_loop: &ActiveEventLoop, window: &Window) -> bool {
        let mut model = self.model.borrow_mut();
        while let Ok(command) = model.commands.try_recv() {
            match model.command(command) {
                Some(HostCommand::ShowAndFocus) => {
                    window.set_visible(true);
                    #[cfg(not(windows))]
                    window.focus_window();
                }
                Some(HostCommand::Hide) => Self::hide(window),
                Some(HostCommand::StopBackground) => {
                    event_loop.exit();
                    return false;
                }
                _ => (),
            }
        }
        if model.graphics.lost() {
            event_loop.exit();
            return false;
        }
        model.lifecycle.window_intent() == WindowIntent::Visible
    }

    fn flush_mapping(&mut self, event_loop: &ActiveEventLoop, window: &Window) {
        for event in std::mem::take(&mut self.mapping_events) {
            self.dispatch(event_loop, |app| {
                app.window_event(event_loop, window.id(), event)
            });
        }
        if std::mem::take(&mut self.repaint_after_map) {
            window.request_redraw();
        }
    }
}

// Keep a delivered close addressed to this generation's root before leaving the lost renderer.
fn exit_for_device_loss(
    lost: bool,
    id: WindowId,
    event: &WindowEvent,
    root: impl FnOnce() -> Option<WindowId>,
    close: impl FnOnce(),
) -> bool {
    if lost && matches!(event, WindowEvent::CloseRequested) && root() == Some(id) {
        close();
    }
    lost
}

impl ApplicationHandler<eframe::UserEvent> for Handler<'_> {
    fn window_event(&mut self, event_loop: &ActiveEventLoop, id: WindowId, event: WindowEvent) {
        if let Some(root) = &mut self.releasing {
            if root.observe(id, &event) {
                // Wayland queues its destroy requests while delivering Destroyed.
                // Wake once so the backend flushes them before the next NewEvents.
                event_loop.set_control_flow(ControlFlow::WaitUntil(Instant::now()));
            }
            return;
        }
        let close_loss = matches!(event, WindowEvent::CloseRequested)
            && self.model.borrow().graphics.close_loss_armed()
            && self.root_id() == Some(id);
        if close_loss {
            self.model.borrow_mut().graphics.destroy_on_root_close(id);
        }
        let lost = self.model.borrow().graphics.lost();
        if exit_for_device_loss(
            lost,
            id,
            &event,
            || self.root_id(),
            || {
                let mut model = self.model.borrow_mut();
                model.command(super::Command::Close);
                if close_loss {
                    println!(
                        "GRAPHICS_CLOSE_APPLIED generation=1 root={} intent={:?}",
                        u64::from(id),
                        model.lifecycle.window_intent()
                    );
                }
            },
        ) {
            if matches!(event, WindowEvent::Destroyed) && self.root_id() == Some(id) {
                event_loop.exit();
            } else {
                self.leave_lost_renderer(event_loop);
            }
            return;
        }
        if let Some(window) = self.x11_root().filter(|window| window.id() == id) {
            match event {
                WindowEvent::CloseRequested => {
                    if self.model.borrow_mut().command(super::Command::Close)
                        == Some(HostCommand::Hide)
                    {
                        Self::hide(&window);
                        return;
                    }
                }
                WindowEvent::RedrawRequested
                    if !self.controls_allow_redraw(event_loop, &window) =>
                {
                    return;
                }
                _ => (),
            }
            // Winit marks a mapped X11 window visible after returning from its Occluded callback.
            // Before that acknowledgement eframe paints and sleeps synchronously on each of these
            // notifications. Preserve their order, then dispatch once X11 can schedule normal frames.
            if self.model.borrow().passes > self.initial_pass && window.is_visible() == Some(false)
            {
                match event {
                    WindowEvent::RedrawRequested => {
                        self.repaint_after_map = true;
                        return;
                    }
                    WindowEvent::Focused(_)
                    | WindowEvent::Occluded(_)
                    | WindowEvent::Resized(_)
                    | WindowEvent::Ime(Ime::Enabled | Ime::Disabled)
                        if self.mapping_events.len() < 8 =>
                    {
                        self.mapping_events.push(event);
                        return;
                    }
                    _ => (),
                }
            }
            self.flush_mapping(event_loop, &window);
        }
        self.dispatch(event_loop, |app| app.window_event(event_loop, id, event));
    }

    fn resumed(&mut self, event_loop: &ActiveEventLoop) {
        self.dispatch(event_loop, |app| app.resumed(event_loop));
    }
    fn new_events(&mut self, event_loop: &ActiveEventLoop, cause: StartCause) {
        if let Some(root) = &mut self.releasing {
            if root.finished_waiting(Instant::now()) {
                event_loop.exit();
            }
            return;
        }
        self.dispatch(event_loop, |app| app.new_events(event_loop, cause));
    }
    fn user_event(&mut self, event_loop: &ActiveEventLoop, event: eframe::UserEvent) {
        self.dispatch(event_loop, |app| app.user_event(event_loop, event));
    }
    fn device_event(&mut self, event_loop: &ActiveEventLoop, id: DeviceId, event: DeviceEvent) {
        self.dispatch(event_loop, |app| app.device_event(event_loop, id, event));
    }
    fn about_to_wait(&mut self, event_loop: &ActiveEventLoop) {
        if self.model.borrow().graphics.lost() {
            self.leave_lost_renderer(event_loop);
            return;
        }
        if let Some(window) = self.x11_root().filter(|w| w.is_visible() == Some(true)) {
            self.flush_mapping(event_loop, &window);
        }
        self.dispatch(event_loop, |app| app.about_to_wait(event_loop));
    }
    fn suspended(&mut self, event_loop: &ActiveEventLoop) {
        self.dispatch(event_loop, |app| app.suspended(event_loop));
    }
    fn exiting(&mut self, event_loop: &ActiveEventLoop) {
        self.shutdown_renderer(event_loop);
    }
    fn memory_warning(&mut self, event_loop: &ActiveEventLoop) {
        self.dispatch(event_loop, |app| app.memory_warning(event_loop));
    }
}

pub(super) fn run<'a>(
    event_loop: &mut Option<EventLoop<eframe::UserEvent>>,
    options: eframe::NativeOptions,
    create: eframe::AppCreator<'a>,
    model: &'a RefCell<Model>,
    control: &'a Control,
) -> Result<(), Box<dyn Error>> {
    let event_loop = match event_loop {
        Some(existing) => existing,
        empty => empty.insert(EventLoop::with_user_event().build()?),
    };
    event_loop.set_control_flow(ControlFlow::Wait);
    let passes_before = model.borrow().passes;
    let app = eframe::create_native("Desktop input probe", options, create, event_loop);
    let mut handler = Handler {
        eframe: Some(app),
        releasing: None,
        model,
        control,
        initial_pass: passes_before,
        mapping_events: Vec::new(),
        repaint_after_map: false,
    };
    event_loop.run_app_on_demand(&mut handler)?;
    if let Some(root) = handler.releasing
        && root.progress != ReleaseProgress::Flushed
    {
        return Err(format!(
            "Native window {} did not finish its destruction dispatch before the release deadline",
            u64::from(root.id)
        )
        .into());
    }
    let model = model.borrow();
    if model.passes == passes_before
        && model.lifecycle.shutdown() == Shutdown::Running
        && model.lifecycle.window_intent() == WindowIntent::Visible
    {
        return Err("Native renderer exited before its first UI pass".into());
    }
    Ok(())
}

#[cfg(test)]
mod tests {
    use super::*;
    use desktop_lifecycle::DesktopLifecycle;

    #[test]
    fn owner_dispatch_waits_for_the_released_root_or_the_deadline() {
        let id = WindowId::from(1);
        let now = Instant::now();
        let deadline = now + Duration::from_secs(2);
        let mut root = PendingRoot {
            id,
            deadline,
            progress: ReleaseProgress::Waiting,
        };
        assert!(!root.observe(WindowId::from(2), &WindowEvent::Destroyed));
        assert!(!root.observe(id, &WindowEvent::CloseRequested));
        assert!(!root.finished_waiting(now));
        let mut late = PendingRoot { ..root };
        assert!(late.finished_waiting(deadline));
        assert!(!late.observe(id, &WindowEvent::Destroyed));
        assert_eq!(late.progress, ReleaseProgress::TimedOut);

        assert!(root.observe(id, &WindowEvent::Destroyed));
        assert_eq!(root.progress, ReleaseProgress::Destroyed);
        assert!(root.finished_waiting(now));
        assert_eq!(root.progress, ReleaseProgress::Flushed);
    }

    #[test]
    fn device_loss_preserves_only_a_close_requested_for_the_current_root() {
        use WindowEvent::{CloseRequested, RedrawRequested};
        use WindowIntent::{HiddenByUser, Visible};

        let root = WindowId::from(1);
        let other = WindowId::from(2);
        for (lost, retained, id, event, expected) in [
            (true, Some(root), root, CloseRequested, HiddenByUser),
            (true, Some(root), other, CloseRequested, Visible),
            (true, None, root, CloseRequested, Visible),
            (true, Some(root), root, RedrawRequested, Visible),
            (false, Some(root), root, CloseRequested, Visible),
        ] {
            let mut state = DesktopLifecycle::new(false);
            let exit = exit_for_device_loss(
                lost,
                id,
                &event,
                || retained,
                || {
                    assert_eq!(state.close_window(), Some(HostCommand::Hide));
                },
            );
            assert_eq!(exit, lost);
            assert_eq!(
                state.window_intent(),
                expected,
                "{lost} {retained:?} {id:?} {event:?}"
            );
            assert_eq!(state.shutdown(), Shutdown::Running);
        }
    }
}
