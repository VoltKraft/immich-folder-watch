//! A Wayland toplevel is closed and recreated on Open while the supervisor retains the media worker.
use crate::app::App;
use eframe::egui;
use raw_window_handle::RawWindowHandle;
use std::{cell::RefCell, rc::Rc};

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

#[cfg(target_os = "linux")]
pub(crate) fn configure_surface(
    options: &mut eframe::NativeOptions,
    mailbox: std::sync::Arc<std::sync::atomic::AtomicBool>,
) {
    use eframe::egui_wgpu::WgpuSetup;
    let WgpuSetup::CreateNew(setup) = &mut options.wgpu_options.wgpu_setup else {
        return;
    };
    setup.native_adapter_selector = Some(std::sync::Arc::new(move |adapters, surface| {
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
            std::sync::atomic::Ordering::Release,
        );
        Ok(selected.clone())
    }));
}

#[cfg(test)]
mod tests {
    use super::*;
    use raw_window_handle::{
        WaylandWindowHandle, Win32WindowHandle, XcbWindowHandle, XlibWindowHandle,
    };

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
