//! Catalog produced by SqliteSyncStateStore.InitializeCoreAsync in the shipping
//! .NET application, restricted to the schema statements. The RW-01 exporter
//! records these exact definitions in each native sqlite/*.sql fixture.

pub(crate) const OWNED_ALBUMS: &str = r"CREATE TABLE owned_albums (
    account_scope TEXT NOT NULL,
    source_key TEXT NOT NULL,
    directory_key TEXT NOT NULL,
    album_id TEXT NOT NULL,
    PRIMARY KEY (account_scope, source_key, directory_key),
    UNIQUE (account_scope, source_key, album_id)
);";

pub(crate) const ACCOUNT_STATUS: &str = r"CREATE TABLE sync_account_status (
    account_scope TEXT NOT NULL PRIMARY KEY,
    last_successful_sync_utc TEXT NOT NULL
);";

const SYNC_ENTRIES: &str = r"CREATE TABLE sync_entries (
    account_scope TEXT NOT NULL,
    source_path TEXT NOT NULL,
    source_key TEXT NOT NULL,
    relative_path TEXT NOT NULL,
    relative_path_key TEXT NOT NULL,
    asset_id TEXT NULL,
    album_name TEXT NOT NULL,
    file_size INTEGER NOT NULL CHECK (file_size >= 0),
    last_write_time_utc TEXT NOT NULL,
    direction INTEGER NOT NULL CHECK (direction IN (0, 1)),
    status INTEGER NOT NULL CHECK (status IN (0, 1)),
    last_synchronized_at_utc TEXT NOT NULL,
    tombstone_expires_at_utc TEXT NULL,
    PRIMARY KEY (account_scope, source_key, relative_path_key),
    CHECK (
        (status = 0 AND tombstone_expires_at_utc IS NULL)
        OR (status = 1 AND tombstone_expires_at_utc IS NOT NULL)
    )
);";

pub(crate) const TIMESTAMP_REPAIRS: &str = r"CREATE TABLE sync_timestamp_repairs (
    account_scope TEXT NOT NULL,
    source_key TEXT NOT NULL,
    relative_path_key TEXT NOT NULL,
    repair_json TEXT NOT NULL,
    PRIMARY KEY (account_scope, source_key, relative_path_key)
);";

const ASSET_ID_INDEX: &str = r"CREATE INDEX ix_sync_entries_asset_id
    ON sync_entries (account_scope, asset_id)
    WHERE asset_id IS NOT NULL;";

pub(super) const SHIPPING_DDL: [&str; 5] = [
    OWNED_ALBUMS,
    ACCOUNT_STATUS,
    SYNC_ENTRIES,
    TIMESTAMP_REPAIRS,
    ASSET_ID_INDEX,
];
