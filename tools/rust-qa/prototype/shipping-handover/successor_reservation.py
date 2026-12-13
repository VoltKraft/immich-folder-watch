"""Reconcile the additional predecessor file with the worker and both import receipts."""
import hashlib
import json


NAME = 'pending-successor-v1.json'

# Only archived controls and earlier candidate workers predate the root
# reservation. An absent observation must never classify an unknown worker.
PRE_RESERVATION = {
    # Windows x64 repeat-import and guided-repeat trials
    '908439c4c37095fee2f6bb4744def9d30b649338f49b0425bb72ffe1d61c3854',  # cbf4e116
    'ac095bdf1fcecec12d0ed1a098d1284d1b926497a123a88f3c3b942b7d9f6a54',  # f9f89daa
    '8d7729c04309ac289e354e0e0addcf272e35d57ae00373401f6844af2f591b55',  # 5b4bdbea
    '6b1772cc81f9ca8099348a84593d9562226b5e36ee32d2b0273d15763b4dc577',  # c7e85051
    '5548da4d4333f81164fa34c2b41f76d4ede63c3294f9e36aaaf813bb4c5b4d9e',  # 87319f0b
    '2288c28bfb121a5b0b925b366b080921737f4766d39893723292625e9448c50e',  # 76d04ef1
    '62cc39e192dd2e36dfd299a07bf9aa1c30ffe9310ffda53916f5a9970866c768',  # 182d21a4
    '3c90202e48d0ea92eb3106f92ed33da851a048eb898e8ee4a978ce927fb1ea7d',  # a531bdfd, bfeb00c3
    '1e1b0f13811b73059aed0e86ee6b1565a136a5a6d7aa45b3c2e3c9ee390587ca',  # 485cd259
    'fcb34de1b3af3a631a9331be7da32afb0201e4037e5bc7ce829fa7647e25542f',  # 448d53b9
    '7387784d40167814485854a4c1fe58df69a53e635479b27e9f2159ca7556ba17',  # 08551812
    # Linux x64
    'ea5012aee07bcfe39b30edd3cf6d0ae4fa4da33da03a78f2f312cc3691f3bd4f',  # 9c6c81e
    'd2f515d03a2753813f581d16e35ee660617caf9907807a3457972ff915a3c07b',  # 182d21a4
    'b2b7eefa4f9e7153d47b2a89bfcaec15111d972e50efc0b4db7620ff80b6b904',  # a531bdfd
    '089f5e30fd4f458cbabd086f41a0a2d17e684c139521d0aa28e5081c45873e0c',  # bfeb00c3
    '78ed52ef16af6668593a064aa8984705730d35b7030c3508728efce3a5d8e46b',  # 485cd259
    'e481c4cf268cc248d70ac3526bdba284325ba65fc652ecd1b5fe4d244653e9ff',  # 448d53b9
    'b9b0a87dcdb5ed0105218456613f26eeb55808f1c3882104f304892722d033e1',  # 08551812
}


def verify_reservation(files, worker_sha256, prior, successor, previous=None):
    """Remove only an authenticated addition before comparing the full retained tree."""
    if worker_sha256 in PRE_RESERVATION:
        assert NAME not in files
        return None
    assert NAME in files, 'Missing successor reservation in the previous profile'
    file_id, digest = files[NAME]
    assert file_id > 0
    active = prior.get('activeId')
    if previous is not None:
        # Both synthetic profiles keep active on the root volume. The old
        # WPF rollback fixture can lack activeId in its original Rust claim.
        inode = (previous / 'active').stat().st_ino
        observed = prior['destinationId'][:8] + list(inode.to_bytes(16, 'big'))
        assert inode > 0 and (active is None or active == observed)
        active = observed
    assert isinstance(active, list) and len(active) == 24 and any(active[8:])
    assert all(type(b) is int and 0 <= b <= 255 for b in active)
    # serde_json::Value uses sorted keys and compact UTF-8. Reconstruct the
    # exact bytes on the host as well, using only the two independent claims.
    expected = json.dumps({'activeId': active, 'successor': successor},
                          ensure_ascii=False, sort_keys=True, separators=(',', ':')).encode('utf-8')
    assert hashlib.sha256(expected).hexdigest() == digest
    del files[NAME]
    return digest
