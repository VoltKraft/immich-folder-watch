//! Development fixture. An isolated supervisor owns the model across native window lifetimes.
#![forbid(unsafe_code)]

#[cfg(windows)]
use native_gui_assessment::windows_appearance;
#[cfg(all(test, not(windows)))]
mod windows_appearance;
#[cfg(any(windows, test))]
mod windows_style;

#[cfg(target_os = "linux")]
mod appearance_style;
#[cfg(target_os = "linux")]
mod benchmark;
#[cfg(target_os = "windows")]
#[path = "windows_worker.rs"]
mod benchmark;
mod fonts;
#[cfg(windows)]
mod foreground_request;
mod graphics;
#[cfg(target_os = "linux")]
mod linux;
#[cfg(target_os = "linux")]
mod linux_appearance;
mod native_window;

use desktop_lifecycle::{DesktopLifecycle, HostCommand, Shutdown, TrayAvailability, WindowIntent};
use eframe::egui;
use std::cell::RefCell;
use std::error::Error;
use std::rc::Rc;
use std::sync::mpsc::{self, Receiver, SyncSender, TrySendError};
use std::sync::{Arc, Mutex};

#[cfg(target_os = "linux")]
use linux::TrayLanguage;
#[cfg(windows)]
use native_gui_assessment::TrayLanguage;

#[derive(Clone, Copy, Debug)]
enum Command {
    RestartWorker,
    #[cfg(target_os = "linux")]
    TrayStatusChanged,
    #[cfg(windows)]
    TrayAvailability(bool),
    #[cfg(target_os = "windows")]
    ObserveTrayOpen(u32),
    #[cfg(target_os = "windows")]
    ReadFilenameIme(u8),
    Open,
    Close,
    Quit,
    DestroyGraphics,
}

#[derive(Clone)]
struct Control {
    sender: SyncSender<Command>,
    window: Arc<Mutex<Option<Wake>>>,
    #[cfg(target_os = "linux")]
    graphics_attention: Arc<std::sync::atomic::AtomicBool>,
    #[cfg(target_os = "linux")]
    appearance: Arc<Mutex<linux_appearance::Appearance>>,
}

struct Wake {
    root_id: Option<winit::window::WindowId>,
    context: egui::Context,
    x11: Option<Arc<winit::window::Window>>,
}

impl Control {
    fn send(&self, command: Command) -> Result<(), TrySendError<Command>> {
        self.sender.try_send(command)?;
        self.wake();
        Ok(())
    }

    fn wake(&self) {
        if let Some(wake) = &*self.window.lock().expect("window wake mutex poisoned") {
            if let Some(window) = &wake.x11 {
                window.request_redraw();
                return;
            }
            wake.context.request_repaint();
        }
    }
}

fn editor_ids() -> [egui::Id; 2] {
    [egui::Id::unique("filename"), egui::Id::unique("password")]
}

struct Model {
    restarts: Option<benchmark::Restarts>,
    tray_language: Option<TrayLanguage>,
    #[cfg(target_os = "linux")]
    tray_status: Arc<std::sync::atomic::AtomicBool>,
    #[cfg(target_os = "windows")]
    ime_sample: Option<u8>,
    #[cfg(windows)]
    foreground: foreground_request::ForegroundRequest,
    #[cfg(windows)]
    root_window: std::sync::Weak<winit::window::Window>,
    lifecycle: DesktopLifecycle,
    commands: Receiver<Command>,
    filename: String,
    password: String,
    german: bool,
    passes: u64,
    graphics: graphics::Graphics,
    last_focus: Option<egui::Id>,
    selections: [Option<egui::text::CCursorRange>; 2],
    restore_focus: bool,
}

