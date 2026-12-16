//! A Wayland toplevel is closed and recreated on Open while the supervisor retains the media worker.
use crate::app::App;
use eframe::egui;
use raw_window_handle::RawWindowHandle;
use std::sync::{
    Arc,
    atomic::{AtomicBool, Ordering},
};
use std::{cell::RefCell, rc::Rc};

struct SurfaceWake {
    context: egui::Context,
    window: std::sync::Weak<winit::window::Window>,
    #[cfg(windows)]
    activation: Option<crate::graphics::Activation>,
}

impl crate::platform::EditorWake for SurfaceWake {
    fn repaint(&self, activation: bool) {
        #[cfg(windows)]
        if activation && let Some(wake) = &self.activation {
            wake.request();
            return;
        }
        // Hidden windows defer ordinary repaints. Wake the native loop on
        // activation, leaving visibility decisions to the lifecycle.
        if activation && let Some(window) = self.window.upgrade() {
            window.request_redraw();
        }
        self.context.request_repaint();
    }

    #[cfg(windows)]
    fn restore_from_menu(&self, receiver: usize) {
        if let Some(window) = self.window.upgrade() {
            crate::platform_windows::restore_from_menu(receiver, window.as_ref(), || {
                window.set_visible(true);
                window.set_minimized(false);
            });
        }
    }
}

pub(crate) fn attach(
    desktop: &mut crate::platform::Desktop,
    cc: &eframe::CreationContext<'_>,
    #[cfg(windows)] activation: Option<crate::graphics::Activation>,
) {
    desktop.control.attach(Arc::new(SurfaceWake {
        context: cc.egui_ctx.clone(),
        window: cc.winit_window().map(Arc::downgrade).unwrap_or_default(),
        #[cfg(windows)]
        activation,
    }));
    #[cfg(target_os = "linux")]
    crate::appearance_style::apply(&cc.egui_ctx, desktop.primary.initial_appearance());
}

pub(crate) fn viewport() -> egui::ViewportBuilder {
    #[cfg(target_os = "linux")]
    let app_id = crate::platform_linux::desktop_app_id();
    #[cfg(windows)]
    let app_id = "immich-folder-watch-prototype";
    egui::ViewportBuilder::default()
        .with_title("Immich Folder Watch")
        .with_app_id(app_id)
}

pub(crate) struct EditorSurface {
    pub(crate) recreate_on_hide: bool,
    pub(crate) presentation: Option<eframe::SurfaceConfig>,
}

pub(crate) fn editor_surface(
    handle: Option<RawWindowHandle>,
    offers_mailbox: bool,
    mut config: eframe::SurfaceConfig,
) -> EditorSurface {
    let wayland = matches!(handle, Some(RawWindowHandle::Wayland(_)));
    let x11 = matches!(
        handle,
        Some(RawWindowHandle::Xlib(_) | RawWindowHandle::Xcb(_))
    );
    let presentation = (offers_mailbox && (wayland || x11)).then(|| {
        config.present_mode = wgpu::PresentMode::Mailbox;
        if x11 {
            // Request a spare Vulkan image for remap redraws while the compositor
            // holds one image and the next is queued. A blocked acquire delays Close.
            config.desired_maximum_frame_latency = Some(2);
        }
        config
    });
    EditorSurface {
        recreate_on_hide: wayland,
        presentation,
    }
}

pub(crate) struct Window(
    pub(crate) Rc<RefCell<App>>,
    pub(crate) Option<eframe::SurfaceConfig>,
);
impl eframe::App for Window {
    fn logic(&mut self, ctx: &egui::Context, frame: &mut eframe::Frame) {
        self.0.borrow_mut().logic(ctx, frame);
    }
    fn ui(&mut self, ui: &mut egui::Ui, frame: &mut eframe::Frame) {
        if let Some(config) = self.1.take() {
            frame.set_wgpu_surface_config(config);
        }
        self.0.borrow_mut().ui(ui, frame);
    }
}

