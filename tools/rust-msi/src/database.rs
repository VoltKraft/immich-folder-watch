//! Windows Installer database for the private per-machine Rust channel.
use crate::{CAB, Database, Member, Product};
use msi::{Category, Column, ColumnBuilder, Insert, Value, Value::Null};
use std::io;

pub(super) fn column(name: &str) -> ColumnBuilder {
    Column::build(name)
}
pub(super) fn key(name: &str) -> Column {
    column(name).primary_key().id_string(72)
}
fn reference(name: &str, table: &str) -> Column {
    column(name).foreign_key(table, 1).id_string(72)
}

pub(super) fn insert(db: &mut Database, table: &str, values: Vec<Value>) -> io::Result<()> {
    db.insert_rows(Insert::into(table).row(values))
        .map_err(|e| io::Error::new(e.kind(), format!("{table}: {e}")))
}

macro_rules! row {
    ($db:expr, $table:literal, $($item:expr),+ $(,)?) => {
        insert($db, $table, vec![$(Value::from($item)),+])?
    }
}

pub(super) fn populate(db: &mut Database, product: &Product, files: &[Member]) -> io::Result<()> {
    properties(db, product)?;
    directories(db, product)?;
    components(db, files)?;
    integration(db, product)?;
    guard(db)
}

fn properties(db: &mut Database, product: &Product) -> io::Result<()> {
    db.create_table(
        "Property",
        vec![
            column("Property")
                .primary_key()
                .category(Category::Property)
                .string(72),
            column("Value").localizable().text_string(0),
        ],
    )?;
    for (name, value) in [
        ("ProductCode", product.code),
        ("ProductVersion", product.version),
        ("UpgradeCode", product.family()),
        ("ProductName", product.name()),
        ("ProductLanguage", "1033"),
        ("Manufacturer", "VoltKraft"),
        ("ALLUSERS", "1"),
        ("MSIRESTARTMANAGERCONTROL", "DisableShutdown"),
        (
            "SecureCustomProperties",
            "IFW_OTHER_ARCH;IFW_PREVIOUS;IFW_NEWER",
        ),
    ] {
        row!(db, "Property", name, value);
    }

    db.create_table(
        "Upgrade",
        vec![
            column("UpgradeCode")
                .primary_key()
                .category(Category::Guid)
                .string(38),
            column("VersionMin")
                .primary_key()
                .nullable()
                .category(Category::Version)
                .string(20),
            column("VersionMax")
                .primary_key()
                .nullable()
                .category(Category::Version)
                .string(20),
            column("Language")
                .primary_key()
                .nullable()
                .category(Category::Language)
                .string(255),
            column("Attributes").primary_key().int32(),
            column("Remove").nullable().formatted_string(255),
            column("ActionProperty")
                .category(Category::UpperCase)
                .string(72),
        ],
    )?;
    // Migrate earlier versions, detect newer ones and reject the other architecture.
    // The exclusive bounds leave same-product maintenance available.
    row!(
        db,
        "Upgrade",
        product.family(),
        Null,
        product.version,
        Null,
        1,
        Null,
        "IFW_PREVIOUS"
    );
    row!(
        db,
        "Upgrade",
        product.family(),
        product.version,
        Null,
        Null,
        258, // Detect equal versions with another ProductCode as well as newer builds.
        Null,
        "IFW_NEWER"
    );
    row!(
        db,
        "Upgrade",
        product.other_family(),
        "0.0.0",
        Null,
        Null,
        258,
        Null,
        "IFW_OTHER_ARCH"
    );

    db.create_table(
        "LaunchCondition",
        vec![
            column("Condition")
                .primary_key()
                .category(Category::Condition)
                .string(255),
            column("Description").localizable().formatted_string(255),
        ],
    )?;
    row!(
        db,
        "LaunchCondition",
        "Installed OR NOT IFW_NEWER",
        "The same or a newer Rust prototype is already installed."
    );
    row!(
        db,
        "LaunchCondition",
        "Installed OR NOT IFW_OTHER_ARCH",
        "Remove the other architecture of the Rust prototype before installing this one."
    );
    Ok(())
}

