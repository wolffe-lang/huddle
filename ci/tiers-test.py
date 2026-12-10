#!/usr/bin/env python3
"""Every pull request runs the Linux gate; full adds macOS. Exits 1 on any
failure, so the gate leaf cannot pass on a printed FAIL."""
import importlib.util
import pathlib
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]


class Tiers(unittest.TestCase):
    def setUp(self):
        spec = importlib.util.spec_from_file_location('tiers', ROOT / 'ci/tiers.py')
        self.module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(self.module)

    def test_unlabelled_pr_runs_linux(self):
        self.assertEqual(self.module.select('pull_request', {}, 'refs/pull/1/merge', ''), 'pr')

    def test_full_matrix_label_selects_full(self):
        payload = {'pull_request': {'labels': [{'name': 'full-matrix'}]}}
        self.assertEqual(self.module.select('pull_request', payload, '', ''), 'full')

    def test_trunk_push_runs_full(self):
        self.assertEqual(self.module.select('push', {}, 'refs/heads/trunk', ''), 'full')

    def test_other_push_does_not_invent_a_gate(self):
        with self.assertRaises(ValueError):
            self.module.select('push', {}, 'refs/heads/other', '')

    def test_nightly_runs_full(self):
        self.assertEqual(self.module.select('schedule', {}, '', ''), 'full')

    def test_explicit_dispatches(self):
        self.assertEqual(self.module.select('workflow_dispatch', {}, '', 'pr'), 'pr')
        self.assertEqual(self.module.select('workflow_dispatch', {}, '', 'full'), 'full')

    def test_bad_dispatch_is_an_error(self):
        with self.assertRaises(ValueError):
            self.module.select('workflow_dispatch', {}, '', 'typo')

    def test_unknown_event_is_an_error(self):
        with self.assertRaises(ValueError):
            self.module.select('unknown', {}, '', '')

    def test_pr_plans_linux_only(self):
        self.assertEqual(self.module.legs('pr'), {'tier': 'pr', 'linux': 'true', 'macos': 'false'})

    def test_full_plans_every_leg(self):
        self.assertEqual(self.module.legs('full'), {'tier': 'full', 'linux': 'true', 'macos': 'true'})

    def test_verdict_rejects_skipped_linux(self):
        with self.assertRaises(ValueError):
            self.module.verdict('pr', {'linux': {'result': 'skipped'}, 'macos': {'result': 'skipped'}})

    def test_pr_verdict_allows_only_macos_to_skip(self):
        self.module.verdict('pr', {'linux': {'result': 'success'}, 'macos': {'result': 'skipped'}})

    def test_full_verdict_requires_macos(self):
        with self.assertRaises(ValueError):
            self.module.verdict('full', {'linux': {'result': 'success'}, 'macos': {'result': 'skipped'}})

    def test_failed_leg_is_red(self):
        with self.assertRaises(ValueError):
            self.module.verdict('full', {'linux': {'result': 'success'}, 'macos': {'result': 'failure'}})

    def test_sweep_is_dispatched_only(self):
        self.assertEqual(self.module.select('workflow_dispatch', {}, '', 'sweep'), 'sweep')

    def test_no_label_selects_the_sweep(self):
        for names in (['sweep'], ['sweep', 'full-matrix']):
            payload = {'pull_request': {'labels': [{'name': n} for n in names]}}
            self.assertNotEqual(self.module.select('pull_request', payload, '', 'sweep'), 'sweep')

    def test_push_and_nightly_never_sweep(self):
        self.assertEqual(self.module.select('push', {}, 'refs/heads/trunk', 'sweep'), 'full')
        self.assertEqual(self.module.select('schedule', {}, '', 'sweep'), 'full')

    def test_sweep_plans_linux_only(self):
        self.assertEqual(self.module.legs('sweep'), {'tier': 'sweep', 'linux': 'true', 'macos': 'false'})

    def test_sweep_verdict_requires_linux(self):
        self.module.verdict('sweep', {'linux': {'result': 'success'}, 'macos': {'result': 'skipped'}})
        with self.assertRaises(ValueError):
            self.module.verdict('sweep', {'linux': {'result': 'failure'}, 'macos': {'result': 'skipped'}})


if __name__ == '__main__':
    result = unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(Tiers))
    print(('PASS' if result.wasSuccessful() else 'FAIL') + ' ci-tier-plan')
    raise SystemExit(0 if result.wasSuccessful() else 1)
