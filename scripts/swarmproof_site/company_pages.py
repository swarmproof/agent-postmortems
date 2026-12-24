"""Service and open-project pages for the SwarmProof custom domain.

Summaries are grounded in the named public repositories and do not claim
customer results, certifications, guarantees or unpublished research.
"""
from html import escape
import json

DOMAIN = "https://swarm-proof.com"
BOOKING = "https://calendly.com/marouaboudoukha/30min"
PROJECTS = {
    "mockworld": {
        "name": "Mockworld",
        "summary": "Stateful, deterministic MCP mock services for developing and testing AI agents without connecting to production services.",
        "problem": "An agent that acts on payments, emails or other external systems needs a test environment in which effects do not reach the real service.",
        "approach": "Mockworld provides local synthetic services, reproducible seeds, state and configurable faults. Its MCP interface lets compatible clients exercise tools against simulated services.",
        "use": "Use a supported mock to reproduce a workflow or fault before connecting an agent to a live system.",
        "limit": "Simulation coverage depends on the mock and scenario. Passing a simulated test does not establish production security.",
        "repo": "mockworld",
        "start": "pip install mockworld-mcp",
    },
    "stampede": {
        "name": "Stampede",
        "summary": "Agent population simulation and testing for MCP servers, APIs and protocols.",
        "problem": "A single happy-path interaction does not reveal how varied agent behaviors might affect an interface.",
        "approach": "Stampede models heterogeneous agent personas and exercises a target in a sandbox. Its deterministic dry-run mode can show the report shape without model calls.",
        "use": "Run a sandboxed evaluation, inspect tool-use patterns and use the findings to inform further testing.",
        "limit": "The repository documents an evolving implementation; simulated behaviors are not a guarantee about real models or production traffic.",
        "repo": "stampede",
        "start": "See the repository's source-install and dry-run instructions.",
    },
    "cairn-protocol": {
        "name": "Cairn Protocol",
        "summary": "A research protocol exploring collective learning from AI-agent failures and recovery.",
        "problem": "When an agent workflow fails, the knowledge of what went wrong often stays isolated from other agents and operators.",
        "approach": "Cairn explores how failure reports and recovery knowledge can be shared and validated across agents. Its public implementation includes protocol documents and simulations.",
        "use": "Review the protocol specification and available simulation code to evaluate the proposed approach.",
        "limit": "This is research and prototype work, not a production assurance service. The repository documents testnet deployment and a pending mainnet security audit.",
        "repo": "cairn-protocol",
        "start": "See the repository's protocol documents and simulation instructions.",
    },
    "exactly-once": {
        "name": "Exactly Once",
        "summary": "Idempotency middleware for AI-agent side effects, with keyed execution and stored-result replay.",
        "problem": "Retries, concurrent workers and workflow replays can repeat consequential effects such as sending an email or issuing a payment.",
        "approach": "The library uses stable business keys, atomic claims and result replay to control repeated effects; it offers documented storage and crash-handling policies.",
        "use": "Wrap a suitable side-effecting operation and test the retry, concurrency and reconciliation behavior appropriate to the chosen store.",
        "limit": "This is at-most-once execution with replay on success, not exactly-once delivery. Follow the documented guarantees and reconcile ambiguous external effects.",
        "repo": "exactly-once",
        "start": "pip install exactly-once",
    },
    "costbomb": {
        "name": "CostBomb",
        "summary": "Economic-failure fuzzing and cost-regression testing for agent systems.",
        "problem": "An agent can return a successful result while unexpectedly consuming excessive model calls, tool calls or infrastructure resources.",
        "approach": "CostBomb explores inputs and failure patterns such as retry loops, tool storms and growing context, using recorded or configured cost information as a fitness signal.",
        "use": "Evaluate a test harness under a bounded budget and compare recorded spend across changes in an appropriate test environment.",
        "limit": "The accuracy and coverage of findings depend on the target harness, recorded events, price table and tested scenarios. Do not treat a budget-capped fuzz run as a production spending guarantee.",
        "repo": "costbomb",
        "start": "See the repository's source-install and dry-run instructions.",
    },
    "mcp-quality": {
        "name": "MCP Quality (MCP Probe)",
        "summary": "A quality-checking toolkit for MCP servers, covering contracts, legibility, cost, performance, security and safety.",
        "problem": "An MCP tool may be syntactically valid but still present unclear descriptions, misleading annotations or unstable behavior to its clients.",
        "approach": "The toolkit connects to a server and checks the documented quality families, reporting blockers and suggested fixes. Its default checks are model-free.",
        "use": "Connect it to a test server, inspect findings and re-run relevant checks after reviewable fixes.",
        "limit": "A passing quality verdict is not a comprehensive security audit or proof of safe behavior in every deployment.",
        "repo": "mcp-probe",
        "start": "uvx mcp-quality mcp",
    },
}

