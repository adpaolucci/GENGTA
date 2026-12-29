# Changelog

All notable construction waves, adversarial verification audits, tooling milestones, and release changes to **GENGTA** (*Historical Reference & Knowledge Base for the Lake Ontario–Lake Simcoe Corridor*) are documented here.

## [1.3.0] — 2026-12-29

### Wave 6: Institutional Landscapes, Heritage Farmsteads, Disasters/Energy & Open Geospatial Directory

- **Monograph 10 — Institutional Farms, Asylums, Reformatories, Sanatoria & Internment Landscapes (1837–2026)**: Added `docs/themes/10-institutional-farms-asylums-and-reformatories.md` (8,248 prose words, 287 inline citations), `data/sources/18_institutional_landscapes.json`, `data/places/06_institutions_estates_landmarks.json`, `data/entities/06_institutions_estates_disasters.json`, and `data/timeline/10_institutions_disasters_landmarks.json`, featuring dedicated archival coverage of **Langstaff Jail Farm** (including `farm.paolucci.ca` open-heritage linkages), provincial asylums, reformatories, sanatoria, and wartime internment sites.
- **Monograph 11 — Heritage Farmsteads, Country Estates, and Rural Crossroads (1794–2026)**: Added `docs/themes/11-heritage-farmsteads-estates-and-rural-crossroads.md` (10,428 prose words, 423 inline citations), `data/sources/19_farmsteads_estates.json`, and `data/places/07_farmsteads_estates.json`, documenting rural heritage farmsteads, country estates, and crossroads across York, Peel, Durham, and Simcoe with strict residential privacy hygiene.
- **Monograph 12 — Major Disasters, Extreme Weather, Energy Transitions, and Civic Engineering Landmarks (1808–2026)**: Added `docs/themes/12-disasters-energy-and-engineering-landmarks.md` (11,519 prose words, 436 inline citations), `data/sources/20_disasters_energy.json`, and `data/timeline/11_disasters_energy_landmarks.json`.
- **Gazetteer 8 — Open Data, Geospatial, 3D Digital Twin, and Digital Humanities Resource Directory**: Added `docs/gazetteer/open-data-geospatial-and-digital-resources.md` (7,960 prose words, 283 inline citations) and `data/sources/21_open_data_digital_resources.json`, cataloging municipal/provincial open-data portals, LiDAR/orthophoto archives, and corridor geospatial / 3D digital-twin initiatives including `deep.eyeeh.ca` (`EyeEh-deep`) and `farm.paolucci.ca`.
- **Wave 6 Disputes, Supplemental Sources, Cross-Era Linking & 100% Unified Source Deduplication**: Added `data/disputes/wave6_disputes.json` (6 new disputes, `DSP-023`–`DSP-028`) and `data/sources/22_wave6_entities_supplement.json`, enriched `data/timeline/06_modern_1945_2026.json` and all Wave 6 timelines with cross-era `place_ids`/`entity_ids` (2,731 total graph links), completed 100% cross-shard source deduplication across all 22 source shards (821 unique sources, 0 orphans), and passed full adversarial verification with 0 errors and 0 warnings.
- **Web Atlas (`gengta.eyeeh.ca`) & OG Card Polish**: Updated `scripts/build_web.py` (`og-card.svg` pill layout displaying live `26 Volumes`, `203,474 words`, `821 Sources`, `2,054 structured records`, and `430 Events & 296 Places` without overflow) and deployed all 26 lazy-loaded volumes and updated Open Data downloads live to `https://gengta.eyeeh.ca`.

### Final v1.3.0 Verified Totals

- **26 Volumes** (6 Era Volumes + 8 Gazetteers + 12 Thematic Monographs): **199,557** prose words (**203,474** total words), **8,001** inline `[SRC-...]` citations (`40.1` per 1,000 prose words), `0` Markdown hygiene issues.
- **2,054 Structured Records across 51 JSON Shards**: **821** unique sources (**65.5% Tier 1+2**: 251 T1, 287 T2, 254 T3, 29 T4), **430** events, **296** places, **238** entities, **33** protected archaeology sites, **22** treaties/claims, **186** census rows, **28** historiographical disputes/myths.
- **2,731 Cross-Era Links**: **1,944** event-to-place links (`429/430` events) + **787** event-to-entity links (`362/430` events).

## [1.2.0] — 2026-12-29

### Public Website (`https://gengta.eyeeh.ca`) & Canonical SHA-256 GitHub Release

