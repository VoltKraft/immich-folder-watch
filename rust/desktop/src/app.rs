use crate::appearance::EditorUi as _;
use crate::autostart::Status as LoginStatus;
use crate::controller::{self, Action, Event, Running};
use crate::login_settings::{LoginAction, LoginChange, LoginSettings, PreviousLogin};
use crate::model::{
    AlbumSuggestion, DesktopText, Draft, ServerCheck, TrayStatus, check_summary, media_summary,
    permissions_state,
};
use crate::platform::{Command, Control, Desktop};
use desktop_lifecycle::{DesktopLifecycle, HostCommand, Shutdown, TrayAvailability, WindowIntent};
use eframe::egui::{self, Ui};
use serde_json::{Map, Value};
use std::collections::VecDeque;
use std::path::PathBuf;
use std::sync::mpsc::{Receiver, TryRecvError};
use std::time::{Duration, Instant};

#[cfg(target_os = "linux")]
mod session;

// Receiver has no peek operation. Keep the oldest command for the ordinary
// frame when an X11 close arrives before that command has been processed.
#[derive(Default)]
struct PendingCommand {
    command: Option<Command>,
    watcher_stopped: bool,
}

impl PendingCommand {
    #[cfg(any(windows, test))]
    fn activate_retained(
        &mut self,
        commands: &Receiver<Command>,
        lifecycle: &mut DesktopLifecycle,
    ) -> bool {
        // Never skip an older command, a held watcher completion, or the
        // menu and notification paths with their own focus and page rules.
        if self.watcher_stopped
            || lifecycle.window_intent() != WindowIntent::HiddenByUser
            || !self.pending(commands)
            || self.command != Some(Command::Open)
            || lifecycle.activate() != Some(HostCommand::ShowAndFocus)
        {
            return false;
        }
        self.command = None;
        true
    }

    fn pending(&mut self, commands: &Receiver<Command>) -> bool {
        self.command = self.command.or_else(|| commands.try_recv().ok());
        self.command.is_some()
    }

    fn next(&mut self, commands: &Receiver<Command>) -> Option<Command> {
        self.command.take().or_else(|| commands.try_recv().ok())
    }

    fn worker_event(
        &mut self,
        events: &Receiver<Event>,
        commands: &Receiver<Command>,
        restarting_watch: bool,
    ) -> Result<Event, TryRecvError> {
        let event = if self.watcher_stopped {
            Event::Finished(Ok(()))
        } else {
            events.try_recv()?
        };
        // Check the command queue *after* observing completion. Quit or a
        // second Restart can arrive while the final report is being read.
        // Keep the draining watcher in place until the commands run, even
        // if a Wayland close hands them to the hidden editor.
        self.watcher_stopped =
            restarting_watch && matches!(event, Event::Finished(Ok(()))) && self.pending(commands);
        if self.watcher_stopped {
            return Err(TryRecvError::Empty);
        }
        Ok(event)
    }

    fn next_for_frame(&mut self, commands: &Receiver<Command>, suspended: bool) -> Option<Command> {
        // A Wayland hide has already queued the native Close. The supervisor
        // must handle a subsequent activation after this surface is gone.
        if suspended {
            return None;
        }
        self.next(commands)
    }
}

#[test]
fn a_queued_quit_precedes_restart_even_across_a_wayland_close() {
    for close in [false, true] {
        let (control, commands) = Control::channel();
        let (send, events) = std::sync::mpsc::channel();
        let mut pending = PendingCommand::default();
        let mut lifecycle = DesktopLifecycle::new(false);
        send.send(Event::Transfer(None)).unwrap();
        if close {
            control.send(Command::Close).unwrap();
        }
        control.send(Command::RestartWorker).unwrap();
        control.send(Command::Quit).unwrap();
        send.send(Event::Finished(Ok(()))).unwrap();
        drop(send);
        assert!(matches!(
            pending.worker_event(&events, &commands, true),
            Ok(Event::Transfer(None))
        ));
        assert!(matches!(
            pending.worker_event(&events, &commands, true),
            Err(TryRecvError::Empty)
        ));
        assert!(pending.watcher_stopped);
        if close {
            assert_eq!(
                pending.next_for_frame(&commands, false),
                Some(Command::Close)
            );
            assert_eq!(pending.next_for_frame(&commands, true), None);
            assert!(matches!(
                pending.worker_event(&events, &commands, true),
                Err(TryRecvError::Empty)
            ));
        }
        assert_eq!(pending.next(&commands), Some(Command::RestartWorker));
        assert_eq!(pending.next(&commands), Some(Command::Quit));
        assert_eq!(lifecycle.request_quit(), Some(HostCommand::StopBackground));
        assert!(matches!(
            pending.worker_event(&events, &commands, true),
            Ok(Event::Finished(Ok(())))
        ));
        assert!(!permits_start(
            lifecycle.shutdown(),
            Action::Watch,
            Some(Action::Check)
        ));
        assert!(!pending.watcher_stopped);
        assert!(matches!(
            pending.worker_event(&events, &commands, true),
            Err(TryRecvError::Disconnected)
        ));
    }
}

#[test]
fn a_failed_watcher_or_an_uncontested_restart_finishes_immediately() {
    let (control, commands) = Control::channel();
    let (send, events) = std::sync::mpsc::channel();
    let mut pending = PendingCommand::default();
    send.send(Event::Finished(Ok(()))).unwrap();
    assert!(matches!(
        pending.worker_event(&events, &commands, true),
        Ok(Event::Finished(Ok(())))
    ));
    control.send(Command::Open).unwrap();
    send.send(Event::Finished(Err("failed".into()))).unwrap();
    assert!(
        matches!(pending.worker_event(&events, &commands, true), Ok(Event::Finished(Err(message))) if message == "failed")
    );
    assert_eq!(pending.next(&commands), Some(Command::Open));
}

#[test]
fn an_early_close_cannot_overtake_a_queued_open_or_quit() {
    let (send, commands) = std::sync::mpsc::sync_channel(2);
    let mut pending = PendingCommand::default();
    for first in [Command::Open, Command::Quit, Command::TrayStatusChanged] {
        send.send(first).unwrap();
        assert!(pending.pending(&commands));
        send.send(Command::Close).unwrap();
        assert!(pending.pending(&commands));
        assert_eq!(pending.next(&commands), Some(first));
        assert_eq!(pending.next(&commands), Some(Command::Close));
        assert!(!pending.pending(&commands));
        send.send(Command::Open).unwrap();
        assert_eq!(pending.next(&commands), Some(Command::Open));
        assert_eq!(pending.next(&commands), None);
    }
}

#[test]
fn a_closing_wayland_frame_leaves_activation_and_quit_for_the_supervisor() {
    for next in [Command::Open, Command::Quit] {
        let (control, commands) = Control::channel();
        let mut pending = PendingCommand::default();
        control.send(Command::Close).unwrap();
        control.send(next).unwrap();
        assert_eq!(
            pending.next_for_frame(&commands, false),
            Some(Command::Close)
        );
        // Neither the rest of the same frame nor a final redraw can take it.
        assert_eq!(pending.next_for_frame(&commands, true), None);
        assert_eq!(pending.next_for_frame(&commands, true), None);
        assert_eq!(pending.next(&commands), Some(next));
        assert_eq!(pending.next(&commands), None);
        // A retained X11 or Windows editor continues handling commands.
        control.send(next).unwrap();
        assert_eq!(pending.next_for_frame(&commands, false), Some(next));
    }
}

fn initial_window(
    background: bool,
    tray_available: bool,
    control: &Control,
) -> (DesktopLifecycle, bool) {
    // The tray can change asynchronously. Use one registration result for the
    // window, the worker's visibility hint and the decision to park the GUI.
    let mut lifecycle = DesktopLifecycle::new(background);
    lifecycle.tray_result(tray_available);
    let suspended = lifecycle.window_intent() == WindowIntent::BackgroundStartup;
    control.set_hidden(suspended);
    (lifecycle, suspended)
}

#[test]
fn background_launch_keeps_its_initial_visibility_across_an_immediate_tray_change() {
    for (available, intent) in [
        (true, WindowIntent::BackgroundStartup),
        (false, WindowIntent::Visible),
    ] {
        let (control, _commands) = Control::channel();
        let (mut lifecycle, suspended) = initial_window(true, available, &control);
        assert_eq!(lifecycle.window_intent(), intent);
        assert_eq!(suspended, available);
        assert_eq!(control.hidden(), suspended);
        assert_eq!(lifecycle.tray_result(!available), None);
        assert_eq!(lifecycle.window_intent(), intent);
        assert_eq!(control.hidden(), suspended);
        assert_eq!(lifecycle.activate(), Some(HostCommand::ShowAndFocus));
    }
}

#[test]
fn foreground_launch_is_visible_with_or_without_the_tray() {
    for available in [false, true] {
        let (control, _commands) = Control::channel();
        let (lifecycle, suspended) = initial_window(false, available, &control);
        assert_eq!(lifecycle.window_intent(), WindowIntent::Visible);
        assert!(!suspended && !control.hidden());
    }
}

fn can_hide_on_close(lifecycle: &DesktopLifecycle, recreate: bool, suspended: bool) -> bool {
    !recreate
        && !suspended
        && lifecycle.shutdown() == Shutdown::Running
        && lifecycle.tray() == TrayAvailability::Available
}

#[test]
fn retained_open_only_consumes_the_first_authorized_command() {
    let (control, commands) = Control::channel();
    let mut lifecycle = DesktopLifecycle::new(false);
    lifecycle.tray_result(true);
    let mut pending = PendingCommand::default();
    for earlier in [Command::Close, Command::RestartWorker, Command::Quit] {
        lifecycle.close_window();
        control.send(earlier).unwrap();
        control.send(Command::Open).unwrap();
        assert!(!pending.activate_retained(&commands, &mut lifecycle));
        assert_eq!(lifecycle.window_intent(), WindowIntent::HiddenByUser);
        assert_eq!(pending.next(&commands), Some(earlier));
        pending.watcher_stopped = true;
        assert!(!pending.activate_retained(&commands, &mut lifecycle));
        pending.watcher_stopped = false;
        if earlier == Command::Quit {
            lifecycle.request_quit();
            assert!(!pending.activate_retained(&commands, &mut lifecycle));
            assert_eq!(pending.next(&commands), Some(Command::Open));
        } else {
            assert!(pending.activate_retained(&commands, &mut lifecycle));
            assert_eq!(lifecycle.window_intent(), WindowIntent::Visible);
        }
        assert_eq!(pending.next(&commands), None);
    }
}

fn close_editor_window(
    ctx: &egui::Context,
    lifecycle: &mut DesktopLifecycle,
    recreate: bool,
    tray_available: bool,
) -> Option<HostCommand> {
    if lifecycle.shutdown() != Shutdown::Running {
        return None;
    }
    // The host can disappear while the command queue is full. Recheck
    // its actual registration before taking away the taskbar entry.
    lifecycle.tray_result(tray_available);
    if !recreate && lifecycle.tray() != TrayAvailability::Available {
        // A taskbar restore has no matching Open command. Keep the retained
        // editor logically visible so logs and Settings resume on restore.
        ctx.send_viewport_cmd(egui::ViewportCommand::Minimized(true));
        return None;
    }
    lifecycle.close_window()
}

#[test]
fn taskbar_restore_needs_no_activation_after_a_trayless_close() {
    use egui::{Context, RawInput, ViewportCommand as Window, ViewportId};

    let ctx = Context::default();
    let (control, _commands) = Control::channel();
    let (mut lifecycle, _) = initial_window(false, false, &control);
    let close = ctx.run_logic(&RawInput::default(), |ctx| {
        assert_eq!(close_editor_window(ctx, &mut lifecycle, false, false), None);
    });
    assert_eq!(
        close.viewport_commands[&ViewportId::ROOT],
        [Window::Minimized(true)]
    );
    assert_eq!(lifecycle.window_intent(), WindowIntent::Visible);
    assert_eq!(lifecycle.tray_result(true), None);
    assert_eq!(lifecycle.window_intent(), WindowIntent::Visible);
    assert_eq!(
        close_editor_window(&ctx, &mut lifecycle, false, true),
        Some(HostCommand::Hide)
    );
    assert_eq!(lifecycle.window_intent(), WindowIntent::HiddenByUser);
}

#[test]
fn a_lost_tray_update_cannot_hide_a_retained_editor_off_the_taskbar() {
    use egui::{Context, RawInput, ViewportCommand as Window, ViewportId};

    let (control, commands) = Control::channel();
    let (mut lifecycle, _) = initial_window(false, true, &control);
    for _ in 0..Control::CAPACITY {
        control.send(Command::Open).unwrap();
    }
    assert!(matches!(
        control.send(Command::TrayStatusChanged),
        Err(std::sync::mpsc::TrySendError::Full(_))
    ));
    assert_eq!(commands.try_iter().count(), Control::CAPACITY);
    let ctx = Context::default();
    let result = ctx.run_logic(&RawInput::default(), |ctx| {
        assert_eq!(close_editor_window(ctx, &mut lifecycle, false, false), None);
    });
    assert_eq!(
        result.viewport_commands[&ViewportId::ROOT],
        [Window::Minimized(true)]
    );
    assert_eq!(lifecycle.tray(), TrayAvailability::Unavailable);
    assert_eq!(lifecycle.window_intent(), WindowIntent::Visible);
    assert_eq!(
        close_editor_window(&ctx, &mut lifecycle, false, true),
        Some(HostCommand::Hide)
    );
}

#[test]
fn an_early_hide_requires_a_retained_editor_and_a_working_tray() {
    let mut lifecycle = DesktopLifecycle::new(false);
    assert!(!can_hide_on_close(&lifecycle, false, false));
    lifecycle.tray_result(true);
    assert!(can_hide_on_close(&lifecycle, false, false));
    assert!(!can_hide_on_close(&lifecycle, true, false));
    assert!(!can_hide_on_close(&lifecycle, false, true));
    lifecycle.tray_result(false);
    assert!(!can_hide_on_close(&lifecycle, false, false));
    lifecycle.tray_result(true);
    lifecycle.request_quit();
    assert!(!can_hide_on_close(&lifecycle, false, false));
}

