//! Observe desktop logout without inhibiting it or depending on a visible surface.
use async_io::{Async, Timer};
use futures_lite::{StreamExt, future};
use std::{
    collections::HashMap,
    hash::{BuildHasher, RandomState},
    os::unix::net::UnixStream,
    sync::mpsc,
    thread,
    time::{Duration, Instant},
};
use zbus::{
    Connection, MatchRule, Message, MessageStream, Proxy,
    connection::Builder,
    fdo,
    message::Type,
    zvariant::{ObjectPath, OwnedObjectPath, OwnedValue, Value},
};

const SERVICE: &str = "org.freedesktop.portal.Desktop";
const PATH: &str = "/org/freedesktop/portal/desktop";
const INHIBIT: &str = "org.freedesktop.portal.Inhibit";
const QUERY_BUDGET: Duration = Duration::from_millis(700);
type Fields = HashMap<String, OwnedValue>;
type Result<T> = std::result::Result<T, Box<dyn std::error::Error>>;

#[derive(Clone, Copy, Debug, Default, Eq, PartialEq)]
pub(crate) enum State {
    #[default]
    Running,
    Query,
    Ending,
}

#[derive(Default)]
struct Cycle {
    state: State,
    connected: bool,
    reply_by: Option<Instant>,
}

impl Cycle {
    fn observe(&mut self, next: State, notify: &impl Fn(State)) {
        if self.state == State::Ending || self.state == next {
            return;
        }
        self.state = next;
        self.reply_by = (next == State::Query).then(|| Instant::now() + QUERY_BUDGET);
        notify(next);
    }
}

fn state(session: &str, path: &str, fields: &Fields) -> Option<State> {
    if path != session {
        return None;
    }
    match u32::try_from(fields.get("session-state")?).ok()? {
        1 => Some(State::Running),
        2 => Some(State::Query),
        3 => Some(State::Ending),
        _ => None,
    }
}

async fn wait_for_drain(deadline: Option<Instant>, drained: &impl Fn() -> bool) {
    let Some(end) = deadline else {
        return std::future::pending().await;
    };
    // Only poll during the portal's one-second query window. Keep processing a
    // cancellation or an early Ending signal while the worker is finishing.
    while Instant::now() < end && !drained() {
        Timer::at(end.min(Instant::now() + Duration::from_millis(10))).await;
    }
}

async fn signals(
    bus: &Connection,
    owner: &str,
    path: &str,
    interface: &str,
    member: &str,
) -> Result<MessageStream> {
    let rule = MatchRule::builder()
        .msg_type(Type::Signal)
        .sender(owner)?
        .path(path)?
        .interface(interface)?
        .member(member)?
        .build();
    Ok(MessageStream::for_match_rule(rule, bus, Some(16)).await?)
}

fn changed(msg: &Message, session: &str) -> Result<Option<State>> {
    let (path, fields): (OwnedObjectPath, Fields) = msg.body().deserialize()?;
    Ok(state(session, path.as_str(), &fields))
}

fn confirmed(response: &Message, expected: &str) -> Result<()> {
    let (status, mut fields): (u32, Fields) = response.body().deserialize()?;
    // The portal returns a string here, but signals and QueryEndResponse use 'o'.
    let session = fields
        .remove("session_handle")
        .and_then(|v| String::try_from(v).ok());
    if status != 0 || session.as_deref() != Some(expected) {
        return Err("Missing desktop session monitor".into());
    }
    Ok(())
}

