"""One reviewed change to the WiX 6.0.2 database generator in private build trees."""
from hashlib import sha256

GENERATOR = 'wix/WixToolset.Core.WindowsInstaller/Bind/GenerateDatabaseCommand.cs'
ORIGINAL = '1e464547404380f84b3083c89defc721953e05390461860ea5a8f95718289f30'
MODIFIED = '53d3398cb0d43bb597f7cdb1630f43ae87f15d2263e743ba36c4642ac9a21e01'
NOTICE = 'Immich Folder Watch private setup'


def variant(source):
    """Leave the upstream header and every validation constraint intact."""
    select = b'row[9] = columnDef.Description;'
    if source.count(select) != 1:
        raise ValueError('Review changed WiX generator')
    return source.replace(select, b'row[9] = null;')


def prepare(root):
    path = root / GENERATOR
    data = path.read_bytes()
    if sha256(data).hexdigest() != ORIGINAL:
        raise ValueError('Different WiX generator source')
    result = variant(data)
    if sha256(result).hexdigest() != MODIFIED:
        raise ValueError('Different WiX generator variant')
    path.write_bytes(result)