fn directories(db: &mut Database, product: &Product) -> io::Result<()> {
    db.create_table(
        "Directory",
        vec![
            key("Directory"),
            column("Directory_Parent")
                .nullable()
                .foreign_key("Directory", 1)
                .id_string(72),
            column("DefaultDir")
                .localizable()
                .category(Category::DefaultDir)
                .string(255),
        ],
    )?;
    row!(db, "Directory", "TARGETDIR", Null, "SourceDir");
    for folder in [
        "ProgramFiles64Folder",
        "CommonFiles64Folder",
        "ProgramMenuFolder",
    ] {
        row!(db, "Directory", folder, "TARGETDIR", ".");
    }
    row!(
        db,
        "Directory",
        "INSTALLDIR",
        "ProgramFiles64Folder",
        format!("IFWRUST|{}", product.directory())
    );
    row!(
        db,
        "Directory",
        "EventResourceDirectory",
        "CommonFiles64Folder",
        "IFWEVENT|Immich Folder Watch"
    );
    Ok(())
}

fn components(db: &mut Database, files: &[Member]) -> io::Result<()> {
    db.create_table(
        "Feature",
        vec![
            column("Feature").primary_key().id_string(38),
            column("Feature_Parent")
                .nullable()
                .foreign_key("Feature", 1)
                .id_string(38),
            column("Title").nullable().localizable().text_string(64),
            column("Description")
                .nullable()
                .localizable()
                .text_string(255),
            column("Display").nullable().int16(),
            column("Level").int16(),
            column("Directory_")
                .nullable()
                .foreign_key("Directory", 1)
                .id_string(72),
            column("Attributes").int16(),
        ],
    )?;
    row!(
        db,
        "Feature",
        "Main",
        Null,
        "Immich Folder Watch Rust Prototype",
        Null,
        2,
        1,
        Null,
        0
    );

    db.create_table(
        "Component",
        vec![
            key("Component"),
            column("ComponentId")
                .nullable()
                .category(Category::Guid)
                .string(38),
            reference("Directory_", "Directory"),
            column("Attributes").int16(),
            column("Condition")
                .nullable()
                .category(Category::Condition)
                .string(255),
            column("KeyPath").nullable().id_string(72),
        ],
    )?;
    db.create_table(
        "FeatureComponents",
        vec![
            column("Feature_")
                .primary_key()
                .foreign_key("Feature", 1)
                .id_string(38),
            column("Component_")
                .primary_key()
                .foreign_key("Component", 1)
                .id_string(72),
        ],
    )?;
    db.create_table(
        "File",
        vec![
            key("File"),
            reference("Component_", "Component"),
            column("FileName")
                .localizable()
                .category(Category::Filename)
                .string(255),
            column("FileSize").int32(),
            column("Version").nullable().string(72),
            column("Language")
                .nullable()
                .category(Category::Language)
                .string(20),
            column("Attributes").nullable().int16(),
            column("Sequence").int16(),
        ],
    )?;
    db.create_table(
        "MsiFileHash",
        vec![
            column("File_")
                .primary_key()
                .foreign_key("File", 1)
                .id_string(72),
            column("Options").int16(),
            column("HashPart1").int32(),
            column("HashPart2").int32(),
            column("HashPart3").int32(),
            column("HashPart4").int32(),
        ],
    )?;
    for (i, file) in files.iter().enumerate() {
        let directory = if file.component == "NativeEventLog" {
            "EventResourceDirectory"
        } else {
            "INSTALLDIR"
        };
        let id = file.key.as_str();
        row!(
            db,
            "Component",
            file.component,
            file.guid.as_str(),
            directory,
            256,
            Null,
            id
        );
        row!(db, "FeatureComponents", "Main", file.component);
        row!(
            db,
            "File",
            id,
            file.component,
            file.filename.as_str(),
            file.size,
            Null,
            Null,
            512,
            (i + 1) as i32
        );
        let [a, b, c, d] = file.hash;
        row!(db, "MsiFileHash", id, 0, a, b, c, d);
    }
    db.create_table(
        "Media",
        vec![
            column("DiskId").primary_key().int16(),
            column("LastSequence").int16(),
            column("DiskPrompt")
                .nullable()
                .localizable()
                .text_string(64),
            column("Cabinet")
                .nullable()
                .category(Category::Cabinet)
                .string(255),
            column("VolumeLabel").nullable().text_string(32),
            column("Source").nullable().string(72),
        ],
    )?;
    row!(
        db,
        "Media",
        1,
        files.len() as i32,
        Null,
        format!("#{CAB}"),
        Null,
        Null
    );
    Ok(())
}

