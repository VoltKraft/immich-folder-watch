//! Notification actions belong to the editor connection that issued the notice.
use super::{Command, Control};
use crate::notifications::{Notice, Outbox, Post};
use futures_lite::{StreamExt, future};
use std::{
    collections::HashMap,
    sync::{Arc, Mutex},
    task::{Poll, Waker},
};
use zbus::{Connection, Message, Proxy, Task, fdo, zvariant::Value};

const SERVICE: &str = "org.freedesktop.Notifications";
const PATH: &str = "/org/freedesktop/Notifications";
mod portal;

#[derive(Default)]
struct Pending {
    notices: Outbox,
    wake: Option<Waker>,
}

pub(super) struct Notices {
    pending: Arc<Mutex<Pending>>,
    control: Control,
    _observer: Task<()>,
}

impl Notices {
    pub(super) fn start(connection: &Connection, control: Control) -> Self {
        let pending = Arc::<Mutex<Pending>>::default();
        let requests = pending.clone();
        let bus = connection.clone();
        let receiver = control.clone();
        let observer = connection.executor().spawn(
            async move {
                loop {
                    // Set up subscriptions on demand. A denied or interrupted
                    // subscription may become available on a later request.
                    let first = next_post(&requests).await;
                    if observe(&bus, &requests, &receiver, first).await.is_err() {
                        receiver.finish_notification(first, false);
                        eprintln!("Desktop notification observation ended.");
                    }
                }
            },
            "desktop notification actions",
        );
        Self {
            pending,
            control,
            _observer: observer,
        }
    }

    pub(super) fn send(&self, notice: Notice, german: bool) {
        let mut pending = self.pending.lock().expect("pending desktop notices");
        pending
            .notices
            .push(self.control.request_notification(notice, german));
        if let Some(wake) = pending.wake.take() {
            wake.wake();
        }
    }
}

enum Event {
    Post(Post),
    Signal(Message),
    OwnerLost(String),
    End,
}

async fn next_post(pending: &Mutex<Pending>) -> Post {
    future::poll_fn(|cx| {
        let mut queue = pending.lock().expect("pending desktop notices");
        if let Some(post) = queue.notices.pop() {
            return Poll::Ready(post);
        }
        queue.wake = Some(cx.waker().clone());
        Poll::Pending
    })
    .await
}

async fn observe(
    bus: &Connection,
    pending: &Mutex<Pending>,
    control: &Control,
    first: Post,
) -> zbus::Result<()> {
    let portal = if super::desktop_app_id() == super::FLATPAK_ID {
        Some(portal::Session::new(bus)?)
    } else {
        None
    };
    let (destination, path, interface) = if portal.is_some() {
        (portal::SERVICE, portal::PATH, portal::INTERFACE)
    } else {
        (SERVICE, PATH, SERVICE)
    };
    let daemon = fdo::DBusProxy::new(bus).await?;
    let mut owners = daemon
        .receive_name_owner_changed_with_args(&[(0, destination)])
        .await?;
    let service = Proxy::new(bus, destination, path, interface).await?;
    let mut signals = service.receive_all_signals().await?;
    let mut issued = Issued::default();
    let mut first = Some(first);
    loop {
        let changed = async {
            while let Some(change) = owners.next().await {
                if let Ok(args) = change.args()
                    && let Some(old) = args.old_owner().as_ref()
                {
                    return Event::OwnerLost(old.to_string());
                }
            }
            Event::End
        };
        let signal = async { signals.next().await.map_or(Event::End, Event::Signal) };
        let post = async { Event::Post(next_post(pending).await) };
        let event = match first.take() {
            Some(post) => Event::Post(post),
            None => future::or(changed, future::or(signal, post)).await,
        };
        match event {
            Event::End => return Ok(()),
            Event::OwnerLost(owner) => issued.forget(&owner),
            Event::Post(post) => {
                let accepted = match &portal {
                    Some(session) => session.post(bus, &daemon, &mut issued, post).await,
                    None => post_notice(bus, &daemon, &mut issued, post.notice, post.german).await,
                }
                .is_ok();
                control.finish_notification(post, accepted);
                if !accepted {
                    eprintln!("The desktop notification service did not accept a notification.");
                }
            }
            Event::Signal(signal) => {
                let header = signal.header();
                let Some(sender) = header.sender() else {
                    continue;
                };
                let Some(member) = header.member() else {
                    continue;
                };
                match member.as_str() {
                    "NotificationClosed" if portal.is_none() => {
                        if let Ok((id, _)) = signal.body().deserialize::<(u32, u32)>() {
                            issued.take(sender.as_str(), id);
                        }
                    }
                    "ActionInvoked" => {
                        let action = match &portal {
                            Some(session) => session.action(&signal, &issued),
                            None => signal
                                .body()
                                .deserialize::<(u32, &str)>()
                                .ok()
                                .and_then(|(id, action)| (action == "default").then_some(id)),
                        };
                        if let Some(id) = action
                            && let Some(command) = issued.take(sender.as_str(), id)
                            && daemon
                                .get_name_owner(destination.try_into()?)
                                .await
                                .is_ok_and(|owner| owner == *sender)
                        {
                            control.notification_action(command).await;
                        }
                    }
                    _ => {}
                }
            }
        }
    }
}

#[derive(Default)]
struct Issued {
    owner: String,
    actions: Vec<(u32, Command)>,
}

impl Issued {
    fn active_id(&self, command: Command) -> Option<u32> {
        self.actions
            .iter()
            .find(|(_, action)| *action == command)
            .map(|(id, _)| *id)
    }

