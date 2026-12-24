# ADR-0013 — Edition-specific external-framework mappings

Status — accepted implementation for review, 24 December 2026.

## Context

External code meanings can change even when identifiers stay the same. The
OWASP LLM Top 10 2026 edition moved excessive agency from LLM06 to LLM03
and assigned LLM06 to unbounded consumption. Reinterpreting the existing
`mappings.owasp_llm` field would silently break consumers. The OWASP Agentic
Applications Top 10 is also distinct from the legacy Agentic T-series.

## Decision

Preserve the legacy `mappings` block and the frozen v1 download contract.
Introduce `mappings_versioned` as an optional source-record extension with
editioned child keys (`owasp_llm_2026` and `owasp_asi_2026`), derived
deterministically from native failure classes and subclasses. Publish it in
`incidents.v2.json`, along with the matching enriched schema and release-pinned
crosswalk asset. Keep `taxonomy_version`, `schema_version`, v1 and v2 envelope
versions unchanged as this is an additive source extension with a compatible v1
projection (ADR-0012).

A new edition never silently redefines existing identifiers. The crosswalk
carries edition and version metadata. Reference mappings are partial, and
case-specific technique attribution requires independent evidence. A monthly
release-signal monitor reports changed or unavailable signals for human review;
it never edits records or the crosswalk. See [FRAMEWORK-MAPPINGS.md](../docs/FRAMEWORK-MAPPINGS.md).

## Consequences

Existing pinned consumers receive their original v1 fields and semantics.
Strict enriched readers pin the new matching release schema; unqualified LLM
codes from different editions must never be compared. Crosswalk release
maintenance is separate from native taxonomy governance. Historical release
assets remain reproducible.
