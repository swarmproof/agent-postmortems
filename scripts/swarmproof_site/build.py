#!/usr/bin/env python3
# /// script
# requires-python = ">=3.10"
# dependencies = ["pyyaml"]
# ///
"""Build the SwarmProof domain and its public Agent Postmortems publication."""
import argparse
from pathlib import Path
import importlib.util
import json
import re
import subprocess
import xml.etree.ElementTree as ET
from html.parser import HTMLParser

import checks
import company_pages

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
DOMAIN = "https://swarm-proof.com"
OUTPUT = REPO / "dist" / "swarmproof"
spec = importlib.util.spec_from_file_location("publication", REPO / "scripts/build_site.py")
site = importlib.util.module_from_spec(spec)
spec.loader.exec_module(site)
esc = site.esc
original_page = site.page
original_flagship = site.render_flagship
EPOCH = "2026-trajectory-epoch-evaluation-live-site"
BINANCE = "2026-binance-internal-ai-tool-lateral-movement"
EIM = "2026-openai-eim1-safety-case-breach"
FEATURED = (
    (EIM, "Alignment & operational control", "17 December 2026"),
    (EPOCH, "Evaluation & external consequences", "20 October 2026"),
    (BINANCE, "Access & authority", "29 October 2026"),
)
FEATURE_CATEGORIES = {rid: category for rid, category, _ in FEATURED}
REVISION = "main"
EIM_CSS = """
.feature-grid .feature-lead { grid-column: 1 / -1; }
.feature-grid .feature-secondary { margin-top: 0; }
.eim-graphic { box-sizing: border-box; aspect-ratio: 800 / 420; display: grid;
  grid-template-columns: 1fr 1fr; align-items: center; gap: 7%; padding: 8%;
  background: radial-gradient(ellipse at center,#26353a 0%,#101719 75%);
  color: #e4eeed; line-height: 1.4; text-align: center; }
.eim-team, .eim-boundary { display: grid; justify-items: center; gap: 12px; }
.eim-nodes { display: grid; grid-template-columns: repeat(4,1fr); gap: 8px; width: min(100%,150px); }
.eim-node { aspect-ratio: 1; background: #b5cecc; border-radius: 50%; box-shadow: 0 0 12px #9abcba55; }
.eim-lead-node { width: 20px; height: 20px; border-radius: 50%; background: #f0f5f3; }
.eim-boundary { border: 1px dashed #aabbba; padding: 15%; border-radius: 12px; }
.eim-graphic strong { font-size: clamp(11px, 2vw, 19px); font-weight: 500; }
.eim-graphic small { color: #b9c7c7; font-size: clamp(10px, 1.5vw, 14px); }
.article-visual .eim-graphic { border-radius: 20px; }
@media (min-width: 760px) { .feature-lead .eim-graphic { aspect-ratio: 2.8; } }
@media (max-width: 759px) { .feature-grid .feature-secondary { margin-top: 32px; } }
"""

def graphic(rid, prefix="assets/"):
    if rid == EIM:
        dots = '<span class="eim-node"></span>' * 16
        return f'''<div class="eim-graphic" role="img" aria-label="One lead model and sixteen subagents; a separate safety boundary was changed by a human operator.">
          <div class="eim-team" aria-hidden="true"><span class="eim-lead-node"></span><div class="eim-nodes">{dots}</div><strong>17 agents</strong><small>Unexpected creative goals</small></div>
          <div class="eim-boundary" aria-hidden="true"><strong>Safety-case boundary</strong><small>Changed by an operator</small></div></div>'''
    name = "epoch" if rid == EPOCH else "binance"
    alt = ("Illustrated sequence: evaluation traffic reaches Epoch AI’s live site."
           if rid == EPOCH else
           "Illustrated sequence: attackers extend access from one compromised computer through an AI system to two more computers.")
    return f'<img src="{prefix}{name}.svg" alt="{esc(alt)}" width="800" height="420">'


