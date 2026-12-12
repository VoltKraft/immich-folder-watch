//! Keep the primary's advertised tray availability tied to the real watcher owner.
const WATCHER: &str = "org.kde.StatusNotifierWatcher";
use futures_lite::{StreamExt, future};
use std::sync::Arc;
use std::sync::atomic::{AtomicBool, Ordering};
use std::time::{Duration, Instant};
use zbus::{Connection, Task, fdo};

/// Keeps the tray registration current across watcher ownership changes.
/// Dropping the observer stops monitoring the session bus.
pub struct Watcher {
    available: Arc<AtomicBool>,
    _observer: Option<Task<()>>,
}

enum Registration {
    Changed,
    AwaitingExport(String),
    Observed(bool),
}

const FIRST_EXPORT_DELAY: Duration = Duration::from_millis(100);

fn next_export_delay(delay: Duration) -> Duration {
    (delay * 2).min(Duration::from_secs(30))
}

async fn current_owner(bus: &fdo::DBusProxy<'_>) -> zbus::Result<Option<String>> {
    match bus.get_name_owner(WATCHER.try_into()?).await {
        Ok(owner) => Ok(Some(owner.to_string())),
        Err(fdo::Error::NameHasNoOwner(_)) => Ok(None),
        Err(error) => Err(error.into()),
    }
}

async fn owner_change(changes: &mut fdo::NameOwnerChangedStream) -> zbus::Result<()> {
    changes
        .next()
        .await
        .ok_or_else(|| zbus::Error::Failure("Tray watcher stream closed".into()))?;
    Ok(())
}

fn accepted(
    expected: &str,
    sender: Option<&str>,
    empty_reply: bool,
    current: Option<&str>,
) -> bool {
    empty_reply && sender == Some(expected) && current == Some(expected)
}

fn missing_export(owner: &str, error: &zbus::Error) -> bool {
    matches!(error, zbus::Error::MethodError(name, _, reply)
        if matches!(name.as_str(),
            "org.freedesktop.DBus.Error.UnknownObject" | "org.freedesktop.DBus.Error.UnknownInterface"
                | "org.freedesktop.DBus.Error.UnknownMethod")
            && reply.header().sender().is_some_and(|sender| sender.as_str() == owner))
}

async fn wait_for_owner_or_retry(
    changes: &mut fdo::NameOwnerChangedStream,
    delay: Duration,
) -> zbus::Result<bool> {
    future::or(
        async { owner_change(changes).await.map(|()| true) },
        async {
            async_io::Timer::after(delay).await;
            Ok(false)
        },
    )
    .await
}

async fn register(
    connection: &Connection,
    bus: &fdo::DBusProxy<'_>,
    changes: &mut fdo::NameOwnerChangedStream,
    item_name: &str,
    retrying_owner: Option<&str>,
) -> zbus::Result<Registration> {
    future::or(
        async {
            owner_change(changes).await?;
            Ok(Registration::Changed)
        },
        async {
            let Some(owner) = current_owner(bus).await? else {
                return Ok(Registration::Observed(false));
            };
            if retrying_owner.is_some_and(|previous| previous != owner) {
                return Ok(Registration::Changed);
            }
            // Send to the unique owner. A name transition while the RPC or either
            // ownership query is in flight invalidates even a later successful reply.
            let result = connection
                .call_method(
                    Some(owner.as_str()),
                    "/StatusNotifierWatcher",
                    Some(WATCHER),
                    "RegisterStatusNotifierItem",
                    &item_name,
                )
                .await;
            let current = current_owner(bus).await?;
            if current.as_ref() != Some(&owner) {
                return Ok(Registration::Changed);
            }
            let observation = match result {
                Ok(reply) => Registration::Observed(accepted(
                    &owner,
                    reply.header().sender().map(|s| s.as_str()),
                    reply.body().is_empty(),
                    current.as_deref(),
                )),
                Err(error) => {
                    let missing = missing_export(&owner, &error);
                    if missing && retrying_owner.is_some() {
                        // The first miss was already reported for this owner.
                        return Ok(Registration::AwaitingExport(owner));
                    }
                    eprintln!("Tray registration with {owner} failed: {error}");
                    if missing {
                        Registration::AwaitingExport(owner.clone())
                    } else {
                        Registration::Observed(false)
                    }
                }
            };
            Ok(observation)
        },
    )
    .await
}

