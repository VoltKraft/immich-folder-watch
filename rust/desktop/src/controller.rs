//! Launch only the worker installed beside this application. Credentials travel in the save pipe.
use crate::platform::Control;
use serde_json::Value;
use std::io::{BufRead, BufReader, Read, Write};
use std::path::{Path, PathBuf};
use std::process::{Child, Command, ExitStatus, Stdio};
use std::sync::{
    Arc, Mutex,
    mpsc::{self, Receiver, SyncSender},
};
use std::thread;

#[cfg(target_os = "linux")]
mod log_portal;

#[derive(Clone, PartialEq, Eq)]
pub(crate) struct SelectedProfile {
    pub path: PathBuf,
    pub selection: Option<String>,
}

impl SelectedProfile {
    pub(crate) fn import_token(&self) -> Option<&str> {
        self.selection
            .as_deref()
            .filter(|value| *value != "default")
    }

    fn retired_login_command(&self, worker: &Path) -> Option<Command> {
        let token = self.import_token()?;
        let mut command = worker_command(worker);
        profile_args(&mut command, Some(&self.path), Some(token));
        command.arg("retired-login-profile");
        Some(command)
    }

    pub(crate) fn retired_login_profile(&self, worker: &Path) -> Result<Option<Self>, String> {
        let Some(mut command) = self.retired_login_command(worker) else {
            return Ok(None);
        };
        self.read_retired_login(&query(&mut command)?)
    }

    /// Pin the current registry generation for a confirmed local operation. No
    /// user prompt runs while this worker holds the import election.
    pub(crate) fn with_retired_login(
        &self,
        worker: &Path,
        expected: &Self,
        remove: impl FnOnce() -> Result<(), String>,
    ) -> Result<(), String> {
        let mut child = self
            .retired_login_command(worker)
            .ok_or("Select an installed-profile import before removing its previous login entry.")?
            .arg("--hold")
            .stdin(Stdio::piped())
            .stdout(Stdio::piped())
            .stderr(Stdio::piped())
            .spawn()
            .map_err(|e| e.to_string())?;
        let operation = (|| {
            let mut proof = Vec::new();
            let output = child
                .stdout
                .take()
                .ok_or("Missing login confirmation pipe")?;
            BufReader::new(output)
                .take(65537)
                .read_until(b'\n', &mut proof)
                .map_err(|e| e.to_string())?;
            if proof.len() > 65536 || !proof.ends_with(b"\n") {
                return Err("Missing or incomplete login confirmation".into());
            }
            let proof: Value = serde_json::from_slice(&proof).map_err(|e| e.to_string())?;
            if proof["held"] != true
                || self.read_retired_login(&proof)?.as_ref() != Some(expected)
                || child.try_wait().map_err(|e| e.to_string())?.is_some()
            {
                return Err("The selected import changed. Check login startup again.".into());
            }
            remove()
        })();
        // Close on both success and refusal. The worker also gets EOF if the
        // desktop exits unexpectedly, so its registry lock cannot be orphaned.
        drop(child.stdin.take());
        let exit = child.wait_with_output().map_err(|e| e.to_string())?;
        if !exit.status.success() {
            return Err(read_diagnostics(&*exit.stderr));
        }
        operation
    }

    fn read_retired_login(&self, value: &Value) -> Result<Option<Self>, String> {
        let read = |object: &Value| -> Result<Self, String> {
            let path = object["path"]
                .as_str()
                .map(PathBuf::from)
                .filter(|path| path.is_absolute())
                .ok_or("Invalid imported login profile path")?;
            Ok(Self {
                path,
                selection: Some(confirmed_token(&object["selection"])?),
            })
        };
        if read(&value["current"])? != *self {
            return Err("The selected import changed. Check login startup again.".into());
        }
        match value.get("previous") {
            Some(Value::Null) => Ok(None),
            Some(value) => {
                let old = read(value)?;
                if old.path == self.path || old.selection == self.selection {
                    return Err(
                        "The previous login profile is indistinguishable from the current import."
                            .into(),
                    );
                }
                Ok(Some(old))
            }
            None => Err("Invalid previous login profile response".into()),
        }
    }
}

fn worker_command(worker: &Path) -> Command {
    let command = Command::new(worker);
    #[cfg(windows)]
    let command = {
        let mut command = command;
        use std::os::windows::process::CommandExt;
        command.creation_flags(0x0800_0000); // CREATE_NO_WINDOW
        command
    };
    command
}

fn profile_args(command: &mut Command, path: Option<&Path>, selection: Option<&str>) {
    if let Some(path) = path {
        command.arg("--profile").arg(path);
    }
    if let Some(selection) = selection {
        command.arg("--expect-profile").arg(selection);
    }
}

#[derive(Clone)]
pub(crate) struct ImportOffer {
    pub source: PathBuf,
    pub destination: PathBuf,
    pub previous_destination: Option<PathBuf>,
    pub resume: bool,
    pub preserve_only: bool,
    pub requires_portable: bool,
    pub prepared_flatpak: bool,
    token: String,
}

#[derive(Debug, PartialEq, Eq)]
pub(crate) enum ImportConfirmation {
    Imported(PathBuf, String),
    Preserved,
}

fn confirmed_token(value: &Value) -> Result<String, String> {
    value
        .as_str()
        .filter(|s| s.len() == 64 && s.bytes().all(|c| c.is_ascii_hexdigit()))
        .map(str::to_owned)
        .ok_or_else(|| "Invalid import selection identity".into())
}