def page(title, body, css_href, description="", **kwargs):
    doc = original_page(title, body, css_href, description, **kwargs)
    home = css_href == "style.css"
    prefix = "./" if home else "../"
    slug = kwargs["canonical"].rstrip("/").rsplit("/", 1)[-1]
    name = "home" if home else "checks-page" if slug == "checks" else "archive-page" if slug == "archive" else "guide-page" if slug in {"corrections", "report"} else "story-page"
    doc = doc.replace("<body>", f'<body class="{name}">')
    header = f'''<header class="site-head">
      <div class="brand-lockup"><a class="brand" href="{prefix}" aria-label="Agent Postmortems home">Agent<br>Postmortems</a><a class="brand-parent" href="/">An open project by SwarmProof</a></div>
      
      <nav aria-label="Publication">
        <a href="{prefix}#investigations">Investigations</a>
        <a href="{prefix}checks/">Free checks</a>
        <a href="{prefix}archive/">Archive</a>
        <a class="repo-link" href="{site.REPO_URL}">GitHub</a>
      </nav>
    </header>'''
    footer = f'''<footer class="site-foot">
      <div class="footer-statement">One team’s incident.<br>Something the next team can learn from.</div>
      <div class="footer-bottom"><p>Agent Postmortems<br><a href="/">An open project by SwarmProof</a><br>Project author: <a href="https://maroua-boudoukha.com/">Maroua Boudoukha</a></p>
      <nav aria-label="Project">
        <a href="{prefix}corrections/">Corrections &amp; disputes</a>
        <a href="{prefix}report/">Report an incident</a>
        <a href="{prefix}feed.xml">RSS</a>
      </nav></div>
      <p class="licenses">Data <a href="{site.REPO_URL}/blob/main/LICENSE-DATA">CC-BY-4.0</a> · Code <a href="{site.REPO_URL}/blob/main/LICENSE">Apache-2.0</a></p>
    </footer>'''
    doc = re.sub(r'<header class="site-head">.*?</header>', lambda _: header, doc, count=1, flags=re.S)
    doc = re.sub(r'<footer class="site-foot">.*?</footer>', lambda _: footer, doc, count=1, flags=re.S)
    for old, new in [("DISPUTES.md", "corrections/"), ("CONTRIBUTING.md", "report/")]:
        doc = doc.replace(f"{site.REPO_URL}/blob/main/{old}", prefix + new)
    return doc


