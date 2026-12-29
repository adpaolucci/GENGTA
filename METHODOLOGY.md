# GENGTA Historical & Data Methodology

This document defines the evidentiary standards, chronological conventions, ethical constraints, and automated verification rules governing all structured records (`data/`) and narrative chapters (`docs/`) in GENGTA.

## 1. Source Reliability Tiers

Every bibliographic record in `data/sources/*.json` is assigned both a `source_type` and an evidentiary `tier`:

| Tier | Label | Scope & Examples |
| :--- | :--- | :--- |
| `tier1_primary` | Primary & Legal Sources | Archival manuscripts, original treaty texts, Crown patents and Orders-in-Council, contemporary diaries/letters/surveys, official census schedules, statutes, and published tribunal decisions (`primary_archive`, `treaty_legal`). |
| `tier2_scholarly` | Peer-Reviewed & Archaeological Scholarship | Peer-reviewed journal articles, radiocarbon/archaeological excavation reports, university-press historical monographs, and geological survey memoirs (`peer_reviewed`, `archaeological_report`, `academic_monograph`). |
| `tier3_official` | Government, Museum & Institutional Records | Statistics Canada releases, provincial/municipal archives summaries, Ontario Geological Survey maps, Parks Canada / Ontario Heritage Trust plaques and reports, conservation authority watershed studies (`government_official`, `museum_heritage`). |
| `tier4_reference` | Reference Works & Contemporary Reporting | Encyclopedic syntheses (*Dictionary of Canadian Biography*, *The Canadian Encyclopedia*), vetted local historical society compendia, and contemporaneous journalism for recent 21st-century developments (`reference_encyclopedia`, `news_contemporary`). |

**Evidentiary Rule**: Every claim in a structured record must cite at least one valid source ID in `source_ids`. Contested historical claims, treaty terms, and pre-contact chronological revisions should anchor on `tier1_primary` or `tier2_scholarly` evidence wherever available.

## 2. Chronology & Dating Conventions

Because GENGTA spans more than a billion years of geological history through contemporary 2026 infrastructure and governance, every temporal record separates **human-readable display dates** from a **machine-sortable numeric year** (`sort_year`):

- **Deep Geological Time (`deep_time`)**: Expressed in `Ga` (billions of years ago), `Ma` (millions of years ago), or `ka` (thousands of years ago) in `date_display`, with negative `sort_year` values representing years before the Common Era (e.g., `-1100000000` for ~1.1 Ga Grenville Orogeny; `-13500` for ~13.5 ka Lake Iroquois / Oak Ridges Moraine deposition).
- **Pre-Contact & Radiocarbon Chronology (`pre_contact`)**: Expressed in calibrated years before present (`cal BP`, anchored to 1950 CE) and/or `BCE` / `CE` in `date_display`. Where modern Bayesian AMS radiocarbon re-dating (e.g., Manning et al. 2018; Birch et al. 2021) has shifted Ancestral Wendat village sequences by 50–100 years relative to legacy ceramic seriations, both the updated calibrated range and the revision history are documented in `chronology_notes` and `data/disputes/`.
- **Historical Era Dates (`contact_fur_trade`, `upper_canada`, `industrial_rail`, `modern_corridor`)**: Use ISO-style strings (`YYYY`, `YYYY-MM`, or `YYYY-MM-DD`) in `date_start` / `date_end` where known, and positive `sort_year` numbers (integers or fractional years when sub-year ordering is meaningful).
- **Date Precision Enum (`date_precision`)**:
  - `exact_day` — Exact calendar day verified in primary records.
  - `month` — Verified to calendar month and year.
  - `year` — Verified to calendar year.
  - `decade` — Known within a ~10-year window.
  - `century` — Known within a ~100-year window.
  - `millennium` — Radiocarbon or archaeological horizon precision.
  - `geological` — Stratigraphic or geochronological interval.

## 3. Confidence Grading

Every event in `data/timeline/*.json` carries a `confidence` level:

| Level | Definition |
| :--- | :--- |
| `verified` | Directly attested by dated primary documentary, statutory, cartographic, or instrumental records with no material scholarly dispute. |
| `scholarly_consensus` | Supported by converging peer-reviewed historical, archaeological, or geological evidence where exact dates or details rely on synthesis rather than a single contemporaneous document. |
| `contested` | Subject to active legal, historiographical, etymological, or chronological disagreement among credible scholars or treaty parties; cross-referenced in `data/disputes/`. |
| `estimated` | Approximate date, population, or geographic extent derived from demographic modelling, indirect archaeological inference, or incomplete colonial returns. |

