#![cfg_attr(windows, windows_subsystem = "windows")]

mod profile;
mod tray;

use desktop_lifecycle::{DesktopLifecycle, HostCommand, Shutdown, TrayAvailability, WindowIntent};
use eframe::egui;
use profile::{Profile, batch_name};
use safe_fs::VerifiedFile;
use std::cell::RefCell;
use std::io;
use std::path::PathBuf;
use std::rc::Rc;
use std::sync::{Arc, Mutex};
use std::thread::{self, JoinHandle};
use std::time::{Duration, Instant};

const TITLE: &str = "Job Notebook";
const APP_ID: &str = "org.example.JobNotebook";

// Multiple Open events need only one focus request; Quit stays pending through all wakeups.
#[derive(Default)]
struct Incoming {
    availability: Option<bool>,
    open: bool,
    quit: bool,
    completed: bool,
}

struct Mailbox {
    input: Mutex<Incoming>,
    repaint: Mutex<Option<egui::Context>>,
    main: thread::Thread,
}

impl Mailbox {
    fn new() -> Arc<Self> {
        Arc::new(Self {
            input: Mutex::default(),
            repaint: Mutex::default(),
            main: thread::current(),
        })
    }

    fn send(&self, update: impl FnOnce(&mut Incoming)) {
        update(&mut self.input.lock().unwrap());
        if let Some(ctx) = self.repaint.lock().unwrap().as_ref() {
            ctx.request_repaint();
        }
        self.main.unpark();
    }

    fn tray(&self, event: tray::Event) {
        self.send(|input| match event {
            tray::Event::Available(available) => input.availability = Some(available),
            tray::Event::Open => input.open = true,
            tray::Event::Quit => input.quit = true,
        });
    }
}

struct Notebook {
    lifecycle: DesktopLifecycle,
    profile: Profile,
    log: VerifiedFile,
    mailbox: Arc<Mailbox>,
    saved: bool,
    draft: bool,
    job: Option<JoinHandle<(bool, u64, u64)>>,
    job_status: String,
    error: Option<String>,
    close_sent: bool,
}

impl Notebook {
    fn log(&mut self, message: &str) {
        if let Err(e) = profile::record(&self.log, message) {
            self.error = Some(format!("Could not write activity: {e}"));
        }
    }

    fn apply(&mut self, command: Option<HostCommand>, ctx: Option<&egui::Context>) {
        use egui::ViewportCommand as V;
        match command {
            Some(HostCommand::ShowAndFocus) => {
                self.log("Window opened");
                if let Some(ctx) = ctx {
                    ctx.send_viewport_cmd(V::Minimized(false));
                    ctx.send_viewport_cmd(V::Focus);
                }
            }
            Some(HostCommand::Hide) => {
                self.log("Window hidden");
                self.close_window(ctx);
            }
            Some(HostCommand::StopBackground) => {
                if self.job.is_none() {
                    let done = self.lifecycle.background_stopped();
                    self.apply(done, ctx);
                }
            }
            Some(HostCommand::ExitEventLoop) => {
                self.log("Application stopped");
                self.close_window(ctx);
            }
            None => (),
        }
    }

    fn close_window(&mut self, ctx: Option<&egui::Context>) {
        if let Some(ctx) = ctx {
            self.close_sent = true;
            ctx.send_viewport_cmd(egui::ViewportCommand::Close);
        }
    }

    fn receive(&mut self, ctx: Option<&egui::Context>) {
        let input = std::mem::take(&mut *self.mailbox.input.lock().unwrap());
        if let Some(available) = input.availability {
            let mut action = self.lifecycle.tray_result(available);
            if !available && self.lifecycle.window_intent() == WindowIntent::HiddenByUser {
                action = self.lifecycle.activate();
            }
            self.apply(action, ctx);
        }
        if input.open {
            let action = self.lifecycle.activate();
            self.apply(action, ctx);
        }
        if input.quit {
            let action = self.lifecycle.request_quit();
            self.apply(action, ctx);
        }
        if input.completed
            && let Some(work) = self.job.take()
        {
            self.job_status = match work.join() {
                Ok((long, batches, sum)) => format!(
                    "Job completed: {} ({batches} batches, sum of squares {sum})",
                    batch_name(long)
                ),
                Err(_) => "Job failed: worker thread stopped unexpectedly".into(),
            };
            self.log(&self.job_status.clone());
            let action = self.lifecycle.background_stopped();
            self.apply(action, ctx);
        }
    }

