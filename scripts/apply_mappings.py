#!/usr/bin/env python3
# /// script
# requires-python = ">=3.10"
# dependencies = ["pyyaml", "ruamel.yaml"]
# ///
"""Derive legacy and edition-explicit framework mappings from failure_classes.

Reads the class->framework crosswalk in schema/framework-mappings.yaml and, for every
incident, unions the framework ids across its failure classes (primary + chain) and
writes the result into separate `mappings` (legacy) and `mappings_versioned`
(edition-explicit) fields. Narrow subclass rules apply only to the latter field.
Uses ruamel.yaml round-trip to preserve existing record formatting. Idempotent.

Usage:
  uv run scripts/apply_mappings.py            # backfill all incidents
  uv run scripts/apply_mappings.py --check    # fail if any record's mappings are stale
"""
from __future__ import annotations

import sys
from pathlib import Path

import yaml
from ruamel.yaml import YAML
from ruamel.yaml.comments import CommentedMap, CommentedSeq

REPO = Path(__file__).resolve().parent.parent
INCIDENTS_DIR = REPO / "incidents"
CROSSWALK = REPO / "schema" / "framework-mappings.yaml"
FRAMEWORKS = ("owasp_llm", "owasp_agentic", "mitre_atlas")
VERSIONED_FRAMEWORKS = ("owasp_llm_2026", "owasp_asi_2026")
TAXONOMY = REPO / "schema" / "taxonomy.yaml"

rt = YAML()
rt.preserve_quotes = True
rt.width = 4096  # don't rewrap long block scalars
rt.indent(mapping=2, sequence=4, offset=2)  # match the corpus's "  - item" list style


def flow(items: list[str]) -> CommentedSeq:
    seq = CommentedSeq(items)
    seq.fa.set_flow_style()
    return seq


def agentic_key(tid: str):
    return int(tid[1:])


def derive(record: dict, classes: dict, frameworks=FRAMEWORKS, subclasses=None) -> dict:
    """Union framework IDs across primary and chained failures, plus optional subclass rules.

    Existing callers default to the historical mapping contract.
    """
    present = {record.get("primary_failure_class")}
    for fc in record.get("failure_classes", []) or []:
        present.add(fc.get("class"))
    present.discard(None)

    out: dict[str, list[str]] = {}
    for fw in frameworks:
        ids: set[str] = set()
        for c in present:
            ids |= set((classes.get(c) or {}).get(fw, []) or [])
        if subclasses:
            for fc in record.get("failure_classes", []) or []:
                rule = subclasses.get(fc.get("class"), {}).get(fc.get("subclass"), {})
                ids |= set(rule.get(fw, []) or [])
        if ids:
            out[fw] = sorted(ids, key=agentic_key) if fw == "owasp_agentic" else sorted(ids)
    return out


def insertion_index(keys: list[str]) -> int:
    for k in ("cwe", "cve", "external_ids"):
        if k in keys:
            return keys.index(k) + 1
    for k in ("related_incidents", "tags", "machine_export", "sources"):
        if k in keys:
            return keys.index(k)
    return len(keys)


def validate_crosswalk(crosswalk: dict, taxonomy: dict) -> None:
    """Check crosswalk references instead of silently minting bogus ids."""
    frameworks = crosswalk["frameworks"]
    classes = crosswalk["classes"]
    tax = {entry["name"]: set(entry["subclasses"]) for entry in taxonomy["classes"]}
    if set(classes) != set(tax):
        raise ValueError("crosswalk classes differ from the native taxonomy")
    if set(frameworks) != set(FRAMEWORKS + VERSIONED_FRAMEWORKS):
        raise ValueError("crosswalk framework definitions differ from supported frameworks")
    for fw in VERSIONED_FRAMEWORKS:
        if frameworks[fw].get("edition") != "2026":
            raise ValueError(f"{fw} must identify edition 2026")
        prefix = "ASI" if fw.startswith("owasp_asi_") else "LLM"
        if set(frameworks[fw]["ids"]) != {f"{prefix}{i:02d}" for i in range(1, 11)}:
            raise ValueError(f"{fw} must define exactly its ten published codes")

    def check(rule, allowed, where):
        for fw, ids in rule.items():
            if fw not in allowed:
                raise ValueError(f"{where}: unknown/disallowed framework {fw}")
            if not isinstance(ids, list) or len(ids) != len(set(ids)):
                raise ValueError(f"{where}: IDs must be a unique list")
            if set(ids) - set(frameworks[fw]["ids"]):
                raise ValueError(f"{where}: unknown framework ID for {fw}")

    for name, rule in classes.items():
        check(rule, FRAMEWORKS + VERSIONED_FRAMEWORKS, name)
    for name, rules in crosswalk.get("subclasses", {}).items():
        if name not in tax:
            raise ValueError(f"unknown subclass parent {name}")
        for subclass, rule in rules.items():
            if subclass not in tax[name]:
                raise ValueError(f"unknown subclass {name}/{subclass}")
            check(rule, VERSIONED_FRAMEWORKS, f"{name}/{subclass}")


def derived_fields(record: dict, crosswalk: dict) -> dict[str, dict]:
    classes = crosswalk["classes"]
    return {
        "mappings": derive(record, classes),
        "mappings_versioned": derive(
            record, classes, VERSIONED_FRAMEWORKS, crosswalk.get("subclasses", {})
        ),
    }


def sync_fields(data, wanted, check=False) -> bool:
    """Return whether either field is stale; optionally update it in-place."""
    stale = False
    for field, want in wanted.items():
        # Lack of applicable categories is represented by an absent field.
        have = dict(data.get(field) or {})
        if want == have and (want or field not in data):
            continue
        stale = True
        if check:
            continue
        if field in data:
            del data[field]
        if want:
            block = CommentedMap((fw, flow(ids)) for fw, ids in want.items())
            keys = list(data.keys())
            if field == "mappings_versioned" and "mappings" in data:
                idx = keys.index("mappings") + 1
            else:
                idx = insertion_index(keys)
            data.insert(idx, field, block)
    return stale


def main() -> int:
    check = "--check" in sys.argv
    crosswalk = yaml.safe_load(CROSSWALK.read_text())
    validate_crosswalk(crosswalk, yaml.safe_load(TAXONOMY.read_text()))
    stale, updated = [], 0

    for path in sorted(INCIDENTS_DIR.glob("*.yaml")):
        if path.name.startswith("_"):
            continue
        data = rt.load(path.read_text())
        if not sync_fields(data, derived_fields(data, crosswalk), check):
            continue
        if check:
            stale.append(path.name)
            continue
        with path.open("w") as buf:
            rt.dump(data, buf)
        updated += 1
        print(f"mapped: {path.name}")

    if check:
        if stale:
            print(f"STALE mappings ({len(stale)}): run scripts/apply_mappings.py")
            for n in stale:
                print(f"  {n}")
            return 1
        print("mappings up to date")
        return 0
    print(f"done — {updated} file(s) updated")
    return 0


if __name__ == "__main__":
    sys.exit(main())
