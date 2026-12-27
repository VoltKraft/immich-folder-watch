//! Resolve a local wall clock against the system time zone on Linux.
#![allow(unsafe_code)]

use ifw_legacy::timestamp::LocalClockTicks;
use std::{mem::MaybeUninit, sync::OnceLock};

const DAY: i64 = 86_400;
const MAX_OFFSET: i64 = 14 * 3600;

#[derive(Clone, Copy, PartialEq, Eq)]
struct Period {
    seconds: i64,
    daylight: bool,
}

fn broken_down(instant: libc::time_t) -> Option<libc::tm> {
    let mut broken_down = MaybeUninit::<libc::tm>::uninit();
    // Both pointers live through the call. localtime_r initializes our private
    // result on success. We only copy scalar fields, never the zone-name pointer.
    let result = unsafe { libc::localtime_r(&instant, broken_down.as_mut_ptr()) };
    if result.is_null() {
        return None;
    }
    Some(unsafe { broken_down.assume_init() })
}

pub(super) fn clock(instant: libc::time_t) -> Option<[i32; 3]> {
    let value = broken_down(instant)?;
    Some([value.tm_hour, value.tm_min, value.tm_sec])
}

fn period(instant: libc::time_t) -> Option<Period> {
    let value = broken_down(instant)?;
    Some(Period {
        seconds: value.tm_gmtoff,
        daylight: value.tm_isdst > 0,
    })
}

fn standard_offset() -> Option<i64> {
    static BASE: OnceLock<Option<i64>> = OnceLock::new();
    *BASE.get_or_init(|| {
        // TimeZoneInfo's base is the most recent standard offset. Some zones
        // mark winter as daylight time or stay in daylight time for years.
        // SAFETY: a null output pointer asks time() to return the Unix seconds.
        let mut sample = unsafe { libc::time(std::ptr::null_mut()) };
        const YEAR_1800: i64 = -5_364_662_400; // Predates seasonal clock changes.
        // Bound initialization even for an artificial all-daylight rule and
        // a system clock far in the future.
        let earliest = YEAR_1800.max(sample.saturating_sub(400 * 366 * DAY));
        loop {
            let current = period(sample)?;
            if !current.daylight {
                return Some(current.seconds / 60 * 60);
            }
            if sample <= earliest {
                return Some(0);
            }
            sample -= DAY;
        }
    })
}

impl Period {
    fn adjusted_offset(self, base: i64) -> i64 {
        // For offsets with seconds the shipping reader reconstructs the
        // adjustment from its signed hours and minutes components, including
        // on opposite sides of a historical date-line change.
        let delta = self.seconds - base;
        let adjustment = if delta % 60 == 0 {
            delta
        } else {
            delta % DAY / 60 * 60
        };
        (base + adjustment).clamp(-MAX_OFFSET, MAX_OFFSET)
    }
}

pub(super) fn offset(clock: LocalClockTicks) -> Option<i16> {
    let wall = clock.unix_wall_seconds();
    let base = standard_offset()?;
    // Include both candidate UTC instants and the whole daylight adjustment,
    // including historical date-line moves. Most dates need just two lookups.
    let mut low = wall - 2 * DAY;
    let mut high = wall + 2 * DAY;
    let before = period(low)?;
    let after = period(high)?;
    let mut chosen = before.adjusted_offset(base);
    if before != after {
        while high - low > 1 {
            let middle = low + (high - low) / 2;
            if period(middle)? == before {
                low = middle;
            } else {
                high = middle;
            }
        }
        // The transition occurs at the wall clock on the outgoing rule.
        // If a positive daylight adjustment creates a skipped or repeated
        // interval, DateTimeOffset interprets that interval as standard time.
        let elapsed = wall - (high + chosen);
        let active = if elapsed < 0 { before } else { after };
        chosen = active.adjusted_offset(base);
        // A date-line move belongs to the underlying standard offset. The
        // daylight adjustment on the old side remains within half a day.
        let mut delta = chosen - base;
        if delta < -DAY / 2 {
            delta += DAY;
        } else if delta > DAY / 2 {
            delta -= DAY;
        }
        if active.daylight && (-delta..delta).contains(&elapsed) {
            chosen -= delta;
        }
    }
    Some((chosen / 60) as i16)
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn historical_offsets_follow_the_shipping_minute_adjustment() {
        // Paris local mean time, Los Angeles local mean time, Apia after the
        // 1892 date-line move and Manila before its 1844 date-line move.
        for (seconds, base_minutes, expected_minutes) in [
            (561, 60, 10),
            (-28_378, -480, -473),
            (-41_216, 780, 754),
            (-57_360, 480, -840),
        ] {
            let period = Period {
                seconds,
                daylight: false,
            };
            assert_eq!(
                period.adjusted_offset(base_minutes * 60),
                expected_minutes * 60
            );
        }
    }
}
