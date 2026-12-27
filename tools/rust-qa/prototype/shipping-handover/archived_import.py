"""Replay signed-worker snapshots against the private Linux x64 package inside a disposable namespace."""
import argparse
from contextlib import closing
import hashlib
import json
from pathlib import Path
import socket
import sqlite3
import subprocess
import tempfile
import zipfile


WORKER = Path('/candidate/immich-folder-watch-worker')
WORKERS = {
    '55eead6822509b025979cf925052a50540d51928': '819ed3d664515f5e4de32de65ff45c0deca91dd49e24745aca9616cc7640804d',
    '239ac522b75e520faef213caf4c8eb60f67006d4': '4419754fb84da0a57df5c51d480bb0e993c600040a8c773e052da315a49fa5d4',
    'e2845a6cfe4b4f342c2170cfa41317ab2933a243': '9b1cef208f68fe0c070483793d03996ea7703dbfba73fc5cb6046068293f679f',
    '6860e9607a6d1a4e52ca5ead4f8699ad35b927c0': 'e1fe35934accc14da9a20f5f8284e953fbb47939fc8f4dcb767ea7dc6933d2d2',
    '35097ab0763ca096a4f72f31693caed26507bf6c': '09c7ad5313845671d0adf899dd82d874fa9e4d9f4b1cb79b5cd7f28f484d9007',
    'c77a5a00379ad3899d7860458a85ad81f07f77d2': 'e0db9126197c80eab6e2ab64784827a6b18e3503c62d3d7d9e653cfe3194b5d2',
    'af03720db80a6bea63d3183c8def3a8851b4f468': 'dacdd617adbb78b939f6d0eaca11e28cd3499a864ee5f24fd5d24fc4aa95e955',
    '07e3a7efc245916cccf2236985b6cb91d56fd93c': 'eeb322300b685aff6f16ce06bb6df38fe0f451fc6093be9b0ed6659e1fed7dfb',
    'bcb582c189ec9a4f81e98ce75241614e716cdd5d': '03040360f0e3e9fdc5649c216c9433f2ba71c2b5a787cdb33dc4cea1a45d2160',
    '6db1b8ece884a478711654c55f791936b1730699': 'b2b115bd28012cdf3b8db93e41e1a34eacd0e3397c584b585a752755dccf6a66',
    '56a250079d0ebbe4f2751c9714648ad801ea706e': '4e36270904b2fd8573b6f5b411d11d1534be72ed750c350f36e72014df24cd89',
    'd0e8d92e854256ad7416fcade700aa41049c9293': '10b19484070fc75a7ba261fdc0d5f604ad5ef72f25e7835932c4efd0c7f313d8',
    'bb98cf11ca2b64e9f710f77fe8d7f1dbee013170': '5ab87954b04387539e09e173bd46bd24dc98f0c253cdc015df41bf3147a4e527',
    'bc7b7918849bf5d16f182fd3b583315599b774b5': '748d18a600ce4c496ec3e1d70e556dd0b9167f9ecfd228848bb33861faf17ec6',
    '586c6c36fd6116e6927dae12b23f188ab5b7ae96': '52d64f954f4fa5d25a29d0cb89206d534e6d2ddf8be2a149439297463b48a541',
    '89770be31685d810e66b12843d9d9a5d41d1a5ae': '07edb94ba922629d78ccf6ae1e1fc367da1f2444e1d40406880a78deacaf0684',
    'eb9e9adba31ff29759aae2d7de31d744235dcedb': '98470ac5cb8b0d726e3cd0987ec8788de084f9e2cee0a80d9e2e2f418d11462d',
    '3c272064d2a18d5d96035da5ce9e27a22b87c46b': 'cbcfa090347433a21aba08c6afe6677a0bf0575973426d2bb7d52b15711e6052',
    '9bd98eb0b94a4d401a4d246d66b240247d0b6395': '3141df8ab2a918e10399929a2f3c97d915856fe7d866770d3cec6222b41b69c2',
    'ebfbe9f5d7c3e378711365d47216f0a448ed8cdc': '0ff371b6a6148d4083b5c760ced2425fe25c734fae13936c21f369242ba894d4',
    '83b43f00850439d494ff33454609e686cacbaa27': '80d401601d37c20f28a1d6d1835f9627800ae844c9ba8a8c91f8413213806e07',
    'f6ca516cc64acf0c6591f03946548c9c3cc12851': '202e99fac320a618bbbc70530626e98ff6d4b89f256c11dc11baf8f8677b69b7',
    '58d546665ad7dd1b74c445563b025ea3dc1974db': '7248d49acfbdd170648ec9f1dc13688e9416cc41dda9a3fa5a40cec875147954',
    '2d37d9187c717f32d2100b5fd269165bedfc8515': '33a4a648fc17bb82aade96ec4cd64b8ad69a9291d036183d0ce7dd036afd9bc6',
    '37a79e7706d19b9ec4c5e167e1f9dca2fa01c917': 'a89d8632483590ba97c0156e30870176a13a007e512fea05b5887ebab21cfd1d',
    '00ef48f4fca976135323ff8f360a69aab3244cb1': 'cfd6c7ae83aa0e2b5db1187e3f0ef86b93a4286e48200f72641609c8f1a9bd81',
    '567c847299727fc1e7bd24791f043bf2f77c0102': '548c55842a5e76de5fdc7b64365120bacffcf9e0eea9e5d2e783a7f486363c8e',
    'f69ded148f2eb0fb1e8be85af2441bafe0072266': '8a1442beaf0aac826be19d8ceb4a2d4ac1a3f58633ff20c58ebdd8e034566f64',
    '7fb475ba29d8080d4d36cf66206a2e1b81611cf0': '5d6c63fae5ad44a9a7e3608c0cdf7b18754ea1a4c39db6c12563b1ea28aca9dc',
    '11ed12c49f9b434a25fca8cc064bcd7b6e5c44b5': '08910898d8bebf8d4f6380a612da0f5f8c1c8a5a5d1a4314d3ae20e6a28fe4bc',
    '98a2b39f2750335d2ca5c110b3a90fb9591d0d53': '8b79c234eb0b53d9164d9a3a1128749329479fd29c1a51a851999ac0247113e4',
    'f20c4f99ec6b2361dfea179085f974b7c0ea2eac': '7bbf56f786dc4fcebf64a2d5486ca8b1bef11e4e10957bca61c3baaa6e421956',
    'edbe202430b4232cd4c49c5e3728d214f0820b07': 'd7a863fe7a16b3ecab8a55dba5cab530bb167f0ae4cd65b1bb913982a7ef80dc',
    '01d419856ec34dfb4d6ad291c8882dbc5d7aa67f': '41f0530512cc5f9f46a069dd29230da03f9ddf61d99194d332e99f1e36621ef8',
    '0c18cca72fdcdac1ca9908f3b77394f2d7177c62': '7a22efdb96fedae9455896c2038f2a1474441f5591b637ce84517aa177d183b0',
    '0b717dbc23217861094403bd0d29c20d08ca4e2e': 'd1ddcc1084946c578f2034af2870b84802dc129541934c0f25219cc26ac569b1',
    'd1ef8a39f8e51c0bc53666b2eacb09e37447d722': '9a22ec27ae82a72f587478558dd8b6ecf629ab1b952324388c586088aff389b0',
    '635d0c64ed1022f2ad0df6ce4316b3325ba34e7e': 'a93a2332bd4c2586d492c35efd07de3c1f0fe37e40079eb4b3451545810bde85',
    '49860d2b5153e6279359a7bc939666a216916aef': '5e76059171d0894d62bc11bfea94499dde3d052cec9c41749175b97b1b2caff0',
    'a83ecf87cebfabf171644a777eec9df0002b400d': 'c6615899c3e16e441751e0a8a65a329131074c12dae2462bdba93438c74d9c88',
    '49418a6fdc5cf8088b27f03eabd72e73af66c2fe': 'b5bc781ec438c14c782989f1d0fce8a50aca60de41b9cee582d9e08effa28d97',
    '9153d990cc4868b043839c9288f9c14f4ef56579': '0144a03b0c307300ea34da02457cb1ae51ab347db5b8bfd508da2a7e92003e58',
    'b38fec328663985b84575b55d61cb08c5c904332': 'e5a909b766b60c76defe921f073e493c0c88fae7dcf1f140790d4c76ea74698b',
    '1782c07f84f89d880aa7639234373b7d5db6f225': '7800ea0ca39cbb7f0fdb47b4d62bff9071c9340ccde06073441582ca02833b2b',
    '600e58ab6a2d083fbb72faaf840f9a3d32cbd976': '98c92d3fa4865d6693ea6a2ff445d8b128c1d135a7b635148f49b9fe964c1da9',
    '9ada748036edc4e6d6feb8ef838fb05e4ac2767f': '2d4f23074e1ed3af9a638d3c6708db751a6dd5708ee6c9c95e1a551060dd0def',
    '78c476695b51adba2a429bcdaad1e8462fb63ecc': '2d1a27d3e303b4e1e43ae4476e2a31f8ba07887fdad012c0d59c6f7dce348fa2',
    '47f0cd280e290d86ebc2d60e041151a46dea7e20': '773fd5575021b62ae77581adc81d5a2f8330f52b615b98ffc4300430829e35e7',
    'e9d077f76a81cac14e33350b6c82d2c8d582cb66': 'a80be862a487c06f287aab28ba7ee30d481fec797920acdcd87da90588bbd26e',
    'e1b3b728279c123a30ac6ce01f2177bb688e5f4d': '786edc77f9bb751b24384d1a5487849e82421457cd55c3ce0ab5d7f10b4bdaf6',
    '982ec3a9725a353a7140da1e1c8948528c978d6e': 'e480ebc398ceb37a6725c487cfe86ae54896bb4ef8ed6c8527f1ccce6d64b7bc',
    'fea47882d9e42d8743e26b331e1b099eb1ec18bf': '3c3709bc3da6ea6b30d1ea797c3a65926bcc3a210877422f24b5afe1d77a8bb0',
    '6d89e7d45497f7c485250cc57811d31cc8cd56e1': 'd67e1e8e148669b85fb2a66c3522bd67a368265ef891b82357c78af66d33afdd',
    '659dcc94dbef2d72ad33e375680aad1db17186ba': 'cb5c3ad7feb98b0f8e8f8a4f5f5479826144ee81a1670d1dcbe9b08536ac3e61',
    '473eca1e0359b33561aef7531243c9dc78895991': '389f9981089c6202c7ba26b6ff85910f9573817da7db9ec4dcaec45a678b2c7e',
    'a98ebe9e3107f53c77af861952ee8de586ef0557': '3df15039658b02fb4e30a42e89b7f014f8bcaed9078603c99e3ba0cad84777b9',
    '0bbaf0d7ec7cb127a6aab2251c7729a70b2f4d4b': '9a5250a9b738069a5f55a15469993cd474b1b17b43575a2b8e16cf3acde4c01a',
    '08551812640401294e09668d7d0e70f6f52bc3ea': 'b9b0a87dcdb5ed0105218456613f26eeb55808f1c3882104f304892722d033e1',
    '182d21a443d1ee9abe0ae5043bfc22d1c87e9c1d': 'd2f515d03a2753813f581d16e35ee660617caf9907807a3457972ff915a3c07b',
    'a531bdfd6b57fc6ccd0288ec58f2847142db4e78': 'b2b7eefa4f9e7153d47b2a89bfcaec15111d972e50efc0b4db7620ff80b6b904',
}
# Actions run 49001733243, archived .NET 3.0.4 profiles at 182d21a4.
ARCHIVES = {
    'x64': '70b356db2a759309b4c2a3bbc5a1d540fd439e0cdfee7515c9342d8d3c1ace0b',
    'arm64': 'd6ffe9cc2626d39b1e8ff3ded9816465539e12962c0bbf24546956ed83be5c63',
}
SNAPSHOTS = ('configured-shipping', 'original-sync-state', 'installed-returned', 'restarted-shipping', 'live-source')
TABLES = ('sync_entries', 'sync_account_status', 'sync_timestamp_repairs', 'owned_albums')


