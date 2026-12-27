//! Separate WPF 3.0.4 migration rehearsal. Never ship this database.
//! The caller authenticates the exact 55eead68 x64 MSI and checks every change.
//! The WPF executable is held by the bound client throughout the transaction.
#![forbid(unsafe_code)]

use msi::{Delete, Expr, Insert, Package, Update, Value, Value::Null};
use std::fs::{self, File};
use std::io::{self, Cursor, Write};
use uuid::Uuid;

const SOURCE: &str = "822b32190f066393737042d21202a3510afa72ab3b15262a9cccc8fbbef755c2";
const FAMILY: &str = "{F82E51D6-6D61-4A5D-B8AA-9D84A5D0D57D}";
const NAME: &str = "Immich Folder Watch Rust Successor Trial (x64)";
const DIRECTORY: &str = "IFWSUCC|Immich Folder Watch Rust Successor";
const HOST_ONLY: &str = r#"ComputerName ~= "IFW-DESKTOP-QA""#;
const REQUIRED: &str = r#"Installed OR (IFW_CUTOVER_TEST = "1" AND IFW_SHIPPING_304 = "{50554B02-DB63-4388-A959-8F0B25856F5A}")"#;

type Db = Package<Cursor<Vec<u8>>>;

fn change(
    db: &mut Db,
    table: &str,
    key: &str,
    id: &str,
    field: &str,
    value: &str,
) -> io::Result<()> {
    db.update_rows(
        Update::table(table)
            .set(field, Value::from(value))
            .with(Expr::col(key).eq(Expr::string(id))),
    )
}

fn product(db: &mut Db) -> io::Result<()> {
    db.summary_info_mut()
        .set_uuid(Uuid::from_u128(0x63067d6a6e2f5c22bf2bb297bef8a741));
    db.summary_info_mut().set_subject(NAME);
    for (name, value) in [
        ("ProductCode", "{49CDD0D7-6CB8-57BF-9755-A302B1363355}"),
        ("ProductVersion", "3.0.5"),
        ("UpgradeCode", FAMILY),
        ("ProductName", NAME),
        (
            "SecureCustomProperties",
            "IFW_CUTOVER_TEST;IFW_ROLLBACK;IFW_SHIPPING_304;IFW_NEWER;IFW_OTHER_ARCH;IFW_PROTOTYPE",
        ),
    ] {
        change(db, "Property", "Property", name, "Value", value)?;
    }
    change(
        db,
        "Directory",
        "Directory",
        "INSTALLDIR",
        "DefaultDir",
        DIRECTORY,
    )?;
    change(
        db,
        "Shortcut",
        "Shortcut",
        "PrototypeStartMenu",
        "Name",
        DIRECTORY,
    )?;
    change(
        db,
        "Feature",
        "Feature",
        "Main",
        "Title",
        "Immich Folder Watch Rust Successor",
    )?;
    // The destination changes for the eleven portable files. The shared
    // Event Log resource retains both its existing location and identity.
    for (file, id) in [
        ("License", "{2280E50E-3ECA-5862-B363-FD7C23920FEC}"),
        ("Guide", "{EB265624-AE4F-512C-A357-AEACDA2CBC11}"),
        ("Revision", "{C15B1AAD-3084-5174-9E6A-9E3507467CC5}"),
        ("Checksums", "{82A04644-377A-5D49-98D1-5A9A63A16098}"),
        ("StarterProof", "{A94D9B54-9C75-53E5-AC53-55A3D431C5CF}"),
        ("Starter", "{7D341C93-F6A0-58C4-B03D-58741335AEFC}"),
        ("EditorProof", "{6CECEB53-2CE5-589A-8B59-6623292AD804}"),
        ("WorkerProof", "{8C072033-73D4-521E-A005-6A9E11EA68A1}"),
        ("Worker", "{F052FE0B-7DAC-59E6-994A-150688FA69DE}"),
        ("Editor", "{21E61293-8AD8-543F-9EDC-E05E245BA7AC}"),
        ("Notices", "{EF960B4C-2E49-58F6-8FD5-DF8342885A7F}"),
    ] {
        change(db, "Component", "Component", file, "ComponentId", id)?;
    }
    Ok(())
}

