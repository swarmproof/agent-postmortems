#!/usr/bin/env python3
"""Propose generated corpus updates for maintainer review using the workflow token."""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import stat
import subprocess
from pathlib import Path

REPOSITORY = "swarmproof/agent-postmortems"
PREFIX = "codex/exports/"
EXPORTS = {"export/" + name + ".json" for name in ("incidents", "incidents.v2", "scenarios", "seeds")}
INCIDENT = re.compile(r"incidents/[0-9]{4}-[a-z0-9]+(?:-[a-z0-9]+)*\.yaml\Z")


def git(repo, *args):
    return subprocess.check_output(["git", "-C", str(repo), *args], text=True).strip()


class PullRequestPermissionDenied(RuntimeError):
    """GitHub explicitly disallowed Actions-created PRs."""


class GitHub:
    def pending(self):
        rows = json.loads(subprocess.check_output([
            "gh", "pr", "list", "--repo", REPOSITORY, "--state", "open", "--base", "main", "--limit", "1000",
            "--json", "number,url,headRefName,headRefOid,author,headRepositoryOwner,isCrossRepository",
        ], text=True))
        return [row for row in rows if row["headRefName"].startswith(PREFIX)
                and not row["isCrossRepository"]
                and row["headRepositoryOwner"]["login"] == "swarmproof"]

    def closed(self, branch):
        rows = json.loads(subprocess.check_output([
            "gh", "pr", "list", "--repo", REPOSITORY, "--head", branch, "--state", "closed",
            "--json", "number",
        ], text=True))
        return bool(rows)

    def create(self, branch, body_file):
        result = subprocess.run([
            "gh", "pr", "create", "--repo", REPOSITORY, "--base", "main", "--head", branch,
            "--title", "Refresh generated corpus exports and source archives", "--body-file", str(body_file),
        ], text=True, capture_output=True)
        if result.returncode:
            if "GitHub Actions is not permitted to create or approve pull requests" in result.stderr:
                raise PullRequestPermissionDenied(result.stderr.strip())
            raise subprocess.CalledProcessError(result.returncode, result.args, result.stdout, result.stderr)
        return result.stdout.strip()

    def manual_review(self, branch, candidate):
        # The prepared branch is immutable and has already been compared to
        # trusted main. A human opens the PR; no permissions are escalated.
        title = "Generated exports awaiting maintainer PR"
        url = f"https://github.com/{REPOSITORY}/compare/main...{branch}?expand=1"
        body = (f"Generated corpus outputs are ready at {candidate}. Actions are not permitted "
                f"to create pull requests. [Open the reviewed export PR]({url}). "
                "If main has advanced, use the newest prepared branch instead. "
                "Normal validation and maintainer approval are still mandatory.")
        rows = json.loads(subprocess.check_output([
            "gh", "issue", "list", "--repo", REPOSITORY, "--state", "open",
            "--search", f'"{title}" in:title', "--json", "number,title,author",
        ], text=True))
        owned = next((r for r in rows if r["title"] == title and
                      r["author"]["login"] in {"github-actions[bot]", "github-actions"}), None)
        command = (["gh", "issue", "edit", str(owned["number"])] if owned else
                   ["gh", "issue", "create", "--title", title])
        subprocess.run(command + ["--repo", REPOSITORY, "--body", body], check=True)
        return url

    def validate(self, branch):
        subprocess.run(["gh", "workflow", "run", "validate.yml", "--repo", REPOSITORY, "--ref", branch], check=True)


def changed_paths(repo):
    paths = set(git(repo, "diff", "--name-only", "HEAD").splitlines())
    paths.update(git(repo, "ls-files", "--others", "--exclude-standard").splitlines())
    for name in paths:
        if name not in EXPORTS | {"README.md", "TAXONOMY.md"} and not INCIDENT.fullmatch(name):
            raise ValueError(f"Unexpected generated path: {name}")
        path = Path(repo) / name
        if not path.exists() or not stat.S_ISREG(path.lstat().st_mode) or stat.S_IMODE(path.stat().st_mode) != 0o644:
            raise ValueError(f"Generated output must be a regular file: {name}")
        if path.is_symlink() or any((repo / parent).is_symlink() for parent in path.relative_to(repo).parents if parent != Path(".")):
            raise ValueError(f"Generated path contains a symlink: {name}")
    return sorted(paths)