- **Canonical SHA-256 GitHub Repository**: Published native SHA-256 `main` and annotated `v1.1.0` / `v1.2.0` releases to `https://github.com/adpaolucci/GENGTA`.
- **Production Multi-Asset Web Builder (`scripts/build_web.py` & `scripts/build_site.py --web-dir`)**: Generates a zero-CDN, split-asset public web atlas in `dist/web/` while preserving the standalone offline single-file explorer (`dist/site/index.html`):
  - **Split Assets & Fast LCP**: External `assets/theme-init.js`, `assets/styles.css`, `assets/app.js`, `favicon.svg`, `og-card.svg`, `data/core.json`, and 22 lazy-loaded `data/chapters/<slug>.json` volumes with in-memory caching.
  - **Modern Web Accessibility & Native Controls**: `<meta name="color-scheme" content="light dark">` + CSS `light-dark()` + Light/Dark/System theme switcher (FOUC-free via non-inline `theme-init.js`, cross-tab `storage` sync), native `<dialog closedby="any">` modals with backdrop-click fallback and focus restoration, skip-to-main-content link, semantic `<search>`/`<nav>`/`<main>`/`<aside>` landmarks, ARIA tablist Arrow/Home/End keyboard navigation, responsive `<th scope="col">` tables with captions, `prefers-reduced-motion`, coarse-pointer targets, and `@media print` stylesheet.
  - **Shareable Deep-Link URL Hash Routing**: Supports `#overview`, `#map`, `#timeline`, `#chapters/<slug>`, `#themes/<slug>`, `#place/<id>`, `#entity/<id>`, `#treaty/<id>`, `#downloads`, and `#search?q=...`.
  - **Open Data & Downloads Portal (`/downloads/`)**: Bundles `gengta.sqlite`, `places.geojson` (232 WGS84 points, `ARC-*` excluded), `bibliography.bib` (632 BibTeX entries), `GENGTA-Chronology-Almanac.md`, all 8 RFC 4180 CSVs, and `gengta-offline.html` with live file sizes, SHA-256 provenance links, and Chicago/BibTeX citation templates.
  - **Production Security & Deployment (`wrangler.jsonc`, `_headers`, `robots.txt`, `sitemap.xml`)**: Strict `script-src 'self'` CSP (zero inline `<script>` tags in `index.html`), `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy`, `Permissions-Policy`, 25 MiB per-asset Cloudflare limit enforcement, and Cloudflare Workers Static Assets deployment to `https://gengta.eyeeh.ca`.
- **Expanded Automated Test Suite (`tests/test_kb.py`)**: Added full end-to-end verification for `dist/web/` multi-asset builds, lazy chapter JSONs, `_headers`, `robots.txt`, `sitemap.xml`, `downloads/` parity, zero inline scripts / zero external CDNs, `<dialog closedby="any">` / `color-scheme` / skip-link presence, and `bun build` verification of `assets/app.js` and `assets/theme-init.js`.

## [1.1.0] — 2026-12-29

### Wave 5: Civic Law, Politics, Policing, Faith Communities & Biographical Expansion

- **Monograph 8 — Law, Politics, Policing, Civil Rights & Electoral History (1792–2026)**: Added `docs/themes/08-law-politics-policing-and-civic-governance.md` (11,319 prose words, 370 inline citations), `data/sources/15_law_politics.json` (43 verified primary/statutory/scholarly sources), and `data/timeline/09_law_politics_faith.json` (38 chronological legal, policing, civil-rights, and electoral milestones spanning Osgoode Hall, Upper Canada judicial circuits, Toronto Police/York Regional Police/OPP, Ontario Human Rights Code, electoral reform, and 2025–2026 municipal governance).
- **Monograph 9 — Religion, Faith Communities & Civil Society (Pre-Contact–2026)**: Added `docs/themes/09-religion-faith-communities-and-civil-society.md` (8,448 prose words, 300 inline citations) and `data/sources/16_religion_civil_society.json` (50 verified sources) tracing Indigenous spiritual lifeways, Anglican/Catholic/Methodist/Presbyterian/Quaker/Children of Peace/AME institutions, Jewish synagogues, mosques, gurdwaras, mandirs, Buddhist temples, and multi-faith civic associations across the corridor.
- **Biographical & Institutional Entity Expansion**: Added `data/entities/05_civic_law_faith_culture.json` (45 structured biographical and institutional `ENT-CL-*` records) backed by `data/sources/17_biographies_supplement.json` (7 verified supplemental sources; +100 net new sources across shards `15`–`17`, taking the corpus from 532 to 632), and enriched existing timeline shards (`05_industrial_1850_1945.json`, `06_modern_1945_2026.json`, `07_economy_labour_milestones.json`, `08_civic_health_culture.json`) with **+51** verified `ENT-CL-*` cross-era knowledge graph links.
- **Independent Wave 5 Adversarial Verification**: All Wave 5 monographs, statutory/judicial citations, biographical profiles, timelines, cross-era links, and BibTeX source entries underwent independent read-only adversarial verification across `#165`, `#172`, and `#177`, resolving every finding to **0 `[CRITICAL]` / 0 `[MAJOR]` / 0 `[MINOR]`** issues remaining.