// eframe also honors Close on logic-only passes for minimized or occluded
// windows. Let only a Wayland surface teardown or a completed Quit through.
fn intercept_native_close(ctx: &egui::Context, suspended: bool, shutdown: Shutdown) -> bool {
    if suspended || shutdown == Shutdown::Finished || !ctx.input(|i| i.viewport().close_requested())
    {
        return false;
    }
    ctx.send_viewport_cmd(egui::ViewportCommand::CancelClose);
    true
}

#[test]
fn logic_only_close_keeps_the_editor_alive_until_hide_or_quit_is_authorized() {
    use egui::{Context, RawInput, ViewportCommand as Window, ViewportEvent, ViewportId};

    let ctx = Context::default();
    let root = ViewportId::ROOT;
    for minimized in [true, false] {
        let mut input = RawInput::default();
        let viewport = input.viewports.get_mut(&root).unwrap();
        viewport.minimized = Some(minimized);
        viewport.occluded = Some(!minimized);
        viewport.events.push(ViewportEvent::Close);
        let mut lifecycle = DesktopLifecycle::new(false);
        let close = ctx.run_logic(&input, |ctx| {
            assert!(intercept_native_close(ctx, false, lifecycle.shutdown()));
            assert_eq!(
                close_editor_window(ctx, &mut lifecycle, true, false),
                Some(HostCommand::Hide)
            );
        });
        assert_eq!(close.viewport_commands[&root], [Window::CancelClose]);
        let teardown = ctx.run_logic(&input, |ctx| {
            assert!(!intercept_native_close(ctx, true, lifecycle.shutdown()));
        });
        assert!(teardown.viewport_commands.is_empty());

        assert_eq!(lifecycle.activate(), Some(HostCommand::ShowAndFocus));
        assert_eq!(lifecycle.request_quit(), Some(HostCommand::StopBackground));
        let draining = ctx.run_logic(&input, |ctx| {
            assert!(intercept_native_close(ctx, false, lifecycle.shutdown()));
            assert_eq!(close_editor_window(ctx, &mut lifecycle, false, false), None);
        });
        assert_eq!(draining.viewport_commands[&root], [Window::CancelClose]);
        assert_eq!(
            lifecycle.background_stopped(),
            Some(HostCommand::ExitEventLoop)
        );
        let finished = ctx.run_logic(&input, |ctx| {
            assert!(!intercept_native_close(ctx, false, lifecycle.shutdown()));
        });
        assert!(finished.viewport_commands.is_empty());
    }
}

fn version_label(label: &str, revision: Option<&str>) -> String {
    let version = env!("CARGO_PKG_VERSION");
    match revision {
        Some(id) if id.len() == 40 && id.bytes().all(|b| b.is_ascii_hexdigit()) => {
            format!("{label}: {version} ({})", &id[..12])
        }
        _ => format!("{label}: {version}"),
    }
}

#[test]
fn local_version_is_available_with_or_without_a_packaged_source_revision() {
    let version = env!("CARGO_PKG_VERSION");
    let revision = "1234567890abcdef1234567890abcdef12345678";
    assert_eq!(
        version_label("Version", Some(revision)),
        format!("Version: {version} (1234567890ab)")
    );
    for missing in [None, Some("dev")] {
        assert_eq!(
            version_label("Version", missing),
            format!("Version: {version}")
        );
    }
}

fn worker_indicator(ui: &mut Ui, worker: Option<(Action, bool)>, busy: bool) {
    // The first inventory may run for minutes. Transfers and the first report
    // wake the editor themselves, so the watcher needs no animation to poll.
    if let Some((Action::Watch, received_report)) = worker
        && !busy
    {
        let label = if received_report {
            "Monitoring active"
        } else {
            "Initial scan"
        };
        ui.strong_label(tr(ui, label));
    } else if worker.is_some() || busy {
        ui.spinner();
    }
}

#[test]
fn the_watcher_distinguishes_the_first_scan_from_active_monitoring_in_both_languages() {
    let ctx = egui::Context::default();
    for (german, initial, active) in [
        (false, "Initial scan", "Monitoring active"),
        (true, "Erster Scan", "Überwachung aktiv"),
    ] {
        for (received_report, expected) in [(false, initial), (true, active)] {
            let output = ctx.run_ui(Default::default(), |ui| {
                ui.data_mut(|d| d.insert_temp(egui::Id::unique("editor-german"), german));
                egui::CentralPanel::default().show(ui, |ui| {
                    worker_indicator(ui, Some((Action::Watch, received_report)), false);
                });
            });
            assert!(output.shapes.iter().any(|shape| matches!(
                &shape.shape, egui::Shape::Text(text) if text.galley.text() == expected
            )));
            output.drop_without_applying_deltas();
        }
    }
}

#[test]
fn idle_monitoring_stops_requesting_frames_after_a_transfer() {
    let ctx = egui::Context::default();
    let frame = |worker, busy| {
        let output = ctx.run_ui(Default::default(), |ui| {
            egui::CentralPanel::default().show(ui, |ui| worker_indicator(ui, worker, busy));
        });
        let delay = output.viewport_output[&egui::ViewportId::ROOT].repaint_delay;
        output.drop_without_applying_deltas();
        delay
    };
    // egui can request an extra frame after an animated widget disappears.
    let settles = |worker| (0..4).any(|_| frame(worker, false) == Duration::MAX);
    assert!(settles(None));
    for received_report in [false, true] {
        let watcher = Some((Action::Watch, received_report));
        assert!(settles(watcher));
        assert!(frame(watcher, true).is_zero());
        assert!(settles(watcher));
    }
    assert!(frame(Some((Action::Scan, false)), false).is_zero());
    assert!(settles(None));
}

#[derive(PartialEq, Eq, Clone, Copy)]
enum Page {
    Overview,
    Folders,
    Connection,
    Settings,
}
impl Page {
    fn title(self) -> &'static str {
        match self {
            Self::Overview => "Overview",
            Self::Folders => "Folders",
            Self::Connection => "Connection",
            Self::Settings => "Settings",
        }
    }
}

#[derive(Default)]
enum DotnetReturn {
    #[default]
    Idle,
    Prepared {
        directory: String,
        config_sha256: String,
    },
    Failed(String),
}

enum SyncError {
    Exit(DesktopText),
    File(String, Option<(u64, u64)>),
}

pub struct App {
    desktop: Desktop,
    #[cfg(target_os = "linux")]
    session: session::Session,
    pending_command: PendingCommand,
    lifecycle: DesktopLifecycle,
    recreate_on_hide: bool,
    pub(crate) suspended: bool,
    after_watch: Option<Action>,
    first_open: bool,
    paused: bool,
    restore_on_rejection: bool,
    watch_start_error: Option<&'static str>,
    apply_note: Option<(DesktopText, bool)>,
    worker: PathBuf,
    updates: Option<serde_json::Value>,
    update_check: Option<Running>,
    log_query: Option<Running>,
    log_reader: Option<Running>,
    retry_log_reader: Option<Instant>,
    log_unavailable: bool,
    update_error: Option<String>,
    notifications: crate::notifications::Notifications,
    profile: Option<controller::SelectedProfile>,
    page: Page,
    draft: Option<Draft>,
    dirty: bool,
    selected: Option<usize>,
    picker: Option<(
        Option<usize>,
        std::sync::mpsc::Receiver<crate::picker::Selection>,
    )>,
    #[cfg(target_os = "linux")]
    folder_labels: crate::picker::document_labels::FolderLabels,
    #[cfg(target_os = "linux")]
    manual_path_editor: Option<u64>,
    running: Option<Running>,
    inspection: Option<Running>,
    stopping: bool,
    close_prompt: bool,
    quit_after_work: bool,
    remove_prompt: bool,
    reload_prompt: bool,
    dotnet_return: DotnetReturn,
    return_prompt: bool,
    status: DesktopText,
    error: bool,
    key_display: KeyDisplay,
    graphics_notice: bool,
    saved_key_readers: controller::SavedKeyReaders,
    show_log: bool,
    access: PermissionCheck,
    reveal_check: bool,
    saved_url_check: Option<bool>,
    server_check: Option<ServerCheck>,
    pending: u64,
    last_tray_status: Option<TrayStatus>,
    transfer: Option<DesktopText>,
    active_transfer: Option<controller::LiveTransfer>,
    sync_error: Option<SyncError>,
    last_sync: Option<String>,
    autostart: Option<LoginSettings>,
    #[cfg(target_os = "linux")]
    portal_login_monitor: crate::autostart::portal::Monitor,
    autostart_request: Option<LoginRequest>,
    previous_login_prompt: Option<PreviousLogin>,
    log: VecDeque<DesktopText>,
    previous_log: Vec<String>,
}

struct LoginRequest {
    receive: std::sync::mpsc::Receiver<LoginSettings>,
    writing: std::sync::Arc<std::sync::atomic::AtomicBool>,
    settings_still_open: bool,
}

#[derive(Default)]
enum PermissionCheck {
    #[default]
    Unchecked,
    Checking(Action),
    Checked {
        report: Value,
        diagnostic: Option<String>,
    },
    Failed(String),
}

impl PermissionCheck {
    fn failed(&self) -> bool {
        match self {
            Self::Failed(_) => true,
            Self::Checked { report, diagnostic } => report["ok"] == false || diagnostic.is_some(),
            Self::Unchecked | Self::Checking(_) => false,
        }
    }
}

// A connection check reads a snapshot and never writes the saved settings.
// The preflight for Apply owns a different transition: it stops the original
// watcher only after verification, then applies the checked draft.
fn permits_start(shutdown: Shutdown, request: Action, inspection: Option<Action>) -> bool {
    shutdown == Shutdown::Running
        && inspection.is_none_or(|active| request == Action::Watch && active.is_connection_check())
}

fn paused_controls(
    ui: &mut Ui,
    ready: bool,
    shutdown: Shutdown,
    inspection: Option<Action>,
) -> [egui::Response; 2] {
    [
        (Action::Watch, "Start watching"),
        (Action::Scan, "Scan once"),
    ]
    .map(|(action, label)| {
        ui.available(
            ready && permits_start(shutdown, action, inspection),
            egui::Button::new(tr(ui, label)),
        )
    })
}

#[test]
fn paused_scan_button_waits_for_the_saved_check_but_watch_can_restart() {
    let ctx = egui::Context::default();
    for (inspection, expected) in [
        (Some(Action::Check), [true, false]),
        (None, [true, true]),
        (Some(Action::CheckBeforeApply), [false, false]),
    ] {
        let output = ctx.run_ui(Default::default(), |ui| {
            egui::CentralPanel::default().show(ui, |ui| {
                let buttons = paused_controls(ui, true, Shutdown::Running, inspection);
                assert_eq!(buttons.map(|button| button.enabled()), expected);
            });
        });
        output.drop_without_applying_deltas();
    }
}

#[test]
fn restarting_the_saved_watch_can_overlap_only_a_read_only_connection_check() {
    for check in [Action::Check, Action::CheckDraft] {
        assert!(permits_start(Shutdown::Running, Action::Watch, Some(check)));
        for request in [
            Action::Check,
            Action::CheckDraft,
            Action::Save,
            Action::Apply,
            Action::Scan,
        ] {
            assert!(!permits_start(Shutdown::Running, request, Some(check)));
        }
    }
    assert!(!permits_start(
        Shutdown::Running,
        Action::Watch,
        Some(Action::CheckBeforeApply)
    ));
    assert!(permits_start(Shutdown::Running, Action::Watch, None));
}

#[test]
fn quit_cannot_restart_a_stopped_watcher_while_an_independent_check_drains() {
    let mut lifecycle = DesktopLifecycle::new(false);
    let check = Some(Action::Check);
    assert!(permits_start(lifecycle.shutdown(), Action::Watch, check));
    assert_eq!(lifecycle.request_quit(), Some(HostCommand::StopBackground));
    assert!(!permits_start(lifecycle.shutdown(), Action::Watch, check));
    for request in [Action::Watch, Action::Scan, Action::Save, Action::Apply] {
        assert!(!permits_start(lifecycle.shutdown(), request, None));
    }
    assert_eq!(
        lifecycle.background_stopped(),
        Some(HostCommand::ExitEventLoop)
    );
    assert!(!permits_start(lifecycle.shutdown(), Action::Watch, None));
}

#[cfg(any(windows, test))]
fn balloon_page(sync_problem: bool, access: &PermissionCheck, apply_failed: bool) -> Option<Page> {
    // Explorer queues balloons but its click callback identifies only the tray icon.
    // A later notification must not replace the diagnosis in the running editor.
    if sync_problem {
        return Some(Page::Overview);
    }
    (access.failed() || apply_failed).then_some(Page::Connection)
}

#[cfg(test)]
#[test]
fn explorer_balloon_uses_the_current_diagnosis_when_notices_overlap() {
    let denied = PermissionCheck::Checked {
        report: serde_json::json!({"ok": false}),
        diagnostic: None,
    };
    assert!(matches!(
        balloon_page(true, &denied, false),
        Some(Page::Overview)
    ));
    assert!(matches!(
        balloon_page(false, &denied, false),
        Some(Page::Connection)
    ));
    assert!(matches!(
        balloon_page(false, &PermissionCheck::Unchecked, true),
        Some(Page::Connection)
    ));
    assert!(balloon_page(false, &PermissionCheck::Unchecked, false).is_none());
}

#[cfg(test)]
#[test]
fn only_a_current_failed_connection_check_offers_its_diagnosis() {
    let checked = |ok: bool, diagnostic: Option<String>| PermissionCheck::Checked {
        report: serde_json::json!({"ok": ok}),
        diagnostic,
    };
    assert!(!PermissionCheck::Unchecked.failed());
    assert!(!PermissionCheck::Checking(Action::CheckDraft).failed());
    assert!(!checked(true, None).failed());
    assert!(checked(true, Some("closed".into())).failed());
    assert!(checked(false, None).failed());
    assert!(PermissionCheck::Failed("unavailable".into()).failed());
}

