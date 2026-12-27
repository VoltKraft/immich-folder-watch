#![cfg_attr(windows, windows_subsystem = "windows")]

mod profile;
mod tray;
mod worker;

use desktop_lifecycle::{DesktopLifecycle, HostCommand, Shutdown, TrayAvailability, WindowIntent};
use eframe::egui;
use profile::{Profile, batch_name};
use std::cell::RefCell;
use std::io;
use std::path::PathBuf;
use std::rc::Rc;
use std::sync::{Arc, Mutex};
use std::thread;
use std::time::{Duration, Instant};
use worker::{Command, Worker};

const TITLE: &str = "Job Notebook";
const APP_ID: &str = "org.example.JobNotebook";

// Multiple Open events need only one focus request; Quit stays pending through all wakeups.
#[derive(Default)]
struct Incoming {
    availability: Option<bool>,
    open: bool,
    quit: bool,
    // Only one save and one job can be outstanding. The UI needs the
    // latest job status and the result of the exact submitted draft.
    saved: Option<Result<bool, String>>,
    job: Option<(bool, String)>,
    log_error: Option<io::Error>,
    stopped: bool,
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
    worker: Worker,
    mailbox: Arc<Mailbox>,
    saved: bool,
    draft: bool,
    saving: bool,
    job_running: bool,
    job_status: String,
    busy: Option<&'static str>,
    save_error: Option<String>,
    error: Option<String>,
    close_sent: bool,
}

impl Notebook {
    fn new(mailbox: Arc<Mailbox>, worker: Worker, background: bool, saved: bool) -> Self {
        Self {
            lifecycle: DesktopLifecycle::new(background),
            worker,
            mailbox,
            saved,
            draft: saved,
            saving: false,
            job_running: false,
            job_status: "Ready".into(),
            busy: None,
            save_error: None,
            error: None,
            close_sent: false,
        }
    }

    fn submit(&mut self, command: Command) -> bool {
        self.busy = self.worker.submit(command).err();
        self.busy.is_none()
    }

    fn save(&mut self) {
        if !self.saving && self.submit(Command::Save(self.draft)) {
            self.saving = true;
        }
    }

    fn start_job(&mut self) {
        if !self.saving && !self.job_running && self.submit(Command::Run(self.saved)) {
            self.job_running = true;
            self.job_status = "Job queued".into();
        }
    }

    fn apply(&mut self, command: Option<HostCommand>, ctx: Option<&egui::Context>) {
        use egui::ViewportCommand as V;
        match command {
            Some(HostCommand::ShowAndFocus) => {
                self.submit(Command::Log("Window opened"));
                if let Some(ctx) = ctx {
                    ctx.send_viewport_cmd(V::Minimized(false));
                    ctx.send_viewport_cmd(V::Focus);
                }
            }
            Some(HostCommand::Hide) => {
                self.submit(Command::Log("Window hidden"));
                self.close_window(ctx);
            }
            Some(HostCommand::StopBackground) => self.worker.drain(),
            Some(HostCommand::ExitEventLoop) => self.close_window(ctx),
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
        if let Some(error) = input.log_error {
            self.error = Some(format!("Could not write activity: {error}"));
        }
        if let Some(result) = input.saved {
            self.saving = false;
            match result {
                Ok(long) => {
                    self.saved = long;
                    self.save_error = None;
                }
                Err(error) => self.save_error = Some(format!("Could not save settings: {error}")),
            }
        }
        if let Some((running, status)) = input.job {
            self.job_running = running;
            self.job_status = status;
        }
        if input.stopped {
            // An unexpected worker exit must also leave the native loop
            // so the owner can join it and report the failure.
            let quit = self.lifecycle.request_quit();
            self.apply(quit, ctx);
            let done = self.lifecycle.background_stopped();
            self.apply(done, ctx);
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
            .add_enabled(running && !app.saving, egui::Button::new("Save settings"))
            .clicked()
        {
            app.save();
        }
        ui.label(format!("Saved setting: {}", batch_name(app.saved)));
        if ui
            .add_enabled(
                running && !app.saving && !app.job_running,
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
        if app.saving {
            ui.label("Saving settings");
        }
        if !running {
            ui.label("Finishing background work before exit");
        }
        if let Some(message) = app
            .busy
            .or(app.save_error.as_deref())
            .or(app.error.as_deref())
        {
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
    let worker = Worker::start(
        mailbox.clone(),
        move |long| profile.save(long),
        move |message| profile::record(&log, message),
    )?;
    let mut notebook = Notebook::new(mailbox.clone(), worker, background, saved);
    notebook.error = warning;
    let state = Rc::new(RefCell::new(notebook));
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
    state.borrow_mut().worker.finish()?;
    drop(tray);
    Ok(())
}