#[cfg(any(windows, test))]
pub(crate) fn configure_windows_surface(config: &mut eframe::SurfaceConfig) {
    // The Windows build uses DX12 exclusively. Its mailbox swapchain can
    // accept a new frame while the compositor still has the previous one.
    config.present_mode = wgpu::PresentMode::Mailbox;
    config.desired_maximum_frame_latency = Some(2);
}

#[cfg(target_os = "linux")]
pub(crate) fn configure_surface(options: &mut eframe::NativeOptions, mailbox: Arc<AtomicBool>) {
    use eframe::egui_wgpu::WgpuSetup;
    let WgpuSetup::CreateNew(setup) = &mut options.wgpu_options.wgpu_setup else {
        return;
    };
    setup.native_adapter_selector = Some(Arc::new(move |adapters, surface| {
        let supported = || {
            adapters
                .iter()
                .filter(|a| surface.is_none_or(|s| a.is_surface_supported(s)))
        };
        let selected = supported()
            .find(|a| {
                matches!(
                    a.get_info().device_type,
                    wgpu::DeviceType::IntegratedGpu
                        | wgpu::DeviceType::DiscreteGpu
                        | wgpu::DeviceType::VirtualGpu
                )
            })
            .or_else(|| supported().next())
            .ok_or_else(|| "No compatible graphics adapter for the editor".to_owned())?;
        mailbox.store(
            surface.is_some_and(|s| {
                s.get_capabilities(selected)
                    .present_modes
                    .contains(&wgpu::PresentMode::Mailbox)
            }),
            Ordering::Release,
        );
        Ok(selected.clone())
    }));
}

/// One fallback for a renderer that stopped during device initialization.
pub(crate) struct CpuRetry {
    requested: Arc<AtomicBool>,
    options: eframe::NativeOptions,
}

impl CpuRetry {
    pub(crate) fn prepare(options: &mut eframe::NativeOptions) -> Option<Self> {
        use eframe::egui_wgpu::WgpuSetup;

        // NativeOptions::clone omits these one-shot callbacks.
        if options.window_builder.is_some() || options.event_loop_builder.is_some() {
            return None;
        }
        let mut fallback = options.clone();
        let (WgpuSetup::CreateNew(first), WgpuSetup::CreateNew(cpu)) = (
            &mut options.wgpu_options.wgpu_setup,
            &mut fallback.wgpu_options.wgpu_setup,
        ) else {
            return None;
        };
        // eframe's external event-loop API keeps its initialization error
        // private. egui-wgpu 0.37 calls this immediately before request_device,
        // after creating the window and surface and selecting an adapter.
        let requested = Arc::new(AtomicBool::new(false));
        let signal = requested.clone();
        let descriptor = first.device_descriptor.clone();
        first.device_descriptor = Arc::new(move |adapter| {
            let result = descriptor(adapter);
            signal.store(true, Ordering::Release);
            result
        });
        let select = cpu.native_adapter_selector.take();
        cpu.native_adapter_selector = Some(Arc::new(move |adapters, surface| {
            let surface = surface.ok_or_else(|| "Missing editor surface".to_owned())?;
            let adapter = adapters
                .iter()
                .find(|a| {
                    a.get_info().device_type == wgpu::DeviceType::Cpu
                        && a.is_surface_supported(surface)
                })
                .ok_or_else(|| "No compatible CPU graphics adapter for the editor".to_owned())?;
            // Recompute Linux Mailbox support for this surface and adapter.
            if let Some(select) = &select {
                select(std::slice::from_ref(adapter), Some(surface))
            } else {
                Ok(adapter.clone())
            }
        }));
        Some(Self {
            requested,
            options: fallback,
        })
    }