#[derive(Default)]
enum KeyDisplay {
    #[default]
    Hidden,
    Replacement,
    Loading(controller::SavedKeyRequest),
    Saved(String),
    Failed,
}

#[test]
fn a_revealed_key_needs_a_masked_frame_before_a_native_hide() {
    assert!(KeyDisplay::Replacement.needs_masking());
    assert!(KeyDisplay::Saved("synthetic".into()).needs_masking());
    assert!(!KeyDisplay::Hidden.needs_masking());
    assert!(!KeyDisplay::Failed.needs_masking());
}

impl KeyDisplay {
    fn needs_masking(&self) -> bool {
        matches!(self, Self::Replacement | Self::Loading(_) | Self::Saved(_))
    }

    fn receive(&mut self) {
        let Self::Loading(result) = self else { return };
        *self = match result.result.try_recv() {
            Ok(Ok(key)) if !key.is_empty() => Self::Saved(key),
            Err(std::sync::mpsc::TryRecvError::Empty) => return,
            _ => Self::Failed,
        };
    }
}

impl App {
    pub fn new(
        ctx: egui::Context,
        worker: PathBuf,
        profile: Option<controller::SelectedProfile>,
        desktop: Desktop,
        background: bool,
    ) -> Self {
        let (lifecycle, suspended) = initial_window(
            background,
            desktop.primary.tray_available(),
            &desktop.control,
        );
        let mut app = Self {
            worker,
            updates: None,
            update_check: None,
            log_query: None,
            log_reader: None,
            retry_log_reader: None,
            log_unavailable: false,
            update_error: None,
            notifications: Default::default(),
            profile,
            page: Page::Overview,
            draft: None,
            dirty: false,
            selected: None,
            picker: None,
            #[cfg(target_os = "linux")]
            folder_labels: Default::default(),
            #[cfg(target_os = "linux")]
            manual_path_editor: None,
            running: None,
            inspection: None,
            #[cfg(target_os = "linux")]
            session: session::Session::new(desktop.control.clone()),
            desktop,
            pending_command: PendingCommand::default(),
            lifecycle,
            recreate_on_hide: false,
            suspended,
            after_watch: None,
            first_open: true,
            paused: false,
            restore_on_rejection: false,
            watch_start_error: None,
            apply_note: None,
            stopping: false,
            close_prompt: false,
            quit_after_work: false,
            remove_prompt: false,
            reload_prompt: false,
            dotnet_return: DotnetReturn::Idle,
            return_prompt: false,
            status: DesktopText::default(),
            error: false,
            key_display: KeyDisplay::Hidden,
            graphics_notice: false,
            saved_key_readers: Default::default(),
            show_log: false,
            access: PermissionCheck::Unchecked,
            reveal_check: false,
            saved_url_check: None,
            server_check: None,
            pending: 0,
            last_tray_status: None,
            transfer: None,
            active_transfer: None,
            sync_error: None,
            last_sync: None,
            autostart: None,
            #[cfg(target_os = "linux")]
            portal_login_monitor: Default::default(),
            autostart_request: None,
            previous_login_prompt: None,
            log: VecDeque::new(),
            previous_log: Vec::new(),
        };
        app.start(&ctx, Action::Describe);
        app.check_project_release();
        app
    }

    fn check_project_release(&mut self) {
        if self.update_check.is_none() && !self.quit_after_work {
            self.update_error = None;
            self.update_check = Some(controller::start(
                self.worker.clone(),
                None,
                Action::Updates,
                controller::Input::None,
                self.desktop.control.clone(),
            ));
        }
    }

    fn receive_queries(&mut self) {
        self.key_display.receive();
        if let Some(result) = controller::take_query(&mut self.update_check) {
            match result {
                Ok(report) => self.updates = Some(report),
                Err(error) => self.update_error = Some(error),
            }
        }
        let open_requested = self
            .log_query
            .as_ref()
            .is_some_and(|query| !query.stopping());
        if let Some(result) = controller::take_query(&mut self.log_query)
            && open_requested
            && !self.quit_after_work
        {
            match result {
                Ok(report) => self.open_logs(report),
                Err(error) => {
                    self.notice(error, true);
                    self.show_log = true;
                    self.log_unavailable = true;
                }
            }
        }
    }

    fn refresh_log_reader(&mut self, ctx: &egui::Context) {
        let visible = self.show_log
            && !self.quit_after_work
            && self.lifecycle.window_intent() == WindowIntent::Visible
            && !ctx.input(|input| input.viewport().minimized == Some(true));
        if !visible && let Some(reader) = &mut self.log_reader {
            reader.stop();
        }
        while let Some(reader) = &self.log_reader {
            let cancelled = reader.stopping();
            match reader.events.try_recv() {
                Ok(Event::Report(report)) => {
                    if visible && !cancelled {
                        self.read_saved_log(report);
                    }
                }
                Err(std::sync::mpsc::TryRecvError::Empty) => break,
                _ => {
                    self.log_reader = None;
                    if visible && !cancelled {
                        self.log_unavailable = true;
                        self.retry_log_reader = Some(Instant::now() + Duration::from_secs(2));
                    }
                }
            }
        }
        if visible && self.log_reader.is_none() {
            if let Some(delay) = self
                .retry_log_reader
                .and_then(|due| due.checked_duration_since(Instant::now()))
            {
                ctx.request_repaint_after(delay);
            } else {
                self.retry_log_reader = None;
                self.log_reader = Some(controller::start(
                    self.worker.clone(),
                    self.profile.clone(),
                    Action::FollowLogs,
                    controller::Input::None,
                    self.desktop.control.clone(),
                ));
            }
        }
    }

    fn start(&mut self, _ctx: &egui::Context, action: Action) {
        let inspect_while_watching =
            matches!(action, Action::Apply | Action::Check | Action::CheckDraft)
                && self.watching()
                && !self.stopping;
        if !permits_start(
            self.lifecycle.shutdown(),
            action,
            self.inspection.as_ref().map(|r| r.action),
        ) || (self.running.is_some() && !inspect_while_watching)
        {
            return;
        }
        #[cfg(target_os = "linux")]
        if action == Action::Watch && self.session.defer_watch() {
            return;
        }
        if matches!(
            action,
            Action::Watch | Action::Scan | Action::Save | Action::Apply
        ) && matches!(self.dotnet_return, DotnetReturn::Prepared { .. })
        {
            self.dotnet_return = DotnetReturn::Idle;
        }
        if matches!(action, Action::Describe | Action::Save | Action::Apply) {
            self.key_display = KeyDisplay::Hidden;
        }
        if action == Action::Apply {
            self.invalidate_access();
        }
        let payload = if matches!(action, Action::Save | Action::Apply | Action::CheckDraft) {
            let Some(draft) = &self.draft else {
                return;
            };
            let payload = if action == Action::CheckDraft {
                draft.connection_payload()
            } else {
                draft.save_payload()
            };
            match payload {
                Ok(value) => controller::Input::Draft(value),
                Err(e) => {
                    if action.is_connection_check() {
                        self.access = PermissionCheck::Failed(e.into());
                        return;
                    }
                    self.apply_note = Some((e.into(), true));
                    self.notice(e.into(), true);
                    return;
                }
            }
        } else if matches!(
            action,
            Action::Watch | Action::Scan | Action::Check | Action::ExportForDotnet
        ) {
            let Some(revision) = self
                .draft
                .as_ref()
                .and_then(|d| d.document["revision"].as_str())
            else {
                self.notice(
                    "Reload the saved profile to use these settings.".into(),
                    true,
                );
                return;
            };
            controller::Input::SavedRevision(revision.to_owned())
        } else {
            controller::Input::None
        };
        if action.is_connection_check() {
            self.access = PermissionCheck::Checking(action);
        } else {
            self.status = match action {
                Action::Describe => "Opening profile…",
                Action::Updates | Action::Logs | Action::FollowLogs => {
                    unreachable!("independent desktop query")
                }
                Action::Save => "Saving configuration…",
                Action::Apply | Action::CheckBeforeApply => {
                    "Checking access and applying configuration…"
                }
                Action::CheckDraft | Action::Check => unreachable!(),
                Action::Scan => "Scanning watched folders…",
                Action::ExportForDotnet => "Running final scan and preparing the return copy…",
                Action::Watch => "Watching folders…",
            }
            .into();
            self.error = false;
        }
        self.stopping = false;
        let request = if inspect_while_watching && action == Action::Apply {
            Action::CheckBeforeApply
        } else {
            action
        };
        let process = controller::start(
            self.worker.clone(),
            self.profile.clone(),
            request,
            payload,
            self.desktop.control.clone(),
        );
        if inspect_while_watching {
            self.inspection = Some(process);
            if request == Action::CheckBeforeApply {
                self.apply_note = Some((self.status.clone(), false));
            }
        } else {
            self.running = Some(process);
        }
    }
    pub(crate) fn notice(&mut self, text: String, error: bool) {
        self.show_notice(DesktopText::message(text), error);
    }
    fn show_notice(&mut self, text: DesktopText, error: bool) {
        self.error = error;
        self.status = text.clone();
        self.push_log(text);
    }
    fn watching(&self) -> bool {
        self.running
            .as_ref()
            .is_some_and(|r| r.action == Action::Watch)
    }
    fn can_edit(&self) -> bool {
        !self.stopping
            && self.picker.is_none()
            && self.draft.is_some()
            && self
                .running
                .iter()
                .chain(&self.inspection)
                .all(|run| run.action == Action::Watch || run.action.is_connection_check())
    }
    fn add_log(&mut self, text: String) {
        self.push_log(DesktopText::message(text));
    }
    fn push_log(&mut self, mut text: DesktopText) {
        text.limit_log_entry();
        if self.log.len() == 500 {
            self.log.pop_front();
        }
        self.log.push_back(text);
    }
    fn query_autostart(&mut self, action: LoginAction) {
        if self.quit_after_work || self.autostart_request.is_some() {
            return;
        }
        let Some(profile) = self.profile.clone() else {
            return;
        };
        if matches!(action, LoginAction::Set(true)) {
            self.dotnet_return = DotnetReturn::Idle;
        }
        let (send, receive) = std::sync::mpsc::channel();
        let wake = self.desktop.control.clone();
        let (writing, change) = LoginChange::track(&action, wake.clone());
        self.autostart_request = Some(LoginRequest {
            receive,
            writing,
            settings_still_open: true,
        });
        let worker = self.worker.clone();
        std::thread::spawn(move || {
            let result = LoginSettings::run(&worker, &profile, action, change);
            let _ = send.send(result);
            wake.notify();
        });
    }
    fn leave_login_settings(&mut self) {
        self.autostart = None;
        self.previous_login_prompt = None;
        // An approved mutation finishes even if the user leaves this page.
        // The next visit observes the files again after that operation ends.
        if let Some(request) = &mut self.autostart_request {
            request.settings_still_open = false;
        }
    }
    fn receive(&mut self, ctx: &egui::Context) {
        #[cfg(target_os = "linux")]
        self.receive_session(ctx);
        self.receive_queries();
        self.refresh_log_reader(ctx);
        while let Some(check) = self.inspection.as_ref() {
            let action = check.action;
            let result = match check.events.try_recv() {
                Ok(Event::Finished(result)) => result,
                Ok(Event::Report(value)) => {
                    self.report(ctx, action, value);
                    continue;
                }
                Ok(_) => continue,
                Err(TryRecvError::Empty) => break,
                Err(TryRecvError::Disconnected) => {
                    Err("The worker controller exited unexpectedly".into())
                }
            };
            self.inspection = None;
            if self.quit_after_work {
                break;
            }
            if action.is_connection_check() {
                self.finish_connection_check(result);
                continue;
            }
            match result {
                Ok(()) if self.watching() && !self.stopping => {
                    self.after_watch = Some(Action::Apply);
                    self.stop();
                }
                Ok(()) => {
                    self.apply_note = Some((
                        "Monitoring changed during the check. Apply the draft again.".into(),
                        true,
                    ));
                }
                Err(error) => {
                    self.apply_note = Some((DesktopText::message(error.clone()), true));
                    self.notice(error, true);
                }
            }
        }
        if let Some(request) = &self.autostart_request {
            match request.receive.try_recv() {
                Ok(value) => {
                    #[cfg(target_os = "linux")]
                    if request.settings_still_open
                        && let Some(monitor) = value.portal_monitor
                    {
                        self.portal_login_monitor = monitor;
                    }
                    self.autostart = request.settings_still_open.then_some(value);
                    self.autostart_request = None;
                }
                Err(std::sync::mpsc::TryRecvError::Disconnected) => {
                    self.autostart = request.settings_still_open.then(|| {
                        LoginSettings::failed("Startup integration closed unexpectedly".into())
                    });
                    self.autostart_request = None;
                }
                Err(std::sync::mpsc::TryRecvError::Empty) => {}
            }
        }
        if let Some((index, selection)) = &self.picker {
            match selection.try_recv() {
                Ok(result) => {
                    let index = *index;
                    self.picker = None;
                    match result {
                        Ok(Some(path)) => {
                            if let (Some(draft), Some(index)) = (&mut self.draft, index) {
                                let prior_scope = draft.permission_scope();
                                draft.set_picked_path(index, path);
                                if prior_scope != draft.permission_scope() {
                                    self.invalidate_access();
                                }
                                #[cfg(target_os = "linux")]
                                {
                                    self.folder_labels = Default::default();
                                    self.manual_path_editor = None;
                                }
                                self.dirty = true;
                            }
                        }
                        Ok(None) => {}
                        Err(e) => self.notice(format!("Could not select a folder ({e})"), true),
                    }
                }
                Err(std::sync::mpsc::TryRecvError::Disconnected) => {
                    self.picker = None;
                    self.notice("Folder chooser closed unexpectedly".into(), true);
                }
                Err(std::sync::mpsc::TryRecvError::Empty) => {}
            }
        }
        while let Some(running) = self.running.as_mut() {
            let action = running.action;
            let restarting = action == Action::Watch && self.after_watch == Some(Action::Watch);
            match self.pending_command.worker_event(
                &running.events,
                &self.desktop.commands,
                restarting,
            ) {
                Ok(Event::Reachable(online, check)) => {
                    self.saved_url_check = Some(online);
                    self.server_check = check;
                }
                Ok(Event::CheckedAgain(latest)) => {
                    self.server_check = latest.lock().expect("pending connection check").take();
                }
                Ok(Event::Transfer(active)) => self.active_transfer = active,
                Ok(Event::Report(value)) => {
                    running.received_report = true;
                    self.report(ctx, action, value);
                }
                Ok(Event::Finished(result)) => {
                    self.finished(ctx, action, result);
                }
                Err(std::sync::mpsc::TryRecvError::Empty) => break,
                Err(std::sync::mpsc::TryRecvError::Disconnected) => {
                    self.finished(
                        ctx,
                        action,
                        Err("The worker controller exited unexpectedly".into()),
                    );
                    break;
                }
            }
        }
        #[cfg(target_os = "linux")]
        if self.running.is_none() {
            self.session.drained();
        }
        if self.quit_after_work && self.workers_idle() {
            let command = self.lifecycle.background_stopped();
            self.host(ctx, command);
        }
        self.update_tray();
    }

