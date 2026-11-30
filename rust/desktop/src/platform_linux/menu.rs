//! Export the shipping Linux tray menu on the elected application's connection.
use super::{Actions, Command};
use std::collections::HashMap;
use zbus::object_server::SignalEmitter;
use zbus::zvariant::{OwnedValue, Value};
use zbus::{DBusError, fdo, interface};

pub(super) const PATH: &str = "/StatusNotifierItem/Menu";
const IDS: [i32; 3] = [1, 2, 3];
type Properties = HashMap<&'static str, Value<'static>>;
type Layout = (i32, Properties, Vec<Value<'static>>);

#[derive(Debug, DBusError)]
#[zbus(prefix = "com.canonical.dbusmenu.Error")]
enum PropertyError {
    InvalidProperty(String),
    #[zbus(error)]
    ZBus(zbus::Error),
}

pub(super) struct Menu(
    pub(super) Actions,
    pub(super) std::sync::Arc<std::sync::Mutex<(u32, bool)>>,
);
impl Menu {
    fn snapshot(&self) -> (u32, bool) {
        *self.1.lock().expect("tray menu labels")
    }
    fn properties(id: i32, names: &[&str], german: bool) -> Properties {
        let props = match id {
            0 => Properties::from([("children-display", "submenu".into())]),
            1..=3 => {
                let labels = if german {
                    ["GUI öffnen", "Neustart", "Beenden"]
                } else {
                    ["Open GUI", "Restart", "Quit"]
                };
                Properties::from([
                    ("label", labels[(id - 1) as usize].into()),
                    ("enabled", true.into()),
                    ("visible", true.into()),
                ])
            }
            _ => Properties::new(),
        };
        if names.is_empty() {
            return props;
        }
        props
            .into_iter()
            .filter(|(name, _)| names.contains(name))
            .collect()
    }

    fn activate(&self, id: i32, event: &str) -> fdo::Result<()> {
        if event != "clicked" {
            return Ok(());
        }
        let command = match id {
            1 => Command::Open,
            2 => Command::RestartWorker,
            3 => Command::Quit,
            _ => return Ok(()),
        };
        self.0.send(command)
    }
}

#[interface(name = "com.canonical.dbusmenu")]
impl Menu {
    #[zbus(out_args("revision", "layout"))]
    fn get_layout(
        &self,
        parent_id: i32,
        recursion_depth: i32,
        property_names: Vec<&str>,
    ) -> (u32, Layout) {
        let (revision, german) = self.snapshot();
        let props = Self::properties(parent_id, &property_names, german);
        let mut children = Vec::new();
        if parent_id == 0 && recursion_depth != 0 {
            for id in IDS {
                let child: Layout = (
                    id,
                    Self::properties(id, &property_names, german),
                    Vec::new(),
                );
                children.push(child.into());
            }
        }
        (revision, (parent_id, props, children))
    }

    fn get_group_properties(
        &self,
        mut ids: Vec<i32>,
        property_names: Vec<&str>,
    ) -> Vec<(i32, Properties)> {
        let (_, german) = self.snapshot();
        if ids.is_empty() {
            ids.extend(0..=3);
        }
        ids.into_iter()
            .map(|id| (id, Self::properties(id, &property_names, german)))
            .collect()
    }

    fn get_property(&self, id: i32, name: &str) -> Result<Value<'static>, PropertyError> {
        Self::properties(id, &[name], self.snapshot().1)
            .remove(name)
            .ok_or_else(|| PropertyError::InvalidProperty("Unknown menu item property".into()))
    }

    fn event(
        &self,
        id: i32,
        event_id: &str,
        _data: OwnedValue,
        _timestamp: u32,
    ) -> fdo::Result<()> {
        self.activate(id, event_id)
    }
    fn event_group(&self, events: Vec<(i32, &str, OwnedValue, u32)>) -> Vec<i32> {
        events
            .into_iter()
            .filter_map(|(id, event, _, _)| self.activate(id, event).err().map(|_| id))
            .collect()
    }

    fn about_to_show(&self, _id: i32) -> bool {
        false
    }
    #[zbus(out_args("updates_needed", "id_errors"))]
    fn about_to_show_group(&self, _ids: Vec<i32>) -> (Vec<i32>, Vec<i32>) {
        (Vec::new(), Vec::new())
    }

    #[zbus(property)]
    fn version(&self) -> u32 {
        3
    }
    #[zbus(property)]
    fn text_direction(&self) -> &'static str {
        "ltr"
    }
    #[zbus(property)]
    fn status(&self) -> &'static str {
        "normal"
    }
    #[zbus(property)]
    fn icon_theme_path(&self) -> Vec<&'static str> {
        Vec::new()
    }

    #[zbus(signal)]
    async fn layout_updated(
        emitter: &SignalEmitter<'_>,
        revision: u32,
        parent: i32,
    ) -> zbus::Result<()>;
}

pub(super) fn language_changed(bus: &zbus::Connection, revision: u32) {
    let conn = bus.clone();
    bus.executor()
        .spawn(
            async move {
                if let Ok(emitter) = SignalEmitter::new(&conn, PATH) {
                    let _ = Menu::layout_updated(&emitter, revision, 0).await;
                }
            },
            "tray language change",
        )
        .detach();
}
