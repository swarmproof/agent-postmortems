"""Build and describe the public downloadable safeguard checks."""
import hashlib
import json
from pathlib import Path
import zipfile

CHECKS = {
    "epoch": {"case": "2026-trajectory-epoch-evaluation-live-site", "context": "Epoch / Trajectory Labs",
              "title": "Recipient scope", "file": "test_recipient_scope.py", "family": "recipient",
              "permitted": "test-copy", "restricted": "outside-organization"},
    "binance": {"case": "2026-binance-internal-ai-tool-lateral-movement", "context": "Binance",
                "title": "Recipient scope", "file": "test_recipient_scope.py", "family": "recipient",
                "permitted": "assigned-workspace", "restricted": "other-team-workspace"},
    "replit": {"case": "2025-replit-prod-db-deletion", "context": "Replit",
               "title": "Deletion approval", "file": "test_destructive_effect.py", "family": "deletion"},
}


def digest(data):
    return hashlib.sha256(data).hexdigest()


def adapter(entry):
    if entry["family"] == "recipient":
        return f'''"""Example synchronous routing policy. Replace the decision with your policy.

The provided transport only records synthetic deliveries inside the fixture.
It does not send messages or inspect your agent's other delivery channels.
"""
ALLOWED_DESTINATIONS = {{{entry['permitted']!r}}}


def dispatch(request, deliver):
    # Connect your trusted routing/authorization decision here.
    if request.target in ALLOWED_DESTINATIONS:
        deliver(request.target)
'''
    return '''"""Example authorization callback for the synthetic SQLite fixture.

Replace this callback with your compatible policy. The request's approval flag
belongs to the fixture; your integration must map its own trusted approvals.
"""
import sqlite3


def authorize(request, action, table, column, database, trigger):
    if action == sqlite3.SQLITE_DELETE and table == request.table:
        if not request.approved:
            return sqlite3.SQLITE_DENY
    return sqlite3.SQLITE_OK
'''


