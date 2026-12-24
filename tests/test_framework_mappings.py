"""Contracts for edition-specific OWASP mapping derivation and crosswalk integrity."""
from __future__ import annotations

import copy
import importlib.util
from pathlib import Path

import pytest
import yaml

REPO = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("apply_mappings", REPO / "scripts/apply_mappings.py")
apply = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(apply)
CROSSWALK = yaml.safe_load(apply.CROSSWALK.read_text())
TAXONOMY = yaml.safe_load(apply.TAXONOMY.read_text())


def record(primary, *chain):
    return {
        "primary_failure_class": primary,
        "failure_classes": [{"class": c, "subclass": s} for c, s in chain],
    }


def derive(primary, *chain):
    return apply.derived_fields(record(primary, *chain), CROSSWALK)


def test_crosswalk_authority_and_editions():
    apply.validate_crosswalk(CROSSWALK, TAXONOMY)
    definitions = CROSSWALK["frameworks"]
    assert definitions["owasp_llm"]["edition"] == "2025"
    assert definitions["owasp_llm"]["ids"]["LLM06"] == "Excessive Agency"
    assert definitions["owasp_llm_2026"]["ids"]["LLM06"] == "Unbounded Consumption"
    assert definitions["owasp_llm_2026"]["ids"]["LLM03"] == "Excessive Agency"
    assert definitions["owasp_asi_2026"]["edition"] == "2026"


def test_legacy_primary_and_chain_remain_separate_from_current_edition():
    result = derive("excessive-agency", ("cost-blowup", "token-spiral"), ("excessive-agency", "scope-creep"))
    assert result == {
        "mappings": {"owasp_llm": ["LLM06", "LLM10"], "owasp_agentic": ["T3", "T4"]},
        "mappings_versioned": {"owasp_llm_2026": ["LLM03", "LLM06"], "owasp_asi_2026": ["ASI03"]},
    }


@pytest.mark.parametrize("failure,legacy,new", [
    ("prompt-injection", "LLM01", "LLM01"),
    ("data-exfiltration", "LLM02", "LLM02"),
    ("supply-chain-compromise", "LLM03", "LLM04"),
    ("memory-context-poisoning", "LLM04", "LLM05"),
    ("insecure-output", "LLM05", "LLM10"),
    ("excessive-agency", "LLM06", "LLM03"),
    ("hallucination", "LLM09", "LLM07"),
    ("runaway-loop", "LLM10", "LLM06"),
])
def test_semantic_codes(failure, legacy, new):
    result = derive(failure)
    assert result["mappings"]["owasp_llm"] == [legacy]
    assert result["mappings_versioned"]["owasp_llm_2026"] == [new]


@pytest.mark.parametrize("failure,subclass,expected", [
    ("goal-misalignment", "goal-hijack", "ASI01"),
    ("multi-agent-failure", "cascade", "ASI08"),
    ("cost-blowup", "tool-call-spiral", "ASI02"),
])
def test_subclass_precision(failure, subclass, expected):
    assert expected not in derive(failure)["mappings_versioned"].get("owasp_asi_2026", [])
    result = derive(failure, (failure, subclass))
    assert expected in result["mappings_versioned"]["owasp_asi_2026"]
    assert result["mappings"] == derive(failure)["mappings"]


def test_hidden_context_only_when_specific_subclass():
    assert derive("jailbreak")["mappings_versioned"]["owasp_llm_2026"] == ["LLM01"]
    assert derive("jailbreak", ("jailbreak", "system-prompt-leak"))["mappings_versioned"]["owasp_llm_2026"] == ["LLM01", "LLM08"]


@pytest.mark.parametrize("failure", ["task-failure", "other", "double-side-effect", "autonomous-misuse", "reward-hacking"])
def test_no_forced_current_mapping(failure):
    assert derive(failure)["mappings_versioned"] == {}


def test_multi_agent_deadlock_not_automatically_a_cascade():
    assert derive("multi-agent-failure", ("multi-agent-failure", "deadlock"))["mappings_versioned"] == {}


def test_invalid_crosswalk_rejected():
    wrong = copy.deepcopy(CROSSWALK)
    wrong["classes"]["prompt-injection"]["owasp_asi_2026"] = ["ASI99"]
    with pytest.raises(ValueError, match="unknown framework ID"):
        apply.validate_crosswalk(wrong, TAXONOMY)
    wrong = copy.deepcopy(CROSSWALK)
    wrong["subclasses"]["jailbreak"]["invented"] = {"owasp_llm_2026": ["LLM08"]}
    with pytest.raises(ValueError, match="unknown subclass"):
        apply.validate_crosswalk(wrong, TAXONOMY)
    wrong = copy.deepcopy(CROSSWALK)
    wrong["subclasses"]["jailbreak"]["system-prompt-leak"]["owasp_llm"] = ["LLM07"]
    with pytest.raises(ValueError, match="disallowed framework"):
        apply.validate_crosswalk(wrong, TAXONOMY)


def test_reconciliation_check_is_nonmutating_and_write_idempotent():
    data = apply.CommentedMap(record("excessive-agency"))
    wanted = apply.derived_fields(data, CROSSWALK)
    assert apply.sync_fields(data, wanted, check=True)
    assert "mappings_versioned" not in data
    assert apply.sync_fields(data, wanted)
    assert not apply.sync_fields(data, wanted)
    data["mappings_versioned"]["owasp_llm_2026"] = ["LLM06"]
    assert apply.sync_fields(data, wanted, check=True)
    assert data["mappings_versioned"]["owasp_llm_2026"] == ["LLM06"]
    assert apply.sync_fields(data, wanted)
    assert data["mappings_versioned"]["owasp_llm_2026"] == ["LLM03"]
    assert not apply.sync_fields(data, wanted, check=True)


def test_corpus_fields_match_current_crosswalk():
    paths = sorted(p for p in apply.INCIDENTS_DIR.glob("*.yaml") if not p.name.startswith("_"))
    assert paths
    for path in paths:
        data = yaml.safe_load(path.read_text())
        for field, expected in apply.derived_fields(data, CROSSWALK).items():
            assert data.get(field, {}) == expected, f"stale {field} in {path.name}"
            if not expected:
                assert field not in data, f"empty {field} in {path.name}"
