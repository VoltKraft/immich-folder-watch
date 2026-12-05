use ifw_legacy::casing::ReferenceCaseMap;
use ifw_legacy::timestamp::UtcTicks;
use ifw_legacy::{EntryStatus, TransferDirection};
use ifw_persistence::SyncEntry;
use ifw_persistence::repair_json::{RawEntry, RawRepair, decode_repair};
use ifw_persistence::repair_model::{ModelError, PathMode, ValidatedEntry, ValidatedRepair};
use std::path::Path;

fn cwd() -> &'static Path {
    if cfg!(windows) {
        Path::new(r"C:\ifw-synthetic\Sandbox")
    } else {
        Path::new("/ifw-synthetic/Sandbox")
    }
}

fn time(offset: u64) -> UtcTicks {
    UtcTicks::from_ticks(621_355_968_001_234_567 + offset).unwrap()
}

fn raw_entry() -> RawEntry {
    RawEntry {
        account_scope: Some(" Acct ".to_string()),
        source_path: Some("./unused/../Source/".to_string()),
        relative_path: Some("A/../b\0ß.jpg".to_string()),
        asset_id: None,
        album_name: Some(String::new()),
        file_size: i64::MAX,
        last_write_time_utc: time(0),
        direction: 1,
        status: 0,
        last_synchronized_at_utc: time(1),
        tombstone_expires_at_utc: None,
    }
}

fn raw_repair() -> RawRepair {
    RawRepair {
        original_entry: Some(raw_entry()),
        creation_time_utc: time(2),
        last_write_time_utc: time(3),
        content_sha256: Some("ab".repeat(32)),
    }
}

#[test]
fn encoding_round_trips_odd_spelling_nullable_values_and_last_tick() {
    let repair = ValidatedRepair::from_raw(raw_repair(), cwd()).unwrap();
    let entry = repair.original_entry();
    assert_eq!(entry.source_path(), cwd().join("Source").to_str().unwrap());
    assert_eq!(
        entry.relative_path(),
        if cfg!(windows) {
            "A\\..\\b\0ß.jpg"
        } else {
            "A/../b\0ß.jpg"
        }
    );
    assert_eq!(entry.account_scope(), " Acct ");
    assert_eq!(entry.file_size(), i64::MAX);
    assert_eq!(entry.direction(), TransferDirection::Download);
    assert_eq!(entry.status(), EntryStatus::Synchronized);
    assert_eq!(repair.content_sha256(), "AB".repeat(32));
    let text = repair.encode_json();
    let json: serde_json::Value = serde_json::from_str(&text).unwrap();
    assert_eq!(json.as_object().unwrap().len(), 4);
    let mapping = &json["OriginalEntry"];
    assert_eq!(mapping.as_object().unwrap().len(), 11);
    assert_eq!(mapping.get("AssetId"), Some(&serde_json::Value::Null));
    assert_eq!(
        mapping.get("TombstoneExpiresAtUtc"),
        Some(&serde_json::Value::Null)
    );
    assert_eq!(mapping["FileSize"].as_i64(), Some(i64::MAX));
    assert_eq!(mapping["Status"].as_i64(), Some(0));
    assert_eq!(mapping["Direction"].as_i64(), Some(1));
    assert_eq!(
        mapping["LastWriteTimeUtc"],
        "1970-01-01T00:00:00.1234567+00:00"
    );
    assert_eq!(
        mapping["LastSynchronizedAtUtc"],
        "1970-01-01T00:00:00.1234568+00:00"
    );
    assert_eq!(json["CreationTimeUtc"], "1970-01-01T00:00:00.1234569+00:00");
    assert_eq!(json["LastWriteTimeUtc"], "1970-01-01T00:00:00.123457+00:00");
    let decoded = decode_repair(&text, |_| {
        panic!("encoded UTC timestamp required a local offset")
    })
    .unwrap();
    let same = ValidatedRepair::from_raw(decoded, cwd()).unwrap();
    assert!(repair.equivalent(&same, PathMode::Sensitive));
}

