//! Synthetic data stays in memory or a disposable directory. Never install it.
use super::*;

const CODE: &str = "{BC1FE189-77EE-4ACB-910A-F8DFD5E0733C}";
const PACKAGE: &str = "{AFAC2C33-BD93-4533-86CF-3A4B3651ABB8}";

struct Fixture(PathBuf);

impl Fixture {
    fn new(name: &str) -> Self {
        let path = std::env::temp_dir().join(format!("ifw-msi-{}-{name}", std::process::id()));
        fs::create_dir(&path).unwrap();
        let fixture = Self(path);
        let stage = &fixture.0;
        fs::create_dir(stage.join("files")).unwrap();
        fs::write(stage.join("process-guard.dll"), b"guard").unwrap();
        let mut lines = String::new();
        for (i, (_, _, name)) in PAYLOAD.iter().enumerate() {
            let folder = if i == 0 {
                stage.clone()
            } else {
                stage.join("files")
            };
            fs::write(folder.join(name), name).unwrap();
            let id = Uuid::from_u128(i as u128 + 1)
                .braced()
                .to_string()
                .to_uppercase();
            lines.push_str(&format!("{name}\t{id}\t-1\t0\t10\t2147483647\n"));
        }
        fs::write(stage.join("files.tsv"), lines).unwrap();
        fixture
    }
}

impl Drop for Fixture {
    fn drop(&mut self) {
        fs::remove_dir_all(&self.0).unwrap();
    }
}

#[test]
fn product_identity() {
    for version in ["0.2.0", "0.2.001", "0.2.65536", "1.0.0", "0.2.-1"] {
        assert!(Product::new("x64", version, CODE, PACKAGE).is_err());
    }
    for (arch, code, package) in [
        ("x86", CODE, PACKAGE),
        ("x64", X64, PACKAGE),
        ("arm64", CODE, ARM64),
        ("x64", CODE, CODE),
        ("arm64", "invalid", PACKAGE),
        ("x64", CODE, &PACKAGE.to_lowercase()),
    ] {
        assert!(Product::new(arch, "0.2.1", code, package).is_err());
    }
}

#[test]
fn deterministic_packages() {
    let fixture = Fixture::new("repeat");
    for arch in ["x64", "arm64"] {
        let product = Product::new(arch, "0.2.65535", CODE, PACKAGE).unwrap();
        let first = build(&product, &fixture.0).unwrap();
        assert_eq!(first, build(&product, &fixture.0).unwrap());
        let package = Package::open(Cursor::new(first)).unwrap();
        let info = package.summary_info();
        assert_eq!(
            info.arch(),
            Some(if arch == "x64" { "x64" } else { "Arm64" })
        );
        assert_eq!(info.subject(), Some(product.name()));
        assert_eq!(info.uuid(), Some(product.package));
        assert!(package.has_stream(CAB) && package.has_stream(GUARD));
    }
}

#[test]
fn registration_is_install_only() {
    let fixture = Fixture::new("advertise");
    for arch in ["x64", "arm64"] {
        let product = Product::new(arch, "0.2.1", CODE, PACKAGE).unwrap();
        let mut package = Package::open(Cursor::new(build(&product, &fixture.0).unwrap())).unwrap();
        let mut actions = |name| {
            let rows = package.select_rows(msi::Select::table(name)).unwrap();
            let mut steps = rows
                .map(|row| {
                    (
                        row["Sequence"].as_int().unwrap(),
                        row["Action"].as_str().unwrap().to_owned(),
                    )
                })
                .collect::<Vec<_>>();
            steps.sort();
            steps
        };
        assert_eq!(
            actions("AdvtExecuteSequence"),
            [
                (800, "CostInitialize"),
                (1000, "CostFinalize"),
                (1400, "InstallValidate"),
                (1500, "InstallInitialize"),
                (4500, "CreateShortcuts"),
                (6300, "PublishFeatures"),
                (6400, "PublishProduct"),
                (6600, "InstallFinalize"),
            ]
            .map(|(position, action)| (position, action.to_owned()))
        );
        assert!(actions("InstallExecuteSequence").contains(&(6100, "RegisterProduct".to_owned())));
    }
}

#[test]
fn reject_manifest_changes() {
    let fixture = Fixture::new("manifest");
    let path = fixture.0.join("files.tsv");
    let text = fs::read_to_string(&path).unwrap();
    for invalid in [
        text.lines().skip(1).collect::<Vec<_>>().join("\n"),
        text.lines().rev().collect::<Vec<_>>().join("\n"),
        text.replacen("000002}", "000001}", 1),
        text.replacen("2147483647", "2147483648", 1),
        text.replacen("-1", "-2147483648", 1),
        text.replacen('\n', "\t0\n", 1),
    ] {
        fs::write(&path, invalid).unwrap();
        assert!(members(&fixture.0).is_err());
    }
}

#[test]
fn reject_missing_or_empty_files() {
    let fixture = Fixture::new("files");
    let product = Product::new("x64", "0.2.1", CODE, PACKAGE).unwrap();
    fs::write(fixture.0.join("process-guard.dll"), []).unwrap();
    assert!(build(&product, &fixture.0).is_err());
    let path = fixture.0.join("files/LICENSE");
    fs::write(&path, []).unwrap();
    assert!(members(&fixture.0).is_err());
    fs::remove_file(&path).unwrap();
    assert!(members(&fixture.0).is_err());
    #[cfg(unix)]
    {
        std::os::unix::fs::symlink("README.md", &path).unwrap();
        assert!(members(&fixture.0).is_err());
    }
}