def propose(repo, api):
    repo = Path(repo).resolve()
    base = git(repo, "rev-parse", "HEAD")
    paths = changed_paths(repo)
    if not paths:
        return {"status": "unchanged"}
    if git(repo, "rev-parse", "origin/main") != base:
        raise ValueError("Build generated outputs from the current trusted main checkout")
    fingerprint = hashlib.sha256()
    fingerprint.update(base.encode())
    for name in paths:
        fingerprint.update(name.encode() + b"\0" + (repo / name).read_bytes() + b"\0")
    branch = PREFIX + fingerprint.hexdigest()[:24]
    pending = api.pending()
    if len(pending) > 1 or any(row["headRefName"] != branch for row in pending):
        raise ValueError("An earlier export PR needs owner review. Merge it, or close it and delete its export branch before rebuilding. No additional PR was created.")
    remote_head = git(repo, "ls-remote", "origin", f"refs/heads/{branch}")
    if pending and not remote_head:
        raise ValueError("Pending export branch is missing; owner must close the PR before rebuilding")
    if remote_head:
        git(repo, "fetch", "--quiet", "origin", f"refs/heads/{branch}")
        candidate = git(repo, "rev-parse", "FETCH_HEAD")
        if git(repo, "rev-parse", candidate + "^") != base:
            raise ValueError("Existing export branch has another base")
        if git(repo, "diff", "--name-only", base, candidate).splitlines() != paths:
            raise ValueError("Existing export branch contains unexpected paths")
        for name in paths:
            if git(repo, "ls-tree", candidate, "--", name).split()[0] != "100644":
                raise ValueError("Existing export branch has unsafe file modes")
            contents = subprocess.check_output(["git", "-C", str(repo), "show", f"{candidate}:{name}"])
            if contents != (repo / name).read_bytes():
                raise ValueError("Existing export branch bytes differ from the generated outputs")
        if pending:
            if pending[0]["headRefOid"] != candidate:
                raise ValueError("Pending PR head differs from the export branch")
            api.validate(branch)
            return {"status": "reused", "url": pending[0]["url"], "branch": branch, "sha": candidate}
        # A closed or withdrawn PR must not be reopened by an automatic retry.
        if api.closed(branch):
            raise ValueError("This export branch was previously reviewed or withdrawn; owner must delete it before rebuilding")
    else:
        git(repo, "checkout", "--quiet", "-b", branch)
        git(repo, "add", "--", *paths)
        git(repo, "-c", "user.name=github-actions[bot]", "-c", "user.email=41898282+github-actions[bot]@users.noreply.github.com",
            "commit", "--quiet", "-m", "chore(export): refresh exports and source archives")
        candidate = git(repo, "rev-parse", "HEAD")
        if git(repo, "diff", "--name-only", base, candidate).splitlines() != paths:
            raise ValueError("Export commit changed unexpected paths")
        if git(repo, "ls-remote", "origin", "refs/heads/main").split()[0] != base:
            raise ValueError("Main moved during generation; rebuild before proposing exports")
        # Empty expected value makes branch creation exclusive; an interrupted retry validates it above.
        git(repo, "push", "--quiet", f"--force-with-lease=refs/heads/{branch}:", "origin", f"HEAD:refs/heads/{branch}")
    body = ("Refreshes the generated exports, corpus statistics and source archives from main.\n\n"
            "A maintainer reviews and merges this PR. The workflow never approves or merges it. "
            "If main advances before review, close this PR and delete its export branch, then run publish again.\n\n"
            "Validation is explicitly dispatched on this branch so validate, tests and secrets attach to the candidate commit.\n")
    import tempfile
    with tempfile.TemporaryDirectory() as directory:
        file = Path(directory) / "body.md"
        file.write_text(body)
        try:
            url = api.create(branch, file)
        except PullRequestPermissionDenied:
            url = api.manual_review(branch, candidate)
            return {"status": "awaiting-maintainer-pr", "url": url, "branch": branch, "sha": candidate}
    api.validate(branch)
    return {"status": "proposed", "url": url, "branch": branch, "sha": candidate}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, default=Path(__file__).resolve().parents[1])
    args = parser.parse_args()
    result = propose(args.repo, GitHub())
    print(json.dumps(result, sort_keys=True))
    if result["status"] == "awaiting-maintainer-pr":
        print(f'::warning::Export branch ready; maintainer must open the PR: {result["url"]}')


if __name__ == "__main__":
    main()
