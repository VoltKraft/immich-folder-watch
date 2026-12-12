//! Elect the prototype editor on the desktop session bus and integrate with an available SNI host.
use crate::platform::{Command, Control};
use desktop_tray::linux::{Watcher, menu as dbusmenu};
use std::collections::HashMap;
use std::os::unix::ffi::OsStrExt;
use std::path::Path;
use std::sync::mpsc::TrySendError;
use std::sync::{Arc, Mutex};
use std::time::Duration;
use zbus::{
    Connection,
    connection::Builder,
    fdo, interface,
    object_server::SignalEmitter,
    zvariant::{ObjectPath, OwnedValue},
};

mod appearance;
mod appearance_style;
mod menu;
mod notices;
const APP_PATH: &str = "/io/github/voltkraft/ImmichFolderWatch/Prototype";
const INTERFACE: &str = "org.freedesktop.Application";
const FLATPAK_ID: &str = "io.github.voltkraft.immich-folder-watch";
const PORTABLE_ID: &str = "immich-folder-watch-prototype";
type PlatformData = HashMap<String, OwnedValue>;

pub(crate) fn desktop_app_id() -> &'static str {
    if Path::new("/.flatpak-info").is_file()
        && std::env::var_os("FLATPAK_ID").as_deref() == Some(std::ffi::OsStr::new(FLATPAK_ID))
    {
        FLATPAK_ID
    } else {
        PORTABLE_ID
    }
}

fn election_name(profile: &[u8], app_id: &str) -> String {
    // The full path travels in Activate. Hash it here to bound the bus name.
    let hash = profile.iter().fold(0xcbf29ce484222325_u64, |hash, b| {
        (hash ^ u64::from(*b)).wrapping_mul(0x100000001b3)
    });
    // Flatpak permits names under its application ID. Unpacked editors must
    // still reach running portable versions that registered the original name.
    let namespace = if app_id == FLATPAK_ID {
        FLATPAK_ID
    } else {
        "io.github.voltkraft.ImmichFolderWatch"
    };
    format!("{namespace}.Prototype.p{hash:016x}")
}

#[derive(Clone)]
struct Actions(Control);
impl Actions {
    fn send(&self, command: Command) -> fdo::Result<()> {
        self.0.send(command).map_err(|e| match e {
            TrySendError::Full(_) => fdo::Error::LimitsExceeded("Desktop busy".into()),
            TrySendError::Disconnected(_) => fdo::Error::Failed("Desktop closed".into()),
        })
    }
}

