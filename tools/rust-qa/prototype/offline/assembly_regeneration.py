"""Reproduce only ring's twelve authenticated x86-64 ELF assembly sources offline."""
import argparse
from contextlib import ExitStack
import json
import os
from pathlib import Path
import re
import subprocess
import sys

search = sys.path[:]
try:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import native_provenance as provenance
    from native_provenance import require, sha
finally:
    sys.path[:] = search

VERSION = '0.17.14'
CRATE = 'a4689e6c2294d81e88dc6261c768b63bc4fcdb852be6d1352498b114f61383b7'
XLATE = provenance.XLATE
# Use individual runtime files. Never expose a host directory, the original
# archive, the expected text or the rest of the checkout to the generators.
FEDORA_45 = ('/usr/bin/perl', '/bin/sh', '/usr/share/perl5/strict.pm', '/usr/share/perl5/integer.pm',
           '/usr/share/perl5/warnings.pm',
           '/lib64/ld-linux-x86-64.so.2', '/lib64/libperl.so.5.44', '/lib64/libc.so.6',
           '/lib64/libm.so.6', '/lib64/libcrypt.so.2', '/lib64/libtinfo.so.6')

DEBIAN_13 = ('/usr/bin/perl', '/bin/sh', '/usr/lib/x86_64-linux-gnu/perl-base/strict.pm',
             '/usr/lib/x86_64-linux-gnu/perl-base/integer.pm', '/usr/lib/x86_64-linux-gnu/perl-base/warnings.pm',
             '/lib64/ld-linux-x86-64.so.2', '/lib/x86_64-linux-gnu/libc.so.6',
             '/lib/x86_64-linux-gnu/libm.so.6', '/lib/x86_64-linux-gnu/libcrypt.so.1')


def runtime_files(profile):
    if profile == 'fedora-45':
        return FEDORA_45
    if profile == 'debian-13':
        return DEBIAN_13
    raise ValueError('Unknown assembly runtime')


RUNTIME = runtime_files(os.environ.get('IFW_ASSEMBLY_RUNTIME', 'fedora-45'))

# Run only this trusted check between unshare and bwrap. The new network
# namespace needs no configured interface, including loopback.
CHECK_NET = """
import os, resource, sys
if os.readlink('/proc/self/ns/net') == sys.argv[1] or os.geteuid() == 0:
    raise SystemExit('Require a fresh unprivileged network namespace')
resource.setrlimit(resource.RLIMIT_CPU, (5, 5))
resource.setrlimit(resource.RLIMIT_AS, (256 << 20, 256 << 20))
resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
os.execv('/usr/bin/bwrap', sys.argv[2:])
"""

# Print the file the generator produced, preserving every byte.
RUN = r'''
use strict;
die "unexpected host paths" if grep { -e $_ } qw(/home /root /proc /sys /etc /run /tmp);
die "writable root" if open(my $check, ">", "/write-check");
die "expected read-only root" unless $! == 30; # Linux x64 EROFS
my ($source, $dest) = @ARGV;
die "pre-existing output" if -e $dest;
system {"/usr/bin/perl"} "/usr/bin/perl", $source, "elf", $dest;
die "generator failed" if $? != 0;
die "bad output" unless -f $dest && !-l $dest && -s $dest;
open(my $input, "<", $dest) or die "missing output";
binmode $input;
binmode STDOUT;
while (read($input, my $buffer, 65536)) { print $buffer or die "cannot return output"; }
close($input) or die "close failed";
'''


def command(network, generator, output, descriptors):
    require(re.fullmatch(r'crypto/(?:[a-z0-9_]+/)+asm/[A-Za-z0-9_-]+\.pl', generator)
            and re.fullmatch(r'pregenerated/[A-Za-z0-9_-]+-elf\.S', output)
            and set(descriptors) == {generator, XLATE}, 'Unexpected isolated source inputs')
    cmd = ['/usr/bin/unshare', '--user', '--map-current-user', '--net', '--',
           '/usr/bin/python3', '-ISB', '-c', CHECK_NET, network,
           '/usr/bin/bwrap', '--unshare-user', '--disable-userns', '--assert-userns-disabled',
           '--unshare-pid', '--unshare-ipc', '--unshare-uts', '--die-with-parent', '--new-session',
           '--cap-drop', 'ALL', '--clearenv', '--setenv', 'PATH', '/usr/bin:/bin', '--setenv', 'LC_ALL', 'C']
    for path in RUNTIME:
        cmd.extend(['--ro-bind', path, path])
    for path, fd in descriptors.items():
        cmd.extend(['--ro-bind-data', str(fd), '/crate/' + path])
    return cmd + ['--dev-bind', '/dev/null', '/dev/null', '--size', str(2 << 20), '--tmpfs', '/crate/pregenerated',
                  '--chdir', '/crate', '--remount-ro', '/', '--',
                  '/usr/bin/perl', '-e', RUN, '/crate/' + generator, '/crate/' + output]