    fn workers_idle(&self) -> bool {
        self.running.is_none()
            && !self
                .autostart_request
                .as_ref()
                .is_some_and(|request| request.writing.load(std::sync::atomic::Ordering::Acquire))
            && self.inspection.is_none()
            && self.update_check.is_none()
            && self.log_query.is_none()
            && self.log_reader.is_none()
            && self.saved_key_readers.is_idle()
    }

    fn update_tray(&mut self) {
        let checking = self
            .running
            .iter()
            .chain(&self.inspection)
            .any(|run| run.action == Action::Check);
        let pending = self
            .active_transfer
            .as_ref()
            .map_or(self.pending, |transfer| transfer.total - transfer.processed);
        let status = TrayStatus::new(
            self.german(),
            self.saved_url_check,
            checking,
            self.last_sync.as_deref(),
            pending,
        );
        if self.last_tray_status != Some(status) {
            self.desktop.primary.set_german(status.german);
            self.desktop.primary.set_tooltip(status.text());
            self.last_tray_status = Some(status);
        }
    }
    fn finished(&mut self, ctx: &egui::Context, action: Action, result: Result<(), String>) {
        let received_report = self.running.take().is_some_and(|run| run.received_report);
        if action == Action::Scan {
            self.notifications
                .finish_scan(result.is_ok(), self.german(), &self.desktop.primary);
        }
        self.active_transfer = None;
        if matches!(action, Action::Watch | Action::Scan) {
            self.pending = 0;
        }
        self.stopping = false;
        if action.is_connection_check() {
            self.finish_connection_check(result);
            return;
        }
        let after_watch = if action == Action::Watch {
            self.after_watch.take()
        } else {
            None
        };
        if action == Action::Describe && result.is_err() && self.suspended && !self.quit_after_work
        {
            let command = self.lifecycle.activate();
            self.host(ctx, command);
        }
        let first_open =
            action == Action::Describe && result.is_ok() && std::mem::take(&mut self.first_open);
        let restore = action == Action::Apply && std::mem::take(&mut self.restore_on_rejection);
        match result {
            Err(error) => {
                let german = self.german();
                let context = if action == Action::Watch {
                    self.watch_start_error.take()
                } else {
                    None
                };
                let message = DesktopText::diagnostic(error, context);
                if action == Action::ExportForDotnet || after_watch == Some(Action::ExportForDotnet)
                {
                    self.dotnet_return = DotnetReturn::Failed(message.source.clone());
                    self.autostart = None;
                }
                match action {
                    Action::Watch | Action::Scan => {
                        if context.is_some() {
                            self.apply_note = Some((message.clone(), true));
                        }
                        // A failed one-shot scan can publish the specific file error before
                        // exiting with a generic process diagnostic. Keep that report.
                        if action != Action::Scan || !received_report || self.sync_error.is_none() {
                            self.sync_error = Some(SyncError::Exit(message.clone()));
                        }
                        if action == Action::Watch {
                            self.notifications
                                .watch(true, german, &self.desktop.primary);
                        }
                    }
                    Action::Apply => {
                        self.apply_note = Some((message.clone(), true));
                    }
                    _ => {}
                }
                self.show_notice(message, true);
                if restore && !self.quit_after_work {
                    // The draft retains the revision of the previous saved settings.
                    // The new writer checks that revision before starting a scan.
                    self.watch_start_error =
                        Some("Monitoring could not resume with the previous settings.");
                    self.start(ctx, Action::Watch);
                }
            }
            Ok(()) if !self.quit_after_work => match action {
                Action::Watch => {
                    self.watch_start_error = None;
                    if let Some(next) = after_watch {
                        self.restore_on_rejection = next == Action::Apply;
                        self.start(ctx, next);
                    } else {
                        self.notice("Watching stopped".into(), false);
                    }
                }
                Action::Describe if first_open && !self.paused && self.configured() => {
                    self.start(ctx, Action::Watch);
                    self.start(ctx, Action::Check);
                }
                Action::Apply if !self.dirty && !self.paused && self.configured() => {
                    self.watch_start_error =
                        Some("Settings were saved, but monitoring could not start.");
                    self.start(ctx, Action::Watch);
                }
                _ => {}
            },
            Ok(()) => {}
        }
    }
    fn german(&self) -> bool {
        let choice = self
            .draft
            .as_ref()
            .and_then(|d| d.document.get("localization"))
            .and_then(|v| v["language"].as_str());
        match crate::language::preference(choice.unwrap_or_default()) {
            "de" => true,
            "en" => false,
            _ => crate::language::system_german(),
        }
    }
    fn invalidate_access(&mut self) {
        self.access = PermissionCheck::Unchecked;
        if let Some((message, _)) = self.apply_note.take()
            && self.status.source == message.source
        {
            self.status = DesktopText::default();
            self.error = false;
        }
    }
    fn finish_connection_check(&mut self, result: Result<(), String>) {
        let Err(message) = result else { return };
        let notify = match &mut self.access {
            PermissionCheck::Unchecked => return,
            PermissionCheck::Checked { report, diagnostic } => {
                *diagnostic = Some(message.clone());
                report["ok"] == true
            }
            _ => {
                self.access = PermissionCheck::Failed(message.clone());
                true
            }
        };
        if notify {
            self.notifications
                .access_failed(self.german(), &self.desktop.primary);
        }
        self.add_log(message);
    }
    fn report(&mut self, ctx: &egui::Context, action: Action, mut report: Value) {
        let german = self.german();
        match action {
            Action::ExportForDotnet => {
                let receipt = &report["dotnetExport"];
                let expected = self
                    .draft
                    .as_ref()
                    .and_then(|d| d.document["revision"].as_str());
                if let Some(directory) = receipt["directory"]
                    .as_str()
                    .filter(|s| std::path::Path::new(s).is_absolute())
                    && let Some(digest) = receipt["configSha256"].as_str()
                    && Some(digest) == expected
                {
                    self.last_sync = receipt["lastSuccessfulSync"].as_str().map(str::to_owned);
                    self.dotnet_return = DotnetReturn::Prepared {
                        directory: directory.to_owned(),
                        config_sha256: digest.to_owned(),
                    };
                    self.notice("Verified copy for .NET".into(), false);
                } else {
                    let reason = "The worker did not report a verified export directory.";
                    self.dotnet_return = DotnetReturn::Failed(reason.into());
                    self.notice(reason.into(), true);
                }
            }
            Action::CheckBeforeApply => {
                if report["ok"] == false {
                    self.notifications
                        .access_failed(german, &self.desktop.primary);
                }
                self.access = PermissionCheck::Checked {
                    report,
                    diagnostic: None,
                };
            }
            Action::Updates | Action::Logs | Action::FollowLogs => {
                unreachable!("independent desktop query")
            }
            Action::Apply if report["accessCheck"]["ok"] == false => {
                self.notifications
                    .access_failed(german, &self.desktop.primary);
                self.access = PermissionCheck::Checked {
                    report: report["accessCheck"].take(),
                    diagnostic: None,
                };
            }
            Action::Describe | Action::Save | Action::Apply => {
                let check = report
                    .as_object_mut()
                    .and_then(|object| object.remove("accessCheck"));
                match Draft::read(report) {
                    Ok(draft) => {
                        if let DotnetReturn::Prepared { config_sha256, .. } = &self.dotnet_return
                            && draft.document["revision"].as_str() != Some(config_sha256.as_str())
                        {
                            self.dotnet_return = DotnetReturn::Idle;
                        }
                        let previous = self.draft.as_ref();
                        let retained = self
                            .selected
                            .and_then(|i| draft.matching_source(previous?, i));
                        let action_target = |index| draft.matching_action_source(previous?, index);
                        // Pending user actions belong only to their original folder.
                        // The visible selection can fall back to a neighboring row.
                        if self.remove_prompt {
                            self.remove_prompt = self.selected.and_then(action_target).is_some();
                        }
                        if let Some((index, _)) = &mut self.picker {
                            *index = index.and_then(action_target);
                        }
                        self.selected = retained.or_else(|| draft.nearest_source(self.selected));
                        self.last_sync = draft
                            .document
                            .get("lastSuccessfulSync")
                            .and_then(Value::as_str)
                            .map(str::to_owned);
                        if action == Action::Describe
                            && !self.show_log
                            && let Some(lines) =
                                draft.document.get("activity").and_then(Value::as_array)
                        {
                            self.previous_log = lines
                                .iter()
                                .filter_map(Value::as_str)
                                .map(str::to_owned)
                                .collect();
                        }
                        let message = match action {
                            Action::Describe => "Profile opened",
                            Action::Apply
                                if check
                                    .as_ref()
                                    .is_some_and(|c| permissions_state(c) == "Warning") =>
                            {
                                "Configuration applied with permission warnings"
                            }
                            Action::Apply => "Connection verified and configuration applied",
                            _ => "Configuration saved",
                        };
                        self.apply_note =
                            (action == Action::Apply).then(|| (message.into(), false));
                        if previous.is_some_and(|old| {
                            old.document["revision"] != draft.document["revision"]
                        }) {
                            self.sync_error = None;
                            self.transfer = None;
                        }
                        self.draft = Some(draft);
                        #[cfg(target_os = "linux")]
                        {
                            self.folder_labels = Default::default();
                            self.manual_path_editor = None;
                        }
                        self.key_display = KeyDisplay::Hidden;
                        // A previous replacement may now be saved. Undo must not bring it
                        // into the fresh draft after Save, Apply or a profile reload.
                        egui::TextEdit::store_state(
                            ctx,
                            egui::Id::unique("credential-field"),
                            Default::default(),
                        );
                        self.access = check.map_or(PermissionCheck::Unchecked, |report| {
                            PermissionCheck::Checked {
                                report,
                                diagnostic: None,
                            }
                        });
                        self.saved_url_check = (action == Action::Apply).then_some(true);
                        self.server_check = None;
                        self.dirty = false;
                        self.notice(message.into(), false);
                    }
                    Err(e) => self.notice(e.into(), true),
                }
            }
            Action::Check | Action::CheckDraft => {
                if action == Action::Check {
                    self.saved_url_check = Some(report["url"] == "Passed");
                    self.server_check = None;
                }
                if !matches!(self.access, PermissionCheck::Checking(_)) {
                    return;
                }
                let ok = report["ok"] == true;
                if let Some(permissions) = report["permissions"].as_array() {
                    for permission in permissions {
                        if let (Some(name), Some(state)) =
                            (permission["name"].as_str(), permission["state"].as_str())
                        {
                            self.push_log(DesktopText::permission(name, state));
                        }
                    }
                }
                if !ok {
                    self.notifications
                        .access_failed(german, &self.desktop.primary);
                }
                self.add_log(check_summary(&report).into());
                self.access = PermissionCheck::Checked {
                    report,
                    diagnostic: None,
                };
            }
            Action::Scan | Action::Watch => {
                self.watch_start_error = None;
                self.pending = report["pending"].as_u64().unwrap_or_default();
                if let Some(stamp) = report["lastSuccessfulSync"].as_str() {
                    self.last_sync = Some(stamp.into());
                }
                self.sync_error = report["syncError"].as_str().map(|error| {
                    let counts = report["operation"]["processed"]
                        .as_u64()
                        .zip(report["operation"]["total"].as_u64());
                    SyncError::File(error.to_owned(), counts)
                });
                let summary = media_summary(&report);
                if let Some(errors) = report["errors"].as_array() {
                    for message in errors.iter().filter_map(Value::as_str) {
                        self.add_log(message.into());
                    }
                }
                match (action, summary.watch_failed) {
                    (Action::Watch, Some(failed)) => {
                        self.notifications
                            .watch(failed, german, &self.desktop.primary)
                    }
                    (Action::Scan, failed) => self.notifications.scan_report(failed, self.pending),
                    _ => {}
                }
                if let Some(entry) = summary.log {
                    self.push_log(entry);
                }
                self.error = summary.watch_failed != Some(false);
                self.transfer = Some(summary.text.clone());
                self.status = summary.text;
            }
        }
    }
    fn stop(&mut self) {
        if let Some(running) = self.running.as_mut() {
            running.stop();
            self.stopping = true;
            self.status = "Waiting for the current scan to finish…".into();
        }
    }
    fn reload_saved_profile(&mut self, ctx: &egui::Context) {
        self.dotnet_return = DotnetReturn::Idle;
        self.key_display = KeyDisplay::Hidden;
        if self.watching() {
            self.paused = true;
            self.after_watch = Some(Action::Describe);
            self.stop();
        } else {
            self.start(ctx, Action::Describe);
        }
    }
    fn configured(&self) -> bool {
        self.draft.as_ref().is_some_and(|d| {
            d.document.get("hasApiKey").and_then(Value::as_bool) == Some(true)
                && !d.sources().is_empty()
        })
    }
    pub(crate) fn mapped(
        &mut self,
        cc: &eframe::CreationContext<'_>,
        wayland: bool,
        #[cfg(windows)] activation: crate::graphics::Activation,
    ) {
        self.recreate_on_hide = wayland;
        crate::window::attach(
            &mut self.desktop,
            cc,
            #[cfg(windows)]
            Some(activation),
        );
    }
    #[cfg(windows)]
    pub(crate) fn activate_retained(&mut self) -> bool {
        if !self.suspended
            && !self.recreate_on_hide
            && self
                .pending_command
                .activate_retained(&self.desktop.commands, &mut self.lifecycle)
        {
            self.desktop.control.set_hidden(false);
            return true;
        }
        false
    }