impl Model {
    fn command(&mut self, command: Command) -> Option<HostCommand> {
        #[cfg(target_os = "linux")]
        {
            // An already queued command also delivers the latest watcher state
            // if its dedicated wake found the bounded GUI queue full.
            let available = self.tray_status.load(std::sync::atomic::Ordering::Acquire);
            self.lifecycle.tray_result(available);
        }
        let action = match command {
            Command::RestartWorker => {
                if self.lifecycle.shutdown() == Shutdown::Running
                    && let Some(restarts) = self.restarts.as_ref()
                {
                    restarts.request();
                }
                None
            }
            #[cfg(target_os = "linux")]
            Command::TrayStatusChanged => None,
            #[cfg(windows)]
            Command::TrayAvailability(available) => self.lifecycle.tray_result(available),
            #[cfg(target_os = "windows")]
            Command::ObserveTrayOpen(ordinal) => {
                if let Some(root) = self.root_window.upgrade() {
                    native_gui_assessment::observe_tray_open(&root, ordinal);
                }
                self.lifecycle.activate()
            }
            #[cfg(target_os = "windows")]
            Command::ReadFilenameIme(sample) => {
                self.ime_sample = Some(sample);
                None
            }
            Command::Open => self.lifecycle.activate(),
            Command::Close => self.lifecycle.close_window(),
            Command::Quit => {
                if let Some(restarts) = &self.restarts {
                    restarts.begin_quit();
                }
                self.lifecycle.request_quit()
            }
            Command::DestroyGraphics => {
                self.graphics.request_test_fault();
                None
            }
        };
        #[cfg(windows)]
        self.foreground.update(
            matches!(command, Command::Open | Command::ObserveTrayOpen(_)),
            action,
        );
        action
    }
}

struct Window {
    model: Rc<RefCell<Model>>,
    control: Control,
    can_hide: bool,
    #[cfg(target_os = "linux")]
    applied_appearance: Option<linux_appearance::Appearance>,
}

impl Window {
    fn new(
        creation: &eframe::CreationContext<'_>,
        model: Rc<RefCell<Model>>,
        control: Control,
    ) -> Self {
        #[cfg(windows)]
        {
            model.borrow_mut().root_window = creation
                .winit_window()
                .map(Arc::downgrade)
                .unwrap_or_default();
            if let Some(root) = creation.winit_window()
                && let Err(error) = windows_appearance::attach(root)
            {
                eprintln!("Windows contrast observation unavailable: {error}");
            }
        }
        let mut fonts = egui::FontDefinitions::empty();
        for (family, name, data) in [
            (
                egui::FontFamily::Proportional,
                "Noto Sans",
                include_bytes!(concat!(env!("IFW_QA_FONT_DIR"), "/NotoSans-Regular.ttf"))
                    .as_slice(),
            ),
            (
                egui::FontFamily::Monospace,
                "Noto Sans Mono",
                include_bytes!(concat!(
                    env!("IFW_QA_FONT_DIR"),
                    "/NotoSansMono-Regular.ttf"
                ))
                .as_slice(),
            ),
        ] {
            fonts
                .font_data
                .insert(name.to_owned(), Arc::new(egui::FontData::from_static(data)));
            fonts
                .families
                .entry(family)
                .or_default()
                .push(name.to_owned());
        }
        fonts::add_fallbacks(&mut fonts);
        creation.egui_ctx.set_fonts(fonts);
        model.borrow_mut().graphics.attach(creation);
        if let Some(render) = &creation.wgpu_render_state {
            let info = render.adapter.get_info();
            println!(
                "ADAPTER {:?} {:?} {}",
                info.backend, info.device_type, info.name
            );
        }
        // Winit's X11 backend reports actual visibility and supports unmap/remap. Its
        // Wayland backend reports None and needs a fresh toplevel after a close.
        let can_hide = cfg!(target_os = "linux")
            && creation
                .winit_window()
                .is_some_and(|w| w.is_visible().is_some());
        *control.window.lock().expect("window wake mutex poisoned") = Some(Wake {
            root_id: creation.winit_window().map(|window| window.id()),
            context: creation.egui_ctx.clone(),
            x11: creation.winit_window().filter(|_| can_hide).cloned(),
        });
        if !can_hide {
            creation.egui_ctx.request_repaint();
        }
        Self {
            model,
            control,
            can_hide,
            #[cfg(target_os = "linux")]
            applied_appearance: None,
        }
    }
}