    fn start_job(&mut self) {
        let long = self.saved;
        let mailbox = self.mailbox.clone();
        let start = thread::Builder::new()
            .name("notebook-batch".into())
            .spawn(move || {
                // Each batch processes the next item in a fixed synthetic series.
                let batches = if long { 40u64 } else { 10 };
                let mut sum = 0;
                for batch in 1..=batches {
                    thread::sleep(Duration::from_millis(200));
                    sum += batch * batch;
                }
                mailbox.send(|input| input.completed = true);
                (long, batches, sum)
            });
        match start {
            Ok(worker) => {
                self.job = Some(worker);
                self.job_status = format!("Job started: {}", batch_name(long));
                self.log(&self.job_status.clone());
            }
            Err(e) => self.error = Some(format!("Could not start the job: {e}")),
        }
    }
}

impl Drop for Notebook {
    fn drop(&mut self) {
        // A failed renderer must also release the worker before its profile lock.
        if let Some(job) = self.job.take() {
            let _ = job.join();
        }
    }
}

struct Window(Rc<RefCell<Notebook>>, bool);

impl eframe::App for Window {
    fn logic(&mut self, ctx: &egui::Context, _: &mut eframe::Frame) {
        let mut app = self.0.borrow_mut();
        app.receive(Some(ctx));
        if ctx.input(|i| i.viewport().close_requested()) && !app.close_sent {
            ctx.send_viewport_cmd(egui::ViewportCommand::CancelClose);
            let action = if app.lifecycle.tray() == TrayAvailability::Available {
                app.lifecycle.close_window()
            } else {
                app.lifecycle.request_quit()
            };
            app.apply(action, Some(ctx));
        }
    }

    fn ui(&mut self, ui: &mut egui::Ui, frame: &mut eframe::Frame) {
        if std::mem::take(&mut self.1)
            && let Some(mut config) = frame.wgpu_surface_config()
        {
            config.present_mode = wgpu::PresentMode::Mailbox;
            frame.set_wgpu_surface_config(config);
        }
        egui::CentralPanel::default().show(ui, |ui| self.controls(ui));
    }
}

impl Window {
    fn controls(&mut self, ui: &mut egui::Ui) {
        let mut app = self.0.borrow_mut();
        ui.heading(TITLE);
        ui.checkbox(&mut app.draft, "Use long batches");
        let running = app.lifecycle.shutdown() == Shutdown::Running;
        if ui
            .add_enabled(running, egui::Button::new("Save settings"))
            .clicked()
        {
            match app.profile.save(app.draft) {
                Ok(()) => {
                    app.saved = app.draft;
                    let message = format!("Settings saved: {}", batch_name(app.saved));
                    app.log(&message);
                }
                Err(e) => app.error = Some(format!("Could not save settings: {e}")),
            }
        }
        ui.label(format!("Saved setting: {}", batch_name(app.saved)));
        if ui
            .add_enabled(
                running && app.job.is_none(),
                egui::Button::new("Run background job"),
            )
            .clicked()
        {
            app.start_job();
        }
        ui.label(&app.job_status);
        ui.horizontal(|ui| {
            if ui
                .add_enabled(
                    running && app.lifecycle.tray() == TrayAvailability::Available,
                    egui::Button::new("Hide window"),
                )
                .clicked()
            {
                let hide = app.lifecycle.close_window();
                app.apply(hide, Some(ui.ctx()));
            }
            if ui.add_enabled(running, egui::Button::new("Quit")).clicked() {
                let quit = app.lifecycle.request_quit();
                app.apply(quit, Some(ui.ctx()));
            }
        });
        if !running {
            ui.label("Finishing background work before exit");
        }
        if let Some(message) = &app.error {
            ui.label(message);
        }
    }
}

fn install_font(ctx: &egui::Context) {
    let mut fonts = egui::FontDefinitions::empty();
    let name = "Noto Sans";
    let bytes = include_bytes!("../../../../rust/assets/fonts/NotoSans-Regular.ttf");
    fonts
        .font_data
        .insert(name.into(), Arc::new(egui::FontData::from_static(bytes)));
    for family in [egui::FontFamily::Proportional, egui::FontFamily::Monospace] {
        fonts.families.insert(family, vec![name.into()]);
    }
    ctx.set_fonts(fonts);
}