impl ImportOffer {
    pub(crate) fn read(value: &Value) -> Result<Self, String> {
        let path = |key: &str| {
            value[key]
                .as_str()
                .map(PathBuf::from)
                .filter(|p| p.is_absolute())
                .ok_or("Invalid import path")
        };
        let source = path("source")?;
        let destination = path("destination")?;
        let previous_destination = value
            .get("previousDestination")
            .map(|_| path("previousDestination"))
            .transpose()?;
        if source == destination
            || previous_destination
                .as_ref()
                .is_some_and(|p| p == &source || p == &destination)
        {
            return Err("The import paths overlap".into());
        }
        let resume = value["resume"].as_bool().ok_or("Invalid import offer")?;
        let preserve_only = value
            .get("preserveOnly")
            .map(|flag| flag.as_bool().ok_or("Invalid interrupted import offer"))
            .transpose()?
            .unwrap_or(false);
        let first = value.get("preserveFirst");
        if (preserve_only && !resume)
            || (first.is_some() && first.and_then(Value::as_bool) != Some(true))
            || first.is_some() != (preserve_only && previous_destination.is_none())
        {
            return Err("Invalid interrupted import offer".into());
        }
        Ok(Self {
            source,
            destination,
            previous_destination,
            resume,
            preserve_only,
            requires_portable: value
                .get("requiresPortable")
                .map(|value| value.as_bool().ok_or("Invalid portable import instruction"))
                .transpose()?
                .unwrap_or(false),
            prepared_flatpak: value
                .get("preparedFlatpak")
                .map(|value| {
                    value
                        .as_bool()
                        .ok_or("Invalid prepared Flatpak import instruction")
                })
                .transpose()?
                .unwrap_or(false),
            token: confirmed_token(&value["token"])?,
        })
    }

    pub(crate) fn confirm(&self, worker: &Path) -> Result<ImportConfirmation, String> {
        self.confirm_with(worker, query)
    }

    fn confirm_with(
        &self,
        worker: &Path,
        run: impl FnOnce(&mut Command) -> Result<Value, String>,
    ) -> Result<ImportConfirmation, String> {
        if self.requires_portable {
            return Err("Open your .NET profile in the portable application".into());
        }
        let mut command = worker_command(worker);
        command
            .arg("--profile")
            .arg(&self.destination)
            .arg(if self.preserve_only {
                "preserve-interrupted-import"
            } else {
                "import-legacy"
            })
            .arg(&self.source)
            .arg("--expect-offer")
            .arg(&self.token);
        let value = run(&mut command)?;
        if self.preserve_only {
            // Keeping an interrupted copy never grants permission to start its watcher.
            if value["preservedDestination"]
                .as_str()
                .map(std::ffi::OsStr::new)
                != Some(self.destination.as_os_str())
                || value.get("selection").is_some()
                || value.get("importedProfile").is_some()
            {
                return Err(
                    "The worker did not confirm the reserved copy. Review the paths again.".into(),
                );
            }
            return Ok(ImportConfirmation::Preserved);
        }
        if value["importedProfile"]["destination"]
            .as_str()
            .map(Path::new)
            != Some(&self.destination)
        {
            return Err("The import returned a different destination".into());
        }
        Ok(ImportConfirmation::Imported(
            self.destination.clone(),
            confirmed_token(&value["selection"])?,
        ))
    }
}

fn query(command: &mut Command) -> Result<Value, String> {
    let output = command
        .stdin(Stdio::null())
        .output()
        .map_err(|error| error.to_string())?;
    if !output.status.success() {
        return Err(read_diagnostics(&*output.stderr));
    }
    serde_json::from_slice(&output.stdout).map_err(|_| "Invalid profile selection response".into())
}

pub(crate) struct StartupSelection {
    pub profile: SelectedProfile,
    pub offer: Option<ImportOffer>,
    pub warning: Option<String>,
}

#[cfg(all(windows, target_arch = "x86_64"))]
fn reserve_service_default(
    command: &mut Command,
    default: &SelectedProfile,
) -> Result<Option<std::os::windows::io::OwnedHandle>, String> {
    // The election name stays the same when first launch creates the directory.
    let Some(guard) = crate::platform_windows::reserve_closed_profile(&default.path)
        .map_err(|error| error.to_string())?
    else {
        // The worker can still acknowledge an older completed migration.
        command.arg("--repair-only");
        return Ok(None);
    };
    if default.path.is_dir()
        && crate::autostart::status(default) == Ok(crate::autostart::Status::Known(false))
    {
        command.arg("--unused-default").arg(&default.path);
    }
    Ok(Some(guard))
}

