//! Compiled only in the private QA copy of the Windows x64 editor.
use std::ffi::OsString;
use std::fs::File;
use std::io::Write;
use std::path::Path;
use std::sync::atomic::{AtomicBool, AtomicU32, Ordering};
use std::sync::{Arc, Mutex, OnceLock};
use std::time::{Duration, Instant};
use windows::Win32::Graphics::Direct3D12::ID3D12Device5;
use windows::Win32::System::WindowsProgramming::{GetComputerNameW, GetUserNameW};
use windows::Win32::UI::Shell::IsUserAnAdmin;
use windows::core::{Interface, PWSTR};
use winit::event_loop::EventLoopProxy;

struct Trial {
    mode: String,
    output: Mutex<File>,
    trigger: std::path::PathBuf,
}

static TRIAL: OnceLock<Trial> = OnceLock::new();
static REQUESTS: AtomicU32 = AtomicU32::new(0);
static ATTACHMENTS: AtomicU32 = AtomicU32::new(0);
static REQUESTED: AtomicBool = AtomicBool::new(false);

#[allow(unsafe_code)]
pub fn begin(args: &[OsString]) -> Result<(), Box<dyn std::error::Error>> {
    let mode = std::env::var("IFW_QA_DEVICE")?;
    let trigger = std::env::current_dir()?.join("remove-device");
    if !matches!(mode.as_str(), "retry" | "limit" | "visible" | "hidden")
        || args.len() != 2
        || args[0] != "--profile"
        || !Path::new(&args[1]).is_absolute()
        || trigger.try_exists()?
    {
        return Err("Expected one private desktop trial".into());
    }
    let mut host = [0u16; 256];
    let mut user = [0u16; 257];
    let mut host_len = host.len() as u32;
    let mut user_len = user.len() as u32;
    // Both buffers remain live for the complete call. The user length includes NUL.
    unsafe {
        GetComputerNameW(Some(PWSTR(host.as_mut_ptr())), &mut host_len)?;
        GetUserNameW(Some(PWSTR(user.as_mut_ptr())), &mut user_len)?;
        if IsUserAnAdmin().as_bool()
            || !String::from_utf16(&host[..host_len as usize])?
                .eq_ignore_ascii_case("IFW-DESKTOP-QA")
            || !String::from_utf16(&user[..user_len as usize - 1])?.eq_ignore_ascii_case("ifw-ui")
        {
            return Err("Expected the disposable standard account".into());
        }
    }
    let mut output = File::create_new("device.log")?;
    writeln!(output, "mode {mode}")?;
    TRIAL
        .set(Trial {
            mode,
            trigger,
            output: Mutex::new(output),
        })
        .ok()
        .unwrap();
    Ok(())
}

pub fn log(line: &str) {
    let mut file = TRIAL.get().unwrap().output.lock().unwrap();
    writeln!(file, "{line}").unwrap();
}

fn check_warp(adapter: &wgpu::Adapter) {
    let info = adapter.get_info();
    assert_eq!(info.backend, wgpu::Backend::Dx12);
    assert_eq!(info.device_type, wgpu::DeviceType::Cpu);
    assert_eq!(info.name, "Microsoft Basic Render Driver");
}

pub fn configure(options: &mut eframe::NativeOptions) {
    let eframe::egui_wgpu::WgpuSetup::CreateNew(setup) = &mut options.wgpu_options.wgpu_setup
    else {
        panic!("Expected a new device");
    };
    let original = setup.device_descriptor.clone();
    setup.device_descriptor = Arc::new(move |adapter| {
        check_warp(adapter);
        let mut descriptor = original(adapter);
        let n = REQUESTS.fetch_add(1, Ordering::Relaxed) + 1;
        let mode = TRIAL.get().unwrap().mode.as_str();
        if mode == "limit" || (mode == "retry" && n == 1) {
            // Ask wgpu itself to reject the request before creating any resources.
            descriptor.required_limits.max_texture_dimension_2d = adapter
                .limits()
                .max_texture_dimension_2d
                .checked_add(1)
                .unwrap();
            log(&format!("request {n} reject"));
        } else {
            log(&format!("request {n} normal"));
        }
        descriptor
    });
}

pub fn attach(adapter: &wgpu::Adapter, wake: EventLoopProxy<eframe::UserEvent>) {
    check_warp(adapter);
    let n = ATTACHMENTS.fetch_add(1, Ordering::Relaxed) + 1;
    log(&format!("attach {n} WARP"));
    let trial = TRIAL.get().unwrap();
    if n == 1 && matches!(trial.mode.as_str(), "visible" | "hidden") {
        // The helper only wakes the UI thread. It never holds a device or HWND.
        std::thread::spawn(move || {
            for _ in 0..2400 {
                if trial.trigger.is_file() {
                    REQUESTED.store(true, Ordering::Release);
                    let _ = wake.send_event(eframe::UserEvent::RequestRepaint {
                        viewport_id: eframe::egui::ViewportId::ROOT,
                        when: Instant::now(),
                        cumulative_pass_nr: 0,
                    });
                    return;
                }
                std::thread::sleep(Duration::from_millis(50));
            }
            log("trigger timeout");
        });
    }
}

pub fn requested() -> bool {
    REQUESTED.swap(false, Ordering::AcqRel)
}

#[allow(unsafe_code)]
pub fn remove(device: &wgpu::Device, window: &winit::window::Window) {
    let mode = TRIAL.get().unwrap().mode.as_str();
    assert_eq!(ATTACHMENTS.load(Ordering::Relaxed), 1);
    assert_eq!(window.is_visible(), Some(mode == "visible"));
    device
        .poll(wgpu::PollType::Wait {
            submission_index: None,
            timeout: Some(Duration::from_secs(2)),
        })
        .unwrap();
    // On the owning event thread between frames, use only this fixture's idle
    // WARP device. RemoveDevice marks it lost. All COM ownership stays intact.
    unsafe {
        let hal = device.as_hal::<wgpu::hal::api::Dx12>().unwrap();
        let native: ID3D12Device5 = hal.raw_device().cast().unwrap();
        native.GetDeviceRemovedReason().unwrap();
        log(&format!("remove {mode}"));
        native.RemoveDevice();
        let reason = native.GetDeviceRemovedReason().unwrap_err().code();
        log(&format!("removed 0x{:08X}", reason.0 as u32));
    }
    // An occluded window may not submit a frame. Require a real HAL result
    // from CreateQueryHeap. Only the editor's existing callback can signal loss.
    let _query = device.create_query_set(&wgpu::QuerySetDescriptor {
        label: None,
        ty: wgpu::QueryType::Occlusion,
        count: 1,
    });
}
