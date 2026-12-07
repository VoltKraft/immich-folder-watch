"""Read or set the creation time of a locally built, unsigned full Flatpak bundle."""
import hashlib


def bundle_time(path, ref, *, expected_commit=None, timestamp=None):
    # libostree's static-delta superblock has a big-endian uint64 followed by
    # the source and destination checksums and the complete destination commit.
    # Let GLib locate the fields: inline compressed parts precede the timestamp.
    from gi.repository import GLib

    layout = '(a{sv}tayay(a{sv}aya(say)sstayay)aya(uayttay)a(yaytt))'
    block = GLib.Variant.new_from_bytes(GLib.VariantType.new(layout),
                                        GLib.Bytes.new(path.read_bytes()), False)
    if not block.is_normal_form():
        raise ValueError('Expected an unsigned OSTree static delta in normal form')
    fields = [block.get_child_value(i) for i in range(block.n_children())]
    metadata, clock, source, target, commit = fields[:5]
    name = metadata.lookup_value('ref', GLib.VariantType.new('s'))
    if name is None or name.get_string() != ref or source.get_size() or target.get_size() != 32:
        raise ValueError('Expected a full Flatpak bundle for the selected application')
    checksum = target.get_data_as_bytes().get_data().hex()
    if (hashlib.sha256(commit.get_data_as_bytes().get_data()).hexdigest() != checksum
            or (expected_commit is not None and checksum != expected_commit)):
        raise ValueError('The destination OSTree commit differs from the expected object')
    original = int.from_bytes(clock.get_data_as_bytes().get_data(), 'big')
    if timestamp is not None and timestamp != original:
        fields[1] = GLib.Variant.new_from_bytes(GLib.VariantType.new('t'),
                                                GLib.Bytes.new(timestamp.to_bytes(8, 'big')), True)
        path.write_bytes(GLib.Variant.new_tuple(*fields).get_data_as_bytes().get_data())
    return checksum, original
