"""Synthetic Linux repair journals and expected public C# records or exception types."""

from copy import deepcopy
from dataclasses import dataclass
import json


@dataclass
class Case:
    name: str
    raw: str
    expected: dict
    mode: str = "sensitive"
    query_scope: str | None = None
    query_source: str | None = None
    case_sensitive: bool = True


def encode(value):
    return json.dumps(value, ensure_ascii=True, separators=(",", ":"))


def edited(record, field, value):
    record = deepcopy(record)
    target = record
    if field.startswith("OriginalEntry."):
        target = record["OriginalEntry"]
        field = field.removeprefix("OriginalEntry.")
    if value is ...:
        del target[field]
    else:
        target[field] = value
    return record


def duplicate(record, field, first, second):
    name = field.rsplit(".", 1)[-1]
    text = encode(edited(record, field, "_DUPLICATE_"))
    marker = encode(name) + ':"_DUPLICATE_"'
    return text.replace(marker, f"{encode(name)}:{encode(first)},{encode(name)}:{encode(second)}")


def cases(raw, reference, folded_raw, folded_reference, folded_source, cwd):
    """Expected output starts from the pinned typed oracle, independently of the tested reader."""
    base = json.loads(raw)
    entry = "OriginalEntry."
    zero = "0001-01-01T00:00:00+00:00"
    json_error = {"error": "JsonException"}
    invalid = {"error": "ArgumentException"}
    invalid_range = {"error": "ArgumentOutOfRangeException"}
    null_argument = {"error": "ArgumentNullException"}
    equal = {"rows": [reference]}

    def changed(field, value):
        return {"rows": [edited(reference, field, value)]}

    def field_case(label, field, value, expected):
        return Case(label, encode(edited(base, field, value)), expected)

    yield Case("shipping", raw, equal)
    yield Case("ascii-escapes", encode(base), equal)
    yield Case("unicode-indented", json.dumps(base, indent=3, ensure_ascii=False), equal)
    reordered = dict(reversed(base.items()))
    reordered["OriginalEntry"] = dict(reversed(base["OriginalEntry"].items()))
    reordered.update(Unexpected={"complex": [None, False]})
    reordered["OriginalEntry"]["Unexpected"] = 123
    yield Case("reordered-unknown", encode(reordered), equal)
    yield Case("null-journal", "null", {"error": "InvalidDataException"})
    yield Case("malformed-json", "{", json_error)
    text = encode(base)
    yield Case("unknown-required-casing", text.replace('"OriginalEntry"', '"originalentry"'), null_argument)
    yield Case("unknown-size-casing", text.replace('"FileSize"', '"filesize"'), changed(entry + "FileSize", 0))
    yield Case("unknown-and-known", text.replace('"FileSize":', '"filesize":21,"FileSize":'), equal)
    yield Case("escaped-member-name", text.replace('"FileSize"', '"File\\u0053ize"'), equal)
    digest = base["ContentSha256"]
    escaped_digest = '"\\u%04x' % ord(digest[0]) + digest[1:] + '"'
    yield Case("escaped-digest", text.replace(encode(digest), escaped_digest), equal)

    required_text = ["OriginalEntry", entry + "AccountScope", entry + "SourcePath",
                     entry + "RelativePath", entry + "AlbumName"]
    for field in required_text + ["ContentSha256"]:
        for label, value in [("missing", ...), ("null", None)]:
            yield field_case(f"{label}-{field}", field, value, invalid if field == "ContentSha256" else null_argument)
    for field in [entry + "AssetId", entry + "TombstoneExpiresAtUtc"]:
        for label, value in [("missing", ...), ("null", None)]:
            yield field_case(f"{label}-{field}", field, value, changed(field, None))
    defaults = {
        entry + "FileSize": 0, entry + "Direction": 0, entry + "Status": 0,
        entry + "LastWriteTimeUtc": zero, entry + "LastSynchronizedAtUtc": zero,
        "CreationTimeUtc": zero, "LastWriteTimeUtc": zero,
    }
    for field, default in defaults.items():
        yield field_case("missing-" + field, field, ..., changed(field, default))
        yield field_case("null-" + field, field, None, json_error)

    size = base["OriginalEntry"]["FileSize"]
    object_two = dict(base["OriginalEntry"], AssetId="second")
    for label, field, a, b, expected in [
        ("valid-sizes", entry + "FileSize", size, 33, changed(entry + "FileSize", 33)),
        ("bad-first-size", entry + "FileSize", "bad", size, json_error),
        ("bad-last-size", entry + "FileSize", size, "bad", json_error),
        ("overflow-first-size", entry + "FileSize", 2**63, size, json_error),
        ("negative-first-size", entry + "FileSize", -1, size, equal),
        ("undefined-first-direction", entry + "Direction", 2, 0, equal),
        ("bad-first-date", "CreationTimeUtc", "2023-02-29T00:00:00Z", base["CreationTimeUtc"], json_error),
        ("bad-first-digest", "ContentSha256", "?", digest, equal),
        ("wrong-first-digest-type", "ContentSha256", True, digest, json_error),
        ("bad-last-digest", "ContentSha256", digest, "?", invalid),
        ("valid-objects", "OriginalEntry", base["OriginalEntry"], object_two, changed(entry + "AssetId", "second")),
        ("wrong-first-object-type", "OriginalEntry", 8, base["OriginalEntry"], json_error),
        ("null-first-object", "OriginalEntry", None, base["OriginalEntry"], equal),
    ]:
        yield Case("duplicate-" + label, duplicate(base, field, a, b), expected)

    for label, val, expected in [
        ("one", 1, changed(entry + "Direction", 1)), ("two", 2, invalid_range), ("negative", -1, invalid_range),
        ("string-name", "Upload", json_error), ("string-number", "0", json_error), ("float", 1.0, json_error),
        ("overflow", 2**31, json_error), ("bool", False, json_error),
    ]:
        yield field_case("direction-" + label, entry + "Direction", val, expected)
    for label, val, expected in [
        ("max", 2**63-1, changed(entry + "FileSize", 2**63-1)), ("overflow", 2**63, json_error),
        ("negative", -1, invalid_range), ("float", 1.0, json_error),
    ]:
        yield field_case("size-" + label, entry + "FileSize", val, expected)
    yield field_case("tombstone-no-expiry", entry + "Status", 1, invalid)
    expiry = base["CreationTimeUtc"]
    yield field_case("synchronized-with-expiry", entry + "TombstoneExpiresAtUtc", expiry, invalid)
    tombstone = edited(edited(reference, entry + "Status", 1), entry + "TombstoneExpiresAtUtc", expiry)
    yield Case("tombstone", encode(tombstone), {"rows": [tombstone]})
    for label, val, norm in TIMES:
        yield field_case("time-" + label, "CreationTimeUtc", val, json_error if norm is None else changed("CreationTimeUtc", norm))
    for label, val, expected in [
        ("lower", digest.lower(), equal), ("short", "a"*63, invalid), ("long", "F"*65, invalid),
        ("nonhex", "G"*64, invalid), ("fullwidth", "Ａ"*64, invalid),
    ]:
        yield field_case("digest-" + label, "ContentSha256", val, expected)
    for label, field, val, norm in [
        ("foreign-account", "AccountScope", "other-account", "other-account"),
        ("padded-account", "AccountScope", "  scope  ", "  scope  "), ("blank-account", "AccountScope", " ", None),
        ("foreign-source", "SourcePath", "/Elsewhere", "/Elsewhere"),
        ("relative-source", "SourcePath", "sub/../Root/", str(cwd / "Root")),
        ("source-dots", "SourcePath", "/synthetic/Base/../Root/", "/synthetic/Root"),
        ("source-nul", "SourcePath", "A\0B", None),
        ("other-relative", "RelativePath", "other.jpg", "other.jpg"),
        ("relative-dots", "RelativePath", "a/../b/./c.jpg", "a/../b/./c.jpg"),
        ("relative-backslash", "RelativePath", "a\\b.jpg", "a\\b.jpg"),
        ("relative-nul", "RelativePath", "a\0b.jpg", "a\0b.jpg"),
        ("relative-rooted", "RelativePath", "/rooted.jpg", None), ("relative-blank", "RelativePath", " ", None),
        ("empty-album", "AlbumName", "", ""), ("empty-asset", "AssetId", "", ""),
    ]:
        yield field_case(label, entry + field, val, invalid if norm is None else changed(entry + field, norm))
    source = reference["OriginalEntry"]["SourcePath"]
    yield Case("wrong-query-account", raw, {"rows": []}, query_scope="other-account")
    yield Case("wrong-query-source-case", raw, {"rows": []}, query_source=source.upper())
    yield Case("insensitive-reader-sensitive-database", raw, {"rows": []}, case_sensitive=False)
    yield Case("normalized-query", raw, equal, query_source=source+"/../"+source.rsplit("/",1)[-1]+"/")
    for label, query, sensitive, expected in [
        ("display", source, False, [folded_reference]), ("folded", folded_source, False, [folded_reference]),
        ("wrong-mode", source, True, []),
    ]:
        yield Case("insensitive-corpus-" + label, folded_raw, {"rows": expected}, mode="insensitive",
                   query_source=query, case_sensitive=sensitive)


