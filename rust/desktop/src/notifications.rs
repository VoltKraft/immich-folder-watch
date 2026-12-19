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
    scan_failed: Option<bool>,
    last_sync_problem: Option<Instant>,
    last_access_problem: Option<Instant>,
}

#[derive(Copy, Clone)]
enum Report {
    Watch { failed: bool },
    Scan { failed: bool },
    AccessFailed,
}

#[derive(Copy, Clone, Debug, PartialEq, Eq)]
pub(crate) enum Notice {
    Access,
    Failed,
    Completed,
}

#[derive(Clone, Copy)]
pub(crate) struct Post {
    pub(crate) serial: u64,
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
    fn notice(&mut self, report: Report, now: Instant) -> Option<Notice> {
        let (last, notice) = match report {
            Report::Watch { failed } => {
                self.failures = if failed {
                    self.failures.saturating_add(1)
                } else {
                    0
                };
                if self.failures < 2 {
                    return None;
                }
                (&mut self.last_sync_problem, Notice::Failed)
            }
            Report::Scan { failed: true } => (&mut self.last_sync_problem, Notice::Failed),
            Report::Scan { failed: false } => return Some(Notice::Completed),
            Report::AccessFailed => (&mut self.last_access_problem, Notice::Access),
        };
        if last.is_some_and(|last| now.duration_since(last) < Duration::from_secs(300)) {
            return None;
        }
        *last = Some(now);
        Some(notice)
    }

    fn post(&mut self, report: Report, german: bool, desktop: &Primary) {
        if let Some(notice) = self.notice(report, Instant::now()) {
            desktop.notify(notice, german);
        }
    }

    pub(crate) fn watch(&mut self, failed: bool, german: bool, desktop: &Primary) {
        self.post(Report::Watch { failed }, german, desktop);
    }

    // The final counts precede the worker's storage flush and exit status.
    // A report alone cannot confirm a successful one-shot scan.
    pub(crate) fn scan_report(&mut self, failed: Option<bool>, pending: u64) {
        self.scan_failed = if pending > 0 { Some(true) } else { failed };
    }

    fn scan_outcome(&mut self, success: bool) -> Option<Report> {
        let reported = self.scan_failed.take();
        let failed = if success { reported? } else { true };
        Some(Report::Scan { failed })
    }

    pub(crate) fn finish_scan(&mut self, success: bool, german: bool, desktop: &Primary) {
        if let Some(report) = self.scan_outcome(success) {
            self.post(report, german, desktop);
        }
    }

    pub(crate) fn access_failed(&mut self, german: bool, desktop: &Primary) {
        self.post(Report::AccessFailed, german, desktop);
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn scan_success_requires_both_final_counts_and_a_clean_exit() {
        let mut policy = Notifications::default();
        let now = Instant::now();
        for (reported, pending, success, expected) in [
            (Some(false), 1, false, Some(Notice::Failed)),
            (Some(false), 0, false, Some(Notice::Failed)),
            (None, 0, false, Some(Notice::Failed)),
            (Some(true), 0, true, Some(Notice::Failed)),
            (Some(false), 1, true, Some(Notice::Failed)),
            (None, 0, true, None),
            (Some(false), 0, true, Some(Notice::Completed)),
        ] {
            policy.scan_report(reported, pending);
            let report = policy.scan_outcome(success);
            let mut fresh = Notifications::default();
            assert_eq!(report.and_then(|r| fresh.notice(r, now)), expected);
            assert!(policy.scan_outcome(true).is_none());
        }
    }

    #[test]
    fn later_acceptance_clears_the_delivery_error_and_stale_answers_cannot_restore_it() {
        let mut delivery = Delivery::default();
        let first = delivery.request(Notice::Failed, false);
        assert!(delivery.finish(first, false) && delivery.failed);
        let second = delivery.request(Notice::Access, true);
        let last = delivery.request(Notice::Completed, true);
        assert!(delivery.failed);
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
    fn each_problem_gets_its_own_five_minutes_from_its_last_request() {
        let now = Instant::now();
        let sync = (Report::Scan { failed: true }, Notice::Failed);
        let access = (Report::AccessFailed, Notice::Access);
        for ((first, first_notice), (second, second_notice)) in [(sync, access), (access, sync)] {
            let mut policy = Notifications::default();
            let mut at =
                |report, seconds| policy.notice(report, now + Duration::from_secs(seconds));
            assert_eq!(at(first, 0), Some(first_notice));
            assert_eq!(at(second, 1), Some(second_notice));
            assert_eq!(at(first, 299), None);
            assert_eq!(at(first, 300), Some(first_notice));
            assert_eq!(at(second, 300), None);
            assert_eq!(at(second, 301), Some(second_notice));
        }
    }

    #[test]
    fn watcher_requires_two_consecutive_failures_and_shares_the_failed_scan_limit() {
        let mut policy = Notifications::default();
        let now = Instant::now();
        let watch = Report::Watch { failed: true };
        let scan = Report::Scan { failed: true };
        let completed = Report::Scan { failed: false };
        assert_eq!(policy.notice(watch, now), None);
        assert_eq!(policy.notice(Report::Watch { failed: false }, now), None);
        assert_eq!(policy.notice(watch, now), None);
        assert_eq!(policy.notice(watch, now), Some(Notice::Failed));
        assert_eq!(policy.notice(scan, now), None);
        assert_eq!(policy.notice(completed, now), Some(Notice::Completed));
        assert_eq!(policy.notice(completed, now), Some(Notice::Completed));
        assert_eq!(policy.notice(watch, now), None);
        let later = now + Duration::from_secs(300);
        assert_eq!(policy.notice(scan, later), Some(Notice::Failed));
        assert_eq!(policy.notice(watch, later), None);
    }
}