fn conditions(db: &mut Db) -> io::Result<()> {
    // Limit removal to exactly 3.0.4, both endpoints inclusive.
    db.delete_rows(Delete::from("Upgrade"))?;
    db.insert_rows(
        Insert::into("Upgrade")
            .row(vec![
                FAMILY.into(),
                "3.0.4".into(),
                "3.0.4".into(),
                Null,
                768.into(),
                Null,
                "IFW_SHIPPING_304".into(),
            ])
            .row(vec![
                FAMILY.into(),
                "3.0.4".into(),
                Null,
                Null,
                2.into(),
                Null,
                "IFW_NEWER".into(),
            ])
            .row(vec![
                "{5CC2816A-E16B-505C-9063-12526ABF607F}".into(),
                "0.0.0".into(),
                Null,
                Null,
                258.into(),
                Null,
                "IFW_PROTOTYPE".into(),
            ])
            .row(vec![
                "{7C4B8DB7-AB26-5313-90D2-C94E2A96F90D}".into(),
                "0.0.0".into(),
                Null,
                Null,
                258.into(),
                Null,
                "IFW_OTHER_ARCH".into(),
            ]),
    )?;
    db.insert_rows(
        Insert::into("LaunchCondition")
            .row(vec![
                HOST_ONLY.into(),
                "Use the isolated Windows QA desktop.".into(),
            ])
            .row(vec![
                REQUIRED.into(),
                "Use the bound WPF 3.0.4 upgrade client.".into(),
            ])
            .row(vec![
                "Installed OR NOT IFW_PROTOTYPE".into(),
                "Use a fresh QA desktop without the prototype.".into(),
            ]),
    )?;
    for (action, condition) in [
        ("ObservePrototype", "Installed OR IFW_SHIPPING_304"),
        (
            "RefuseActivePrototype",
            "(Installed OR IFW_SHIPPING_304) AND IfwPrototypeOpen",
        ),
        ("RemoveExistingProducts", "IFW_SHIPPING_304"),
    ] {
        change(
            db,
            "InstallExecuteSequence",
            "Action",
            action,
            "Condition",
            condition,
        )?;
    }
    db.insert_rows(Insert::into("CustomAction").row(vec![
        "TrialFailure".into(),
        19.into(),
        Null,
        "Requested private successor rollback after InstallExecute.".into(),
        Null,
    ]))?;
    db.insert_rows(
        Insert::into("InstallExecuteSequence")
            .row(vec!["InstallExecute".into(), Null, 6500.into()])
            .row(vec![
                "TrialFailure".into(),
                r#"NOT Installed AND IFW_ROLLBACK = "1""#.into(),
                6501.into(),
            ]),
    )
}

fn main() -> io::Result<()> {
    let args: Vec<_> = std::env::args_os().skip(1).collect();
    let [input, output] = args.as_slice() else {
        return Err(io::Error::other(
            "Usage: wpf_trial PRIVATE_X64_MSI NEW_QA_MSI",
        ));
    };
    let bytes = fs::read(input)?;
    // A fixed source is mandatory even when invoked without the host driver.
    let mut child = std::process::Command::new("/usr/bin/sha256sum")
        .stdin(std::process::Stdio::piped())
        .stdout(std::process::Stdio::piped())
        .spawn()?;
    child.stdin.take().unwrap().write_all(&bytes)?;
    let result = child.wait_with_output()?;
    if !result.status.success() || result.stdout != format!("{SOURCE}  -\n").as_bytes() {
        return Err(io::Error::other("Expected the pinned 55eead68 x64 MSI"));
    }
    let mut db = Package::open(Cursor::new(bytes))?;
    product(&mut db)?;
    conditions(&mut db)?;
    let mut file = File::create_new(output)?;
    file.write_all(&db.into_inner()?.into_inner())?;
    file.sync_all()
}
