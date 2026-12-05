use ifw_legacy::timestamp::{RepairTimestamp, UtcTicks};
use ifw_persistence::repair_json::{DecodeError, RawEntry, RawRepair, decode_repair};

fn decode(input: &str) -> Result<RawRepair, DecodeError> {
    decode_repair(input, |_| panic!("unexpected local value"))
}

fn utc(s: &str) -> UtcTicks {
    let RepairTimestamp::Utc(value) = RepairTimestamp::parse(s).unwrap() else {
        panic!("UTC expected")
    };
    value
}

#[test]
fn all_wire_fields_and_clr_constructor_defaults() {
    let known = r#"{
      "OriginalEntry":{"AccountScope":"a","SourcePath":"s","RelativePath":"r","AssetId":"id","AlbumName":"album","FileSize":-5,
       "LastWriteTimeUtc":"2024-02-29T23:00:00.0000001Z","Direction":2,"Status":-99,
       "LastSynchronizedAtUtc":"2024-03-01T01:30:00+02:00","TombstoneExpiresAtUtc":"2025-01-01T00:00:00Z"},
      "CreationTimeUtc":"2024-02-29T22:00:00Z","LastWriteTimeUtc":"2024-02-29T23:00:00Z","ContentSha256":"unvalidated"}"#;
    assert_eq!(
        decode(known).unwrap(),
        RawRepair {
            original_entry: Some(RawEntry {
                account_scope: Some("a".into()),
                source_path: Some("s".into()),
                relative_path: Some("r".into()),
                asset_id: Some("id".into()),
                album_name: Some("album".into()),
                file_size: -5,
                last_write_time_utc: utc("2024-02-29T23:00:00.0000001Z"),
                direction: 2,
                status: -99,
                last_synchronized_at_utc: utc("2024-02-29T23:30:00Z"),
                tombstone_expires_at_utc: Some(utc("2025-01-01T00:00:00Z"))
            }),
            creation_time_utc: utc("2024-02-29T22:00:00Z"),
            last_write_time_utc: utc("2024-02-29T23:00:00Z"),
            content_sha256: Some("unvalidated".into())
        }
    );
    assert_eq!(decode("{}").unwrap(), RawRepair::default());
    let defaults = decode(r#"{"OriginalEntry":{},"contentSha256":"ignored"}"#).unwrap();
    assert_eq!(defaults.original_entry, Some(RawEntry::default()));
    assert_eq!(defaults.creation_time_utc.ticks(), 0);
    assert_eq!(defaults.content_sha256, None);
    assert!(decode("null").is_err());
    assert!(decode("[]").is_err());
}