fn publish(available: &AtomicBool, changed: &impl Fn(bool), next: bool) {
    if available.swap(next, Ordering::AcqRel) != next {
        changed(next);
    }
}

impl Watcher {
    /// Returns the last confirmed registration result.
    pub fn available(&self) -> bool {
        self.available.load(Ordering::Acquire)
    }

    /// Register the calling application's service at the current watcher.
    /// The callback first receives the initial result, then each transition.
    pub async fn start(
        connection: &Connection,
        item_name: String,
        changed: impl Fn(bool) + Send + Sync + 'static,
    ) -> Self {
        let available = Arc::new(AtomicBool::new(false));
        let changed = Arc::new(changed);
        let observer =
            Self::subscribe(connection, item_name, changed.clone(), available.clone()).await;
        if let Err(error) = &observer {
            changed(false);
            eprintln!("Tray watcher unavailable: {error}");
        }
        Self {
            available,
            _observer: observer.ok(),
        }
    }

    async fn subscribe(
        connection: &Connection,
        item_name: String,
        changed: Arc<impl Fn(bool) + Send + Sync + 'static>,
        available: Arc<AtomicBool>,
    ) -> zbus::Result<Task<()>> {
        let bus = fdo::DBusProxy::new(connection).await?;
        let mut changes = bus
            .receive_name_owner_changed_with_args(&[(0, WATCHER)])
            .await?;
        // A reply interrupted by a handover is still pending, not a refusal.
        // Resolve the replacement before deciding hidden startup. Under
        // continuous churn, bound retries as well as each two-second RPC.
        let deadline = Instant::now() + Duration::from_secs(3);
        let mut first = register(connection, &bus, &mut changes, &item_name, None).await?;
        while matches!(first, Registration::Changed) && Instant::now() < deadline {
            first = register(connection, &bus, &mut changes, &item_name, None).await?;
        }
        if let Registration::Observed(value) = first {
            available.store(value, Ordering::Release);
        }
        changed(available.load(Ordering::Acquire));
        let client = connection.clone();
        Ok(connection.executor().spawn(
            async move {
                let mut observation = first;
                let mut delay = FIRST_EXPORT_DELAY;
                let result: zbus::Result<()> = async {
                    loop {
                        // A watcher can acquire its name before exporting its object.
                        // Retry in the observer so it never holds up the visible fallback.
                        let retrying_owner = match &observation {
                            Registration::Changed => None,
                            Registration::AwaitingExport(owner) => {
                                let changed = wait_for_owner_or_retry(&mut changes, delay).await?;
                                (!changed).then_some(owner.as_str())
                            }
                            Registration::Observed(_) => {
                                owner_change(&mut changes).await?;
                                None
                            }
                        };
                        delay = if retrying_owner.is_some() {
                            next_export_delay(delay)
                        } else {
                            FIRST_EXPORT_DELAY
                        };
                        publish(&available, changed.as_ref(), false);
                        observation =
                            register(&client, &bus, &mut changes, &item_name, retrying_owner)
                                .await?;
                        publish(
                            &available,
                            changed.as_ref(),
                            matches!(observation, Registration::Observed(true)),
                        );
                    }
                }
                .await;
                if let Err(error) = result {
                    publish(&available, changed.as_ref(), false);
                    eprintln!("Tray watcher observation ended: {error}");
                }
            },
            "Linux tray watcher",
        ))
    }
}