struct Application {
    control: Actions,
    profile: Vec<u8>,
}
#[interface(name = "org.freedesktop.Application")]
impl Application {
    fn activate(&self, data: PlatformData) -> fdo::Result<()> {
        if let Some(value) = data.get("ifw-profile") {
            let path: Vec<u8> = value
                .try_clone()
                .and_then(Vec::<u8>::try_from)
                .map_err(|_| fdo::Error::InvalidArgs("Invalid profile identity".into()))?;
            if path != self.profile {
                return Err(fdo::Error::Failed(
                    "Desktop belongs to another profile".into(),
                ));
            }
        }
        self.control.send(Command::Open)
    }
    fn activate_action(
        &self,
        name: &str,
        _parameter: Vec<OwnedValue>,
        _data: PlatformData,
    ) -> fdo::Result<()> {
        let command = match name {
            "open" => Command::Open,
            "close" => Command::Close,
            "restart" => Command::RestartWorker,
            "quit" => Command::Quit,
            _ => return Err(fdo::Error::InvalidArgs("Unknown desktop action".into())),
        };
        self.control.send(command)
    }
}
const ITEM_PATH: &str = "/StatusNotifierItem";
type Pixmap = (i32, i32, &'static [u8]);
struct Item(Actions, Arc<Mutex<String>>);
#[interface(name = "org.kde.StatusNotifierItem")]
impl Item {
    #[zbus(property)]
    fn id(&self) -> &str {
        "immich-folder-watch-prototype"
    }
    #[zbus(property)]
    fn title(&self) -> &str {
        "Immich Folder Watch"
    }
    #[zbus(property)]
    fn category(&self) -> &str {
        "ApplicationStatus"
    }
    #[zbus(property)]
    fn status(&self) -> &str {
        "Active"
    }
    #[zbus(property)]
    fn icon_pixmap(&self) -> Vec<Pixmap> {
        let mut input = include_bytes!("../../../tools/rust-qa/gui/src/tray-icon.argb").as_slice();
        [16, 22, 32, 48, 64]
            .into_iter()
            .map(|size| {
                let (image, rest) = input.split_at((size * size * 4) as usize);
                input = rest;
                (size, size, image)
            })
            .collect()
    }
    #[zbus(property(emits_changed_signal = "false"))]
    fn tool_tip(&self) -> (&'static str, Vec<Pixmap>, &'static str, String) {
        (
            "",
            Vec::new(),
            "Immich Folder Watch",
            self.1.lock().expect("tray tooltip").clone(),
        )
    }
    #[zbus(signal)]
    async fn new_tool_tip(emitter: &SignalEmitter<'_>) -> zbus::Result<()>;
    #[zbus(property)]
    fn menu(&self) -> ObjectPath<'static> {
        ObjectPath::from_static_str_unchecked(dbusmenu::PATH)
    }
    #[zbus(property)]
    fn item_is_menu(&self) -> bool {
        false
    }
    fn activate(&self, _x: i32, _y: i32) -> fdo::Result<()> {
        self.0.send(Command::Open)
    }
    fn secondary_activate(&self, _x: i32, _y: i32) -> fdo::Result<()> {
        self.0.send(Command::Open)
    }
    fn context_menu(&self, _x: i32, _y: i32) {}
}

pub(crate) struct Primary {
    tooltip: Arc<Mutex<String>>,
    language: std::sync::Arc<std::sync::Mutex<(u32, bool)>>,
    appearance: std::sync::Arc<std::sync::Mutex<appearance::Appearance>>,
    last_appearance: Option<appearance::Appearance>,
    _appearance_monitor: Option<appearance::Monitor>,
    watcher: Watcher,
    notices: notices::Notices,
    _connection: Connection,
}
impl Primary {
    pub(crate) fn set_tooltip(&self, text: String) {
        let mut tooltip = self.tooltip.lock().expect("tray tooltip");
        if *tooltip == text {
            return;
        }
        *tooltip = text;
        drop(tooltip);
        let bus = self._connection.clone();
        self._connection
            .executor()
            .spawn(
                async move {
                    if let Ok(emitter) = SignalEmitter::new(&bus, ITEM_PATH) {
                        let _ = Item::new_tool_tip(&emitter).await;
                    }
                },
                "tray tooltip change",
            )
            .detach();
    }
    pub(crate) fn notify(&self, notice: crate::notifications::Notice, german: bool) {
        self.notices.send(notice, german);
    }
    pub(crate) fn attach(&mut self, cc: &eframe::CreationContext<'_>) {
        self.last_appearance = None;
        self.apply_appearance(&cc.egui_ctx);
    }
    pub(crate) fn apply_appearance(&mut self, ctx: &eframe::egui::Context) {
        let state = *self.appearance.lock().expect("desktop appearance");
        if self.last_appearance != Some(state) {
            appearance_style::apply(ctx, state);
            self.last_appearance = Some(state);
        }
    }
    pub(crate) fn set_german(&self, german: bool) {
        let mut state = self.language.lock().expect("tray menu labels");
        if state.1 != german {
            state.0 = state.0.wrapping_add(1);
            state.1 = german;
            dbusmenu::layout_changed(&self._connection, state.0);
        }
    }
    pub(crate) fn tray_available(&self) -> bool {
        self.watcher.available()
    }
}

pub(crate) fn elect(
    profile: &Path,
    background: bool,
    control: Control,
) -> Result<Option<Primary>, String> {
    futures_lite::future::block_on(election(profile, background, control))
        .map_err(|e| e.to_string())
}

async fn election(
    path: &Path,
    background: bool,
    control: Control,
) -> Result<Option<Primary>, Box<dyn std::error::Error>> {
    let profile = path.as_os_str().as_bytes().to_vec();
    let name = election_name(&profile, desktop_app_id());
    let action = Actions(control.clone());
    let tooltip = Arc::new(Mutex::new(
        crate::model::TrayStatus::new(crate::language::system_german(), None, false, None, 0)
            .text(),
    ));
    let language =
        std::sync::Arc::new(std::sync::Mutex::new((1, crate::language::system_german())));
    let connection = Builder::session()?
        .method_timeout(Duration::from_secs(3))
        .serve_at(
            APP_PATH,
            Application {
                control: action.clone(),
                profile: profile.clone(),
            },
        )?
        .serve_at(dbusmenu::PATH, menu::new(action.clone(), language.clone()))?
        .serve_at(ITEM_PATH, Item(action, tooltip.clone()))?
        .build()
        .await?;
    match connection
        .request_name_with_flags(name.as_str(), fdo::RequestNameFlags::DoNotQueue.into())
        .await
    {
        Ok(fdo::RequestNameReply::PrimaryOwner) => {}
        Err(zbus::Error::NameTaken) => {
            if !background {
                let owner = fdo::DBusProxy::new(&connection)
                    .await?
                    .get_name_owner(name.as_str().try_into()?)
                    .await?;
                let mut data = PlatformData::new();
                data.insert(
                    "ifw-profile".into(),
                    zbus::zvariant::Value::from(profile).try_into()?,
                );
                let reply = connection
                    .call_method(
                        Some(owner.as_str()),
                        APP_PATH,
                        Some(INTERFACE),
                        "Activate",
                        &data,
                    )
                    .await?;
                if reply.header().sender().map(|s| s.as_str()) != Some(owner.as_str())
                    || !reply.body().is_empty()
                {
                    return Err("Invalid activation acknowledgement".into());
                }
            }
            return Ok(None);
        }
        Err(error) => return Err(error.into()),
        Ok(_) => return Err("Unexpected desktop election result".into()),
    }
    let appearance = std::sync::Arc::new(std::sync::Mutex::new(appearance::Appearance::default()));
    let state = appearance.clone();
    let wake = control.clone();
    let appearance_monitor = appearance::Monitor::start(move |value| {
        *state.lock().expect("desktop appearance") = value;
        wake.notify();
    })
    .ok();
    let notices = notices::Notices::start(&connection, control.clone());
    let watcher = Watcher::start(&connection, name, move |_| {
        let _ = control.send(Command::TrayStatusChanged);
    })
    .await;
    Ok(Some(Primary {
        tooltip,
        language,
        appearance,
        last_appearance: None,
        _appearance_monitor: appearance_monitor,
        watcher,
        notices,
        _connection: connection,
    }))
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn portable_election_can_activate_preexisting_versions() {
        assert_eq!(
            election_name(b"/tmp/demo", PORTABLE_ID),
            "io.github.voltkraft.ImmichFolderWatch.Prototype.pb586f966ebdc4713"
        );
    }

    #[test]
    fn installed_profiles_own_distinct_names_inside_their_flatpak_namespace() {
        let name = election_name(b"/tmp/demo", FLATPAK_ID);
        assert_eq!(
            name,
            "io.github.voltkraft.immich-folder-watch.Prototype.pb586f966ebdc4713"
        );
        assert!(zbus::names::WellKnownName::try_from(name.as_str()).is_ok());
        assert_ne!(name, election_name(b"/tmp/another", FLATPAK_ID));
    }
}