fn main() -> Result<(), Box<dyn std::error::Error>> {
    let mut args = std::env::args_os().skip(1);
    let mut parent = None;
    let mut background = false;
    while let Some(arg) = args.next() {
        if arg == "--profile" && parent.is_none() {
            parent = Some(PathBuf::from(
                args.next().ok_or("--profile needs a directory")?,
            ));
        } else if arg == "--background" && !background {
            background = true;
        } else {
            return Err("Usage: job-notebook --profile ABSOLUTE_TEST_PARENT [--background]".into());
        }
    }
    let profile = Profile::open(&parent.ok_or("An explicit test profile parent is required")?)?;
    let key = profile.activation_key()?;
    let deadline = Instant::now() + Duration::from_secs(5);
    let _writer = loop {
        match profile.try_lock() {
            Ok(writer) => break writer,
            Err(e) if e.kind() == io::ErrorKind::WouldBlock => {
                if tray::activate_existing(&key, background)? {
                    return Ok(());
                }
                if Instant::now() >= deadline {
                    return Err("The notebook is open in another session".into());
                }
                thread::sleep(Duration::from_millis(100));
            }
            Err(e) => return Err(e.into()),
        }
    };
    let saved = profile.load()?;
    let log = profile.open_log()?;
    profile::record(&log, "Application started")?;
    let mailbox = Mailbox::new();
    let updates = mailbox.clone();
    let (tray, warning) = match tray::start(&key, move |event| updates.tray(event)) {
        Ok(tray) => (Some(tray), None),
        Err(error) => {
            mailbox.tray(tray::Event::Available(false));
            (None, Some(format!("Tray unavailable: {error}")))
        }
    };
    let state = Rc::new(RefCell::new(Notebook {
        lifecycle: DesktopLifecycle::new(background),
        profile,
        log,
        mailbox: mailbox.clone(),
        saved,
        draft: saved,
        job: None,
        job_status: "Ready".into(),
        error: warning,
        close_sent: false,
    }));
    loop {
        state.borrow_mut().receive(None);
        if state.borrow().lifecycle.shutdown() == Shutdown::Finished {
            break;
        }
        if state.borrow().lifecycle.window_intent() != WindowIntent::Visible {
            thread::park();
            continue;
        }
        let mut options = eframe::NativeOptions {
            viewport: egui::ViewportBuilder::default()
                .with_title(TITLE)
                .with_app_id(APP_ID)
                .with_inner_size([410., 290.]),
            persist_window: false,
            ..Default::default()
        };
        let supports_mailbox = Arc::new(std::sync::atomic::AtomicBool::new(false));
        let supported = supports_mailbox.clone();
        // WARP and software Vulkan also provide a usable surface on test desktops.
        if let eframe::egui_wgpu::WgpuSetup::CreateNew(setup) = &mut options.wgpu_options.wgpu_setup
        {
            setup.native_adapter_selector = Some(Arc::new(move |adapters, surface| {
                let selected = adapters
                    .iter()
                    .filter(|a| surface.is_none_or(|s| a.is_surface_supported(s)))
                    .max_by_key(|a| {
                        matches!(
                            a.get_info().device_type,
                            wgpu::DeviceType::DiscreteGpu
                                | wgpu::DeviceType::IntegratedGpu
                                | wgpu::DeviceType::VirtualGpu
                        )
                    })
                    .ok_or_else(|| "No graphics adapter can display Job Notebook".to_owned())?;
                supported.store(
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
        let notebook = state.clone();
        eframe::run_native(
            TITLE,
            options,
            Box::new(|cc| {
                install_font(&cc.egui_ctx);
                *mailbox.repaint.lock().unwrap() = Some(cc.egui_ctx.clone());
                notebook.borrow_mut().close_sent = false;
                use raw_window_handle::{HasWindowHandle, RawWindowHandle};
                let wayland = cc
                    .window_handle()
                    .is_ok_and(|handle| matches!(handle.as_raw(), RawWindowHandle::Wayland(_)));
                Ok(Box::new(Window(
                    notebook,
                    wayland && supports_mailbox.load(std::sync::atomic::Ordering::Acquire),
                )))
            }),
        )?;
        mailbox.repaint.lock().unwrap().take();
    }
    drop(tray);
    Ok(())
}
