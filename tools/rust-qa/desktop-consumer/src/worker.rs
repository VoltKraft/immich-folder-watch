//! One FIFO owns the profile writes and the synthetic batch timer. Closing
//! its only sender drains all accepted work, even if the queue was full.
use super::{Mailbox, batch_name};
use std::io;
use std::sync::Arc;
use std::sync::mpsc::{self, Receiver, RecvTimeoutError, SyncSender, TrySendError};
use std::thread::{self, JoinHandle};
use std::time::{Duration, Instant};

const CAPACITY: usize = 16;
const BATCH_DELAY: Duration = Duration::from_millis(200);

pub(super) enum Command {
    Save(bool),
    Log(&'static str),
    Run(bool),
}

pub(super) struct Worker {
    commands: Option<SyncSender<Command>>,
    thread: Option<JoinHandle<io::Result<()>>>,
}

impl Worker {
    pub(super) fn start(
        mailbox: Arc<Mailbox>,
        save: impl Fn(bool) -> io::Result<()> + Send + 'static,
        record: impl Fn(&str) -> io::Result<()> + Send + 'static,
    ) -> io::Result<Self> {
        let (commands, receiver) = mpsc::sync_channel(CAPACITY);
        let thread = thread::Builder::new()
            .name("notebook-worker".into())
            .spawn(move || {
                let on_exit = OnExit(mailbox);
                run(receiver, &on_exit.0, save, record)
            })?;
        Ok(Self {
            commands: Some(commands),
            thread: Some(thread),
        })
    }

    pub(super) fn submit(&self, command: Command) -> Result<(), &'static str> {
        self.commands
            .as_ref()
            .ok_or("Notebook is stopping")?
            .try_send(command)
            .map_err(|error| match error {
                TrySendError::Full(_) => {
                    "Notebook queue full. Wait for writes to finish and retry."
                }
                TrySendError::Disconnected(_) => "Notebook worker stopped. Restart the notebook.",
            })
    }

    pub(super) fn drain(&mut self) {
        self.commands.take();
    }

    // Only the native event-loop owner joins, after the last frame and
    // before releasing the profile lock. This includes renderer failures.
    pub(super) fn finish(&mut self) -> io::Result<()> {
        self.drain();
        if let Some(worker) = self.thread.take() {
            worker
                .join()
                .map_err(|_| io::Error::other("Notebook worker failed"))??;
        }
        Ok(())
    }
}

impl Drop for Worker {
    fn drop(&mut self) {
        let _ = self.finish();
    }
}

struct OnExit(Arc<Mailbox>);

impl Drop for OnExit {
    fn drop(&mut self) {
        self.0.send(|input| input.stopped = true);
    }
}

struct Job {
    long: bool,
    completed: u64,
    sum: u64,
    next: Instant,
}

