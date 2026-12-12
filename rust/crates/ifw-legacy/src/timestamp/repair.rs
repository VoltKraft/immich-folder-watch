use super::{TICKS_PER_DAY, TICKS_PER_SECOND, TimestampError, UtcTicks, digits};

/// A decoded DateTimeOffset string from a shipping timestamp-repair record.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum RepairTimestamp {
    Utc(UtcTicks),
    /// The string omitted its offset. The shipping reader consults the host's
    /// local time zone for this particular date and wall-clock time.
    Local(LocalClockTicks),
}

/// Calendar ticks before a time zone has been applied (the .NET DateTime scale).
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub struct LocalClockTicks(u64);

impl LocalClockTicks {
    pub fn ticks(self) -> u64 {
        self.0
    }

    /// Local Gregorian `[year, month, day]` and `[hour, minute, second]` before conversion.
    pub fn calendar(self) -> ([u16; 3], [u16; 3]) {
        UtcTicks(self.0).calendar()
    }

    /// Calendar fields from a native time-zone transition, in 100 ns units.
    pub fn from_calendar(
        date: [u32; 3],
        time: [u32; 3],
        fraction: u32,
    ) -> Result<Self, TimestampError> {
        if fraction >= TICKS_PER_SECOND as u32 {
            return Err(TimestampError::Range);
        }
        Ok(Self(UtcTicks::from_calendar(date, time, fraction)?.ticks()))
    }

    /// Whole seconds from the Unix epoch on the wall clock, before applying an offset.
    pub fn unix_wall_seconds(self) -> i64 {
        UtcTicks(self.0).to_unix_time().0
    }

    /// Apply the signed local-minus-UTC offset for this wall-clock time.
    pub fn at_offset(self, minutes: i16) -> Result<UtcTicks, TimestampError> {
        if !(-840..=840).contains(&minutes) {
            return Err(TimestampError::Range);
        }
        let adjustment = -i64::from(minutes) * 60 * TICKS_PER_SECOND as i64;
        let ticks = self
            .0
            .checked_add_signed(adjustment)
            .ok_or(TimestampError::Range)?;
        UtcTicks::from_ticks(ticks)
    }
}

impl RepairTimestamp {
    /// Parse the unescaped JSON string. Explicit offsets yield UTC immediately.
    pub fn parse(value: &str) -> Result<Self, TimestampError> {
        if !(10..=42).contains(&value.len()) || !value.is_ascii() {
            return Err(TimestampError::Format);
        }
        let (date, tail) = value.split_at(10);
        let date = date.as_bytes();
        if date[4] != b'-' || date[7] != b'-' {
            return Err(TimestampError::Format);
        }
        let ymd = [
            digits(&date[..4])?,
            digits(&date[5..7])?,
            digits(&date[8..])?,
        ];
        if tail.is_empty() {
            return Ok(Self::Local(LocalClockTicks(
                UtcTicks::from_calendar(ymd, [0; 3], 0)?.ticks(),
            )));
        }
        let tail = tail.strip_prefix('T').ok_or(TimestampError::Format)?;
        // The shipping reader accepts an empty fraction before a zone designator.
        // A period at the very end of the string fails conversion.
        if tail.ends_with('.') {
            return Err(TimestampError::Format);
        }
        let (time, zone) = tail.split_at(tail.find(['+', '-', 'Z']).unwrap_or(tail.len()));
        let ([hour, minute, second], fraction) = parse_time(time)?;
        let ticks = if hour == 24 && minute == 0 && second == 0 && fraction == 0 {
            UtcTicks::from_ticks(UtcTicks::from_calendar(ymd, [0; 3], 0)?.ticks() + TICKS_PER_DAY)?
        } else {
            UtcTicks::from_calendar(ymd, [hour, minute, second], fraction)?
        };
        let wall = LocalClockTicks(ticks.ticks());
        match zone {
            "" => Ok(Self::Local(wall)),
            "Z" => Ok(Self::Utc(ticks)),
            _ => Ok(Self::Utc(wall.at_offset(parse_offset(zone.as_bytes())?)?)),
        }
    }
}

