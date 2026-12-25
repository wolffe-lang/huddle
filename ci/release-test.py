#!/usr/bin/env python3
"""The release has one version, one executable and immutable complete wiring."""
import json
import pathlib
import re
import shutil
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parents[1]
PIN = '3c268d737dc3080707638f54740cc941df4c654e'
VERSION = r'(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)'
WORKFLOWS = ('release.yml', 'release-public-smoke.yml', 'release-wiring.yml', 'release-rehearsal.yml')
FILES = ('src/wolf.pkg', 'src/huddle.lu', 'CHANGELOG.md', 'LICENSE-TRAINING-DATA',
         '.github/release.json', '.github/workflows/release-gate.yml',
         *('.github/workflows/' + name for name in WORKFLOWS))


def require(condition, message):
    if not condition:
        raise ValueError(message)


def one_version(root):
    manifest = re.sub(r'//[^\n]*', '', (root / 'src/wolf.pkg').read_text())
    versions = re.findall(r'\bversion\s*:\s*"([^"]+)"', manifest)
    require(len(versions) == 1 and re.fullmatch(VERSION, versions[0]), 'manifest needs one stable version')
    version = versions[0]
    source = re.sub(r'//[^\n]*', '', (root / 'src/huddle.lu').read_text())
    printed = re.findall(r'\bprint\("huddle ([^"]+)"\)', source)
    require(printed == [version], 'program version %r disagrees with package %s' % (printed, version))
    headings = re.findall(r'^## (.+)$', (root / 'CHANGELOG.md').read_text(), re.M)
    matches = [h for h in headings if re.fullmatch(re.escape(version) + r'(?: — \d{4}-\d{2}-\d{2})?', h)]
    require(len(matches) == 1, 'CHANGELOG needs exactly one released heading for ' + version)
    require(not any('unreleased' in h.lower() and version in h for h in headings),
            'released version is also marked unreleased')


def release_config(root):
    c = json.loads((root / '.github/release.json').read_text())
    require(c.get('schema') == 1 and c.get('name') == 'huddle', 'release configuration identity')
    require(c.get('manifest') == 'src/wolf.pkg' and c.get('gate_profile') == 'full'
            and c.get('gate_workflow') == '.github/workflows/release-gate.yml', 'complete local gate and package')
    require(c.get('build') == ['tools/build', '--release'], 'release build command')
    manifest = re.sub(r'//[^\n]*', '', (root / 'src/wolf.pkg').read_text())
    capabilities = re.findall(r'\bcapabilities\s*:\s*\[([^\]]*)\]', manifest)
    names = re.findall(r'\b[A-Za-z_]\w*\b', capabilities[0]) if len(capabilities) == 1 else []
    require(len(names) == 4 and set(names) == {'env', 'fs', 'net', 'exec'},
            'declare the imported and transitive package capabilities')
    require(c.get('binaries') == {'huddle': 'target/release/huddle'},
            'archive must ship only huddle, not a system command name')
    require(not c.get('experimental') and not c.get('version_exemptions'), 'stable release without version exemptions')
    require(c.get('extra_files') == ['LICENSE-TRAINING-DATA'], 'ship the training permission')
    require((root / 'LICENSE-TRAINING-DATA').is_file(), 'training permission exists')
    require(c.get('version_args') == ['--version'], 'observe the executable version')
    pattern = c.get('version_pattern', '')
    match = re.fullmatch(pattern, 'huddle 0.1.0')
    require(match is not None and match.groupdict().get('version') == '0.1.0', 'huddle version pattern')
    require(re.fullmatch(pattern, 'gzip 0.1.0') is None, 'do not accept another product version')
    member = '{bin}/LICENSE-TRAINING-DATA.gz'
    require(c.get('smoke') == [['{bin}/huddle', '--version'],
                               ['{bin}/huddle', '-n', '-k', '{bin}/LICENSE-TRAINING-DATA'],
                               ['{bin}/huddle', '-t', member],
                               ['{bin}/huddle', '-d', '-c', member]],
            'smoke must use archived huddle for compression, validation and text decompression')


