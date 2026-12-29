"""Report index intake, legacy source deduplication and recency ranking."""
import datetime
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import discover_incidents as d

def test_openai_disclosure_index_extracts_only_detail_links():
    index = "https://openai.com/safety-alignment/misalignment-reports/"
    html = '''<a href="/safety-alignment/misalignment-reports/goal-drift/?x=1">
      <span>Unexpected goal drift</span><span>First posted: Dec 20, 2026</span>
      <span>Last updated: Dec 23, 2026</span></a>
      <a href="https://evil.example/safety-alignment/misalignment-reports/foo/">No</a>
      <a href="/safety-alignment/misalignment-reports/">Index</a>'''
    result = d.parse_disclosure_index(html, index)
    assert len(result) == 1
    assert result[0]["date"] == "2026-12-20"
    assert result[0]["url"] == index + "goal-drift/"
    assert d.url_key("https://alignment.openai.com/misalignment-reports/goal-drift/") == d.url_key(result[0]["url"])

def test_disclosures_and_recent_results_rank_first():
    def item(source, date, relevance):
        return dict(source=source, date=date, relevance=relevance, likely_duplicate=False, url=source)
    old = item("rss", "2024-10-01", 10)
    recent = item("rss", "2026-12-23", 2)
    disclosure = item("disclosure", "", 0)
    today = datetime.date(2026, 12, 29)
    assert sorted([old, recent, disclosure], key=lambda x: d.candidate_rank(x, 14, today)) == [disclosure, recent, old]
