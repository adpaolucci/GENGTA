# Citations & Source Traceability

Every factual statement in GENGTA—across both structured JSON shards and narrative Markdown chapters—is traceable to one or more canonical bibliographic entries in `data/sources/*.json`.

## 1. Source Identifier Format

All source IDs follow the pattern `^SRC-[A-Z]{2,4}-\d{3}$`:

- `SRC` — Fixed bibliographic prefix.
- `[A-Z]{2,4}` — Domain or era shard code (2 to 4 uppercase letters), for example:
  - `GEO` — Geology, glaciation, Oak Ridges Moraine, watersheds
  - `PRE` / `ARC` — Pre-contact Indigenous history and archaeology
  - `CON` / `FUR` — Contact, Haudenosaunee/Anishinaabe presence, fur trade
  - `TRT` — Treaties, proclamations, and land claims
  - `UPC` — Upper Canada, York, Yonge Street, 1837 Rebellion
  - `IND` / `RLW` — Industrialization, railways, and urban growth
  - `MOD` — Post-1945 corridor, Metro/GTA, Greenbelt, transit, demographics
  - `GAZ` / `REF` — Gazetteer, cartography, and general reference works
- `\d{3}` — Zero-padded 3-digit sequence number (`001` through `999`).

## 2. How Citations Map to Records

### Structured Data (`data/<domain>/*.json`)

Every non-source record (`event`, `place`, `treaty`, `archaeology`, `entity`, `demographic`, `dispute`) carries a required, non-empty `source_ids` array:

```json
"source_ids": ["SRC-UPC-001", "SRC-TRT-004"]
```

### Narrative Chapters (`docs/eras/`, `docs/gazetteer/`, `docs/themes/`)

Inline citations in Markdown prose—spanning Era Volumes (`docs/eras/*.md`), Gazetteer reference guides (`docs/gazetteer/*.md`), and Thematic Monographs (`docs/themes/*.md`)—reference canonical source IDs inside square brackets:

- Single source: `[SRC-GEO-001]`
- Multiple sources: `[SRC-GEO-001; SRC-GEO-004]` or `[SRC-GEO-001, SRC-GEO-004]`
- With page/section locator: `[SRC-UPC-003, pp. 42-45]`

The validator (`scripts/validate_kb.py`) parses every bracketed `SRC-...` reference in `docs/**/*.md` (excluding fenced code blocks and inline code spans) and fails with a non-zero exit code if any cited ID is missing from `data/sources/*.json`.

## 3. Source Record Fields

Each bibliographic entry in `data/sources/*.json` stores:

- `id`: Canonical identifier (`SRC-XXX-NNN`).
- `title`: Full title of the work, archival file, statute, or dataset.
- `authors`: Ordered list of personal or institutional authors.
- `year`: Publication or creation year (integer or string range/date).
- `publisher`: Issuing archive, press, journal, or government body.
- `source_type`: Document classification (see [METHODOLOGY.md](METHODOLOGY.md)).
- `tier`: Evidentiary tier (`tier1_primary` through `tier4_reference`).
- `url`: Stable permalink when publicly available, or `null`.
- `identifier`: ISBN, DOI, archival fonds/call number, statute citation, or Borden/catalogue reference, or `null`.
- `notes`: Scope note explaining what the source establishes in GENGTA.

## 4. Markdown Currency Formatting Convention

When citing historical monetary figures in Markdown prose or tables (such as treaty payments, railway subsidies, or census property valuations), always escape literal dollar signs (`\$1,700`, `\$145 million`) or wrap monetary tokens in backticks (`` `$10` ``) so Markdown renderers with KaTeX math support do not misinterpret paired dollar signs as inline LaTeX equations. Inside inline code spans (backticks), `$` already renders literally—do **not** add a backslash inside backticks (write `` `$145 million` ``, never `` `\$145 million` ``). Run `python scripts/audit_corpus.py` to check for both unescaped `$` traps and backtick-wrapped literal backslash traps.

## 5. How to Cite GENGTA

Because GENGTA uses a **SHA-256 Git repository**, external researchers can cite an exact, cryptographically immutable state of the knowledge base using its commit hash:

> GENGTA Contributors. *GENGTA: Historical Reference and Knowledge Base for the Lake Ontario–Lake Simcoe Corridor*. Git SHA-256 commit `<64-char-commit-hash>`, accessed YYYY-MM-DD.

To cite a specific structured record, include its stable ID (for example, `EVT-UPC-001`, `TRT-002`, `ARC-005`, or `DSP-001`) alongside the underlying primary/scholarly sources listed in its `source_ids` field.
