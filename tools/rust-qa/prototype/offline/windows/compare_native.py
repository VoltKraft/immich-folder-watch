"""Compare the PE files returned by the offline guest with the original portable ZIP."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import re
import struct
from zipfile import ZipFile

from guest_vm import PORTABLE_SHA, PROGRAMS, REFERENCE_SHA, REV, SHA, read


def digest(data):
    return hashlib.sha256(data).hexdigest()


def sections(data):
    pe, = struct.unpack_from('<I', data, 60)
    if data[:2] != b'MZ' or data[pe:pe+4] != b'PE\0\0':
        raise ValueError('Expected the original AMD64 PE format')
    arch, count, timestamp = struct.unpack_from('<HHI', data, pe+4)
    optional, = struct.unpack_from('<H', data, pe+20)
    if arch != 0x8664 or timestamp or struct.unpack_from('<H', data, pe+24)[0] != 0x20b:
        raise ValueError('Expected a timestamp-free AMD64 PE32+')
    first = pe+24+optional
    result = {}
    for pos in range(first, first+40*count, 40):
        name = data[pos:pos+8].rstrip(b'\0').decode('ascii')
        virtual_size, address, raw_size, offset = struct.unpack_from('<4I', data, pos+8)
        if name in result or offset+raw_size > len(data):
            raise ValueError('Invalid PE section')
        result[name] = (address, virtual_size, data[offset:offset+raw_size])
    return result


def code_ranges(table):
    text_rva, _, text = table['.text']
    _, length, pdata = table['.pdata']
    spans = {}
    # AMD64 .pdata describes exception-handling ranges, not source-level functions.
    for start, end, _ in struct.iter_unpack('<3I', pdata[:length]):
        if not text_rva <= start < end <= text_rva+len(text) or start in spans:
            raise ValueError('Unexpected .pdata entry for the original x64 program')
        spans[start] = text[start-text_rva:end-text_rva]
    return spans


def compare_pe(old, new):
    before, after = sections(old), sections(new)
    if before.keys() != after.keys():
        raise ValueError('The PE section names differ')
    table = {}
    for name in before:
        a, n, original = before[name]
        b, m, rebuilt = after[name]
        table[name] = dict(originalRva=a, actualRva=b, originalVirtualBytes=n, actualVirtualBytes=m,
                           originalRawSha256=digest(original), actualRawSha256=digest(rebuilt))
    old_ranges, new_ranges = code_ranges(before), code_ranges(after)
    old_bytes, new_bytes = Counter(old_ranges.values()), Counter(new_ranges.values())
    old_sizes, new_sizes = Counter(map(len, old_ranges.values())), Counter(map(len, new_ranges.values()))
    unique = {body:rva for rva, body in old_ranges.items() if old_bytes[body] == new_bytes[body] == 1}
    moved = sum(body in unique and rva != unique[body] for rva, body in new_ranges.items())
    paths = rb'(?:/ifw/(?:source|cargo-target|gui-vendor)|/rustc/[0-9a-f]{40})[a-zA-Z0-9_\\./-]*?\.rs'
    original_paths, new_paths = (set(re.findall(paths, x)) for x in (old, new))
    return dict(originalSha256=digest(old), actualSha256=digest(new), identical=old==new,
                originalBytes=len(old), actualBytes=len(new), sections=table,
                pdataRanges=dict(original=len(old_ranges), actual=len(new_ranges),
                    matchingLengthCount=sum((old_sizes & new_sizes).values()),
                    identicalByteCount=sum((old_bytes & new_bytes).values()),
                    uniqueIdenticalAtDifferentRvas=moved),
                remappedRustSourcePathStrings=dict(original=len(original_paths), actual=len(new_paths),
                    onlyOriginal=sorted(p.decode() for p in original_paths-new_paths),
                    onlyActual=sorted(p.decode() for p in new_paths-original_paths)))


def compare(guest, archive, reference):
    returned = guest/'returned'
    if SHA(reference) != REFERENCE_SHA or SHA(archive) != PORTABLE_SHA:
        raise ValueError('Unexpected original package or reference receipt')
    original = read(reference)
    report = read(returned/'guest.json')
    serial = [json.loads(line[len('IFW-COLD FINISHED '):]) for line in (guest/'serial.log').read_text(errors='replace').splitlines()
              if line.startswith('IFW-COLD FINISHED ')]
    actor = read(guest/'standard-account.json')
    if (serial != [report] or report['actor'] != actor or actor['administrator'] is not False
            or actor['token'] != (returned/'BOUND.ID').read_text()):
        raise ValueError('Standard user, serial report or output volume differs')
    for filename, sha in report['files'].items():
        if filename != Path(filename).name or SHA(returned/filename) != sha:
            raise ValueError('Returned file differs from its guest report')
    programs = {}
    images = read(returned/'pe.json')
    with ZipFile(archive) as source:
        for role, name in PROGRAMS.items():
            previous = source.read('immich-folder-watch-windows-x64/'+name)
            binary = (returned/(role+'.exe')).read_bytes()
            facts = compare_pe(previous, binary)
            if (facts['originalSha256'] != original['entries'][name] or
                    images[role] != dict(expected=facts['originalSha256'], actual=facts['actualSha256'], identical=facts['identical'])):
                raise ValueError('Independent comparison differs from the original or the native report')
            previous_receipt = json.loads(source.read('immich-folder-watch-windows-x64/'+name[:-4]+'-compiler.json'))
            fresh_receipt = read(returned/(role+'.json'))
            facts['differentCompilerFields'] = sorted(k for k in previous_receipt.keys() | fresh_receipt.keys()
                                                      if previous_receipt.get(k) != fresh_receipt.get(k))
            programs[role] = facts
    lifecycle = read(guest/'encrypted-disk.json')
    shutdown = read(guest/'shutdown.json')
    if (not lifecycle['keyDestroyed'] or not lifecycle['removed'] or shutdown['exitCode'] or
            not any(e.get('guest') is True and e.get('reason') == 'guest-shutdown' for e in shutdown['events'])):
        raise ValueError('Closed guest and disposable storage cleanup were not confirmed')
    return dict(revision=REV, originalPackageSha256=PORTABLE_SHA, guestBuildExitCode=report['exitCode'],
                allPEsIdentical=all(r['identical'] for r in programs.values()), programs=programs,
                guestEvidence=dict(standardAccount=actor['username'], session=actor['session'], osBuild=actor['build'],
                                   sourcesSha256=SHA(returned/'sources.json'), peComparisonSha256=SHA(returned/'pe.json'),
                                   toolSmokeSha256=SHA(returned/'smoke.json'), guestShutdown=shutdown,
                                   removedDisk=lifecycle['removed'], destroyedKey=lifecycle['keyDestroyed']))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('guest', type=Path)
    parser.add_argument('original_zip', type=Path)
    parser.add_argument('reference', type=Path)
    args = parser.parse_args()
    print(json.dumps(compare(args.guest, args.original_zip, args.reference), indent=2))
