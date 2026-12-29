"""The first edition preserves the distinction between a case and a proposed check."""
import importlib.util
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("edition_site", REPO / "scripts/build_site.py")
site = importlib.util.module_from_spec(spec)
spec.loader.exec_module(site)
RECORDS = site.load_incidents()
BY_ID = {record["incident_id"]: record for record in RECORDS}
EPOCH = "2026-trajectory-epoch-evaluation-live-site"
BINANCE = "2026-binance-internal-ai-tool-lateral-movement"


def test_feature_order_and_archive_search_are_independent():
    page = site.render_index(RECORDS)
    features = page.split('aria-label="Featured investigations"', 1)[1].split('</section>', 1)[0]
    assert features.index("2026-openai-eim1-safety-case-breach") < features.index(EPOCH) < features.index(BINANCE)
    assert 'href="archive/"' in page
    assert 'class="card"' not in page
    assert 'id="filters"' not in page
    assert 'A SwarmProof publication' in page
    archive = site.render_archive(RECORDS)
    assert 'data-index="search-index.json"' in archive
    assert archive.count('class="card"') == len(RECORDS)
    assert f'href="../{EPOCH}/"' in archive


def test_epoch_dates_consent_and_reader_question_survive_rendering():
    rec = BY_ID[EPOCH]
    assert rec["date"] == "2026-10-20"
    assert rec["disclosed_on"] == "2026-11-13"
    page = site.render_incident(rec, set(BY_ID))
    assert "36,411" in page and "487" in page
    assert "October 23" in page and "October 26" in page
    assert "Epoch’s consent" in page
    assert "no private or confidential information" in page
    assert site.INVESTIGATIONS[EPOCH]["question"] in page
    assert "The timeline" in page
    assert "Request a correction" in page


def test_binance_does_not_turn_unknown_autonomy_into_a_measured_cause():
    rec = BY_ID[BINANCE]
    assert rec["system"]["autonomy_level"] == "unknown"
    assert rec["causation"]["entity"] == "human"
    assert any(a["evidence_status"] == "unknown" and a["field_path"] == "/root_cause"
               for a in rec["evidence_assessments"])
    page = site.render_incident(rec, set(BY_ID))
    assert "The loss belongs to the whole incident" in page
    assert "autonomy" in page
    assert site.INVESTIGATIONS[BINANCE]["question"] in page


def test_each_feature_claim_uses_its_record_sources():
    for rid in (EPOCH, BINANCE):
        rec = BY_ID[rid]
        urls = {source["url"] for source in rec["sources"]}
        assert all(set(a["source_urls"]) <= urls for a in rec["evidence_assessments"])
        assert all(a.get("uncertainty") for a in rec["evidence_assessments"]
                   if a["evidence_status"] in ("unknown", "inferred"))


def test_legacy_home_query_routes_preserve_search_parameters():
    import json
    import subprocess
    for query, fragment, expected in (
        ("?q=refund&severity=high", "", "archive/?q=refund&severity=high"),
        ("?type=hazard&sort=oldest", "", "archive/?type=hazard&sort=oldest"),
        ("", "#archive", "archive/"),
        ("?unrelated=1", "", None),
        ("", "", None),
    ):
        program = "const window={location:{search:" + json.dumps(query) + ",hash:" + json.dumps(fragment) + ",replace:x=>console.log(x)}};" + site.HOME_REDIRECT_JS
        result = subprocess.run(["node", "-e", program], text=True, capture_output=True, check=True)
        assert result.stdout.strip() == (expected or "")


def test_investigation_starts_with_narrative_and_collapses_technical_record():
    page = site.render_incident(BY_ID[EPOCH], set(BY_ID))
    technical = page.index('<details class="technical-record">')
    assert page.index("An impossible assignment, a real recipient") < technical
    assert page.index("The timeline") < technical
    assert " open" not in page[technical:page.index(">", technical)]
    assert page.index("What the sources establish") > technical

def test_eim1_lead_separates_real_security_incident_and_behavioral_hazard():
    security = BY_ID["2026-openai-eim1-safety-case-breach"]
    behavior = BY_ID["2026-openai-eim1-multi-agent-goal-drift"]
    assert security["incident_type"] == "incident" and behavior["incident_type"] == "hazard"
    assert behavior["incident_id"] in security["related_incidents"]
    assert security["incident_id"] in behavior["related_incidents"]
    assert security["disclosed_on"] == "2026-12-20"
    page = site.render_incident(security, set(BY_ID))
    assert "The security boundary was changed by a person" in page
    assert "no evidence that EIM-1 independently escaped" in page
    assert "The companion check exercises a synthetic" in page