impl Drop for Window {
    fn drop(&mut self) {
        #[cfg(windows)]
        {
            self.model.borrow_mut().root_window = std::sync::Weak::new();
        }
        let wake = self
            .control
            .window
            .lock()
            .expect("window wake mutex poisoned")
            .take();
        let mut model = self.model.borrow_mut();
        if model.lifecycle.shutdown() == Shutdown::Running
            && let Some(wake) = wake
        {
            // Only carry character positions across window destruction. Undo history stays with the widget.
            model.selections = editor_ids().map(|id| {
                egui::TextEdit::load_state(&wake.context, id)
                    .and_then(|state| state.cursor.char_range())
            });
            model.restore_focus = model.last_focus.is_some();
        }
    }
}

impl eframe::App for Window {
    fn logic(&mut self, ctx: &egui::Context, frame: &mut eframe::Frame) {
        #[cfg(target_os = "linux")]
        {
            let state = *self
                .control
                .appearance
                .lock()
                .expect("appearance mutex poisoned");
            if self.applied_appearance != Some(state) {
                appearance_style::apply(ctx, state);
                self.applied_appearance = Some(state);
            }
        }
        self.model.borrow_mut().graphics.apply_surface_choice(frame);
        // Count native composition stages without disclosing entered text.
        ctx.input(|i| {
            for event in &i.events {
                match event {
                    egui::Event::Ime(egui::ImeEvent::Preedit { text, .. }) => {
                        println!("IME preedit chars={}", text.chars().count())
                    }
                    egui::Event::Ime(egui::ImeEvent::Commit(text)) => {
                        println!("IME commit chars={}", text.chars().count())
                    }
                    _ => (),
                }
            }
        });
        if self.can_hide {
            return; // The X11 native event handler owns the top-level controls.
        }
        let mut model = self.model.borrow_mut();
        if ctx.input(|i| i.viewport().close_requested())
            && model.lifecycle.shutdown() == Shutdown::Running
        {
            model.command(Command::Close);
            return;
        }
        while let Ok(command) = model.commands.try_recv() {
            match model.command(command) {
                Some(HostCommand::ShowAndFocus) => {
                    #[cfg(not(windows))]
                    ctx.send_viewport_cmd(egui::ViewportCommand::Focus);
                }
                Some(HostCommand::Hide | HostCommand::StopBackground) => {
                    ctx.send_viewport_cmd(egui::ViewportCommand::Close);
                    break;
                }
                _ => (),
            }
        }
    }

