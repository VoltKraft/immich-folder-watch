//! A private receipt spans the filesystem rename and SQLite commit on Linux.
//! Recovery verifies the recorded generation at the name the database selects.
use super::*;
use sha2::{Digest, Sha256};
use std::io::{Read, Write};

const NAME: &str = "linux-album-move-v1.pending";
const LIMIT: usize = 32768;
type Hash = [u8; 32];

#[derive(Clone)]
pub(super) struct Journal {
    profile: Directory,
    scope: Hash,
}

#[derive(PartialEq, Eq)]
struct Record {
    version: u8,
    scope: Hash,
    source: PathBuf,
    flat: PathBuf,
    native: PathBuf,
    root: [u8; 24],
    directory: [u8; 24],
    members: Hash,
    count: usize,
}

impl Record {
    fn encode(&self) -> io::Result<Vec<u8>> {
        Ok(serde_json::to_vec(&(
            self.version,
            self.scope,
            &self.source,
            &self.flat,
            &self.native,
            self.root,
            self.directory,
            self.members,
            self.count,
        ))?)
    }

    fn decode(bytes: &[u8]) -> io::Result<Self> {
        let (version, scope, source, flat, native, root, directory, members, count) =
            serde_json::from_slice(bytes).map_err(|_| invalid())?;
        Ok(Self {
            version,
            scope,
            source,
            flat,
            native,
            root,
            directory,
            members,
            count,
        })
    }
}

pub(super) struct Witness(Hash);

impl Witness {
    pub(super) fn new(
        leaf: &Path,
        asset: &str,
        file: &VerifiedFile,
        content: &str,
    ) -> io::Result<Self> {
        safe_fs::validate_child(leaf.as_os_str())?;
        if !file.is_current_single_link()? {
            return Err(io::Error::other(
                "the original file changed before its move receipt",
            ));
        }
        let name = leaf.as_os_str().as_encoded_bytes();
        let fingerprint = Fingerprint::read(file)?;
        Ok(Self(
            Sha256::new()
                .chain_update((name.len() as u64).to_le_bytes())
                .chain_update(name)
                .chain_update((asset.len() as u64).to_le_bytes())
                .chain_update(asset.as_bytes())
                .chain_update(file.identity().to_bytes())
                .chain_update(fingerprint.size.to_le_bytes())
                .chain_update(fingerprint.modified.ticks().to_le_bytes())
                .chain_update(content.as_bytes())
                .finalize()
                .into(),
        ))
    }
}

pub(super) fn content_digest(file: &mut VerifiedFile, size: u64) -> io::Result<String> {
    use std::io::Seek;
    file.rewind()?;
    let mut hash = repairs::MediaDigest::default();
    if std::io::copy(
        &mut file.take(size.checked_add(1).ok_or_else(invalid)?),
        &mut hash,
    )? != size
    {
        return Err(io::Error::other(
            "the original size changed during the album comparison",
        ));
    }
    Ok(hash.finish())
}

fn member_hash(witnesses: Vec<Witness>) -> Hash {
    let mut hashes: Vec<_> = witnesses.into_iter().map(|w| w.0).collect();
    hashes.sort_unstable();
    let mut digest = Sha256::new();
    for hash in hashes {
        digest.update(hash);
    }
    digest.finalize().into()
}

fn invalid() -> io::Error {
    io::Error::other(
        "the pending Linux album move requires its original profile and configured source",
    )
}

pub(super) struct Published {
    file: VerifiedFile,
    #[cfg(target_os = "linux")]
    profile: Directory,
    stamp: [u8; 16],
}

impl Published {
    pub(super) fn finish(self) -> io::Result<()> {
        if self.file.change_stamp()? != self.stamp || !self.file.is_current_single_link()? {
            return Err(invalid());
        }
        self.file.delete_current()?;
        #[cfg(target_os = "linux")]
        self.profile.sync_entries()?;
        Ok(())
    }
}

impl Journal {
    pub(super) fn new(profile: Directory, profile_id: &[u8; 32], account: &str) -> Self {
        let scope = Sha256::new()
            .chain_update(profile_id)
            .chain_update(account)
            .finalize()
            .into();
        Self { profile, scope }
    }

    fn read(&self) -> io::Result<(Record, Published)> {
        let mut file = self.profile.open_single_link_file(OsStr::new(NAME))?;
        let stamp = file.change_stamp()?;
        let mut bytes = Vec::new();
        (&mut file)
            .take((LIMIT + 1) as u64)
            .read_to_end(&mut bytes)?;
        if bytes.len() <= 32
            || bytes.len() > LIMIT
            || file.change_stamp()? != stamp
            || !file.is_current_single_link()?
        {
            return Err(invalid());
        }
        let (body, checksum) = bytes.split_at(bytes.len() - 32);
        if checksum != &Sha256::digest(body)[..] {
            return Err(invalid());
        }
        let record = Record::decode(body)?;
        if record.scope != self.scope
            || record.version != 1
            || !(1..=512).contains(&record.count)
            || !record.source.is_absolute()
            || !record.native.to_str().is_some_and(|s| {
                s.contains('\\') && record.flat == Path::new(&s.replace('\\', "_"))
            })
        {
            return Err(invalid());
        }
        safe_fs::validate_child(record.native.as_os_str())?;
        safe_fs::validate_child(record.flat.as_os_str())?;
        Ok((
            record,
            Published {
                file,
                #[cfg(target_os = "linux")]
                profile: self.profile.clone(),
                stamp,
            },
        ))
    }

