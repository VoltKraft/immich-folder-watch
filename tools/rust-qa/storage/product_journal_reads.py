"""Seed independent pending repair records and describe native store queries."""
import hashlib
import json
import os


def cases(db, root, codec, key):
    """Return the expected complete journal for each account and source read."""
    area = root / "ifw-synthetic" / "journals"
    main, other, broken, relative = (str(area / name) for name in ("Média", "Elsewhere", "Broken", "Relative"))
    active, foreign = "Journal-A", "journal-a"
    groups = {}

    def add(account, source, name, *, stored_source=None, damaged=False):
        records = groups.setdefault((account, source), [])
        number = len(records) + 1
        expires = "2090-01-01T00:00:00.0000001+00:00" if number % 2 == 0 else None
        entry = dict(AccountScope=account, SourcePath=source, RelativePath=name,
                     AssetId="journal-" + name if expires else None, AlbumName="旅行" if expires else "",
                     FileSize=2**53 + number, Direction=number % 2, Status=int(expires is not None),
                     LastWriteTimeUtc="2024-02-29T03:04:05.1234567+00:00",
                     LastSynchronizedAtUtc="2024-03-01T05:06:07.2345678+00:00", TombstoneExpiresAtUtc=expires)
        record = dict(OriginalEntry=entry, CreationTimeUtc="2024-02-29T03:01:02.0000001+00:00",
                      LastWriteTimeUtc="2024-02-29T03:04:05.1234568+00:00",
                      ContentSha256=hashlib.sha256(name.encode()).hexdigest().upper())
        raw_entry = dict(entry, SourcePath=stored_source or source, LastWriteTimeUtc="2024-02-29T05:04:05.1234567+02:00")
        payload = dict(record, OriginalEntry=raw_entry, CreationTimeUtc="2024-02-29T05:01:02.0000001+02:00",
                       ContentSha256=record["ContentSha256"].lower())
        db.execute("INSERT INTO sync_timestamp_repairs(account_scope,source_key,relative_path_key,repair_json) "
                   "VALUES(?,?,?,?)", (account, key(source), key(name), "{" if damaged else json.dumps(payload)))
        records.append((key(name).encode(codec), record))

    for file in ("order-😀", "order-Ā", "order-𐐨", "order-\ue000", "order-A", "order-ß"):
        add(active, main, file)
    add(foreign, main, "order-A")
    add(active, other, "order-A")
    add(active, relative, "relative-source.jpg", stored_source=os.path.relpath(relative, root))
    add(active, broken, "a-first")
    add(active, broken, "z-last", damaged=True)
    add(foreign, broken, "z-last")
    if db.execute("SELECT count(*) FROM sync_entries WHERE account_scope IN (?,?)", (active, foreign)).fetchone() != (0,):
        raise ValueError("Journal-only sources unexpectedly contain file mappings")

    def request(name, scope, source, *, rows_from=None, outcome="repairs", rust_error=None, **options):
        selected = groups.get((scope, rows_from or source), [])
        ordered = [record for _, record in sorted(selected, key=lambda item: item[0])]
        query = dict(name="journal-" + name, operation="repairs", account=scope, source=source,
                     shipping=dict(outcome=outcome, value=ordered if outcome == "repairs" else None), **options)
        if rust_error:
            query["rust"] = dict(outcome=rust_error, value=None)
        return query

    return [
        request("standalone-order", active, main),
        request("relative-query", active, os.path.relpath(main, root), rows_from=main),
        request("other-account", foreign, main),
        request("other-source", active, other),
        request("empty", active, str(area / "Absent"), maxRows=0, maxBytes=0),
        request("row-limit", active, main, rust_error="limit", maxRows=5),
        request("byte-limit", active, main, rust_error="limit", maxBytes=1),
        request("relative-payload", active, relative),
        request("unknown-original-cwd", active, relative, rust_error="cwd", journalDirectory="unknown"),
        request("malformed-last", active, broken, outcome="json"),
        request("other-account-after-error", foreign, broken),
        request("healthy-after-error", active, main),
    ]