fn run(
    commands: Receiver<Command>,
    mailbox: &Mailbox,
    save: impl Fn(bool) -> io::Result<()>,
    record: impl Fn(&str) -> io::Result<()>,
) -> io::Result<()> {
    let log = |message: &str| {
        if let Err(error) = record(message) {
            mailbox.send(|input| input.log_error = Some(error));
        }
    };
    let mut job: Option<Job> = None;
    let mut save_error = None;
    loop {
        // Check the deadline before receiving so repeated activations cannot
        // starve the job. Quit also waits for an already accepted job.
        let command = if let Some(batch) = job.as_mut() {
            let wait = batch.next.saturating_duration_since(Instant::now());
            if wait.is_zero() {
                batch.completed += 1;
                batch.sum += batch.completed * batch.completed;
                batch.next += BATCH_DELAY;
                if batch.completed == if batch.long { 40 } else { 10 } {
                    let message = format!(
                        "Job completed: {} ({} batches, sum of squares {})",
                        batch_name(batch.long),
                        batch.completed,
                        batch.sum
                    );
                    log(&message);
                    mailbox.send(|input| input.job = Some((false, message)));
                    job = None;
                }
                continue;
            }
            match commands.recv_timeout(wait) {
                Ok(command) => command,
                Err(RecvTimeoutError::Timeout) => continue,
                Err(RecvTimeoutError::Disconnected) => {
                    thread::sleep(wait);
                    continue;
                }
            }
        } else {
            match commands.recv() {
                Ok(command) => command,
                Err(_) => {
                    record("Application stopped")?;
                    // A save can fail after Quit was pressed. Report the
                    // unresolved failure to the process owner as well.
                    return save_error.map_or(Ok(()), Err);
                }
            }
        };
        match command {
            Command::Log(message) => log(message),
            Command::Save(long) => {
                save_error = save(long).err();
                let result = save_error.as_ref().map_or(Ok(long), |e| Err(e.to_string()));
                mailbox.send(|input| input.saved = Some(result));
                if save_error.is_none() {
                    log(&format!("Settings saved: {}", batch_name(long)));
                }
            }
            Command::Run(long) => {
                let message = format!("Job started: {}", batch_name(long));
                log(&message);
                mailbox.send(|input| input.job = Some((true, message)));
                job = Some(Job {
                    long,
                    completed: 0,
                    sum: 0,
                    next: Instant::now() + BATCH_DELAY,
                });
            }
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::{Notebook, Shutdown};
    use std::sync::mpsc::channel;

    const TIMEOUT: Duration = Duration::from_secs(8);

    fn notebook(
        save: impl Fn(bool) -> io::Result<()> + Send + 'static,
        record: impl Fn(&str) -> io::Result<()> + Send + 'static,
    ) -> Notebook {
        let mailbox = Mailbox::new();
        let writer = Worker::start(mailbox.clone(), save, record).unwrap();
        Notebook::new(mailbox, writer, false, false)
    }

    fn quit(app: &mut Notebook) {
        app.mailbox.send(|input| input.quit = true);
        app.receive(None);
    }

    fn wait(app: &mut Notebook, ready: impl Fn(&Notebook) -> bool) {
        let deadline = Instant::now() + TIMEOUT;
        loop {
            app.receive(None);
            if ready(app) {
                return;
            }
            let remaining = deadline.saturating_duration_since(Instant::now());
            assert!(!remaining.is_zero(), "missing notebook update");
            thread::park_timeout(remaining);
        }
    }

    #[test]
    fn quit_during_save_drains_the_exact_draft_before_the_final_log_entry() {
        let (entered, pending) = channel();
        let (release, gate) = channel();
        let (record, log) = channel();
        let mut app = notebook(
            move |value| {
                entered.send(value).unwrap();
                gate.recv_timeout(TIMEOUT).unwrap();
                Ok(())
            },
            move |message| {
                record.send(message.to_owned()).unwrap();
                Ok(())
            },
        );
        app.draft = true;
        app.save();
        assert!(pending.recv_timeout(TIMEOUT).unwrap());
        app.draft = false;
        app.save();
        app.start_job();
        assert!(!app.job_running);
        app.submit(Command::Log("Window hidden"));
        quit(&mut app);
        assert!(app.saving && !app.saved);
        assert_eq!(app.lifecycle.shutdown(), Shutdown::Draining);
        assert!(log.try_recv().is_err());
        release.send(()).unwrap();
        wait(&mut app, |app| {
            app.lifecycle.shutdown() == Shutdown::Finished
        });
        app.worker.finish().unwrap();
        assert!(app.saved && !app.saving && !app.draft);
        assert_eq!(
            log.into_iter().collect::<Vec<_>>(),
            [
                "Settings saved: long batches",
                "Window hidden",
                "Application stopped"
            ]
        );
    }

    #[test]
    fn failed_save_keeps_the_old_setting_and_allows_retry() {
        let (record, log) = channel();
        let first = std::cell::Cell::new(true);
        let mut app = notebook(
            move |_| {
                if first.replace(false) {
                    return Err(io::Error::other("flush failed"));
                }
                Ok(())
            },
            move |message| {
                record.send(message.to_owned()).unwrap();
                Ok(())
            },
        );
        app.draft = true;
        app.save();
        wait(&mut app, |app| !app.saving);
        assert!(!app.saved && app.draft);
        assert!(app.save_error.as_ref().unwrap().contains("flush failed"));
        assert!(log.try_recv().is_err());
        app.save();
        wait(&mut app, |app| !app.saving);
        assert!(app.saved && app.save_error.is_none());
        quit(&mut app);
        app.worker.finish().unwrap();
        assert_eq!(
            log.into_iter().collect::<Vec<_>>(),
            ["Settings saved: long batches", "Application stopped"]
        );
    }

    #[test]
    fn a_full_queue_refuses_save_visibly_but_cannot_refuse_quit() {
        let (entered, pending) = channel();
        let (release, gate) = channel();
        let (record, log) = channel();
        let mut app = notebook(
            |_| panic!("refused save reached the writer"),
            move |message| {
                if message == "Window hidden" {
                    entered.send(()).unwrap();
                    gate.recv_timeout(TIMEOUT).unwrap();
                }
                record.send(message.to_owned()).unwrap();
                Ok(())
            },
        );
        assert!(app.submit(Command::Log("Window hidden")));
        pending.recv_timeout(TIMEOUT).unwrap();
        for _ in 0..CAPACITY {
            assert!(app.submit(Command::Log("Window opened")));
        }
        app.draft = true;
        app.save();
        assert!(!app.saving && !app.saved && app.draft);
        assert!(app.busy.unwrap().contains("queue full"));
        quit(&mut app);
        assert_eq!(app.lifecycle.shutdown(), Shutdown::Draining);
        release.send(()).unwrap();
        wait(&mut app, |app| {
            app.lifecycle.shutdown() == Shutdown::Finished
        });
        app.worker.finish().unwrap();
        let messages: Vec<_> = log.into_iter().collect();
        assert_eq!(messages.len(), CAPACITY + 2);
        assert_eq!(messages[0], "Window hidden");
        assert!(messages[1..=CAPACITY].iter().all(|m| m == "Window opened"));
        assert_eq!(messages.last().unwrap(), "Application stopped");
    }

    #[test]
    fn hidden_job_drains_without_frames_and_reports_log_failure() {
        let (record, log) = channel();
        let mut app = notebook(
            |_| Ok(()),
            move |message| {
                record.send(message.to_owned()).unwrap();
                if message == "Window hidden" {
                    return Err(io::Error::other("log unavailable"));
                }
                Ok(())
            },
        );
        app.start_job();
        let hide = app.lifecycle.close_window();
        app.apply(hide, None);
        quit(&mut app);
        assert_eq!(app.lifecycle.shutdown(), Shutdown::Draining);
        app.worker.finish().unwrap();
        app.receive(None);
        assert_eq!(app.lifecycle.shutdown(), Shutdown::Finished);
        assert!(!app.job_running);
        assert!(app.error.as_ref().unwrap().contains("log unavailable"));
        assert_eq!(
            log.into_iter().collect::<Vec<_>>(),
            [
                "Job started: short batches",
                "Window hidden",
                "Job completed: short batches (10 batches, sum of squares 385)",
                "Application stopped"
            ]
        );
    }
}