    pub(crate) fn hide_on_native_close(&mut self, ctx: &egui::Context) -> bool {
        if !can_hide_on_close(&self.lifecycle, self.recreate_on_hide, self.suspended)
            || !self.desktop.primary.tray_available()
            || self.pending_command.pending(&self.desktop.commands)
            // Let the ordinary frame mask the key before hiding a retained HWND.
            || (cfg!(windows) && self.key_display.needs_masking())
        {
            return false;
        }
        if cfg!(windows) {
            // The caller hides the HWND immediately. A deferred Visible(false)
            // would also wake the renderer after that hide.
            self.leave_editor();
            if close_editor_window(
                ctx,
                &mut self.lifecycle,
                false,
                self.desktop.primary.tray_available(),
            ) == Some(HostCommand::Hide)
            {
                self.desktop.control.set_hidden(true);
                return true;
            }
            return false;
        }
        self.command(ctx, Command::Close);
        self.lifecycle.window_intent() == WindowIntent::HiddenByUser
    }
    fn leave_editor(&mut self) {
        self.leave_login_settings();
        self.key_display = KeyDisplay::Hidden;
        if let Some(query) = &mut self.log_query {
            query.stop();
        }
        if let Some(reader) = &mut self.log_reader {
            reader.stop();
        }
    }
    pub(crate) fn graphics_lost(&mut self, repeated: bool, closed: bool) -> bool {
        if closed {
            self.lifecycle.close_window();
            self.leave_editor();
        } else {
            self.key_display = KeyDisplay::Hidden;
        }
        // A lost surface must never undo a close or interrupt a worker shutdown.
        // On repeated failure keep the profile alive for the next explicit Open.
        self.suspended = repeated
            || self.lifecycle.shutdown() != Shutdown::Running
            || self.lifecycle.window_intent() == desktop_lifecycle::WindowIntent::HiddenByUser;
        self.graphics_notice = true;
        self.add_log("Graphics device lost".into());
        !self.suspended
    }

    /// There is no window left to confirm Quit or service a pending restart.
    /// Keep the profile reservation and drain the bounded worker channels
    /// before the caller returns the original window error.
    pub(crate) fn drain_after_window_failure(&mut self, ctx: &egui::Context) {
        self.suspended = true;
        self.after_watch = None;
        let command = self.lifecycle.request_quit();
        self.host(ctx, command);
        while self.lifecycle.shutdown() != Shutdown::Finished {
            self.receive(ctx);
            if self.lifecycle.shutdown() != Shutdown::Finished {
                // A disconnected controller may have exited without a wake.
                std::thread::park_timeout(Duration::from_millis(100));
            }
        }
    }

    pub(crate) fn wait_hidden(&mut self, ctx: &egui::Context) -> bool {
        while self.suspended && self.lifecycle.shutdown() != Shutdown::Finished {
            self.receive(ctx);
            while self.suspended
                && let Some(command) = self.pending_command.next(&self.desktop.commands)
            {
                self.command(ctx, command);
            }
            if self.suspended
                && self.lifecycle.shutdown() != Shutdown::Finished
                && !self.pending_command.watcher_stopped
            {
                std::thread::park();
            }
        }
        self.lifecycle.shutdown() != Shutdown::Finished
    }
    fn show_editor(&mut self, ctx: &egui::Context, _from_menu: bool) {
        use egui::ViewportCommand as Window;
        self.desktop.control.set_hidden(false);
        if self.suspended {
            self.suspended = false;
            return;
        }
        // Keep visibility ordered with any earlier Hide in this pass.
        ctx.send_viewport_cmd(Window::Visible(true));
        ctx.send_viewport_cmd(Window::Minimized(false));
        #[cfg(windows)]
        if _from_menu {
            self.desktop.primary.restore_from_menu();
            return;
        }
        ctx.send_viewport_cmd(Window::Focus);
    }

    fn host(&mut self, ctx: &egui::Context, command: Option<HostCommand>) {
        use egui::ViewportCommand as Window;
        match command {
            Some(HostCommand::ShowAndFocus) => self.show_editor(ctx, false),
            Some(HostCommand::Hide) => {
                self.desktop.control.set_hidden(true);
                if self.recreate_on_hide {
                    self.suspended = true;
                    ctx.send_viewport_cmd(Window::Close);
                } else {
                    ctx.send_viewport_cmd(Window::Visible(false));
                }
            }
            Some(HostCommand::StopBackground) => {
                self.key_display = KeyDisplay::Hidden;
                self.quit_after_work = true;
                if let Some(query) = &mut self.log_query {
                    query.stop();
                }
                if let Some(reader) = &mut self.log_reader {
                    reader.stop();
                }
                if self.running.is_some() {
                    self.stop();
                } else if self.workers_idle() {
                    let next = self.lifecycle.background_stopped();
                    self.host(ctx, next);
                }
            }
            Some(HostCommand::ExitEventLoop) if !self.suspended => {
                ctx.send_viewport_cmd(Window::Close);
            }
            Some(HostCommand::ExitEventLoop) | None => {}
        }
    }
    fn open_notification(&mut self, page: Option<Page>) -> Option<HostCommand> {
        if let Some(page) = page {
            self.leave_login_settings();
            self.page = page;
            self.key_display = KeyDisplay::Hidden;
            self.show_log = false;
        }
        self.lifecycle.activate()
    }

