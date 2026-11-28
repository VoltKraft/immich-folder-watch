use futures_util::{SinkExt, StreamExt};
use ifw_immich::realtime::{EnginePacket, polling_packets, websocket_packet};
use tokio::sync::{mpsc, watch};
use tokio::time::{Instant, timeout_at};
use tokio_tungstenite::tungstenite::Message;
use tokio_tungstenite::tungstenite::protocol::{CloseFrame, frame::coding::CloseCode};

use crate::protocol::{Action, Open, socket_packet};
use crate::transport::{CONNECT_TIMEOUT, Socket, Transport};
use crate::{DISCONNECT_TIMEOUT, Error, Observation};

pub(crate) type Observe<'a> = &'a dyn Fn(Observation);

#[derive(Clone, Copy, PartialEq, Eq)]
enum NamespaceState {
    Joining,
    Subscribed,
    ServerDisconnected,
    ReconnectRejected,
}

struct Session<'a> {
    transport: &'a Transport,
    open: &'a Open,
    socket: Option<Socket>,
    heartbeat: Instant,
    namespace: NamespaceState,
    previously_connected: bool,
    refresh: &'a mpsc::Sender<()>,
    observe: Observe<'a>,
}

pub(crate) async fn run(
    transport: &Transport,
    refresh: &mpsc::Sender<()>,
    observe: Observe<'_>,
    stopping: &mut watch::Receiver<bool>,
    prefer_websocket: &mut bool,
    previously_connected: bool,
) -> Result<(), Error> {
    let connect_deadline = Instant::now() + CONNECT_TIMEOUT;
    let mut body = Vec::new();
    let mut polling_tail = None;
    let (open, socket) = if *prefer_websocket {
        let Some(opening) = until_stop(
            stopping,
            timeout_at(connect_deadline, direct_open(transport)),
        )
        .await
        else {
            return Ok(());
        };
        let (open, socket) = opening??;
        observe(Observation::DirectWebSocket);
        (open, Some(socket))
    } else {
        let Some(opening) =
            until_stop(stopping, timeout_at(connect_deadline, transport.poll(None))).await
        else {
            return Ok(());
        };
        body = opening??;
        let mut packets = polling_packets(&body).map_err(|_| Error::Protocol)?;
        let Some(Ok(EnginePacket::Open(text))) = packets.next() else {
            return Err(Error::Protocol);
        };
        let open = Open::parse(text)?;
        // The shipping client remembers the offer even if this upgrade fails.
        *prefer_websocket = open.websocket;
        polling_tail = Some(packets);
        (open, None)
    };
    let mut session = Session {
        transport,
        heartbeat: Instant::now() + open.heartbeat_window(),
        open: &open,
        socket,
        namespace: NamespaceState::Joining,
        previously_connected,
        refresh,
        observe,
    };
    let connect = session.namespace_packet("40");
    let Some(post) = until_stop(
        stopping,
        timeout_at(connect_deadline, session.send(connect)),
    )
    .await
    else {
        return Ok(());
    };
    post??;
    for packet in polling_tail.into_iter().flatten() {
        timeout_at(
            connect_deadline,
            session.handle(packet.map_err(|_| Error::Protocol)?),
        )
        .await??;
    }
    drop(body);
    match session.listen(connect_deadline, stopping).await {
        Err(Error::PeerClosed) => {
            let socket = session.socket.as_mut().ok_or(Error::Protocol)?;
            finish_peer_close(session.namespace, socket.flush(), observe).await
        }
        result => result,
    }
}

async fn direct_open(transport: &Transport) -> Result<(Open, Socket), Error> {
    let mut socket = transport.websocket(None).await?;
    loop {
        match socket.next().await.ok_or(Error::Disconnected)?? {
            Message::Text(text) => {
                let EnginePacket::Open(json) =
                    websocket_packet(text.as_bytes()).map_err(|_| Error::Protocol)?
                else {
                    return Err(Error::Protocol);
                };
                return Ok((Open::parse(json)?, socket));
            }
            Message::Ping(_) => socket.flush().await?,
            Message::Pong(_) => {}
            Message::Close(_) => {
                socket.flush().await?;
                return Err(Error::Disconnected);
            }
            _ => return Err(Error::Protocol),
        }
    }
}

async fn finish_peer_close(
    namespace: NamespaceState,
    reply: impl Future<Output = Result<(), tokio_tungstenite::tungstenite::Error>>,
    observe: Observe<'_>,
) -> Result<(), Error> {
    // Record the peer's decision before writing the queued masked reply.
    // A failed write or its deadline must not resubscribe an established session.
    if namespace != NamespaceState::Joining {
        observe(Observation::PeerClosed);
    }
    tokio::time::timeout(CONNECT_TIMEOUT, reply).await??;
    if namespace == NamespaceState::Joining {
        return Err(Error::Disconnected);
    }
    Ok(())
}

async fn until_stop<T>(
    stopping: &mut watch::Receiver<bool>,
    operation: impl Future<Output = T>,
) -> Option<T> {
    tokio::select! {
        biased;
        _ = stopping.wait_for(|stopping| *stopping) => None,
        result = operation => Some(result),
    }
}

