//! A flat, left-to-right DBusMenu with application-defined action labels and dispatch.
use std::collections::HashMap;
use zbus::object_server::SignalEmitter;
use zbus::zvariant::{OwnedValue, Value};
use zbus::{DBusError, fdo, interface};

/// Conventional DBusMenu object path on the application connection.
pub const PATH: &str = "/StatusNotifierItem/Menu";
type Properties = HashMap<&'static str, Value<'static>>;
type Layout = (i32, Properties, Vec<Value<'static>>);

#[derive(Debug, DBusError)]
#[zbus(prefix = "com.canonical.dbusmenu.Error")]
enum PropertyError {
    InvalidProperty(String),
    #[zbus(error)]
    ZBus(zbus::Error),
}

type Labels = &'static [&'static str];

/// The menu root has ID zero. Action IDs start at one in display order.
pub struct Menu {
    labels: Box<dyn Fn() -> (u32, Labels) + Send + Sync>,
    clicked: Box<dyn Fn(i32) -> fdo::Result<()> + Send + Sync>,
}
impl Menu {
    /// Supply one coherent layout revision and its labels on every property read.
    pub fn new(
        labels: impl Fn() -> (u32, Labels) + Send + Sync + 'static,
        clicked: impl Fn(i32) -> fdo::Result<()> + Send + Sync + 'static,
    ) -> Self {
        Self {
            labels: Box::new(labels),
            clicked: Box::new(clicked),
        }
    }
    fn properties(id: i32, names: &[&str], labels: Labels) -> Properties {
        let props = match id {
            0 => Properties::from([("children-display", "submenu".into())]),
            n if n > 0 && n as usize <= labels.len() => Properties::from([
                ("label", labels[(id - 1) as usize].into()),
                ("enabled", true.into()),
                ("visible", true.into()),
            ]),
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
        if id > 0 && id as usize <= (self.labels)().1.len() {
            (self.clicked)(id)?;
        }
        Ok(())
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
        let (revision, labels) = (self.labels)();
        let props = Self::properties(parent_id, &property_names, labels);
        let mut children = Vec::new();
        if parent_id == 0 && recursion_depth != 0 {
            for id in 1..=labels.len() as i32 {
                let child: Layout = (
                    id,
                    Self::properties(id, &property_names, labels),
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
        let (_, labels) = (self.labels)();
        if ids.is_empty() {
            ids.extend(0..=labels.len() as i32);
        }
        ids.into_iter()
            .map(|id| (id, Self::properties(id, &property_names, labels)))
            .collect()
    }

    fn get_property(&self, id: i32, name: &str) -> Result<Value<'static>, PropertyError> {
        Self::properties(id, &[name], (self.labels)().1)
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

/// Notify connected hosts after the application changes its labels.
pub fn layout_changed(bus: &zbus::Connection, revision: u32) {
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