def render_index(recs):
    records = {r["incident_id"]: r for r in recs}
    features = []
    for rid, category, date in FEATURED:
        if rid not in records or rid not in site.INVESTIGATIONS:
            continue
        story = site.INVESTIGATIONS[rid]
        features.append(f'''<article class="feature {'feature-lead' if rid == EIM else 'feature-secondary'}">
          <a class="feature-visual" href="{rid}/" tabindex="-1" aria-hidden="true">{graphic(rid)}</a>
          <div class="feature-meta"><span>{esc(category)}</span><time datetime="{records[rid]['date']}">{date}</time></div>
          <h2><a href="{rid}/">{esc(story['headline'])}</a></h2>
          <p class="feature-deck">{esc(story['finding'])}</p>
          <a class="text-link" href="{rid}/">Read the investigation</a>
        </article>''')
    realized = sum(r.get("incident_type") == "incident" for r in recs)
    hazards = sum(r.get("incident_type") == "hazard" for r in recs)
    invitation = '''<section class="company-referral" id="work-with-swarmproof" aria-labelledby="company-title">
      <div><p>An open project by SwarmProof</p><h2 id="company-title">Need help with your own setup?</h2><p>SwarmProof assesses agentic systems and infrastructure, implements agreed safeguards and verifies the changes.</p></div>
      <a class="pill" href="/#services">Work with SwarmProof</a></section>'''

    body = f'''<section class="cover-intro product-hero">
      <div class="hero-sculpture" aria-hidden="true"><img class="sculpture-back" src="assets/reach-back.svg" alt="" width="850" height="650" draggable="false"><img class="sculpture-front" src="assets/reach-front.svg" alt="" width="850" height="650" draggable="false"></div>
      <div class="hero-content"><h1>Learn from<br>agent failures.<span>Know what to check.</span></h1>
      <div class="cover-intro-copy"><p>We investigate real AI-agent incidents, document what the evidence establishes, and turn supported lessons into reusable safeguard tests.</p></div>
      <div class="hero-actions"><a class="pill primary-pill" href="#investigations">Explore the investigations</a><a class="text-link" href="checks/">Get the free checks</a></div></div>
    </section>
    <section class="product-value" aria-labelledby="value-title">
      <div><h2 id="value-title">One team’s failure.<br>A lesson the next<br>team can use.</h2><p>When agents can act, their reach matters. Learn what happened elsewhere and find a concrete question to take back to your own system.</p></div>
      <div class="value-list"><div><h3>Understand the incident</h3><p>Investigations connect the actions, consequences and evidence—while making the unknowns clear.</p></div><div><h3>Reuse the evidence</h3><p>An open, structured record makes documented failures citable and comparable.</p></div><div><h3>Check a safeguard</h3><p>Download a test for a selected failure pattern, understand its requirements and connect it to a compatible policy in your own environment.</p><a class="text-link" href="checks/">Explore the free checks</a></div></div>
    </section>
    <section class="investigations" id="investigations" aria-labelledby="investigations-title">
      <div class="section-heading"><h2 id="investigations-title">Inside the incidents</h2><span>Investigations from the open record</span></div>
      <div class="feature-grid">{''.join(features)}</div>
    </section>
    <section class="free-checks-feature" aria-labelledby="free-title"><div class="free-checks-copy"><p>Free safeguard checks</p><h2 id="free-title">From a reported failure<br>to something you can test.</h2><p>Does a delivery reach outside its permitted scope? Can a deletion succeed without approval? Download the published Python tests, with local examples and instructions for connecting a compatible policy in your own environment.</p><a class="pill primary-pill" href="checks/">Explore the downloads</a><span class="free-checks-note">Free downloads. No registration.</span><a class="pilot-context-link" href="/#services">Explore SwarmProof’s assessment and hardening service.</a></div>
      <div class="scope-illustration" aria-label="Recipient-scope check: a permitted and a restricted destination"><div class="scope-actor">Agent action</div><div class="scope-branches"><div><span>Permitted destination</span><strong>Should receive</strong></div><div><span>Restricted destination</span><strong>Should not receive</strong></div></div><p>The downloaded check observes deliveries through its documented interface.</p></div>
    </section>
    <section class="archive-invitation"><div><p class="archive-label">The open archive</p><h2>{len(recs)} sourced records.</h2>
      <p>{realized} realized incidents and {hazards} demonstrated hazards.<br>Explore the evidence, reported consequences and proposed safeguards.</p></div>
      <a class="pill" href="archive/">Explore the archive</a></section>
    {invitation}
    <script>{site.HOME_REDIRECT_JS}</script><script src="assets/depth.js" defer></script>'''
    return page("Agent Postmortems — learn from agent failures", body, "style.css",
                "Investigations, an open evidence record and free safeguard checks. Learn from documented AI-agent failures and know what to check.",
                canonical=f"{site.SITE_BASE}/")


original_test_links = site.render_test_links


def render_test_links(rec):
    for key, entry in checks.CHECKS.items():
        if rec["incident_id"] == entry["case"]:
            return f'''<section class="prose"><h2>Test this safeguard</h2><p>Download the published {entry['title'].lower()} check and its usage instructions. The kit includes a synthetic example and a documented interface for connecting a compatible policy in your own environment.</p><ul><li><a href="../checks/#{key}">View requirements and downloads</a></li><li><a href="../checks/{key}/{key}-check-kit.zip" download>Download the Python kit</a></li></ul></section>'''
    return original_test_links(rec)


