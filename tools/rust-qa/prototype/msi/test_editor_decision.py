"""Portable controls for complete editor file decisions."""
import struct
import unittest

import editor_decision as decision


class EditorDecisionTests(unittest.TestCase):
    def test_explicit_exception_stays_distinct_from_unmodified_apache(self):
        terms = decision.grants('Apache-2.0 AND (Apache-2.0 WITH LLVM-exception)')
        self.assertEqual(terms, {'Apache-2.0', decision.LLVM})
        for expr in ('MIT OR Apache-2.0', 'NOASSERTION', 'NONE', '(MIT AND Zlib)', 'MIT WITH Foo', ''):
            with self.subTest(expr=expr), self.assertRaises(ValueError):
                decision.grants(expr)

    def test_uncertain_power_code_cannot_supply_its_own_grant(self):
        conditional = {decision.PXFM: {'source': {'terms': 'MIT AND BSL-1.0 AND Zlib'}}}
        active = {'program': [decision.PROJECT], 'provider': ['MIT AND BSL-1.0'], 'second': ['Zlib']}
        terms, _, origins = decision.conclude(active, {}, {}, conditional, [])
        self.assertIn('BSL-1.0', terms)
        self.assertEqual(origins['Zlib'], ['second'])
        for name in ('provider', 'second'):
            reduced = {k: v for k, v in active.items() if k != name}
            with self.subTest(name=name), self.assertRaisesRegex(ValueError, 'Uncovered pxfm'):
                decision.conclude(reduced, {}, {}, conditional, [])

    def test_only_exact_package_and_term_are_excluded(self):
        confirmed = {'program': [decision.PROJECT], 'a': ['MIT']}
        indirect = {decision.PXFM: {'source': {'terms': 'MIT'}}}
        name = 'eframe v0.37.0'
        decisions = {name: {'terms': 'MIT AND CC-BY-SA-4.0'}}
        _, excluded, _ = decision.conclude(confirmed, [name], decisions, indirect, [])
        self.assertEqual(excluded, {name: 'CC-BY-SA-4.0'})
        with self.assertRaisesRegex(ValueError, 'Unsupported direct'):
            decision.conclude(confirmed, ['another'], {'another': decisions[name]}, indirect, [])
        decisions[name]['terms'] += ' AND ISC'
        with self.assertRaisesRegex(ValueError, 'Unsupported direct'):
            decision.conclude(confirmed, [name], decisions, indirect, [])
        with self.assertRaisesRegex(ValueError, 'Changed host-only'):
            decision.conclude(confirmed, [], decisions, indirect, [name])

    def test_x64_cubic_requires_both_relative_constants_and_multiplications(self):
        body = bytes.fromhex('f30f5805') + struct.pack('<i', 120) + bytes.fromhex('0f28c8 f30f59c8 f30f59c1')
        body += bytes.fromhex('f30f5805') + struct.pack('<i', 105) + b'\xc3'
        constants = struct.pack('<ff', -1, 1)
        self.assertEqual(decision.cubic('x64', body, 0, constants, 128, 0), decision.digest(body))
        for pos in (4, 13, 17, 23, 27):
            changed = bytearray(body)
            changed[pos] ^= 1
            with self.subTest(pos=pos), self.assertRaises(ValueError):
                decision.cubic('x64', changed, 0, constants, 128, 0)
        with self.assertRaisesRegex(ValueError, 'addend'):
            decision.cubic('x64', body, 0, constants[4:]*2, 128, 0)

    def test_arm_cubic_rejects_replaced_instruction(self):
        code = bytes.fromhex('01103e1e 0028211e 0108201e 0008211e 01102e1e 0028211e c0035fd6')
        self.assertEqual(decision.cubic('arm64', code, 0, b'', 0, 0), decision.digest(code))
        with self.assertRaisesRegex(ValueError, 'ARM64 cubic'):
            decision.cubic('arm64', code[:12]+code[8:12]+code[16:], 0, b'', 0, 0)

    def test_matching_runtime_files_cannot_obscure_unassigned_link_input(self):
        names = [f'lib{n}.rlib' for n in range(119)]
        contributors = {'cargo': {n: dict(library=n) for n in names},
                        'otherInputs': {f'immich_folder_watch.{i}.o': 1 for i in range(17)}}
        runtime = {str(n): dict(archive=f'libcore{n}.rlib', sha256='digest') for n in range(20)}
        program = {'rustRuntime': {'libraries': runtime}}
        names.extend(contributors['otherInputs'])
        names.extend(r['archive'] for r in runtime.values())
        names.extend(['crt2.o', 'crtbegin.o', 'crtend.o', 'symbols.o', 'libclang_rt.builtins-x86_64.a'])
        imports = ('advapi32 bcrypt dbghelp gdi32 kernel32 ntdll ole32 shell32 '
                   'synchronization user32 userenv windows.0.52.0 ws2_32')
        names.extend('lib' + k + '.a' for k in imports.split())
        native = {'libmingw32.a': 12, 'libmingwex.a': 12, 'libmsvcrt.a': 9, 'libunwind.a': 5}
        objects = [dict(library=lib) for lib, count in native.items() for _ in range(count)]
        objects.append(dict(library=None, object='crt2.o'))
        names.extend(native)
        link = {'inputs': {n: 'digest' for n in names}, 'objects': objects}
        self.assertEqual(len(decision.link_inputs('x64', link, contributors, program)['groups']['runtime']), 20)
        link['inputs']['extra.o'] = 'digest'
        with self.assertRaisesRegex(ValueError, 'Unassigned'):
            decision.link_inputs('x64', link, contributors, program)