#[test]
fn dotnet_field_validation_distinguishes_blanks_from_null_or_literal_text() {
    for blank in [
        "",
        "\t\u{0085}\u{00a0}\u{1680}\u{2007}\u{2028}\u{2029}\u{202f}\u{205f}\u{3000}",
    ] {
        let raw = RawEntry {
            account_scope: Some(blank.to_owned()),
            ..raw_entry()
        };
        assert_eq!(
            ValidatedEntry::from_raw(raw, cwd()).err(),
            Some(ModelError::InvalidField("AccountScope"))
        );
    }
    for text in ["\u{001c}", "\u{200b}", "\u{feff}", " 🦀 "] {
        let raw = RawEntry {
            account_scope: Some(text.to_owned()),
            ..raw_entry()
        };
        assert_eq!(
            ValidatedEntry::from_raw(raw, cwd())
                .unwrap()
                .account_scope(),
            text
        );
    }
    for (field, raw) in [
        (
            "AccountScope",
            RawEntry {
                account_scope: None,
                ..raw_entry()
            },
        ),
        (
            "SourcePath",
            RawEntry {
                source_path: Some("  ".into()),
                ..raw_entry()
            },
        ),
        (
            "SourcePath",
            RawEntry {
                source_path: Some("a\0b".into()),
                ..raw_entry()
            },
        ),
        (
            "RelativePath",
            RawEntry {
                relative_path: None,
                ..raw_entry()
            },
        ),
        (
            "RelativePath",
            RawEntry {
                relative_path: Some("/rooted".into()),
                ..raw_entry()
            },
        ),
        (
            "AlbumName",
            RawEntry {
                album_name: None,
                ..raw_entry()
            },
        ),
        (
            "FileSize",
            RawEntry {
                file_size: -1,
                ..raw_entry()
            },
        ),
        (
            "Direction",
            RawEntry {
                direction: 2,
                ..raw_entry()
            },
        ),
        (
            "Status",
            RawEntry {
                status: -1,
                ..raw_entry()
            },
        ),
        (
            "TombstoneExpiresAtUtc",
            RawEntry {
                status: 1,
                ..raw_entry()
            },
        ),
        (
            "TombstoneExpiresAtUtc",
            RawEntry {
                tombstone_expires_at_utc: Some(time(3)),
                ..raw_entry()
            },
        ),
    ] {
        assert_eq!(
            ValidatedEntry::from_raw(raw, cwd()).err(),
            Some(ModelError::InvalidField(field))
        );
    }
    let tombstone = RawEntry {
        status: 1,
        asset_id: Some(String::new()),
        tombstone_expires_at_utc: Some(time(9)),
        ..raw_entry()
    };
    let validated = ValidatedEntry::from_raw(tombstone, cwd()).unwrap();
    assert_eq!(validated.asset_id(), Some(""));
    assert_eq!(validated.tombstone_expires_at_utc(), Some(time(9)));
    assert_eq!(
        ValidatedEntry::from_raw(raw_entry(), Path::new("relative")).err(),
        Some(ModelError::InvalidWorkingDirectory)
    );
    for digest in [
        None,
        Some("f".repeat(63)),
        Some("a".repeat(65)),
        Some("g".repeat(64)),
        Some("Ａ".repeat(64)),
    ] {
        let bad = RawRepair {
            content_sha256: digest,
            ..raw_repair()
        };
        assert_eq!(
            ValidatedRepair::from_raw(bad, cwd()).err(),
            Some(ModelError::InvalidField("ContentSha256"))
        );
    }
    let no_original = RawRepair {
        original_entry: None,
        ..raw_repair()
    };
    assert_eq!(
        ValidatedRepair::from_raw(no_original, cwd()).err(),
        Some(ModelError::InvalidField("OriginalEntry"))
    );
}

#[test]
fn scope_and_both_path_keys_use_one_explicit_casing_profile() {
    let map = ReferenceCaseMap::from_reference_pairs(
        ('a'..='z').map(|c| (c, c.to_ascii_uppercase())).collect(),
    )
    .unwrap();
    let folded = PathMode::Insensitive(&map);
    let original = ValidatedEntry::from_raw(raw_entry(), cwd()).unwrap();
    let other = ValidatedEntry::from_raw(
        RawEntry {
            source_path: Some("soURce".into()),
            relative_path: Some("a/../B\0ß.JPG".into()),
            ..raw_entry()
        },
        cwd(),
    )
    .unwrap();
    assert!(original.same_identity(&other, folded));
    assert!(original.equivalent(&other, folded));
    assert!(!original.same_identity(&other, PathMode::Sensitive));
    let (source, relative) = original.path_keys(folded);
    assert!(relative.contains('ß'));
    assert!(other.matches_stored_key(" Acct ", &source, &relative, folded));
    assert!(!other.matches_stored_key(" ACCT ", &source, &relative, folded));
    assert!(!other.matches_stored_key(" Acct ", &source.to_ascii_lowercase(), &relative, folded));
    assert!(!other.matches_stored_key(" Acct ", &source, &relative.replace('ß', "SS"), folded));
}

