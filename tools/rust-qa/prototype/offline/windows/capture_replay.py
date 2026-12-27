"""Run the verified 6dc70469 native Windows replay with one COFF capture per Cargo product."""
import argparse
import json
import os
from pathlib import Path
import runpy

from coff_inputs import index, sha


KIT_MANIFEST = 'acae34d5783ca279c5c5ed2865e28895ed7dee4e9dbd583b93e78c7f4e4b89dc'
REVISION = '6dc70469977e364a35faf196b97430897ff9f048'


def capture(kit, work):
    if os.name != 'nt' or os.environ.get('PROCESSOR_ARCHITECTURE', '').upper() != 'AMD64':
        raise ValueError('Run the capture as a native Windows x64 process')
    if work.is_relative_to(kit) or sha(kit/'kit.json') != KIT_MANIFEST:
        raise ValueError('Expected the verified Windows source kit and a separate fresh build directory')
    binding = json.loads((kit/'kit.json').read_bytes())
    if binding['revision'] != REVISION or sha(kit/'replay.py') != binding['files']['replay.py']:
        raise ValueError('Unexpected Windows replay recipe or revision')
    replay = runpy.run_path(str(kit/'replay.py'))
    manifest = replay['check_kit'](kit)
    work.mkdir(parents=True, exist_ok=False)
    root, worker_env, gui_env, sources = replay['prepare'](kit,work,manifest)
    (work/'sources.json').write_text(json.dumps(sources,indent=2)+'\n',encoding='utf-8')
    directory = work/'link-inputs'
    directory.mkdir()
    # The worker is linked after the starter; the editor has its own environment.
    # A subsequent byte-identical relink prevents accepting a host tool or a stale starter capture.
    def environment(base, role):
        return {**base, 'CARGO_BUILD_JOBS':'1', 'CARGO_INCREMENTAL':'0',
                'LLD_REPRODUCE':str(directory/(role+'.tar'))}
    pe = replay['native'](root,work,environment(worker_env,'worker'),environment(gui_env,'desktop'),sources)
    (work/'pe-comparison.json').write_text(json.dumps(pe,indent=2)+'\n',encoding='utf-8')
    from prototype import windows_codegen  # Loaded from the authenticated restored Git revision by replay.
    _, facts, _, linker = windows_codegen.release(worker_env)
    for role, name in [('worker','immich-folder-watch-worker.exe'),('desktop','immich-folder-watch.exe')]:
        record = index(directory/(role+'.tar'),work/'programs'/name,linker,facts['linkerSha256'],directory/role)
        if record['imageSha256'] != pe[role]['actual']:
            raise ValueError('Captured PE differs from the native compiler receipt')
    return pe


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('kit',type=Path)
    parser.add_argument('work',type=Path)
    args = parser.parse_args()
    print(json.dumps(capture(args.kit.resolve(),args.work.resolve()),indent=2))
