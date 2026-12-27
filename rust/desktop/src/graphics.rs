//! Own the native event loop across dialogs and editor surface replacements.
use eframe::{AppCreator, Error, NativeOptions, UserEvent, egui};
use std::cell::{Cell, RefCell};
use std::sync::{
    Arc,
    atomic::{AtomicBool, Ordering},
};
use std::time::{Duration, Instant};
use winit::application::ApplicationHandler;
use winit::event::{DeviceEvent, DeviceId, StartCause, WindowEvent};
use winit::event_loop::{ActiveEventLoop, ControlFlow, EventLoop, EventLoopProxy};
use winit::platform::run_on_demand::EventLoopExtRunOnDemand;
use winit::window::WindowId;

#[derive(Default)]
pub(super) struct Windows(Option<EventLoop<UserEvent>>);

// An HWND hidden by the tray may receive neither WM_PAINT nor a prompt
// egui repaint. Wake the owning loop explicitly, but leave all commands
// (including a preceding Quit) in the editor's ordinary FIFO.
#[cfg(windows)]
#[derive(Clone)]
pub(crate) struct Activation {
    wake: EventLoopProxy<UserEvent>,
    pending: Arc<AtomicBool>,
}

#[cfg(windows)]
impl Activation {
    pub(crate) fn request(&self) {
        self.pending.store(true, Ordering::Release);
        let _ = self.wake.send_event(UserEvent::RequestRepaint {
            viewport_id: egui::ViewportId::ROOT,
            when: Instant::now(),
            cumulative_pass_nr: 0,
        });
    }
}

pub(super) enum Outcome {
    Closed,
    Lost {
        focus: Option<egui::Id>,
        closed: bool,
        recovered: bool,
    },
}

#[derive(Default)]
struct Progress {
    first_draw: Cell<Option<Instant>>,
    input: Cell<bool>,
    interactive: Cell<bool>,
}

impl Progress {
    fn drawn(&self, now: Instant) {
        if self.first_draw.get().is_none() {
            self.first_draw.set(Some(now));
        } else if self.input.get() {
            self.interactive.set(true);
        }
    }

    fn recovered(&self, now: Instant) -> bool {
        // A device lost again during initialization must not cause a recreation loop.
        self.interactive.get()
            || self
                .first_draw
                .get()
                .is_some_and(|t| now.duration_since(t) >= Duration::from_secs(5))
    }
}

#[derive(Default)]
struct Surface {
    root: Cell<Option<WindowId>>,
    #[cfg(windows)]
    software: Cell<bool>,
    #[cfg(any(windows, test))]
    preedit: Cell<bool>,
    window: RefCell<std::sync::Weak<winit::window::Window>>,
    closed: Cell<bool>,
    lost: Arc<AtomicBool>,
    device: RefCell<Option<wgpu::Device>>,
    context: RefCell<Option<egui::Context>>,
    progress: Progress,
}

impl Surface {
    // WM_IME_ENDCOMPOSITION may deliver only Disabled. egui-winit 0.37
    // ignores it, leaving the provisional text in the editable draft.
    #[cfg(any(windows, test))]
    fn cancel_preedit(&self, id: WindowId, event: &WindowEvent) -> bool {
        use winit::event::Ime;
        if self.root.get() != Some(id) {
            return false;
        }
        match event {
            WindowEvent::Ime(Ime::Preedit(text, _)) => self.preedit.set(!text.is_empty()),
            WindowEvent::Ime(Ime::Commit(_)) => self.preedit.set(false),
            WindowEvent::Ime(Ime::Disabled) => return self.preedit.replace(false),
            _ => {}
        }
        false
    }

    fn attach(&self, cc: &eframe::CreationContext<'_>, wake: EventLoopProxy<UserEvent>) {
        self.root.set(cc.winit_window().map(|w| w.id()));
        if let Some(window) = cc.winit_window() {
            self.window.replace(Arc::downgrade(window));
        }
        self.context.replace(Some(cc.egui_ctx.clone()));
        let Some(render) = &cc.wgpu_render_state else {
            return;
        };
        #[cfg(windows)]
        self.software
            .set(render.adapter.get_info().device_type == wgpu::DeviceType::Cpu);
        let lost = Arc::clone(&self.lost);
        // A minimized or hidden HWND may not receive a paint request. Wake the
        // event loop directly. Only the failed generation observes this flag.
        render.device.set_device_lost_callback(move |reason, _| {
            if reason == wgpu::DeviceLostReason::Unknown {
                lost.store(true, Ordering::Release);
                let _ = wake.send_event(UserEvent::RequestRepaint {
                    viewport_id: egui::ViewportId::ROOT,
                    when: Instant::now(),
                    cumulative_pass_nr: 0,
                });
            }
        });
        self.device.replace(Some(render.device.clone()));
    }

