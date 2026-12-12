#!/usr/bin/env python3
"""The local oracle cache is bound to its source and installed bytes."""
import hashlib
import pathlib
import runpy
import tempfile
import unittest
from unittest.mock import patch

ROOT = pathlib.Path(__file__).resolve().parents[1]


class LocalOracle(unittest.TestCase):
    def setUp(self):
        self.m = runpy.run_path(str(ROOT / 'tools/fetch-local-oracle'))['verify'].__globals__
        self.tmp = tempfile.TemporaryDirectory(dir=ROOT / 'target')
        self.addCleanup(self.tmp.cleanup)
        self.stage = pathlib.Path(self.tmp.name)
        (self.stage / 'bin').mkdir()
        for name in ('gzip', 'gunzip', 'zcat'):
            (self.stage / 'bin' / name).write_bytes(name.encode())
        self.pin = {'sha256': 'a'*64, 'version_line': 'gzip 1.15', 'version': '1.15'}
        self.identity = dict(inputs=self.m['inputs'](self.stage, self.pin),
                             programs={name: self.m['digest'](self.stage / 'bin' / name)
                                       for name in ('gzip','gunzip','zcat')})

    def test_archive_checked_twice(self):
        with patch.dict(self.m, digest=lambda _: next(values)):
            values = iter(['expected', 'different'])
            with self.assertRaises(ValueError):
                self.m['check_archive'](pathlib.Path('unused'), 'expected')

    def test_cache_bytes_checked(self):
        with patch('subprocess.check_output', return_value='gzip 1.15\n'):
            self.m['verify'](self.stage, self.pin, self.identity)
            (self.stage / 'bin/gzip').write_bytes(b'different')
            with self.assertRaises(ValueError):
                self.m['verify'](self.stage, self.pin, self.identity)

    def test_source_pin_change_refuses_cache(self):
        self.pin['sha256'] = 'b'*64
        with self.assertRaises(ValueError):
            self.m['verify'](self.stage, self.pin, self.identity)

    def test_wrong_version_refuses_cache(self):
        with patch('subprocess.check_output', return_value='gzip 1.12\n'), self.assertRaises(ValueError):
            self.m['verify'](self.stage, self.pin, self.identity)


if __name__ == '__main__':
    (ROOT / 'target').mkdir(exist_ok=True)
    result = unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(LocalOracle))
    print(('PASS' if result.wasSuccessful() else 'FAIL') + ' local-oracle-self-test')
    raise SystemExit(not result.wasSuccessful())
