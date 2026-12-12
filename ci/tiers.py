#!/usr/bin/env python3
"""Small explicit CI tiers, so no pull request passes on a planner alone.
Every tier runs the Linux gate; the full tier adds macOS. A push to trunk,
the nightly run and a labelled (full-matrix) pull request are full. The sweep
tier is only ever dispatched by hand: the Linux gate, then a fresh level sweep
whose choice is printed as an observation.

Adapted from wolffe-lang/hoard ci/tiers.py at 043449f2.
"""
import json
import os
import pathlib
import sys

LEGS = ('linux', 'macos')


def select(event, payload, ref, requested):
    if event == 'pull_request':
        labels = {row.get('name') for row in payload.get('pull_request', {}).get('labels', []) if isinstance(row, dict)}
        return 'full' if 'full-matrix' in labels else 'pr'
    if event == 'push' and ref == 'refs/heads/trunk':
        return 'full'
    if event == 'schedule':
        return 'full'
    if event == 'workflow_dispatch' and requested in ('pr', 'full', 'sweep'):
        return requested
    raise ValueError('event or requested tier does not select a gate')


def legs(tier):
    if tier not in ('pr', 'full', 'sweep'):
        raise ValueError('no valid planned tier')
    return dict(tier=tier, linux='true', macos=str(tier == 'full').lower())


def verdict(tier, jobs):
    if tier not in ('pr', 'full', 'sweep'):
        raise ValueError('no valid planned tier')
    required = {'linux', 'macos'} if tier == 'full' else {'linux'}
    for name in LEGS:
        expected = 'success' if name in required else 'skipped'
        if jobs.get(name, {}).get('result') != expected:
            raise ValueError(name + ' did not finish as planned (' + expected + ')')


def main():
    if sys.argv[1:] == ['verdict']:
        tier = os.environ.get('PLANNED_TIER', '')
        verdict(tier, json.loads(os.environ.get('NEEDS_JSON', '{}')))
        print('PASS ci-tier-verdict tier=' + tier)
        return
    if sys.argv[1:]:
        raise ValueError('unknown planner arguments')
    path = os.environ.get('GITHUB_EVENT_PATH')
    payload = json.loads(pathlib.Path(path).read_text()) if path else {}
    # The pinned release adapter binds EVENT to workflow_dispatch at a tag.
    # Normal CI supplies the actual event; direct callers retain its old default.
    event = os.environ.get('EVENT', os.environ.get('GITHUB_EVENT_NAME', ''))
    tier = select(event, payload, os.environ.get('GITHUB_REF', ''), os.environ.get('REQUESTED_TIER', ''))
    values = legs(tier)
    print('tiers: event=' + event + ' ' + ' '.join(k + '=' + v for k, v in values.items()))
    if os.environ.get('GITHUB_OUTPUT'):
        with open(os.environ['GITHUB_OUTPUT'], 'a') as f:
            for key, value in values.items():
                f.write(key + '=' + value + '\n')


if __name__ == '__main__':
    try:
        main()
    except (ValueError, OSError) as error:
        print('FAIL ci-tier-plan: ' + str(error), file=sys.stderr)
        raise SystemExit(1)
