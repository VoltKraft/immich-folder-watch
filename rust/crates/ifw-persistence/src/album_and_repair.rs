use crate::{Snapshot, SnapshotError, schema};

/// An album mapping as stored. A historical row alone grants no album authority.
pub struct OwnedAlbum {
    pub rowid: i64,
    pub account_scope: String,
    pub source_key: String,
    pub directory_key: String,
    pub album_id: String,
}

/// A pending repair with the original journal text, including escapes and whitespace.
pub struct TimestampRepair {
    pub rowid: i64,
    pub account_scope: String,
    pub source_key: String,
    pub relative_path_key: String,
    pub repair_json: String,
}

/// Optional v1 tables on the same read transaction as the transfer history.
pub struct AlbumAndRepairTables<'a> {
    snapshot: &'a Snapshot,
    has_albums: bool,
    has_repairs: bool,
}

impl Snapshot {
    /// Validate the layout of each additional table that exists. Older v1
    /// snapshots can lack either table. Transfer history can be read separately.
    pub fn album_and_repair_tables(&self) -> Result<AlbumAndRepairTables<'_>, SnapshotError> {
        Ok(AlbumAndRepairTables {
            snapshot: self,
            has_albums: schema::check_owned_albums(&self.database)?,
            has_repairs: schema::check_timestamp_repairs(&self.database)?,
        })
    }
}

impl AlbumAndRepairTables<'_> {
    /// Distinguish a stored empty table from a snapshot predating its creation.
    pub fn has_owned_albums_table(&self) -> bool {
        self.has_albums
    }

    /// Distinguish a stored empty journal from a snapshot predating its creation.
    pub fn has_timestamp_repairs_table(&self) -> bool {
        self.has_repairs
    }

    /// Visit stored albums in signed rowid order. An absent table yields zero rows.
    pub fn visit_owned_albums<E: From<SnapshotError>>(
        &self,
        visit: impl FnMut(OwnedAlbum) -> Result<(), E>,
    ) -> Result<(), E> {
        if !self.has_albums {
            return Ok(());
        }
        self.snapshot.visit(
            "SELECT _rowid_, * FROM main.owned_albums ORDER BY _rowid_",
            |row| {
                Ok(OwnedAlbum {
                    rowid: row.get(0)?,
                    account_scope: row.get("account_scope")?,
                    source_key: row.get("source_key")?,
                    directory_key: row.get("directory_key")?,
                    album_id: row.get("album_id")?,
                })
            },
            visit,
        )
    }

    /// Visit pending repairs in signed rowid order, preserving the stored text
    /// without parsing or executing the journal. An absent table yields zero rows.
    pub fn visit_timestamp_repairs<E: From<SnapshotError>>(
        &self,
        visit: impl FnMut(TimestampRepair) -> Result<(), E>,
    ) -> Result<(), E> {
        if !self.has_repairs {
            return Ok(());
        }
        self.snapshot.visit(
            "SELECT _rowid_, * FROM main.sync_timestamp_repairs ORDER BY _rowid_",
            |row| {
                Ok(TimestampRepair {
                    rowid: row.get(0)?,
                    account_scope: row.get("account_scope")?,
                    source_key: row.get("source_key")?,
                    relative_path_key: row.get("relative_path_key")?,
                    repair_json: row.get("repair_json")?,
                })
            },
            visit,
        )
    }
}
