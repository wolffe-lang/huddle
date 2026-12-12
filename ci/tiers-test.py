#!/usr/bin/env python3
"""Every pull request runs the Linux gate; full adds macOS. Exits 1 on any
failure, so the gate leaf cannot pass on a printed FAIL."""
import importlib.util
import json
import os
import pathlib
import re
import subprocess
import sys
import tempfile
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

    def test_explicit_event_plans_tag_as_full(self):
        self.assertEqual(self.plan('workflow_dispatch', 'push', 'refs/tags/v0.1.0', 'full'),
                         'tiers: event=workflow_dispatch tier=full linux=true macos=true')

    def test_event_binding_preserves_regular_events(self):
        self.assertEqual(self.plan('push', 'push', 'refs/heads/trunk', 'full'),
                         'tiers: event=push tier=full linux=true macos=true')
        self.assertEqual(self.plan('pull_request', 'pull_request', 'refs/pull/1/merge', 'full'),
                         'tiers: event=pull_request tier=pr linux=true macos=false')
        self.assertEqual(self.plan('pull_request', 'pull_request', 'refs/pull/1/merge', 'full',
                                   {'pull_request': {'labels': [{'name': 'full-matrix'}]}}),
                         'tiers: event=pull_request tier=full linux=true macos=true')
        self.assertEqual(self.plan('workflow_dispatch', 'workflow_dispatch', 'refs/heads/trunk', 'sweep'),
                         'tiers: event=workflow_dispatch tier=sweep linux=true macos=false')

    def test_ci_exposes_adapter_event_and_full_default(self):
        text = (ROOT / '.github/workflows/ci.yml').read_text()
        self.assertIn('          EVENT: ${{ github.event_name }}\n', text)
        self.assertIn("          REQUESTED_TIER: ${{ inputs.tier || 'full' }}\n", text)

    def test_gate_jobs_keep_explicit_bash(self):
        # The release adapter copies jobs, not top-level workflow defaults.
        text = (ROOT / '.github/workflows/ci.yml').read_text()
        for name in ('linux', 'macos'):
            body = re.split(r'\n  [A-Za-z0-9_-]+:\n', text.split('  ' + name + ':\n', 1)[1], maxsplit=1)[0]
            self.assertIn('    defaults:\n      run:\n        shell: bash\n', body, name)

    def plan(self, event, github_event, ref, requested, payload=None):
        target = ROOT / 'target'
        target.mkdir(exist_ok=True)
        with tempfile.TemporaryDirectory(prefix='plan-test-', dir=target) as tmp:
            home = pathlib.Path(tmp)
            event_file = home / 'event.json'
            event_file.write_text(json.dumps(payload or {}))
            env = dict(os.environ, EVENT=event, GITHUB_EVENT_NAME=github_event,
                       GITHUB_REF=ref, GITHUB_EVENT_PATH=str(event_file), REQUESTED_TIER=requested,
                       HOME=str(home), SHELL='/bin/sh')
            env.pop('GITHUB_OUTPUT', None)
            result = subprocess.run([sys.executable, '-I', str(ROOT / 'ci/tiers.py')],
                                    env=env, cwd=home, text=True, capture_output=True)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            return result.stdout.strip()

    def test_sweep_verdict_requires_linux(self):
        self.module.verdict('sweep', {'linux': {'result': 'success'}, 'macos': {'result': 'skipped'}})
        with self.assertRaises(ValueError):
            self.module.verdict('sweep', {'linux': {'result': 'failure'}, 'macos': {'result': 'skipped'}})


if __name__ == '__main__':
    result = unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(Tiers))
    print(('PASS' if result.wasSuccessful() else 'FAIL') + ' ci-tier-plan')
    raise SystemExit(0 if result.wasSuccessful() else 1)