    pub(crate) fn after_failure(self, creator_pending: bool) -> Option<eframe::NativeOptions> {
        (creator_pending && self.requested.load(Ordering::Acquire)).then_some(self.options)
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use raw_window_handle::{
        WaylandWindowHandle, Win32WindowHandle, XcbWindowHandle, XlibWindowHandle,
    };

    #[test]
    fn retry_requires_a_device_request_and_an_unused_app_creator() {
        for (requested, pending, retry) in [
            (false, true, false),
            (true, false, false),
            (true, true, true),
        ] {
            let mut options = eframe::NativeOptions::default();
            let attempt = CpuRetry::prepare(&mut options).unwrap();
            attempt.requested.store(requested, Ordering::Release);
            assert_eq!(attempt.after_failure(pending).is_some(), retry);
        }
    }

    #[test]
    fn a_one_shot_window_builder_cannot_be_replayed() {
        let mut options = eframe::NativeOptions {
            window_builder: Some(Box::new(std::convert::identity)),
            ..Default::default()
        };
        assert!(CpuRetry::prepare(&mut options).is_none());
        assert!(options.window_builder.is_some());
    }

    #[test]
    fn windows_editor_uses_mailbox_on_the_initial_device_and_cpu_retry() {
        let mut options = eframe::NativeOptions::default();
        configure_windows_surface(&mut options.wgpu_options.surface);
        let retry = CpuRetry::prepare(&mut options).unwrap();
        for surface in [
            options.wgpu_options.surface,
            retry.options.wgpu_options.surface,
        ] {
            assert_eq!(surface.present_mode, wgpu::PresentMode::Mailbox);
            assert_eq!(surface.desired_maximum_frame_latency, Some(2));
        }
    }

    #[test]
    fn fallback_retains_the_original_descriptor_and_refuses_a_missing_surface() {
        use eframe::egui_wgpu::WgpuSetup;
        let mut options = eframe::NativeOptions::default();
        let WgpuSetup::CreateNew(original) = &options.wgpu_options.wgpu_setup else {
            panic!("expected native device creation");
        };
        let descriptor = original.device_descriptor.clone();
        let attempt = CpuRetry::prepare(&mut options).unwrap();
        let WgpuSetup::CreateNew(cpu) = attempt.options.wgpu_options.wgpu_setup else {
            panic!("expected CPU device creation");
        };
        assert!(Arc::ptr_eq(&descriptor, &cpu.device_descriptor));
        assert!(cpu.native_adapter_selector.unwrap()(&[], None).is_err());
    }

    #[test]
    fn x11_keeps_its_window_and_uses_only_advertised_mailbox_presentation() {
        let original = eframe::SurfaceConfig::LOW_LATENCY;
        for handle in [
            RawWindowHandle::Xlib(XlibWindowHandle::new(1)),
            RawWindowHandle::Xcb(XcbWindowHandle::new(std::num::NonZeroU32::new(1).unwrap())),
        ] {
            let fallback = editor_surface(Some(handle), false, original);
            assert!(!fallback.recreate_on_hide);
            assert!(fallback.presentation.is_none());
            let surface = editor_surface(Some(handle), true, original);
            assert!(!surface.recreate_on_hide);
            let config = surface.presentation.unwrap();
            assert_eq!(config.present_mode, wgpu::PresentMode::Mailbox);
            assert_eq!(config.desired_maximum_frame_latency, Some(2));
        }
    }

    #[test]
    fn windows_and_unknown_surfaces_keep_the_native_settings() {
        let win32 = RawWindowHandle::Win32(Win32WindowHandle::new(
            std::num::NonZeroIsize::new(1).unwrap(),
        ));
        for handle in [None, Some(win32)] {
            let surface = editor_surface(handle, true, eframe::SurfaceConfig::LOW_LATENCY);
            assert!(!surface.recreate_on_hide);
            assert!(surface.presentation.is_none());
        }
    }

    #[test]
    fn wayland_still_recreates_the_hidden_toplevel_with_either_presentation_mode() {
        let surface = std::ptr::NonNull::from(&()).cast();
        let handle = RawWindowHandle::Wayland(WaylandWindowHandle::new(surface));
        let original = eframe::SurfaceConfig::LOW_LATENCY;
        let fallback = editor_surface(Some(handle), false, original);
        assert!(fallback.recreate_on_hide);
        assert!(fallback.presentation.is_none());
        let surface = editor_surface(Some(handle), true, original);
        assert!(surface.recreate_on_hide);
        let config = surface.presentation.unwrap();
        assert_eq!(config.present_mode, wgpu::PresentMode::Mailbox);
        assert_eq!(
            config.desired_maximum_frame_latency,
            original.desired_maximum_frame_latency
        );
    }
}
