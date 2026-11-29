//! Pass numeric values from the assessed typed configuration to the actual product validator.
#![forbid(unsafe_code)]

#[path = "../../../../rust/crates/ifw-persistence/src/config_validation.rs"]
mod config_validation;

use ifw_yaml_assessment::{
    codec, encoding,
    model::{Config, TextRules},
};
use serde_json::{Value, json};
use std::{env, error::Error, fs::File, io, path::Path};

fn messages(config: &Config) -> Result<Vec<String>, Box<dyn Error>> {
    // These sections expose their wire fields through Serialize in the assessed model.
    // Only synthetic profiles are used by this independent reader comparison.
    let watch = serde_json::to_value(&config.watch)?;
    let retry = serde_json::to_value(&config.retry)?;
    let integer = |section: &Value, key: &str| -> Result<i32, &'static str> {
        section
            .get(key)
            .and_then(Value::as_i64)
            .and_then(|n| i32::try_from(n).ok())
            .ok_or("missing typed scheduling field")
    };
    Ok(config_validation::validate_watch_and_retry(
        integer(&watch, "batchIntervalSeconds")?,
        integer(&watch, "maxBatchSize")?,
        integer(&watch, "fileReadyTimeoutSeconds")?,
        integer(&retry, "maxAttempts")?,
        integer(&retry, "baseDelayMilliseconds")?,
    )
    .map(|error| error.to_string())
    .collect())
}

fn main() -> Result<(), Box<dyn Error>> {
    let args: Vec<_> = env::args_os().skip(1).collect();
    let [casing] = args.as_slice() else {
        return Err("expected the native YAML casing.json".into());
    };
    let rules =
        TextRules::from_reference(serde_json::from_reader(File::open(Path::new(casing))?)?)?;
    let input = encoding::read(
        io::stdin().lock(),
        codec::MAX_FILE_BYTES,
        codec::MAX_TEXT_BYTES,
    )?;
    let report = match codec::parse(&input.text, codec::options(), codec::MAX_TEXT_BYTES) {
        Ok(raw) => {
            let editing = raw.normalize(&rules);
            let runtime = editing.runtime(&env::current_dir()?)?;
            json!({"parsed":true, "messages":messages(&runtime)?})
        }
        Err(_) => json!({"parsed":false}),
    };
    println!("{report}");
    Ok(())
}
