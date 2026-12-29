# GENGTA — Lake Ontario to Lake Simcoe Historical Knowledge Base

**GENGTA** is a structured, source-cited historical reference, gazetteer, and queryable knowledge base for the geographic corridor between **Lake Ontario** and **Lake Simcoe** in south-central Ontario, spanning deep geological time (~1.1 Ga) through 2026.

## Geographic Scope of the Corridor

The GENGTA corridor encompasses the land bridge, physiographic ridges, watersheds, portage routes, Indigenous territories, treaties, settlements, and modern transport axes linking the north shore of Lake Ontario with the south shore of Lake Simcoe:

- **Bounding Box**: Latitude `43.40° N` to `44.75° N`, Longitude `80.20° W` to `78.50° W`.
- **Key Landforms**: Oak Ridges Moraine, Niagara Escarpment (western flank), Iroquois Shore Bluff, Peel Plain, South Slope, Simcoe Lowlands, and Holland Marsh.
- **Primary Watersheds**: Humber, Don, Rouge, Credit, Etobicoke, Mimico, Highland, Duffins, Lynde, and Oshawa creeks draining south to Lake Ontario; Holland, Schomberg, Maskinonge, Black, and Pefferlaw rivers draining north to Lake Simcoe.
- **Core Jurisdictions**: Toronto, York Region, Simcoe County (southern corridor), Peel Region, Durham Region, and historic Home District / York County / Simcoe County / Ontario County / Peel County boundaries, alongside the treaty and traditional territories of the Anishinaabeg (Mississaugas, Chippewas), Wendat (Huron-Wendat), and Haudenosaunee nations.

## Repository Architecture

```text
GENGTA/
├── README.md                 # Architectural overview and pipeline usage
├── METHODOLOGY.md            # Source tiers, chronology, ethics, and verification rules
├── CITATIONS.md              # Citation format and [SRC-...] traceability
├── data/
│   ├── schemas/              # JSON Schema Draft 2020-12 definitions (8 record types)
│   ├── sources/              # Master bibliographic shards (SRC-*-NNN)
│   ├── timeline/             # Chronological event shards (EVT-*-NNN)
│   ├── places/               # Gazetteer & coordinate shards (PLC-*-NNN)
│   ├── treaties/             # Treaties, covenants & land claims (TRT-NNN)
│   ├── archaeology/          # Protected archaeological site summaries (ARC-NNN)
│   ├── entities/             # People, nations, municipalities & institutions (ENT-*-NNN)
│   ├── demographics/         # Historical census & population series (DEM-NNN)
│   └── disputes/             # Historiographical debates & debunked myths (DSP-NNN)
├── docs/
│   ├── eras/                 # Long-form narrative chapters across six historical eras
│   └── gazetteer/            # Topical & geographic reference guides
├── scripts/
│   ├── validate_kb.py        # Schema, bounds, referential integrity & Markdown linter
│   ├── build_db.py           # SQLite + FTS5 compiler and unified JSON exporter
│   ├── query_kb.py           # Command-line search and structured query tool
│   └── build_site.py         # Standalone, offline, zero-CDN HTML explorer generator
├── tests/
│   └── test_kb.py            # stdlib unittest suite for pipeline & live corpus
└── dist/                     # Reproducible local build artifacts (gitignored)
    ├── gengta.sqlite         # Normalized SQLite database with FTS5 full-text index
    ├── compiled/             # Merged JSON tables across all shards
    └── site/index.html       # Self-contained offline static web explorer
```

## SHA-256 Git Repository Integrity

GENGTA is initialized natively with Git's **SHA-256 object format** from commit zero (`git init --object-format=sha256 -b main`). Every commit, tree, and blob hash is a 64-character SHA-256 digest.

Verify repository format locally:

```powershell
git rev-parse --show-object-format
# Expected output: sha256
```

*Requires Git 2.29+ (verified on Git 2.56.1).*

## Pipeline Usage (Zero External Dependencies)

All pipeline scripts run exclusively on the **Python 3.13 standard library** (`json`, `sqlite3`, `re`, `pathlib`, `argparse`, `unittest`, `html`, `subprocess`). No `pip install`, virtual environment, or network access is required.

### 1. Validate the Knowledge Base

Checks SHA-256 Git format, envelope structure, field types, enums, regex IDs, global uniqueness, bounding box coordinates, cross-shard referential integrity (`source_ids`, `place_ids`, `entity_ids`), Markdown `[SRC-...]` citations across `docs/**/*.md`, orphan sources, and unescaped currency `$` traps:

```powershell
python scripts/validate_kb.py
python scripts/validate_kb.py --strict
python scripts/validate_kb.py --json-report
```

### 2. Compile SQLite Database & Unified JSON

Builds `dist/gengta.sqlite` (normalized tables plus an `fts_documents` FTS5 virtual table indexing all structured records and Markdown chapter sections) and writes merged tables to `dist/compiled/`:

```powershell
python scripts/build_db.py
```

### 3. Query from the Command Line

```powershell
python scripts/query_kb.py stats
python scripts/query_kb.py search "Oak Ridges Moraine"
python scripts/query_kb.py timeline --era upper_canada --from 1790 --to 1840
python scripts/query_kb.py timeline --theme treaties
python scripts/query_kb.py place "Holland Landing"
python scripts/query_kb.py treaties
python scripts/query_kb.py archaeology
python scripts/query_kb.py disputes
python scripts/query_kb.py demographics --jurisdiction Toronto
python scripts/query_kb.py source SRC-GEO-001
```

### 4. Build the Offline Static Explorer

Generates a single-file, zero-CDN, responsive HTML explorer at `dist/site/index.html` featuring an interactive SVG corridor map, filterable chronological timeline, treaties table, archaeology catalog, demographics comparator, historiography/myths panel, Markdown chapter reader, bibliography browser, and instant client-side search:

```powershell
python scripts/build_site.py
```

Open `dist/site/index.html` directly in any modern browser—no web server or internet connection required.

### 5. Run the Test Suite

```powershell
python -m unittest discover -s tests -v
```

## Build Artifact Policy

Generated outputs under `dist/` (`dist/gengta.sqlite`, `dist/compiled/`, and `dist/site/index.html`) are excluded via `.gitignore` and reproduced deterministically from tracked `data/` shards and `docs/` chapters. This keeps Git history text-only, auditable, and free of binary churn.

## Corpus Status

*v1 Architecture Initialized — corpus statistics will be updated upon completion of the era data and narrative ingestion waves.*

## Governance & Reference

- See [METHODOLOGY.md](METHODOLOGY.md) for source tiers, dating conventions, archaeological site ethics, and Indigenous protocol standards.
- See [CITATIONS.md](CITATIONS.md) for inline citation rules and how to cite GENGTA snapshots.
