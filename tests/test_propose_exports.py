"""Real Git publication boundaries with a mocked GitHub PR and dispatch service."""
import importlib.util
import subprocess
from pathlib import Path

import pytest

SPEC = importlib.util.spec_from_file_location('propose_exports', Path(__file__).resolve().parents[1] / 'scripts/propose_exports.py')
exports = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(exports)


class GitHub:
    def __init__(self, remote):
        self.remote = remote
        self.rows = []
        self.closed_branches = set()
        self.created = 0
        self.dispatched = []
        self.interrupt_create = False
        self.interrupt_dispatch = False

    def pending(self):
        return self.rows

    def closed(self, branch):
        return branch in self.closed_branches

    def create(self, branch, body):
        if self.interrupt_create:
            raise RuntimeError('interrupted after branch push')
        self.created += 1
        sha = exports.git(self.remote, 'rev-parse', 'refs/heads/' + branch)
        self.rows = [{'headRefName': branch, 'headRefOid': sha, 'url': 'https://example.org/pr/1'}]
        assert 'maintainer reviews and merges' in body.read_text()
        return self.rows[0]['url']

    def validate(self, branch):
        if self.interrupt_dispatch:
            raise RuntimeError('interrupted after PR creation')
        self.dispatched.append((branch, exports.git(self.remote, 'rev-parse', 'refs/heads/' + branch)))


@pytest.fixture
def setup(tmp_path):
    source = tmp_path / 'source'
    source.mkdir()
    exports.git(source, 'init', '-b', 'main')
    (source / 'README.md').write_text('original\n')
    exports.git(source, 'add', '.')
    exports.git(source, '-c', 'user.name=Test', '-c', 'user.email=test@example.org', 'commit', '-m', 'Initial public data')
    remote = tmp_path / 'public.git'
    subprocess.run(['git', 'clone', '--quiet', '--bare', str(source), str(remote)], check=True)
    return source, remote, GitHub(remote)


def checkout(tmp_path, remote, name='build', change=True):
    path = tmp_path / name
    subprocess.run(['git', 'clone', '--quiet', str(remote), str(path)], check=True)
    if change:
        (path / 'README.md').write_text('regenerated\n')
        (path / 'export').mkdir(exist_ok=True)
        (path / 'export/incidents.json').write_text('{"count": 0}\n')
    return path


def test_unchanged_creates_no_branch_or_pr(tmp_path, setup):
    _, remote, api = setup
    before = exports.git(remote, 'show-ref')
    assert exports.propose(checkout(tmp_path, remote, change=False), api) == {'status': 'unchanged'}
    assert exports.git(remote, 'show-ref') == before
    assert api.created == 0


def test_reviewed_pr_and_dispatched_checks_reference_exact_candidate(tmp_path, setup):
    _, remote, api = setup
    main = exports.git(remote, 'rev-parse', 'main')
    result = exports.propose(checkout(tmp_path, remote), api)
    assert result['status'] == 'proposed'
    assert exports.git(remote, 'rev-parse', 'main') == main
    assert api.dispatched == [(result['branch'], result['sha'])]
    assert exports.git(remote, 'diff', '--name-only', main, result['sha']).splitlines() == ['README.md', 'export/incidents.json']
    repeated = exports.propose(checkout(tmp_path, remote, 'retry'), api)
    assert repeated['status'] == 'reused'
    assert repeated['sha'] == result['sha'] and api.created == 1


@pytest.mark.parametrize('phase', ['interrupt_create', 'interrupt_dispatch'])
def test_interrupted_release_reuses_branch_and_pr(tmp_path, setup, phase):
    _, remote, api = setup
    setattr(api, phase, True)
    with pytest.raises(RuntimeError):
        exports.propose(checkout(tmp_path, remote), api)
    setattr(api, phase, False)
    result = exports.propose(checkout(tmp_path, remote, 'retry'), api)
    assert api.created == 1
    assert api.dispatched[-1] == (result['branch'], result['sha'])


def test_stale_pending_pr_is_reported_without_another_push(tmp_path, setup):
    _, remote, api = setup
    exports.propose(checkout(tmp_path, remote), api)
    before = exports.git(remote, 'show-ref')
    path = checkout(tmp_path, remote, 'changed')
    (path / 'README.md').write_text('new archive refresh\n')
    with pytest.raises(ValueError, match='owner review'):
        exports.propose(path, api)
    assert api.created == 1 and exports.git(remote, 'show-ref') == before


def test_withdrawn_branch_is_never_reopened(tmp_path, setup):
    _, remote, api = setup
    result = exports.propose(checkout(tmp_path, remote), api)
    api.rows = []
    api.closed_branches.add(result['branch'])
    with pytest.raises(ValueError, match='withdrawn'):
        exports.propose(checkout(tmp_path, remote, 'retry'), api)
    assert api.created == 1


def test_main_drift_blocks_public_push(tmp_path, setup):
    source, remote, api = setup
    path = checkout(tmp_path, remote)
    (source / 'new-public-data').write_text('new\n')
    exports.git(source, 'add', '.')
    exports.git(source, '-c', 'user.name=Test', '-c', 'user.email=test@example.org', 'commit', '-m', 'Advance main')
    exports.git(source, 'push', str(remote), 'main')
    before = exports.git(remote, 'show-ref')
    with pytest.raises(ValueError, match='Main moved'):
        exports.propose(path, api)
    assert exports.git(remote, 'show-ref') == before


@pytest.mark.parametrize('bad', ['notes.md', '.github/workflows/private.yml', 'export/extra.json'])
def test_unexpected_output_never_reaches_remote(tmp_path, setup, bad):
    _, remote, api = setup
    path = checkout(tmp_path, remote)
    target = path / bad
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text('private data')
    before = exports.git(remote, 'show-ref')
    with pytest.raises(ValueError, match='Unexpected'):
        exports.propose(path, api)
    assert exports.git(remote, 'show-ref') == before


def test_symlinks_are_rejected(tmp_path, setup):
    _, remote, api = setup
    path = checkout(tmp_path, remote)
    (path / 'export/incidents.json').unlink()
    (path / 'export/incidents.json').symlink_to('../README.md')
    with pytest.raises(ValueError, match='regular file'):
        exports.propose(path, api)

def test_actions_pr_permission_denial_leaves_reviewed_candidate(tmp_path, setup):
    _, remote, api = setup
    def denied(*_args):
        raise exports.PullRequestPermissionDenied("GitHub Actions is not permitted to create or approve pull requests")
    api.create = denied
    api.manual_review = lambda branch, sha: "https://example.org/compare/" + branch
    main = exports.git(remote, "rev-parse", "main")
    result = exports.propose(checkout(tmp_path, remote), api)
    assert result["status"] == "awaiting-maintainer-pr"
    assert exports.git(remote, "rev-parse", "main") == main
    assert exports.git(remote, "rev-parse", result["branch"]) == result["sha"]
    assert not api.dispatched and not api.rows
