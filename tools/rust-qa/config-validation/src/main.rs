//! Pass numeric values from the assessed typed configuration to the actual product validator.
#![forbid(unsafe_code)]

#[path = "../../../../rust/crates/ifw-persistence/src/config_validation.rs"]
mod config_validation;

use ifw_yaml_assessment::{
    codec, encoding,
    model::{Config, TextRules},
};
use serde_json::json;
use std::{env, error::Error, fs::File, io, path::Path};

fn messages(config: &Config) -> Vec<String> {
    config_validation::validate_watch_and_retry(
        config.watch.batch_interval_seconds,
        config.watch.max_batch_size,
        config.watch.file_ready_timeout_seconds,
        config.retry.max_attempts,
        config.retry.base_delay_milliseconds,
    )
    .map(|error| error.to_string())
    .collect()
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
            json!({"parsed":true, "messages":messages(&runtime)})
        }
        Err(_) => json!({"parsed":false}),
    };
    println!("{report}");
    Ok(())
}