### Final v1.1.0 Verified Totals

- **22 Volumes** (6 Era Volumes + 7 Gazetteers + 9 Thematic Monographs): **161,402** prose words (**163,527** total words), **6,572** inline `[SRC-...]` citations (`40.7` per 1,000 prose words), `0` Markdown hygiene issues.
- **1,693 Structured Records across 40 JSON Shards**: **632** sources (**68.0% Tier 1+2**: 203 T1, 227 T2, 180 T3, 22 T4), **362** events, **232** places, **204** entities, **33** protected archaeology sites, **22** treaties/claims, **186** census rows, **22** historiographical disputes/myths.
- **2,390 Cross-Era Links**: **1,727** event-to-place links (`361/362` events) + **663** event-to-entity links (`301/362` events).

## [1.0.0] — 2026-12-29

### Wave 0–1: SHA-256 Repository Initialization, Core Schemas & Foundational Six-Era Corpus

- **Native SHA-256 Git Architecture**: Initialized `main` from commit zero with `git init --object-format=sha256 -b main`, establishing cryptographic SHA-256 integrity across every commit, tree, and blob.
- **Draft 2020-12 JSON Schemas & Governance**: Authored 8 strict schemas under `data/schemas/` (`source`, `event`, `place`, `treaty`, `archaeology`, `entity`, `demographic`, `dispute`) alongside `METHODOLOGY.md`, `CITATIONS.md`, and `.gitignore` (excluding reproducible `dist/` builds).
- **Stdlib-Only Core Pipeline**: Built `scripts/validate_kb.py`, `scripts/build_db.py` (SQLite + `unicode61 remove_diacritics 2` FTS5 index + unified JSON export), `scripts/query_kb.py` (diacritic-aware CLI), `scripts/build_site.py` (offline zero-CDN HTML explorer), and `tests/test_kb.py`.
- **Foundational 6 Era Volumes & 6 Core Gazetteers**: Completed deep-researched, source-cited narratives and structured shards spanning Precambrian deep time (~1.3–1.0 Ga), Pleistocene glaciation and Oak Ridges Moraine genesis, 12 millennia of Indigenous presence and Ancestral Wendat archaeology (incorporating Manning & Birch 2018–2021 Bayesian AMS radiocarbon revisions), Contact/Fur Trade/Haudenosaunee & Anishinaabe sovereignty, Crown treaties and 2010–2026 Specific Claims settlements, Upper Canada surveys/settlement/War of 1812/1837 Rebellion, 1850–1945 industrialization/railways/radials/canals/World Wars, 1945–2026 suburbanization/metropolitan governance/Greenbelt/transit, longitudinal census series (1793–2021), and historiographical disputes/debunked myths.

### Wave 2: Technical Hardening, Diagnostics, Explorer v2 & Reproducible Research Exports