#[test]
fn typed_comparison_checks_every_record_field() {
    let repair = ValidatedRepair::from_raw(raw_repair(), cwd()).unwrap();
    for candidate in [
        RawEntry {
            account_scope: Some("acct".into()),
            ..raw_entry()
        },
        RawEntry {
            source_path: Some("elsewhere".into()),
            ..raw_entry()
        },
        RawEntry {
            relative_path: Some("other".into()),
            ..raw_entry()
        },
        RawEntry {
            asset_id: Some(String::new()),
            ..raw_entry()
        },
        RawEntry {
            album_name: Some("null".into()),
            ..raw_entry()
        },
        RawEntry {
            file_size: i64::MAX - 1,
            ..raw_entry()
        },
        RawEntry {
            last_write_time_utc: time(42),
            ..raw_entry()
        },
        RawEntry {
            direction: 0,
            ..raw_entry()
        },
        RawEntry {
            last_synchronized_at_utc: time(42),
            ..raw_entry()
        },
        RawEntry {
            status: 1,
            tombstone_expires_at_utc: Some(time(42)),
            ..raw_entry()
        },
    ] {
        let other = ValidatedRepair::from_raw(
            RawRepair {
                original_entry: Some(candidate),
                ..raw_repair()
            },
            cwd(),
        )
        .unwrap();
        assert!(!other.equivalent(&repair, PathMode::Sensitive));
    }
    for candidate in [
        RawRepair {
            creation_time_utc: time(7),
            ..raw_repair()
        },
        RawRepair {
            last_write_time_utc: time(7),
            ..raw_repair()
        },
        RawRepair {
            content_sha256: Some("F".repeat(64)),
            ..raw_repair()
        },
    ] {
        let other = ValidatedRepair::from_raw(candidate, cwd()).unwrap();
        assert!(!other.equivalent(&repair, PathMode::Sensitive));
    }
    let first = RawEntry {
        status: 1,
        tombstone_expires_at_utc: Some(time(1)),
        ..raw_entry()
    };
    let second = RawEntry {
        tombstone_expires_at_utc: Some(time(2)),
        ..first.clone()
    };
    assert!(!ValidatedEntry::from_raw(first, cwd()).unwrap().equivalent(
        &ValidatedEntry::from_raw(second, cwd()).unwrap(),
        PathMode::Sensitive
    ));
    let original = repair.original_entry();
    let updated = original.with_last_write_time_utc(time(7));
    assert!(original.same_identity(&updated, PathMode::Sensitive));
    assert!(!original.equivalent(&updated, PathMode::Sensitive));
    assert_eq!(
        updated.last_synchronized_at_utc(),
        original.last_synchronized_at_utc()
    );
    assert_eq!(original.last_write_time_utc(), time(0));
}

#[test]
fn stored_entry_projection_does_not_trust_its_physical_keys_or_oversized_size() {
    let mut row = SyncEntry {
        rowid: -7,
        account_scope: "scope".into(),
        source_path: cwd().to_str().unwrap().into(),
        source_key: "Wrong".into(),
        relative_path: "Photo.jpg".into(),
        relative_path_key: "Wrong".into(),
        asset_id: None,
        album_name: "".into(),
        file_size: u64::MAX,
        last_write_time_utc: time(0),
        direction: TransferDirection::Upload,
        status: EntryStatus::Synchronized,
        last_synchronized_at_utc: time(1),
        tombstone_expires_at_utc: None,
    };
    assert_eq!(
        ValidatedEntry::from_stored(&row, cwd()).err(),
        Some(ModelError::InvalidField("FileSize"))
    );
    row.file_size = 10;
    let entry = ValidatedEntry::from_stored(&row, cwd()).unwrap();
    assert!(!entry.matches_stored_key(
        &row.account_scope,
        &row.source_key,
        &row.relative_path_key,
        PathMode::Sensitive
    ));
    assert!(entry.matches_stored_key(
        &row.account_scope,
        &row.source_path,
        &row.relative_path,
        PathMode::Sensitive
    ));
}

#[cfg(windows)]
#[test]
fn windows_resolves_only_drive_contexts_supplied_by_the_caller() {
    let base = Path::new(r"C:\ifw-synthetic\base");
    for (path, expected) in [
        (r"C:folder", r"C:\ifw-synthetic\base\folder"),
        (r"\folder", r"C:\folder"),
        ("C:/folder/../next", r"C:\next"),
    ] {
        let raw = RawEntry {
            source_path: Some(path.into()),
            ..raw_entry()
        };
        assert_eq!(
            ValidatedEntry::from_raw(raw, base).unwrap().source_path(),
            expected
        );
    }
    for path in [
        r"D:folder",
        r"\\?\C:\folder",
        r"\\.\C:\folder",
        r"\??\C:\folder",
        r"\\server",
        "//server",
        r"\/server",
        r"C:\SYNTH~1\file",
        r"relative~name",
    ] {
        let raw = RawEntry {
            source_path: Some(path.into()),
            ..raw_entry()
        };
        assert_eq!(
            ValidatedEntry::from_raw(raw, base).err(),
            Some(ModelError::UnsupportedSourcePath)
        );
    }
    let raw = RawEntry {
        relative_path: Some(r"SYNTH~1\file".into()),
        ..raw_entry()
    };
    assert_eq!(
        ValidatedEntry::from_raw(raw, base).unwrap().relative_path(),
        r"SYNTH~1\file"
    );
    for relative in [r"Z:abc", r"\abc", "/abc"] {
        let raw = RawEntry {
            relative_path: Some(relative.into()),
            ..raw_entry()
        };
        assert_eq!(
            ValidatedEntry::from_raw(raw, base).err(),
            Some(ModelError::InvalidField("RelativePath"))
        );
    }
}
