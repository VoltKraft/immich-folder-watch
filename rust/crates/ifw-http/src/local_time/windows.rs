//! Resolve a local wall clock with the Windows time-zone rule for its year.
#![allow(unsafe_code)]

use ifw_legacy::timestamp::{LocalClockTicks, UtcTicks};
use windows_sys::Win32::Foundation::SYSTEMTIME;
use windows_sys::Win32::System::Time::{
    DYNAMIC_TIME_ZONE_INFORMATION, GetDynamicTimeZoneInformation, GetTimeZoneInformationForYear,
    SystemTimeToTzSpecificLocalTimeEx, TIME_ZONE_ID_INVALID, TIME_ZONE_INFORMATION,
};

const TICKS_PER_MINUTE: i64 = 600_000_000;
const TICKS_PER_DAY: i64 = 1440 * TICKS_PER_MINUTE;

pub(super) fn clock(instant: UtcTicks) -> Option<[u16; 3]> {
    let ([year, month, day], [hour, minute, second]) = instant.calendar();
    let utc = SYSTEMTIME {
        wYear: year,
        wMonth: month,
        wDay: day,
        wHour: hour,
        wMinute: minute,
        wSecond: second,
        ..Default::default()
    };
    let mut local = SYSTEMTIME::default();
    // A null zone selects Windows' current dynamic time zone for this UTC instant.
    if unsafe { SystemTimeToTzSpecificLocalTimeEx(std::ptr::null(), &utc, &mut local) } == 0 {
        return None;
    }
    Some([local.wHour, local.wMinute, local.wSecond])
}

pub(super) fn offset(clock: LocalClockTicks) -> Option<i16> {
    let mut local = DYNAMIC_TIME_ZONE_INFORMATION::default();
    // Both Win32 calls write into owned structures and retain no pointers.
    if unsafe { GetDynamicTimeZoneInformation(&mut local) } == TIME_ZONE_ID_INVALID {
        return None;
    }
    if local.DynamicDaylightTimeDisabled {
        return valid_offset(-i64::from(local.Bias));
    }
    let year = clock.calendar().0[0];
    let mut rule = TIME_ZONE_INFORMATION::default();
    if unsafe { GetTimeZoneInformationForYear(year, &local, &mut rule) } == 0 {
        return None;
    }
    year_offset(clock, year, &rule)
}

fn valid_offset(minutes: i64) -> Option<i16> {
    (-840..=840).contains(&minutes).then_some(minutes as i16)
}

fn year_offset(clock: LocalClockTicks, year: u16, rule: &TIME_ZONE_INFORMATION) -> Option<i16> {
    let mut standard = -i64::from(rule.Bias);
    if rule.StandardDate.wMonth == 0 || rule.DaylightBias == 0 {
        return valid_offset(standard);
    }
    let mut daylight_delta = -i64::from(rule.DaylightBias);
    // Some historical Windows entries encode a change across the date line
    // in the daylight bias. TimeZoneInfo moves the whole day into the base offset.
    if daylight_delta.abs() > 720 {
        let day = daylight_delta.signum() * 1440;
        standard += day;
        daylight_delta -= day;
    }
    let start = transition_ticks(year, &rule.DaylightDate)?;
    let end = transition_ticks(year, &rule.StandardDate)?;
    if start == end {
        return valid_offset(standard);
    }
    // Offset-free DateTimeOffset input uses standard time for both the skipped
    // and repeated intervals. The Win32 local-to-UTC conversion picks daylight
    // time during the repeated interval, so use the local transition boundaries.
    let forward = daylight_delta.max(0) * TICKS_PER_MINUTE;
    let start = if year_marker(&rule.DaylightDate) {
        0
    } else {
        start + forward
    };
    let end = if year_marker(&rule.StandardDate) {
        LocalClockTicks::from_calendar([u32::from(year), 12, 31], [23, 59, 59], 9_999_999)
            .ok()?
            .ticks() as i64
    } else {
        end - forward
    };
    let wall = clock.ticks() as i64;
    let daylight = if start <= end {
        (start..end).contains(&wall)
    } else {
        wall >= start || wall < end
    };
    valid_offset(if daylight {
        standard + daylight_delta
    } else {
        standard
    })
}

// TimeZoneInfo interprets a January 1 midnight marker as daylight already
// in effect when the year begins, or still in effect when the year ends.
fn year_marker(date: &SYSTEMTIME) -> bool {
    date.wMonth == 1
        && (date.wYear == 0 || date.wDay == 1)
        && [date.wHour, date.wMinute, date.wSecond] == [0; 3]
}