    pub(super) fn prepare(
        &self,
        source: &Path,
        root: &Directory,
        flat: &Path,
        native: &Path,
        dir: &Directory,
        witnesses: Vec<Witness>,
    ) -> io::Result<Published> {
        let record = Record {
            version: 1,
            scope: self.scope,
            source: source.into(),
            flat: flat.into(),
            native: native.into(),
            root: root.directory_identity()?.to_bytes(),
            directory: dir.directory_identity()?.to_bytes(),
            count: witnesses.len(),
            members: member_hash(witnesses),
        };
        let body = record.encode()?;
        if body.len() + 32 > LIMIT {
            return Err(invalid());
        }
        let mut output = self.profile.begin_download(OsStr::new(NAME))?;
        output.write_all(&body)?;
        output.write_all(&Sha256::digest(&body))?;
        output.publish().map_err(io::Error::other)?;
        let (stored, published) = self.read()?;
        if stored != record {
            return Err(invalid());
        }
        Ok(published)
    }

    pub(super) fn recover(&self, sources: &[Source], storage: &StorageHandle) -> io::Result<()> {
        if !self.profile.entry_present(OsStr::new(NAME))? {
            return Ok(());
        }
        let (r, published) = self.read()?;
        let mut matching = sources
            .iter()
            .filter(|s| s.sync && s.album.is_empty() && s.path == r.source);
        let source = matching.next().ok_or_else(invalid)?;
        if matching.next().is_some() {
            return Err(invalid());
        }
        let root = Directory::open_root(&source.path)?;
        if root.directory_identity()?.to_bytes() != r.root {
            return Err(invalid());
        }
        let rows = committed(
            storage.try_get_source_entries(source.mapping()?.clone(), reconcile::READ_SOURCE),
        )?;
        let rows: Vec<_> = rows
            .iter()
            .filter(|row| {
                let path = Path::new(&row.relative_path);
                path.starts_with(&r.flat) || path.starts_with(&r.native)
            })
            .collect();
        if rows.len() != r.count {
            return Err(invalid());
        }
        let parent = Path::new(&rows[0].relative_path)
            .parent()
            .ok_or_else(invalid)?;
        if parent != r.flat && parent != r.native {
            return Err(invalid());
        }
        let other = if parent == r.flat { &r.native } else { &r.flat };
        let restore = || {
            io::Error::other(format!(
                "pending Linux album move: stop the watcher and return the original directory and files to {:?} (previous underscore name {:?}); keep the other name vacant",
                source.path.join(parent),
                r.flat
            ))
        };
        let visible = root.entry_present(parent.as_os_str())?;
        let occupied = root.entry_present(other.as_os_str())?;
        #[cfg(target_os = "linux")]
        if !visible
            && !occupied
            && let Some(location) = root.staged_album_location(&r.directory, 100_000)?
        {
            return Err(io::Error::other(format!(
                "pending Linux album move: stop the watcher and return the original directory from {:?} to {:?} to resume",
                source.path.join(location),
                source.path.join(parent)
            )));
        }
        if !visible || occupied {
            return Err(restore());
        }
        let dir = root.open_directory(parent.as_os_str())?;
        if dir.directory_identity()?.to_bytes() != r.directory {
            return Err(restore());
        }
        #[cfg(target_os = "linux")]
        let containers = dir.observe_album_move(r.count, 1024)?;
        let mut files = Vec::with_capacity(r.count);
        let mut budget = 1u64 << 30;
        let mut witnesses = Vec::with_capacity(r.count);
        for row in rows {
            let path = Path::new(&row.relative_path);
            if path.parent() != Some(parent) || row.status != EntryStatus::Synchronized {
                return Err(invalid());
            }
            let name = path.file_name().ok_or_else(invalid)?;
            let mut file = dir.open_single_link_file(name)?;
            let stamp = file.change_stamp()?;
            let metadata = Fingerprint::read(&file)?;
            if metadata.size != row.file_size || metadata.modified != row.last_write_time_utc {
                return Err(restore());
            }
            budget = budget.checked_sub(metadata.size).ok_or_else(invalid)?;
            let asset = row.asset_id.as_deref().ok_or_else(invalid)?;
            let digest = content_digest(&mut file, metadata.size)?;
            witnesses.push(Witness::new(Path::new(name), asset, &file, &digest)?);
            files.push((file, stamp));
        }
        if member_hash(witnesses) != r.members
            || !root.same_directory(&Directory::open_root(&source.path)?)?
            || !dir.same_directory(&root.open_directory(parent.as_os_str())?)?
            || root.entry_present(other.as_os_str())?
        {
            return Err(restore());
        }
        #[cfg(target_os = "linux")]
        containers.verify(&dir)?;
        for (file, stamp) in files {
            if file.change_stamp()? != stamp || !file.is_current_single_link()? {
                return Err(restore());
            }
        }
        published.finish()
    }
}
