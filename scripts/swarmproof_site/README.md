# SwarmProof domain build

The custom domain site is a separate, static build target from the repository's existing Agent Postmortems GitHub Pages build. It preserves the SwarmProof service homepage, the publication at /agent-postmortems/, its incident permalinks, archive, RSS, and public downloadable checks. The dedicated /services/ and /projects/ routes describe the current service and source-linked open projects; their canonical URLs and sitemap entries use the same validation. Records and test files are loaded from the tracked public corpus and regression tests. Do not edit generated output; rebuild from the reviewed commit.

The legacy Astro repository and its Vercel project are separate and should not be modified as part of this release.

## Build and validate

From a Git checkout, with uv and Python 3.10+:

```sh
uv run scripts/swarmproof_site/build.py
# output: dist/swarmproof/ (blocked from indexing)
uv run scripts/swarmproof_site/build.py --production
# output: dist/swarmproof/ (indexable; replaces prior local output)
```

Both runs validate all page canonicals, Open Graph URLs, descriptions, crawl directives, sitemap completeness (production only), and essential routes/downloads. The default preview has a disallow-all robots.txt, HTML noindex, and an X-Robots-Tag response header. The production build includes the root sitemap and permits crawling by all agents; it deliberately contains no blanket noindex directives. Existing GitHub Pages behavior and its build script remain unchanged.

The generated vercel.json belongs in the upload directory, not the repository root. Only the intended root and nested public files are uploaded. No credentials, working directories, or local-only content are needed in the deployment payload.

## Release checklist (manual, after PR review)

1. Verify the desired commit, the account, domain assignment, and Vercel project in the dashboard. At the time of recovery, the custom domain was assigned to the existing CLI-managed project named swarmproof-staging. Do not deploy to the distinct legacy Astro project named swarmproof.
2. Generate the default preview build, review visually and validate downloads, then use the Vercel CLI in the output directory, linking it explicitly to the intended project. Do not promote an artifact built in preview mode.
3. Rebuild with --production from the reviewed Git commit. Verify robots.txt, sitemap.xml and vercel.json locally before releasing. The output directory is recreated each time so confirm project linkage again. Only after reviewing the account/project and explicitly approving production, release the production artifact from dist/swarmproof/ using that existing project's CLI deployment workflow (vercel --prod). Do not change DNS or domain ownership.
4. After release, request the actual URL with a normal browser and representative search/AI bot user agents. Confirm 200 OK on the root and publication pages, Allow / at /robots.txt, no blanket X-Robots-Tag or meta noindex, canonical/OG points to the correct custom domain, and the root sitemap covers current routes. Confirm www redirects to the apex. Check any Vercel firewall/bot rules and DNS provider settings separately; the build cannot override an external block.
5. Submit https://swarm-proof.com/sitemap.xml to Google Search Console and Bing Webmaster Tools using a verified property. Inspect key URLs and monitor indexing; sitemap submission does not guarantee indexing or AI citations. Retain the prior deployment for rollback.

This workflow does not auto-deploy. GitHub Pages remains independently published; avoid changing its canonical URLs or redirecting it without a separate decision and migration plan.