def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def rows(path):
    with closing(sqlite3.connect(path.as_uri()+'?immutable=1', uri=True)) as db:
        assert db.execute('PRAGMA integrity_check').fetchall() == [('ok',)]
        tables = {name for name, in db.execute("SELECT name FROM sqlite_schema WHERE type='table'")}
        return {name: db.execute(f'SELECT rowid,* FROM {name} ORDER BY rowid').fetchall()
                for name in TABLES if name in tables}


def donor(root, archive, prefix, snapshot, incomplete):
    source = root/'.var/app/io.github.voltkraft.immich-folder-watch/config/immich-folder-watch'
    source.mkdir(mode=0o700, parents=True)
    (source/'config.yaml').write_bytes(archive.read(prefix+'shipping-upload.yaml'))
    payload = archive.read(prefix+snapshot+'.db')
    (source/'sync-state.db').write_bytes(payload)
    reference = root/'reference.db'
    reference.write_bytes(payload)
    if snapshot == 'live-source':
        # The retained WAL contains the only copy of the mapping. SQLite rebuilds
        # its index on an independent scratch copy, never in the supplied profile.
        assert not rows(reference).get('sync_entries')
        wal = archive.read(prefix+'live-source.db-wal')
        (source/'sync-state.db-wal').write_bytes(wal)
        (root/'reference.db-wal').write_bytes(wal)
        with closing(sqlite3.connect(reference)) as db:
            assert db.execute('PRAGMA integrity_check').fetchall() == [('ok',)]
            if not incomplete:
                (source/'sync-state.db-shm').write_bytes((root/'reference.db-shm').read_bytes())
            assert db.execute('PRAGMA wal_checkpoint(TRUNCATE)').fetchone() == (0, 0, 0)
    expected = rows(reference)
    assert set(expected) == set(TABLES)
    assert len(expected['sync_entries']) == (2 if snapshot == 'restarted-shipping' else 1)
    assert len(expected['sync_account_status']) == 1
    with closing(sqlite3.connect(reference.as_uri()+'?immutable=1', uri=True)) as db:
        (clock,), = db.execute('SELECT last_successful_sync_utc FROM sync_account_status')
    assert clock
    return source, expected, clock