#[cfg(all(windows, target_arch = "x86_64"))]
pub(crate) fn migrate_legacy_user(worker: &Path) -> Result<(), String> {
    let mut command = worker_command(worker);
    command.arg("migrate-legacy-user");
    let idle_default = if let Ok(startup) = select_profile(worker, None, None, true)
        && startup.profile.selection.as_deref() == Some("default")
    {
        reserve_service_default(&mut command, &startup.profile)?
    } else {
        None
    };
    let mut child = command
        .stdin(Stdio::piped())
        .stdout(Stdio::piped())
        .stderr(Stdio::piped())
        .spawn()
        .map_err(|e| e.to_string())?;
    let operation = (|| {
        let stdout = child
            .stdout
            .take()
            .ok_or("Missing migration response pipe")?;
        let mut reader = BufReader::new(stdout);
        let mut read = || -> Result<Value, String> {
            let mut line = Vec::new();
            Read::by_ref(&mut reader)
                .take(65537)
                .read_until(b'\n', &mut line)
                .map_err(|e| e.to_string())?;
            if line.len() > 65536 || !line.ends_with(b"\n") {
                return Err("Missing migration response".to_owned());
            }
            serde_json::from_slice(&line).map_err(|e| e.to_string())
        };
        let mut result = read()?;
        if let Some(path) = result.get("confirmUnusedDefault") {
            let current = select_profile(worker, None, None, true)?.profile;
            if idle_default.is_none()
                || current.selection.as_deref() != Some("default")
                || path.as_str().map(Path::new) != Some(current.path.as_path())
                || crate::autostart::status(&current) != Ok(crate::autostart::Status::Known(false))
            {
                return Err(
                    "The independent Rust profile's login setting or selection changed.".into(),
                );
            }
            child
                .stdin
                .as_mut()
                .ok_or("Missing migration acknowledgement pipe")?
                .write_all(b"OK\n")
                .map_err(|e| e.to_string())?;
            result = read()?;
        }
        let choice = result.get("enable").ok_or("Missing migration decision")?;
        if choice.is_null() {
            return Ok(());
        }
        let path = choice["path"]
            .as_str()
            .map(PathBuf::from)
            .filter(|p| p.is_absolute())
            .ok_or("Missing migrated profile path")?;
        let token = choice["selection"]
            .as_str()
            .ok_or("Missing migrated profile identity")?;
        let selected = select_profile(worker, Some(&path), Some(token), true)?.profile;
        crate::autostart::enable_migrated_login(&selected)?;
        child
            .stdin
            .take()
            .ok_or("Missing migration acknowledgement pipe")?
            .write_all(b"OK\n")
            .map_err(|e| e.to_string())
    })();
    drop(child.stdin.take());
    let exit = child.wait_with_output().map_err(|e| e.to_string())?;
    if !exit.status.success()
        && (operation.is_ok()
            || operation
                .as_ref()
                .is_err_and(|e| e == "Missing migration response"))
    {
        return Err(read_diagnostics(&*exit.stderr));
    }
    operation
}

pub(crate) fn select_profile(
    worker: &Path,
    path: Option<&Path>,
    expected: Option<&str>,
    background: bool,
) -> Result<StartupSelection, String> {
    let mut command = worker_command(worker);
    profile_args(&mut command, path, expected);
    command.arg("select-profile");
    if background {
        command.arg("--background");
    }
    if !background && path.is_none() && expected.is_none() {
        command.arg("--offer-import");
    }
    let value = query(&mut command)?;
    let offer = value
        .get("importOffer")
        .map(ImportOffer::read)
        .transpose()?;
    let warning = value["importWarning"].as_str().map(str::to_owned);
    let selected = value["path"]
        .as_str()
        .map(PathBuf::from)
        .filter(|path| path.is_absolute())
        .ok_or("Invalid selected profile directory")?;
    let selection = match value.get("selection") {
        Some(Value::Null) if path.is_some() && expected.is_none() => None,
        Some(Value::String(key))
            if key == "default"
                || (key.len() == 64 && key.bytes().all(|b| b.is_ascii_hexdigit())) =>
        {
            Some(key.clone())
        }
        _ => return Err("Invalid profile selection identity".into()),
    };
    Ok(StartupSelection {
        profile: SelectedProfile {
            path: selected,
            selection,
        },
        offer,
        warning,
    })
}

#[derive(Clone, Copy, PartialEq, Eq)]
pub enum Action {
    Describe,
    Logs,
    FollowLogs,
    Updates,
    Save,
    Apply,
    CheckDraft,
    CheckBeforeApply,
    Check,
    Scan,
    Watch,
    ExportForDotnet,
}
impl Action {
    pub fn is_connection_check(self) -> bool {
        matches!(self, Self::Check | Self::CheckDraft)
    }

    pub fn name(self) -> &'static str {
        match self {
            Self::Describe => "describe",
            Self::Logs | Self::FollowLogs => "logs",
            Self::Updates => "updates",
            Self::Save => "save",
            Self::Apply => "apply",
            Self::CheckDraft => "inspect-connection",
            Self::CheckBeforeApply => "check-draft",
            Self::Check => "check",
            Self::Scan => "scan",
            Self::Watch => "watch",
            Self::ExportForDotnet => "export-for-dotnet",
        }
    }
}

pub enum Event {
    Report(Value),
    Transfer(Option<LiveTransfer>),
    Reachable(bool, Option<crate::model::ServerCheck>),
    CheckedAgain(Arc<Mutex<Option<crate::model::ServerCheck>>>),
    Finished(Result<(), String>),
}

pub enum Input {
    None,
    Draft(Value),
    SavedRevision(String),
}

pub struct LiveTransfer {
    pub label: &'static str,
    path: String,
    pub processed: u64,
    pub total: u64,
}

impl LiveTransfer {
    pub fn file_name(&self) -> &str {
        std::path::Path::new(&self.path)
            .file_name()
            .and_then(|name| name.to_str())
            .unwrap_or_default()
    }

    fn read(value: &Value) -> Option<Self> {
        let label = match value["direction"].as_str()? {
            "upload" => "Uploading",
            "download" => "Downloading",
            _ => return None,
        };
        let path = value["path"].as_str()?;
        let position = value["position"].as_u64()?;
        let candidates = value["candidates"].as_u64()?;
        let processed = value["operation"]["processed"].as_u64()?;
        let total = value["operation"]["total"].as_u64()?;
        if path.is_empty() || position == 0 || position > candidates || processed >= total {
            return None;
        }
        Some(Self {
            label,
            path: path.to_owned(),
            processed,
            total,
        })
    }
}

pub struct Running {
    pub action: Action,
    pub events: Receiver<Event>,
    pub received_report: bool,
    stop: Option<mpsc::Sender<()>>,
}
impl Running {
    pub fn stopping(&self) -> bool {
        self.stop.is_none()
    }

