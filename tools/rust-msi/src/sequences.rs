//! Windows Installer action ordering. The guard must run before validation,
//! and removal of the prior version must participate in the new transaction.
use crate::Database;
use crate::database::{column, insert, key};
use msi::{Category, Value};
use std::io;

type Step = (&'static str, i32, Option<&'static str>);
const fn action(name: &'static str, sequence: i32) -> Step {
    (name, sequence, None)
}

const COST: &[Step] = &[
    action("CostInitialize", 800),
    action("FileCost", 900),
    action("CostFinalize", 1000),
];
const SEARCH: &[Step] = &[
    action("FindRelatedProducts", 25),
    action("LaunchConditions", 100),
    action("ValidateProductID", 700),
    action("MigrateFeatureStates", 1200),
];
const BEGIN: &[Step] = &[
    action("InstallValidate", 1400),
    action("InstallInitialize", 1500),
];
const END: &[Step] = &[action("InstallFinalize", 6600)];
const SHORTCUT: &[Step] = &[action("CreateShortcuts", 4500)];
// AdvtExecuteSequence shares the shortcut and publication steps but excludes RegisterProduct.
const REGISTER: &[Step] = &[action("RegisterProduct", 6100)];
const PUBLISH: &[Step] = &[
    action("PublishFeatures", 6300),
    action("PublishProduct", 6400),
];
const UI: &[Step] = &[action("ExecuteAction", 1300)];
const INSTALL: &[Step] = &[
    ("ObservePrototype", 1390, Some("Installed OR IFW_PREVIOUS")),
    (
        "RefuseActivePrototype",
        1395,
        Some("(Installed OR IFW_PREVIOUS) AND IfwPrototypeOpen"),
    ),
    ("RemoveExistingProducts", 1501, Some("IFW_PREVIOUS")),
    action("ProcessComponents", 1600),
    action("UnpublishFeatures", 1800),
    action("RemoveRegistryValues", 2600),
    action("RemoveShortcuts", 3200),
    action("RemoveFiles", 3500),
    action("RemoveFolders", 3600),
    action("CreateFolders", 3700),
    action("InstallFiles", 4000),
    action("WriteRegistryValues", 5000),
    action("RegisterUser", 6000),
];

fn sequence(db: &mut Database, name: &str, groups: &[&[Step]]) -> io::Result<()> {
    db.create_table(
        name,
        vec![
            key("Action"),
            column("Condition")
                .nullable()
                .category(Category::Condition)
                .string(255),
            column("Sequence").nullable().int16(),
        ],
    )?;
    for &(action, position, condition) in groups.iter().copied().flatten() {
        insert(
            db,
            name,
            vec![
                action.into(),
                condition.map_or(Value::Null, Value::from),
                position.into(),
            ],
        )?;
    }
    Ok(())
}

pub(super) fn populate(db: &mut Database) -> io::Result<()> {
    sequence(
        db,
        "InstallExecuteSequence",
        &[
            SEARCH, COST, BEGIN, INSTALL, SHORTCUT, REGISTER, PUBLISH, END,
        ],
    )?;
    sequence(db, "InstallUISequence", &[SEARCH, COST, UI])?;
    sequence(db, "AdminUISequence", &[COST, UI])?;
    sequence(
        db,
        "AdminExecuteSequence",
        &[
            COST,
            BEGIN,
            &[
                action("InstallAdminPackage", 3900),
                action("InstallFiles", 4000),
            ],
            END,
        ],
    )?;
    sequence(
        db,
        "AdvtExecuteSequence",
        &[
            &[action("CostInitialize", 800), action("CostFinalize", 1000)],
            BEGIN,
            SHORTCUT,
            PUBLISH,
            END,
        ],
    )
}
