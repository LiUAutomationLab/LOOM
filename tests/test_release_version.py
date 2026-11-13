"""Release integrity checks use only Python's standard library and Git."""
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from release_version import git, set_version, tag_version
from studio_version import application_version, check_version_files, git_identity, parse_version, release_history, version_order


class ReleaseVersionTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.root = Path(self.temporary.name)
        (self.root / 'ui').mkdir()
        (self.root / 'VERSION').write_text('0.1.0\n')
        package = {'name': 'loom-test', 'version': '0.1.0', 'dependencies': {'example': '0.1.0'}}
        lock = {'version': '0.1.0', 'packages': {'': dict(package), 'node_modules/example': {'version': '0.1.0'}}}
        (self.root / 'ui/package.json').write_text(json.dumps(package))
        (self.root / 'ui/package-lock.json').write_text(json.dumps(lock))
        (self.root / 'CHANGELOG.md').write_text(
            '# Changelog\n\n## [Unreleased]\n\n- A draft change.\n\n'
            '## [0.2.0-experiment.1] — 2026-11-07\n\n- An experimental change\n  with a wrapped line.\n\n'
            '## [0.1.0] — 2026-11-07\n\n- A stable change.\n', encoding='utf-8')

    def tearDown(self):
        self.temporary.cleanup()

    def repository(self, branch='TMKU01-Experiment-Branch'):
        git(self.root, 'init', '-b', branch)
        git(self.root, 'config', 'user.name', 'Release Test')
        git(self.root, 'config', 'user.email', 'release-test@example.invalid')
        git(self.root, 'config', 'commit.gpgsign', 'false')
        git(self.root, 'config', 'tag.gpgsign', 'false')

    def commit(self):
        git(self.root, 'add', 'VERSION', 'CHANGELOG.md', 'ui/package.json', 'ui/package-lock.json')
        git(self.root, 'commit', '-m', 'Version fixture')

    def test_policy_and_semver_order_distinguish_experiment_from_main(self):
        versions = ['0.1.0', '0.2.0-experiment.1', '0.2.0-experiment.2', '0.2.0', '0.2.1']
        self.assertEqual(sorted(reversed(versions), key=version_order), versions)
        for invalid in ['v0.1.0', '01.1.0', '0.1', '1.0.0-experiment.0', '1.0.0-experiment.01', '1.0.0-beta.1', '1.0.0;command', '0.1١.0']:
            with self.assertRaises(ValueError):
                parse_version(invalid)

    def test_update_synchronizes_only_application_versions(self):
        self.repository()
        set_version(self.root, '0.2.0-experiment.1')
        self.assertEqual(check_version_files(self.root), '0.2.0-experiment.1')
        package = json.loads((self.root / 'ui/package.json').read_text())
        lock = json.loads((self.root / 'ui/package-lock.json').read_text())
        self.assertEqual(package['dependencies']['example'], '0.1.0')
        self.assertEqual(lock['packages']['node_modules/example']['version'], '0.1.0')
        with self.assertRaisesRegex(ValueError, 'backwards'):
            set_version(self.root, '0.1.0-experiment.1')

    def test_branch_policy_rejects_wrong_channel_without_mutating_files(self):
        for branch, value in [('main', '0.2.0-experiment.1'), ('TMKU01-Experiment-Branch', '0.2.0')]:
            with self.subTest(branch=branch), patch('release_version.git_identity', return_value=(branch, None)):
                before = {p: p.read_bytes() for p in self.root.rglob('*') if p.is_file()}
                with self.assertRaises(ValueError):
                    set_version(self.root, value)
                self.assertTrue(all(p.read_bytes() == data for p, data in before.items()))

    def test_drift_and_tag_mismatch_fail_the_release_check(self):
        with self.assertRaisesRegex(ValueError, 'tag'):
            check_version_files(self.root, branch='main', tag='v0.1.1')
        package = self.root / 'ui/package.json'
        content = json.loads(package.read_text())
        content['version'] = '0.9.0'
        package.write_text(json.dumps(content))
        with self.assertRaisesRegex(ValueError, 'out of sync'):
            check_version_files(self.root)

    def test_annotated_tag_requires_commit_and_cannot_be_reused(self):
        self.repository()
        set_version(self.root, '0.2.0-experiment.1')
        self.commit()
        (self.root / 'student-work.mt').write_text('Local user work is not included in a release.')
        self.assertEqual(tag_version(self.root), 'v0.2.0-experiment.1')
        self.assertEqual(git(self.root, 'cat-file', '-t', 'v0.2.0-experiment.1'), 'tag')
        self.assertEqual(git(self.root, 'rev-parse', 'v0.2.0-experiment.1^{commit}'), git(self.root, 'rev-parse', 'HEAD'))
        with self.assertRaisesRegex(ValueError, 'already exists'):
            tag_version(self.root)
        set_version(self.root, '0.2.0-experiment.2')
        with self.assertRaisesRegex(ValueError, 'Commit tracked changes'):
            tag_version(self.root)

    def test_git_identity_supports_packed_refs_detached_heads_and_linked_worktrees(self):
        self.repository('main')
        self.commit()
        commit = git(self.root, 'rev-parse', 'HEAD')
        git(self.root, 'pack-refs', '--all')
        self.assertEqual(git_identity(self.root), ('main', commit))
        linked = self.root.parent / (self.root.name + '-linked')
        try:
            git(self.root, 'worktree', 'add', '-b', 'fixture-branch', str(linked))
            self.assertEqual(git_identity(linked), ('fixture-branch', commit))
        finally:
            if linked.exists():
                git(self.root, 'worktree', 'remove', str(linked))
        git(self.root, 'checkout', '--detach', commit)
        self.assertEqual(git_identity(self.root), (None, commit))

    def test_source_archive_reports_version_without_git_or_external_processes(self):
        self.assertEqual(application_version(self.root), {'version': '0.1.0', 'channel': 'main', 'branch': None, 'commit': None})

    def test_stable_release_tag_is_available_on_main(self):
        self.repository('main')
        self.commit()
        self.assertEqual(tag_version(self.root), 'v0.1.0')
        self.assertEqual(application_version(self.root)['channel'], 'main')

    def test_bundled_history_includes_both_channels_and_unreleased(self):
        entries = release_history(self.root)
        self.assertEqual([(entry['version'], entry['channel']) for entry in entries], [
            ('Unreleased', 'unreleased'), ('0.2.0-experiment.1', 'experimental'), ('0.1.0', 'main'),
        ])
        self.assertEqual(entries[1]['changes'], ['An experimental change with a wrapped line.'])
        self.assertEqual(entries[2]['date'], '2026-11-07')

    def test_release_tag_requires_notes_for_that_version(self):
        self.repository()
        set_version(self.root, '0.2.0-experiment.2')
        self.commit()
        with self.assertRaisesRegex(ValueError, 'Add a dated changelog entry'):
            tag_version(self.root)
        with self.assertRaisesRegex(ValueError, 'Add a dated changelog entry'):
            check_version_files(self.root, tag='v0.2.0-experiment.2')
        self.assertEqual(git(self.root, 'tag', '--list'), '')

    def test_ci_rejects_wrong_branch_channel_and_mismatched_release_tag(self):
        set_version(self.root, '0.2.0-experiment.1')
        script = Path(__file__).resolve().parents[1] / 'release_version.py'
        command = [sys.executable, str(script), '--root', str(self.root), 'check']
        for branch, tag in [('main', ''), ('', 'v0.2.0-experiment.2')]:
            result = subprocess.run(command, env={**os.environ, 'CI_COMMIT_BRANCH': branch,
                                    'CI_MERGE_REQUEST_SOURCE_BRANCH_NAME': '', 'CI_COMMIT_TAG': tag},
                                    capture_output=True, text=True)
            self.assertNotEqual(result.returncode, 0)
        result = subprocess.run(command, env={**os.environ, 'CI_COMMIT_BRANCH': '',
                                'CI_MERGE_REQUEST_SOURCE_BRANCH_NAME': '', 'CI_COMMIT_TAG': 'v0.2.0-experiment.1'},
                                capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)


if __name__ == '__main__':
    unittest.main()
