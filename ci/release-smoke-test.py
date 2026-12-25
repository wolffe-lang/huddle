#!/usr/bin/env python3
"""The clean archive byte checks reject each independently wrong result."""
import os
import pathlib
import runpy
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

ROOT = pathlib.Path(__file__).resolve().parents[1]
PAYLOAD = b'Archive roundtrip fixture.\nA second line.\n'


class FakeProduct:
    def __init__(self, fault=None):
        self.fault = fault
        self.calls = []

    def __call__(self, argv, cwd, env):
        self.calls.append((list(argv), pathlib.Path(cwd), dict(env)))
        name = pathlib.Path(argv[0]).name
        args = argv[1:]
        operand = pathlib.Path(args[-1])
        if name == 'huddle' and args[:2] == ['-n', '-k']:
            if self.fault != 'missing-compressed':
                pathlib.Path(str(operand) + '.gz').write_bytes(b'fixture-member')
            if self.fault == 'changed-input':
                operand.write_bytes(b'wrong input')
            return b''
        if name == 'huddle' and args[0] == '-t':
            if self.fault == 'test-failed':
                raise subprocess.CalledProcessError(1, argv, stderr=b'bad member')
            return b''
        if name == 'huddle' and args[:2] == ['-d', '-c']:
            return b'wrong decoded bytes' if self.fault == 'bad-stdout' else PAYLOAD
        if name == 'huddle' and args[:2] == ['-d', '-k']:
            if self.fault != 'missing-inplace':
                operand.with_suffix('').write_bytes(b'wrong' if self.fault == 'bad-inplace' else PAYLOAD)
            if self.fault == 'dropped-member':
                operand.unlink()
            return b''
        if name == 'gzip' and args[:2] == ['-n', '-c']:
            return b'' if self.fault == 'empty-alias-member' else b'alias-member'
        if name in ('gunzip', 'zcat'):
            return b'wrong alias bytes' if self.fault == name else PAYLOAD
        raise AssertionError('unexpected archived command: %r' % argv)


class Roundtrip(unittest.TestCase):
    def setUp(self):
        target = ROOT / 'target'
        target.mkdir(exist_ok=True)
        self.tmp = tempfile.TemporaryDirectory(prefix='archive-test-', dir=target)
        self.addCleanup(self.tmp.cleanup)
        self.root = pathlib.Path(self.tmp.name)
        self.archive = self.root / 'archive'
        self.archive.mkdir()
        (self.archive / 'huddle').write_bytes(b'not executed by the fake runner')
        (self.archive / 'LICENSE-TRAINING-DATA').write_bytes(PAYLOAD)
        self.work = self.root / 'scratch'
        self.work.mkdir()

    def exercise(self, fault=None):
        product = FakeProduct(fault)
        MODULE['exercise'](self.archive, self.work, runner=product)
        return product

    def test_correct_archive_roundtrips_and_names(self):
        product = self.exercise()
        self.assertEqual([pathlib.Path(c[0][0]).name for c in product.calls],
                         ['huddle', 'huddle', 'huddle', 'huddle', 'gzip', 'gunzip', 'zcat'])
        self.assertEqual((self.archive / 'LICENSE-TRAINING-DATA').read_bytes(), PAYLOAD)
        self.assertEqual(sorted(p.name for p in self.archive.iterdir()), ['LICENSE-TRAINING-DATA', 'huddle'])
        for argv, cwd, env in product.calls:
            binary = pathlib.Path(argv[0])
            self.assertEqual(binary.resolve(), (self.archive / 'huddle').resolve())
            self.assertTrue(cwd.is_relative_to(self.work))
            self.assertTrue(pathlib.Path(env['HOME']).is_relative_to(self.work))
            self.assertEqual(env['SHELL'], '/bin/sh')
            self.assertFalse({'GH_TOKEN', 'GITHUB_TOKEN'} & env.keys())

    def test_the_archive_holds_exactly_its_files(self):
        shipped = ('huddle', 'LICENSE', 'LICENSE-TRAINING-DATA', 'README.md', 'CHANGELOG.md', 'wolf-toolchain.toml',
                   'BUILD.json', 'THIRD-PARTY-NOTICES')
        for name in shipped:
            (self.archive / name).write_bytes(b'x')
        MODULE['exact_files'](self.archive)
        for name in shipped:
            (self.archive / name).unlink()
            with self.assertRaisesRegex(ValueError, 'archive file set differs: lacks ' + name):
                MODULE['exact_files'](self.archive)
            (self.archive / name).write_bytes(b'x')
        (self.archive / 'stranger').write_bytes(b'x')
        with self.assertRaisesRegex(ValueError, 'archive file set differs: also holds stranger'):
            MODULE['exact_files'](self.archive)

    def test_tokens_removed(self):
        with mock.patch.dict(os.environ, {'GH_TOKEN': 'not-a-real-token', 'GITHUB_TOKEN': 'not-a-real-token'}):
            self.exercise()

    def test_missing_compressed_member_is_red(self):
        with self.assertRaisesRegex(ValueError, 'compressed member missing'):
            self.exercise('missing-compressed')

    def test_changed_input_is_red(self):
        with self.assertRaisesRegex(ValueError, 'compression kept the input'):
            self.exercise('changed-input')

    def test_failed_integrity_check_is_red(self):
        with self.assertRaises(subprocess.CalledProcessError):
            self.exercise('test-failed')

    def test_wrong_stdout_bytes_are_red(self):
        with self.assertRaisesRegex(ValueError, 'huddle stdout roundtrip'):
            self.exercise('bad-stdout')

    def test_missing_inplace_output_is_red(self):
        with self.assertRaisesRegex(ValueError, 'in-place decompression output missing'):
            self.exercise('missing-inplace')

    def test_wrong_inplace_bytes_are_red(self):
        with self.assertRaisesRegex(ValueError, 'in-place decompression bytes'):
            self.exercise('bad-inplace')

    def test_kept_member_is_required(self):
        with self.assertRaisesRegex(ValueError, 'decompression kept the member'):
            self.exercise('dropped-member')

    def test_alias_compression_cannot_be_empty(self):
        with self.assertRaisesRegex(ValueError, 'alias compression output'):
            self.exercise('empty-alias-member')

    def test_gunzip_bytes_are_checked(self):
        with self.assertRaisesRegex(ValueError, 'gunzip stdout roundtrip'):
            self.exercise('gunzip')

    def test_zcat_bytes_are_checked(self):
        with self.assertRaisesRegex(ValueError, 'zcat stdout roundtrip'):
            self.exercise('zcat')


if __name__ == '__main__':
    try:
        MODULE = runpy.run_path(str(ROOT / 'tools/release-smoke'))
    except OSError as error:
        print('FAIL release-roundtrip-self-test: ' + str(error))
        raise SystemExit(1)
    result = unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(Roundtrip))
    print(('PASS' if result.wasSuccessful() else 'FAIL') + ' release-roundtrip-self-test')
    raise SystemExit(0 if result.wasSuccessful() else 1)