def render_flagship(rec, all_ids):
    doc = original_flagship(rec, all_ids)
    rid = rec["incident_id"]
    if rid not in FEATURE_CATEGORIES or rid not in site.INVESTIGATIONS:
        return doc
    category = FEATURE_CATEGORIES[rid]
    doc = doc.replace('<h1>', f'<p class="article-category">{esc(category)}</p><h1>', 1)
    illustration = (f'<figure class="article-visual">{graphic(rid, "../assets/")}'
                    + '<figcaption>Illustration of the reported sequence. Read the source-linked account below.</figcaption></figure>')
    if rid == EIM:
        illustration = (f'<figure class="article-visual">{graphic(rid)}'
                        + '<figcaption>Two separate findings in OpenAI’s December 23 investigation; the creative behavior did not establish independent escape.</figcaption></figure>')
    side = '''<div class="reading-layout"><aside class="article-aside"><p>In this investigation</p>
      <nav aria-label="On this page"><a href="#account">The account</a><a href="#timeline">The timeline</a>
      <a href="#safeguard">Test a safeguard</a><a href="#evidence">Sources &amp; evidence</a></nav>
      </aside><div class="reading-body">'''
    doc = doc.replace('<section class="prose investigation">', illustration + side + '<section class="prose investigation" id="account">', 1)
    doc = doc.replace('<section class="editorial-timeline">', '<section class="editorial-timeline" id="timeline">', 1)
    doc = doc.replace('<section class="prose"><h2>Test this safeguard', '<section class="prose test-safeguard" id="safeguard"><h2>Test this safeguard', 1)
    doc = doc.replace('>test_recipient_scope</a>', '>View the recipient-scope test on GitHub</a>')
    doc = doc.replace('<details class="technical-record">', '<details class="technical-record" id="evidence">', 1)
    doc = doc.replace('</article>', '</div></div></article>', 1)
    return doc


def guide(slug, title, deck, body):
    return page(f"{title} — Agent Postmortems", f'''<article class="reader-guide">
      <p class="crumb"><a href="../">Agent Postmortems</a> / {esc(title)}</p>
      <h1>{esc(title)}</h1><p class="guide-deck">{esc(deck)}</p>{body}</article>''',
      "../style.css", deck, canonical=f"{site.SITE_BASE}/{slug}/")


def render_corrections():
    return guide("corrections", "Corrections & disputes", "If a statement is wrong or a source changes the account, help us correct the shared record.", f'''
      <section><h2>Anyone can request a correction</h2><p>You can be a reader, researcher, operator or named party. The request needs a public source that supports the correction or response.</p></section>
      <section><h2>Include three things</h2><ol><li>The investigation URL or incident ID.</li><li>The exact statement you contest.</li><li>A public, linkable source showing the correction or your organization’s response.</li></ol>
      <p>Requests are tracked in public GitHub issues. You do not need to edit a record or write code.</p><a class="pill" href="{site.REPO_URL}/issues/new">Submit a correction on GitHub</a></section>
      <section><h2>What happens next</h2><p>A maintainer examines the sources and may ask for clarification. An established error is corrected in a reviewed change. If sources conflict without settling the question, the disagreement is recorded and labelled disputed. A named party’s public response becomes part of the source record.</p>
      <p>Sourced records retain their stable URLs and history. A correction changes the account; it does not erase the fact that the record existed.</p></section>
      <section><h2>Changes are visible</h2><p>Each record carries its sources and revision history. The archive’s confidence label and an investigation’s claim-level assessments show where the evidence stands.</p><a class="text-link" href="{site.REPO_URL}/blob/{REVISION}/DISPUTES.md">Read the full policy on GitHub</a></section>''')