- **Security, Diacritic & Strictness Hardening**: Hardened JSON embedding (`\u003c`/`\u003e`/`\u0026` escaping, `allow_nan=False`), gated external links on `^https?://`, enforced `parse_constant` / `math.isfinite()` rejection of `NaN`/`Infinity`, elevated archaeological coordinate prohibitions and schema `additionalProperties: false` to hard validation errors, added `NFKD` diacritic-folding in SQLite CLI queries and browser filters, corrected coordinate `N`/`W` formatting, and calibrated the SVG corridor map to true `cos(44.075°)` aspect ratio (`viewBox="0 0 720 770"`).
- **Thematic Monographs Support (`docs/themes/`)**: Extended `validate_kb.py`, `build_db.py`, `query_kb.py` (adding `docs --category`), and `build_site.py` (adding a dedicated **Thematic Monographs** tab and Global Search indexing).
- **Corpus Diagnostics (`scripts/audit_corpus.py`)**: Added read-only stdlib auditor reporting source-tier distributions by shard and era, per-chapter word counts and citation densities, post-1790 temporal gap detection, cross-shard place/entity/source overlap analysis, `--suggest-links` cross-shard enrichment matching, and extended Markdown hygiene checks (including backtick-wrapped literal backslash traps).
- **Offline Explorer v2 (`scripts/build_site.py`)**: Upgraded the interactive SVG corridor map with drag-to-pan, wheel/button zoom (`1.0×`–`6.0×`), dynamic scale bar, 8 toggleable historical/geographic overlay layers (Oak Ridges Moraine, Glacial Lake Iroquois Shoreline, Niagara Escarpment, Rivers, Western & Eastern Carrying-Place Trails, Yonge Street, 1853 Northern Railway, Highways 400/401/404/407), click-to-open **Place Dossiers** and **Entity Dossiers** with cross-era timeline jumps, and offline **Chicago 17th / BibTeX** citation export with `file://`-safe clipboard fallback.
- **Reproducible Research Exporter (`scripts/export_kb.py`)**: Added stdlib exporter producing RFC 7946 `dist/exports/places.geojson` (WGS84 `[lon, lat]`, strictly excluding `ARC-*` sites), single-pass LaTeX-escaped `dist/exports/bibliography.bib` (with verbatim `url`/`doi`/`isbn` and ISBN-10/13 prefix extraction), 8 UTF-8 BOM-free RFC 4180 CSV tables under `dist/exports/csv/`, and `dist/exports/GENGTA-Chronology-Almanac.md`.

### Wave 3: Seven Thematic Monographs, Regional Glossary & Expanded Gazetteer

- **7 Deep-Dive Thematic Monographs (`docs/themes/`)**: Added verified, primary-source-backed monographs covering (1) Archival Collections & Primary-Source Repositories, (2) Environmental, Ecological & Agricultural History, (3) Architecture, Built Heritage & Cultural Landscapes, (4) Economic, Industrial, Aerospace & Labour History, (5) Local Histories & Lost Villages (adding 62 georeferenced hamlets and expropriated/absorbed communities in `data/places/05_hamlets_lost_villages.json`), (6) Historical Cartography & Spatial Evolution, and (7) Public Health, Education, Science, Media & Cultural Institutions, plus two additional timeline shards (`07_economy_labour_milestones.json`, `08_civic_health_culture.json`) and 7 new source shards (`08`–`14`).
- **Regional Historical Glossary (`docs/gazetteer/glossary-and-terminology.md`)**: Added a 15,388-prose-word authoritative corridor terminology reference cross-cited against 277 unique corpus sources.

### Wave 4: Adversarial Verification, Cross-Era Knowledge Graph Enrichment & Cross-Corpus Consistency Sweep

- **Independent Adversarial Verification**: Every narrative volume, JSON shard, Borden number, radiocarbon HPD interval, statutory/regulatory citation, Supreme Court citation, census return, geographic coordinate, ISBN/DOI/URL, and pipeline script underwent independent read-only adversarial verification across dedicated historical and technical verifiers. All identified `[CRITICAL]`, `[MAJOR]`, and `[MINOR]` errata were resolved and re-verified before integration.
- **Cross-Era Knowledge Graph Linking**: Enriched all 8 timeline shards using `audit_corpus.py --suggest-links` and manual historical review to **2,195** verified cross-era graph links (**1,655** `place_ids` across 323/324 events and **540** `entity_ids` across 244/324 events) with zero anachronistic links.
- **Final Cross-Corpus Contradiction & BibTeX Sweep**: Harmonized dates, statutory citations, population figures, settlement totals, radiocarbon calibrations, and BibTeX identifier formats across all 20 volumes and 35 JSON shards, achieving **0 validation errors**, **0 warnings** (`validate_kb.py --strict`), **0 Markdown hygiene issues** (`audit_corpus.py`), and **100% passing unit and JS runtime tests**.

### Final v1.0.0 Verified Totals

- **20 Volumes**: 141,635 prose words (143,427 total words), 5,902 inline citations (`41.7` per 1,000 words).
- **1,510 Structured Records across 35 JSON Shards**: 532 sources (67.5% Tier 1+2), 324 events, 232 places, 159 entities, 33 protected archaeology sites, 22 treaties/claims, 186 census rows, 22 historiographical disputes/myths.
- **2,195 Cross-Era Links**: 1,655 event-to-place links + 540 event-to-entity links.
