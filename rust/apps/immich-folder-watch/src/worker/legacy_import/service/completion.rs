use serde_json::{Value, json};
use std::path::Path;

pub(super) const DONE: &str = "login-complete.json";
pub(super) const AFTER_DEFAULT: &str = "import-login-complete.json";

pub(super) struct Completion {
    pub(super) slot: &'static str,
    pub(super) record: Option<Value>,
}

impl Completion {
    pub(super) fn from_receipts(
        first: Option<Value>,
        later: Option<Value>,
        default: &Path,
    ) -> Result<Self, &'static str> {
        // Older versions also completed an explicit call when no donor existed.
        // Never overwrite that receipt when a real service profile becomes available.
        if first.as_ref() == Some(&json!({"path":default,"selection":"default"})) {
            return Ok(Self {
                slot: AFTER_DEFAULT,
                record: later,
            });
        }
        if later.is_some() {
            return Err("The previous default login selection is missing or changed.");
        }
        Ok(Self {
            slot: DONE,
            record: first,
        })
    }

    pub(super) fn check_choice(&self, selected: &Value) -> Result<(), &'static str> {
        if self
            .record
            .as_ref()
            .is_some_and(|record| record != selected)
        {
            return Err("The completed service migration belongs to a different profile.");
        }
        Ok(())
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn repeat_requires_the_same_registered_generation_and_path() {
        let path = Path::new("ordinary");
        let active = json!({"path":"imported","selection":"first"});
        let receipt = Completion::from_receipts(Some(active.clone()), None, path).unwrap();
        assert_eq!(receipt.slot, DONE);
        receipt.check_choice(&active).unwrap();
        assert!(
            receipt
                .check_choice(&json!({"path":"other","selection":"first"}))
                .is_err()
        );
        assert!(
            receipt
                .check_choice(&json!({"path":"imported","selection":"second"}))
                .is_err()
        );
    }

    #[test]
    fn later_import_preserves_the_original_default_receipt() {
        let path = Path::new("ordinary");
        let default = json!({"path":path,"selection":"default"});
        let imported = json!({"path":"imported","selection":"first"});
        assert_eq!(
            Completion::from_receipts(None, None, path).unwrap().slot,
            DONE
        );
        let pending = Completion::from_receipts(Some(default.clone()), None, path).unwrap();
        assert_eq!(pending.slot, AFTER_DEFAULT);
        assert!(pending.record.is_none());
        pending.check_choice(&imported).unwrap();
        let done = Completion::from_receipts(Some(default), Some(imported.clone()), path).unwrap();
        assert_eq!(done.slot, AFTER_DEFAULT);
        done.check_choice(&imported).unwrap();
        assert!(
            done.check_choice(&json!({"path":"imported","selection":"second"}))
                .is_err()
        );
        assert!(Completion::from_receipts(None, Some(imported.clone()), path).is_err());
        assert!(Completion::from_receipts(Some(imported.clone()), Some(imported), path).is_err());
    }
}
