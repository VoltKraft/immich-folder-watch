//! Runtime validation of the shipping watch and retry scheduling settings.

use std::fmt;

/// A scheduling field whose normalized signed 32-bit value is zero or negative.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum NonPositiveSetting {
    BatchIntervalSeconds,
    MaxBatchSize,
    FileReadyTimeoutSeconds,
    MaxAttempts,
    BaseDelayMilliseconds,
}

impl fmt::Display for NonPositiveSetting {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        let field = match self {
            Self::BatchIntervalSeconds => "watch.batchIntervalSeconds",
            Self::MaxBatchSize => "watch.maxBatchSize",
            Self::FileReadyTimeoutSeconds => "watch.fileReadyTimeoutSeconds",
            Self::MaxAttempts => "retry.maxAttempts",
            Self::BaseDelayMilliseconds => "retry.baseDelayMilliseconds",
        };
        write!(f, "{field} must be greater than zero.")
    }
}

/// Check the five numeric fields after typed configuration loading and defaulting.
/// Every failing field is returned in the shipping validator's diagnostic order.
pub fn validate_watch_and_retry(
    batch_interval_seconds: i32,
    max_batch_size: i32,
    file_ready_timeout_seconds: i32,
    max_attempts: i32,
    base_delay_milliseconds: i32,
) -> impl Iterator<Item = NonPositiveSetting> {
    use NonPositiveSetting::*;
    [
        (BatchIntervalSeconds, batch_interval_seconds),
        (MaxBatchSize, max_batch_size),
        (FileReadyTimeoutSeconds, file_ready_timeout_seconds),
        (MaxAttempts, max_attempts),
        (BaseDelayMilliseconds, base_delay_milliseconds),
    ]
    .into_iter()
    .filter_map(|(field, value)| (value <= 0).then_some(field))
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn accepts_all_positive_scheduling_values_up_to_i32_max() {
        for n in [1, 2, i32::MAX] {
            assert_eq!(validate_watch_and_retry(n, n, n, n, n).count(), 0);
        }
    }

    #[test]
    fn reports_every_nonpositive_watch_and_retry_field_in_shipping_order() {
        use NonPositiveSetting::*;
        let all = [
            BatchIntervalSeconds,
            MaxBatchSize,
            FileReadyTimeoutSeconds,
            MaxAttempts,
            BaseDelayMilliseconds,
        ];
        assert!(validate_watch_and_retry(0, i32::MIN, -1, 0, -7).eq(all));
        for (i, field) in all.into_iter().enumerate() {
            let mut values = [1; 5];
            values[i] = 0;
            let [interval, size, timeout, attempts, delay] = values;
            assert!(validate_watch_and_retry(interval, size, timeout, attempts, delay).eq([field]));
        }
    }
}