    pub fn stop(&mut self) {
        if let Some(stop) = self.stop.take() {
            let _ = stop.send(());
        }
    }
}
impl Drop for Running {
    fn drop(&mut self) {
        self.stop();
    }
}

/// Single-report queries emit their validated result only after the child has exited.
pub fn take_query(query: &mut Option<Running>) -> Option<Result<Value, String>> {
    let result = match query.as_ref()?.events.try_recv() {
        Ok(Event::Report(value)) => Ok(value),
        Ok(Event::Finished(Err(error))) => Err(error),
        Err(mpsc::TryRecvError::Empty) => return None,
        _ => Err("The worker controller exited without its result".into()),
    };
    query.take();
    Some(result)
}

pub(crate) struct SavedKeyRequest {
    pub(crate) result: Receiver<Result<String, String>>,
    // Disconnecting this sender on hide, navigation or Quit reaps the child.
    _cancel: mpsc::Sender<()>,
}

/// The desktop owns one reference. Each reader holds one more until it has
/// reaped its worker, including requests already dismissed by the editor.
#[derive(Default)]
pub(crate) struct SavedKeyReaders(Arc<()>);

impl SavedKeyReaders {
    pub(crate) fn is_idle(&self) -> bool {
        Arc::strong_count(&self.0) == 1
    }

    pub(crate) fn start(
        &self,
        worker: PathBuf,
        profile: SelectedProfile,
        revision: String,
        profile_id: String,
        wake: Control,
    ) -> SavedKeyRequest {
        let reader = Arc::clone(&self.0);
        let (send, result) = mpsc::sync_channel(1);
        let (cancel, stopped) = mpsc::channel();
        thread::spawn(move || {
            let value =
                read_saved_key(&worker, &profile, &revision, &profile_id, stopped).map_err(|_| {
                    "Could not show the saved API key. Reload the saved profile and try again."
                        .to_owned()
                });
            let _ = send.send(value);
            drop(reader);
            // A dismissed request may be the last child a quitting desktop is waiting for.
            wake.notify();
        });
        SavedKeyRequest {
            result,
            _cancel: cancel,
        }
    }
}

fn read_saved_key(
    worker: &Path,
    profile: &SelectedProfile,
    revision: &str,
    profile_id: &str,
    stopped: Receiver<()>,
) -> std::io::Result<String> {
    // This is the upper bound for the complete decoded YAML text.
    const LIMIT: u64 = 256 * 1024;
    if stopped.try_recv() != Err(mpsc::TryRecvError::Empty) {
        return Err(std::io::Error::other("Saved key request dismissed."));
    }
    let (reader, writer) = std::io::pipe()?;
    let child = {
        let mut command = worker_command(worker);
        profile_args(
            &mut command,
            Some(&profile.path),
            profile.selection.as_deref(),
        );
        command
            .args(["editor-key-view", profile_id, revision])
            .stdin(writer)
            .stdout(Stdio::null())
            .stderr(Stdio::null())
            .spawn()?
    };
    let exit = thread::spawn(move || wait_for_query(child, &stopped));
    let mut value = String::new();
    let received = reader.take(LIMIT + 1).read_to_string(&mut value);
    let status = exit
        .join()
        .map_err(|_| std::io::Error::other("Worker stopped."))??;
    if !status.success() || received? == 0 || value.len() as u64 > LIMIT {
        return Err(std::io::Error::other("Saved key unavailable."));
    }
    Ok(value)
}

pub fn start(
    worker: PathBuf,
    profile: Option<SelectedProfile>,
    action: Action,
    input: Input,
    wake: Control,
) -> Running {
    let (send, events) = mpsc::sync_channel(16);
    let (stop, until_stopped) = mpsc::channel();
    let stop_on_exit = stop.clone();
    thread::spawn(move || {
        let result = run(
            &worker,
            profile.as_ref(),
            action,
            input,
            (stop_on_exit, until_stopped),
            &send,
            &wake,
        );
        let _ = send.send(Event::Finished(result));
        wake.notify();
    });
    Running {
        action,
        events,
        received_report: false,
        stop: Some(stop),
    }
}

/// A query waiting for a disconnected file share must still be reaped when the desktop quits.
fn wait_for_query(mut child: Child, stopped: &Receiver<()>) -> std::io::Result<ExitStatus> {
    loop {
        if let Some(status) = child.try_wait()? {
            return Ok(status);
        }
        if stopped.recv_timeout(std::time::Duration::from_millis(50))
            != Err(mpsc::RecvTimeoutError::Timeout)
        {
            if let Err(error) = child.kill()
                && child.try_wait()?.is_none()
            {
                return Err(error);
            }
            return child.wait();
        }
    }
}

/// A periodic, unchanged scan is a heartbeat for the worker. Publishing
/// it again would wake a hidden viewport and displace useful log entries.
/// Keep all progress, failures, retries, recovery and connectivity events.
#[derive(Default)]
struct IdleScan(Option<Value>);

/// Keep one queued timestamp while hidden. A failed check or a recovery
/// always wakes the editor and starts a new sequence of successful probes.
#[derive(Default)]
struct ConnectionUpdates {
    online: bool,
    queued: Option<Arc<Mutex<Option<crate::model::ServerCheck>>>>,
}

impl ConnectionUpdates {
    fn publish(
        &mut self,
        online: bool,
        check: Option<crate::model::ServerCheck>,
        send: &SyncSender<Event>,
        wake: &Control,
    ) -> Result<(), mpsc::SendError<Event>> {
        let repeated = self.online && online && check.is_some();
        self.online = online && check.is_some();
        if repeated && wake.hidden() {
            if let Some(slot) = &self.queued {
                let mut pending = slot.lock().expect("pending connection check");
                if pending.is_some() {
                    *pending = check;
                    return Ok(());
                }
            }
            let slot = Arc::new(Mutex::new(check));
            send.send(Event::CheckedAgain(Arc::clone(&slot)))?;
            self.queued = Some(slot);
            // Opening may have drained the channel while we enqueued the time.
            if wake.hidden() {
                return Ok(());
            }
        } else {
            self.queued = None;
            send.send(Event::Reachable(online, check))?;
        }
        wake.notify();
        Ok(())
    }
}