impl Session<'_> {
    fn namespace_packet(&self, kind: &str) -> String {
        if self.transport.namespace == "/" {
            kind.to_owned()
        } else {
            format!("{kind}{},", self.transport.namespace)
        }
    }

    async fn listen(
        &mut self,
        connect_deadline: Instant,
        stopping: &mut watch::Receiver<bool>,
    ) -> Result<(), Error> {
        if self.socket.is_none()
            && self.open.websocket
            && !self.upgrade(connect_deadline, stopping).await?
        {
            self.finish_stop().await;
            return Ok(());
        }
        if self.socket.is_none() {
            loop {
                let deadline = self.read_deadline(connect_deadline);
                let poll = self.transport.poll(Some(&self.open.sid));
                tokio::pin!(poll);
                let Some(response) =
                    timeout_at(deadline, until_stop(stopping, poll.as_mut())).await?
                else {
                    // Dropping an outstanding GET retires the SID on Engine.IO servers.
                    // Keep it alive until the namespace disconnect POST is acknowledged.
                    self.finish_stop().await;
                    return Ok(());
                };
                for packet in polling_packets(&response?).map_err(|_| Error::Protocol)? {
                    timeout_at(deadline, self.handle(packet.map_err(|_| Error::Protocol)?))
                        .await??;
                }
            }
        }
        loop {
            // The original upgraded transport remains available to Stop after
            // the server has unsubscribed it from Engine.IO heartbeat events.
            let active = if self.namespace == NamespaceState::ServerDisconnected {
                self.receive_websocket(stopping).await?
            } else {
                timeout_at(
                    self.read_deadline(connect_deadline),
                    self.receive_websocket(stopping),
                )
                .await??
            };
            if !active {
                self.finish_stop().await;
                return Ok(());
            }
        }
    }

    fn read_deadline(&self, connect_deadline: Instant) -> Instant {
        if self.namespace != NamespaceState::Joining {
            self.heartbeat
        } else {
            self.heartbeat.min(connect_deadline)
        }
    }

    async fn upgrade(
        &mut self,
        connect_deadline: Instant,
        stopping: &mut watch::Receiver<bool>,
    ) -> Result<bool, Error> {
        // The initial polling GET and namespace POST have already finished. Pause
        // polling during promotion. The server can deliver its buffered ACK and
        // events on the WebSocket once it receives the upgrade packet.
        let probe = timeout_at(connect_deadline, self.transport.probe(&self.open.sid));
        let Some(result) = until_stop(stopping, probe).await else {
            return Ok(false);
        };
        let mut socket = match result.map_err(Error::from).and_then(|probe| probe) {
            Ok(socket) => socket,
            Err(error) => {
                (self.observe)(Observation::UpgradeDeclined(error));
                // Only an already admitted namespace can resume polling.
                return Ok(self.namespace != NamespaceState::Joining);
            }
        };
        timeout_at(connect_deadline, socket.send(Message::text("5"))).await??;
        self.socket = Some(socket);
        (self.observe)(Observation::Upgraded);
        Ok(true)
    }

    async fn disconnect(&mut self) -> Result<(), Error> {
        self.send(self.namespace_packet("41")).await?;
        if let Some(ws) = &mut self.socket {
            ws.close(Some(CloseFrame {
                code: CloseCode::Normal,
                reason: "io client disconnect".into(),
            }))
            .await?;
            while let Some(message) = ws.next().await {
                if matches!(message?, Message::Close(_)) {
                    return Ok(());
                }
            }
            return Err(Error::Disconnected);
        }
        Ok(())
    }

    async fn finish_stop(&mut self) {
        if self.namespace != NamespaceState::Joining
            && let Err(error) = self.disconnect().await
        {
            (self.observe)(Observation::StopFailed(error));
        }
    }

    async fn send(&mut self, text: String) -> Result<(), Error> {
        if let Some(ws) = &mut self.socket {
            ws.send(Message::text(text)).await?;
            Ok(())
        } else {
            self.transport
                .post(&self.open.sid, text, self.open.max_payload)
                .await
        }
    }

    async fn receive_websocket(
        &mut self,
        stopping: &mut watch::Receiver<bool>,
    ) -> Result<bool, Error> {
        let ws = self.socket.as_mut().ok_or(Error::Protocol)?;
        let Some(frame) = until_stop(stopping, ws.next()).await else {
            return Ok(false);
        };
        match frame.ok_or(Error::Disconnected)?? {
            Message::Text(text) => {
                self.handle(websocket_packet(text.as_bytes()).map_err(|_| Error::Protocol)?)
                    .await?
            }
            Message::Close(_) => return Err(Error::PeerClosed),
            Message::Ping(_) => tokio::time::timeout(CONNECT_TIMEOUT, ws.flush()).await??,
            Message::Binary(_) | Message::Pong(_) => {}
            Message::Frame(_) => return Err(Error::Protocol),
        }
        Ok(true)
    }

    async fn handle(&mut self, packet: EnginePacket<'_>) -> Result<(), Error> {
        match packet {
            // The shipping client keeps polling the engine after the server
            // ends the namespace. Its upgraded socket stops forwarding packets.
            EnginePacket::Ping(_)
                if self.namespace == NamespaceState::ServerDisconnected
                    && self.socket.is_some() => {}
            EnginePacket::Ping(payload) => {
                self.send(format!("3{payload}")).await?;
                self.heartbeat = Instant::now() + self.open.heartbeat_window();
                (self.observe)(Observation::Heartbeat);
            }
            EnginePacket::Message(_)
                if matches!(
                    self.namespace,
                    NamespaceState::ServerDisconnected | NamespaceState::ReconnectRejected
                ) => {}
            EnginePacket::Message(data) => {
                match socket_packet(
                    data,
                    &self.transport.namespace,
                    self.namespace == NamespaceState::Subscribed,
                )? {
                    Action::Connected => {
                        self.namespace = NamespaceState::Subscribed;
                        (self.observe)(Observation::Connected);
                    }
                    Action::NamespaceRejected => {
                        (self.observe)(Observation::NamespaceRejected);
                        if self.previously_connected {
                            // The shipping client retains this transport for heartbeats and Stop.
                            self.namespace = NamespaceState::ReconnectRejected;
                        } else {
                            if self.socket.is_none() {
                                // Release the polling SID. This namespace was never admitted.
                                let close =
                                    tokio::time::timeout(DISCONNECT_TIMEOUT, self.send("1".into()))
                                        .await;
                                if let Err(error) =
                                    close.map_err(Error::from).and_then(|result| result)
                                {
                                    (self.observe)(Observation::RejectionCleanupFailed(error));
                                }
                            }
                            return Err(Error::NamespaceRejected);
                        }
                    }
                    Action::ServerDisconnected => {
                        self.namespace = NamespaceState::ServerDisconnected;
                        (self.observe)(Observation::ServerDisconnected);
                    }
                    Action::Refresh => {
                        let _ = self.refresh.try_send(());
                        (self.observe)(Observation::Event);
                    }
                    Action::Ignore => {}
                }
            }
            // The shipping adapter keeps the active session until transport
            // shutdown is observed or its existing heartbeat deadline expires.
            EnginePacket::Close
            | EnginePacket::Noop
            | EnginePacket::Pong(_)
            | EnginePacket::PollingBinaryBase64(_) => {}
            EnginePacket::Open(_) | EnginePacket::Upgrade => return Err(Error::Protocol),
        }
        Ok(())
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::cell::Cell;
    use std::io::ErrorKind;
    use tokio_tungstenite::tungstenite;

    #[tokio::test]
    async fn a_rejected_rejoin_cannot_resume_event_delivery_on_the_same_session() {
        let _ = rustls::crypto::ring::default_provider().install_default();
        let transport = Transport::new(
            "http://127.0.0.1/api".parse().unwrap(),
            true,
            "synthetic",
            Some(Vec::new()),
            None,
        )
        .unwrap();
        let open =
            Open::parse(r#"{"sid":"s2","upgrades":[],"pingInterval":25000,"pingTimeout":20000}"#)
                .unwrap();
        let (refresh, mut refreshes) = mpsc::channel(1);
        let rejected = Cell::new(0);
        let observe = |event| match event {
            Observation::NamespaceRejected => rejected.set(rejected.get() + 1),
            other => panic!("unexpected observation: {other:?}"),
        };
        let mut session = Session {
            transport: &transport,
            open: &open,
            socket: None,
            heartbeat: Instant::now(),
            namespace: NamespaceState::Joining,
            previously_connected: true,
            refresh: &refresh,
            observe: &observe,
        };
        for packet in [
            r#"4{"message":"unavailable"}"#,
            r#"0{"sid":"late"}"#,
            r#"2["on_album_update",{}]"#,
        ] {
            session.handle(EnginePacket::Message(packet)).await.unwrap();
        }
        assert_eq!(rejected.get(), 1);
        assert!(session.namespace == NamespaceState::ReconnectRejected);
        assert!(matches!(
            refreshes.try_recv(),
            Err(mpsc::error::TryRecvError::Empty)
        ));
    }

    #[tokio::test]
    async fn a_failed_close_reply_preserves_the_decision_made_at_receipt() {
        for (state, established) in [
            (NamespaceState::Joining, false),
            (NamespaceState::Subscribed, true),
            (NamespaceState::ServerDisconnected, true),
        ] {
            let observed = Cell::new(false);
            let reply = async {
                assert_eq!(observed.get(), established);
                Err(tungstenite::Error::Io(ErrorKind::BrokenPipe.into()))
            };
            let result = finish_peer_close(state, reply, &|event| {
                assert!(matches!(event, Observation::PeerClosed));
                observed.set(true);
            })
            .await;
            assert_eq!(result, Err(Error::Transport));
            assert_eq!(observed.get(), established);
        }
    }
}
