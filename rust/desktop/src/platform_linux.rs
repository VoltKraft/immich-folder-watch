//! Elect the prototype editor on the desktop session bus and integrate with an available SNI host.
use crate::platform::{Command, Control};
use std::collections::HashMap;
use std::os::unix::ffi::OsStrExt;
use std::path::Path;
use std::sync::atomic::Ordering;
use std::sync::mpsc::TrySendError;
use std::time::Duration;
use zbus::{
    Connection,
    connection::Builder,
    fdo, interface,
    zvariant::{ObjectPath, OwnedValue},
};

mod menu;
mod watcher;
const WATCHER: &str = "org.kde.StatusNotifierWatcher";
const APP_PATH: &str = "/io/github/voltkraft/ImmichFolderWatch/Prototype";
const INTERFACE: &str = "org.freedesktop.Application";
type PlatformData = HashMap<String, OwnedValue>;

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
struct Item(Actions);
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
    fn icon_pixmap(&self) -> Vec<(i32, i32, &'static [u8])> {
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
    #[zbus(property)]
    fn menu(&self) -> ObjectPath<'static> {
        ObjectPath::from_static_str_unchecked(menu::PATH)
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
    watcher: watcher::Watcher,
    _connection: Connection,
}
impl Primary {
    pub(crate) fn attach(&mut self, _cc: &eframe::CreationContext<'_>) {}
    pub(crate) fn tray_available(&self) -> bool {
        self.watcher.available.load(Ordering::Acquire)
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
    // A bounded bus-name component; the Activate request separately confirms the complete path.
    let hash = profile.iter().fold(0xcbf29ce484222325_u64, |hash, b| {
        (hash ^ u64::from(*b)).wrapping_mul(0x100000001b3)
    });
    let name = format!("io.github.voltkraft.ImmichFolderWatch.Prototype.p{hash:016x}");
    let action = Actions(control.clone());
    let connection = Builder::session()?
        .method_timeout(Duration::from_secs(3))
        .serve_at(
            APP_PATH,
            Application {
                control: action.clone(),
                profile: profile.clone(),
            },
        )?
        .serve_at(menu::PATH, menu::Menu(action.clone()))?
        .serve_at("/StatusNotifierItem", Item(action))?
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
    let watcher = watcher::Watcher::start(&connection, control, name).await;
    Ok(Some(Primary {
        watcher,
        _connection: connection,
    }))
}