impl IdleScan {
    fn repeated(&mut self, value: &Value) -> bool {
        let idle = ["uploaded", "downloaded", "pending", "failed"]
            .iter()
            .all(|key| value[key].as_u64() == Some(0))
            && value["unchanged"].is_u64()
            && value["errors"].as_array().is_some_and(Vec::is_empty)
            && value["syncError"].is_null()
            // The watcher retains the last completed transfer counts.
            && (value["operation"].is_null()
                || value["operation"]["processed"]
                    .as_u64()
                    .is_some_and(|n| Some(n) == value["operation"]["total"].as_u64()))
            && value.get("uncheckedUploadFailures").is_none()
            && value.get("deleted").is_none()
            && value.get("transfer").is_none()
            && value.get("serverReachable").is_none();
        if !idle {
            self.0 = None;
            return false;
        }
        if self.0.as_ref() == Some(value) {
            return true;
        }
        self.0 = Some(value.clone());
        false
    }
}

fn run(
    worker: &Path,
    profile: Option<&SelectedProfile>,
    action: Action,
    request: Input,
    stop: (mpsc::Sender<()>, Receiver<()>),
    send: &SyncSender<Event>,
    wake: &Control,
) -> Result<(), String> {
    let (stop_request, stopped) = stop;
    let mut command = worker_command(worker);
    if action == Action::ExportForDotnet {
        let selected = profile.ok_or("Reload the saved profile to use these settings.")?;
        if crate::autostart::status(selected)? != crate::autostart::Status::Known(false) {
            return Err(
                "Turn off Start in background at login before preparing the return copy.".into(),
            );
        }
    }
    if let Some(profile) = profile {
        profile_args(
            &mut command,
            Some(&profile.path),
            profile.selection.as_deref(),
        );
    }
    command.arg(action.name());
    // A Flatpak must keep its own portal request alive until the result.
    // Ask the worker only for the saved, resolved viewer and activity.
    #[cfg(target_os = "linux")]
    let portal = action == Action::Logs && crate::autostart::portal::installed();
    #[cfg(windows)]
    let portal = false;
    match action {
        Action::Logs if !portal => {
            command.arg("--open");
        }
        Action::FollowLogs => {
            command.arg("--follow");
        }
        _ => {}
    }
    let transfers = matches!(action, Action::Scan | Action::Watch);
    if transfers {
        command.arg("--progress");
    }
    if action == Action::Watch {
        command.args(["--connection-status", "--connection-details"]);
        #[cfg(windows)]
        {
            use std::os::windows::process::CommandExt;
            use windows::Win32::System::Threading::{
                BELOW_NORMAL_PRIORITY_CLASS, CREATE_NO_WINDOW,
            };
            // Keep the editor responsive during a background inventory.
            // creation_flags replaces the flags set by worker_command.
            command.creation_flags((CREATE_NO_WINDOW | BELOW_NORMAL_PRIORITY_CLASS).0);
        }
    }
    if let Input::SavedRevision(revision) = &request {
        command.args(["--expect-revision", revision]);
    }
    let mut child = command
        .stdin(Stdio::piped())
        .stdout(Stdio::piped())
        .stderr(Stdio::piped())
        .spawn()
        .map_err(|e| format!("Cannot start {} ({e})", worker.display()))?;
    let stderr = child.stderr.take().expect("configured stderr pipe");
    let error_reader = thread::spawn(move || read_diagnostics(stderr));
    let mut input = child.stdin.take().expect("configured stdin pipe");
    let stdout = child.stdout.take().expect("configured stdout pipe");
    let worker_exit = thread::spawn(move || -> Result<(ExitStatus, Receiver<()>), String> {
        if matches!(action, Action::Logs | Action::FollowLogs) {
            // Hold stdin open for the life of the read-only subscription. Cancellation
            // can still reap a reader blocked on an unavailable filesystem.
            if action == Action::Logs {
                drop(input);
            }
            let status = wait_for_query(child, &stopped).map_err(|error| error.to_string())?;
            return Ok((status, stopped));
        }
        let written = (|| -> Result<(), String> {
            if let Input::Draft(draft) = request {
                serde_json::to_writer(&mut input, &draft)
                    .map_err(|e| format!("Could not send settings ({e})"))?;
                input.write_all(b"\n").map_err(|e| e.to_string())?;
            } else if action == Action::Watch {
                // Dropping the controller also releases the worker on UI shutdown.
                let _ = stopped.recv();
                let _ = input.write_all(b"stop\n");
            }
            Ok(())
        })();
        drop(input);
        let status = child.wait().map_err(|error| error.to_string());
        written?;
        Ok((status?, stopped))
    });
    let mut report = None;
    let mut protocol_error = None;
    let mut output = BufReader::new(stdout);
    let mut idle = IdleScan::default();
    let mut connection = ConnectionUpdates::default();
    let mut bytes = Vec::new();
    loop {
        bytes.clear();
        match (&mut output)
            .take(2 * 1024 * 1024 + 1)
            .read_until(b'\n', &mut bytes)
        {
            Ok(0) => break,
            Ok(_) if bytes.len() <= 2 * 1024 * 1024 => {}
            _ => {
                protocol_error =
                    Some("The worker returned an unreadable or oversized response".to_owned());
                break;
            }
        }
        let Ok(value) = serde_json::from_slice::<Value>(&bytes) else {
            protocol_error = Some("The worker returned an invalid response".to_owned());
            break;
        };
        if !value.is_object() {
            protocol_error = Some("The worker response is missing its result".into());
            break;
        }
        if action == Action::Watch
            && let Some(online) = value["serverReachable"].as_bool()
        {
            let check = crate::model::ServerCheck::read(&value["serverCheck"], online);
            if connection.publish(online, check, send, wake).is_err() {
                break;
            }
        } else if action == Action::Watch && idle.repeated(&value) {
            continue;
        } else if transfers && let Some(transfer) = value.get("transfer") {
            let active = if transfer.is_null() {
                None
            } else if let Some(active) = LiveTransfer::read(transfer) {
                Some(active)
            } else {
                protocol_error = Some("The worker returned invalid transfer progress".to_owned());
                break;
            };
            if send.send(Event::Transfer(active)).is_err() {
                break;
            }
            wake.notify();
        } else if matches!(action, Action::Watch | Action::FollowLogs) {
            if send.send(Event::Report(value)).is_err() {
                break;
            }
            wake.notify();
        } else if report.replace(value).is_some() {
            protocol_error = Some("The worker returned multiple results for one command".into());
            break;
        }
    }
    // Finish the worker's current transaction even when its output is malformed.
    if !matches!(action, Action::Logs | Action::FollowLogs) || protocol_error.is_some() {
        let _ = stop_request.send(());
    }
    // If cancellation raced a successful child exit, dropping our copy
    // lets the portal detect dismissal even after wait_for_query read it.
    drop(stop_request);
    if protocol_error.is_some() {
        let _ = std::io::copy(&mut output, &mut std::io::sink());
    }
    drop(output);
    let (status, _stopped) = worker_exit
        .join()
        .map_err(|_| "Worker controller stopped unexpectedly")??;
    let diagnostic = error_reader.join().unwrap_or_default();
    if !status.success() {
        if protocol_error.is_none()
            && matches!(
                action,
                Action::Scan
                    | Action::Check
                    | Action::CheckDraft
                    | Action::CheckBeforeApply
                    | Action::Apply
            )
            && let Some(result) = report.take()
            && (action != Action::Apply || result["accessCheck"]["ok"] == false)
        {
            let _ = send.send(Event::Report(result));
            wake.notify();
        }
        return Err(if diagnostic.is_empty() {
            format!("Worker exited with {status}")
        } else {
            diagnostic
        });
    }
    if let Some(error) = protocol_error {
        return Err(error);
    }
    #[cfg(target_os = "linux")]
    if portal && let Some(result) = &mut report {
        log_portal::open(result, &_stopped);
    }
    if let Some(report) = report {
        let _ = send.send(Event::Report(report));
        wake.notify();
    } else if !matches!(action, Action::Watch | Action::FollowLogs) {
        return Err("Worker exited without reporting its result".into());
    }
    Ok(())
}

