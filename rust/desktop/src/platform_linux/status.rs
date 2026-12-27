//! One sender for the lifetime of the primary. A slow session bus can leave
//! one update in flight and one pending set of changes, regardless of traffic.
use super::{ITEM_PATH, Item, dbusmenu};
use std::{
    future::poll_fn,
    sync::{Arc, Mutex},
    task::{Poll, Waker},
};
use zbus::{Connection, Task, object_server::SignalEmitter};

#[derive(Debug, Default, PartialEq, Eq)]
struct Changes {
    tooltip: bool,
    revision: Option<u32>,
}

#[derive(Default)]
struct Pending {
    changes: Changes,
    wake: Option<Waker>,
}

fn update(pending: &Mutex<Pending>, change: impl FnOnce(&mut Changes)) {
    let mut state = pending.lock().expect("pending tray signals");
    change(&mut state.changes);
    let wake = state.wake.take();
    drop(state);
    if let Some(wake) = wake {
        wake.wake();
    }
}

async fn next(pending: &Mutex<Pending>) -> Changes {
    poll_fn(|cx| {
        let mut state = pending.lock().expect("pending tray signals");
        if state.changes.tooltip || state.changes.revision.is_some() {
            return Poll::Ready(std::mem::take(&mut state.changes));
        }
        state.wake = Some(cx.waker().clone());
        Poll::Pending
    })
    .await
}

pub(super) struct Status {
    pending: Arc<Mutex<Pending>>,
    _sender: Task<()>,
}

impl Status {
    pub(super) fn start(connection: &Connection) -> Self {
        let pending = Arc::new(Mutex::new(Pending::default()));
        let requests = pending.clone();
        let bus = connection.clone();
        let sender = connection.executor().spawn(
            async move {
                loop {
                    let changes = next(&requests).await;
                    if let Some(revision) = changes.revision {
                        let _ = dbusmenu::layout_changed(&bus, revision).await;
                    }
                    // The host reads the current text from the ToolTip property.
                    if changes.tooltip
                        && let Ok(emitter) = SignalEmitter::new(&bus, ITEM_PATH)
                    {
                        let _ = Item::new_tool_tip(&emitter).await;
                    }
                }
            },
            "tray status signals",
        );
        Self {
            pending,
            _sender: sender,
        }
    }

    pub(super) fn tooltip_changed(&self) {
        update(&self.pending, |changes| changes.tooltip = true);
    }

    pub(super) fn layout_changed(&self, revision: u32) {
        update(&self.pending, |changes| changes.revision = Some(revision));
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::{
        pin::pin,
        sync::atomic::{AtomicUsize, Ordering},
        task::{Context, Wake},
    };

    #[derive(Default)]
    struct Count(AtomicUsize);
    impl Wake for Count {
        fn wake(self: Arc<Self>) {
            self.0.fetch_add(1, Ordering::Relaxed);
        }
    }

    #[test]
    fn a_slow_bus_keeps_one_tooltip_and_the_latest_revision_even_across_wrap() {
        let pending = Mutex::new(Pending::default());
        let mut cx = Context::from_waker(Waker::noop());
        update(&pending, |c| c.revision = Some(1));
        let Poll::Ready(first) = pin!(next(&pending)).poll(&mut cx) else {
            panic!("the initial change should be ready");
        };
        assert_eq!(first.revision, Some(1));
        assert!(!first.tooltip);
        // While the first signal is being sent, the sender cannot poll next.
        for revision in 2..=10_000 {
            update(&pending, |c| c.tooltip = true);
            update(&pending, |c| c.revision = Some(revision));
        }
        for revision in [u32::MAX, 0] {
            update(&pending, |c| c.revision = Some(revision));
        }
        assert_eq!(
            pin!(next(&pending)).poll(&mut cx),
            Poll::Ready(Changes {
                tooltip: true,
                revision: Some(0),
            })
        );
        assert!(pin!(next(&pending)).poll(&mut cx).is_pending());
    }

    #[test]
    fn a_burst_wakes_the_sender_once_and_the_next_change_wakes_it_again() {
        let pending = Mutex::new(Pending::default());
        let count = Arc::new(Count::default());
        let waker = Waker::from(count.clone());
        let mut cx = Context::from_waker(&waker);
        for expected in [1, 2] {
            let mut receive = pin!(next(&pending));
            assert!(receive.as_mut().poll(&mut cx).is_pending());
            update(&pending, |c| c.tooltip = true);
            update(&pending, |c| c.tooltip = true);
            assert_eq!(count.0.load(Ordering::Relaxed), expected);
            assert_eq!(
                receive.poll(&mut cx),
                Poll::Ready(Changes {
                    tooltip: true,
                    revision: None,
                })
            );
        }
    }
}