    fn lost(&self) -> bool {
        self.lost.load(Ordering::Acquire)
    }

    fn observe_close(&self, id: WindowId, event: &WindowEvent) {
        if self.root.get() == Some(id) && matches!(event, WindowEvent::CloseRequested) {
            self.closed.set(true);
        }
    }
}

// A newly created window is invisible until eframe has painted its
// first frame. Treating that as a tray hide would prevent first paint.
#[cfg(any(windows, test))]
#[derive(Default)]
struct TrayExposure {
    visible: Option<bool>,
    modifiers: winit::event::Modifiers,
}

#[cfg(any(windows, test))]
impl TrayExposure {
    fn observe(&mut self, visible: Option<bool>) -> Option<WindowEvent> {
        let visible = visible?;
        if self.visible.is_none() && !visible {
            return None;
        }
        let previous = self.visible.replace(visible)?;
        (previous != visible).then_some(WindowEvent::Occluded(!visible))
    }

    // A native hide can produce an extra empty modifier notification
    // immediately before focus loss. eframe sleeps after every synchronous
    // hidden repaint. Keep all transitions and always deliver focus loss.
    fn redundant_reset(&mut self, event: &WindowEvent, invisible: impl FnOnce() -> bool) -> bool {
        use winit::event::Modifiers;
        match event {
            WindowEvent::ModifiersChanged(current) => {
                let previous = std::mem::replace(&mut self.modifiers, *current);
                return *current == Modifiers::default()
                    && previous == *current
                    && self.hidden()
                    && invisible();
            }
            // egui-winit also clears its modifiers on focus loss.
            WindowEvent::Focused(false) => self.modifiers = Modifiers::default(),
            _ => {}
        }
        false
    }

    // A due redraw can run App::logic synchronously inside the notification.
    // A newer Open processed there takes precedence over this Close.
    fn prepare_hide(
        &mut self,
        control: &crate::platform::Control,
        notify: impl FnOnce(WindowEvent),
    ) -> bool {
        if let Some(hide) = self.observe(Some(false)) {
            notify(hide);
        }
        control.hidden()
    }

    // Check an early wake before eframe can start another hidden logic pass.
    // The wake is only a hint. The editor must accept the oldest command.
    fn take_open(&self, pending: &AtomicBool, activate: impl FnOnce() -> bool) -> bool {
        if !self.hidden() || !pending.swap(false, Ordering::AcqRel) {
            return false;
        }
        if activate() {
            return true;
        }
        // Keep the ordinary event path for menu, shutdown and deferred commands.
        pending.store(true, Ordering::Release);
        false
    }

    fn hidden(&self) -> bool {
        self.visible == Some(false)
    }
}

// A software adapter competes with the event loop for CPU time. Allow
// the first frame immediately. A restored window also gets a burst of
// focus and exposure repaints. Combine those for one 100 ms interval
// (eframe's Windows background update interval), then resume 30 Hz.
// Input can interrupt either interval. Never sleep on the event thread.
#[cfg(any(windows, test))]
#[derive(Default)]
struct SoftwarePaint {
    restored: bool,
    next: Option<Instant>,
    pending: bool,
}

#[cfg(any(windows, test))]
impl SoftwarePaint {
    fn exposure(event: &WindowEvent) -> Self {
        Self {
            restored: matches!(event, WindowEvent::Occluded(false)),
            ..Self::default()
        }
    }

    fn interrupt(&mut self, event: &WindowEvent) -> bool {
        if matches!(event, WindowEvent::CloseRequested) {
            *self = Self::default();
        } else if matches!(
            event,
            WindowEvent::KeyboardInput { .. }
                | WindowEvent::MouseInput { .. }
                | WindowEvent::Touch(_)
                | WindowEvent::Ime(_)
                | WindowEvent::MouseWheel { .. }
                | WindowEvent::ScaleFactorChanged { .. }
                | WindowEvent::Resized(_)
        ) {
            return std::mem::take(self).pending;
        }
        false
    }

    fn defer(&mut self, now: Instant) -> bool {
        self.pending = self.next.is_some_and(|next| now < next);
        if !self.pending {
            let interval = if std::mem::take(&mut self.restored) {
                Duration::from_millis(100)
            } else {
                Duration::from_secs(1) / 30
            };
            self.next = Some(now + interval);
        }
        self.pending
    }

