//! Resolve the local calendar fields returned by older or compatible Immich servers.
use ifw_legacy::timestamp::{LocalClockTicks, UtcTicks};

#[cfg(target_os = "linux")]
mod linux;
#[cfg(windows)]
mod windows;

/// Display a completed server check in the operating system's time zone.
pub fn local_time_of_day(instant: UtcTicks) -> Option<String> {
    #[cfg(target_os = "linux")]
    let clock = linux::clock(instant.to_unix_time().0);
    #[cfg(windows)]
    let clock = windows::clock(instant);
    #[cfg(not(any(windows, target_os = "linux")))]
    let clock = {
        let _ = instant;
        None::<[u16; 3]>
    };
    clock.map(|[h, m, s]| format!("{h:02}:{m:02}:{s:02}"))
}

pub(super) fn to_utc(clock: LocalClockTicks) -> Option<UtcTicks> {
    #[cfg(target_os = "linux")]
    let offset = linux::offset(clock);
    #[cfg(windows)]
    let offset = windows::offset(clock);
    #[cfg(not(any(windows, target_os = "linux")))]
    let offset = None;
    clock.at_offset(offset?).ok()
}