    fn command(&mut self, ctx: &egui::Context, intent: Command) {
        let action = match intent {
            Command::Open => self.lifecycle.activate(),
            #[cfg(windows)]
            Command::OpenMenu => {
                if self.lifecycle.activate() == Some(HostCommand::ShowAndFocus) {
                    self.show_editor(ctx, true);
                }
                return;
            }
            #[cfg(target_os = "linux")]
            Command::OpenOverview => self.open_notification(Some(Page::Overview)),
            #[cfg(target_os = "linux")]
            Command::OpenConnection => self.open_notification(Some(Page::Connection)),
            #[cfg(windows)]
            Command::OpenBalloon => self.open_notification(balloon_page(
                self.sync_error.is_some(),
                &self.access,
                self.apply_note.as_ref().is_some_and(|(_, failed)| *failed),
            )),
            Command::Close => {
                if self.lifecycle.shutdown() == Shutdown::Running {
                    self.leave_editor();
                }
                close_editor_window(
                    ctx,
                    &mut self.lifecycle,
                    self.recreate_on_hide,
                    self.desktop.primary.tray_available(),
                )
            }
            Command::Quit if self.dirty => {
                self.key_display = KeyDisplay::Hidden;
                self.close_prompt = true;
                self.lifecycle.activate()
            }
            Command::Quit => self.lifecycle.request_quit(),
            Command::TrayStatusChanged => self
                .lifecycle
                .tray_result(self.desktop.primary.tray_available()),
            Command::RestartWorker => {
                if self.quit_after_work {
                    return;
                }
                if self
                    .running
                    .as_ref()
                    .is_some_and(|r| r.action == Action::Watch)
                {
                    if self.stopping
                        || !permits_start(
                            self.lifecycle.shutdown(),
                            Action::Watch,
                            self.inspection.as_ref().map(|r| r.action),
                        )
                    {
                        return;
                    }
                    self.after_watch = Some(Action::Watch);
                    self.stop();
                } else if self.running.is_none() && self.configured() && !self.dirty {
                    self.paused = false;
                    self.start(ctx, Action::Watch);
                } else {
                    self.notice(
                        "Save a configured profile before starting the worker".into(),
                        true,
                    );
                }
                None
            }
        };
        self.host(ctx, action);
    }
    fn sync_error_text<'a>(&self, error: &'a str) -> std::borrow::Cow<'a, str> {
        if let Some(message) = crate::language::missing_album_guidance(self.german(), error) {
            return message;
        }
        #[cfg(target_os = "linux")]
        let display = self.folder_labels.sync_error(
            error,
            self.draft
                .iter()
                .flat_map(Draft::sources)
                .filter_map(|source| source["path"].as_str()),
        );
        #[cfg(windows)]
        let display = error.into();
        crate::language::file_error_guidance(self.german(), display)
    }

    fn overview(&mut self, ui: &mut Ui, german: bool) {
        let Some(draft) = &self.draft else {
            if self.running.is_none() && ui.button(tr(ui, "Open profile again")).clicked() {
                self.start(ui.ctx(), Action::Describe);
            }
            return;
        };
        let (server, count) = draft.saved_overview();
        if self.dirty {
            ui.label(tr(
                ui,
                if self.watching() {
                    "Monitoring uses the saved settings."
                } else {
                    "Overview shows the saved settings."
                },
            ));
        }
        if server.is_empty() {
            ui.label(tr(ui, "No Immich server configured"));
        } else {
            ui.label(server);
        }
        if count > 0 {
            ui.label(format!("{}: {count}", tr(ui, "Watched folders")));
        }
        if let Some(reachable) = self.saved_url_check {
            ui.label(tr(
                ui,
                if reachable {
                    "Server reachable"
                } else {
                    "Server unreachable"
                },
            ));
            if let Some(check) = &self.server_check {
                if let Some(time) = &check.checked_at_local {
                    ui.label(format!("{}: {time}", tr(ui, "Last checked")));
                }
                if let Some(diagnosis) = check.diagnosis(self.german()) {
                    ui.label(diagnosis);
                }
            }
        }
        let has_connection = draft
            .document
            .get("hasApiKey")
            .and_then(Value::as_bool)
            .unwrap_or(false)
            && !server.is_empty();
        ui.add_space(8.0);
        if !has_connection && ui.button(tr(ui, "Set up connection")).clicked() {
            self.page = Page::Connection;
        }
        if draft.sources().is_empty()
            && ui
                .available(
                    self.can_edit(),
                    egui::Button::new(tr(ui, "Add watched folder")),
                )
                .clicked()
        {
            self.add_folder();
        }
        let watch = self
            .running
            .as_ref()
            .is_some_and(|r| r.action == Action::Watch);
        ui.horizontal_wrapped(|ui| {
            if watch {
                if ui
                    .available(
                        !self.stopping || self.after_watch == Some(Action::Watch),
                        egui::Button::new(tr(ui, "Stop watching")),
                    )
                    .clicked()
                {
                    self.paused = true;
                    self.after_watch = None;
                    self.stop();
                }
                if ui.button(tr(ui, "Minimize")).clicked() {
                    ui.ctx()
                        .send_viewport_cmd(egui::ViewportCommand::Minimized(true));
                }
            } else {
                let ready = self.running.is_none() && !self.dirty && has_connection && count > 0;
                let [watch, scan] = paused_controls(
                    ui,
                    ready,
                    self.lifecycle.shutdown(),
                    self.inspection.as_ref().map(|r| r.action),
                );
                if watch.clicked() {
                    self.paused = false;
                    self.start(ui.ctx(), Action::Watch);
                }
                if scan.clicked() {
                    self.start(ui.ctx(), Action::Scan);
                }
            }
        });
        if let Some(active) = &self.active_transfer {
            ui.strong_label(tr(ui, active.label));
            ui.label(active.file_name());
            ui.label(format!(
                "({} {} {})",
                active.processed,
                tr(ui, "of"),
                active.total
            ));
        } else if let Some(error) = &self.sync_error {
            ui.strong_label(tr(ui, "Sync error"));
            match error {
                SyncError::Exit(message) => {
                    ui.label(message.display(german));
                }
                SyncError::File(message, counts) => {
                    ui.label(self.sync_error_text(message).as_ref());
                    if let Some((processed, total)) = counts {
                        ui.label(format!("({processed} {} {total})", tr(ui, "of")));
                    }
                }
            }
        } else {
            ui.label(tr(ui, "Inactive"));
        }
        if self.sync_error.is_some()
            && self.access.failed()
            && ui.button(tr(ui, "View connection check")).clicked()
        {
            self.page = Page::Connection;
            self.reveal_check = true;
        }
        if let Some(stamp) = &self.last_sync {
            ui.label(format!("{}: {stamp}", tr(ui, "Last successful sync")));
        }
        if let Some(summary) = &self.transfer {
            ui.add_space(8.0);
            ui.strong_label(tr(ui, "Last scan"));
            ui.label(summary.display(german));
        }
        ui.add_space(16.0);
        ui.separator();
        ui.heading(tr(ui, "Activity log"));
        for line in self
            .log
            .iter()
            .rev()
            .map(|line| line.display(german))
            .chain(
                self.previous_log
                    .iter()
                    .rev()
                    .map(|line| crate::language::text(german, line)),
            )
            .take(120)
        {
            ui.label(line);
        }
    }
    fn add_folder(&mut self) {
        if let Some(draft) = &mut self.draft {
            self.selected = Some(draft.add_source());
            self.dirty = true;
            self.page = Page::Folders;
        }
    }
    fn folders(&mut self, ui: &mut Ui, frame: &eframe::Frame) {
        if ui.button(tr(ui, "Add folder")).clicked() {
            self.add_folder();
        }
        let Some(draft) = &mut self.draft else {
            return;
        };
        if draft.sources().is_empty() {
            ui.label(tr(ui, "No folders configured"));
            return;
        }
        ui.add_space(6.0);
        for (index, source) in draft.sources().iter().enumerate() {
            let path = source["path"].as_str().unwrap_or_default();
            #[cfg(target_os = "linux")]
            let path = self.folder_labels.display(path).unwrap_or(path);
            let label = if path.is_empty() { "New folder" } else { path };
            ui.choose(&mut self.selected, Some(index), tr(ui, label));
        }
        let Some(index) = self.selected else {
            return;
        };
        let prior_scope =
            (!matches!(self.access, PermissionCheck::Unchecked)).then(|| draft.permission_scope());
        let Some((editor_id, source, suggestion)) = draft.edit_source(index) else {
            return;
        };
        ui.separator();
        ui.push_id(egui::IdSalt::new(("folder-editor", editor_id)), |ui| {
            #[cfg(target_os = "linux")]
            let portal_label = source["path"]
                .as_str()
                .and_then(|p| self.folder_labels.display(p));
            #[cfg(target_os = "linux")]
            let portal_label = if let Some(label) = portal_label {
                let mut manual = self.manual_path_editor == Some(editor_id);
                if ui
                    .check(true, &mut manual, tr(ui, "Edit folder path manually"))
                    .changed()
                {
                    self.manual_path_editor = manual.then_some(editor_id);
                }
                // Manual editing starts with the stored grant. The host label
                // is informational and never becomes the source of a new path.
                (!manual).then_some(label)
            } else {
                None
            };
            #[cfg(windows)]
            let portal_label: Option<&str> = None;
            if let Some(mut label) = portal_label {
                let title = ui.label(tr(ui, "Local folder"));
                ui.text_edit(
                    egui::TextEdit::singleline(&mut label)
                        .id_salt("portal-display-path")
                        .desired_width(f32::INFINITY),
                )
                .labelled_by(title.id);
            } else if let Some(Value::String(path)) = source.get_mut("path") {
                let response = edit_text(ui, path, "path", "Local folder", "Full path to a folder");
                if response.gained_focus() {
                    suggestion.finish_path_edit();
                }
                if response.changed() {
                    suggestion.path_changed(source);
                    self.dirty = true;
                }
                if response.lost_focus() {
                    suggestion.finish_path_edit();
                }
            }
            if ui.button(tr(ui, "Choose folder…")).clicked() {
                let control = self.desktop.control.clone();
                let selection = crate::picker::start(frame, move || control.notify());
                self.picker = Some((Some(index), selection));
            }
            if text_field(ui, source, "albumName", "Immich album", "Album name") {
                *suggestion = AlbumSuggestion::Fixed;
                self.dirty = true;
            }
            if choice(
                ui,
                source,
                "mode",
                "Synchronization mode",
                &[
                    ("uploadNew", "Upload new files"),
                    ("uploadAll", "Upload all files"),
                    ("sync", "Bidirectional sync"),
                ],
            ) {
                suggestion.mode_changed(source);
                self.dirty = true;
            }
            let scans_subfolders = if source["mode"] == "sync" {
                let maps_albums = source["albumName"].as_str().unwrap_or_default().trim().is_empty();
                let scope = if maps_albums {
                    "Immich albums sync to subfolders. Unassigned files sync in the selected folder."
                } else {
                    "Only files in the selected folder sync with this album."
                };
                ui.label(tr(ui, scope));
                maps_albums
            } else {
                self.dirty |= toggle(ui, source, "includeSubdirectories", "Include subfolders");
                self.dirty |= toggle(
                    ui,
                    source,
                    "deleteAfterUpload",
                    "Permanently delete local files after verified upload",
                );
                source["includeSubdirectories"] == true
            };
            ui.collapsing(tr(ui, "File filters"), |ui| {
                self.dirty |= list_field(ui, source, "extensions", "File extensions");
                // The .NET-compatible filter also treats a backslash in a Linux filename
                // as a directory separator, even when the file is in the source root.
                if scans_subfolders || cfg!(target_os = "linux") {
                    self.dirty |= list_field(ui, source, "excludeDirectories", "Excluded folders");
                }
                self.dirty |= list_field(ui, source, "excludeFileNames", "Excluded filenames");
            });
            ui.add_space(10.0);
            if ui.button(tr(ui, "Remove from watched folders")).clicked() {
                self.remove_prompt = true;
            }
        });
        if prior_scope.is_some_and(|scope| scope != draft.permission_scope()) {
            self.invalidate_access();
        }
    }
    fn connection(&mut self, ui: &mut Ui) {
        let Some(draft) = &mut self.draft else {
            return;
        };
        let url_changed = text_field(
            ui,
            &mut draft.document,
            "serverUrl",
            "Immich API URL",
            "https://immich.example.com/api",
        );
        let label = ui.label(tr(ui, "API key"));
        let has_saved_key = draft
            .document
            .get("hasApiKey")
            .and_then(Value::as_bool)
            .unwrap_or(false);
        let same_server = draft.document["serverUrl"].as_str().is_some_and(|url| {
            url.trim().trim_end_matches('/') == draft.saved_overview().0.trim_end_matches('/')
        });
        let hint = if has_saved_key && !same_server {
            "Enter the API key for the new server URL"
        } else if has_saved_key {
            "Stored key · enter a new key to replace it"
        } else {
            "Enter API key"
        };
        let key_changed = ui
            .text_edit(
                egui::TextEdit::singleline(&mut draft.replacement_key)
                    .id(egui::Id::unique("credential-field"))
                    .password(!matches!(self.key_display, KeyDisplay::Replacement))
                    .hint_text(tr(ui, hint))
                    .desired_width(f32::INFINITY),
            )
            .labelled_by(label.id)
            .changed();
        let can_show_replacement = !matches!(
            draft.replacement_key.trim(),
            "" | "REPLACE_WITH_IMMICH_API_KEY"
        );
        if url_changed
            || (key_changed
                && !(can_show_replacement && matches!(self.key_display, KeyDisplay::Replacement)))
        {
            self.key_display = KeyDisplay::Hidden;
        }
        let mut show = matches!(
            self.key_display,
            KeyDisplay::Replacement | KeyDisplay::Loading(_) | KeyDisplay::Saved(_)
        );
        let can_reveal = if draft.replacement_key.is_empty() {
            draft
                .document
                .get("canRevealSavedKey")
                .and_then(Value::as_bool)
                == Some(true)
                && draft.document["serverUrl"].as_str() == Some(draft.saved_overview().0)
        } else {
            can_show_replacement
        };
        if ui
            .check(
                can_reveal && !self.quit_after_work,
                &mut show,
                tr(ui, "Show API key"),
            )
            .changed()
        {
            self.key_display = if !show {
                KeyDisplay::Hidden
            } else if !draft.replacement_key.is_empty() {
                KeyDisplay::Replacement
            } else if let (Some(profile), Some(revision), Some(id)) = (
                self.profile.clone(),
                draft.document.get("revision").and_then(Value::as_str),
                draft.document.get("profileId").and_then(Value::as_str),
            ) {
                KeyDisplay::Loading(self.saved_key_readers.start(
                    self.worker.clone(),
                    profile,
                    revision.to_owned(),
                    id.to_owned(),
                    self.desktop.control.clone(),
                ))
            } else {
                KeyDisplay::Failed
            };
        }
        match &self.key_display {
            KeyDisplay::Saved(key) => {
                let caption = ui.label(tr(ui, "Saved API key"));
                ui.add(egui::Label::new(key.as_str()).selectable(false).wrap())
                    .labelled_by(caption.id);
                if ui.button(tr(ui, "Copy saved API key")).clicked() {
                    ui.ctx().copy_text(key.clone());
                }
            }
            KeyDisplay::Loading(_) => {
                ui.label(tr(ui, "Reading the saved API key…"));
            }
            KeyDisplay::Failed => {
                ui.colored_label(
                    ui.visuals().error_fg_color,
                    tr(
                        ui,
                        "Could not show the saved API key. Reload the saved profile and try again.",
                    ),
                );
            }
            KeyDisplay::Hidden | KeyDisplay::Replacement => {}
        }
        let policy_changed = toggle(
            ui,
            &mut draft.document,
            "allowInsecureHttp",
            "Allow an unencrypted HTTP connection",
        );
        if policy_changed {
            self.key_display = KeyDisplay::Hidden;
        }
        if url_changed || key_changed || policy_changed {
            self.dirty = true;
            self.invalidate_access();
        }
        ui.add_space(12.0);
        let ready = self.inspection.is_none() && (self.running.is_none() || self.watching());
        if ui
            .available(
                ready,
                egui::Button::new(tr(
                    ui,
                    if self.dirty {
                        "Save and apply"
                    } else {
                        "Check saved connection"
                    },
                )),
            )
            .clicked()
        {
            if self.dirty {
                self.start(ui.ctx(), Action::Apply);
            } else {
                self.start(ui.ctx(), Action::Check);
            }
        }
        if self.dirty
            && ui
                .available(ready, egui::Button::new(tr(ui, "Check edited connection")))
                .clicked()
        {
            self.start(ui.ctx(), Action::CheckDraft);
        }
        let reveal_check = std::mem::take(&mut self.reveal_check) && self.access.failed();
        if reveal_check {
            ui.scroll_to_cursor(Some(egui::Align::Min));
        }
        match &self.access {
            PermissionCheck::Unchecked => {
                ui.label(tr(
                    ui,
                    "Permissions have not been checked for these settings",
                ));
            }
            PermissionCheck::Checking(action) => {
                ui.label(tr(
                    ui,
                    if *action == Action::Check {
                        "Checking the saved connection…"
                    } else {
                        "Checking the edited connection…"
                    },
                ));
            }
            PermissionCheck::Failed(reason) => {
                ui.colored_label(
                    ui.visuals().error_fg_color,
                    crate::language::check_message(self.german(), reason),
                );
            }
            PermissionCheck::Checked {
                report: result,
                diagnostic,
            } => {
                let german = self.german();
                let summary = tr(ui, check_summary(result));
                if result["ok"] != true {
                    ui.colored_label(ui.visuals().error_fg_color, summary);
                } else if permissions_state(result) == "Warning" {
                    ui.colored_label(ui.visuals().warn_fg_color, summary);
                } else {
                    ui.strong_label(summary);
                }
                if let Some(reason) = diagnostic {
                    ui.colored_label(
                        ui.visuals().error_fg_color,
                        crate::language::check_message(german, reason),
                    );
                }
                for (title, state, message) in [
                    (
                        "Server URL",
                        result["url"].as_str(),
                        result["urlMessage"].as_str(),
                    ),
                    (
                        "API key",
                        result["apiKeyState"].as_str(),
                        result["apiKeyMessage"].as_str(),
                    ),
                    (
                        "Permissions",
                        Some(permissions_state(result)),
                        result["permissionsMessage"].as_str(),
                    ),
                ] {
                    if let Some(state) = state {
                        ui.label(format!("{} ({})", tr(ui, title), tr(ui, state)));
                    }
                    if let Some(message) = message {
                        ui.label(crate::language::check_message(german, message));
                    }
                }
                let details = egui::CollapsingHeader::new(tr(ui, "Last permission check"))
                    .open(reveal_check.then_some(true));
                details.show(ui, |ui| {
                    if let Some(permissions) = result["permissions"].as_array() {
                        for row in permissions {
                            if let (Some(name), Some(state)) =
                                (row["name"].as_str(), row["state"].as_str())
                            {
                                ui.horizontal_wrapped(|ui| {
                                    ui.strong_label(format!("{} · {}", name, tr(ui, state)));
                                    if let Some(required) = row["required"].as_bool() {
                                        ui.label(tr(
                                            ui,
                                            if required {
                                                "Required for these settings"
                                            } else {
                                                "Optional for these settings"
                                            },
                                        ));
                                    }
                                });
                                if let Some(message) = row["message"].as_str() {
                                    ui.label(crate::language::permission_message(
                                        german, name, message,
                                    ));
                                }
                            }
                        }
                    }
                });
            }
        }
    }
    fn read_saved_log(&mut self, mut report: Value) {
        let lines = serde_json::from_value::<Vec<String>>(report["activity"].take());
        self.log_unavailable = lines.is_err();
        if let Ok(lines) = lines {
            self.previous_log = lines;
        }
    }
    fn open_logs(&mut self, report: Value) {
        let viewer = &report["viewer"];
        if viewer["launchFailed"] == true {
            self.notice("Could not open the log viewer".into(), true);
        }
        if !matches!(viewer["target"].as_str(), Some("eventLog" | "file")) {
            self.show_log = true;
            self.retry_log_reader = None;
        }
        self.read_saved_log(report);
    }

    fn can_prepare_return(&self) -> bool {
        self.can_edit()
            && !self.dirty
            && !self.quit_after_work
            && self.inspection.is_none()
            && (self.running.is_none() || self.watching())
            && matches!(
                self.autostart.as_ref().map(|s| &s.current),
                Some(Ok(LoginStatus::Known(false)))
            )
            && self.autostart_request.is_none()
    }

    fn settings(&mut self, ui: &mut Ui) {
        if self.quit_after_work
            || self.suspended
            || ui.input(|input| input.viewport().minimized == Some(true))
            || (self.lifecycle.window_intent() == desktop_lifecycle::WindowIntent::HiddenByUser
                && self.lifecycle.tray() == TrayAvailability::Available)
        {
            self.leave_login_settings();
            return;
        }
        #[cfg(target_os = "linux")]
        if self.autostart_request.is_none()
            && self
                .portal_login_monitor
                .changed(|delay| ui.ctx().request_repaint_after(delay))
        {
            self.autostart = None;
        }
        if self.autostart.is_none() && self.autostart_request.is_none() {
            self.query_autostart(LoginAction::Check);
        }
        let previous = self.autostart.as_ref().and_then(|s| s.previous.clone());
        if let Some(Ok(LoginStatus::Known(value))) = self.autostart.as_ref().map(|s| &s.current) {
            if let Some(checked) = login_checkbox(ui, *value, self.autostart_request.is_none()) {
                self.query_autostart(LoginAction::Set(checked));
            }
        } else if let Some(error) = self
            .autostart
            .as_ref()
            .and_then(LoginSettings::visible_error)
        {
            ui.colored_label(
                ui.visuals().error_fg_color,
                format!("{}: {}", tr(ui, "Login startup"), tr(ui, error)),
            );
            if ui
                .available(
                    self.autostart_request.is_none(),
                    egui::Button::new(tr(ui, "Check login startup again")),
                )
                .clicked()
            {
                self.query_autostart(LoginAction::Check);
            }
        }
        #[cfg(target_os = "linux")]
        if matches!(
            self.autostart.as_ref().map(|s| &s.current),
            Some(Ok(LoginStatus::Unconfirmed))
        ) {
            ui.label(tr(ui, "Confirm which profile GNOME should start at login."));
            if ui
                .available(
                    self.autostart_request.is_none(),
                    egui::Button::new(tr(ui, "Use this profile at login")),
                )
                .clicked()
            {
                self.query_autostart(LoginAction::Set(true));
            }
        }
        if let Some(old) = previous {
            ui.label(tr(ui, "Previous profile set to start at login"));
            ui.label(old.profile.path.display().to_string());
            if ui
                .available(
                    self.autostart_request.is_none(),
                    egui::Button::new(tr(ui, "Remove previous login entry")),
                )
                .clicked()
            {
                self.previous_login_prompt = Some(old);
            }
        }
        if self.autostart_request.is_some() {
            ui.label(tr(ui, "Checking login startup…"));
        }
        if ui
            .available(
                self.can_prepare_return(),
                egui::Button::new(tr(ui, "Prepare return to .NET")),
            )
            .clicked()
        {
            self.return_prompt = true;
        }
        if self.dirty {
            ui.label(tr(
                ui,
                "Save your changes before preparing the return copy.",
            ));
        } else if matches!(
            self.autostart.as_ref().map(|s| &s.current),
            Some(Ok(LoginStatus::Known(true)))
        ) {
            ui.label(tr(
                ui,
                "Turn off Start in background at login before preparing the return copy.",
            ));
        }
        match &self.dotnet_return {
            DotnetReturn::Prepared { directory, .. } if !self.dirty => {
                ui.strong_label(tr(ui, "Verified copy for .NET"));
                ui.add(egui::Label::new(directory.as_str()).selectable(true));
                ui.label(tr(ui, "Quit Rust, then restore config.yaml and sync-state.db together in a fresh .NET profile directory."));
            }
            DotnetReturn::Failed(reason) => {
                ui.colored_label(
                    ui.visuals().error_fg_color,
                    tr(ui, "Could not prepare the return copy"),
                );
                ui.label(crate::language::check_message(self.german(), reason));
                ui.label(tr(ui, "Open logs to check for file errors, then try again after correcting the problem. If the saved settings changed, reload the profile first."));
            }
            DotnetReturn::Idle | DotnetReturn::Prepared { .. } => {}
        }

        let Some(draft) = &mut self.draft else {
            return;
        };
        if let Some(language) = draft
            .document
            .get_mut("localization")
            .and_then(|settings| settings.get_mut("language"))
            && let Some(code) = language.as_str()
            && let Some(selected) = select_choice(
                ui,
                "Language",
                crate::language::preference(code),
                &[
                    ("auto", "System default"),
                    ("en", "English"),
                    ("de", "Deutsch"),
                ],
            )
        {
            *language = Value::String(selected.to_owned());
            self.dirty = true;
        }
        if let Some(log) = draft
            .document
            .get_mut("logging")
            .and_then(Value::as_object_mut)
        {
            self.dirty |= choice(
                ui,
                log,
                "level",
                "Log level",
                &[
                    ("Trace", "Trace"),
                    ("Debug", "Debug"),
                    ("Information", "Information"),
                    ("Warning", "Warning"),
                    ("Error", "Error"),
                    ("Critical", "Critical"),
                    ("None", "None"),
                ],
            );
            let system = if cfg!(windows) {
                ("eventLog", "Windows Event Log")
            } else {
                ("journald", "Journal")
            };
            self.dirty |= choice(
                ui,
                log,
                "target",
                "Log target",
                &[system, ("file", "Log file")],
            );
            if log.get("target").and_then(Value::as_str) == Some("file") {
                self.dirty |= text_field(ui, log, "logDirectory", "Log directory", "");
                if ui.button(tr(ui, "Use default log directory")).clicked() {
                    log.insert("logDirectory".into(), Value::String(String::new()));
                    self.dirty = true;
                }
            }
        }
        self.dirty |= choice(
            ui,
            &mut draft.document,
            "transferOrder",
            "Transfer order",
            &[
                ("newestFirst", "Newest first"),
                ("oldestFirst", "Oldest first"),
            ],
        );
        for (key, label) in [
            ("batchIntervalSeconds", "Upload batch interval (seconds)"),
            ("maxBatchSize", "Files per batch"),
            (
                "fileReadyTimeoutSeconds",
                "File readiness timeout (seconds)",
            ),
            ("maxAttempts", "Maximum retry attempts"),
            (
                "baseDelayMilliseconds",
                "Initial retry delay (milliseconds)",
            ),
        ] {
            let Some(mut value) = draft.document.get(key).and_then(Value::as_i64) else {
                continue;
            };
            ui.horizontal_wrapped(|ui| {
                let label = ui.label(tr(ui, label));
                if ui
                    .number_edit(egui::DragValue::new(&mut value).range(1..=i32::MAX))
                    .labelled_by(label.id)
                    .changed()
                {
                    draft.document.insert(key.into(), Value::from(value));
                    self.dirty = true;
                }
            });
        }
        ui.add_space(12.0);
        ui.strong_label(tr(ui, "Profile directory"));
        let path = self
            .profile
            .as_ref()
            .map(|p| p.path.display().to_string())
            .or_else(|| {
                draft
                    .document
                    .get("profile")
                    .and_then(Value::as_str)
                    .map(str::to_owned)
            })
            .unwrap_or_else(|| "Default prototype profile".into());
        ui.label(path);
        ui.separator();
        ui.strong_label(tr(ui, "Updates"));
        if ui
            .available(
                self.update_check.is_none(),
                egui::Button::new(tr(ui, "Check for updates")),
            )
            .clicked()
        {
            self.check_project_release();
        }
        if self.update_check.is_some() {
            ui.label(tr(ui, "Checking for updates…"));
        } else if let Some(error) = &self.update_error {
            ui.label(error);
        }
        if let Some(value) = self
            .updates
            .as_ref()
            .and_then(|u| u["latestVersion"].as_str())
        {
            ui.label(format!("{}: {value}", tr(ui, "Stable project release")));
        }
        if ui.link(tr(ui, "Open project releases")).clicked() {
            self.open_project_releases();
        }
    }

    fn open_project_releases(&mut self) {
        let url = self
            .updates
            .as_ref()
            .and_then(|v| v["releaseUrl"].as_str())
            .filter(|s| {
                s.starts_with("https://github.com/VoltKraft/immich-folder-watch/releases/tag/")
            })
            .unwrap_or("https://github.com/VoltKraft/immich-folder-watch/releases");
        let opener = if cfg!(windows) {
            "explorer.exe"
        } else {
            "xdg-open"
        };
        match std::process::Command::new(opener).arg(url).spawn() {
            Ok(mut browser) => {
                std::thread::spawn(move || {
                    let _ = browser.wait();
                });
            }
            Err(e) => self.notice(e.to_string(), true),
        }
    }
}