def release_workflows(root):
    for name in WORKFLOWS:
        text = (root / '.github/workflows' / name).read_text()
        require('contents: read' in text, name + ' declares read permission')
        if name in ('release-wiring.yml', 'release-rehearsal.yml'):
            refs = re.findall(r'repository: wolffe-lang/homebrew-wolf\n\s+ref: ([^\s]+)', text)
            require(bool(refs) and set(refs) == {PIN}, name + ' pins every infrastructure checkout')
        else:
            target = 'tool-release' if name == 'release.yml' else 'tool-public-smoke'
            refs = re.findall(r'uses: wolffe-lang/homebrew-wolf/\.github/workflows/' + target + r'\.yml@([^\s]+)', text)
            inputs = re.findall(r'infrastructure-revision: ([^\s]+)', text)
            require(refs == [PIN] and inputs == [PIN], name + ' uses one immutable infrastructure revision')
        # Local workflow action references are immutable too, not moving major tags.
        for ref in re.findall(r'uses: actions/[A-Za-z0-9_/-]+@([^\s]+)', text):
            require(re.fullmatch(r'[0-9a-f]{40}', ref) is not None, name + ' has a moving action reference')
    caller = (root / '.github/workflows/release.yml').read_text()
    require("tags: ['v*']" in caller and 'uses: ./.github/workflows/release-gate.yml' in caller
            and 'needs: gate' in caller and 'tested-sha: ${{ needs.gate.outputs.tested-sha }}' in caller,
            'tag caller binds drafting to the complete local gate')
    gate = (root / '.github/workflows/release-gate.yml').read_text()
    require('workflow_call:' in gate, 'generated release gate is callable')
    rehearsal = (root / '.github/workflows/release-rehearsal.yml').read_text()
    require("'LICENSE-TRAINING-DATA'" in rehearsal and "'ci/**'" in rehearsal,
            'rehearsal covers the permission and planner inputs')
    require('release-smoke.py' in rehearsal and '--expect-sha "$SOURCE_SHA"' in rehearsal,
            'clean rehearsal checks the actual archive and commit')
    require('  SOURCE_SHA: ${{ github.event.pull_request.head.sha || github.sha }}' in rehearsal
            and rehearsal.count('ref: ${{ github.event.pull_request.head.sha || github.sha }}') == 2,
            'prepare, build and smoke bind to the same exact source head')
    require(not re.search(r'tool-release (?:stage|draft-download|draft-smoke|public-smoke)\b', rehearsal),
            'rehearsal cannot draft or download releases')


CHECKS = (('one-version', one_version), ('release-config', release_config),
          ('release-workflows', release_workflows))


def self_test(root):
    # Copy only the inputs these checks read, never generated output or a toolchain.
    target = root / 'target'
    target.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='release-test-', dir=target) as tmp:
        fixture = pathlib.Path(tmp)
        for name in FILES:
            dest = fixture / name
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(root / name, dest)
        version, = re.findall(r'\bversion\s*:\s*"([^"]+)"',
                              re.sub(r'//[^\n]*', '', (fixture / 'src/wolf.pkg').read_text()))
        wrong = '9.9.9' if version != '9.9.9' else '9.9.8'
        controls = [
            ('one-version', 'src/huddle.lu', lambda s: s.replace('print("huddle ' + version + '")', 'print("huddle ' + wrong + '")')),
            ('one-version', 'src/wolf.pkg', lambda s: s.replace(version, wrong)),
            ('one-version', 'src/wolf.pkg', lambda s: s + '\npkg { version: "' + version + '" }\n'),
            ('one-version', 'CHANGELOG.md', lambda s: s.replace('## ' + version, '## Unreleased — ' + version)),
            ('release-config', 'src/wolf.pkg', lambda s: s.replace('net, ', '')),
            ('release-config', '.github/release.json', lambda s: s.replace('"huddle": "target/release/huddle"', '"gzip": "target/release/huddle"')),
            ('release-config', '.github/release.json', lambda s: s.replace('"LICENSE-TRAINING-DATA"', '"LICENSE"')),
            ('release-config', '.github/release.json', lambda s: s.replace('"full"', '"pr"')),
            ('release-config', '.github/release.json', lambda s: s.replace('"--release"', '"--native"')),
            ('release-config', '.github/release.json', lambda s: s.replace('"{bin}/huddle"', '"/bin/sh"')),
            ('release-workflows', '.github/workflows/release.yml', lambda s: s.replace(PIN, 'trunk')),
            ('release-workflows', '.github/workflows/release-rehearsal.yml', lambda s: s.replace("'LICENSE-TRAINING-DATA'", "'LICENSE'")),
        ]
        for row, name, change in controls:
            path = fixture / name
            before = path.read_text()
            after = change(before)
            require(after != before, 'inactive negative control: ' + name)
            path.write_text(after)
            failed = []
            for check_name, check in CHECKS:
                try:
                    check(fixture)
                except (ValueError, OSError, KeyError):
                    failed.append(check_name)
            require(failed == [row], 'control red set %r, expected %r' % (failed, [row]))
            path.write_text(before)
        # Dating the already released heading is allowed without changing the version.
        path = fixture / 'CHANGELOG.md'
        path.write_text(re.sub(r'^## ' + re.escape(version) + r'(?: — \d{4}-\d{2}-\d{2})?$',
                               '## ' + version + ' — 2000-01-01', path.read_text(), count=1, flags=re.M))
        one_version(fixture)
    print('PASS release-self-test controls=%d exact-red-sets=yes dated-heading=yes' % len(controls))


def main():
    if sys.argv[1:] not in ([], ['--self-test']):
        print('FAIL release-config: expected no argument or --self-test')
        return 2
    failed = False
    for row, check in CHECKS:
        try:
            check(ROOT)
            print('PASS ' + row)
        except (ValueError, OSError, KeyError) as error:
            print('FAIL %s: %s' % (row, error))
            failed = True
    if not failed and sys.argv[1:] == ['--self-test']:
        try:
            self_test(ROOT)
        except (ValueError, OSError, KeyError) as error:
            print('FAIL release-self-test: ' + str(error))
            failed = True
    return int(failed)


if __name__ == '__main__':
    raise SystemExit(main())