fn integration(db: &mut Database, product: &Product) -> io::Result<()> {
    db.create_table(
        "Registry",
        vec![
            key("Registry"),
            column("Root").int16(),
            column("Key")
                .localizable()
                .category(Category::RegPath)
                .string(255),
            column("Name")
                .nullable()
                .localizable()
                .formatted_string(255),
            column("Value").nullable().localizable().formatted_string(0),
            reference("Component_", "Component"),
        ],
    )?;
    let log =
        r"SYSTEM\CurrentControlSet\Services\EventLog\Immich Folder Watch\Immich Folder Watch Rust";
    row!(
        db,
        "Registry",
        "EventPath",
        2,
        log,
        "EventMessageFile",
        "[#EventMessages]",
        "NativeEventLog"
    );
    row!(
        db,
        "Registry",
        "EventTypes",
        2,
        log,
        "TypesSupported",
        "#7",
        "NativeEventLog"
    );

    db.create_table(
        "Shortcut",
        vec![
            key("Shortcut"),
            reference("Directory_", "Directory"),
            column("Name")
                .localizable()
                .category(Category::Filename)
                .string(128),
            reference("Component_", "Component"),
            column("Target").category(Category::Shortcut).string(72),
            column("Arguments").nullable().formatted_string(255),
            column("Description")
                .nullable()
                .localizable()
                .text_string(255),
            column("Hotkey").nullable().int16(),
            column("Icon_").nullable().id_string(72),
            column("IconIndex").nullable().int16(),
            column("ShowCmd").nullable().int16(),
            column("WkDir").nullable().id_string(72),
            column("DisplayResourceDLL")
                .nullable()
                .formatted_string(255),
            column("DisplayResourceId").nullable().int16(),
            column("DescriptionResourceDLL")
                .nullable()
                .formatted_string(255),
            column("DescriptionResourceId").nullable().int16(),
        ],
    )?;
    row!(
        db,
        "Shortcut",
        "PrototypeStartMenu",
        "ProgramMenuFolder",
        format!("IFWRUST|{}", product.directory()),
        "Starter",
        "Main",
        Null,
        Null,
        Null,
        Null,
        Null,
        Null,
        "INSTALLDIR",
        Null,
        Null,
        Null,
        Null
    );
    Ok(())
}

fn guard(db: &mut Database) -> io::Result<()> {
    db.create_table(
        "Binary",
        vec![
            key("Name"),
            column("Data").category(Category::Binary).binary(),
        ],
    )?;
    row!(db, "Binary", "IfwProcessGuard", Value::Binary);
    db.create_table(
        "CustomAction",
        vec![
            key("Action"),
            column("Type").int16(),
            column("Source")
                .nullable()
                .category(Category::CustomSource)
                .string(72),
            column("Target").nullable().formatted_string(255),
            column("ExtendedType").nullable().int32(),
        ],
    )?;
    row!(
        db,
        "CustomAction",
        "ObservePrototype",
        1,
        "IfwProcessGuard",
        "IfwObserveProcesses",
        Null
    );
    row!(
        db,
        "CustomAction",
        "RefuseActivePrototype",
        19,
        Null,
        "Quit the Rust prototype in every session before changing this installation.",
        Null
    );
    Ok(())
}