def generate(generator, output, files):
    network = os.readlink('/proc/self/ns/net')
    with ExitStack() as stack:
        descriptors = {}
        for path in (generator, XLATE):
            fd = os.memfd_create('ring-perlasm')
            stack.callback(os.close, fd)
            require(os.write(fd, files[path]) == len(files[path]), 'Incomplete private input')
            os.lseek(fd, 0, os.SEEK_SET)
            descriptors[path] = fd
        result = subprocess.run(command(network, generator, output, descriptors),
                                env={'PATH': '/usr/bin:/bin', 'LC_ALL': 'C'}, cwd='/',
                                stdin=subprocess.DEVNULL, capture_output=True, pass_fds=tuple(descriptors.values()),
                                timeout=15)
    require(result.returncode == 0 and not result.stderr,
            'Isolated generation failed for ' + output + ': ' + result.stderr[:300].decode('ascii', 'replace'))
    return result.stdout


def targets(files, members):
    selection = provenance.source_notices.ring_targets(files['build.rs'], files)[provenance.portable.TARGET]
    generated = selection['generatedFrom']
    selected = [m for m in members.values() if m['source']['path'].startswith('pregenerated/')]
    linked = {m['source']['path']: m for m in selected}
    require(generated.keys() == linked.keys() and len(selected) == len(generated) == 12
            and len(set(generated.values())) == 11,
            'Wrong generated assembly unit set')
    for output, generator in generated.items():
        member = linked[output]
        require(member['source']['sha256'] == sha(files[output]) and member['extracted'] is True
                and member['textBytes'] > 0 and member['textSections'] > 0
                and member['attributionPaths'] == [generator, XLATE], 'Wrong retained assembly ' + output)
    return generated, linked


def compare(files, members):
    generated, linked = targets(files, members)
    result = {}
    for output, generator in sorted(generated.items()):
        raw = generate(generator, output, files)
        require(raw == files[output], 'Different regenerated assembly ' + output)
        observed = linked[output]
        result[output] = dict(generator=generator, generatorSha256=sha(files[generator]),
                              sha256=sha(raw), bytes=len(raw), objectSha256=observed['objectSha256'],
                              textBytes=observed['textBytes'], textSections=observed['textSections'])
    return result


def verify(archives, revision, link_archive, link_sha256):
    receipt = provenance.verify(archives, revision, link_archive, link_sha256)
    package = receipt['packages'][provenance.RING]
    require(package['crateSha256'] == CRATE and package['packageId'] == f'{provenance.REGISTRY}#ring@{VERSION}',
            'Review changed ring version before running generators')
    sums = provenance.portable.members(provenance.authenticated(link_archive, link_sha256, 1 << 20))['SHA256SUMS']
    crates, kit = provenance.source_archives(archives, revision, sums, {'ring': dict(version=VERSION, checksum=CRATE)})
    require(kit == receipt['sourceKit'], 'Changed source kit')
    files = provenance.unpack(crates['ring'], 'ring-' + VERSION)
    members = package['libraries'][provenance.CORE]['members']
    tools = {path: sha(Path(path).read_bytes()) for path in (*RUNTIME, '/usr/bin/unshare', '/usr/bin/bwrap')}
    return dict(revision=revision, target=receipt['target'], workerSha256=receipt['workerSha256'],
                linkArchiveSha256=link_sha256, sourceKit=kit, crateSha256=CRATE, buildScriptSha256=sha(files['build.rs']),
                translatorSha256=sha(files[XLATE]), runtime=tools, outputs=compare(files, members))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--revision', choices=provenance.portable.PINS['OUTPUTS'], required=True)
    parser.add_argument('--link-archive', type=Path, required=True)
    parser.add_argument('--link-sha256', required=True)
    parser.add_argument('archives', type=Path)
    args = parser.parse_args()
    print(json.dumps(verify(args.archives, args.revision, args.link_archive, args.link_sha256), indent=2, sort_keys=True))
