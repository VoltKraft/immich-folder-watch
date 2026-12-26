//! Linux-only MSI writer. The host driver authenticates and stages the inputs,
//! computes the compatibility GUIDs and independently reads back the result.
#![forbid(unsafe_code)]

mod database;
mod sequences;
#[cfg(test)]
mod tests;

use std::collections::BTreeSet;
use std::fs::{self, File};
use std::io::{self, Cursor, Write};
use std::path::{Path, PathBuf};
use std::time::{Duration, UNIX_EPOCH};

use cab::{CabinetBuilder, CompressionType};
use msi::{CodePage, LanguageId, Package, PackageType};
use uuid::Uuid;

type Database = Package<Cursor<Vec<u8>>>;
const X64: &str = "{5CC2816A-E16B-505C-9063-12526ABF607F}";
const ARM64: &str = "{7C4B8DB7-AB26-5313-90D2-C94E2A96F90D}";
const CAB: &str = "prototype.cab";
const GUARD: &str = "Binary.IfwProcessGuard";

struct Product<'a> {
    version: &'a str,
    code: &'a str,
    package: Uuid,
    arm: bool,
}

impl<'a> Product<'a> {
    fn new(arch: &str, version: &'a str, code: &'a str, package: &str) -> io::Result<Self> {
        let arm = match arch {
            "arm64" => true,
            "x64" => false,
            _ => return Err(invalid("Expected x64 or arm64")),
        };
        let build = version
            .strip_prefix("0.2.")
            .and_then(|v| v.parse::<u16>().ok());
        if !build.is_some_and(|v| v > 0 && version == format!("0.2.{v}")) {
            return Err(invalid("Invalid private product version"));
        }
        let family = [X64, ARM64];
        if package == code || family.contains(&package) || family.contains(&code) {
            return Err(invalid("Installer identities must be distinct"));
        }
        guid(code)?;
        Ok(Self {
            version,
            code,
            package: guid(package)?,
            arm,
        })
    }

    fn name(&self) -> &'static str {
        if self.arm {
            "Immich Folder Watch Rust Prototype (ARM64 experimental)"
        } else {
            "Immich Folder Watch Rust Prototype (x64)"
        }
    }
    fn directory(&self) -> &'static str {
        if self.arm {
            self.name()
        } else {
            "Immich Folder Watch Rust Prototype"
        }
    }
    fn family(&self) -> &'static str {
        if self.arm { ARM64 } else { X64 }
    }
    fn other_family(&self) -> &'static str {
        if self.arm { X64 } else { ARM64 }
    }
}

fn invalid(message: &str) -> io::Error {
    io::Error::new(io::ErrorKind::InvalidData, message)
}

fn guid(text: &str) -> io::Result<Uuid> {
    Uuid::parse_str(text)
        .ok()
        .filter(|id| !id.is_nil() && id.braced().to_string().to_ascii_uppercase() == text)
        .ok_or_else(|| invalid("Expected an uppercase braced GUID"))
}

// The directory and component key paths stay stable across major upgrades.
// The CAB member name is the File table key, never a path from the archive.
const PAYLOAD: [(&str, &str, &str); 12] = [
    (
        "NativeEventLog",
        "IFWMSG.DLL",
        "ImmichFolderWatchMessages.dll",
    ),
    ("License", "LICENSE", "LICENSE"),
    ("Guide", "README.MD", "README.md"),
    ("Revision", "REVISION.TXT", "REVISION.txt"),
    ("Checksums", "IFWSUMS", "SHA256SUMS"),
    (
        "StarterProof",
        "IFWSTRT.JSN",
        "Start-Immich-Folder-Watch-compiler.json",
    ),
    ("Starter", "IFWSTRT.EXE", "Start-Immich-Folder-Watch.exe"),
    (
        "EditorProof",
        "IFWEDIT.JSN",
        "immich-folder-watch-compiler.json",
    ),
    (
        "WorkerProof",
        "IFWWORK.JSN",
        "immich-folder-watch-worker-compiler.json",
    ),
    ("Worker", "IFWWORK.EXE", "immich-folder-watch-worker.exe"),
    ("Editor", "IFWEDIT.EXE", "immich-folder-watch.exe"),
    ("Notices", "IFWNOTIC.ZIP", "third-party-notices.zip"),
];

struct Member {
    component: &'static str,
    key: String,
    filename: String,
    path: PathBuf,
    size: i32,
    guid: String,
    hash: [i32; 4],
}