# DateTimeOffset first parses the JSON token, then NormalizeRepair converts it to UTC.
# None marks a token the pinned converter rejects.
TIMES = [
    ("positive-offset", "2024-03-01T01:04:05.1234567+02:00", "2024-02-29T23:04:05.1234567+00:00"),
    ("negative-offset", "2024-02-29T23:04:05-14:00", "2024-03-01T13:04:05+00:00"),
    ("invalid-offset", "2024-02-29T23:04:05+14:01", None),
    ("date-only", "2024-02-29", "2024-02-29T00:00:00+00:00"),
    ("hours-minutes", "2024-02-29T23:04", "2024-02-29T23:04:00+00:00"),
    ("no-zone", "2024-02-29T23:04:05", "2024-02-29T23:04:05+00:00"),
    ("z", "2024-02-29T23:04:05Z", "2024-02-29T23:04:05+00:00"),
    ("lower-z", "2024-02-29T23:04:05z", None), ("lower-t", "2024-02-29t23:04:05Z", None),
    ("space", "2024-02-29 23:04:05Z", None),
    ("one-digit", "2024-02-29T23:04:05.1Z", "2024-02-29T23:04:05.1+00:00"),
    ("eight-digits", "2024-02-29T23:04:05.12345679Z", "2024-02-29T23:04:05.1234567+00:00"),
    ("sixteen-digits", "2024-02-29T23:04:05.1234567891234567Z", "2024-02-29T23:04:05.1234567+00:00"),
    ("seventeen-digits", "2024-02-29T23:04:05.12345678912345678Z", None),
    ("hour-offset", "2024-02-29T23:04:05+04", "2024-02-29T19:04:05+00:00"),
    ("invalid-date", "2023-02-29T23:04:05Z", None), ("utc-underflow", "0001-01-01T00:00:00+14:00", None),
]
