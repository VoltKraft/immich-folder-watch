use super::{SEALED, bound_name};
use safe_fs::FileIdentity;
use std::{env, fs::File};

#[test]
fn receipt_distinguishes_generations_with_the_same_volume_and_file_id() {
    let file = File::open(env::current_exe().unwrap()).unwrap();
    let id = FileIdentity::from_file(&file).unwrap();
    let root = (id, Some([1; 32]));
    let member = (id, Some([2; 32]));
    let later = (id, Some([3; 32]));
    let expected = bound_name(SEALED, &[root, member]).unwrap();

    assert_eq!(bound_name(SEALED, &[root, member]), Some(expected.clone()));
    assert_ne!(bound_name(SEALED, &[later, member]).unwrap(), expected);
    assert_ne!(bound_name(SEALED, &[root, later]).unwrap(), expected);
    assert_eq!(bound_name(SEALED, &[(id, None), member]), None);
    assert_eq!(bound_name(SEALED, &[root, (id, None)]), None);
}
