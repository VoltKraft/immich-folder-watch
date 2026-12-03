//! Desktop messages contain fixed text. File paths and remote responses stay in the editor.
#[cfg(target_os = "linux")]
use crate::platform_linux::Primary;
#[cfg(windows)]
use crate::platform_windows::Primary;
use std::time::{Duration, Instant};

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
    fn repeated_failures_share_one_five_minute_interval() {
        let mut policy = Notifications::default();
        let first = Instant::now();
        assert!(policy.allow_problem(first));
        assert!(!policy.allow_problem(first + Duration::from_secs(299)));
        assert!(policy.allow_problem(first + Duration::from_secs(300)));
    }
}