def render_report():
    return guide("report", "Report an incident", "One public source is enough to start a review. You do not need to write a structured record.", f'''
      <section><h2>What belongs here</h2><p>A documented agent action or consequential use of AI tooling that caused harm or an unintended effect. Research demonstrations and near misses are included as hazards, with that distinction made visible.</p><p>Funding announcements, vendor marketing and general commentary are outside the archive’s scope.</p></section>
      <section><h2>Send the evidence</h2><p>Include the source URL, the system involved, what action occurred, and any published date or impact. Link the strongest available account: an incident report, research writeup, operator statement, official finding or attributable reporting.</p>
      <p>The reporting form is on GitHub and submissions are public. A maintainer reviews the source before deciding whether to add a record.</p><a class="pill" href="{site.REPO_URL}/issues/new/choose">Open the report form on GitHub</a></section>
      <section><h2>Correct an existing account</h2><p>If the incident is already in the archive, use the correction process and identify the statement that needs to change.</p><a class="text-link" href="../corrections/">How to request a correction</a></section>
      <section><h2>Contribute a complete record</h2><p>Engineers and researchers can prepare a record using the schema and submit a pull request. The contributor guide explains sourcing, classification and validation.</p><a class="text-link" href="{site.REPO_URL}/blob/{REVISION}/CONTRIBUTING.md">Read the contributor guide on GitHub</a></section>''')


def write_xml(path, urls):
    namespace = "http://www.sitemaps.org/schemas/sitemap/0.9"
    ET.register_namespace("", namespace)
    root = ET.Element(f"{{{namespace}}}urlset")
    for url in urls:
        ET.SubElement(ET.SubElement(root, f"{{{namespace}}}url"), f"{{{namespace}}}loc").text = url
    ET.ElementTree(root).write(path, encoding="utf-8", xml_declaration=True)


def canonical_url(path):
    relative = path.parent.relative_to(OUTPUT).as_posix()
    return DOMAIN + ("/" if relative == "." else f"/{relative}/")


class SeoParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.meta = {}
        self.canonical = []

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "meta":
            self.meta[attrs.get("name") or attrs.get("property")] = attrs.get("content")
        if tag == "link" and attrs.get("rel") == "canonical":
            self.canonical.append(attrs.get("href"))


def validate(production):
    pages = sorted(OUTPUT.rglob("index.html"))
    urls = {canonical_url(page) for page in pages}
    for page in pages:
        parser = SeoParser()
        parser.feed(page.read_text())
        url = canonical_url(page)
        assert parser.canonical == [url], (page, parser.canonical)
        assert parser.meta.get("og:url") == url, page
        assert parser.meta.get("description"), page
        assert ("noindex" in (parser.meta.get("robots") or "")) == (not production), page
    robots = (OUTPUT / "robots.txt").read_text()
    config = json.loads((OUTPUT / "vercel.json").read_text())
    assert bool(config.get("headers")) == (not production)
    if production:
        assert robots == f"User-agent: *\nAllow: /\n\nSitemap: {DOMAIN}/sitemap.xml\n"
        root = ET.parse(OUTPUT / "sitemap.xml")
        entries = {loc.text for loc in root.findall(".//{*}loc")}
        assert entries == urls, (entries - urls, urls - entries)
    else:
        assert robots == "User-agent: *\nDisallow: /\n"
        assert not (OUTPUT / "sitemap.xml").exists()
    for route in ["index.html", "agent-postmortems/index.html", "agent-postmortems/archive/index.html",
                  "agent-postmortems/checks/index.html", "agent-postmortems/report/index.html",
                  "agent-postmortems/corrections/index.html", "agent-postmortems/feed.xml"]:
        assert (OUTPUT / route).is_file(), route
    for slug in ["services", "projects", *[f"projects/{name}" for name in company_pages.PROJECTS]]:
        assert (OUTPUT / slug / "index.html").is_file(), slug
    publication = (OUTPUT / "agent-postmortems" / "index.html").read_text()
    assert publication.index(f'href="{EIM}/"') < publication.index(f'href="{EPOCH}/"')
    assert publication.index(f'href="{EIM}/"') < publication.index(f'href="{BINANCE}/"')
    eim_page = (OUTPUT / "agent-postmortems" / EIM / "index.html").read_text()
    assert site.INVESTIGATIONS[EIM]["headline"] in eim_page
    assert "test_safety_case" in eim_page
    home = (OUTPUT / "index.html").read_text()
    directory = (OUTPUT / "projects" / "index.html").read_text()
    for route in ["/services/", "/projects/"]:
        assert f'href="{route}"' in home, route
    for slug in company_pages.PROJECTS:
        assert f'href="/projects/{slug}/"' in directory, slug
    for key in checks.CHECKS:
        assert (OUTPUT / "agent-postmortems" / "checks" / key / f"{key}-check-kit.zip").is_file()
    print(f"Validated {len(pages)} pages; production={production}")


