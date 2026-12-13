//! Own the native event loop across dialogs and editor surface replacements.
use eframe::{AppCreator, Error, NativeOptions, UserEvent, egui};
use std::cell::RefCell;
use std::sync::{
    Arc,
    atomic::{AtomicBool, Ordering},
};
use std::time::Duration;
use winit::application::ApplicationHandler;
use winit::event::{DeviceEvent, DeviceId, StartCause, WindowEvent};
use winit::event_loop::{ActiveEventLoop, ControlFlow, EventLoop};
use winit::platform::run_on_demand::EventLoopExtRunOnDemand;
use winit::window::WindowId;

#[derive(Default)]
pub(super) struct Windows(Option<EventLoop<UserEvent>>);

pub(super) enum Outcome {
    Closed,
    Lost(Option<egui::Id>),
}

#[derive(Default)]
struct Surface {
    lost: Arc<AtomicBool>,
    device: RefCell<Option<wgpu::Device>>,
    context: RefCell<Option<egui::Context>>,
}

impl Surface {
    fn attach(&self, cc: &eframe::CreationContext<'_>) {
        self.context.replace(Some(cc.egui_ctx.clone()));
        let Some(render) = &cc.wgpu_render_state else {
            return;
        };
        let lost = Arc::clone(&self.lost);
        let wake = cc.winit_window().map(Arc::downgrade);
        // Every generation owns a separate flag and only a weak reference to its window.
        render.device.set_device_lost_callback(move |reason, _| {
            if reason == wgpu::DeviceLostReason::Unknown {
                lost.store(true, Ordering::Release);
                if let Some(window) = wake.as_ref().and_then(|w| w.upgrade()) {
                    window.request_redraw();
                }
            }
        });
        self.device.replace(Some(render.device.clone()));
    }

    fn lost(&self) -> bool {
        self.lost.load(Ordering::Acquire)
    }
}

struct Handler<'a> {
    renderer: eframe::EframeWinitApplication<'a>,
    surface: &'a Surface,
}

impl Handler<'_> {
    fn dispatch(
        &mut self,
        events: &ActiveEventLoop,
        f: impl FnOnce(&mut eframe::EframeWinitApplication<'_>),
    ) {
        if !self.surface.lost() {
            f(&mut self.renderer);
        }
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
        self.dispatch(events, |r| r.new_events(events, cause));
    }
    fn user_event(&mut self, events: &ActiveEventLoop, event: UserEvent) {
        self.dispatch(events, |r| r.user_event(events, event));
    }
    fn window_event(&mut self, events: &ActiveEventLoop, id: WindowId, event: WindowEvent) {
        self.dispatch(events, |r| r.window_event(events, id, event));
    }
    fn device_event(&mut self, events: &ActiveEventLoop, id: DeviceId, event: DeviceEvent) {
        self.dispatch(events, |r| r.device_event(events, id, event));
    }
    fn about_to_wait(&mut self, events: &ActiveEventLoop) {
        self.dispatch(events, |r| r.about_to_wait(events));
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
    pub(super) fn dialog(
        &mut self,
        options: NativeOptions,
        create: AppCreator<'_>,
    ) -> Result<(), Error> {
        match self.run(options, create)? {
            Outcome::Closed => Ok(()),
            Outcome::Lost(_) => Err(Error::AppCreation(
                "Graphics device lost while opening profile".into(),
            )),
        }
    }

    pub(super) fn run(
        &mut self,
        options: NativeOptions,
        create: AppCreator<'_>,
    ) -> Result<Outcome, Error> {
        let events = match &mut self.0 {
            Some(events) => events,
            empty => empty.insert(EventLoop::with_user_event().build()?),
        };
        events.set_control_flow(ControlFlow::Wait);
        let surface = Surface::default();
        let renderer = eframe::create_native(
            "Immich Folder Watch",
            options,
            Box::new(|cc| {
                let app = create(cc)?;
                surface.attach(cc);
                Ok(app)
            }),
            events,
        );
        events.run_app_on_demand(&mut Handler {
            renderer,
            surface: &surface,
        })?;
        let Some(context) = surface.context.take() else {
            return Err(Error::AppCreation(
                "Unable to initialize the editor's graphics device".into(),
            ));
        };
        if surface.lost() {
            Ok(Outcome::Lost(context.memory(|m| m.focused())))
        } else {
            Ok(Outcome::Closed)
        }
    }
}