def page(slug, title, description, body, schema=None):
    canonical = f"{DOMAIN}/{slug}/"
    structured = ""
    if schema:
        structured = '<script type="application/ld+json">' + json.dumps(
            {"@context": "https://schema.org", **schema}, ensure_ascii=True
        ).replace("<", "\\u003c") + "</script>"
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>{escape(title)} | SwarmProof</title>
<meta name="description" content="{escape(description)}">
<link rel="canonical" href="{canonical}">
<meta property="og:type" content="website">
<meta property="og:site_name" content="SwarmProof">
<meta property="og:title" content="{escape(title)} | SwarmProof">
<meta property="og:description" content="{escape(description)}">
<meta property="og:url" content="{canonical}">
<meta name="twitter:card" content="summary"><meta name="twitter:title" content="{escape(title)} | SwarmProof">
<meta name="twitter:description" content="{escape(description)}">
{structured}<link rel="stylesheet" href="/style.css"></head>
<body class="company-home guide-page"><a class="skip-link" href="#main">Skip to content</a>
<header class="site-head"><a class="brand" href="/" aria-label="SwarmProof home">SwarmProof</a>
<nav aria-label="Main"><a href="/services/">Services</a><a href="/projects/">Open work</a><a class="repo-link" href="{BOOKING}">Discuss your setup</a></nav></header>
<main id="main" tabindex="-1"><article class="reader-guide">
<p class="crumb"><a href="/">SwarmProof</a> / {escape(title)}</p>
<h1>{escape(title)}</h1><p class="guide-deck">{escape(description)}</p>
{body}</article></main>
<footer class="site-foot"><div class="footer-bottom"><p>SwarmProof<br><span>Agentic AI security, from assessment to verification.</span></p>
<nav aria-label="Footer"><a href="/services/">Services</a><a href="/projects/">Open work</a><a href="/agent-postmortems/">Agent Postmortems</a></nav></div></footer>
</body></html>"""

def service_page():
    title = "Agentic AI Security Assessment & Hardening"
    description = "SwarmProof helps teams assess agentic AI systems, implement agreed safeguards and verify the changes."
    body = f"""