    // A slow software frame can exhaust the entire interval while the UI
    // thread is drawing. Leave half a tick for messages before a follow-up.
    // This never requests a frame and interrupt() still admits input at once.
    fn completed(&mut self, now: Instant) {
        if let Some(next) = &mut self.next {
            *next = (*next).max(now + Duration::from_secs(1) / 60);
        }
    }

    fn schedule(&mut self, now: Instant, flow: ControlFlow) -> (ControlFlow, bool) {
        let Some(next) = self.next.filter(|_| self.pending) else {
            return (flow, false);
        };
        if now >= next {
            self.pending = false;
            return (flow, true);
        }
        let flow = match flow {
            ControlFlow::Poll => ControlFlow::Poll,
            ControlFlow::WaitUntil(earlier) if earlier < next => flow,
            _ => ControlFlow::WaitUntil(next),
        };
        (flow, false)
    }
}

#[cfg(windows)]
#[derive(Clone, Copy)]
pub(super) struct TrayEditor<'a> {
    pub wake: &'a Activation,
    pub activate: &'a dyn Fn() -> bool,
    pub control: &'a crate::platform::Control,
}

struct Handler<'a> {
    renderer: eframe::EframeWinitApplication<'a>,
    surface: &'a Surface,
    hide_on_close: &'a dyn Fn(&egui::Context) -> bool,
    #[cfg(windows)]
    activation: Option<TrayEditor<'a>>,
    #[cfg(windows)]
    exposure: TrayExposure,
    #[cfg(windows)]
    paint: SoftwarePaint,
    #[cfg(target_os = "linux")]
    pending_exposure: Option<WindowId>,
}

impl Handler<'_> {
    #[cfg(windows)]
    fn restore_pending(&mut self, events: &ActiveEventLoop) -> bool {
        let Some(editor) = self.activation else {
            return false;
        };
        if !self.exposure.hidden()
            || !editor.wake.pending.load(Ordering::Acquire)
            || self.surface.lost()
        {
            return false;
        }
        let window = self.surface.window.borrow().upgrade();
        if let Some(window) = window
            && window.is_visible() == Some(false)
            && window.is_minimized() == Some(false)
            && self
                .exposure
                .take_open(&editor.wake.pending, editor.activate)
        {
            crate::platform_windows::show_retained(&window);
            // Occluded(false) schedules the first visible frame.
            self.update_exposure(events);
            return true;
        }
        false
    }

    #[cfg(windows)]
    fn update_exposure(&mut self, events: &ActiveEventLoop) {
        // Win32 does not report occlusion when hiding a window. Keep
        // running logic and viewport commands without presenting the
        // hidden swapchain. Observe deferred hides and menu restores too.
        if self.activation.is_some()
            && !self.surface.lost()
            && let Some(window) = self.surface.window.borrow().upgrade()
            && let Some(event) = self.exposure.observe(window.is_visible())
        {
            self.paint = SoftwarePaint::exposure(&event);
            self.renderer.window_event(events, window.id(), event);
        }
    }

    #[cfg(windows)]
    fn schedule_paint(&mut self, events: &ActiveEventLoop) {
        let (flow, due) = self.paint.schedule(Instant::now(), events.control_flow());
        events.set_control_flow(flow);
        if due && let Some(window) = self.surface.window.borrow().upgrade() {
            window.request_redraw();
        }
    }

    #[cfg(target_os = "linux")]
    fn flush_exposure(&mut self, events: &ActiveEventLoop) {
        if let Some(id) = self.pending_exposure.take()
            && !self.surface.lost()
        {
            self.renderer
                .window_event(events, id, WindowEvent::Occluded(false));
        }
    }

    fn dispatch(
        &mut self,
        events: &ActiveEventLoop,
        f: impl FnOnce(&mut eframe::EframeWinitApplication<'_>),
    ) {
        // This includes about_to_wait when there is no further input.
        #[cfg(target_os = "linux")]
        self.flush_exposure(events);
        if !self.surface.lost() {
            f(&mut self.renderer);
        }
        #[cfg(windows)]
        self.update_exposure(events);
        // Never ask egui to paint a close command on a device which can no longer draw.
        if self.surface.lost() {
            events.exit();
        }
    }
}

