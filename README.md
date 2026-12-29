# GENGTA — Historical Reference & Knowledge Base for the Lake Ontario–Lake Simcoe Corridor

**GENGTA** (*Greater & Historic Ontario–Simcoe Corridor Knowledge Base*) is an offline-capable, source-cited historical encyclopedia, gazetteer, structured knowledge graph, and interactive atlas for the lands and waters between **Lake Ontario** and **Lake Simcoe** in south-central Ontario, spanning deep Precambrian time (~1.3–1.0 Ga) through **2026**.

- **Live Public Atlas & Open Data Portal**: [https://gengta.eyeeh.ca](https://gengta.eyeeh.ca)
- **Canonical SHA-256 Git Repository**: [https://github.com/adpaolucci/GENGTA](https://github.com/adpaolucci/GENGTA)

Every factual claim across GENGTA's **26 narrative volumes** and **2,054 structured records** is cryptographically versioned in a native **SHA-256 Git repository** and traced to **821 independently verified bibliographic sources** with automated schema, coordinate-ethics, referential-integrity, and Markdown-hygiene enforcement. Coverage includes institutional farmsteads and correctional landscapes such as **Langstaff Jail Farm**, corridor rural heritage crossroads, and open geospatial / digital-twin initiatives including [`farm.paolucci.ca`](https://farm.paolucci.ca) and [`deep.eyeeh.ca`](https://deep.eyeeh.ca) (`EyeEh-deep`).

---

## Geographic Scope of the Corridor

The GENGTA corridor encompasses the physiographic land bridge, moraine divide, watersheds, portage routes, Indigenous territories, treaty tracts, colonial surveys, railways, and modern metropolitan infrastructure linking the north shore of Lake Ontario with the south shore of Lake Simcoe:

- **Corridor Bounding Box**: Latitude `43.40° N` to `44.75° N`, Longitude `80.20° W` to `78.50° W`.
- **Physiographic Spine**: Oak Ridges Moraine, Niagara Escarpment (western flank), Glacial Lake Iroquois Shoreline Bluff, Peel Plain, South Slope, Schomberg Clay Plain, Simcoe Lowlands, Simcoe Uplands, and Holland Marsh.
- **Primary Watersheds**: Credit, Etobicoke, Mimico, Humber, Don, Highland, Rouge, Duffins, Lynde, and Oshawa drainages flowing south to Lake Ontario; West/East Holland, Schomberg, Maskinonge, Black, Pefferlaw, and Lovers Creek drainages flowing north to Lake Simcoe.
- **Sovereignty & Jurisdictions**: Traditional and treaty territories of the Wendat (Huron-Wendat), Haudenosaunee (Seneca, Cayuga), and Anishinaabeg (Mississaugas of the Credit, Chippewas of Georgina Island, Chippewas of Rama, Beausoleil First Nation, and Williams Treaties First Nations), alongside Toronto, York Region, Peel Region, Durham Region, and southern/central Simcoe County (historic Home District and York, Simcoe, Peel, and Ontario counties).

---

## Live-Verified Corpus Inventory (v1.3.0)

*All metrics verified directly via `python scripts/validate_kb.py --strict --json-report` (`Errors: 0 | Warnings: 0`) and `python scripts/audit_corpus.py --json` (`Markdown Hygiene Issues: 0`).*

| Corpus Dimension | Verified Count | Scope & Quality Notes |
| :--- | ---: | :--- |
| **Narrative Volumes** | **26** | 6 Era Volumes + 8 Gazetteers & Reference Guides + 12 Thematic Monographs |
| **Narrative Prose Length** | **199,557 words** | 203,474 total words (26 Markdown volumes across `docs/eras/`, `docs/gazetteer/`, `docs/themes/`) |
| **Inline Narrative Citations** | **8,001** | `40.1` verified `[SRC-...]` citations per 1,000 prose words; 100% resolved, `0` orphans |
| **Verified Bibliographic Sources** | **821** | 22 shards (`01`–`22`, 100% deduplicated): **251** `tier1_primary` + **287** `tier2_scholarly` (**65.5% Tier 1+2**), **254** `tier3_official`, **29** `tier4_reference` |
| **Chronological Timeline Events** | **430** | 11 shards (`01`–`11`) spanning Precambrian Grenville Orogeny (~1.3–1.0 Ga) through November 2026 |
| **Cross-Era Knowledge Graph Links** | **2,731** | **1,944** `place_ids` (429/430 events) + **787** `entity_ids` (362/430 events), 100% resolved |
| **Georeferenced Corridor Places** | **296** | 7 shards (`01`–`07`) strictly inside `[43.40, 44.75]` N × `[-80.20, -78.50]` W; sensitive sites `watershed_generalized` |
| **Structured Entities** | **238** | 6 shards (`01`–`06`) covering people, Indigenous nations, governments, railways/transit, courts/institutions, estates, military & religious communities |
| **Protected Archaeological Sites** | **33** | 1 shard (`ARC-001`–`ARC-033`); verified Borden numbers; **zero lootable coordinates** |
| **Treaties, Covenants & Claims** | **22** | 1 shard (`TRT-001`–`TRT-022`, 1701–2026), including 2010–2026 Specific Claims settlements |
| **Census & Population Series** | **186** | 1 shard (`DEM-001`–`DEM-186`, 1793–2021) with explicit boundary-discontinuity notes |
| **Historiographical Disputes & Myths** | **28** | 2 shards (`DSP-001`–`DSP-028`): chronology revisions, etymologies, legal disputes, archival gaps, debunked myths |
| **Total Structured JSON Records** | **2,054** | Across **51** UTF-8 BOM-free JSON shards validated against **8** Draft 2020-12 JSON Schemas |

---

## Complete Directory of Volumes & Reference Docs

### Era Volumes (`docs/eras/` — 6 Volumes)

1. [Era 1: Deep Time, Bedrock Geology, Pleistocene Glaciation, and Pre-Contact Ecology](docs/eras/01-deep-time-geology-and-glaciation.md) — 5,828 prose words, 259 citations
2. [Era 2: Twelve Millennia of Indigenous Presence and Pre-Contact Archaeology (ca. 11,000 BCE – 1615 CE)](docs/eras/02-indigenous-pre-contact-archaeology.md) — 6,762 prose words, 244 citations
3. [Era 3: Contact, Fur Trade, Haudenosaunee & Anishinaabe Sovereignty (1600–1791)](docs/eras/03-contact-fur-trade-haudenosaunee-anishinaabe.md) — 7,229 prose words, 352 citations
4. [Era 4: Treaties, Upper Canada, Survey, Settlement, War & Rebellion (1787–1849)](docs/eras/04-treaties-upper-canada-and-settlement.md) — 11,138 prose words, 549 citations
5. [Era 5: Railways, Industrialization, Radials, Waterways, and the World Wars (1850–1945)](docs/eras/05-railways-industrialization-and-radials.md) — 7,884 prose words, 301 citations
6. [Era 6: Suburbanization, Metropolitan Governance, and the Modern Corridor (1945–2026)](docs/eras/06-suburbanization-metropolitan-and-modern-corridor.md) — 6,834 prose words, 251 citations

### Gazetteers & Reference Guides (`docs/gazetteer/` — 8 Volumes)

1. [Physiographic Regions, Watersheds, and Waterbodies of the Lake Ontario–Lake Simcoe Corridor](docs/gazetteer/watersheds-and-physiography.md) — 3,903 prose words, 190 citations
2. [Indigenous Nations, Crown Treaties, Land Claims, and Heritage Sites (1701–2026)](docs/gazetteer/indigenous-nations-treaties-and-sites.md) — 6,151 prose words, 259 citations
3. [Municipalities, Historic Townships, and First Nations Jurisdictions](docs/gazetteer/municipalities-and-historic-townships.md) — 5,302 prose words, 272 citations
4. [Longitudinal Transportation Corridors and Trunk Infrastructure (Pre-Contact to 2026)](docs/gazetteer/transportation-corridors-and-infrastructure.md) — 5,267 prose words, 176 citations
5. [Demographics, Settlement Waves, and Cultural Geography (Pre-Contact–2026)](docs/gazetteer/demographics-settlement-and-culture.md) — 3,381 prose words, 171 citations
6. [Historiography, Contested Facts, Myth-Busting, and Archival Gaps](docs/gazetteer/historiography-disputes-and-gaps.md) — 10,259 prose words, 381 citations
7. [Regional Historical Glossary and Terminology Reference](docs/gazetteer/glossary-and-terminology.md) — 15,388 prose words, 661 citations
8. [Open Data, Geospatial, 3D Digital Twin, and Digital Humanities Resource Directory](docs/gazetteer/open-data-geospatial-and-digital-resources.md) — 7,960 prose words, 283 citations (covering municipal/provincial open-data catalogs, LiDAR/orthophoto archives, `deep.eyeeh.ca` / `EyeEh-deep`, and `farm.paolucci.ca`)

### Thematic Monographs (`docs/themes/` — 12 Volumes)

1. [Archival Collections, Primary-Source Repositories, and Research Guide](docs/themes/01-archival-collections-and-research-guide.md) — 6,622 prose words, 283 citations
2. [Environmental, Ecological, and Agricultural History of the Corridor](docs/themes/02-agriculture-ecology-and-environmental-history.md) — 6,414 prose words, 199 citations
3. [Architecture, Built Heritage, and Cultural Landscapes](docs/themes/03-architecture-heritage-and-built-environment.md) — 6,009 prose words, 231 citations
4. [Economic, Industrial, Aerospace, and Labour History (1793–2026)](docs/themes/04-economy-industry-and-labour-history.md) — 5,872 prose words, 208 citations
5. [Local Histories & Lost Villages of the Lake Ontario–Lake Simcoe Corridor](docs/themes/05-local-histories-and-lost-villages.md) — 8,485 prose words, 390 citations
6. [Historical Cartography and Spatial Evolution (1616–2026)](docs/themes/06-historical-cartography-and-spatial-evolution.md) — 6,144 prose words, 275 citations
7. [Public Health, Education, Science, Media, and Cultural Institutions (1827–2026)](docs/themes/07-civic-institutions-public-health-and-culture.md) — 6,763 prose words, 250 citations
8. [Law, Politics, Policing, Civil Rights & Electoral History (1792–2026)](docs/themes/08-law-politics-policing-and-civic-governance.md) — 11,319 prose words, 370 citations
9. [Religion, Faith Communities, and Civil Society (Pre-Contact–2026)](docs/themes/09-religion-faith-communities-and-civil-society.md) — 8,448 prose words, 300 citations
10. [Institutional Farms, Asylums, Reformatories, Sanatoria & Internment Landscapes (1837–2026)](docs/themes/10-institutional-farms-asylums-and-reformatories.md) — 8,248 prose words, 287 citations (including Langstaff Jail Farm)
11. [Heritage Farmsteads, Country Estates, and Rural Crossroads (1794–2026)](docs/themes/11-heritage-farmsteads-estates-and-rural-crossroads.md) — 10,428 prose words, 423 citations
12. [Major Disasters, Extreme Weather, Energy Transitions, and Civic Engineering Landmarks (1808–2026)](docs/themes/12-disasters-energy-and-engineering-landmarks.md) — 11,519 prose words, 436 citations

### Governance, Schemas & Release History

- [METHODOLOGY.md](METHODOLOGY.md) — Source tiers, radiocarbon & geological chronology, archaeological site-protection ethics, Indigenous protocols, and verification workflow.
- [CITATIONS.md](CITATIONS.md) — Canonical `[SRC-...]` traceability, Markdown currency escaping rules, and SHA-256 commit citation format.
- [CHANGELOG.md](CHANGELOG.md) — Multi-wave build history, adversarial verification log, cross-era graph enrichment, and v1.0.0–v1.3.0 release summaries.
- Draft 2020-12 JSON Schemas (`data/schemas/`):
  [source.schema.json](data/schemas/source.schema.json) |
  [event.schema.json](data/schemas/event.schema.json) |
  [place.schema.json](data/schemas/place.schema.json) |
  [treaty.schema.json](data/schemas/treaty.schema.json) |
  [archaeology.schema.json](data/schemas/archaeology.schema.json) |
  [entity.schema.json](data/schemas/entity.schema.json) |
  [demographic.schema.json](data/schemas/demographic.schema.json) |
  [dispute.schema.json](data/schemas/dispute.schema.json)
- Wave 5 Structured Data Additions (`v1.1.0`):
  [05_civic_law_faith_culture.json](data/entities/05_civic_law_faith_culture.json) |
  [09_law_politics_faith.json](data/timeline/09_law_politics_faith.json) |
  [15_law_politics.json](data/sources/15_law_politics.json) |
  [16_religion_civil_society.json](data/sources/16_religion_civil_society.json) |
  [17_biographies_supplement.json](data/sources/17_biographies_supplement.json)
- Wave 6 Structured Data Additions (`v1.3.0` — 11 new shards + enriched `06_modern_1945_2026.json`):
  [18_institutional_landscapes.json](data/sources/18_institutional_landscapes.json) |
  [19_farmsteads_estates.json](data/sources/19_farmsteads_estates.json) |
  [20_disasters_energy.json](data/sources/20_disasters_energy.json) |
  [21_open_data_digital_resources.json](data/sources/21_open_data_digital_resources.json) |
  [22_wave6_entities_supplement.json](data/sources/22_wave6_entities_supplement.json) |
  [06_institutions_estates_landmarks.json](data/places/06_institutions_estates_landmarks.json) |
  [07_farmsteads_estates.json](data/places/07_farmsteads_estates.json) |
  [06_institutions_estates_disasters.json](data/entities/06_institutions_estates_disasters.json) |
  [10_institutions_disasters_landmarks.json](data/timeline/10_institutions_disasters_landmarks.json) |
  [11_disasters_energy_landmarks.json](data/timeline/11_disasters_energy_landmarks.json) |
  [wave6_disputes.json](data/disputes/wave6_disputes.json)

---

## Repository Layout

```text
GENGTA/
├── README.md                 # Publication overview, verified inventory & CLI quickstart
├── METHODOLOGY.md            # Evidentiary tiers, dating conventions & site-protection ethics
├── CITATIONS.md              # [SRC-...] traceability & repository citation standards
├── CHANGELOG.md              # v1.0.0–v1.3.0 multi-wave construction & release record
├── wrangler.jsonc            # Cloudflare Workers Static Assets config (gengta.eyeeh.ca)
├── data/
│   ├── schemas/              # 8 JSON Schema Draft 2020-12 definitions
│   ├── sources/              # 22 bibliographic shards (01–22; 821 unique sources, SRC-*-NNN)
│   ├── timeline/             # 11 chronological event shards (01–11; 430 events)
│   ├── places/               # 7 georeferenced place shards (01–07; 296 places, PLC-*-NNN)
│   ├── treaties/             # 1 treaty & claims shard (22 records, TRT-NNN)
│   ├── archaeology/          # 1 protected archaeology shard (33 sites, ARC-NNN)
│   ├── entities/             # 6 entity shards (01–06; 238 records, ENT-*-NNN)
│   ├── demographics/         # 1 historical census shard (186 rows, DEM-NNN)
│   └── disputes/             # 2 historiography & myths shards (28 records, DSP-NNN)
├── docs/
│   ├── eras/                 # 6 Era Volumes (deep time through 2026)
│   ├── gazetteer/            # 8 Gazetteers, Open-Data Directory, Historiography & Glossary
│   └── themes/               # 12 Thematic Monographs (01–12)
├── scripts/
│   ├── validate_kb.py        # Strict schema, SHA-256, bounds, citation & Markdown validator
│   ├── audit_corpus.py       # Read-only corpus diagnostics, gap & link-suggestion auditor
│   ├── build_db.py           # Normalized SQLite + FTS5 compiler & unified JSON exporter
│   ├── query_kb.py           # Diacritic-aware CLI search and structured query interface
│   ├── export_kb.py          # Reproducible GeoJSON, BibTeX, RFC 4180 CSV & Almanac exporter
│   ├── build_site.py         # Standalone offline zero-CDN Explorer v2 HTML generator
│   └── build_web.py          # Multi-asset public website builder for dist/web/ (gengta.eyeeh.ca)
├── tests/
│   └── test_kb.py            # stdlib unittest + Bun JS runtime verification suite
└── dist/                     # Reproducible local build artifacts (gitignored)
    ├── gengta.sqlite         # Normalized SQLite database with unicode61 FTS5 index
    ├── compiled/             # Merged unified JSON tables + manifest.json
    ├── exports/              # places.geojson, bibliography.bib, csv/*.csv, Almanac .md
    ├── site/index.html       # Self-contained offline Explorer v2 web atlas
    └── web/                  # Production multi-asset site deployed to https://gengta.eyeeh.ca
```

---

## SHA-256 Git Repository Verification

GENGTA was initialized natively with Git's **SHA-256 object format** from commit zero (`git init --object-format=sha256 -b main`). Every commit, tree, and blob digest is a 64-character SHA-256 hash (*requires Git 2.29+*).

Verify object format and full cryptographic graph integrity locally:

```powershell
git rev-parse --show-object-format
# Expected output: sha256

git fsck --full
# Expected exit code: 0
```

---

## Pipeline Quickstart (Zero External Dependencies)

All six pipeline scripts run exclusively on the **Python 3.13 standard library**—zero `pip install`, zero virtual environments, and zero network calls required.

### 1. Strict Validation & Corpus Diagnostics

```powershell
python scripts/validate_kb.py --strict
python scripts/validate_kb.py --strict --json-report
python scripts/audit_corpus.py
python scripts/audit_corpus.py --suggest-links --json
```

### 2. Compile SQLite + FTS5 Database & Unified JSON

```powershell
python scripts/build_db.py
```

Builds `dist/gengta.sqlite` (normalized relational tables, cross-era `event_places` / `event_entities` / `record_sources` junctions, and diacritic-insensitive `fts_documents` FTS5 search across all 2,054 structured records and all 26 narrative volumes) plus merged JSON tables in `dist/compiled/`.

### 3. Query from the Command Line

```powershell
python scripts/query_kb.py stats
python scripts/query_kb.py docs --category themes
python scripts/query_kb.py search "Oak Ridges Moraine"
python scripts/query_kb.py search "Brule"
python scripts/query_kb.py timeline --era upper_canada --from 1790 --to 1840
python scripts/query_kb.py timeline --theme treaties
python scripts/query_kb.py place "Fort Rouillé"
python scripts/query_kb.py place "Holland Landing"
python scripts/query_kb.py treaties
python scripts/query_kb.py archaeology --watershed Rouge
python scripts/query_kb.py disputes
python scripts/query_kb.py demographics --jurisdiction Toronto
python scripts/query_kb.py source SRC-DT-001
python scripts/query_kb.py source SRC-PC-001
```

### 4. Generate Reproducible Research Exports

```powershell
python scripts/export_kb.py
```

Generates under `dist/exports/`:

- `places.geojson` — RFC 7946 WGS84 `[lon, lat]` FeatureCollection of all 296 places for QGIS/ArcGIS (strictly excluding protected `ARC-*` archaeological records).
- `bibliography.bib` — Valid BibTeX bibliography of all 821 sources with single-pass LaTeX escaping and verbatim `url`/`doi`/`isbn` fields.
- `csv/{timeline,places,treaties,archaeology,entities,demographics,disputes,sources}.csv` — UTF-8 BOM-free RFC 4180 CSV tables for pandas, R, or spreadsheets.
- `GENGTA-Chronology-Almanac.md` — Era-grouped Markdown chronological almanac resolving linked places, entities, and `[SRC-...]` citations.

### 5. Build the Standalone Offline Explorer v2

```powershell
python scripts/build_site.py
```

Generates a single-file, zero-CDN, responsive HTML web atlas at `dist/site/index.html` featuring:

- **Interactive SVG Corridor Map v2**: True `cos(44.075°)` aspect projection, drag-to-pan, wheel & button zoom (`1.0×`–`6.0×`) with dynamic scale bar, 8 toggleable overlay layers (Oak Ridges Moraine, Glacial Lake Iroquois Shoreline, Niagara Escarpment, Rivers, Western & Eastern Carrying-Place Trails, Yonge Street, 1853 Northern Railway, Highways 400/401/404/407), and click-to-open **Place Dossiers** showing cross-era linked timeline events and citations.
- **Interactive Entity Dossiers**, **Filterable Chronological Timeline**, **Treaties & Claims Table**, **Protected Archaeology Catalog**, **Demographics Comparator** (linear/log SVG chart), **Historiography & Debunked Myths Panel**, **Era Volumes & Gazetteers Reader**, **Thematic Monographs Reader**, **Bibliography Filter**, **Instant Diacritic-Insensitive Global Search** (`/`), and **Offline Chicago 17th / BibTeX Citation Export** inside every source modal.

Open `dist/site/index.html` directly in any modern browser—no web server or internet connection required.

### 6. Build & Deploy the Public Multi-Asset Website (`dist/web/` -> `https://gengta.eyeeh.ca`)

```powershell
python scripts/build_web.py
# Or build both offline HTML and multi-asset web directory in one step:
python scripts/build_site.py --web-dir dist/web
```

Generates `dist/web/` with zero external CDNs or inline scripts (`script-src 'self'` CSP in `_headers`), split fast-load JSON (`data/core.json` + 26 lazy-loaded `data/chapters/<slug>.json` volumes), shareable URL hash deep-links (`#map`, `#chapters/<slug>`, `#themes/<slug>`, `#place/<id>`, `#entity/<id>`, `#treaty/<id>`, `#downloads`, `#search?q=...`), native Light/Dark/System color-scheme support, WCAG AA `<dialog closedby="any">` / ARIA tablist accessibility, and direct downloads under `/downloads/` (SQLite, GeoJSON, BibTeX, Almanac, 8 CSVs, and standalone offline HTML).

Deploy to Cloudflare Workers Static Assets (`wrangler.jsonc`):

```powershell
Remove-Item Env:CLOUDFLARE_API_TOKEN -ErrorAction SilentlyContinue
Remove-Item Env:CLOUDFLARE_ACCOUNT_ID -ErrorAction SilentlyContinue
bun x wrangler deploy --dry-run
bun x wrangler deploy
```

### 7. Run the Automated Test Suite

```powershell
python -m unittest discover -s tests -v
```

---

## Build Artifact Policy

Generated outputs under `dist/` (`dist/gengta.sqlite`, `dist/compiled/`, `dist/exports/`, `dist/site/index.html`, and `dist/web/`) are excluded via `.gitignore` and reproduced deterministically from tracked `data/` shards and `docs/` volumes, keeping SHA-256 Git history pure text, lightweight, and human-auditable.