<section><h2>When to review an agentic setup</h2><p>Teams giving AI agents access to business tools, sensitive data or consequential actions need to understand where authority and trust boundaries sit. A review can cover systems in development or already deployed, depending on the agreed scope and access.</p></section>
<section><h2>What can the assessment cover?</h2><ul>
<li>Agent orchestration, delegation and runtime boundaries.</li>
<li>Identities, permissions, secrets and access control.</li>
<li>Tools, MCP integrations, data access, retrieval and memory.</li>
<li>Operational limits, approvals, monitoring and recovery.</li>
<li>Supporting cloud and application infrastructure.</li></ul><p>Coverage is agreed with your team before work begins.</p></section>
<section><h2>How the engagement works</h2><ol>
<li><strong>Assess:</strong> identify exposures, affected components and prioritized findings backed by evidence.</li>
<li><strong>Harden:</strong> implement agreed safeguards through your team's review and release process, with clear ownership.</li>
<li><strong>Verify:</strong> retest affected conditions and legitimate paths, report remaining gaps and hand over reusable checks or guidance where suitable.</li>
</ol><p>Recommendations, implemented changes and verified results are recorded separately.</p></section>
<section><h2>What this service does not promise</h2><p>Scope, fees, delivery and responsibilities are agreed before the work. Testing supports evidence of specific conditions; it does not guarantee that a system is free of vulnerabilities or that every future agent behavior is safe.</p></section>
<section><h2>Evidence and open research</h2><p><a href="/agent-postmortems/">Agent Postmortems</a> documents sourced AI-agent failures and publishes <a href="/agent-postmortems/checks/">downloadable checks</a> for selected failure patterns. SwarmProof also maintains <a href="/projects/">open projects</a> for evaluation and reliability. The commercial service is scoped to your system; the public projects provide supporting research and tools, not a substitute for an assessment.</p></section>
<section><h2>Discuss your setup</h2><p>Start with your architecture, intended actions and priorities. The introductory conversation does not require credentials or private traces.</p><a class="pill primary-pill" href="{BOOKING}">Discuss your setup</a></section>"""
    return page("services", title, description, body, {
        "@type": "Service", "@id": f"{DOMAIN}/#security-service",
        "name": title, "serviceType": title, "description": description,
        "provider": {"@id": f"{DOMAIN}/#organization", "@type": "Organization", "name": "SwarmProof", "url": DOMAIN + "/"},
        "url": DOMAIN + "/services/",
    })

def project_index():
    body = """<section><h2>Research and engineering tools</h2><p>These open projects investigate different aspects of agent reliability, evaluation and security. They support the research and engineering practice behind SwarmProof; for an assessment of your setup, see the <a href="/services/">service</a>.</p><ul>
<li><a href="/agent-postmortems/">Agent Postmortems</a> — Source-linked investigations, public failure records and downloadable checks.</li>"""
    for slug, project in PROJECTS.items():
        body += f'<li><a href="/projects/{slug}/">{escape(project["name"])}</a> — {escape(project["summary"])}</li>'
    body += "</ul></section>"
    return page("projects", "Open research and engineering projects", "Explore SwarmProof's public research and engineering projects for agent testing, reliability and security.", body)

def project_page(slug, project):
    repo = f"https://github.com/swarmproof/{project['repo']}"
    body = f"""
<section><h2>Problem</h2><p>{escape(project['problem'])}</p></section>
<section><h2>Approach</h2><p>{escape(project['approach'])}</p></section>
<section><h2>How to explore it</h2><p>{escape(project['use'])}</p><p><code>{escape(project['start'])}</code></p><p><a class="pill" href="{repo}">Repository and documentation</a></p></section>
<section><h2>Scope and limitations</h2><p>{escape(project['limit'])}</p><p>Consult the linked repository for the current release status, supported features and instructions.</p></section>
<section><h2>Related work</h2><p>Explore <a href="/projects/">all open projects</a>, the <a href="/agent-postmortems/">Agent Postmortems publication</a>, or the <a href="/services/">SwarmProof assessment and hardening service</a>.</p></section>"""
    return page(f"projects/{slug}", project["name"], project["summary"], body, {
        "@type": "SoftwareSourceCode", "@id": f"{DOMAIN}/projects/{slug}/#project",
        "name": project["name"], "description": project["summary"],
        "codeRepository": repo, "url": f"{DOMAIN}/projects/{slug}/",
    })

def write_pages(output):
    documents = {"services": service_page(), "projects": project_index()}
    documents.update({f"projects/{slug}": project_page(slug, data) for slug, data in PROJECTS.items()})
    for slug, document in documents.items():
        target = output / slug
        target.mkdir(parents=True, exist_ok=True)
        (target / "index.html").write_text(document, encoding="utf-8")
    return documents.keys()
