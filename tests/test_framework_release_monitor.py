"""Offline release-monitor tests: stable parsers, fail-visible, deterministic reports."""
import importlib.util
from pathlib import Path
import sys
from urllib.error import URLError

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "scripts/check_framework_releases.py"
SPEC = importlib.util.spec_from_file_location("framework_release_monitor", SCRIPT)
monitor = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = monitor
SPEC.loader.exec_module(monitor)


def responses(llm="2026", asi="2026", atlas=None):
    if atlas is None:
        crosswalk = monitor.yaml.safe_load(monitor.CROSSWALK.read_text())
        atlas = crosswalk["frameworks"]["mitre_atlas"]["release_url"].rsplit("/", 1)[-1]
    return {
        monitor.LLM_README: f"> **Current release: {llm} — published August 4, 2026.**\nPrevious release: 2025",
        monitor.ASI_ARCHIVE: '<a href="/events/agentic-security-summit-2028/">A conference</a>',
        monitor.ASI_ARCHIVE_PAGE_2: (
            f'<a href="https://genai.owasp.org/resource/owasp-top-10-for-agentic-applications-for-{asi}/">'
            "Official publication</a>"
        ),
        monitor.ATLAS_LATEST: f'{{"tag_name":"{atlas}","draft":false,"prerelease":false}}',
    }


def test_current_baseline_and_deterministic_report():
    observed = monitor.read_signals(responses().__getitem__)
    assert [s.status for s in observed] == ["unchanged"] * 3
    assert monitor.render(observed) == monitor.render(monitor.read_signals(responses().__getitem__))
    assert "never edits" in monitor.render(observed)


def test_changed_editions_and_unrelated_years():
    signals = monitor.read_signals(responses(llm="2027", asi="2027", atlas="v2027.01").__getitem__)
    assert [s.status for s in signals] == ["changed"] * 3
    assert [s.observed for s in signals] == ["2027", "2027", "v2027.01"]


def test_missing_or_ambiguous_signals_are_not_passed():
    pages = responses()
    pages[monitor.LLM_README] = "Historical release 2026"
    pages[monitor.ATLAS_LATEST] = "invalid JSON"

    def get(url):
        if url == monitor.ASI_ARCHIVE_PAGE_2:
            raise URLError("offline")
        return pages[url]

    signals = monitor.read_signals(get)
    assert [s.status for s in signals] == ["unavailable"] * 3
    assert "Unknown" in monitor.render(signals)
    with pytest.raises(ValueError):
        monitor.llm_edition("Current release: 2026\nCurrent release: 2027")


def test_asi_archive_newest_official_publication_wins():
    assert monitor.asi_edition(
        '<a href="/resource/owasp-top-10-for-agentic-applications-for-2027/">',
        '<a href="/top-10-for-agentic-applications-2026/">',
    ) == "2027"
    with pytest.raises(ValueError):
        monitor.asi_edition("/resource/agentic-security-summit-2028/")


def test_atlas_calendar_alias_and_unpublished_release():
    assert monitor.atlas_edition(
        '{"tag_name":"v6.2.0","name":"Release v6.2.0 / v2026.11","draft":false,"prerelease":false}'
    ) == "v2026.11"
    with pytest.raises(ValueError):
        monitor.atlas_edition('{"tag_name":"v2026.12","prerelease":true}')