impl eframe::App for App {
    fn logic(&mut self, ctx: &egui::Context, _frame: &mut eframe::Frame) {
        if self.suspended {
            // Even a failed initial profile lookup can reactivate the editor.
            // Let wait_hidden receive it once the native close completes.
            return;
        }
        if ctx.input(|i| {
            i.viewport().minimized == Some(true)
                || (self.recreate_on_hide
                    && i.events.contains(&egui::Event::WindowFocused(false))
                    && self.key_display.needs_masking())
        }) {
            self.key_display = KeyDisplay::Hidden;
        }
        self.receive(ctx);
        #[cfg(target_os = "linux")]
        if let Some(draft) = &self.draft {
            self.folder_labels.update(
                draft
                    .sources()
                    .iter()
                    .filter_map(|source| source["path"].as_str()),
                &self.desktop.control,
            );
        }
        while let Some(command) = self
            .pending_command
            .next_for_frame(&self.desktop.commands, self.suspended)
        {
            self.command(ctx, command);
        }
        if self.pending_command.watcher_stopped && !self.suspended {
            ctx.request_repaint();
        }
        if intercept_native_close(ctx, self.suspended, self.lifecycle.shutdown()) {
            self.command(ctx, Command::Close);
            // On X11 the normal viewport command waits for the current
            // render pass. Unmap the approved tray hide immediately, before
            // preparing another full frame. Winit coalesces the later hide.
            #[cfg(target_os = "linux")]
            if !self.recreate_on_hide
                && self.lifecycle.window_intent() == WindowIntent::HiddenByUser
                && self.lifecycle.tray() == TrayAvailability::Available
                && let Some(window) = _frame.winit_window()
            {
                window.set_visible(false);
            }
        }
    }

    fn ui(&mut self, ui: &mut Ui, frame: &mut eframe::Frame) {
        if self.suspended {
            return;
        }
        let german = self.german();
        ui.ctx()
            .data_mut(|d| d.insert_temp(egui::Id::unique("editor-german"), german));
        #[cfg(target_os = "linux")]
        if let Some(state) = self.desktop.primary.changed_appearance() {
            crate::appearance_style::apply(ui.ctx(), state);
        }
        if self.quit_after_work {
            ui.disable();
        }
        egui::Panel::top("navigation").show(ui, |ui| {
            ui.add_space(4.0);
            ui.horizontal_wrapped(|ui| {
                for page in [
                    Page::Overview,
                    Page::Folders,
                    Page::Connection,
                    Page::Settings,
                ] {
                    if ui
                        .choose(&mut self.page, page, tr(ui, page.title()))
                        .changed()
                    {
                        self.leave_login_settings();
                        self.key_display = KeyDisplay::Hidden;
                    }
                }
                ui.label(version_label(
                    tr(ui, "Rust prototype version"),
                    option_env!("IFW_BUILD_REVISION"),
                ));
                if let Some(version) = self
                    .updates
                    .as_ref()
                    .filter(|r| r["available"] == true)
                    .and_then(|r| r["latestVersion"].as_str())
                {
                    let label = format!("{} v{version}", tr(ui, "Stable project release"));
                    if ui.link(label).clicked() {
                        self.open_project_releases();
                    }
                }
            });
            ui.add_space(4.0);
        });
        egui::Panel::bottom("profile-actions").show(ui, |ui| {
            ui.add_space(4.0);
            if self.graphics_notice {
                ui.horizontal_wrapped(|ui| {
                    ui.label(tr(ui, "The graphics device was lost. The editor reopened with your changes."));
                    if ui.button(tr(ui, "Dismiss")).clicked() {
                        self.graphics_notice = false;
                    }
                });
            }
            if self.desktop.control.notification_failed() {
                ui.strong_label(tr(ui, "Desktop notification could not be sent"));
                ui.label(tr(ui, "Check your desktop notification settings. You can read the latest status in Overview."));
            }
            if let Some((message, failed)) = &self.apply_note
                && self.status.source != message.source
            {
                if *failed {
                    ui.colored_label(
                        ui.visuals().error_fg_color,
                        crate::language::check_message(german, message.display(german)),
                    );
                } else {
                    ui.label(message.display(german));
                }
            }
            ui.horizontal_wrapped(|ui| {
                worker_indicator(
                    ui,
                    self.running.as_ref().map(|worker| (worker.action, worker.received_report)),
                    self.active_transfer.is_some()
                        || self.inspection.is_some()
                        || self.stopping,
                );
                if self.error {
                    ui.colored_label(
                        ui.visuals().error_fg_color,
                        crate::language::check_message(german, self.status.display(german)),
                    );
                } else {
                    ui.label(self.status.display(german));
                }
                if self.dirty {
                    ui.strong_label(tr(ui, "Unsaved changes"));
                }
                if self.dirty
                    && self.page != Page::Connection
                    && (self.running.is_none() || self.watching())
                    && ui
                        .available(
                            !self.stopping && self.picker.is_none() && self.inspection.is_none(),
                            egui::Button::new(tr(ui, "Save and apply")),
                        )
                        .clicked()
                {
                    self.start(ui.ctx(), Action::Apply);
                }
                if ui
                    .available(
                        self.dirty
                            && self.running.is_none()
                            && self.picker.is_none()
                            && self.inspection.is_none(),
                        egui::Button::new(tr(ui, "Save changes")),
                    )
                    .clicked()
                {
                    self.start(ui.ctx(), Action::Save);
                }
                if ui.button(tr(ui, "Quit")).clicked() {
                    self.command(ui.ctx(), Command::Quit);
                }
                if ui
                    .available(
                        self.draft.is_some()
                            && !self.show_log
                            && self.log_query.is_none()
                            && !self.quit_after_work,
                        egui::Button::new(tr(ui, "Open logs")),
                    )
                    .clicked()
                {
                    self.log_query = Some(controller::start(
                        self.worker.clone(),
                        self.profile.clone(),
                        Action::Logs,
                        controller::Input::None,
                        self.desktop.control.clone(),
                    ));
                }
                let key_read_failed = matches!(self.key_display, KeyDisplay::Failed);
                // A later scan can replace the footer error while a refused
                // draft is still open. Keep the explicit reload action available.
                let reload_watcher = self.watching() && !self.stopping;
                let reload_label = if reload_watcher {
                    "Stop watching and reload saved profile"
                } else {
                    "Reload saved profile"
                };
                if (self.dirty
                    || (self.error && self.running.is_none())
                    || matches!(self.access, PermissionCheck::Failed(_))
                    || key_read_failed)
                    && (self.running.is_none() || reload_watcher)
                    && self.inspection.is_none()
                    && !self.quit_after_work
                    && ui.button(tr(ui, reload_label)).clicked()
                {
                    if self.dirty {
                        if !key_read_failed {
                            self.key_display = KeyDisplay::Hidden;
                        }
                        self.reload_prompt = true;
                    } else {
                        self.reload_saved_profile(ui.ctx());
                    }
                }
            });
            ui.add_space(4.0);
        });
        egui::CentralPanel::default().show(ui, |ui| {
            egui::ScrollArea::vertical()
                .id_salt(self.page.title())
                .show(ui, |ui| {
                    ui.spacing_mut().item_spacing.y = 7.0;
                    ui.heading(tr(ui, self.page.title()));
                    ui.add_space(6.0);
                    if self.page == Page::Overview {
                        self.overview(ui, german);
                    } else {
                        ui.available_ui(self.can_edit(), |ui| match self.page {
                            Page::Folders => self.folders(ui, frame),
                            Page::Connection => self.connection(ui),
                            Page::Settings => self.settings(ui),
                            Page::Overview => unreachable!(),
                        });
                    }
                });
        });
        if self.quit_after_work {
            // Context-level modals do not inherit the root UI's disabled state.
            return;
        }
        if let Some(old) = self.previous_login_prompt.clone() {
            egui::Modal::new(egui::Id::unique("remove-previous-login")).show(ui.ctx(), |ui| {
                ui.heading(tr(ui, "Remove login entry for the previous profile?"));
                ui.label(old.profile.path.display().to_string());
                ui.label(tr(ui, "The profile and its backups will stay on disk."));
                ui.horizontal_wrapped(|ui| {
                    if ui.button(tr(ui, "Keep login entry")).clicked() {
                        self.previous_login_prompt = None;
                    }
                    if ui.button(tr(ui, "Remove login entry")).clicked() {
                        self.previous_login_prompt = None;
                        self.query_autostart(LoginAction::Remove(old));
                    }
                });
            });
        }
        if self.return_prompt {
            egui::Modal::new(egui::Id::unique("return-to-dotnet")).show(ui.ctx(), |ui| {
                ui.heading(tr(ui, "Prepare a verified copy for .NET?"));
                ui.label(tr(ui, "Monitoring will stay paused after the final scan. The scan can upload, download or delete files according to your saved settings."));
                ui.label(tr(ui, "Rust will create a separate directory containing the verified settings and database for .NET."));
                ui.label(tr(ui, "The final scan covers only selected files. Back up edits to excluded files and inactive folders separately. Cleanup checksums stay in the Rust profile."));
                ui.horizontal_wrapped(|ui| {
                    if ui.button(tr(ui, "Cancel")).clicked() {
                        self.return_prompt = false;
                    }
                    if ui.available(self.can_prepare_return(), egui::Button::new(tr(ui, "Run final scan and prepare copy"))).clicked() {
                        self.return_prompt = false;
                        self.paused = true;
                        self.dotnet_return = DotnetReturn::Idle;
                        if self.watching() {
                            self.after_watch = Some(Action::ExportForDotnet);
                            self.stop();
                        } else {
                            self.start(ui.ctx(), Action::ExportForDotnet);
                        }
                    }
                });
            });
        }
        if self.remove_prompt {
            egui::Modal::new(egui::Id::unique("remove-folder")).show(ui.ctx(), |ui| {
                ui.heading(tr(ui,"Remove watched folder?"));
                ui.label(tr(ui,"Saving this change stops synchronization for this folder. Your local files stay in place."));
                ui.horizontal_wrapped(|ui| {
                    if ui.button(tr(ui,"Keep folder")).clicked() { self.remove_prompt = false; }
                    if ui.button(tr(ui,"Remove folder")).clicked() {
                        if let (Some(draft), Some(index)) = (&mut self.draft, self.selected) {
                            let prior_scope = draft.permission_scope();
                            draft.remove_source(index);
                            self.selected = draft.nearest_source(Some(index)); self.dirty = true;
                            if prior_scope != draft.permission_scope() {
                                self.invalidate_access();
                            }
                        }
                        self.remove_prompt = false;
                    }
                });
            });
        }
        if self.reload_prompt {
            egui::Modal::new(egui::Id::unique("reload-profile")).show(ui.ctx(), |ui| {
                ui.heading(tr(ui, "Discard unsaved changes?"));
                if self.watching() {
                    ui.label(tr(ui, "Monitoring will stay paused after reloading."));
                }
                ui.horizontal_wrapped(|ui| {
                    if ui.button(tr(ui, "Keep editing")).clicked() {
                        self.reload_prompt = false;
                    }
                    if ui.button(tr(ui, "Reload saved settings")).clicked() {
                        self.reload_prompt = false;
                        self.reload_saved_profile(ui.ctx());
                    }
                });
            });
        }
        if self.show_log {
            let title = crate::language::text(self.german(), "Session log");
            let mut close = false;
            egui::Window::new(title)
                .id(egui::Id::unique("session-log"))
                .open(&mut self.show_log)
                .default_width(590.0)
                .default_height(340.0)
                .show(ui.ctx(), |ui| {
                    close = ui.button(tr(ui, "Close log")).clicked();
                    if self.log_unavailable {
                        ui.label(tr(ui, "Saved activity unavailable"));
                    }
                    egui::ScrollArea::both()
                        .stick_to_bottom(true)
                        .show(ui, |ui| {
                            if !self.log.is_empty() {
                                ui.strong_label(tr(ui, "Desktop messages"));
                            }
                            for line in &self.log {
                                ui.label(line.display(german));
                            }
                            if !self.previous_log.is_empty() {
                                ui.strong_label(tr(ui, "Worker activity"));
                            }
                            for line in &self.previous_log {
                                ui.label(tr(ui, line));
                            }
                        });
                });
            self.show_log &= !close;
            if !self.show_log
                && let Some(reader) = &mut self.log_reader
            {
                reader.stop();
            }
        }
        if self.close_prompt {
            egui::Modal::new(egui::Id::unique("quit")).show(ui.ctx(), |ui| {
                ui.heading(tr(ui, "Discard unsaved changes and quit?"));
                ui.horizontal_wrapped(|ui| {
                    if ui.button(tr(ui, "Keep editing")).clicked() {
                        self.close_prompt = false;
                    }
                    if ui.button(tr(ui, "Discard and quit")).clicked() {
                        self.close_prompt = false;
                        let action = self.lifecycle.request_quit();
                        self.host(ui.ctx(), action);
                    }
                });
            });
        }
    }
}