    fn ui(&mut self, ui: &mut egui::Ui, _frame: &mut eframe::Frame) {
        #[cfg(windows)]
        let palette = windows_appearance::current();
        #[cfg(windows)]
        windows_style::apply(ui, palette);
        let mut model = self.model.borrow_mut();
        model.passes += 1;
        if model.restore_focus && ui.input(|input| input.focused) {
            if let Some(id) = model.last_focus {
                ui.memory_mut(|memory| memory.request_focus(id));
            }
            // TextEdit collapses an unfocused selection. Restore the ranges
            // on the pass that gives the active editor its keyboard focus.
            for (id, selection) in editor_ids().into_iter().zip(model.selections) {
                if let Some(range) = selection {
                    let mut state = egui::text_edit::TextEditState::default();
                    state.cursor.set_char_range(Some(range));
                    state.store(ui.ctx(), id);
                }
            }
            model.restore_focus = false;
        }
        ui.ctx()
            .accesskit_node_builder(egui::accesskit_root_id(), |root| {
                root.set_label("Desktop input probe")
            });
        egui::CentralPanel::default().show(ui, |ui| {
            let de = model.german;
            if let Some(notice) = model.graphics.notice(de) {
                ui.label(notice);
            }
            ui.scope_builder(
                egui::UiBuilder::new().scope_id(egui::Id::unique("editor-controls")),
                |ui| {
                    let [filename_id, password_id] = editor_ids();
                    let label = ui.label(if de { "Dateiname" } else { "Filename" });
                    let field = egui::TextEdit::singleline(&mut model.filename).id(filename_id);
                    #[cfg(windows)]
                    let field =
                        windows_style::control(palette, windows_style::TextRole::Window, field);
                    let filename = ui.add(field).labelled_by(label.id);
                    #[cfg(target_os = "windows")]
                    if let Some(sample) = model.ime_sample.take() {
                        native_gui_assessment::report_filename_mode(
                            _frame,
                            sample,
                            de && filename.has_focus() && ui.input(|input| input.focused),
                            ui.output(|output| output.ime.is_some()),
                        );
                    }
                    let label = ui.label(if de { "Kennwort" } else { "Password" });
                    let field = egui::TextEdit::singleline(&mut model.password)
                        .password(true)
                        .id(password_id);
                    #[cfg(windows)]
                    let field =
                        windows_style::control(palette, windows_style::TextRole::Window, field);
                    let password = ui.add(field).labelled_by(label.id);
                    if password.changed() {
                        println!("EDIT masked chars={}", model.password.chars().count());
                    }
                    let button = egui::Button::new(if de { "English" } else { "Deutsch" });
                    #[cfg(windows)]
                    let button =
                        windows_style::control(palette, windows_style::TextRole::Button, button);
                    let language = ui.add(button);
                    if language.clicked() {
                        model.german = !de;
                        if let Some(language) = model.tray_language.as_ref() {
                            language.set_german(model.german);
                        }
                    }
                    if !model.restore_focus
                        && let Some(focused) = [filename, password, language]
                            .iter()
                            .find(|response| response.has_focus())
                    {
                        model.last_focus = Some(focused.id);
                    }
                    let tray_unavailable = model.lifecycle.tray() == TrayAvailability::Unavailable;
                    #[cfg(target_os = "linux")]
                    if tray_unavailable {
                        ui.label(if model.german {
                            "Kein Tray-Symbol verfügbar. Beim Schließen läuft die Überwachung weiter. Öffnen Sie das Fenster über den App-Starter erneut."
                        } else {
                            "No tray icon is available. Closing the window keeps the watcher running. Reopen the window from the app launcher."
                        });
                    }
                    if cfg!(target_os = "linux") || tray_unavailable {
                        let button = egui::Button::new(if model.german { "Beenden" } else { "Quit" });
                        #[cfg(windows)]
                        let button =
                            windows_style::control(palette, windows_style::TextRole::Button, button);
                        let quit = ui.add(button);
                        if quit.has_focus() && !model.restore_focus {
                            model.last_focus = Some(quit.id);
                        }
                        if quit.clicked() && model.command(Command::Quit) == Some(HostCommand::StopBackground) {
                            ui.ctx().send_viewport_cmd(egui::ViewportCommand::Close);
                        }
                    }
                },
            );
        });
        model.graphics.finish_ui_for_test();
    }
}

fn supervise(
    model: Rc<RefCell<Model>>,
    control: &Control,
    #[cfg(target_os = "linux")] native: &zbus::Connection,
) -> Result<(), Box<dyn Error>> {
    let mut event_loop = None;
    loop {
        let intent = model.borrow().lifecycle.window_intent();
        if model.borrow().lifecycle.shutdown() != Shutdown::Running {
            break;
        }
        if intent == WindowIntent::Visible {
            let mut options = eframe::NativeOptions {
                viewport: egui::ViewportBuilder::default()
                    .with_title("Desktop input probe")
                    .with_app_id("org.example.IfwGuiProbe")
                    .with_inner_size([640.0, 400.0]),
                renderer: eframe::Renderer::Wgpu,
                persist_window: false,
                run_and_return: true,
                ..Default::default()
            };
            model.borrow_mut().graphics.configure(&mut options);
            let current = Rc::clone(&model);
            let window_control = control.clone();
            let create: eframe::AppCreator<'_> = Box::new(move |ctx| {
                #[cfg(target_os = "linux")]
                linux::graphics_attention(native, &window_control, false);
                Ok(Box::new(Window::new(ctx, current, window_control)))
            });
            let outcome = native_window::run(&mut event_loop, options, create, &model, control);
            let mut model = model.borrow_mut();
            // An internal post-frame eframe exit can leave the model visible despite a dead renderer.
            let failed = model.lifecycle.shutdown() == Shutdown::Running
                && (outcome.is_err()
                    || model.graphics.lost()
                    || model.lifecycle.window_intent() == WindowIntent::Visible);
            if failed {
                model.restore_focus = true;
                println!(
                    "GRAPHICS_ERROR device_lost={} detail={:?}",
                    model.graphics.lost(),
                    outcome.err().map(|e| e.to_string())
                );
            }
            let retry = model.graphics.finish(failed);
            if retry && model.lifecycle.window_intent() == WindowIntent::Visible {
                continue;
            }
            #[cfg(target_os = "linux")]
            if failed && !retry {
                linux::graphics_attention(native, control, true);
            }
            // Some compositors end the window session without a prior CloseRequested event.
            if model.lifecycle.window_intent() == WindowIntent::Visible {
                model.command(Command::Close);
            }
            println!("WINDOW_RELEASED passes={}", model.passes);
        } else {
            let mut model = model.borrow_mut();
            let command = model.commands.recv()?;
            model.command(command);
        }
    }
    Ok(())
}

