//! Resolve the local calendar fields returned by older or compatible Immich servers.
use ifw_legacy::timestamp::{LocalClockTicks, UtcTicks};

#[cfg(target_os = "linux")]
mod linux;
#[cfg(windows)]
mod windows;

pub(super) fn to_utc(clock: LocalClockTicks) -> Option<UtcTicks> {
    #[cfg(target_os = "linux")]
    let offset = linux::offset(clock);
    #[cfg(windows)]
    let offset = windows::offset(clock);
    #[cfg(not(any(windows, target_os = "linux")))]
    let offset = None;
    clock.at_offset(offset?).ok()
}