fn text_field(
    ui: &mut Ui,
    object: &mut Map<String, Value>,
    key: &str,
    label: &str,
    hint: &str,
) -> bool {
    let Some(Value::String(text)) = object.get_mut(key) else {
        return false;
    };
    edit_text(ui, text, key, label, hint).changed()
}

fn edit_text(ui: &mut Ui, text: &mut String, key: &str, label: &str, hint: &str) -> egui::Response {
    let label = ui.label(tr(ui, label));
    ui.text_edit(
        egui::TextEdit::singleline(text)
            .id_salt(key)
            .hint_text(tr(ui, hint))
            .desired_width(f32::INFINITY),
    )
    .labelled_by(label.id)
}

fn toggle(ui: &mut Ui, object: &mut Map<String, Value>, key: &str, label: &str) -> bool {
    let Some(Value::Bool(value)) = object.get_mut(key) else {
        return false;
    };
    ui.check(true, value, tr(ui, label)).changed()
}

fn choice(
    ui: &mut Ui,
    object: &mut Map<String, Value>,
    key: &str,
    label: &str,
    choices: &[(&str, &str)],
) -> bool {
    let Some(Value::String(value)) = object.get_mut(key) else {
        return false;
    };
    if let Some(selected) = select_choice(ui, label, value, choices) {
        *value = selected.to_owned();
        return true;
    }
    false
}

fn select_choice<'a>(
    ui: &mut Ui,
    label: &str,
    value: &str,
    choices: &[(&'a str, &str)],
) -> Option<&'a str> {
    let selected = choices
        .iter()
        .find(|(entry, _)| *entry == value)
        .map_or(value, |(_, title)| *title);
    let mut changed = None;
    let response = egui::ComboBox::from_label(tr(ui, label))
        .selected_text(tr(ui, selected))
        .show_ui(ui, |ui| {
            for &(entry, title) in choices {
                if ui.option(entry == value, tr(ui, title)).clicked() && entry != value {
                    changed = Some(entry);
                }
            }
        })
        .response;
    expose_choice_popup(&response);
    changed
}

fn login_checkbox(ui: &mut Ui, mut checked: bool, enabled: bool) -> Option<bool> {
    let response = ui.check(
        enabled,
        &mut checked,
        tr(ui, "Start in background at login"),
    );
    // The checkbox reports its new value in the click frame, before the
    // asynchronous change starts. Don't offer a second action in that frame
    // or while the worker is still checking the previous profile.
    if response.changed() || !response.enabled() {
        response.ctx.accesskit_node_builder(response.id, |node| {
            node.set_disabled();
            node.remove_action(egui::accesskit::Action::Click);
        });
    }
    if response.changed() {
        response.ctx.request_repaint();
    }
    response.changed().then_some(checked)
}

#[test]
fn login_checkbox_waits_for_confirmation_before_offering_another_click() {
    use egui::accesskit::{Action, ActionRequest, Role, TreeId};

    let ctx = egui::Context::default();
    ctx.enable_accesskit();
    let frame = |value, enabled, click| {
        let mut input = egui::RawInput::default();
        if let Some(target_node) = click {
            input
                .events
                .push(egui::Event::AccessKitActionRequest(ActionRequest {
                    action: Action::Click,
                    target_node,
                    target_tree: TreeId::ROOT,
                    data: None,
                }));
        }
        let mut request = None;
        let mut output = ctx.run_ui(input, |ui| {
            egui::CentralPanel::default().show(ui, |ui| {
                request = login_checkbox(ui, value, enabled);
            });
        });
        let tree = output.platform_output.accesskit_update.take().unwrap();
        output.drop_without_applying_deltas();
        let (id, node) = tree
            .nodes
            .iter()
            .find(|(_, n)| n.role() == Role::CheckBox)
            .unwrap();
        (
            *id,
            request,
            node.is_disabled(),
            node.supports_action(Action::Click),
        )
    };
    let (id, request, disabled, clickable) = frame(false, true, None);
    assert_eq!((request, disabled, clickable), (None, false, true));
    for value in [false, true] {
        assert_eq!(
            frame(value, true, Some(id)),
            (id, Some(!value), true, false)
        );
        assert_eq!(frame(value, false, Some(id)), (id, None, true, false));
        assert_eq!(frame(!value, true, None), (id, None, false, true));
    }
}

fn expose_choice_popup(response: &egui::Response) {
    use egui::accesskit::Action::{Collapse, Expand};

    // The Windows provider requires an explicit state even when the
    // control has the ComboBox role. Keep the ordinary egui menu as the
    // single source of truth for pointer, keyboard and accessibility.
    let ctx = &response.ctx;
    let id = response.id;
    let open = egui::ComboBox::is_open(ctx, id);
    ctx.accesskit_node_builder(id, |node| {
        node.set_expanded(open);
        if response.enabled() {
            node.add_action(if open { Collapse } else { Expand });
        }
    });
    if !response.enabled() {
        return;
    }
    let mut requested = None;
    ctx.input_mut(|input| {
        input.consume_accesskit_action_requests(id, |request| {
            match request.action {
                Expand => requested = Some(true),
                Collapse => requested = Some(false),
                _ => return false,
            }
            true
        });
    });
    if let Some(desired) = requested
        && desired != open
    {
        let popup = egui::Popup::default_response_id(response);
        if desired {
            egui::Popup::open_id(ctx, popup);
        } else {
            egui::Popup::close_id(ctx, popup);
        }
        ctx.request_repaint();
    }
}

#[test]
fn settings_combo_exposes_and_honors_expand_and_collapse() {
    use egui::accesskit::{Action, ActionRequest, Role, TreeId};

    let ctx = egui::Context::default();
    ctx.enable_accesskit();
    let frame = |request, enabled| {
        let mut input = egui::RawInput::default();
        if let Some((target_node, action)) = request {
            input
                .events
                .push(egui::Event::AccessKitActionRequest(ActionRequest {
                    action,
                    target_node,
                    target_tree: TreeId::ROOT,
                    data: None,
                }));
        }
        let mut output = ctx.run_ui(input, |ui| {
            egui::CentralPanel::default().show(ui, |ui| {
                ui.add_enabled_ui(enabled, |ui| {
                    let choices = [("en", "English"), ("de", "Deutsch")];
                    assert_eq!(select_choice(ui, "Language", "en", &choices), None);
                });
            });
        });
        let tree = output.platform_output.accesskit_update.take().unwrap();
        output.drop_without_applying_deltas();
        let (id, combo) = tree
            .nodes
            .iter()
            .find(|(_, n)| n.role() == Role::ComboBox)
            .unwrap();
        let menu = tree.nodes.iter().any(|(_, n)| n.role() == Role::ListBox);
        assert_eq!(
            combo.supports_action(Action::Expand),
            enabled && combo.is_expanded() == Some(false)
        );
        assert_eq!(
            combo.supports_action(Action::Collapse),
            enabled && combo.is_expanded() == Some(true)
        );
        (*id, combo.is_expanded(), menu)
    };
    let (id, state, menu) = frame(None, true);
    assert_eq!((state, menu), (Some(false), false));
    for (action, open) in [
        (Action::Expand, true),
        (Action::Expand, true),
        (Action::Collapse, false),
        (Action::Collapse, false),
    ] {
        frame(Some((id, action)), true);
        // The popup has an initial sizing pass before it becomes visible.
        frame(None, true);
        assert_eq!(frame(None, true), (id, Some(open), open));
    }
    frame(Some((id, Action::Expand)), false);
    assert_eq!(frame(None, true), (id, Some(false), false));
}

fn list_field(ui: &mut Ui, object: &mut Map<String, Value>, key: &str, label: &str) -> bool {
    use std::borrow::Cow;

    let Some(value) = object.get_mut(key) else {
        return false;
    };
    let mut text = match value {
        Value::Array(entries) => Cow::Owned(
            entries
                .iter()
                .filter_map(Value::as_str)
                .collect::<Vec<_>>()
                .join("\n"),
        ),
        Value::String(edited) => Cow::Borrowed(edited.as_str()),
        _ => return false,
    };
    let label = ui.label(tr(ui, label));
    let field = ui
        .text_edit(
            egui::TextEdit::multiline(&mut text)
                .id_salt(key)
                .desired_rows(2)
                .desired_width(f32::INFINITY)
                .hint_text(tr(
                    ui,
                    "Separate entries with a new line, comma or semicolon",
                )),
        )
        .labelled_by(label.id);
    if field.changed() {
        *value = Value::String(text.into_owned());
    }
    field.changed()
}

fn tr<'a>(ui: &Ui, text: &'a str) -> &'a str {
    let german = ui
        .data(|d| d.get_temp::<bool>(egui::Id::unique("editor-german")))
        .unwrap_or(false);
    crate::language::text(german, text)
}
