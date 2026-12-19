//! Native activation and tray actions scoped to one Job Notebook profile.
use std::sync::Arc;

#[cfg(target_os = "linux")]
mod linux;
#[cfg(target_os = "linux")]
use linux as native;
#[cfg(windows)]
mod windows;
#[cfg(windows)]
use windows as native;

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum Event {
    Available(bool),
    Open,
    Quit,
}

type Dispatch = Arc<dyn Fn(Event) + Send + Sync>;

pub use native::Tray;

fn check_key(key: &str) -> Result<(), String> {
    if key.is_empty() || key.len() > 64 || !key.bytes().all(|c| c.is_ascii_hexdigit()) {
        Err("Invalid application profile identity".into())
    } else {
        Ok(())
    }
}

/// Return true when the owning desktop acknowledges the launch.
pub fn activate_existing(key: &str, background: bool) -> Result<bool, String> {
    check_key(key)?;
    native::activate_existing(key, background).map_err(|error| error.to_string())
}

/// Keep the returned owner alive through the application's shutdown drain.
pub fn start(key: &str, callback: impl Fn(Event) + Send + Sync + 'static) -> Result<Tray, String> {
    check_key(key)?;
    native::start(key, Arc::new(callback)).map_err(|error| error.to_string())
}