fn transition_ticks(year: u16, rule: &SYSTEMTIME) -> Option<i64> {
    let month = u32::from(rule.wMonth);
    let time = [rule.wHour, rule.wMinute, rule.wSecond].map(u32::from);
    let fraction = u32::from(rule.wMilliseconds) * 10_000;
    let at = |day| {
        LocalClockTicks::from_calendar([u32::from(year), month, day], time, fraction)
            .ok()
            .map(|clock| clock.ticks() as i64)
    };
    if rule.wYear != 0 {
        let day = u32::from(rule.wDay);
        if !(1..=31).contains(&day) {
            return None;
        }
        // A fixed February 29 rule falls on February 28 in a common year.
        return (day.min(28)..=day).rev().find_map(at);
    }
    if !(1..=5).contains(&rule.wDay) || rule.wDayOfWeek > 6 {
        return None;
    }
    // 0001-01-01 was Monday. Win32 numbers Sunday as zero.
    let first_weekday = ((at(1)? / TICKS_PER_DAY + 1) % 7) as u32;
    let weekday_offset = (u32::from(rule.wDayOfWeek) + 7 - first_weekday) % 7;
    let day = 1 + weekday_offset + 7 * u32::from(rule.wDay - 1);
    match (at(day), rule.wDay) {
        (None, 5) => at(day - 7),
        (date, _) => date,
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use ifw_legacy::timestamp::RepairTimestamp;

    fn last_sunday(month: u16, hour: u16) -> SYSTEMTIME {
        SYSTEMTIME {
            wMonth: month,
            wDay: 5,
            wHour: hour,
            ..Default::default()
        }
    }

    fn check(rule: &TIME_ZONE_INFORMATION, cases: &[(&str, i16)]) {
        for &(text, expected) in cases {
            let RepairTimestamp::Local(clock) = RepairTimestamp::parse(text).unwrap() else {
                panic!("{text}");
            };
            assert_eq!(
                year_offset(clock, clock.calendar().0[0], rule),
                Some(expected),
                "{text}"
            );
        }
    }

    #[test]
    fn berlin_skipped_and_repeated_times_use_standard_offset() {
        let rule = TIME_ZONE_INFORMATION {
            Bias: -60,
            DaylightBias: -60,
            DaylightDate: last_sunday(3, 2),
            StandardDate: last_sunday(10, 3),
            ..Default::default()
        };
        check(
            &rule,
            &[
                ("2020-03-29T02:59:59.9999999", 60),
                ("2020-03-29T03:00:00", 120),
                ("2020-10-25T01:59:59.9999999", 120),
                ("2020-10-25T02:00:00", 60),
            ],
        );
    }

    #[test]
    fn southern_half_hour_daylight_and_negative_daylight_use_the_actual_delta() {
        let mut rule = TIME_ZONE_INFORMATION {
            Bias: -630,
            DaylightBias: -30,
            DaylightDate: last_sunday(10, 2),
            StandardDate: last_sunday(3, 2),
            ..Default::default()
        };
        check(
            &rule,
            &[
                ("2021-10-31T02:15:00", 630),
                ("2021-10-31T02:30:00", 660),
                ("2021-01-15T12:00:00", 660),
                ("2021-03-28T01:30:00", 630),
            ],
        );
        rule.DaylightBias = 30;
        check(
            &rule,
            &[
                ("2021-10-31T01:45:00", 630),
                ("2021-10-31T02:00:00", 600),
                ("2021-03-28T01:59:59", 600),
                ("2021-03-28T02:15:00", 630),
            ],
        );
    }

    #[test]
    fn fixed_leap_day_and_end_of_year_markers_use_dotnet_calendar_ticks() {
        let rule = TIME_ZONE_INFORMATION {
            Bias: 0,
            DaylightBias: -60,
            DaylightDate: SYSTEMTIME {
                wYear: 2020,
                wMonth: 2,
                wDay: 29,
                wHour: 2,
                wMilliseconds: 10,
                ..Default::default()
            },
            StandardDate: SYSTEMTIME {
                wYear: 2020,
                wMonth: 1,
                wDay: 1,
                wMilliseconds: 1,
                ..Default::default()
            },
            ..Default::default()
        };
        check(
            &rule,
            &[
                ("1500-02-28T03:00:00.0099999", 0),
                ("1500-02-28T03:00:00.01", 60),
                ("2020-02-28T12:00:00", 0),
                ("2020-02-29T12:00:00", 60),
                ("2020-12-31T23:59:59.9999998", 60),
                ("2020-12-31T23:59:59.9999999", 0),
            ],
        );
    }
}