fn parse_time(time: &str) -> Result<([u32; 3], u32), TimestampError> {
    let (whole, fraction) = match time.split_once('.') {
        Some((whole, raw)) => {
            if whole.len() != 8 || raw.len() > 16 || !raw.bytes().all(|b| b.is_ascii_digit()) {
                return Err(TimestampError::Format);
            }
            let len = raw.len().min(7);
            let ticks = digits(&raw.as_bytes()[..len])? * 10_u32.pow(7 - len as u32);
            (whole, ticks)
        }
        None => (time, 0),
    };
    let clock = whole.as_bytes();
    if !matches!(clock.len(), 5 | 8) || clock[2] != b':' {
        return Err(TimestampError::Format);
    }
    let second = match &clock[5..] {
        [] => 0,
        [b':', a, b] => digits(&[*a, *b])?,
        _ => return Err(TimestampError::Format),
    };
    Ok((
        [digits(&clock[..2])?, digits(&clock[3..5])?, second],
        fraction,
    ))
}

fn parse_offset(zone: &[u8]) -> Result<i16, TimestampError> {
    let (sign, rest) = zone.split_first().ok_or(TimestampError::Format)?;
    let (hour, minute) = match rest {
        [h, i] => (digits(&[*h, *i])?, 0),
        [h, i, b':', m, n] => (digits(&[*h, *i])?, digits(&[*m, *n])?),
        _ => return Err(TimestampError::Format),
    };
    if minute > 59 || hour > 14 || (hour == 14 && minute != 0) {
        return Err(TimestampError::Range);
    }
    let total = (hour * 60 + minute) as i16;
    match sign {
        b'+' => Ok(total),
        b'-' => Ok(-total),
        _ => Err(TimestampError::Format),
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn explicit_offsets_truncate_to_complete_ticks_across_day_boundaries() {
        for (input, expected) in [
            (
                "2024-03-01T01:04:05.1234567891234567+02:00",
                "2024-02-29T23:04:05.1234567+00:00",
            ),
            ("2024-02-29T23:04-14", "2024-03-01T13:04:00+00:00"),
            ("2024-02-29T23:04:05.1Z", "2024-02-29T23:04:05.1+00:00"),
            ("2024-02-29T23:04+01:30", "2024-02-29T21:34:00+00:00"),
            ("0001-01-01T14:00+14:00", "0001-01-01T00:00:00+00:00"),
            ("2024-02-29T24:00Z", "2024-03-01T00:00:00+00:00"),
            ("2024-02-29T24:00:00.00000001Z", "2024-03-01T00:00:00+00:00"),
            ("2024-02-29T23:04:05.Z", "2024-02-29T23:04:05+00:00"),
        ] {
            assert_eq!(
                RepairTimestamp::parse(input),
                Ok(RepairTimestamp::Utc(
                    UtcTicks::parse_json_utc_scalar(expected).unwrap()
                )),
                "{input}"
            );
        }
    }

    #[test]
    fn unzoned_wall_times_require_an_offset_for_their_own_date() {
        for (value, midnight) in [("2024-02-29", true), ("2024-02-29T23:04", false)] {
            let RepairTimestamp::Local(clock) = RepairTimestamp::parse(value).unwrap() else {
                panic!("{value}")
            };
            let utc = if midnight {
                "2024-02-29T05:00:00+00:00"
            } else {
                "2024-03-01T04:04:00+00:00"
            };
            assert_eq!(clock.at_offset(-300).unwrap().format_json_utc_scalar(), utc);
            assert_eq!(clock.at_offset(0).unwrap().ticks(), clock.ticks());
            assert_eq!(clock.at_offset(841), Err(TimestampError::Range));
        }
    }

    #[test]
    fn malformed_clocks_offsets_and_out_of_range_instants_are_rejected() {
        for input in [
            "",
            "2024-02-29Z",
            "2024-02-29T",
            "2024-02-29T23",
            "2024-02-29T23:04.5Z",
            "2024-02-29T23:04:05.",
            "2024-02-29T23:04:05.12345678912345678Z",
            "2024-02-29T23:04:05.1234567pZ",
            "2024-02-29t23:04Z",
            "2024-02-29T23:04z",
            "2024-02-29T23:04Z+00",
            "2024-02-29T23:04+1400",
            "2024-02-29T23:04+14:01",
            "2024-02-29T23:04-00:60",
            "2024-02-29T23:04+1",
            "2024-02-29T23:04+０１",
            "2024-02-29T24:01Z",
            "2024-02-29T24:00:00.0000001Z",
            "2016-12-31T23:59:60Z",
            "9999-12-31T24:00+14",
            "0001-01-01T00:00+00:01",
            "9999-12-31T23:59-00:01",
        ] {
            assert!(RepairTimestamp::parse(input).is_err(), "{input}");
        }
    }
}
