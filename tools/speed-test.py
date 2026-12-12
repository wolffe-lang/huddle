#!/usr/bin/env python3
"""Exercise the resource gate's limits, measurements and failure paths."""
import contextlib
import io
import pathlib
import runpy
import tempfile
import unittest
from unittest.mock import patch

ROOT = pathlib.Path(__file__).resolve().parents[1]


class Bounds(unittest.TestCase):
    def setUp(self):
        self.module = runpy.run_path(str(ROOT / 'tools/speed'))['main'].__globals__
        self.tmp = tempfile.TemporaryDirectory(dir=ROOT / 'target')
        self.addCleanup(self.tmp.cleanup)
        self.module['WORK'] = pathlib.Path(self.tmp.name)

    def test_phase_defaults(self):
        seen = []
        def dc(*args):
            seen.append(('dc', args[3]))
            return 0
        def compress(*args):
            seen.append(('c', args[4]))
            return 0
        binary = pathlib.Path(self.tmp.name) / 'binary'
        binary.write_bytes(b'identity fixture')
        with patch.dict(self.module, speed_dc=dc, speed_c=compress, peak=lambda *args: 1024), \
                patch('sys.argv', ['speed', '--bin', str(binary), '--gnu', str(binary)]):
            self.assertEqual(self.module['main'](), 0)
        self.assertEqual(seen, [('dc', 12.0), ('c', 6.0), ('c', 6.0), ('c', 6.0)])

    def test_invalid_arguments(self):
        for flag, value in [('--runs','0'), ('--runs','-1'), ('--bound','nan'),
                            ('--bound','inf'), ('--bound','0'), ('--memory-bound','nan'),
                            ('--memory-bound','-1')]:
            with self.subTest(flag=flag, value=value), \
                    patch('sys.argv',['speed',flag,value]), \
                    contextlib.redirect_stderr(io.StringIO()):
                with self.assertRaises(SystemExit) as caught:
                    self.module['main']()
                self.assertEqual(caught.exception.code, 2)

    def measure(self, cpu, peaks, bound=12, report_only=False):
        def sample(argv, _):
            return cpu[argv[0]]
        def peak(argv, _):
            return peaks[argv[0]]
        output = io.StringIO()
        with patch.dict(self.module, cpu=sample, peak=peak), contextlib.redirect_stdout(output):
            rc = self.module['measure']('speed-dc', ['gnu'], ['huddle'],
                                         pathlib.Path('fixture'), 5, bound, 4, report_only)
        return rc, output.getvalue()

    def test_cpu_bound_is_inclusive(self):
        rc, text = self.measure({'gnu':1.,'huddle':12.}, {'gnu':1000,'huddle':1000})
        self.assertEqual(rc, 0)
        self.assertIn('PASS speed-dc', text)

    def test_cpu_slowdown_fails_named_row(self):
        rc, text = self.measure({'gnu':1.,'huddle':12.01}, {'gnu':1000,'huddle':1000})
        self.assertNotEqual(rc, 0)
        self.assertIn('FAIL speed-dc', text)
        self.assertIn('PASS memory-dc', text)

    def test_memory_growth_fails_named_row(self):
        rc, text = self.measure({'gnu':1.,'huddle':2.}, {'gnu':1000,'huddle':4001})
        self.assertNotEqual(rc, 0)
        self.assertIn('PASS speed-dc', text)
        self.assertIn('FAIL memory-dc', text)

    def test_native_observations_are_not_verdicts(self):
        rc, text = self.measure({'gnu':1.,'huddle':20.}, {'gnu':1000,'huddle':9000}, report_only=True)
        self.assertEqual(rc, 0)
        self.assertIn('OBSERVE speed-dc', text)
        self.assertIn('OBSERVE memory-dc', text)
        self.assertNotIn('PASS ', text)
        self.assertNotIn('FAIL ', text)

    def test_missing_or_nonfinite_measurement_never_passes(self):
        for cpu, peaks in [({'gnu':0.,'huddle':1.}, {'gnu':1000,'huddle':1000}),
                           ({'gnu':float('nan'),'huddle':1.}, {'gnu':1000,'huddle':1000}),
                           ({'gnu':1.,'huddle':1.}, {'gnu':0,'huddle':1000}),
                           ({'gnu':1.,'huddle':1.}, {'gnu':1000,'huddle':-1})]:
            with self.subTest(cpu=cpu,peaks=peaks):
                with self.assertRaises(ValueError):
                    self.measure(cpu, peaks)

    def test_both_host_gates_measure_release_and_report_native(self):
        gate = runpy.run_path(str(ROOT / 'tools/gate'))
        for host in ('linux', 'macos'):
            with self.subTest(host=host):
                leaves = dict(gate['leaves'](host, 'full'))
                release = leaves['resource-release']
                native = leaves['resource-native-report']
                self.assertIn('target/release/huddle', release)
                self.assertNotIn('--report-only', release)
                self.assertIn('target/native/huddle', native)
                self.assertIn('--report-only', native)
                self.assertIn('resource-self-test', leaves)
                if host == 'linux':
                    self.assertNotIn('.oracle-local/gzip/bin/gzip', release)
                else:
                    self.assertIn('.oracle-local/gzip/bin/gzip', release)
                    self.assertIn('local-oracle-pin', leaves)

    def test_peak_units(self):
        parse = self.module['parse_peak']
        self.assertEqual(parse(b'3145728 maximum resident set size\n', 'darwin'), 3072)
        self.assertEqual(parse(b'3072\n', 'linux'), 3072)
        for text in (b'', b'0\n', b'-1\n', b'nan\n'):
            with self.subTest(text=text), self.assertRaises(ValueError):
                parse(text, 'linux')


if __name__ == '__main__':
    (ROOT / 'target').mkdir(exist_ok=True)
    result = unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(Bounds))
    print(('PASS' if result.wasSuccessful() else 'FAIL') + ' resource-gate-self-test')
    raise SystemExit(not result.wasSuccessful())
