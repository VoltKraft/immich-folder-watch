//! A Wayland toplevel is closed and recreated on Open while the supervisor retains the media worker.
use crate::app::App;
use eframe::egui;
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

pub(crate) struct Window(pub(crate) Rc<RefCell<App>>, pub(crate) bool);
impl eframe::App for Window {
    fn logic(&mut self, ctx: &egui::Context, frame: &mut eframe::Frame) {
        self.0.borrow_mut().logic(ctx, frame);
    }
    fn ui(&mut self, ui: &mut egui::Ui, frame: &mut eframe::Frame) {
        if std::mem::take(&mut self.1)
            && let Some(mut config) = frame.wgpu_surface_config()
        {
            config.present_mode = wgpu::PresentMode::Mailbox;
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