async fn listen(
    bus: &Connection,
    owner: &str,
    cycle: &mut Cycle,
    notify: &impl Fn(State),
    drained: &impl Fn() -> bool,
) -> Result<()> {
    let portal = Proxy::new(bus, owner, PATH, INHIBIT).await?;
    if portal.get_property::<u32>("version").await? < 3 {
        return Err("No desktop session state support".into());
    }
    let sender = bus
        .unique_name()
        .ok_or("Missing bus name")?
        .as_str()
        .trim_start_matches(':')
        .replace('.', "_");
    let token = format!("ifw_session_{:016x}", RandomState::new().hash_one(&sender));
    let request = format!("{PATH}/request/{sender}/{token}");
    let session = format!("{PATH}/session/{sender}/{token}");
    let options = HashMap::from([
        ("handle_token", Value::from(token.as_str())),
        ("session_handle_token", Value::from(token.as_str())),
    ]);
    // The portal can signal the result and initial state before the method returns.
    let mut replies = signals(
        bus,
        owner,
        &request,
        "org.freedesktop.portal.Request",
        "Response",
    )
    .await?;
    let mut closed = signals(
        bus,
        owner,
        &session,
        "org.freedesktop.portal.Session",
        "Closed",
    )
    .await?;
    let mut changes = signals(bus, owner, PATH, INHIBIT, "StateChanged").await?;
    let handle: OwnedObjectPath = portal.call("CreateMonitor", &("", options)).await?;
    if handle.as_str() != request {
        return Err("Unexpected desktop monitor request".into());
    }
    let reply = future::or(replies.next(), async {
        Timer::after(Duration::from_secs(3)).await;
        None
    })
    .await
    .ok_or("Desktop monitor request did not complete")??;
    confirmed(&reply, &session)?;
    drop(replies);
    cycle.connected = true;

    let handle = ObjectPath::try_from(session.as_str())?;
    loop {
        let signal = async {
            loop {
                let msg = changes.next().await.ok_or("Monitor disconnected")??;
                if let Some(next) = changed(&msg, &session)? {
                    break Ok(Some(next));
                }
            }
        };
        // Keep the send outside the race. Once started it must not be
        // cancelled and retried when another state signal arrives.
        let respond = async {
            wait_for_drain(cycle.reply_by, drained).await;
            Result::<Option<State>>::Ok(None)
        };
        let ended = async {
            closed.next().await;
            Err("Monitor closed".into())
        };
        match future::or(ended, future::or(signal, respond)).await? {
            Some(next) => {
                cycle.observe(next, notify);
                if next == State::Ending {
                    return Ok(());
                }
            }
            None => {
                portal.call_noreply("QueryEndResponse", &(&handle,)).await?;
                cycle.reply_by = None;
            }
        }
    }
}

async fn observe(
    bus: &Connection,
    cycle: &mut Cycle,
    notify: &impl Fn(State),
    drained: &impl Fn() -> bool,
) -> Result<()> {
    let daemon = fdo::DBusProxy::new(bus).await?;
    let mut owners = daemon
        .receive_name_owner_changed_with_args(&[(0, SERVICE)])
        .await?;
    daemon.start_service_by_name(SERVICE.try_into()?, 0).await?;
    let owner = daemon.get_name_owner(SERVICE.try_into()?).await?;
    let disconnected = async {
        while let Some(change) = owners.next().await {
            if let Ok(args) = change.args()
                && args
                    .old_owner()
                    .as_ref()
                    .is_some_and(|id| id.as_str() == owner.as_str())
            {
                break;
            }
        }
        Err("Desktop portal disconnected".into())
    };
    future::or(
        disconnected,
        listen(bus, owner.as_str(), cycle, notify, drained),
    )
    .await
}

async fn run(notify: impl Fn(State), drained: impl Fn() -> bool) {
    // One retry during login or after losing a working portal. Do not poll
    // desktops without a session service or a version 3 Inhibit interface.
    let mut retry = true;
    loop {
        let mut cycle = Cycle::default();
        let attempt = async {
            let bus = Builder::session()?
                .method_timeout(Duration::from_secs(3))
                .build()
                .await?;
            // Disappearing from this dedicated connection closes our session
            // and any pending request. Never close the desktop election bus.
            observe(&bus, &mut cycle, &notify, &drained).await
        };
        if attempt.await.is_ok() {
            return;
        }
        cycle.observe(State::Running, &notify);
        if !cycle.connected && !retry {
            return;
        }
        retry = cycle.connected;
        Timer::after(Duration::from_secs(2)).await;
    }
}

#[derive(Default)]
pub(crate) struct Monitor(Option<(UnixStream, mpsc::Receiver<()>)>);

