//! Select Mailbox on a native DX12 software adapter that offers it for the editor HWND.
use eframe::wgpu::{Backend, DeviceType, PresentMode};

fn supports_mailbox(backend: Backend, device: DeviceType, offered: &[PresentMode]) -> bool {
    backend == Backend::Dx12 && device == DeviceType::Cpu && offered.contains(&PresentMode::Mailbox)
}

pub(super) fn choose(creation: &eframe::CreationContext<'_>, generation: u64) -> bool {
    let (Some(render), Some(window)) = (&creation.wgpu_render_state, creation.winit_window())
    else {
        return false;
    };
    let info = render.adapter.get_info();
    if info.backend != Backend::Dx12 || info.device_type != DeviceType::Cpu {
        return false;
    }
    // Query the selected adapter on the same HWND. The second surface owns no swap chain.
    let surface = match render.instance.create_surface(window.clone()) {
        Ok(surface) => surface,
        Err(error) => {
            println!(
                "GRAPHICS_SURFACE generation={generation} desktop=WindowsDx12Cpu error={error}"
            );
            return false;
        }
    };
    let offered = surface.get_capabilities(&render.adapter).present_modes;
    println!("GRAPHICS_SURFACE generation={generation} desktop=WindowsDx12Cpu offered={offered:?}");
    supports_mailbox(info.backend, info.device_type, &offered)
}

pub(super) fn apply(frame: &mut eframe::Frame, generation: u64) {
    if let Some(mut config) = frame.wgpu_surface_config() {
        config.present_mode = PresentMode::Mailbox;
        config.desired_maximum_frame_latency = Some(1);
        frame.set_wgpu_surface_config(config);
        println!(
            "GRAPHICS_PRESENT generation={generation} desktop=WindowsDx12Cpu mode={:?} latency={:?}",
            config.present_mode, config.desired_maximum_frame_latency
        );
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn only_dx12_cpu_with_an_offered_mailbox_changes_the_surface() {
        let modes = [PresentMode::Fifo, PresentMode::Mailbox];
        assert!(supports_mailbox(Backend::Dx12, DeviceType::Cpu, &modes));
        assert!(!supports_mailbox(
            Backend::Dx12,
            DeviceType::Cpu,
            &modes[..1]
        ));
        assert!(!supports_mailbox(Backend::Vulkan, DeviceType::Cpu, &modes));
        assert!(!supports_mailbox(
            Backend::Dx12,
            DeviceType::DiscreteGpu,
            &modes
        ));
    }
}
