// The installed service entry point is Windows-only. Its durable receipt
// decisions also run in the ordinary Linux test suite.
#![cfg(not(all(windows, target_arch = "x86_64")))]
#[path = "../src/worker/legacy_import/service/completion.rs"]
mod completion;