impl ApplicationHandler<UserEvent> for Handler<'_> {
    fn resumed(&mut self, events: &ActiveEventLoop) {
        self.dispatch(events, |r| r.resumed(events));
    }
    fn new_events(&mut self, events: &ActiveEventLoop, cause: StartCause) {
        #[cfg(windows)]
        self.restore_pending(events);
        self.dispatch(events, |r| r.new_events(events, cause));
    }
    fn user_event(&mut self, events: &ActiveEventLoop, event: UserEvent) {
        #[cfg(windows)]
        if matches!(event, UserEvent::AccessKitActionRequest(_))
            && std::mem::take(&mut self.paint).pending
            && let Some(window) = self.surface.window.borrow().upgrade()
        {
            window.request_redraw();
        }
        #[cfg(windows)]
        if let Some(editor) = self.activation
            && !self.restore_pending(events)
            && editor.wake.pending.swap(false, Ordering::AcqRel)
            && let Some(id) = self.surface.root.get()
        {
            if self.exposure.hidden() {
                self.dispatch(events, |r| {
                    r.window_event(events, id, WindowEvent::RedrawRequested)
                });
            } else if let Some(window) = self.surface.window.borrow().upgrade() {
                // The activation event has no current egui pass number.
                // Visible and minimized windows still need a native redraw.
                self.paint = SoftwarePaint::default();
                window.request_redraw();
                if let Some(ctx) = self.surface.context.borrow().as_ref() {
                    ctx.request_repaint();
                }
            }
        }
        self.dispatch(events, |r| r.user_event(events, event));
    }
    fn window_event(&mut self, events: &ActiveEventLoop, id: WindowId, event: WindowEvent) {
        #[cfg(target_os = "linux")]
        {
            use winit::platform::x11::ActiveEventLoopExtX11;

            // Deliver the previous exposure before even a directly handled Close.
            self.flush_exposure(events);
            // winit 0.30 marks an X11 remap visible *after* this callback.
            // A repaint inside it makes eframe draw and sleep synchronously for
            // an invisible window, delaying Close. Replay on the next callback.
            if matches!(event, WindowEvent::Occluded(false))
                && self.surface.root.get() == Some(id)
                && events.is_x11()
                && !self.surface.lost()
                && self
                    .surface
                    .window
                    .borrow()
                    .upgrade()
                    .is_some_and(|window| window.is_visible() == Some(false))
            {
                self.pending_exposure = Some(id);
                return;
            }
        }
        #[cfg(windows)]
        if self.activation.is_some()
            && self.surface.software.get()
            && self.surface.root.get() == Some(id)
            && !self.surface.lost()
            && self.exposure.redundant_reset(&event, || {
                self.surface
                    .window
                    .borrow()
                    .upgrade()
                    .is_some_and(|window| window.is_visible() == Some(false))
            })
        {
            return;
        }
        let painted =
            matches!(event, WindowEvent::RedrawRequested) && self.surface.root.get() == Some(id);
        #[cfg(windows)]
        if self.activation.is_some()
            && self.surface.software.get()
            && !self.surface.lost()
            && self.surface.root.get() == Some(id)
            && self.exposure.visible == Some(true)
        {
            if painted && self.paint.defer(Instant::now()) {
                self.schedule_paint(events);
                return;
            }
            if self.paint.interrupt(&event)
                && let Some(window) = self.surface.window.borrow().upgrade()
            {
                window.request_redraw();
            }
        }
        if self.surface.root.get() == Some(id)
            && matches!(
                event,
                WindowEvent::KeyboardInput { .. }
                    | WindowEvent::MouseInput { .. }
                    | WindowEvent::Touch(_)
            )
        {
            self.surface.progress.input.set(true);
        }
        self.surface.observe_close(id, &event);
        // A tray hide can complete without waiting for another swapchain image.
        // Dialogs, shutdown and surfaces needing recreation still go through eframe.
        if matches!(event, WindowEvent::CloseRequested)
            && self.surface.root.get() == Some(id)
            && !self.surface.lost()
            && let Some(window) = self.surface.window.borrow().upgrade()
            && let Some(ctx) = self.surface.context.borrow().as_ref()
            && (self.hide_on_close)(ctx)
        {
            // Tell eframe about the approved tray hide while it can still
            // queue a redraw instead of running a sleeping hidden pass.
            // Recheck the HWND below so a failed hide restores painting.
            #[cfg(windows)]
            if let Some(editor) = self.activation
                && self.surface.software.get()
                && window.is_visible() == Some(true)
                && window.is_minimized() == Some(false)
                && !self.exposure.prepare_hide(editor.control, |hide| {
                    self.paint = SoftwarePaint::default();
                    self.renderer.window_event(events, id, hide);
                })
            {
                self.surface.closed.set(false);
                self.update_exposure(events);
                return;
            }
            window.set_visible(false);
            self.surface.closed.set(false);
            #[cfg(windows)]
            self.update_exposure(events);
            return;
        }
        #[cfg(windows)]
        if self.surface.cancel_preedit(id, &event) {
            let clear = winit::event::Ime::Preedit(String::new(), None);
            self.dispatch(events, |r| {
                r.window_event(events, id, WindowEvent::Ime(clear))
            });
        }
        self.dispatch(events, |r| r.window_event(events, id, event));
        if painted && !self.surface.lost() {
            let now = Instant::now();
            #[cfg(windows)]
            self.paint.completed(now);
            self.surface.progress.drawn(now);
            self.surface.closed.set(false);
        }
    }
    fn device_event(&mut self, events: &ActiveEventLoop, id: DeviceId, event: DeviceEvent) {
        self.dispatch(events, |r| r.device_event(events, id, event));
    }
    fn about_to_wait(&mut self, events: &ActiveEventLoop) {
        #[cfg(windows)]
        self.restore_pending(events);
        self.dispatch(events, |r| r.about_to_wait(events));
        #[cfg(windows)]
        self.schedule_paint(events);
    }
    fn suspended(&mut self, events: &ActiveEventLoop) {
        self.dispatch(events, |r| r.suspended(events));
    }
    fn memory_warning(&mut self, events: &ActiveEventLoop) {
        self.dispatch(events, |r| r.memory_warning(events));
    }
    fn exiting(&mut self, events: &ActiveEventLoop) {
        if self.surface.lost()
            && let Some(device) = self.surface.device.borrow().as_ref()
        {
            // Let the failed submission return its acquired texture before swapchain teardown.
            let _ = device.poll(wgpu::PollType::Wait {
                submission_index: None,
                timeout: Some(Duration::from_millis(500)),
            });
        }
        self.renderer.exiting(events);
    }
}

