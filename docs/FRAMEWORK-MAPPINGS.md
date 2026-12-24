# External framework mappings — editions and maintenance

Native classifications in [`schema/taxonomy.yaml`](../schema/taxonomy.yaml) are the authority
for incident records. External security frameworks provide additional reference points,
not new incident facts. Our [crosswalk](../schema/framework-mappings.yaml) is independently
maintained, partial, and versioned; it does not imply endorsement by the framework publishers.

## Editions and provenance

| Record field | Edition or snapshot reviewed | Publisher source |
|---|---|---|
| `mappings.owasp_llm` | OWASP LLM Top 10 (2025), legacy compatibility | [2025 publication](https://genai.owasp.org/resource/owasp-top-10-for-llm-applications-2025/) |
| `mappings.owasp_agentic` | OWASP Agentic Threats & Mitigations T-series, legacy compatibility | [Threats and Mitigations](https://genai.owasp.org/resource/agentic-ai-threats-and-mitigations/) |
| `mappings.mitre_atlas` | ATLAS v2026.12 release notes reviewed, partial legacy crosswalk | [v2026.12 release](https://github.com/mitre-atlas/atlas-data/releases/tag/v2026.12) |
| `mappings_versioned.owasp_llm_2026` | OWASP LLM Top 10 (2026) | [2026 list](https://genai.owasp.org/top-10-for-llm-applications-2026/), [canonical repository](https://github.com/GenAI-Security-Project/GenAI-LLM-Top10) |
| `mappings_versioned.owasp_asi_2026` | OWASP Agentic Applications Top 10 (2026) | [2026 list](https://genai.owasp.org/top-10-for-agentic-applications-2026/) |

The 2025 LLM and legacy Agentic T-series fields are deliberately kept as compatibility
namespaces: `LLM06` has not changed meaning within `mappings.owasp_llm`. Conversely,
`LLM06` within `mappings_versioned.owasp_llm_2026` denotes unbounded consumption.
The 2026 OWASP Agentic Top 10 is distinct from the T-series threats guide; it is not
a simple renumbering of its threat IDs.

The crosswalk supplies a union of applicable class/subclass mappings along the failure
chain. The original `mappings` values are stable; the editioned mappings appear only
in source YAML and the enriched `incidents.v2.json` export, not in any of the original
three v1 feeds. Use a release's matching schema and verified crosswalk file when interpreting
the records. A crosswalk-only change does not change taxonomy 1.0 or the record's
date, confidence, evidence or severity.

### Coverage and limits (reviewed 2026-12-24)

At the time of this review, of 181 records, 169 carry a new OWASP LLM 2026 mapping,
134 carry an OWASP Agentic Top 10 2026 mapping, and 12 carry neither. These are
coverage counts of derived cross-references, not a measure of incident prevalence.

This 2026 refresh is intentionally not a blanket recoding of the older LLM/Agentic IDs.
For example, the 2026 LLM model-poisoning category includes persistent memory/RAG
corruption ([LLM05:2026](https://genai.owasp.org/llm2026/llm052026-data-and-model-poisoning/));
the separate vector/embedding category is narrower
([LLM09:2026](https://genai.owasp.org/llm2026/llm092026-vector-and-embedding-weaknesses/)).
Not every RAG poisoning case should therefore be mapped to LLM09, nor should every failure in
a multi-agent system be mapped to insecure inter-agent communication. A missing correspondence
means only that the crosswalk has no sufficiently precise match; it is not proof that the risk
did not occur. The same applies to classes or subclasses without current framework mappings.

MITRE ATLAS v2026.11 adds, among others, output-component manipulation techniques
(AML.T0067.001–.003), AI model poisoning (AML.T0147 and its sub-techniques) and malicious
code in AI artifacts (AML.T0148). These are useful candidate references for a case-level
review, but a native failure class does not establish the specific attack technique.
Do not force these onto the entire corpus. The existing MITRE mapping identifiers and their
historical labels remain unchanged for compatibility; the reviewed release uses updated
labels for AML.T0053 (AI Agent Tool Invocation) and AML.T0024 (Exfiltration via AI Inference
API). Their semantic scope merits case-specific review before changing assignments.
The [v2026.12 release](https://github.com/mitre-atlas/atlas-data/releases/tag/v2026.12),
published on 23 December, adds jailbreak sub-techniques AML.T0054.000/.001 and
AML.T0154–AML.T0157, and revises AML.T0051 and AML.T0054. Its release notes were
reviewed on 24 December; class-derived legacy mappings are not a case-level audit.
Track the evidence-based review separately in [issue #240](https://github.com/swarmproof/agent-postmortems/issues/240).

Other relevant resources were considered but are not mapped in this revision:
[NIST AI 600-1](https://nvlpubs.nist.gov/nistpubs/AI/NIST.AI.600-1.pdf) describes
generative AI risk management, [OWASP Agent Control Standard](https://genai.owasp.org/resource/agent-control-standard-acs/)
addresses controls at runtime, and [OWASP AIVSS v1.0](https://aivss.owasp.org/) (published 22 December 2026) concerns
vulnerability severity scoring. A risk-management or control framework, or a scoring system,
is not automatically a failure taxonomy. Consider separately scoped, evidence-based
control/technique/scoring layers where an adopter needs them instead of forcing a crosswalk.

## Maintenance workflow

**Owner:** repository maintainers. **Cadence:** monthly and whenever a publisher release,
consumer interoperability issue, or an incorrect correspondence is reported.

[`framework-review.yml`](../.github/workflows/framework-review.yml) reads public,
publisher-controlled release signals, via [`scripts/check_framework_releases.py`](../scripts/check_framework_releases.py):

- [OWASP LLM canonical README](https://github.com/GenAI-Security-Project/GenAI-LLM-Top10)
  — current release declaration.
- [OWASP Agentic initiative publication archive](https://genai.owasp.org/initiative_name/agentic-security/)
  — edition-bearing publication links on the two most recent archive pages.
- [MITRE ATLAS releases](https://github.com/mitre-atlas/atlas-data/releases)
  — latest published release tag.

The job reports expected and observed editions. Missing, malformed or unreachable release
signals require review, not a fabricated current edition. The checker is a release-signal
monitor, not a comprehensive crawler; same-edition edits, moved URLs, or new releases announced
elsewhere can escape automatic detection. A maintainer should also check the linked publisher
sources in every monthly review. A new signal produces one deduplicated bot-owned tracking
issue and a workflow summary. The same alert is not reposted every run; the bot does not
change a human-authored issue. This job never changes corpus files or merges PRs.

Local command (network access needed):

```bash
uv run scripts/check_framework_releases.py
```

If a release signal changes:

1. Confirm the edition and release source with the publisher; read changelog and migration notes.
2. Decide whether the scope or ID meaning changed. Record the evidence and a crosswalk version
   increment if needed. Keep legacy namespaces unchanged; add an explicitly editioned namespace
   for meanings that differ. New optional source fields must be declared in SCHEMA.md and the schema.
3. Review all native classes and narrower subclasses. Add only defensible correspondence;
   document exclusions and uncertainty. Do not map merely because a new risk label looks similar.
4. Regenerate the derived blocks, check strict v1 compatibility and enriched v2 validation,
   and verify site search uses edition-qualified identifiers.

   ```bash
   uv run scripts/apply_mappings.py
   uv run scripts/apply_mappings.py --check
   uv run scripts/validate.py
   uv run --with pytest --with pyyaml --with jsonschema --with ruamel.yaml --with requests pytest -q
   ```

5. Open a reviewed PR with updated docs, tests, crosswalk metadata, and baseline declarations
   (if a publisher edition or ATLAS reviewed tag changed). The publication workflow regenerates
   exports after merge. Do not hand-edit or commit generated exports in an incident PR.
6. Cut a verified tagged release with the crosswalk, schemas, manifest and checksums;
   follow [RELEASING.md](./RELEASING.md), and notify relevant downstream users after publication.
   Do not imply that downstream adoption has already happened or that a release exists before it is cut.
