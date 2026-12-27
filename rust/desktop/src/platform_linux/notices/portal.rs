//! Sandboxed editors send and receive notifications through the desktop portal.
use super::{Command, Issued, Notice, Post};
use std::collections::HashMap;
use zbus::{
    Connection, Message, fdo,
    zvariant::{OwnedValue, Value},
};

pub(super) const SERVICE: &str = "org.freedesktop.portal.Desktop";
pub(super) const PATH: &str = "/org/freedesktop/portal/desktop";
pub(super) const INTERFACE: &str = "org.freedesktop.portal.Notification";

// Portal IDs are chosen by the app and shared across all its profiles. Keep
// replacements local to the posting connection and never expose profile paths.
pub(super) struct Session {
    access: String,
    failed: String,
    completed: String,
}

impl Session {
    pub(super) fn new(bus: &Connection) -> zbus::Result<Self> {
        let name = bus
            .unique_name()
            .ok_or_else(|| zbus::Error::Failure("Missing session bus name".into()))?;
        Ok(Self::named(name.as_str()))
    }

    fn named(name: &str) -> Self {
        let suffix = name.trim_start_matches(':');
        Self {
            access: format!("access-{suffix}"),
            failed: format!("sync-{suffix}"),
            completed: format!("completed-{suffix}"),
        }
    }

    pub(super) fn action(&self, message: &Message, issued: &Issued) -> Option<u32> {
        let body = message.body();
        let (id, action, _) = body.deserialize::<(&str, &str, Vec<OwnedValue>)>().ok()?;
        let command = if id == self.access {
            Command::OpenConnection
        } else if id == self.failed {
            Command::OpenOverview
        } else {
            return None;
        };
        let generation = issued.active_id(command)?;
        (action == action_name(generation)).then_some(generation)
    }

    pub(super) async fn post(
        &self,
        bus: &Connection,
        daemon: &fdo::DBusProxy<'_>,
        issued: &mut Issued,
        post: Post,
    ) -> zbus::Result<()> {
        let (id, action) = match post.notice {
            Notice::Access => (&self.access, Some(Command::OpenConnection)),
            Notice::Failed => (&self.failed, Some(Command::OpenOverview)),
            Notice::Completed => (&self.completed, None),
        };
        // Never reuse a generation, even if a subscription has to be renewed.
        let generation = u32::try_from(post.serial)
            .map_err(|_| zbus::Error::Failure("Notification IDs exhausted".into()))?;
        let reply = bus
            .call_method(
                Some(SERVICE),
                PATH,
                Some(INTERFACE),
                "AddNotification",
                &(id, fields(post.notice, post.german, generation)),
            )
            .await?;
        let owner = daemon.get_name_owner(SERVICE.try_into()?).await?;
        if !reply.body().is_empty()
            || !reply
                .header()
                .sender()
                .is_some_and(|sender| owner == *sender)
        {
            return Err(zbus::Error::Failure(
                "Invalid portal notification acknowledgement".into(),
            ));
        }
        if let Some(command) = action {
            issued.remember(owner.as_str(), generation, command);
        }
        Ok(())
    }
}

// A replacement keeps the visible notification ID. Give its click a fresh
// name so a signal queued before AddNotification returned cannot consume it.
fn action_name(generation: u32) -> String {
    format!("ifw-open-{generation}")
}

fn fields(notice: Notice, german: bool, generation: u32) -> HashMap<&'static str, Value<'static>> {
    let mut fields = HashMap::from([
        ("title", Value::from("Immich Folder Watch")),
        ("body", Value::from(notice.text(german))),
    ]);
    if notice != Notice::Completed {
        // An app.* action activates an app-wide D-Bus service. Request a
        // signal on the issuing connection so the correct editor is opened.
        fields.insert("default-action", Value::from(action_name(generation)));
    }
    fields
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn only_warnings_have_a_default_action() {
        for german in [true, false] {
            for notice in [Notice::Access, Notice::Failed, Notice::Completed] {
                let values = fields(notice, german, 27);
                assert_eq!(values["body"], Value::from(notice.text(german)));
                assert_eq!(
                    values.get("default-action"),
                    (notice != Notice::Completed)
                        .then_some(Value::from("ifw-open-27"))
                        .as_ref()
                );
            }
        }
    }

    #[test]
    fn portal_actions_are_limited_to_the_sending_editor_and_warning() -> zbus::Result<()> {
        let session = Session::named(":1.57");
        let other = Session::named(":1.58");
        let signal = || Message::signal(PATH, INTERFACE, "ActionInvoked");
        let activate = |id: &str, action: &str| {
            signal()?.build(&(id, action, vec![Value::from("platform data")]))
        };
        let mut issued = Issued::default();
        let access = activate(&session.access, "ifw-open-1")?;
        assert_eq!(session.action(&access, &issued), None);
        issued.remember(":1.3", 1, Command::OpenConnection);
        issued.remember(":1.3", 2, Command::OpenOverview);
        assert_eq!(session.action(&access, &issued), Some(1));
        assert_eq!(other.action(&access, &issued), None);
        assert_eq!(
            session.action(&activate(&session.failed, "ifw-open-2")?, &issued),
            Some(2)
        );
        assert_eq!(
            session.action(&activate(&session.failed, "ifw-open-1")?, &issued),
            None
        );
        assert_eq!(
            session.action(&activate(&session.completed, "ifw-open-1")?, &issued),
            None
        );
        assert_eq!(
            session.action(&activate(&session.access, "other")?, &issued),
            None
        );
        assert_eq!(
            session.action(&signal()?.build(&("sync-1.57", "ifw-open-2"))?, &issued),
            None
        );
        Ok(())
    }

    #[test]
    fn a_queued_click_cannot_consume_the_replacement_warning() -> zbus::Result<()> {
        let session = Session::named(":1.57");
        let mut issued = Issued::default();
        let invoke = |generation| {
            Message::signal(PATH, INTERFACE, "ActionInvoked")?.build(&(
                &session.failed,
                action_name(generation),
                Vec::<Value>::new(),
            ))
        };
        issued.remember(":1.3", 21, Command::OpenOverview);
        let queued = invoke(21)?;
        issued.remember(":1.3", 22, Command::OpenOverview);
        assert_eq!(session.action(&queued, &issued), None);
        let current = invoke(22)?;
        assert_eq!(session.action(&current, &issued), Some(22));
        assert_eq!(issued.take(":1.3", 22), Some(Command::OpenOverview));
        assert_eq!(session.action(&current, &issued), None);
        Ok(())
    }
}