fn main() -> Result<(), Box<dyn Error>> {
    if std::env::var("IFW_QA_ISOLATED").as_deref() != Ok("1") {
        return Err("Use the synthetic isolated native QA launcher".into());
    }
    #[cfg(windows)]
    let background = windows_background_launch(std::env::args_os().skip(1))?;
    #[cfg(target_os = "linux")]
    let background = linux::background_launch(std::env::args_os().skip(1));
    let (sender, commands) = mpsc::sync_channel(8);
    let control = Control {
        sender,
        window: Arc::new(Mutex::new(None)),
        #[cfg(target_os = "linux")]
        graphics_attention: Arc::default(),
        #[cfg(target_os = "linux")]
        appearance: Arc::default(),
    };
    #[cfg(target_os = "linux")]
    let Some((native, available)) = linux::start(control.clone())? else {
        return Ok(());
    };
    #[cfg(target_os = "linux")]
    let mut appearance = {
        let handle = control.clone();
        linux_appearance::Monitor::start(move |state| {
            let mut current = handle.appearance.lock().expect("appearance mutex poisoned");
            if state != *current {
                *current = state;
                drop(current);
                if let Some(wake) = &*handle.window.lock().expect("window wake mutex poisoned") {
                    wake.context.request_repaint();
                }
            }
        })
        .map_err(|error| eprintln!("Desktop appearance unavailable: {error}"))
        .ok()
    };
    #[cfg(target_os = "windows")]
    let mut launcher = {
        let handle = control.clone();
        match native_gui_assessment::start_launcher(move || {
            handle.sender.try_send(Command::Open)?;
            handle.wake();
            Ok(())
        })? {
            native_gui_assessment::Launch::Secondary => return Ok(()),
            native_gui_assessment::Launch::Primary(listener) => Some(listener),
            native_gui_assessment::Launch::Disabled => None,
        }
    };
    #[cfg(target_os = "windows")]
    let mut assessment = benchmark::Benchmark::start()?;
    #[cfg(target_os = "windows")]
    let (mut native, available) = windows_fixture_input(control.clone(), launcher.is_some())?;
    #[cfg(target_os = "windows")]
    assessment.release()?;
    let mut lifecycle = DesktopLifecycle::new(background);
    lifecycle.tray_result(available);
    #[cfg(windows)]
    let assessment = benchmark::Owner::new(assessment, native.tray.is_some())?;
    println!(
        "READY {:?} {:?}",
        lifecycle.window_intent(),
        lifecycle.tray()
    );
    #[cfg(target_os = "linux")]
    let assessment = benchmark::Benchmark::start()?;
    let model = Rc::new(RefCell::new(Model {
        restarts: assessment.restarts(),
        #[cfg(windows)]
        tray_language: native.tray.as_ref().map(|tray| tray.language.clone()),
        #[cfg(target_os = "linux")]
        tray_language: Some(native.tray_language()),
        #[cfg(target_os = "linux")]
        tray_status: native.tray_status(),
        #[cfg(target_os = "windows")]
        ime_sample: None,
        #[cfg(windows)]
        foreground: Default::default(),
        #[cfg(windows)]
        root_window: Default::default(),
        lifecycle,
        commands,
        filename: "Grüße – Sommer.jpg".to_owned(),
        password: String::new(),
        german: native.startup_german,
        passes: 0,
        graphics: graphics::Graphics::new(),
        last_focus: None,
        selections: [None; 2],
        restore_focus: false,
    }));
    let result = supervise(
        Rc::clone(&model),
        &control,
        #[cfg(target_os = "linux")]
        &native,
    );
    // Stop admitting window commands when the UI exits. Retain the election through worker drain.
    #[cfg(target_os = "windows")]
    let launcher_stopped = launcher.as_mut().map_or(Ok(()), |listener| listener.stop());
    #[cfg(target_os = "windows")]
    let tray_stopped = native.tray.as_mut().map_or(Ok(()), |tray| tray.stop());
    let worker_stopped = assessment.finish();
    let exit = if worker_stopped.is_ok() && result.is_ok() {
        model.borrow_mut().lifecycle.background_stopped()
    } else {
        None
    };
    let passes = model.borrow().passes;
    // Disconnect the UI queue before joining a pipe reader that may be waiting for a slot.
    drop(model);
    #[cfg(windows)]
    {
        native.reader.stop()?;
        println!("CONTROL_READER_STOPPED");
        launcher_stopped?;
        tray_stopped?;
    }
    worker_stopped?;
    #[cfg(target_os = "linux")]
    {
        if let Some(observer) = appearance.as_mut() {
            observer.stop()?;
        }
        futures_lite::future::block_on(native.graceful_shutdown());
    }
    result?;
    if exit != Some(HostCommand::ExitEventLoop) {
        return Err("Unexpected supervisor shutdown state".into());
    }
    println!("DRAINED passes={passes}");
    Ok(())
}