fn members(stage: &Path) -> io::Result<Vec<Member>> {
    if !stage.symlink_metadata()?.is_dir()
        || !stage.join("files").symlink_metadata()?.is_dir()
        || !stage.join("files.tsv").symlink_metadata()?.is_file()
    {
        return Err(invalid("Expected a regular staging directory and manifest"));
    }
    let manifest = fs::read_to_string(stage.join("files.tsv"))?;
    let mut ids = BTreeSet::new();
    if manifest.lines().count() != PAYLOAD.len() {
        return Err(invalid("Incomplete or extended payload manifest"));
    }
    let mut files = Vec::new();
    for ((component, short, name), line) in PAYLOAD.into_iter().zip(manifest.lines()) {
        let mut fields = line.split('\t');
        if fields.next() != Some(name) {
            return Err(invalid("Unexpected file or manifest order"));
        }
        let id = fields.next().unwrap_or_default();
        if !ids.insert(guid(id)?) {
            return Err(invalid("Duplicate component GUID"));
        }
        let mut hash = [0; 4];
        for word in &mut hash {
            *word = fields
                .next()
                .and_then(|s| s.parse().ok())
                .filter(|v| *v != i32::MIN)
                .ok_or_else(|| invalid("Invalid MsiFileHash word"))?;
        }
        if fields.next().is_some() {
            return Err(invalid("Unexpected manifest fields"));
        }
        let event = component == "NativeEventLog";
        let path = if event {
            stage.join(name)
        } else {
            stage.join("files").join(name)
        };
        let meta = path.symlink_metadata()?;
        if !meta.is_file() || meta.len() == 0 || meta.len() > i32::MAX as u64 {
            return Err(invalid(
                "Expected a non-empty regular payload file within MSI limits",
            ));
        }
        files.push(Member {
            component,
            path,
            guid: id.into(),
            size: meta.len() as i32,
            hash,
            key: if event {
                "EventMessages".into()
            } else {
                format!("File{component}")
            },
            filename: if short.eq_ignore_ascii_case(name) {
                name.into()
            } else {
                format!("{short}|{name}")
            },
        });
    }
    Ok(files)
}

fn cabinet(files: &[Member]) -> io::Result<Vec<u8>> {
    let mut builder = CabinetBuilder::new();
    let folder = builder.add_folder(CompressionType::MsZip);
    let stamp = time::OffsetDateTime::from_unix_timestamp(946728000).unwrap();
    for member in files {
        folder
            .add_file(&member.key)
            .set_datetime(time::PrimitiveDateTime::new(stamp.date(), stamp.time()));
    }
    let mut writer = builder.build(Cursor::new(Vec::new()))?;
    for member in files {
        let mut file = writer
            .next_file()?
            .ok_or_else(|| invalid("Missing CAB member"))?;
        if file.file_name() != member.key
            || io::copy(&mut File::open(&member.path)?, &mut file)? != member.size as u64
        {
            return Err(invalid("CAB member changed during staging"));
        }
    }
    Ok(writer.finish()?.into_inner())
}

fn build(product: &Product, stage: &Path) -> io::Result<Vec<u8>> {
    let files = members(stage)?;
    let path = stage.join("process-guard.dll");
    if !path.symlink_metadata()?.is_file() {
        return Err(invalid("Expected a regular process guard"));
    }
    let guard = fs::read(path)?;
    if guard.is_empty() {
        return Err(invalid("Missing process guard"));
    }
    let mut db = Package::create(PackageType::Installer, Cursor::new(Vec::new()))?;
    db.set_database_codepage(CodePage::Windows1252);
    let summary = db.summary_info_mut();
    summary.set_codepage(CodePage::Windows1252);
    summary.set_arch(if product.arm { "Arm64" } else { "x64" });
    summary.set_languages(&[LanguageId::from_id(1033)]);
    summary.set_uuid(product.package);
    summary.set_subject(product.name());
    summary.set_author("VoltKraft");
    summary.set_creating_application("Immich Folder Watch Rust MSI writer");
    summary.set_page_count(500);
    summary.set_word_count(2); // Compressed source, long names.
    summary.set_doc_security(2);
    let stamp = UNIX_EPOCH + Duration::from_secs(946728000);
    summary.set_creation_time(stamp);
    summary.set_last_save_time(stamp);
    database::populate(&mut db, product, &files)?;
    sequences::populate(&mut db)?;
    db.write_stream(GUARD)?.write_all(&guard)?;
    db.write_stream(CAB)?.write_all(&cabinet(&files)?)?;
    Ok(db.into_inner()?.into_inner())
}

fn main() -> io::Result<()> {
    let args: Vec<_> = std::env::args().skip(1).collect();
    let [arch, version, product, package, stage, output] = args.as_slice() else {
        return Err(invalid(
            "Usage: ifw-msi ARCH VERSION PRODUCT_CODE PACKAGE_CODE STAGE OUTPUT",
        ));
    };
    let bytes = build(
        &Product::new(arch, version, product, package)?,
        Path::new(stage),
    )?;
    let mut file = File::create_new(output)?;
    file.write_all(&bytes)?;
    file.sync_all()
}