pub(crate) fn start(
    on_state: impl Fn(State) + Send + 'static,
    drained: impl Fn() -> bool + Send + 'static,
) -> Monitor {
    let Ok((stop, read)) = UnixStream::pair() else {
        return Monitor::default();
    };
    let (done, finished) = mpsc::channel();
    let worker = thread::Builder::new()
        .name("desktop-session".into())
        .spawn(move || {
            if let Ok(cancel) = Async::new(read) {
                let cancelled = async {
                    let _ = cancel.readable().await;
                };
                future::block_on(future::or(cancelled, run(on_state, drained)));
            }
            drop(done);
        });
    Monitor(worker.ok().map(|_| (stop, finished)))
}

impl Drop for Monitor {
    fn drop(&mut self) {
        if let Some((stop, finished)) = self.0.take() {
            drop(stop);
            let _ = finished.recv_timeout(Duration::from_millis(200));
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::cell::{Cell, RefCell};

    #[test]
    fn response_confirms_the_requested_session_before_observing_it() -> Result<()> {
        for (code, value, valid) in [
            (0u32, "/own", true),
            (0, "/other", false),
            (1, "/own", false),
            (2, "/own", false),
        ] {
            let reply = Message::signal(PATH, "org.freedesktop.portal.Request", "Response")?
                .build(&(
                    code,
                    HashMap::from([("session_handle", Value::from(value))]),
                ))?;
            assert_eq!(confirmed(&reply, "/own").is_ok(), valid);
        }
        Ok(())
    }

    #[test]
    fn only_our_session_and_unsigned_state_changes_count() -> Result<()> {
        for (name, value, expected) in [
            ("session-state", Value::from(1u32), Some(State::Running)),
            ("session-state", Value::from(2u32), Some(State::Query)),
            ("session-state", Value::from(3u32), Some(State::Ending)),
            ("session-state", Value::from(4u32), None),
            ("session-state", Value::from(2i32), None),
            ("screensaver-active", Value::from(true), None),
        ] {
            let msg = Message::signal(PATH, INHIBIT, "StateChanged")?.build(&(
                ObjectPath::try_from("/own")?,
                HashMap::from([(name, value)]),
            ))?;
            assert_eq!(changed(&msg, "/own")?, expected);
            assert_eq!(changed(&msg, "/another")?, None);
        }
        Ok(())
    }

    #[test]
    fn cancellation_or_loss_clears_one_query_and_ending_is_terminal() {
        use State::*;
        let seen = RefCell::new(Vec::new());
        let push = |s| seen.borrow_mut().push(s);
        let mut cycle = Cycle::default();
        cycle.observe(Running, &push);
        cycle.observe(Query, &push);
        let deadline = cycle.reply_by.unwrap();
        cycle.observe(Query, &push);
        assert_eq!(cycle.reply_by, Some(deadline));
        cycle.observe(Running, &push);
        assert!(cycle.reply_by.is_none());
        cycle.observe(Running, &push);
        cycle.observe(Query, &push);
        cycle.observe(Ending, &push);
        assert!(cycle.reply_by.is_none());
        cycle.observe(Running, &push);
        assert_eq!(*seen.borrow(), [Query, Running, Query, Ending]);
        let mut direct = Cycle::default();
        direct.observe(Ending, &push);
        assert_eq!(direct.state, Ending);
    }

    #[test]
    fn only_pending_queries_wait_for_drain_and_never_past_the_budget() {
        let count = Cell::new(0);
        let drained = || {
            count.set(count.get() + 1);
            true
        };
        future::block_on(wait_for_drain(
            Some(Instant::now() + QUERY_BUDGET),
            &drained,
        ));
        assert_eq!(count.get(), 1);
        future::block_on(wait_for_drain(Some(Instant::now()), &drained));
        assert_eq!(count.get(), 1);
        assert_eq!(
            future::block_on(future::poll_once(wait_for_drain(None, &drained))),
            None
        );
        assert_eq!(count.get(), 1);
    }
}