#[cfg(target_os = "windows")]
struct WindowsInput {
    reader: native_gui_assessment::windows_control_input::ControlReader,
    tray: Option<native_gui_assessment::NativeTray>,
    startup_german: bool,
}

#[cfg(target_os = "windows")]
fn windows_fixture_input(
    control: Control,
    elected: bool,
) -> Result<(WindowsInput, bool), Box<dyn Error>> {
    use native_gui_assessment::windows_control_input::Input;
    use native_gui_assessment::{NativeTray, TrayAction, TrayEvent, TrayRequest};
    let mut input = Input::stdin()?;
    let observe_ime = std::env::var("IFW_QA_FILENAME_IME").as_deref() == Ok("1");
    let bootstrap = input.read_byte()?;
    let startup_german = native_gui_assessment::startup_german();
    let (tray, available) = match std::env::var("IFW_QA_WINDOWS_TRAY").as_deref() {
        Ok("1")
            if bootstrap == b'B'
                && elected
                && std::env::var("IFW_QA_BENCHMARK").as_deref() == Ok("1") =>
        {
            // B releases the observer barrier. This process obtains the registration result from the Shell.
            let target = control.clone();
            let observe_open = std::env::var("IFW_QA_TRAY_REOPEN").as_deref() == Ok("1");
            let (tray, registered) = NativeTray::start(
                std::env::var("IFW_QA_INVENTORY_TOKEN")?,
                startup_german,
                move |event| {
                    target.sender.try_send(match event {
                        TrayEvent::Open(ordinal) if observe_open => {
                            Command::ObserveTrayOpen(ordinal)
                        }
                        TrayEvent::Open(_) | TrayEvent::Menu(TrayAction::Open) => Command::Open,
                        TrayEvent::Menu(TrayAction::Restart) => Command::RestartWorker,
                        TrayEvent::Menu(TrayAction::Quit) => Command::Quit,
                        TrayEvent::Availability(available) => Command::TrayAvailability(available),
                    })?;
                    target.wake();
                    Ok(())
                },
            )?;
            (Some(tray), registered)
        }
        Err(std::env::VarError::NotPresent) if matches!(bootstrap, b'T' | b'N') => {
            (None, bootstrap == b'T')
        }
        _ => {
            return Err("Expected a tray result or the elected native tray fixture barrier".into());
        }
    };
    let requests = tray.as_ref().map(|owner| owner.requests.clone());
    let handle = input.listen(move |mut input| {
        if let Some(requests) = requests {
            while let Ok(byte) = input.read_byte() {
                let request = match byte {
                    b'M' => TrayRequest::ChangeMarker,
                    b'P' => TrayRequest::Sample,
                    b'Q' => break,
                    _ => continue,
                };
                if requests.send(request).is_err() {
                    break;
                }
            }
            // Only the input reader may wait for a free slot to admit the ordinary Quit.
            if control.sender.send(Command::Quit).is_ok() {
                control.wake();
            }
            return;
        }
        loop {
            let command = match input.read_byte() {
                Ok(b'O') => Command::Open,
                Ok(b'C') => Command::Close,
                Ok(b'G') => {
                    if graphics::allows_test_fault() {
                        Command::DestroyGraphics
                    } else {
                        continue;
                    }
                }
                Ok(byte @ b'1'..=b'7') if observe_ime => Command::ReadFilenameIme(byte - b'0'),
                _ => Command::Quit,
            };
            if control.send(command).is_err() || matches!(command, Command::Quit) {
                break;
            }
        }
    })?;
    Ok((
        WindowsInput {
            reader: handle,
            tray,
            startup_german,
        },
        available,
    ))
}

