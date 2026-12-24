#!/usr/bin/env python3
# /// script
# requires-python = ">=3.10"
# dependencies = ["pyyaml"]
# ///
"""Read publisher-controlled release signals and generate a human-review report.

No framework or corpus changes are made, even when a newer edition is detected.
The GitHub Actions caller owns notification deduplication, not this script.
"""
from __future__ import annotations

import argparse
from dataclasses import dataclass
import json
from pathlib import Path
import re
from typing import Callable
from urllib.error import URLError
from urllib.request import Request, urlopen

import yaml

ROOT = Path(__file__).resolve().parents[1]
CROSSWALK = ROOT / "schema/framework-mappings.yaml"
LLM_README = "https://raw.githubusercontent.com/GenAI-Security-Project/GenAI-LLM-Top10/main/README.md"
ASI_ARCHIVE = "https://genai.owasp.org/initiative_name/agentic-security/"
ASI_ARCHIVE_PAGE_2 = ASI_ARCHIVE + "page/2/"
ATLAS_LATEST = "https://api.github.com/repos/mitre-atlas/atlas-data/releases/latest"
MAX_RESPONSE = 2 * 1024 * 1024
YEAR = re.compile(r"20[0-9]{2}")
ATLAS_TAG = re.compile(r"v(?:20[0-9]{2}\.[0-9]{2}(?:\.[0-9]+)?|[0-9]+\.[0-9]+\.[0-9]+)")


@dataclass(frozen=True)
class Signal:
    name: str
    expected: str
    observed: str | None
    sources: tuple[str, ...]

    @property
    def status(self) -> str:
        if self.observed is None:
            return "unavailable"
        return "unchanged" if self.expected == self.observed else "changed"


def fetch(url: str) -> str:
    request = Request(url, headers={"User-Agent": "SwarmProof-framework-review/1.0"})
    with urlopen(request, timeout=20) as response:
        data = response.read(MAX_RESPONSE + 1)
    if len(data) > MAX_RESPONSE:
        raise ValueError("Response exceeds limit")
    return data.decode("utf-8")


def llm_edition(markdown: str) -> str:
    # Only the upstream's explicit declaration, not a year elsewhere in old history.
    text = markdown.replace("*", "").replace("_", "")
    matches = set(re.findall(r"(?im)^[ \t]*(?:>[ \t]*)?Current release\s*:\s*(20[0-9]{2})\b", text))
    if len(matches) != 1:
        raise ValueError("Missing or ambiguous current LLM release declaration")
    return matches.pop()


def asi_edition(*archive_pages: str) -> str:
    # Match edition-bearing official publication URL slugs, not dates in
    # unrelated conference notices, blog posts, or crosswalks.
    editions = {
        edition
        for page in archive_pages
        for edition in re.findall(
            r"/(?:resource/owasp-)?top-10-for-agentic-applications(?:-for)?-(20[0-9]{2})"
            r"(?=/|[\x22\x27?#\s]|$)", page, flags=re.IGNORECASE
        )
    }
    if not editions:
        raise ValueError("No edition-bearing Agentic Top 10 publication link")
    return max(editions)


def atlas_edition(payload: str) -> str:
    obj = json.loads(payload)
    if not isinstance(obj, dict):
        raise ValueError("Unexpected release payload")
    tag = obj.get("tag_name")
    if not isinstance(tag, str) or not ATLAS_TAG.fullmatch(tag):
        raise ValueError("Missing or unrecognized latest ATLAS release tag")
    if obj.get("draft") or obj.get("prerelease"):
        raise ValueError("Unexpected unpublished ATLAS release")
    # ATLAS may publish the semantic-version tag and calendar-version tag for
    # the same release. Prefer a declared calendar alias in the release name if
    # the tag itself is semantic, otherwise flag an edition change for review.
    if not re.fullmatch(r"v20[0-9]{2}\.[0-9]{2}(?:\.[0-9]+)?", tag):
        name = obj.get("name")
        if isinstance(name, str):
            aliases = set(re.findall(r"\bv20[0-9]{2}\.[0-9]{2}(?:\.[0-9]+)?\b", name))
            if len(aliases) == 1:
                return aliases.pop()
    return tag


def read_signals(get: Callable[[str], str] = fetch) -> list[Signal]:
    frameworks = yaml.safe_load(CROSSWALK.read_text())["frameworks"]
    llm = str(frameworks["owasp_llm_2026"]["edition"])
    asi = str(frameworks["owasp_asi_2026"]["edition"])
    atlas = frameworks["mitre_atlas"]["release_url"].rsplit("/", 1)[-1]
    if not YEAR.fullmatch(llm) or not YEAR.fullmatch(asi) or not ATLAS_TAG.fullmatch(atlas):
        raise ValueError("Invalid local framework baselines")
    checks = (
        ("OWASP LLM Top 10", llm, (LLM_README,), llm_edition),
        ("OWASP Agentic Applications Top 10", asi, (ASI_ARCHIVE, ASI_ARCHIVE_PAGE_2), asi_edition),
        ("MITRE ATLAS", atlas, (ATLAS_LATEST,), atlas_edition),
    )
    out = []
    for name, expected, sources, parse in checks:
        try:
            observed = parse(*(get(url) for url in sources))
        except (URLError, OSError, ValueError, UnicodeError):
            observed = None
        out.append(Signal(name, expected, observed, sources))
    return out


def render(signals: list[Signal]) -> str:
    # No wall-clock time or untrusted prose: a repeated result has exactly the
    # same body so notification deduplication is reliable.
    lines = [
        "## Security framework release signals",
        "",
        "| Framework | Reviewed baseline | Published signal | Status |",
        "|---|---|---|---|",
    ]
    for signal in signals:
        links = ", ".join(f"[source {i}]({url})" for i, url in enumerate(signal.sources, 1))
        lines.append(
            f"| {signal.name} ({links}) | {signal.expected} | {signal.observed or 'Unknown'} | {signal.status} |"
        )
    lines.extend([
        "",
        "A changed or unavailable signal needs human review; an unchanged signal is not proof",
        "that the publisher has not revised same-edition content. See",
        "[framework governance](https://github.com/swarmproof/agent-postmortems/blob/main/docs/FRAMEWORK-MAPPINGS.md).",
        "Review publisher notes before any changes. This job never edits mappings, records or exports.",
    ])
    return "\n".join(lines) + "\n"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--github-output", type=Path, help="Optional Actions output file")
    args = parser.parse_args()
    signals = read_signals()
    print(render(signals), end="")
    if args.github_output is not None:
        needed = any(signal.status != "unchanged" for signal in signals)
        with args.github_output.open("a") as handle:
            handle.write(f"review_needed={str(needed).lower()}\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
