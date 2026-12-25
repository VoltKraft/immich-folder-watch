use super::{Dispatch, Event};
use desktop_tray::linux::{Watcher, menu};
use futures_lite::future::{self, block_on};
use std::{collections::HashMap, time::Duration};
use zbus::{
    Connection,
    connection::Builder,
    fdo, interface,
    zvariant::{ObjectPath, OwnedValue},
};

const APP_PATH: &str = "/org/example/JobNotebook";
const APPLICATION: &str = "org.freedesktop.Application";
const ITEM_PATH: &str = "/StatusNotifierItem";
type PlatformData = HashMap<String, OwnedValue>;

fn name(key: &str) -> String {
    format!("org.example.JobNotebook.p{key}")
}

struct Application(Dispatch);
#[interface(name = "org.freedesktop.Application")]
impl Application {
    fn activate(&self, _platform_data: PlatformData) {
        (self.0)(Event::Open);
    }
}

struct Item(Dispatch);
#[interface(name = "org.kde.StatusNotifierItem")]
impl Item {
    #[zbus(property)]
    fn category(&self) -> &'static str {
        "ApplicationStatus"
    }
    #[zbus(property)]
    fn id(&self) -> &'static str {
        "job-notebook"
    }
    #[zbus(property)]
    fn title(&self) -> &'static str {
        "Job Notebook"
    }
    #[zbus(property)]
    fn status(&self) -> &'static str {
        "Active"
    }
    #[zbus(property)]
    fn icon_name(&self) -> &'static str {
        "accessories-text-editor"
    }
    #[zbus(property)]
    fn menu(&self) -> ObjectPath<'static> {
        ObjectPath::from_static_str_unchecked(menu::PATH)
    }
    #[zbus(property)]
    fn item_is_menu(&self) -> bool {
        false
    }
    fn activate(&self, _x: i32, _y: i32) {
        (self.0)(Event::Open);
    }
    fn secondary_activate(&self, _x: i32, _y: i32) {
        (self.0)(Event::Open);
    }
    fn context_menu(&self, _x: i32, _y: i32) {}
}

pub struct Tray {
    registration: Option<(Watcher, Connection)>,
}

impl Drop for Tray {
    fn drop(&mut self) {
        if let Some((watcher, connection)) = self.registration.take() {
            drop(watcher);
            // Give the triggering menu call time to deliver its reply before
            // this process exits. Additional bus clients cannot stall shutdown.
            block_on(future::or(connection.graceful_shutdown(), async {
                async_io::Timer::after(Duration::from_secs(3)).await;
            }));
        }
    }
}

pub(super) fn activate_existing(key: &str, background: bool) -> zbus::Result<bool> {
    block_on(async {
        let connection = Builder::session()?
            .method_timeout(Duration::from_secs(3))
            .build()
            .await?;
        let bus = fdo::DBusProxy::new(&connection).await?;
        let service = name(key);
        let owner = match bus.get_name_owner(service.as_str().try_into()?).await {
            Ok(owner) => owner,
            Err(fdo::Error::NameHasNoOwner(_)) => return Ok(false),
            Err(error) => return Err(error.into()),
        };
        if !background {
            let reply = connection
                .call_method(
                    Some(owner.as_str()),
                    APP_PATH,
                    Some(APPLICATION),
                    "Activate",
                    &PlatformData::new(),
                )
                .await?;
            if !reply.body().is_empty()
                || reply.header().sender().map(|s| s.as_str()) != Some(owner.as_str())
            {
                return Err(zbus::Error::Failure(
                    "Invalid activation acknowledgement".into(),
                ));
            }
        }
        Ok(true)
    })
}

pub(super) fn start(key: &str, dispatch: Dispatch) -> zbus::Result<Tray> {
    block_on(async {
        let menu_actions = dispatch.clone();
        let menu = menu::Menu::new(
            || (1, &["Open", "Quit"]),
            move |id| {
                match id {
                    1 => menu_actions(Event::Open),
                    2 => menu_actions(Event::Quit),
                    _ => (),
                }
                Ok(())
            },
        );
        let name = name(key);
        let connection = Builder::session()?
            .method_timeout(Duration::from_secs(3))
            .serve_at(APP_PATH, Application(dispatch.clone()))?
            .serve_at(ITEM_PATH, Item(dispatch.clone()))?
            .serve_at(menu::PATH, menu)?
            .build()
            .await?;
        let reply = connection
            .request_name_with_flags(name.as_str(), fdo::RequestNameFlags::DoNotQueue.into())
            .await?;
        if reply != fdo::RequestNameReply::PrimaryOwner {
            return Err(zbus::Error::NameTaken);
        }
        let watcher = Watcher::start(&connection, name, move |available| {
            dispatch(Event::Available(available))
        })
        .await;
        Ok(Tray {
            registration: Some((watcher, connection)),
        })
    })
}
