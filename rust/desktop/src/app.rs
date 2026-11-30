use crate::controller::{self, Action, Event, Running};
use crate::model::{Draft, media_summary};
use eframe::egui::{self, Ui};
use serde_json::{Map, Value, json};
use std::collections::VecDeque;
use std::path::PathBuf;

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

pub struct App {
    worker: PathBuf,
    profile: Option<PathBuf>,
    page: Page,
    draft: Option<Draft>,
    dirty: bool,
    selected: Option<usize>,
    picker: Option<(usize, std::sync::mpsc::Receiver<crate::picker::Selection>)>,
    running: Option<Running>,
    after_save: Option<Action>,
    stopping: bool,
    close_prompt: bool,
    quit_after_work: bool,
    allow_close: bool,
    remove_prompt: bool,
    reload_prompt: bool,
    status: String,
    error: bool,
    transfer: Option<String>,
    last_sync: Option<String>,
    log: VecDeque<String>,
}

impl App {
    pub fn new(ctx: egui::Context, worker: PathBuf, profile: Option<PathBuf>) -> Self {
        let mut app = Self {
            worker,
            profile,
            page: Page::Overview,
            draft: None,
            dirty: false,
            selected: None,
            picker: None,
            running: None,
            after_save: None,
            stopping: false,
            close_prompt: false,
            quit_after_work: false,
            allow_close: false,
            remove_prompt: false,
            reload_prompt: false,
            status: String::new(),
            error: false,
            transfer: None,
            last_sync: None,
            log: VecDeque::new(),
        };
        app.start(&ctx, Action::Describe);
        app
    }