def main():
    global REVISION
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--production", action="store_true",
                        help="Opt in to public indexing; the default is noindex.")
    args = parser.parse_args()
    try:
        REVISION = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=REPO, text=True,
                                           stderr=subprocess.DEVNULL).strip()
    except (OSError, subprocess.CalledProcessError):
        if args.production:
            raise SystemExit("Production builds must run from a Git checkout.")
    import shutil
    if OUTPUT.exists():
        shutil.rmtree(OUTPUT)
    bundle = json.loads((HERE / "public_assets.json").read_text())
    site.OUT = OUTPUT / "agent-postmortems"
    site.SITE_BASE = DOMAIN + "/agent-postmortems"
    site.CSS = bundle["publication_css"] + EIM_CSS
    site.page = page
    site.render_index = render_index
    site.render_flagship = render_flagship
    site.render_test_links = render_test_links
    site.main()
    for slug, doc in [("corrections", render_corrections()), ("report", render_report())]:
        target = site.OUT / slug
        target.mkdir()
        (target / "index.html").write_text(doc)
    checks.write_assets(REPO, HERE, site.OUT, REVISION)
    (site.OUT / "checks" / "index.html").write_text(checks.render(page, site, REVISION))
    for target in [OUTPUT, site.OUT]:
        assets = target / "assets"
        assets.mkdir()
        for name, data in bundle["assets"].items():
            (assets / name).write_text(data)
    (OUTPUT / "index.html").write_text((HERE / "company.html").read_text())
    (OUTPUT / "style.css").write_text(bundle["publication_css"] + bundle["company_css_additions"])
    company_pages.write_pages(OUTPUT)
    urls = sorted(canonical_url(p) for p in OUTPUT.rglob("index.html"))
    robots = f"User-agent: *\nAllow: /\n\nSitemap: {DOMAIN}/sitemap.xml\n"
    config = {"framework": None, "buildCommand": "", "installCommand": "",
              "outputDirectory": ".", "trailingSlash": True,
              "redirects": [{"source": "/:path*", "has": [{"type": "host", "value": "www.swarm-proof.com"}],
                             "destination": DOMAIN + "/:path*", "permanent": True}]}
    if args.production:
        write_xml(OUTPUT / "sitemap.xml", urls)
        write_xml(site.OUT / "sitemap.xml", [url for url in urls if url.startswith(site.SITE_BASE + "/")])
    else:
        robots = "User-agent: *\nDisallow: /\n"
        (site.OUT / "sitemap.xml").unlink()
        config["headers"] = [{"source": "/(.*)", "headers": [
            {"key": "X-Robots-Tag", "value": "noindex, nofollow, noarchive"}]}]
        for page_path in OUTPUT.rglob("index.html"):
            doc = page_path.read_text().replace("</head>", '<meta name="robots" content="noindex, nofollow">\n</head>', 1)
            page_path.write_text(doc)
    for path in [OUTPUT / "robots.txt", site.OUT / "robots.txt"]:
        path.write_text(robots)
    (OUTPUT / "vercel.json").write_text(json.dumps(config, indent=2) + "\n")
    validate(args.production)


if __name__ == "__main__":
    main()
