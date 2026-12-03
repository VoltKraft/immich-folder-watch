//! Notification actions belong to the editor connection that issued the notice.
use super::{Command, Control};
use crate::notifications::Notice;
use futures_lite::{StreamExt, future};
use std::{
    collections::{HashMap, VecDeque},
    sync::{Arc, Mutex},
    task::{Poll, Waker},
};
use zbus::{Connection, Message, Proxy, Task, fdo, zvariant::Value};

const SERVICE: &str = "org.freedesktop.Notifications";
const PATH: &str = "/org/freedesktop/Notifications";

#[derive(Default)]
struct Pending {
    notices: VecDeque<(Notice, bool)>,
    wake: Option<Waker>,
}

pub(super) struct Notices {
    pending: Arc<Mutex<Pending>>,
    _observer: Task<()>,
}

impl Notices {
    pub(super) fn start(connection: &Connection, control: Control) -> Self {
        let pending = Arc::<Mutex<Pending>>::default();
        let requests = pending.clone();
        let bus = connection.clone();
        let observer = connection.executor().spawn(
            async move {
                if observe(&bus, requests, control).await.is_err() {
                    eprintln!("Desktop notification observation ended.");
                }
            },
            "desktop notification actions",
        );
        Self {
            pending,
            _observer: observer,
        }
    }

    pub(super) fn send(&self, notice: Notice, german: bool) {
        let mut pending = self.pending.lock().expect("pending desktop notices");
        if !pending.notices.contains(&(notice, german)) {
            pending.notices.push_back((notice, german));
        }
        if let Some(wake) = pending.wake.take() {
            wake.wake();
        }
    }
}

enum Event {
    Post(Notice, bool),
    Signal(Message),
    OwnerLost(String),
    End,
}

async fn observe(
    bus: &Connection,
    pending: Arc<Mutex<Pending>>,
    control: Control,
) -> zbus::Result<()> {
    let daemon = fdo::DBusProxy::new(bus).await?;
    let mut owners = daemon
        .receive_name_owner_changed_with_args(&[(0, SERVICE)])
        .await?;
    let service = Proxy::new(bus, SERVICE, PATH, SERVICE).await?;
    let mut signals = service.receive_all_signals().await?;
    let mut issued = Issued::default();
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
        let post = future::poll_fn(|cx| {
            let mut queue = pending.lock().expect("pending desktop notices");
            if let Some((notice, german)) = queue.notices.pop_front() {
                return Poll::Ready(Event::Post(notice, german));
            }
            queue.wake = Some(cx.waker().clone());
            Poll::Pending
        });
        match future::or(changed, future::or(signal, post)).await {
            Event::End => return Ok(()),
            Event::OwnerLost(owner) => issued.forget(&owner),
            Event::Post(notice, german) => {
                if post_notice(bus, &daemon, &mut issued, notice, german)
                    .await
                    .is_err()
                {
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
                    "NotificationClosed" => {
                        if let Ok((id, _)) = signal.body().deserialize::<(u32, u32)>() {
                            issued.take(sender.as_str(), id);
                        }
                    }
                    "ActionInvoked" => {
                        if let Ok((id, "default")) = signal.body().deserialize::<(u32, &str)>()
                            && let Some(command) = issued.take(sender.as_str(), id)
                            && daemon
                                .get_name_owner(SERVICE.try_into()?)
                                .await
                                .is_ok_and(|owner| owner == *sender)
                        {
                            let _ = control.send(command);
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
    actions: VecDeque<(u32, Command)>,
}

impl Issued {
    fn remember(&mut self, owner: &str, id: u32, command: Command) {
        if id == 0 {
            return;
        }
        if self.owner != owner {
            self.actions.clear();
            self.owner = owner.to_owned();
        }
        self.take(owner, id);
        // Bound memory even if a notification service never reports closures.
        if self.actions.len() >= 128 {
            self.actions.pop_front();
        }
        self.actions.push_back((id, command));
    }

    fn take(&mut self, owner: &str, id: u32) -> Option<Command> {
        if self.owner != owner {
            return None;
        }
        let index = self.actions.iter().position(|(issued, _)| *issued == id)?;
        self.actions.remove(index).map(|(_, command)| command)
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
    let args = (
        "Immich Folder Watch",
        0u32,
        "folder-pictures",
        "Immich Folder Watch",
        notice.text(german),
        actions,
        hints,
        -1i32,
    );
    // Both subscriptions exist before Notify. Signals arriving before its reply
    // stay queued until the issuing service and returned ID have been recorded.
    let reply = bus
        .call_method(Some(SERVICE), PATH, Some(SERVICE), "Notify", &args)
        .await?;
    if let Some(command) = command {
        let owner = daemon.get_name_owner(SERVICE.try_into()?).await?;
        if reply
            .header()
            .sender()
            .is_some_and(|sender| owner == *sender)
        {
            issued.remember(owner.as_str(), reply.body().deserialize()?, command);
        }
    }
    Ok(())
}

#[cfg(test)]
mod tests {
    use super::*;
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
