use super::{Action, App, Control, egui};
use crate::session_monitor::{self, Monitor, State};
use std::sync::{Arc, Mutex};

// Keep the portal's latest state outside the bounded tray queue. A full
// queue must not discard a logout or its cancellation.
struct Request {
    state: State,
    observed: bool,
    drained: bool,
}

impl Request {
    fn new() -> Self {
        Self {
            state: State::Running,
            observed: false,
            drained: false,
        }
    }

    fn change(&mut self, state: State) {
        if self.state != State::Ending {
            self.state = state;
            self.observed = false;
            self.drained = false;
        }
    }

    fn observe(&mut self) -> State {
        self.observed = true;
        self.state
    }

    fn drained(&mut self) {
        // A new Query may have arrived after the editor sampled state.
        self.drained = self.observed && self.state == State::Query;
    }
}

pub(super) struct Session {
    _monitor: Monitor,
    request: Arc<Mutex<Request>>,
    deferred: bool,
}

impl Session {
    pub(super) fn new(control: Control) -> Self {
        let request = Arc::new(Mutex::new(Request::new()));
        let changed = request.clone();
        let progress = request.clone();
        let monitor = session_monitor::start(
            move |state| {
                changed.lock().expect("session state").change(state);
                control.notify();
            },
            move || progress.lock().expect("session state").drained,
        );
        Self {
            _monitor: monitor,
            request,
            deferred: false,
        }
    }

    pub(super) fn defer_watch(&mut self) -> bool {
        self.deferred = self.request.lock().expect("session state").state != State::Running;
        self.deferred
    }

    pub(super) fn drained(&self) {
        self.request.lock().expect("session state").drained();
    }
}

impl App {
    pub(super) fn receive_session(&mut self, ctx: &egui::Context) {
        let state = self
            .session
            .request
            .lock()
            .expect("session state")
            .observe();
        if self.quit_after_work {
            return;
        }
        match state {
            State::Query if self.watching() && !self.stopping => {
                // Use the ordinary restart path. It waits for the old writer
                // to exit and lets Pause or Quit cancel the restart.
                self.after_watch = Some(Action::Watch);
                self.stop();
            }
            State::Running if self.session.deferred && self.running.is_none() => {
                self.session.deferred = false;
                if !self.paused {
                    self.start(ctx, Action::Watch);
                }
            }
            State::Ending => {
                // Logout has already been confirmed by the session manager.
                // Never apply a draft or ask for confirmation on a dying surface.
                let command = self.lifecycle.request_quit();
                self.host(ctx, command);
            }
            _ => {}
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn an_old_completion_cannot_acknowledge_a_new_query() {
        let mut request = Request::new();
        request.change(State::Query);
        assert_eq!(request.observe(), State::Query);
        request.drained();
        assert!(request.drained);
        request.change(State::Running);
        request.change(State::Query);
        request.drained();
        assert!(!request.drained);
        assert_eq!(request.observe(), State::Query);
        request.drained();
        assert!(request.drained);
    }

    #[test]
    fn cancellation_allows_monitoring_but_ending_is_final() {
        let mut request = Request::new();
        request.change(State::Query);
        request.change(State::Running);
        assert_eq!(request.observe(), State::Running);
        request.change(State::Ending);
        request.change(State::Running);
        request.change(State::Query);
        assert_eq!(request.observe(), State::Ending);
    }
}
