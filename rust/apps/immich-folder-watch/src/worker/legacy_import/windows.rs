//! Require retirement before copying the shipping per-user profile.
#[path = "../../windows_inventory.rs"]
mod inventory;

pub(super) fn require_retired() -> std::io::Result<()> {
    if inventory::related_product(0)?.is_some() {
        return Err(std::io::Error::other(
            "Quit the .NET application in all sessions and uninstall its MSI while keeping the profile.",
        ));
    }
    inventory::require_no_wpf()
}