#[cfg(any(windows, test))]
fn windows_background_launch(
    arguments: impl IntoIterator<Item = std::ffi::OsString>,
) -> Result<bool, &'static str> {
    let mut background = false;
    for argument in arguments {
        // The shipping Windows entry point routes migration before electing an instance.
        if argument.eq_ignore_ascii_case("--migrate-legacy-user") {
            return Err(
                "Legacy user migration requires the separate Windows migration entry point; it is unavailable in this GUI assessment",
            );
        }
        if argument.eq_ignore_ascii_case("--autostart") || argument == "--background" {
            background = true;
        }
    }
    Ok(background)
}

#[cfg(test)]
mod windows_launch_tests {
    use super::windows_background_launch;
    use std::ffi::OsString;

    fn launch<const N: usize>(arguments: [&str; N]) -> Result<bool, &'static str> {
        windows_background_launch(arguments.map(OsString::from))
    }

    #[test]
    fn ordinary_and_background_launch_use_complete_arguments_in_any_position() {
        assert_eq!(launch([]), Ok(false));
        assert_eq!(
            launch(["unknown", "--autostart-extra", " --autostart"]),
            Ok(false)
        );
        assert_eq!(launch(["unknown", "--AuToStArT", "tail"]), Ok(true));
        assert_eq!(launch(["--autostart", "--AUTOSTART"]), Ok(true));
        assert_eq!(launch(["--background"]), Ok(true));
    }

    #[test]
    fn migration_takes_precedence_over_either_launch_mode() {
        let migration = launch(["--migrate-legacy-user"]).unwrap_err();
        assert!(migration.contains("Windows migration entry point"));
        assert_eq!(
            launch(["--autostart", "unknown", "--MiGrAtE-LeGaCy-UsEr"]),
            Err(migration)
        );
        assert_eq!(
            launch(["--MIGRATE-LEGACY-USER", "--background"]),
            Err(migration)
        );
        assert_eq!(launch(["--migrate-legacy-user-extra"]), Ok(false));
    }

    #[test]
    fn an_unrepresentable_foreign_option_does_not_mask_a_later_switch() {
        #[cfg(windows)]
        let foreign = <OsString as std::os::windows::ffi::OsStringExt>::from_wide(&[0xd800]);
        #[cfg(unix)]
        let foreign = <OsString as std::os::unix::ffi::OsStringExt>::from_vec(vec![0xff]);
        assert_eq!(windows_background_launch([foreign.clone()]), Ok(false));
        assert_eq!(
            windows_background_launch([foreign, "--AutoStart".into()]),
            Ok(true)
        );
    }
}