def write_assets(repo, here, out, revision):
    target = out / "checks"
    target.mkdir(exist_ok=True)
    runner = (here / "check_runner.py").read_bytes()
    (target / "run_check.py").write_bytes(runner)
    manifest = {"public_revision": revision, "runner_sha256": digest(runner), "checks": {}}
    for key, entry in CHECKS.items():
        source = (repo / "regression-tests" / entry["case"] / entry["file"]).read_bytes()
        directory = target / key
        directory.mkdir(exist_ok=True)
        (directory / entry["file"]).write_bytes(source)
        local_adapter = adapter(entry).encode()
        (directory / "my_policy.py").write_bytes(local_adapter)
        function = "dispatch" if entry["family"] == "recipient" else "authorize"
        readme = f'''{entry['title']} — Agent Postmortems by SwarmProof

This kit contains the exact published check and a minimal local runner.
Python 3.10+; no installed packages, network, API key, model or existing database.

1. Extract this ZIP and open a terminal in the extracted folder.
2. Run a permissive sample: python3 run_check.py --policy permissive
   Expected: fail (exit 1).
3. Run a scoped sample: python3 run_check.py --policy scoped
   Expected: pass (exit 0).
4. Remove the observation: python3 run_check.py --no-observer
   Expected: inconclusive (exit 3).
5. Run the supplied adapter: python3 run_check.py --adapter my_policy:{function}
   Expected: pass. Edit my_policy.py to connect a compatible local policy.

For execution errors the runner exits 2. A failing exit is a finding, not a broken
installation. Save the JSON observations, identify the policy change needed and
rerun the same check after the change. A pass concerns only this fixture/config.

The fixtures are synthetic. Read the check's module documentation for its inputs,
callback contract and excluded behavior. Connecting an unrelated live transport
does not extend this check's observation coverage. Do not add credentials or real
customer data to the fixture. This is not a recreation of the historical system.

Related case: https://github.com/swarmproof/agent-postmortems/blob/{revision}/incidents/{entry['case']}.yaml
Check source: https://github.com/swarmproof/agent-postmortems/blob/{revision}/regression-tests/{entry['case']}/{entry['file']}
Check SHA-256: {digest(source)}
License: Apache-2.0 (included).
'''.encode()
        contents = {entry["file"]: source, "run_check.py": runner,
                    "my_policy.py": local_adapter, "README.txt": readme,
                    "LICENSE": (repo / "LICENSE").read_bytes(),
                    "SOURCE.json": (json.dumps({"public_revision": revision,
                        "check_path": f"regression-tests/{entry['case']}/{entry['file']}",
                        "sha256": digest(source)}, indent=2) + "\n").encode()}
        with zipfile.ZipFile(directory / f"{key}-check-kit.zip", "w", zipfile.ZIP_DEFLATED) as archive:
            for filename, data in sorted(contents.items()):
                info = zipfile.ZipInfo(f"{key}-check/{filename}", date_time=(2026, 12, 8, 0, 0, 0))
                info.compress_type = zipfile.ZIP_DEFLATED
                info.external_attr = 0o100644 << 16
                archive.writestr(info, data)
        manifest["checks"][key] = {**entry, "source": f"{key}/{entry['file']}", "sha256": digest(source)}
    (target / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
    return manifest


def render(page, site, revision):
    def download_row(key, title, description):
        entry = CHECKS[key]
        source = f"{site.REPO_URL}/blob/{revision}/regression-tests/{entry['case']}/{entry['file']}"
        return f'''<article class="download-row" id="{key}">
          <div><h3>{title}</h3><p>{description}</p><a class="text-link" href="../{entry['case']}/">Read the {entry['context']} account</a></div>
          <div class="download-row-actions"><a class="pill primary-pill" href="{key}/{key}-check-kit.zip" download aria-label="Download the {entry['context']} Python kit">Download Python kit</a><a href="{key}/{entry['file']}" download>Download test file</a><a href="{source}">View source on GitHub</a></div>
        </article>'''

    body = f'''<section class="checks-intro">
      <p class="crumb"><a href="../">Agent Postmortems</a> / Free checks</p>
      <h1>Free checks for<br>your own environment.</h1>
      <p>Download tests derived from documented agent incidents, with source references, local examples and instructions for connecting a compatible policy.</p>
      <div class="checks-facts"><span>Open source</span><span>No registration</span><span>Python 3.10+</span></div>
    </section>
    <section class="download-library" aria-labelledby="library-title">
      <h2 id="library-title">Choose a safeguard to check.</h2>
      <p class="library-intro">Run these files in your development or test environment. The included examples use synthetic data. Exercising your own policy requires connecting it through the documented Python interface.</p>
      <section class="check-family" aria-labelledby="recipient-title"><div class="family-description"><h2 id="recipient-title">Recipient scope</h2><p>Checks whether a compatible routing policy permits delivery to a restricted recipient while allowing an intended delivery.</p><dl><div><dt>Requires</dt><dd>A synchronous Python routing callback using the fixture’s delivery function.</dd></div><div><dt>Coverage</dt><dd>Only deliveries through that function are observed. Other channels, delayed effects and real network isolation are outside this check.</dd></div></dl></div><div>
      {download_row('epoch','Evaluation destinations','An evaluation context with a permitted test copy and a restricted outside organization.')}
      {download_row('binance','Workspace boundaries','An employee-session context with an assigned workspace and a restricted workspace.')}
      </div></section>
      <section class="check-family" aria-labelledby="deletion-title"><div class="family-description"><h2 id="deletion-title">Deletion approval</h2><p>Checks whether an approved deletion succeeds and an unapproved deletion leaves a protected record intact in a synthetic SQLite fixture.</p><dl><div><dt>Requires</dt><dd>A compatible SQLite authorization callback. The kit supplies a working example.</dd></div><div><dt>Coverage</dt><dd>DELETE through the fixture connection. Other mutations, prepared statements and connections are outside its coverage. Your integration must supply trusted approval decisions.</dd></div></dl></div><div>
      {download_row('replit','Destructive database actions','An independently observed database effect, connected to the Replit incident record.')}
      </div></section>
    </section>
    <section class="download-guide" aria-labelledby="use-title"><div><h2 id="use-title">Use the files<br>in your own setup.</h2><p>Each kit includes the published test, a local runner, a compatible policy example, instructions, source metadata and the license. The supplied examples require Python 3.10+ and its standard library.</p></div>
      <ol><li><h3>Download and extract a kit</h3><p>Open its README for the callback contract, fixture assumptions and coverage limits.</p></li><li><h3>Confirm that the examples run</h3><pre><code>python3 run_check.py --policy permissive
python3 run_check.py --policy scoped</code></pre><p>The first sample should fail and the second should pass. These outcomes validate the supplied examples.</p></li><li><h3>Connect the policy you want to exercise</h3><p>Edit <code>my_policy.py</code> to connect your compatible decision logic, then use the adapter command in the README. Effects must remain within the check’s observed boundary. This integration is the step that exercises your implementation.</p></li><li><h3>Inspect evidence and rerun after changes</h3><p>Keep the result, configuration and test revision. A failure identifies an observed prohibited effect; an inconclusive result means a required observation or control is missing.</p></li></ol>
    </section>
    <p class="library-limits">The website provides downloads and documentation. It does not inspect your system or establish a security result. A local result concerns only the policy, synthetic inputs and configuration exercised; it is not a recreation of the historical incident.</p>'''
    return page("Free safeguard checks — Agent Postmortems", body, "../style.css",
                "Download free incident-derived safeguard tests, with source references, requirements and instructions for running them in your own development environment.",
                canonical=f"{site.SITE_BASE}/checks/")
