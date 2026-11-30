//! Immich Socket.IO subscriptions, reconnection and polling fallback.
mod protocol;
mod session;

use crate::{Error, transport::Transport};
use std::{cell::Cell, time::Duration};
use tokio::{
    sync::{mpsc, watch},
    time::{self, Instant, MissedTickBehavior},
};

const DISCONNECT_TIMEOUT: Duration = Duration::from_secs(2);

#[derive(Clone, Copy, Debug)]
pub enum Observation {
    Attempt,
    Connected,
    NamespaceRejected,
    ServerDisconnected,
    PeerClosed,
    Upgraded,
    DirectWebSocket,
    UpgradeDeclined(Error),
    Heartbeat,
    Event,
    Periodic,
    Lost(Error),
    RejectionCleanupFailed(Error),
    StopFailed(Error),
    Stopped,
}

/// Deliver coalesced remote hints alongside independently scheduled inventory refreshes.
/// Shutdown drains the established socket within the disconnect timeout.
pub async fn supervise(
    transport: &Transport,
    refresh: &mpsc::Sender<()>,
    shutdown: impl Future<Output = ()>,
    initial_retry: Duration,
    inventory_period: Duration,
    observe: &dyn Fn(Observation),
) {
    tokio::pin!(shutdown);
    let mut interval = time::interval_at(Instant::now() + inventory_period, inventory_period);
    interval.set_missed_tick_behavior(MissedTickBehavior::Skip);
    let retry = Cell::new(Some(initial_retry));
    let previously_connected = Cell::new(false);
    let report = |event| {
        match event {
            Observation::Connected => {
                previously_connected.set(true);
                retry.set(Some(initial_retry));
            }
            Observation::ServerDisconnected
            | Observation::PeerClosed
            | Observation::NamespaceRejected => retry.set(None),
            _ => {}
        }
        observe(event);
    };
    let (request_stop, mut stopping) = watch::channel(false);
    let connection = async {
        let mut prefer_websocket = false;
        loop {
            report(Observation::Attempt);
            let error = match session::run(
                transport,
                refresh,
                &report,
                &mut stopping,
                &mut prefer_websocket,
                previously_connected.get(),
            )
            .await
            {
                Ok(()) | Err(Error::NamespaceRejected) => return,
                Err(error) => error,
            };
            report(Observation::Lost(error));
            let Some(delay) = retry.get() else {
                return;
            };
            tokio::select! {
                biased;
                _ = stopping.wait_for(|stopping| *stopping) => return,
                _ = time::sleep(delay) => {}
            }
            retry.set(Some((delay * 2).min(Duration::from_secs(30))));
        }
    };
    tokio::pin!(connection);
    let mut connection_finished = false;
    loop {
        tokio::select! {
            biased;
            _ = &mut shutdown => break,
            _ = interval.tick() => { let _ = refresh.try_send(()); observe(Observation::Periodic); }
            _ = &mut connection, if !connection_finished => connection_finished = true,
        }
    }
    let _ = request_stop.send(true);
    if !connection_finished && time::timeout(DISCONNECT_TIMEOUT, connection).await.is_err() {
        observe(Observation::StopFailed(Error::Timeout));
    }
    observe(Observation::Stopped);
}