impl Windows {
    fn event_loop(&mut self) -> Result<&mut EventLoop<UserEvent>, Error> {
        Ok(match &mut self.0 {
            Some(events) => events,
            empty => empty.insert(EventLoop::with_user_event().build()?),
        })
    }

    #[cfg(windows)]
    pub(super) fn activation(&mut self) -> Result<Activation, Error> {
        Ok(Activation {
            wake: self.event_loop()?.create_proxy(),
            pending: Arc::default(),
        })
    }

    pub(super) fn dialog(
        &mut self,
        options: NativeOptions,
        create: AppCreator<'_>,
    ) -> Result<(), Error> {
        match self.run(options, create)? {
            Outcome::Closed => Ok(()),
            Outcome::Lost { .. } => Err(Error::AppCreation(
                "Graphics device lost while opening profile".into(),
            )),
        }
    }

    pub(super) fn run(
        &mut self,
        options: NativeOptions,
        create: AppCreator<'_>,
    ) -> Result<Outcome, Error> {
        self.run_with_close(
            options,
            create,
            &|_| false,
            #[cfg(windows)]
            None,
        )
    }

    pub(super) fn run_with_close(
        &mut self,
        mut options: NativeOptions,
        create: AppCreator<'_>,
        hide_on_close: &dyn Fn(&egui::Context) -> bool,
        #[cfg(windows)] activation: Option<TrayEditor<'_>>,
    ) -> Result<Outcome, Error> {
        let events = self.event_loop()?;
        let mut retry = crate::window::CpuRetry::prepare(&mut options);
        let mut create = Some(create);
        loop {
            events.set_control_flow(ControlFlow::Wait);
            let wake = events.create_proxy();
            let surface = Surface::default();
            let renderer = eframe::create_native(
                "Immich Folder Watch",
                options,
                Box::new(|cc| {
                    // Keep the original draft and worker until a device is ready.
                    // An error in the creator itself must never rerun it.
                    let creator = create.take().expect("single app creation");
                    let app = creator(cc)?;
                    surface.attach(cc, wake);
                    Ok(app)
                }),
                events,
            );
            events.run_app_on_demand(&mut Handler {
                renderer,
                surface: &surface,
                hide_on_close,
                #[cfg(windows)]
                activation,
                #[cfg(windows)]
                exposure: TrayExposure::default(),
                #[cfg(windows)]
                paint: SoftwarePaint::default(),
                #[cfg(target_os = "linux")]
                pending_exposure: None,
            })?;
            if let Some(context) = surface.context.take() {
                return if surface.lost() {
                    Ok(Outcome::Lost {
                        focus: context.memory(|m| m.focused()),
                        closed: surface.closed.get(),
                        recovered: surface.progress.recovered(Instant::now()),
                    })
                } else {
                    Ok(Outcome::Closed)
                };
            }
            let Some(cpu) = retry.take().and_then(|r| r.after_failure(create.is_some())) else {
                return Err(Error::AppCreation(
                    "Unable to initialize the editor's graphics device".into(),
                ));
            };
            options = cpu;
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn only_the_first_follow_up_after_restore_combines_the_focus_burst() {
        let start = Instant::now();
        let mut paint = SoftwarePaint::exposure(&WindowEvent::Occluded(false));
        assert!(!paint.defer(start));
        paint.completed(start + Duration::from_millis(3));
        assert_eq!(
            paint.schedule(start, ControlFlow::Wait),
            (ControlFlow::Wait, false)
        );
        let due = start + Duration::from_millis(100);
        for ms in [1, 34, 69, 99] {
            let at = start + Duration::from_millis(ms);
            assert!(paint.defer(at));
            assert_eq!(
                paint.schedule(at, ControlFlow::Wait),
                (ControlFlow::WaitUntil(due), false)
            );
        }
        assert_eq!(
            paint.schedule(due, ControlFlow::Wait),
            (ControlFlow::Wait, true)
        );
        assert!(!paint.defer(due));
        assert!(paint.defer(due));
        let next = due + Duration::from_secs(1) / 30;
        assert_eq!(
            paint.schedule(due, ControlFlow::Wait),
            (ControlFlow::WaitUntil(next), false)
        );
    }

    #[test]
    fn a_restore_never_delays_typing_resize_or_close() {
        let start = Instant::now();
        for event in [
            WindowEvent::Ime(winit::event::Ime::Enabled),
            WindowEvent::Resized(winit::dpi::PhysicalSize::new(900, 600)),
            WindowEvent::CloseRequested,
        ] {
            let mut paint = SoftwarePaint::exposure(&WindowEvent::Occluded(false));
            assert!(!paint.defer(start));
            assert!(paint.defer(start));
            assert_eq!(
                paint.interrupt(&event),
                !matches!(event, WindowEvent::CloseRequested)
            );
            assert_eq!(
                paint.schedule(start, ControlFlow::Wait),
                (ControlFlow::Wait, false)
            );
            assert!(!paint.defer(start));
            assert!(!paint.defer(start + Duration::from_millis(34)));
        }
        let mut hidden = SoftwarePaint::exposure(&WindowEvent::Occluded(true));
        assert!(!hidden.defer(start));
        assert!(!hidden.defer(start + Duration::from_millis(34)));
    }

    #[test]
    fn input_before_first_paint_cancels_the_restore_interval() {
        let start = Instant::now();
        let mut paint = SoftwarePaint::exposure(&WindowEvent::Occluded(false));
        assert!(!paint.interrupt(&WindowEvent::Ime(winit::event::Ime::Enabled)));
        assert!(!paint.defer(start));
        assert!(!paint.defer(start + Duration::from_millis(34)));
    }

    #[test]
    fn a_second_hide_discards_the_restore_deadline() {
        let mut exposure = TrayExposure::default();
        exposure.observe(Some(true));
        exposure.observe(Some(false));
        let now = Instant::now();
        let mut paint = SoftwarePaint::exposure(&exposure.observe(Some(true)).unwrap());
        assert!(!paint.defer(now));
        assert!(paint.defer(now));
        paint = SoftwarePaint::exposure(&exposure.observe(Some(false)).unwrap());
        assert_eq!(
            paint.schedule(now, ControlFlow::Wait),
            (ControlFlow::Wait, false)
        );
        paint = SoftwarePaint::exposure(&exposure.observe(Some(true)).unwrap());
        assert!(!paint.defer(now));
    }

    #[test]
    fn a_slow_software_paint_leaves_time_for_messages_without_arming_an_idle_timer() {
        let start = Instant::now();
        let mut paint = SoftwarePaint::default();
        assert!(!paint.defer(start));
        let end = start + Duration::from_millis(45);
        paint.completed(end);
        assert_eq!(
            paint.schedule(end, ControlFlow::Wait),
            (ControlFlow::Wait, false)
        );
        assert!(paint.defer(end));
        let deadline = end + Duration::from_secs(1) / 60;
        assert_eq!(
            paint.schedule(end, ControlFlow::Wait),
            (ControlFlow::WaitUntil(deadline), false)
        );
        assert!(paint.interrupt(&WindowEvent::MouseInput {
            device_id: DeviceId::dummy(),
            state: winit::event::ElementState::Pressed,
            button: winit::event::MouseButton::Left,
        }));
        assert!(!paint.defer(end));
        paint.interrupt(&WindowEvent::CloseRequested);
        paint.completed(end);
        assert!(!paint.defer(end));
    }

    #[test]
    fn early_open_keeps_deferred_and_concurrent_wakes() {
        let mut exposure = TrayExposure::default();
        let pending = AtomicBool::new(true);
        exposure.observe(Some(true));
        assert!(!exposure.take_open(&pending, || panic!("visible")));
        exposure.observe(Some(false));
        assert!(!exposure.take_open(&pending, || false));
        assert!(pending.load(Ordering::Acquire));
        assert!(exposure.take_open(&pending, || {
            pending.store(true, Ordering::Release);
            true
        }));
        assert!(pending.load(Ordering::Acquire));
        assert!(exposure.take_open(&pending, || true));
        assert!(!exposure.take_open(&pending, || panic!("duplicate")));
    }

    #[test]
    fn close_cancels_the_follow_up_and_input_brings_it_forward() {
        let now = Instant::now();
        let mut paint = SoftwarePaint::default();
        assert!(!paint.defer(now));
        assert!(paint.defer(now));
        assert!(!paint.interrupt(&WindowEvent::CloseRequested));
        assert_eq!(
            paint.schedule(now, ControlFlow::Wait),
            (ControlFlow::Wait, false)
        );
        assert!(!paint.defer(now));
        assert!(paint.defer(now));
        let ime = WindowEvent::Ime(winit::event::Ime::Enabled);
        assert!(paint.interrupt(&ime));
        assert!(!paint.interrupt(&ime));
        assert!(!paint.defer(now));
    }

    #[test]
    fn software_repaints_share_one_deadline_without_delaying_other_events() {
        let mut paint = SoftwarePaint::default();
        let now = Instant::now();
        let tick = now + Duration::from_secs(1) / 30;
        assert!(!paint.defer(now));
        assert_eq!(
            paint.schedule(now, ControlFlow::Wait),
            (ControlFlow::Wait, false)
        );
        for ms in [1, 9, 28] {
            let t = now + Duration::from_millis(ms);
            assert!(paint.defer(t));
            assert_eq!(
                paint.schedule(t, ControlFlow::Wait),
                (ControlFlow::WaitUntil(tick), false)
            );
            for flow in [ControlFlow::Poll, ControlFlow::WaitUntil(t)] {
                assert_eq!(paint.schedule(t, flow), (flow, false));
            }
        }
        assert_eq!(
            paint.schedule(tick, ControlFlow::Wait),
            (ControlFlow::Wait, true)
        );
        assert_eq!(
            paint.schedule(tick, ControlFlow::Wait),
            (ControlFlow::Wait, false)
        );
        assert!(!paint.defer(tick));
    }

    #[test]
    fn a_reopen_during_occlusion_cancels_the_native_hide() {
        let (control, _commands) = crate::platform::Control::channel();
        let mut exposure = TrayExposure::default();
        exposure.observe(Some(true));
        for reopen in [true, false] {
            control.set_hidden(true);
            let mut notified = false;
            let hide = exposure.prepare_hide(&control, |event| {
                assert_eq!(event, WindowEvent::Occluded(true));
                notified = true;
                if reopen {
                    control.set_hidden(false);
                }
            });
            assert!(notified);
            assert_eq!(hide, !reopen);
            if hide {
                assert_eq!(exposure.observe(Some(false)), None);
            }
            assert_eq!(
                exposure.observe(Some(true)),
                Some(WindowEvent::Occluded(false))
            );
        }
    }

    #[test]
    fn hidden_modifier_resets_preserve_transitions_focus_and_ime() {
        use winit::{event::Modifiers, keyboard::ModifiersState};

        let mut exposure = TrayExposure::default();
        let reset = WindowEvent::ModifiersChanged(Modifiers::default());
        let shift = WindowEvent::ModifiersChanged(ModifiersState::SHIFT.into());
        assert!(!exposure.redundant_reset(&reset, || true));
        exposure.observe(Some(true));
        assert!(!exposure.redundant_reset(&reset, || true));
        assert!(!exposure.redundant_reset(&shift, || false));
        exposure.observe(Some(false));
        assert!(!exposure.redundant_reset(&reset, || true));
        assert!(!exposure.redundant_reset(&reset, || false));
        assert!(exposure.redundant_reset(&reset, || true));
        assert!(!exposure.redundant_reset(&shift, || true));
        assert!(!exposure.redundant_reset(&shift, || true));
        assert!(!exposure.redundant_reset(&WindowEvent::Focused(false), || true));
        assert!(exposure.redundant_reset(&reset, || true));
        assert!(!exposure.redundant_reset(&WindowEvent::Ime(winit::event::Ime::Disabled), || true));
        assert!(!exposure.redundant_reset(&WindowEvent::Focused(true), || true));
        exposure.observe(Some(true));
        assert!(!exposure.redundant_reset(&reset, || false));
    }

    #[test]
    fn only_a_previously_visible_editor_stops_painting_until_a_real_restore() {
        let mut exposure = TrayExposure::default();
        assert_eq!(exposure.observe(Some(false)), None);
        assert!(!exposure.hidden());
        assert_eq!(exposure.observe(Some(true)), None);
        for _ in 0..3 {
            assert_eq!(
                exposure.observe(Some(false)),
                Some(WindowEvent::Occluded(true))
            );
            assert!(exposure.hidden());
            assert_eq!(exposure.observe(None), None);
            assert_eq!(exposure.observe(Some(false)), None);
            assert!(exposure.hidden());
            assert_eq!(
                exposure.observe(Some(true)),
                Some(WindowEvent::Occluded(false))
            );
            assert_eq!(exposure.observe(Some(true)), None);
            assert!(!exposure.hidden());
        }
    }

    #[test]
    fn windows_ime_cancel_restores_the_album_and_commit_survives_disable() {
        use winit::event::Ime;
        let root = WindowId::from(1);
        let surface = Surface::default();
        surface.root.set(Some(root));
        let ctx = egui::Context::default();
        let mut album = String::from("Album");
        let mut frame = |event: Ime, expected: &str| {
            let mut input = egui::RawInput::default();
            let clear = surface.cancel_preedit(root, &WindowEvent::Ime(event.clone()));
            let enabled = matches!(event, Ime::Enabled);
            let text = match event {
                Ime::Preedit(text, _) => Some(egui::ImeEvent::Preedit {
                    text,
                    active_range_chars: None,
                }),
                Ime::Commit(text) => Some(egui::ImeEvent::Commit(text)),
                _ if clear => Some(egui::ImeEvent::Preedit {
                    text: String::new(),
                    active_range_chars: None,
                }),
                _ => None,
            };
            input.events.extend(text.map(egui::Event::Ime));
            ctx.run_ui(input, |ui| {
                let field = ui.text_edit_singleline(&mut album);
                if enabled {
                    field.request_focus();
                } else {
                    assert!(field.has_focus());
                }
            })
            .drop_without_applying_deltas();
            assert_eq!(album, expected);
        };
        frame(Ime::Enabled, "Album");
        frame(Ime::Preedit("あ".into(), None), "Albumあ");
        assert!(!surface.cancel_preedit(WindowId::from(2), &WindowEvent::Ime(Ime::Disabled)));
        frame(Ime::Disabled, "Album");
        frame(Ime::Enabled, "Album");
        frame(Ime::Preedit("あ".into(), None), "Albumあ");
        frame(Ime::Preedit(String::new(), None), "Album");
        frame(Ime::Disabled, "Album");
        frame(Ime::Enabled, "Album");
        frame(Ime::Preedit("あ".into(), None), "Albumあ");
        frame(Ime::Preedit(String::new(), None), "Album");
        frame(Ime::Commit("あ".into()), "Albumあ");
        frame(Ime::Disabled, "Albumあ");
        assert!(!surface.cancel_preedit(root, &WindowEvent::Ime(Ime::Disabled)));
    }

    #[test]
    fn independent_losses_get_a_new_attempt_without_spinning_on_startup() {
        let now = Instant::now();
        let progress = Progress::default();
        assert!(!progress.recovered(now + Duration::from_secs(30)));
        progress.drawn(now);
        progress.drawn(now);
        assert!(!progress.recovered(now));
        assert!(progress.recovered(now + Duration::from_secs(5)));
        progress.input.set(true);
        assert!(!progress.recovered(now));
        progress.drawn(now);
        assert!(progress.recovered(now));
    }

    #[test]
    fn only_a_close_for_the_current_root_can_hide_a_lost_editor() {
        let surface = Surface::default();
        let root = WindowId::from(1);
        surface.observe_close(root, &WindowEvent::CloseRequested);
        assert!(!surface.closed.get());
        surface.root.set(Some(root));
        surface.observe_close(WindowId::from(2), &WindowEvent::CloseRequested);
        surface.observe_close(root, &WindowEvent::RedrawRequested);
        assert!(!surface.closed.get());
        surface.observe_close(root, &WindowEvent::CloseRequested);
        assert!(surface.closed.get());
        let replacement = Surface::default();
        surface.lost.store(true, Ordering::Release);
        assert!(!replacement.closed.get() && !replacement.lost());
    }
}
