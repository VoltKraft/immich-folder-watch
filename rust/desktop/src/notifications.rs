//! Desktop messages contain fixed text. File paths and remote responses stay in the editor.
#[cfg(target_os = "linux")]
use crate::platform_linux::Primary;
#[cfg(windows)]
use crate::platform_windows::Primary;
use std::{
    collections::VecDeque,
    time::{Duration, Instant},
};

#[derive(Default)]
pub(crate) struct Notifications {
    failures: u32,
    last_problem: Option<Instant>,
}

#[derive(Copy, Clone, PartialEq, Eq)]
pub(crate) enum Notice {
    Access,
    Failed,
    Completed,
}

#[derive(Clone, Copy)]
pub(crate) struct Post {
    serial: u64,
    pub(crate) notice: Notice,
    pub(crate) german: bool,
}

#[derive(Default)]
pub(crate) struct Delivery {
    requested: u64,
    resolved: u64,
    pub(crate) failed: bool,
}

impl Delivery {
    pub(crate) fn request(&mut self, notice: Notice, german: bool) -> Post {
        self.requested += 1;
        Post {
            serial: self.requested,
            notice,
            german,
        }
    }

    pub(crate) fn finish(&mut self, post: Post, accepted: bool) -> bool {
        if post.serial <= self.resolved {
            return false;
        }
        self.resolved = post.serial;
        let failed = !accepted;
        let changed = self.failed != failed;
        self.failed = failed;
        changed
    }
}

/// At most one pending post of each kind and language. An earlier duplicate
/// must not take the place of the most recent request in the delivery order.
#[derive(Default)]
pub(crate) struct Outbox(VecDeque<Post>);

impl Outbox {
    pub(crate) fn push(&mut self, post: Post) {
        self.0
            .retain(|p| p.notice != post.notice || p.german != post.german);
        self.0.push_back(post);
    }

    pub(crate) fn pop(&mut self) -> Option<Post> {
        self.0.pop_front()
    }
}

impl Notice {
    pub(crate) fn text(self, german: bool) -> &'static str {
        match (self, german) {
            (Self::Access, false) => {
                "Check the server connection, API key and permissions in Connection."
            }
            (Self::Access, true) => {
                "Prüfe unter Verbindung den Serverzugang, den API-Schlüssel und die Berechtigungen."
            }
            (Self::Failed, false) => "Synchronization needs attention. Open Overview for details.",
            (Self::Failed, true) => {
                "Die Synchronisierung benötigt deine Aufmerksamkeit. Details stehen in der Übersicht."
            }
            (Self::Completed, false) => "Your requested scan has finished.",
            (Self::Completed, true) => "Die angeforderte Prüfung ist abgeschlossen.",
        }
    }
}

impl Notifications {
    fn allow_problem(&mut self, now: Instant) -> bool {
        if self
            .last_problem
            .is_some_and(|last| now.duration_since(last) < Duration::from_secs(300))
        {
            return false;
        }
        self.last_problem = Some(now);
        true
    }

    pub(crate) fn watch(&mut self, failed: bool, german: bool, desktop: &Primary) {
        self.failures = if failed {
            self.failures.saturating_add(1)
        } else {
            0
        };
        if self.failures >= 2 && self.allow_problem(Instant::now()) {
            desktop.notify(Notice::Failed, german);
        }
    }

    pub(crate) fn scan(&mut self, failed: bool, german: bool, desktop: &Primary) {
        if !failed || self.allow_problem(Instant::now()) {
            let notice = if failed {
                Notice::Failed
            } else {
                Notice::Completed
            };
            desktop.notify(notice, german);
        }
    }

    pub(crate) fn access_failed(&mut self, german: bool, desktop: &Primary) {
        if self.allow_problem(Instant::now()) {
            desktop.notify(Notice::Access, german);
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn later_acceptance_clears_the_delivery_error_and_stale_answers_cannot_restore_it() {
        let mut delivery = Delivery::default();
        let first = delivery.request(Notice::Failed, false);
        let second = delivery.request(Notice::Access, true);
        let last = delivery.request(Notice::Completed, true);
        assert!(delivery.finish(first, false) && delivery.failed);
        assert!(delivery.finish(last, true) && !delivery.failed);
        assert!(!delivery.finish(second, false) && !delivery.failed);
        assert!(!delivery.finish(last, false) && !delivery.failed);
    }

    #[test]
    fn the_latest_duplicate_stays_after_an_intervening_post() {
        let mut delivery = Delivery::default();
        let mut queue = Outbox::default();
        queue.push(delivery.request(Notice::Completed, true));
        let second = delivery.request(Notice::Failed, true);
        let last = delivery.request(Notice::Completed, true);
        queue.push(second);
        queue.push(last);
        assert_eq!(queue.pop().unwrap().serial, second.serial);
        assert_eq!(queue.pop().unwrap().serial, last.serial);
        assert!(queue.pop().is_none());
    }

    #[test]
    fn repeated_failures_share_one_five_minute_interval() {
        let mut policy = Notifications::default();
        let first = Instant::now();
        assert!(policy.allow_problem(first));
        assert!(!policy.allow_problem(first + Duration::from_secs(299)));
        assert!(policy.allow_problem(first + Duration::from_secs(300)));
    }
}