    fn remember(&mut self, owner: &str, id: u32, command: Command) {
        if id == 0 {
            return;
        }
        if self.owner != owner {
            self.actions.clear();
            self.owner = owner.to_owned();
        }
        // Only the active sync and connection warnings have actions.
        self.actions
            .retain(|(previous, action)| *previous != id && *action != command);
        self.actions.push((id, command));
    }

    fn take(&mut self, owner: &str, id: u32) -> Option<Command> {
        if self.owner != owner {
            return None;
        }
        let index = self.actions.iter().position(|(issued, _)| *issued == id)?;
        Some(self.actions.remove(index).1)
    }

    fn forget(&mut self, owner: &str) {
        if self.owner == owner {
            self.actions.clear();
        }
    }
}

async fn post_notice(
    bus: &Connection,
    daemon: &fdo::DBusProxy<'_>,
    issued: &mut Issued,
    notice: Notice,
    german: bool,
) -> zbus::Result<()> {
    let command = match notice {
        Notice::Access => Some(Command::OpenConnection),
        Notice::Failed => Some(Command::OpenOverview),
        Notice::Completed => None,
    };
    let actions = if command.is_some() {
        vec!["default", if german { "Öffnen" } else { "Open" }]
    } else {
        Vec::new()
    };
    let hints = HashMap::from([("urgency", Value::from(u8::from(command.is_some())))]);
    // Replacement IDs belong to one service connection. Address a replacement
    // to that owner so a restarted service cannot receive a stale numeric ID.
    // A new notice uses the well-known name to allow normal service activation.
    let active = command.and_then(|action| issued.active_id(action));
    let (destination, replaces_id) = if let Some(id) = active {
        match daemon.get_name_owner(SERVICE.try_into()?).await {
            Ok(owner) if owner.as_str() == issued.owner => (issued.owner.as_str(), id),
            Ok(_) | Err(fdo::Error::NameHasNoOwner(_)) => (SERVICE, 0),
            Err(error) => return Err(error.into()),
        }
    } else {
        (SERVICE, 0)
    };
    let args = (
        "Immich Folder Watch",
        replaces_id,
        "folder-pictures",
        "Immich Folder Watch",
        notice.text(german),
        actions,
        hints,
        if command.is_some() { 0i32 } else { -1i32 },
    );
    // Both subscriptions exist before Notify. Signals arriving before its reply
    // stay queued until the issuing service and returned ID have been recorded.
    let reply = bus
        .call_method(Some(destination), PATH, Some(SERVICE), "Notify", &args)
        .await?;
    let id = notification_id(&reply)?;
    let owner = daemon.get_name_owner(SERVICE.try_into()?).await?;
    if !reply
        .header()
        .sender()
        .is_some_and(|sender| owner == *sender)
    {
        return Err(zbus::Error::Failure(
            "Invalid notification acknowledgement".into(),
        ));
    }
    if replaces_id != 0 && id != replaces_id {
        issued.take(owner.as_str(), replaces_id);
        return Err(zbus::Error::Failure(
            "Invalid notification replacement ID".into(),
        ));
    }
    if let Some(command) = command {
        issued.remember(owner.as_str(), id, command);
    } else {
        issued.take(owner.as_str(), id);
    }
    Ok(())
}

fn notification_id(reply: &Message) -> zbus::Result<u32> {
    let body = reply.body();
    if body.signature() == &zbus::zvariant::Signature::U32 && body.len() == size_of::<u32>() {
        let id = body.deserialize::<u32>()?;
        if id != 0 {
            return Ok(id);
        }
    }
    Err(zbus::Error::Failure("Invalid notification ID".into()))
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn notify_requires_a_single_nonzero_unsigned_id() -> zbus::Result<()> {
        let call = Message::method_call(PATH, "Notify")?.build(&())?;
        let reply = || Message::method_return(&call.header());
        assert_eq!(notification_id(&reply()?.build(&1u32)?)?, 1);
        for invalid in [
            reply()?.build(&0u32)?,
            reply()?.build(&1i32)?,
            reply()?.build(&(1u32, 2u32))?,
            reply()?.build(&())?,
        ] {
            assert!(notification_id(&invalid).is_err());
        }
        Ok(())
    }

    #[test]
    fn replacement_tracks_each_unclosed_warning_from_one_service() {
        let mut issued = Issued::default();
        issued.remember(":1.3", 42, Command::OpenOverview);
        issued.remember(":1.3", 51, Command::OpenConnection);
        assert_eq!(issued.active_id(Command::OpenOverview), Some(42));
        assert_eq!(issued.active_id(Command::OpenConnection), Some(51));
        issued.take(":1.3", 42);
        assert_eq!(issued.active_id(Command::OpenOverview), None);
        assert_eq!(issued.active_id(Command::OpenConnection), Some(51));
        issued.remember(":1.7", 51, Command::OpenOverview);
        assert_eq!(issued.active_id(Command::OpenConnection), None);
        issued.forget(":1.3");
        assert_eq!(issued.active_id(Command::OpenOverview), Some(51));
    }

    #[test]
    fn actions_require_a_live_id_from_the_issuing_owner() {
        let mut issued = Issued::default();
        issued.remember(":1.3", 42, Command::OpenOverview);
        assert_eq!(issued.take(":1.7", 42), None);
        assert_eq!(issued.take(":1.3", 43), None);
        assert_eq!(issued.take(":1.3", 42), Some(Command::OpenOverview));
        assert_eq!(issued.take(":1.3", 42), None);
        issued.remember(":1.3", 42, Command::OpenOverview);
        issued.forget(":1.3");
        assert_eq!(issued.take(":1.3", 42), None);
        issued.remember(":1.7", 42, Command::OpenConnection);
        assert_eq!(issued.take(":1.3", 42), None);
        assert_eq!(issued.take(":1.7", 42), Some(Command::OpenConnection));
    }
}
