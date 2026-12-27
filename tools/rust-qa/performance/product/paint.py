"""Private Flatpak paint launches only. Calibration is independent of XDamage."""
from pathlib import Path


LIBRARIES = {
    'AvaloniaFrameProbe.dll': 'd2f6430e3c489aaa88e502fd82cfcfc29c8640ebf05f5a7279560fef3d789080',
    'libvulkan.so.1': 'f04d5de0a16fac548c16eb9f9a0055c0d56ed10eb1ee5cf5a8d2d6bd54237d23',
}
LOADER = '/usr/lib/x86_64-linux-gnu/libvulkan.so.1'
LOADER_SHA = '001e26f6323dfb4a819830eef820619e9ea640506563ad82e786a3b5a14b5edc'
PROBES = Path('/tmp/home/rw02-probes')


def command(ordinary, rust):
    # Exec replaces the transient shell with the deployed GUI. Opening the
    # descriptor here avoids relying on Flatpak to forward an outer FD.
    prefix = 'set -eu; exec 9>"$XDG_CACHE_HOME/ifw-frames"; export IFW_QA_RENDER_FD=9; '
    activate = (f'export LD_LIBRARY_PATH="{PROBES}${{LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}}"; ' if rust else
                f'export DOTNET_STARTUP_HOOKS={PROBES}/AvaloniaFrameProbe.dll; ')
    return [*ordinary[:-1], '--filesystem='+str(PROBES)+':ro', '--command=sh', ordinary[-1],
            '-c', prefix+activate+'exec /app/bin/immich-folder-watch']


class Frames:
    def __init__(self, cache):
        cache.mkdir(parents=True, exist_ok=True)
        self.path = cache/'ifw-frames'
        self.path.touch(mode=0o600, exist_ok=False)
        self.ready = False
        self.total = 0

    def read(self):
        with self.path.open('rb') as stream:
            stream.seek(self.total + int(self.ready))
            data = stream.read()
            if stream.tell() > self.path.stat().st_size:
                raise RuntimeError('Truncated render evidence')
        if not self.ready and data.startswith(b'R'):
            self.ready = True
            data = data[1:]
        if data and (not self.ready or data.count(b'F') != len(data)):
            raise RuntimeError('Invalid or repeated render counter attachment')
        self.total += len(data)
        return self.total


def measurement(shown, hidden, initial, fresh, damage):
    def passes(interval):
        return {key: interval[key] for key in ('seconds', 'render_passes', 'render_passes_per_second')}

    return dict(shown=passes(shown), hidden=passes(hidden), initialPasses=initial,
                show_control_render_passes=fresh, show_control_damage_rectangles=damage)


def validate(row, seconds):
    controls = ('initialPasses', 'show_control_render_passes', 'show_control_damage_rectangles')
    if not all(type(row.get(key)) is int and row[key] > 0 for key in controls):
        raise ValueError('Missing initial render or independent reopen controls')
    minimum = row['initialPasses'] + row['show_control_render_passes']
    for state in ('shown', 'hidden'):
        sample = row[state]
        duration, count = sample['seconds'], sample['render_passes']
        if not (seconds <= duration and type(count) is int and count >= 0):
            raise ValueError('Invalid paint interval')
        # session.observe rounds elapsed seconds to 4 places and the rate
        # to 3. Require compatibility with the actual number of frames.
        rate = sample['render_passes_per_second']
        if not (count/(duration+.00005)-.0005 <= rate <= count/(duration-.00005)+.0005):
            raise ValueError('Render rate does not match the recorded count')
        minimum += count
    if row.get('totalPasses', 0) < minimum:
        raise ValueError('Incomplete render trace')