fn read_diagnostics(reader: impl Read) -> String {
    let mut reader = BufReader::new(reader);
    let mut limited = Vec::new();
    // Drain the pipe even after reaching the UI diagnostic size limit.
    let mut chunk = [0; 1024];
    while let Ok(count) = reader.read(&mut chunk) {
        if count == 0 {
            break;
        }
        let keep = count.min(4096 - limited.len());
        limited.extend_from_slice(&chunk[..keep]);
    }
    serde_json::from_slice::<Value>(&limited)
        .ok()
        .and_then(|object| {
            object
                .get("error")
                .and_then(Value::as_str)
                .map(str::to_owned)
        })
        .unwrap_or_else(|| String::from_utf8_lossy(&limited).trim().to_owned())
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn hidden_checks_keep_one_latest_time_without_losing_an_outage_or_recovery() {
        let (control, _commands) = Control::channel();
        let (send, events) = mpsc::sync_channel(64);
        let mut connection = ConnectionUpdates::default();
        let mut publish = |online, seconds| {
            let probe = serde_json::json!({
                "route":"server/ping", "httpStatus":if online { 200 } else { 503 },
                "checkedAtLocal":format!("12:30:{seconds:02}")
            });
            let check = crate::model::ServerCheck::read(&probe, online);
            assert!(check.is_some());
            assert!(connection.publish(online, check, &send, &control).is_ok());
        };
        control.set_hidden(true);
        publish(true, 0);
        for seconds in 1..=35 {
            publish(true, seconds);
        }
        publish(false, 36);
        publish(true, 37);
        publish(true, 38);
        assert!(matches!(events.try_recv(), Ok(Event::Reachable(true, _))));
        let take_time = || {
            let Ok(Event::CheckedAgain(slot)) = events.try_recv() else {
                panic!("missing check")
            };
            slot.lock()
                .unwrap()
                .take()
                .unwrap()
                .checked_at_local
                .unwrap()
        };
        assert_eq!(take_time(), "12:30:35");
        assert!(matches!(events.try_recv(), Ok(Event::Reachable(false, _))));
        assert!(matches!(events.try_recv(), Ok(Event::Reachable(true, _))));
        assert_eq!(take_time(), "12:30:38");
        publish(true, 39);
        assert_eq!(take_time(), "12:30:39");
        control.set_hidden(false);
        publish(true, 40);
        assert!(matches!(events.try_recv(), Ok(Event::Reachable(true, _))));
        assert!(events.try_recv().is_err());
    }

    #[test]
    fn only_consecutive_identical_idle_scans_can_skip_a_desktop_wakeup() {
        let report = serde_json::json!({
            "uploaded":0, "downloaded":0, "unchanged":3, "pending":0, "failed":0,
            "errors":[], "operation":null, "syncError":null, "lastSuccessfulSync":null
        });
        let mut idle = IdleScan::default();
        assert!(!idle.repeated(&report));
        assert!(idle.repeated(&report));
        let mut changed = report.clone();
        changed["unchanged"] = 4.into();
        assert!(!idle.repeated(&changed));
        assert!(idle.repeated(&changed));
        changed["operation"] = serde_json::json!({"direction":"upload","processed":1,"total":2});
        assert!(!idle.repeated(&changed));
        assert!(!idle.repeated(&changed));
        changed["operation"]["processed"] = 2.into();
        assert!(!idle.repeated(&changed));
        assert!(idle.repeated(&changed));
        for field in [
            "uploaded",
            "downloaded",
            "pending",
            "failed",
            "uncheckedUploadFailures",
            "operation",
            "syncError",
            "transfer",
            "serverReachable",
            "deleted",
        ] {
            let mut active = report.clone();
            active[field] = 1.into();
            assert!(!idle.repeated(&active));
            assert!(!idle.repeated(&active));
            assert!(!idle.repeated(&report));
            assert!(idle.repeated(&report));
        }
    }

    #[cfg(all(windows, target_arch = "x86_64"))]
    #[test]
    fn service_migration_reserves_the_same_desktop_before_and_after_first_creation() {
        let parent =
            std::env::temp_dir().join(format!("ifw-service-election-{}", std::process::id()));
        std::fs::create_dir(&parent).unwrap();
        let default = SelectedProfile {
            path: parent.join("profile"),
            selection: Some("default".into()),
        };
        let mut command = Command::new("unused-test-worker.exe");
        let guard = reserve_service_default(&mut command, &default)
            .unwrap()
            .unwrap();
        assert_eq!(command.get_args().count(), 0);
        let check_busy = || {
            let mut command = Command::new("unused-test-worker.exe");
            assert!(
                reserve_service_default(&mut command, &default)
                    .unwrap()
                    .is_none()
            );
            assert!(command.get_args().eq(["--repair-only"]));
        };
        check_busy();
        std::fs::create_dir(&default.path).unwrap();
        assert!(
            crate::platform_windows::reserve_closed_profile(&default.path)
                .unwrap()
                .is_none()
        );
        check_busy();
        drop(guard);
        assert!(
            crate::platform_windows::reserve_closed_profile(&default.path)
                .unwrap()
                .is_some()
        );
        std::fs::remove_dir(&default.path).unwrap();
        std::fs::remove_dir(&parent).unwrap();
    }

    #[test]
    fn a_repeat_import_displays_three_distinct_absolute_paths() {
        let parent = std::env::temp_dir();
        let previous = parent.join("previous");
        let mut offer = serde_json::json!({
            "source":parent.join("shipping"), "destination":parent.join("next"),
            "resume":false, "token":"7".repeat(64)
        });
        let fresh = ImportOffer::read(&offer).unwrap();
        assert!(fresh.previous_destination.is_none());
        assert!(!fresh.requires_portable);
        assert!(!fresh.prepared_flatpak);
        offer["preparedFlatpak"] = serde_json::json!(true);
        assert!(ImportOffer::read(&offer).unwrap().prepared_flatpak);
        offer["preparedFlatpak"] = serde_json::json!("true");
        assert!(ImportOffer::read(&offer).is_err());
        offer.as_object_mut().unwrap().remove("preparedFlatpak");
        offer["requiresPortable"] = serde_json::json!(true);
        assert!(ImportOffer::read(&offer).unwrap().requires_portable);
        offer["requiresPortable"] = serde_json::json!("true");
        assert!(ImportOffer::read(&offer).is_err());
        offer.as_object_mut().unwrap().remove("requiresPortable");
        offer["previousDestination"] = serde_json::json!(previous);
        assert_eq!(
            ImportOffer::read(&offer).unwrap().previous_destination,
            Some(previous)
        );
        offer["previousDestination"] = offer["destination"].clone();
        assert!(ImportOffer::read(&offer).is_err());
        offer["previousDestination"] = serde_json::json!("relative");
        assert!(ImportOffer::read(&offer).is_err());
    }

    #[test]
    fn preservation_requires_a_resumable_first_copy_or_a_predecessor() {
        let parent = std::env::temp_dir();
        let mut offer = serde_json::json!({
            "source":parent.join("shipping"), "destination":parent.join("next"),
            "resume":true, "preserveOnly":true, "token":"7".repeat(64)
        });
        assert!(ImportOffer::read(&offer).is_err());
        offer["preserveFirst"] = serde_json::json!(true);
        assert!(ImportOffer::read(&offer).unwrap().preserve_only);
        offer["resume"] = serde_json::json!(false);
        assert!(ImportOffer::read(&offer).is_err());
        offer["resume"] = serde_json::json!(true);
        offer["previousDestination"] = serde_json::json!(parent.join("old"));
        assert!(ImportOffer::read(&offer).is_err());
        offer.as_object_mut().unwrap().remove("preserveFirst");
        assert!(ImportOffer::read(&offer).unwrap().preserve_only);
        for flag in [serde_json::json!(null), serde_json::json!("false")] {
            offer["preserveOnly"] = flag;
            assert!(ImportOffer::read(&offer).is_err());
        }
        offer["preserveOnly"] = serde_json::json!(true);
        offer["resume"] = serde_json::json!(false);
        assert!(ImportOffer::read(&offer).is_err());
    }

    #[test]
    fn preserving_a_copy_binds_the_offer_and_never_accepts_an_import_selection() {
        use serde_json::json;
        let parent = std::env::temp_dir();
        let source = parent.join("ältere .NET-Daten");
        let destination = parent.join("neue Kopie");
        let worker = parent.join("test worker");
        let token = "7".repeat(64);
        let mut value = json!({
            "source":source, "destination":destination, "previousDestination":parent.join("old"),
            "resume":true, "token":token
        });
        let imported =
            json!({"importedProfile":{"destination":destination},"selection":"a".repeat(64)});
        let preserved = json!({"preservedDestination":destination});
        for preserve in [false, true] {
            if preserve {
                value["preserveOnly"] = json!(true);
            }
            let offer = ImportOffer::read(&value).unwrap();
            let result = offer.confirm_with(&worker, |command| {
                let verb = if preserve {
                    "preserve-interrupted-import"
                } else {
                    "import-legacy"
                };
                assert_eq!(command.get_program(), worker.as_os_str());
                assert_eq!(
                    command.get_args().collect::<Vec<_>>(),
                    [
                        "--profile".as_ref(),
                        destination.as_os_str(),
                        verb.as_ref(),
                        source.as_os_str(),
                        "--expect-offer".as_ref(),
                        token.as_ref(),
                    ]
                );
                Ok(if preserve {
                    preserved.clone()
                } else {
                    imported.clone()
                })
            });
            let expected = if preserve {
                ImportConfirmation::Preserved
            } else {
                ImportConfirmation::Imported(destination.clone(), "a".repeat(64))
            };
            assert_eq!(result, Ok(expected));
        }
        let offer = ImportOffer::read(&value).unwrap();
        for invalid in [
            json!({}),
            imported,
            json!({"preservedDestination":source}),
            json!({"preservedDestination":destination.join(".")}),
            json!({"preservedDestination":destination,"selection":"a".repeat(64)}),
            json!({"preservedDestination":destination,"importedProfile":{"destination":destination}}),
        ] {
            assert!(offer.confirm_with(&worker, |_| Ok(invalid)).is_err());
        }
        assert_eq!(
            offer.confirm_with(&worker, |_| Err("refused".into())),
            Err("refused".into())
        );
        value["requiresPortable"] = json!(true);
        let portable = ImportOffer::read(&value).unwrap();
        assert!(
            portable
                .confirm_with(&worker, |_| panic!("unexpected worker"))
                .is_err()
        );
    }

    #[test]
    fn active_transfer_shows_the_native_file_name() {
        #[cfg(target_os = "linux")]
        let (path, expected) = (r"/private/旅行/夏\2026.jpg", r"夏\2026.jpg");
        #[cfg(windows)]
        let (path, expected) = (r"C:\Pictures/旅行\夏 2026.jpg", "夏 2026.jpg");
        for direction in ["upload", "download"] {
            let progress = serde_json::json!({
                "direction": direction, "path": path, "position": 1, "candidates": 1,
                "operation": { "processed": 0, "total": 1 }
            });
            let active = LiveTransfer::read(&progress).unwrap();
            assert_eq!(active.file_name(), expected);
            assert_eq!(active.path, path);
        }
    }

    #[test]
    fn stopping_a_pending_log_query_terminates_and_reaps_its_child() {
        #[cfg(unix)]
        let child = Command::new("sleep").arg("30").spawn().unwrap();
        #[cfg(windows)]
        let child = Command::new("ping.exe")
            .args(["-n", "30", "127.0.0.1"])
            .stdout(Stdio::null())
            .spawn()
            .unwrap();
        let (stop, stopped) = mpsc::channel();
        stop.send(()).unwrap();
        assert!(!wait_for_query(child, &stopped).unwrap().success());
    }

    #[cfg(target_os = "linux")]
    #[test]
    fn dismissed_saved_key_requests_keep_the_desktop_alive_until_children_are_reaped() {
        use std::{
            fs,
            os::unix::fs::{DirBuilderExt, PermissionsExt},
            time::{Duration, Instant},
        };
        let directory =
            std::env::temp_dir().join(format!("ifw-key-reader-test-{}", std::process::id()));
        fs::DirBuilder::new()
            .mode(0o700)
            .create(&directory)
            .unwrap();
        let worker = directory.join("waiting-worker");
        fs::write(
            &worker,
            "#!/bin/sh\nprintf '%s' \"$$\" > \"$2\"\nexec sleep 30\n",
        )
        .unwrap();
        fs::set_permissions(&worker, fs::Permissions::from_mode(0o700)).unwrap();
        let readers = SavedKeyReaders::default();
        let (control, _commands) = Control::channel();
        let start = |name| {
            let marker = directory.join(name);
            let request = readers.start(
                worker.clone(),
                SelectedProfile {
                    path: marker.clone(),
                    selection: None,
                },
                String::new(),
                String::new(),
                control.clone(),
            );
            let deadline = Instant::now() + Duration::from_secs(5);
            loop {
                if let Some(pid) = fs::read_to_string(&marker)
                    .ok()
                    .and_then(|s| s.parse::<u32>().ok())
                {
                    break (request, PathBuf::from(format!("/proc/{pid}")));
                }
                assert!(Instant::now() < deadline, "test child did not start");
                thread::sleep(Duration::from_millis(5));
            }
        };
        let (first, first_process) = start("first");
        let (second, second_process) = start("second");
        drop(first);
        assert!(!readers.is_idle());
        drop(second);
        let deadline = Instant::now() + Duration::from_secs(5);
        while !readers.is_idle() {
            assert!(
                Instant::now() < deadline,
                "dismissed readers did not finish"
            );
            thread::park_timeout(Duration::from_millis(50));
        }
        assert!(!first_process.exists() && !second_process.exists());
        fs::remove_dir_all(directory).unwrap();
    }
}