def trial(root, archive, prefix, mode, snapshot, incomplete=False):
    source, expected, clock = donor(root, archive, prefix, snapshot, incomplete)
    env = dict(HOME=str(root), XDG_RUNTIME_DIR=str(root), FLATPAK_SYSTEM_DIR='/flatpak-system',
               PATH='/usr/bin:/bin', LANG='C.UTF-8')
    for key in ('XDG_CONFIG_HOME', 'XDG_CACHE_HOME', 'XDG_DATA_HOME', 'FLATPAK_USER_DIR'):
        if mode == 'default' and key == 'XDG_DATA_HOME':
            continue
        (root/key).mkdir(mode=0o700)
        env[key] = str(root/key)

    def identity():
        return {p.name: (p.stat().st_ino, digest(p), p.stat().st_mtime_ns) for p in source.iterdir()}

    before = identity()

    def run(*args, refuse=False):
        result = subprocess.run([WORKER, *args], env=env, cwd=root, stdin=subprocess.DEVNULL,
                                capture_output=True, timeout=15)
        assert identity() == before
        if bool(result.returncode) != refuse:
            raise RuntimeError(f'Unexpected worker exit {result.returncode} for {mode}, {snapshot}.')
        return json.loads(result.stderr if refuse else result.stdout)

    dest = root/'destination'
    options = []
    if mode != 'manual':
        selection = run('select-profile', '--offer-import')
        if incomplete:
            assert 'importWarning' in selection and 'importOffer' not in selection
        else:
            offer = selection['importOffer']
            dest = Path(offer['destination'])
            assert dest.resolve().is_relative_to(root)
            options = ['--expect-offer', offer['token']]
    profile = ['--profile', dest]
    if incomplete:
        run(*profile, 'import-legacy', source, refuse=True)
        assert not dest.exists()
        return

    run('inspect-legacy', source)
    first = run(*profile, 'import-legacy', source, *options)
    assert not first['alreadyImported']
    receipt = first['importedProfile']
    active = dest/'active'
    database = active/'sync-state.db'
    assert receipt['configSha256'] == before['config.yaml'][1]
    assert set(receipt['stagedDatabase']) == {database.name}

    def check_active():
        # An immutable SQLite read must not silently bypass a journal or WAL.
        assert set(active.glob('sync-state.db*')) == {database}
        assert digest(database) == receipt['stagedDatabase'][database.name]['sha256']
        assert (active/'config.yaml').read_bytes() == (source/'config.yaml').read_bytes()
        assert rows(database) == expected
        for path in source.iterdir():
            assert not (active/path.name).exists() or not (active/path.name).samefile(path)

    def check_description(info):
        assert info['revision'] == before['config.yaml'][1] and info['hasApiKey']
        assert info['lastSuccessfulSync'] == clock

    check_active()
    check_description(run(*profile, 'describe'))
    for _ in range(2):
        again = run(*profile, 'import-legacy', source)
        assert again['alreadyImported'] and receipt == again['importedProfile']
        check_active()
        check_description(run(*profile, 'describe'))
    for flags in ((), ('--background',), ('--offer-import',)):
        assert run('select-profile', *flags)['path'] == str(dest)
    check_description(run('describe'))
    run('--profile', root/'second', 'import-legacy', source, refuse=True)
    assert not (root/'second').exists()
    check_active()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source', choices=ARCHIVES, help='Architecture of the signed .NET fixture')
    args = parser.parse_args()
    if not __debug__ or {name for _, name in socket.if_nameindex()} != {'lo'}:
        parser.error('Require Python assertions and an isolated network namespace.')
    archive = Path('/handover.zip')
    revision = WORKER.with_name('REVISION.txt').read_text('ascii').strip()
    if digest(WORKER) != WORKERS.get(revision) or digest(archive) != ARCHIVES[args.source]:
        parser.error('Unexpected worker or archived handover.')
    passed = []
    with zipfile.ZipFile(archive) as inputs:
        config, = [name for name in inputs.namelist() if name.endswith('/shipping-upload.yaml')]
        prefix = config.removesuffix('shipping-upload.yaml')
        report = json.loads(inputs.read(prefix+'result.json'))
        assert report['passed'] and report['configuredShippingUpload']['passed']
        for mode in ('default', 'custom', 'manual'):
            for snapshot in SNAPSHOTS:
                with tempfile.TemporaryDirectory(dir='/tmp') as tmp:
                    trial(Path(tmp), inputs, prefix, mode, snapshot)
            with tempfile.TemporaryDirectory(dir='/tmp') as tmp:
                trial(Path(tmp), inputs, prefix, mode, 'live-source', incomplete=True)
            passed.append(dict(mode=mode, imported=SNAPSHOTS, missingIndexRefused=True))
    print(json.dumps(dict(worker=WORKERS[revision], source=args.source, archive=ARCHIVES[args.source], passed=passed)))


if __name__ == '__main__':
    main()