## 4. Archaeological Site Protection & Coordinate Ethics

Unauthorized disclosure of exact archaeological site coordinates accelerates looting, illicit surface collecting, and disturbance of Indigenous ancestral burials and village sites. GENGTA enforces strict spatial protection:

1. **No Coordinates on Archaeological Records**: `data/archaeology/*.json` intentionally omits `lat` and `lon` fields. Records provide only `watershed`, `general_location` (e.g., municipality or sub-basin), and published Borden designation (`borden_number`, nullable) where already in public scholarly literature.
2. **Coordinate Precision on Places**: Gazetteer records in `data/places/*.json` must fall inside the corridor bounding box (`lat` in `[43.40, 44.75]`, `lon` in `[-80.20, -78.50]`) and declare `coord_precision`:
   - `exact` — Publicly known towns, intersections, transit stations, rivers, forts, and civic landmarks.
   - `approximate` — Historic hamlets, portage corridors, or former townships whose centroids represent broader zones.
   - `watershed_generalized` — Sensitive Indigenous settlement zones or broad physiographic/watershed centroids intentionally generalized to protect specific heritage locations.

## 5. Indigenous Naming, Territory & Treaty Protocols

- **Endonyms and Historical Names**: GENGTA uses contemporary respectful nation names (e.g., *Anishinaabeg*, *Mississaugas of the Credit First Nation*, *Chippewas of Georgina Island*, *Chippewas of Rama*, *Beausoleil First Nation*, *Wendat / Huron-Wendat*, *Haudenosaunee*, *Seneca*, *Cayuga*) while preserving historical archival spellings (e.g., *Tkaronto*, *Taronto*, *Toronto*, *Ouentironk*, *Teiaiagon*, *Ganatsekwyagon*) in `alternate_names` for searchability and archival continuity.
- **Treaty Neutrality & Precision**: Treaty records (`data/treaties/*.json`) document both Crown administrative numbers (e.g., Treaty 13, Treaty 16, Treaty 18, Williams Treaties) and Indigenous diplomatic/legal perspectives, including unresolved discrepancies in area, consideration, blank-deed controversies, and subsequent Specific Claims settlements (such as the 2010 Toronto Purchase settlement and the 2018 Williams Treaties settlement).
- **Non-Erasure**: Pre-contact and contact-era narratives explicitly reject *terra nullius* framing; the corridor's transport network (including the Humber–Holland Carrying-Place Trail, Kingston Road/Lake Shore trail, and Yonge Street precursor paths) reflects millennia of Indigenous stewardship and movement.

## 6. Historiography & Debunked Myths

Popular corridor history contains durable myths (for example, oversimplified etymologies of "Toronto", claims that Yonge Street is the "longest street in the world", misrepresentations of the 1787/1805 Toronto Purchase, or outdated dates for Wendat village abandonments). Rather than silently ignoring popular claims, GENGTA documents them transparently in `data/disputes/*.json` with competing positions, primary evidence, scholarly consensus, and open questions.

## 7. Automated Verification & Corpus Diagnostics Workflow

Before any release or wave integration, all data and prose (across `docs/eras/`, `docs/gazetteer/`, and `docs/themes/`) pass through automated validation (`python scripts/validate_kb.py --strict`), read-only corpus diagnostics (`python scripts/audit_corpus.py --suggest-links`), and unit tests (`python -m unittest discover -s tests`):

1. **Cryptographic Repo Integrity**: Confirms Git object format is strictly `sha256`.
2. **Schema Conformance**: Validates shard envelopes (`schema_version: "1.0"`, `shard`, `records`), required fields, data types, allowed enums, and canonical ID regexes across all 8 domains.
3. **Global ID Uniqueness**: Verifies no duplicate ID exists across shards within or across domains.
4. **Spatial Bounds**: Ensures all `place` coordinates lie strictly within `[43.40, 44.75]` N and `[-80.20, -78.50]` W.
5. **Referential Integrity**: Confirms every `source_id`, `place_id`, and `entity_id` referenced in JSON resolves to a defined record, and every `[SRC-...]` citation in `docs/**/*.md` resolves to a defined record in `data/sources/*.json`.
6. **Hygiene Checks**: Flags orphan sources not cited anywhere in data or prose, and detects unescaped `$` currency tokens in Markdown prose that could trigger KaTeX math rendering errors.