    fn start(&mut self, ctx: &egui::Context, action: Action) {
        if self.running.is_some() {
            return;
        }
        let payload = if action == Action::Save {
            let Some(draft) = &self.draft else {
                return;
            };
            match draft.save_payload() {
                Ok(value) => Some(value),
                Err(e) => {
                    self.after_save = None;
                    self.notice(e.into(), true);
                    return;
                }
            }
        } else {
            None
        };
        self.status = match action {
            Action::Describe => "Opening profile…",
            Action::Save => "Saving configuration…",
            Action::Check => "Checking the saved connection…",
            Action::Scan => "Scanning watched folders…",
            Action::Watch => "Watching folders…",
        }
        .into();
        self.error = false;
        self.stopping = false;
        self.running = Some(controller::start(
            self.worker.clone(),
            self.profile.clone(),
            action,
            payload,
            ctx.clone(),
        ));
    }
    fn notice(&mut self, text: String, error: bool) {
        self.error = error;
        self.status.clone_from(&text);
        self.add_log(text);
    }
    fn add_log(&mut self, text: String) {
        if self.log.len() == 120 {
            self.log.pop_front();
        }
        self.log.push_back(text);
    }
    fn receive(&mut self, ctx: &egui::Context) {
        if let Some((index, selection)) = &self.picker {
            match selection.try_recv() {
                Ok(result) => {
                    let index = *index;
                    self.picker = None;
                    match result {
                        Ok(Some(path)) => {
                            if let Some(source) = self
                                .draft
                                .as_mut()
                                .and_then(|draft| draft.sources_mut().get_mut(index))
                            {
                                source["path"] = json!(path);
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
        while let Some(running) = self.running.as_ref() {
            let action = running.action;
            match running.events.try_recv() {
                Ok(Event::Report(value)) => self.report(action, value),
                Ok(Event::Finished(result)) => {
                    self.running = None;
                    self.stopping = false;
                    match result {
                        Err(e) => {
                            self.after_save = None;
                            self.notice(e, true);
                        }
                        Ok(()) => {
                            if action == Action::Watch && !self.error {
                                self.notice("Watching stopped".into(), false);
                            }
                            if action == Action::Save
                                && !self.error
                                && !self.quit_after_work
                                && let Some(next) = self.after_save.take()
                            {
                                self.start(ctx, next);
                            }
                        }
                    }
                    if self.quit_after_work && self.running.is_none() {
                        self.allow_close = true;
                        ctx.send_viewport_cmd(egui::ViewportCommand::Close);
                    }
                }
                Err(std::sync::mpsc::TryRecvError::Empty) => break,
                Err(std::sync::mpsc::TryRecvError::Disconnected) => {
                    self.running = None;
                    self.notice("The worker controller exited unexpectedly".into(), true);
                    break;
                }
            }
        }
    }
    fn report(&mut self, action: Action, report: Value) {
        match action {
            Action::Describe | Action::Save => match Draft::read(report) {
                Ok(draft) => {
                    self.selected = self
                        .selected
                        .filter(|i| *i < draft.sources().len())
                        .or_else(|| (!draft.sources().is_empty()).then_some(0));
                    self.last_sync = draft
                        .document
                        .get("lastSuccessfulSync")
                        .and_then(Value::as_str)
                        .map(str::to_owned);
                    self.draft = Some(draft);
                    self.dirty = false;
                    self.notice(
                        if action == Action::Describe {
                            "Profile opened"
                        } else {
                            "Configuration saved"
                        }
                        .into(),
                        false,
                    );
                }
                Err(e) => self.notice(e.into(), true),
            },
            Action::Check => {
                let ok = report["ok"].as_bool() == Some(true);
                let mut message = if ok {
                    "Connection check passed"
                } else {
                    "Connection check failed"
                }
                .to_owned();
                if let Some(state) = report["apiKeyState"].as_str() {
                    message.push_str(&format!(" · API key {state}"));
                }
                if let Some(permissions) = report["permissions"].as_array() {
                    for permission in permissions {
                        if let (Some(name), Some(state)) =
                            (permission["name"].as_str(), permission["state"].as_str())
                        {
                            self.add_log(format!("{name} · {state}"));
                        }
                    }
                }
                self.notice(message, !ok);
            }
            Action::Scan | Action::Watch => {
                if let Some(stamp) = report["lastSuccessfulSync"].as_str() {
                    self.last_sync = Some(stamp.into());
                }
                let summary = media_summary(&report);
                self.transfer = Some(summary.clone());
                let mut failed = report["failed"].as_u64().unwrap_or_default() > 0;
                if let Some(errors) = report["errors"].as_array() {
                    for message in errors.iter().filter_map(Value::as_str) {
                        self.add_log(message.into());
                        failed = true;
                    }
                }
                self.notice(summary, failed);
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
    fn overview(&mut self, ui: &mut Ui) {
        let Some(draft) = &self.draft else {
            if self.running.is_none() && ui.button("Open profile again").clicked() {
                self.start(ui.ctx(), Action::Describe);
            }
            return;
        };
        let count = draft.sources().len();
        let server = draft.document["serverUrl"].as_str().unwrap_or_default();
        ui.label(if server.is_empty() {
            "No Immich server configured"
        } else {
            server
        });
        if count > 0 {
            ui.label(format!("Watched folders: {count}"));
        }
        let has_connection = draft
            .document
            .get("hasApiKey")
            .and_then(Value::as_bool)
            .unwrap_or(false)
            && !server.is_empty();
        ui.add_space(8.0);
        if !has_connection && ui.button("Set up connection").clicked() {
            self.page = Page::Connection;
        }
        if count == 0 && ui.button("Add watched folder").clicked() {
            self.add_folder();
        }
        let watch = self
            .running
            .as_ref()
            .is_some_and(|r| r.action == Action::Watch);
        ui.horizontal_wrapped(|ui| {
            if watch {
                if ui
                    .add_enabled(!self.stopping, egui::Button::new("Stop watching"))
                    .clicked()
                {
                    self.stop();
                }
                if ui.button("Minimize").clicked() {
                    ui.ctx()
                        .send_viewport_cmd(egui::ViewportCommand::Minimized(true));
                }
            } else {
                let ready = self.running.is_none() && !self.dirty && has_connection && count > 0;
                if ui
                    .add_enabled(ready, egui::Button::new("Start watching"))
                    .clicked()
                {
                    self.start(ui.ctx(), Action::Watch);
                }
                if ui
                    .add_enabled(ready, egui::Button::new("Scan once"))
                    .clicked()
                {
                    self.start(ui.ctx(), Action::Scan);
                }
            }
        });
        if let Some(stamp) = &self.last_sync {
            ui.label(format!("Last successful sync: {stamp}"));
        }
        if let Some(summary) = &self.transfer {
            ui.add_space(8.0);
            ui.strong("Last scan");
            ui.label(summary);
        }
        ui.add_space(16.0);
        ui.separator();
        ui.heading("Activity log");
        for line in self.log.iter().rev() {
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
        if ui.button("Add folder").clicked() {
            self.add_folder();
        }
        let Some(draft) = &mut self.draft else {
            return;
        };
        if draft.sources().is_empty() {
            ui.label("No folders configured");
            return;
        }
        ui.add_space(6.0);
        for (index, source) in draft.sources().iter().enumerate() {
            let path = source["path"].as_str().unwrap_or_default();
            let label = if path.is_empty() { "New folder" } else { path };
            ui.selectable_value(&mut self.selected, Some(index), label);
        }
        let Some(index) = self.selected else {
            return;
        };
        let Some(source) = draft
            .sources_mut()
            .get_mut(index)
            .and_then(Value::as_object_mut)
        else {
            return;
        };
        ui.separator();
        ui.push_id(index, |ui| {
            self.dirty |= text_field(
                ui,
                source,
                "path",
                "Local folder",
                "Full path to a folder",
                false,
            );
            if ui.button("Choose folder…").clicked() {
                self.picker = Some((index, crate::picker::start(frame, ui.ctx().clone())));
            }
            self.dirty |= text_field(ui, source, "albumName", "Immich album", "Album name", false);
            self.dirty |= choice(
                ui,
                source,
                "mode",
                "Synchronization mode",
                &[
                    ("uploadNew", "Upload new files"),
                    ("uploadAll", "Upload all files"),
                    ("sync", "Bidirectional sync"),
                ],
            );
            self.dirty |= toggle(ui, source, "includeSubdirectories", "Include subfolders");
            if source["mode"] != "sync" {
                self.dirty |= toggle(
                    ui,
                    source,
                    "deleteAfterUpload",
                    "Permanently delete local files after verified upload",
                );
            } else if source.get("deleteAfterUpload").and_then(Value::as_bool) == Some(true) {
                source.insert("deleteAfterUpload".into(), json!(false));
                self.dirty = true;
            }
            ui.collapsing("File filters", |ui| {
                self.dirty |= list_field(ui, source, "extensions", "File extensions");
                self.dirty |= list_field(ui, source, "excludeDirectories", "Excluded folders");
                self.dirty |= list_field(ui, source, "excludeFileNames", "Excluded filenames");
            });
            ui.add_space(10.0);
            if ui.button("Remove from watched folders").clicked() {
                self.remove_prompt = true;
            }
        });
    }
    fn connection(&mut self, ui: &mut Ui) {
        let Some(draft) = &mut self.draft else {
            return;
        };
        self.dirty |= text_field(
            ui,
            &mut draft.document,
            "serverUrl",
            "Immich API URL",
            "https://immich.example.com/api",
            false,
        );
        let label = ui.label("API key");
        let hint = if draft
            .document
            .get("hasApiKey")
            .and_then(Value::as_bool)
            .unwrap_or(false)
        {
            "Stored key · enter a new key to replace it"
        } else {
            "Enter API key"
        };
        self.dirty |= ui
            .add(
                egui::TextEdit::singleline(&mut draft.replacement_key)
                    .password(true)
                    .hint_text(hint)
                    .desired_width(f32::INFINITY),
            )
            .labelled_by(label.id)
            .changed();
        self.dirty |= toggle(
            ui,
            &mut draft.document,
            "allowInsecureHttp",
            "Allow an unencrypted HTTP connection",
        );
        ui.add_space(12.0);
        if ui
            .button(if self.dirty {
                "Save and check connection"
            } else {
                "Check saved connection"
            })
            .clicked()
        {
            if self.dirty {
                self.after_save = Some(Action::Check);
                self.start(ui.ctx(), Action::Save);
            } else {
                self.start(ui.ctx(), Action::Check);
            }
        }
    }
    fn settings(&mut self, ui: &mut Ui) {
        let Some(draft) = &mut self.draft else {
            return;
        };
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
            ("batchIntervalSeconds", "Scan interval (seconds)"),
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
                let label = ui.label(label);
                if ui
                    .add(egui::DragValue::new(&mut value).range(1..=i32::MAX))
                    .labelled_by(label.id)
                    .changed()
                {
                    draft.document.insert(key.into(), Value::from(value));
                    self.dirty = true;
                }
            });
        }
        ui.add_space(12.0);
        ui.strong("Profile directory");
        let path = self
            .profile
            .as_ref()
            .map(|p| p.display().to_string())
            .or_else(|| {
                draft
                    .document
                    .get("profile")
                    .and_then(Value::as_str)
                    .map(str::to_owned)
            })
            .unwrap_or_else(|| "Default prototype profile".into());
        ui.label(path);
    }
}

impl eframe::App for App {
    fn logic(&mut self, ctx: &egui::Context, _frame: &mut eframe::Frame) {
        self.receive(ctx);
    }

    fn ui(&mut self, ui: &mut Ui, frame: &mut eframe::Frame) {
        if ui.input(|i| i.viewport().close_requested())
            && !self.allow_close
            && (self.dirty || self.running.is_some())
        {
            ui.ctx()
                .send_viewport_cmd(egui::ViewportCommand::CancelClose);
            if !self.quit_after_work {
                self.close_prompt = true;
            }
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
                    ui.selectable_value(&mut self.page, page, page.title());
                }
            });
            ui.add_space(4.0);
        });
        egui::Panel::bottom("profile-actions").show(ui, |ui| {
            ui.add_space(4.0);
            ui.horizontal_wrapped(|ui| {
                if self.running.is_some() {
                    ui.spinner();
                }
                if self.error {
                    ui.colored_label(ui.visuals().error_fg_color, &self.status);
                } else {
                    ui.label(&self.status);
                }
                if self.dirty {
                    ui.strong("Unsaved changes");
                }
                if ui
                    .add_enabled(
                        self.dirty && self.running.is_none() && self.picker.is_none(),
                        egui::Button::new("Save changes"),
                    )
                    .clicked()
                {
                    self.start(ui.ctx(), Action::Save);
                }
                if self.error
                    && self.running.is_none()
                    && ui.button("Reload saved profile").clicked()
                {
                    if self.dirty {
                        self.reload_prompt = true;
                    } else {
                        self.start(ui.ctx(), Action::Describe);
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
                    ui.heading(self.page.title());
                    ui.add_space(6.0);
                    if self.page == Page::Overview {
                        self.overview(ui);
                    } else {
                        if self
                            .running
                            .as_ref()
                            .is_some_and(|r| r.action == Action::Watch)
                        {
                            ui.label("Stop watching on the Overview tab to edit this profile.");
                        }
                        ui.add_enabled_ui(
                            self.running.is_none() && self.picker.is_none() && self.draft.is_some(),
                            |ui| match self.page {
                                Page::Folders => self.folders(ui, frame),
                                Page::Connection => self.connection(ui),
                                Page::Settings => self.settings(ui),
                                Page::Overview => unreachable!(),
                            },
                        );
                    }
                });
        });
        if self.remove_prompt {
            egui::Modal::new(egui::Id::unique("remove-folder")).show(ui.ctx(), |ui| {
                ui.heading("Remove watched folder?");
                ui.label("Saving this change stops synchronization for this folder. Your local files stay in place.");
                ui.horizontal_wrapped(|ui| {
                    if ui.button("Keep folder").clicked() { self.remove_prompt = false; }
                    if ui.button("Remove folder").clicked() {
                        if let (Some(draft), Some(index)) = (&mut self.draft, self.selected) {
                            draft.sources_mut().remove(index);
                            self.selected = (!draft.sources().is_empty()).then(|| index.min(draft.sources().len() - 1)); self.dirty = true;
                        }
                        self.remove_prompt = false;
                    }
                });
            });
        }
        if self.reload_prompt {
            egui::Modal::new(egui::Id::unique("reload-profile")).show(ui.ctx(), |ui| {
                ui.heading("Discard unsaved changes?");
                ui.horizontal_wrapped(|ui| {
                    if ui.button("Keep editing").clicked() {
                        self.reload_prompt = false;
                    }
                    if ui.button("Reload saved settings").clicked() {
                        self.reload_prompt = false;
                        self.start(ui.ctx(), Action::Describe);
                    }
                });
            });
        }
        if self.close_prompt {
            egui::Modal::new(egui::Id::unique("quit")).show(ui.ctx(), |ui| {
                ui.heading("Close Immich Folder Watch?");
                if self.dirty {
                    ui.label("Closing discards unsaved settings.");
                }
                if self.running.is_some() {
                    ui.label("Work in progress will finish before the application exits.");
                }
                ui.horizontal_wrapped(|ui| {
                    if ui.button("Keep open").clicked() {
                        self.close_prompt = false;
                    }
                    if self
                        .running
                        .as_ref()
                        .is_some_and(|r| r.action == Action::Watch)
                        && ui.button("Keep watching minimized").clicked()
                    {
                        self.close_prompt = false;
                        ui.ctx()
                            .send_viewport_cmd(egui::ViewportCommand::Minimized(true));
                    }
                    if ui.button("Quit").clicked() {
                        self.close_prompt = false;
                        if self.running.is_some() {
                            self.quit_after_work = true;
                            self.stop();
                        } else {
                            self.allow_close = true;
                            ui.ctx().send_viewport_cmd(egui::ViewportCommand::Close);
                        }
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
    password: bool,
) -> bool {
    let Some(Value::String(text)) = object.get_mut(key) else {
        return false;
    };
    let label = ui.label(label);
    ui.add(
        egui::TextEdit::singleline(text)
            .password(password)
            .hint_text(hint)
            .desired_width(f32::INFINITY),
    )
    .labelled_by(label.id)
    .changed()
}

fn toggle(ui: &mut Ui, object: &mut Map<String, Value>, key: &str, label: &str) -> bool {
    let Some(Value::Bool(value)) = object.get_mut(key) else {
        return false;
    };
    ui.checkbox(value, label).changed()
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
    let selected = choices
        .iter()
        .find(|(entry, _)| *entry == value.as_str())
        .map_or(value.as_str(), |(_, title)| *title);
    let mut changed = false;
    egui::ComboBox::from_label(label)
        .selected_text(selected)
        .show_ui(ui, |ui| {
            for &(entry, title) in choices {
                if ui
                    .selectable_label(entry == value.as_str(), title)
                    .clicked()
                    && entry != value.as_str()
                {
                    *value = entry.to_owned();
                    changed = true;
                }
            }
        });
    changed
}

fn list_field(ui: &mut Ui, object: &mut Map<String, Value>, key: &str, label: &str) -> bool {
    let Some(Value::Array(values)) = object.get_mut(key) else {
        return false;
    };
    let id = ui.make_persistent_id(key);
    let mut text = ui.data(|d| d.get_temp::<String>(id)).unwrap_or_else(|| {
        values
            .iter()
            .filter_map(Value::as_str)
            .collect::<Vec<_>>()
            .join("\n")
    });
    let label = ui.label(label);
    let field = ui
        .add(
            egui::TextEdit::multiline(&mut text)
                .desired_rows(2)
                .desired_width(f32::INFINITY)
                .hint_text("One entry per line"),
        )
        .labelled_by(label.id);
    if field.changed() {
        *values = text
            .lines()
            .map(str::trim)
            .filter(|s| !s.is_empty())
            .map(|s| Value::String(s.into()))
            .collect();
    }
    if field.has_focus() {
        ui.data_mut(|d| d.insert_temp(id, text));
    } else {
        ui.data_mut(|d| d.remove::<String>(id));
    }
    field.changed()
}
