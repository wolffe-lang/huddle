#!/usr/bin/env python3
"""The oracle image's fetch budget: every package fetch in the image recipe
is bounded and retried, so a package mirror that stalls ends the build in a
named fetch failure (ci/apt-retry's exit 75), and the CI image step outlasts
the recipe's whole fetch ladder, so that failure is what a stalled mirror
shows, never a job cancelled at its time limit with nothing said.
Adapted from molt 81fa259 ci/oracle-image-test.py (itself from scent and howl)."""
import pathlib
import re
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]

# Time the image step needs beyond the fetch ladder: the base image, the local
# install from already fetched archives, the layer export and the cache save.
BUILD_ALLOWANCE = 750
# Time the linux job needs after the image step, with margin: staging, every
# gate leaf, the probe and the uploads.
REST_ALLOWANCE_MINUTES = 60
WRAPPED = r'apt-retry (\d+) timeout --kill-after=(\d+) (\d+) apt-get'


def code(text):
    """The recipe's lines that run, without its comments."""
    return '\n'.join(l for l in text.splitlines() if not l.lstrip().startswith('#'))


def ladder(text, delay):
    """Seconds a recipe's fetch ladder can take before it gives up, and its bounded fetches."""
    wrapped = re.findall(WRAPPED, text)
    total = 0
    for attempts, kill, limit in wrapped:
        n = int(attempts)
        total += n * (int(limit) + int(kill)) + delay * n * (n - 1) // 2
    return total, wrapped


def retry_delay():
    return int(re.search(r'delay=\$\{APT_RETRY_DELAY:-(\d+)\}', (ROOT / 'ci/apt-retry').read_text()).group(1))


def minutes(lines, start, stop):
    for line in lines[start:stop]:
        if line.strip().startswith('timeout-minutes:'):
            return int(line.split(':', 1)[1])
    return None


class FetchBudget(unittest.TestCase):
    def assert_bounded(self, path, fetches):
        text = code((ROOT / path).read_text())
        total, wrapped = ladder(text, retry_delay())
        self.assertEqual(len(wrapped), fetches, path + ': the index update and the package fetch are each bounded')
        self.assertEqual(text.count('apt-get') - len(wrapped), 1, path + ': only the offline install runs unbounded')
        self.assertIn('install --no-download', text, path)
        self.assertIn('install --download-only', text, path)
        return total

    def test_every_oracle_image_fetch_is_bounded(self):
        self.assert_bounded('ci/oracle.Containerfile', 2)

    def test_step_budget_covers_the_ladder(self):
        total = self.assert_bounded('ci/oracle.Containerfile', 2)
        lines = (ROOT / '.github/workflows/ci.yml').read_text().splitlines()
        run = next(i for i, l in enumerate(lines) if 'python3 -I ci/oracle-image --cache' in l)
        start = max(i for i in range(run) if lines[i].startswith('      - '))
        step = minutes(lines, start, run + 1)
        self.assertIsNotNone(step, 'the image step has its own timeout-minutes')
        self.assertGreaterEqual(step * 60, total + BUILD_ALLOWANCE,
                                'the image step outlasts the ladder, so the ladder ends by its fetch failure')
        job = next(i for i, l in enumerate(lines) if l == '  linux:')
        steps = next(i for i in range(job, len(lines)) if lines[i] == '    steps:')
        self.assertGreaterEqual(minutes(lines, job, steps), step + REST_ALLOWANCE_MINUTES,
                                'the job outlasts the image step and the gate after it')

    def test_image_is_cached_by_its_recipe(self):
        text = (ROOT / '.github/workflows/ci.yml').read_text()
        linux = text.split('\n  linux:\n', 1)[1].split('\n  macos:\n', 1)[0]
        self.assertNotIn('docker build', linux, 'the image is made by ci/oracle-image, never built bare')
        restore = linux.index('name: Restore the oracle image')
        make = linux.index('python3 -I ci/oracle-image --cache')
        save = linux.index('name: Save the oracle image')
        stage = linux.index('tools/fetch-toolchain; python3 -I tools/fetch-oracle')
        self.assertLess(restore, make)
        self.assertLess(make, save, 'the image is saved as soon as it exists, before any gate leaf')
        self.assertLess(save, stage, 'the restored or built image is verified by the staging step after it')
        key = re.search(r"key: huddle-oracle-image-\$\{\{ hashFiles\(([^)]*)\) \}\}", linux)
        self.assertIsNotNone(key, 'the image cache key hashes its recipe')
        for part in ("'ci/oracle.Containerfile'", "'ci/bootstrap/*'", "'ci/apt-retry'"):
            self.assertIn(part, key.group(1))


if __name__ == '__main__':
    suite = unittest.defaultTestLoader.loadTestsFromTestCase(FetchBudget)
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    print(('PASS' if result.wasSuccessful() else 'FAIL') + ' oracle-image fetch budget')
    raise SystemExit(not result.wasSuccessful())
