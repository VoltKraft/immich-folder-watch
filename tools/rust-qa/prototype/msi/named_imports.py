"""Link the portable starter and MSI action from one Rust object and named Windows imports."""
import hashlib
from pathlib import Path
import re
import subprocess
import tempfile

STARTER = 'Start-Immich-Folder-Watch.exe'
GUARD = 'process-guard.dll'
# Independent Linux Rust links of the two reviewed sources, see docs/rust/msi-operator-obligations.md.
IMAGES = {
    STARTER: {
        'x64': 'a127a2c0b5aba15f8ae0750ab5a6b1dbc04b574147aeaaf0901be00c652a29b7',
        'arm64': '26beb2d3699ce1afd084b5892c7817d3e4901110abb289c2b42414e065864824',
    },
    GUARD: {
        'x64': '89c249c0f7ae67db9c6d8d1ad84c306a115d2d69895a46e29a4b82e0f3483657',
        'arm64': '1b979007911649f233ae30d73dbdfc55afaf54906539c42f63b07735b1a534e4',
    },
}
LIBRARIES = {'kernel32.dll': 'KERNEL32.dll', 'user32.dll': 'USER32.dll', 'msi.dll': 'msi.dll'}
FLAGS = {STARTER: ['/entry:ifw_start', '/subsystem:windows'],
         GUARD: ['/dll', '/noentry', '/export:IfwObserveProcesses']}


def definitions(imports):
    """Emit only reviewed DLL spellings and plain function names, in stable order."""
    if not imports:
        raise ValueError('Missing named imports')
    result = {}
    for dll, names in sorted(imports.items()):
        if (dll not in LIBRARIES or not names or names != sorted(set(names))
                or any(not re.fullmatch('[a-zA-Z][a-zA-Z0-9_]*', name) for name in names)):
            raise ValueError('Unexpected named import definition')
        lines = ['LIBRARY ' + LIBRARIES[dll], 'EXPORTS', *(' ' + name for name in names)]
        result[dll] = ('\n'.join(lines) + '\n').encode('ascii')
    return result


def hashes(imports):
    """Receipt for the generated definition bytes, independent of temporary paths and architecture."""
    return {dll: hashlib.sha256(data).hexdigest() for dll, data in definitions(imports).items()}


def link(linker, arch, obj, image, source, imports, env):
    """Generate COFF libraries in a fresh directory. Only copy out the reviewed PE image."""
    if image.name not in IMAGES or arch not in IMAGES[image.name]:
        raise ValueError('Unexpected support program or architecture')
    # Both reviewed Rust files use simple, unaliased extern blocks.
    blocks = re.findall(r'#\[link\(name = "(\w+)"\)\]\s+unsafe extern "system" \{([^{}]+)\}',
                        source.read_text(encoding='utf-8'))
    names = {dll + '.dll': sorted(re.findall(r'\bfn (\w+)\(', body)) for dll, body in blocks}
    if not names or len(names) != len(blocks) or names != imports:
        raise ValueError('Rust extern declarations differ from the expected imports')
    environment = {key: value for key, value in env.items()
                   if key.upper() not in {'LIB', 'LIBPATH', 'LINK', '_LINK_'}}
    with tempfile.TemporaryDirectory(dir=obj.resolve().parent) as work:
        def run(*args):
            subprocess.run([str(linker), '-flavor', 'link', *args], cwd=work, env=environment, check=True)

        libraries = []
        for dll, data in definitions(names).items():
            spec, lib = dll + '.def', dll + '.lib'
            (Path(work) / spec).write_bytes(data)
            run('/lib', '/machine:' + arch, '/def:' + spec, '/out:' + lib)
            libraries.append(lib)
        run('/nologo', '/nodefaultlib', *FLAGS[image.name], '/machine:' + arch,
            '/dynamicbase', '/highentropyva', '/nxcompat', '/opt:ref', '/incremental:no',
            '/timestamp:0', '/debug:none', '/out:' + image.name, str(obj.resolve()), *libraries)
        data = (Path(work) / image.name).read_bytes()
        if hashlib.sha256(data).hexdigest() != IMAGES[image.name][arch]:
            raise ValueError('Recheck the named imports against the independent Linux build')
        image.write_bytes(data)
    return hashes(names)