#[test]
fn checks_each_recognized_type_before_later_replacement() {
    for key in [
        "AccountScope",
        "SourcePath",
        "RelativePath",
        "AssetId",
        "AlbumName",
    ] {
        let raw = format!(r#"{{"OriginalEntry":{{"{key}":false,"{key}":"ok"}}}}"#);
        assert_eq!(decode(&raw), Err(DecodeError::InvalidRecord), "{key}");
        let raw = format!(r#"{{"OriginalEntry":{{"{key}":null,"{key}":"ok"}}}}"#);
        assert!(decode(&raw).is_ok(), "{key}");
    }
    for key in [
        "LastWriteTimeUtc",
        "LastSynchronizedAtUtc",
        "TombstoneExpiresAtUtc",
    ] {
        let bad = format!(r#"{{"OriginalEntry":{{"{key}":"bad"}},"OriginalEntry":null}}"#);
        assert_eq!(decode(&bad), Err(DecodeError::InvalidTimestamp));
    }
    assert_eq!(
        decode(r#"{"OriginalEntry":false,"OriginalEntry":{}}"#),
        Err(DecodeError::InvalidRecord)
    );
    assert_eq!(
        decode(r#"{"ContentSha256":{},"ContentSha256":"ok"}"#),
        Err(DecodeError::InvalidRecord)
    );
    assert_eq!(
        decode(r#"{"LastWriteTimeUtc":null,"LastWriteTimeUtc":"2024-01-01T00:00Z"}"#),
        Err(DecodeError::InvalidRecord)
    );
    assert_eq!(
        decode(r#"{"CreationTimeUtc":"bad","CreationTimeUtc":"2024-01-01T00:00Z"}"#),
        Err(DecodeError::InvalidTimestamp)
    );
    let got = decode(
        r#"{"OriginalEntry":null,"OriginalEntry":{"Status":50,"\u0053tatus":1,"status":"ignored","TombstoneExpiresAtUtc":null},"ContentSha256":"first","ContentSha256":null}"#,
    ).unwrap();
    assert_eq!(got.original_entry.unwrap().status, 1);
    assert_eq!(got.content_sha256, None);
    let got = decode(r#"{"OriginalEntry":{"FileSize":-10},"OriginalEntry":null}"#).unwrap();
    assert_eq!(got.original_entry, None);
}

#[test]
fn clr_integer_lexemes_and_signed_ranges() {
    for key in ["Direction", "Status", "FileSize"] {
        for bad in [
            "1.0", "-0.0", "0e0", "1e-3", "1e99999", "01", r#""1""#, "true", "null", "{}", "[]",
        ] {
            let raw = format!(r#"{{"OriginalEntry":{{"{key}":{bad},"{key}":0}}}}"#);
            assert_eq!(decode(&raw), Err(DecodeError::InvalidRecord), "{key}:{bad}");
        }
        let raw = format!(r#"{{"OriginalEntry":{{"{key}":-0}}}}"#);
        assert_eq!(
            decode(&raw).unwrap().original_entry.unwrap(),
            RawEntry::default()
        );
    }
    for (field, min, max, too_low, too_high) in [
        (
            "FileSize",
            i64::MIN as i128,
            i64::MAX as i128,
            "-9223372036854775809",
            "9223372036854775808",
        ),
        (
            "Status",
            i32::MIN as i128,
            i32::MAX as i128,
            "-2147483649",
            "2147483648",
        ),
        (
            "Direction",
            i32::MIN as i128,
            i32::MAX as i128,
            "-2147483649",
            "2147483648",
        ),
    ] {
        for val in [min, max] {
            let raw = format!(r#"{{"OriginalEntry":{{"{field}":{val}}}}}"#);
            let entry = decode(&raw).unwrap().original_entry.unwrap();
            let parsed = match field {
                "FileSize" => i128::from(entry.file_size),
                "Status" => i128::from(entry.status),
                _ => i128::from(entry.direction),
            };
            assert_eq!(parsed, val);
        }
        for val in [too_low, too_high] {
            let raw = format!(r#"{{"OriginalEntry":{{"{field}":{val},"{field}":0}}}}"#);
            assert!(decode(&raw).is_err(), "{raw}");
        }
    }
}

#[test]
fn unknown_values_skip_without_numeric_or_date_conversion_but_require_json_grammar() {
    let brackets = "{[[".repeat(120);
    let valid = format!(
        r#"{{"extra":{{"FileSize":1e99999,"dates":["not-a-date",true,null],"strings":"\"{brackets}\\","unused":"\ud800"}},"OriginalEntry":{{"extension":3.0}}}}"#
    );
    assert!(decode(&valid).is_ok());
    for raw in [
        r#"{"extra":NaN}"#,
        r#"{"extra":1e+}"#,
        r#"{"extra":[1,]}"#,
        r#"{"extra":{"a":true,}}"#,
        r#"{"extra":"\u00W0"}"#,
        r#"{"extra":01}"#,
        r#"{"extra":false}{}"#,
        r#"{"extra":true} garbage"#,
    ] {
        assert!(decode(raw).is_err(), "{raw}");
    }
    assert!(decode(r#"{"extra":"\uFFFF","Extra":[1e-999999999999]}"#).is_ok());
    assert!(decode(r#"{"ContentSha256":"\uD800"}"#).is_err());
}

#[test]
fn exercise_the_28_native_shipping_db_depth_results() {
    let cases = include_str!("repair_clr_depth.tsv");
    assert_eq!(cases.lines().count(), 28);
    for row in cases.lines() {
        let mut fields = row.split('\t');
        let location = fields.next().unwrap();
        let shape = fields.next().unwrap();
        let depth = fields.next().unwrap().parse::<usize>().unwrap();
        let reference = fields.next().unwrap();
        assert!(fields.next().is_none());
        let (begin, end) = match shape {
            "array" => ("[", "]"),
            "object" => ("{\"x\":", "}"),
            _ => panic!("unknown reference shape {shape}"),
        };
        let nested = format!("{}false{}", begin.repeat(depth), end.repeat(depth));
        let inner = format!("{{\"ignored\":{nested}}}");
        let json = match location {
            "root" => inner,
            "entry" => format!("{{\"OriginalEntry\":{inner}}}"),
            _ => panic!("unknown reference location {location}"),
        };
        match reference {
            "parsed" => assert!(decode(&json).is_ok(), "{row}"),
            "JsonException" => assert_eq!(decode(&json), Err(DecodeError::TooDeep), "{row}"),
            _ => panic!("unknown reference outcome {reference}"),
        }
    }
}

#[test]
fn resolves_local_clock_at_each_occurrence_even_when_later_replaced() {
    let mut wall = Vec::new();
    let raw = r#"{"CreationTimeUtc":"2024-01-01","OriginalEntry":{"LastWriteTimeUtc":"2024-03-10T01:30","TombstoneExpiresAtUtc":"2024-07-10"},"OriginalEntry":{"LastSynchronizedAtUtc":"2024-01-02T00:05Z"},"CreationTimeUtc":"2025-04-10T12:30:00+01:00"}"#;
    let d = decode_repair(raw, |clock| {
        wall.push(clock.ticks());
        Some(-300)
    })
    .unwrap();
    assert_eq!(wall.len(), 3);
    assert!(wall.windows(2).all(|pair| pair[0] < pair[1]));
    assert_eq!(d.creation_time_utc, utc("2025-04-10T11:30:00Z"));
    assert_eq!(
        d.original_entry.unwrap().last_synchronized_at_utc,
        utc("2024-01-02T00:05Z")
    );
    let local = decode_repair(r#"{"CreationTimeUtc":"2024-01-01T00:00"}"#, |_| Some(90)).unwrap();
    assert_eq!(local.creation_time_utc, utc("2023-12-31T22:30:00Z"));
    let early = r#"{"CreationTimeUtc":"0001-01-01","CreationTimeUtc":"2024-01-01T00:00Z"}"#;
    assert_eq!(
        decode_repair(early, |_| Some(60)),
        Err(DecodeError::InvalidTimestamp)
    );
    let future = r#"{"OriginalEntry":{"LastWriteTimeUtc":"9999-12-31T23:59:59.9999999"},"OriginalEntry":null}"#;
    assert_eq!(
        decode_repair(future, |_| Some(-1)),
        Err(DecodeError::InvalidTimestamp)
    );
    assert!(
        matches!(decode_repair(early,|_|None), Err(DecodeError::LocalOffsetRequired(t)) if t.ticks()==0)
    );
    let late_depth = format!(
        r#"{{"CreationTimeUtc":"0001-01-01","extra":{}0{}}}"#,
        "[".repeat(65),
        "]".repeat(65)
    );
    assert!(matches!(
        decode_repair(&late_depth, |_| None),
        Err(DecodeError::LocalOffsetRequired(_))
    ));
    assert_eq!(
        decode_repair(&late_depth, |_| Some(0)),
        Err(DecodeError::TooDeep)
    );
}

#[test]
fn oversized_number_tokens_keep_json_grammar_and_typed_occurrence_order() {
    let digits = "9".repeat(131_072);
    for token in [
        digits.clone(),
        format!("-{digits}"),
        format!("1.{digits}"),
        format!("1e-{digits}"),
    ] {
        let unknown =
            format!(r#"{{"extension":[{{"v":{token}}}],"OriginalEntry":{{"FileSize":-0}}}}"#);
        assert_eq!(
            decode(&unknown).unwrap().original_entry.unwrap().file_size,
            0
        );
        for field in ["FileSize", "Direction", "Status"] {
            let bad = format!(r#"{{"OriginalEntry":{{"{field}":{token},"{field}":0}}}}"#);
            assert_eq!(decode(&bad), Err(DecodeError::InvalidRecord));
        }
    }
    for broken in [
        format!("0{digits}"),
        format!("{digits}e+"),
        format!("{digits}X"),
    ] {
        let input = format!(r#"{{"extension":{broken}}}"#);
        assert_eq!(decode(&input), Err(DecodeError::InvalidRecord));
    }
    let unchanged = format!(r#"{{"ContentSha256":"{digits}","big":{digits}}}"#);
    assert_eq!(
        decode(&unchanged).unwrap().content_sha256.as_deref(),
        Some(digits.as_str())
    );
    let missing_offset =
        format!(r#"{{"CreationTimeUtc":"2024-01-01","OriginalEntry":{{"FileSize":{digits}}}}}"#);
    assert!(matches!(
        decode_repair(&missing_offset, |_| None),
        Err(DecodeError::LocalOffsetRequired(_))
    ));
}
