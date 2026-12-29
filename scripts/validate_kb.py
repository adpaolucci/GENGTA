#!/usr/bin/env python3
"""Validate GENGTA repository integrity, JSON shards, citations, and Markdown hygiene.

Stdlib-only (Python 3.13+). Zero external dependencies.
"""

from __future__ import annotations

import argparse
import json
import math
import re
import subprocess
import sys
from pathlib import Path
from typing import Any

# Domain directory -> (record_type, schema_filename, id_regex)
DOMAIN_SPECS: dict[str, tuple[str, str, re.Pattern[str]]] = {
    "sources": ("source", "source.schema.json", re.compile(r"^SRC-[A-Z]{2,4}-\d{3}$")),
    "timeline": ("event", "event.schema.json", re.compile(r"^EVT-[A-Z]{2,4}-\d{3}$")),
    "places": ("place", "place.schema.json", re.compile(r"^PLC-[A-Z]{2,4}-\d{3}$")),
    "treaties": ("treaty", "treaty.schema.json", re.compile(r"^TRT-\d{3}$")),
    "archaeology": ("archaeology", "archaeology.schema.json", re.compile(r"^ARC-\d{3}$")),
    "entities": ("entity", "entity.schema.json", re.compile(r"^ENT-[A-Z]{2,4}-\d{3}$")),
    "demographics": ("demographic", "demographic.schema.json", re.compile(r"^DEM-\d{3}$")),
    "disputes": ("dispute", "dispute.schema.json", re.compile(r"^DSP-\d{3}$")),
}

SRC_ID_RE = re.compile(r"^SRC-[A-Z]{2,4}-\d{3}$")
PLC_ID_RE = re.compile(r"^PLC-[A-Z]{2,4}-\d{3}$")
ENT_ID_RE = re.compile(r"^ENT-[A-Z]{2,4}-\d{3}$")
HTTP_URL_RE = re.compile(r"^https?://\S+$", re.IGNORECASE)

SOURCE_TYPES = {
    "primary_archive",
    "treaty_legal",
    "peer_reviewed",
    "archaeological_report",
    "government_official",
    "academic_monograph",
    "reference_encyclopedia",
    "museum_heritage",
    "news_contemporary",
}
SOURCE_TIERS = {
    "tier1_primary",
    "tier2_scholarly",
    "tier3_official",
    "tier4_reference",
}
EVENT_ERAS = {
    "deep_time",
    "pre_contact",
    "contact_fur_trade",
    "upper_canada",
    "industrial_rail",
    "modern_corridor",
}
DATE_PRECISIONS = {
    "exact_day",
    "month",
    "year",
    "decade",
    "century",
    "millennium",
    "geological",
}
EVENT_THEMES = {
    "geology",
    "glaciation",
    "ecology",
    "watersheds",
    "indigenous",
    "archaeology",
    "trade",
    "treaties",
    "war_conflict",
    "governance",
    "settlement",
    "agriculture",
    "transportation",
    "railways",
    "transit",
    "industry",
    "urbanization",
    "demographics",
    "culture",
    "environment",
    "infrastructure",
}
CONFIDENCE_LEVELS = {
    "verified",
    "scholarly_consensus",
    "contested",
    "estimated",
}
PLACE_TYPES = {
    "watershed",
    "waterbody",
    "landform",
    "wetland",
    "indigenous_settlement",
    "portage_trail",
    "fort_post",
    "historic_township",
    "hamlet_village",
    "municipality",
    "region_county",
    "infrastructure",
    "landmark",
    "reserve_first_nation",
}
COORD_PRECISIONS = {
    "exact",
    "approximate",
    "watershed_generalized",
}
TREATY_STATUSES = {
    "historical_surrender_settled",
    "disputed_active",
    "covenant_diplomatic",
    "statutory_proclamation",
    "reserve_creation",
}
ARCHAEOLOGY_PERIODS = {
    "Paleo-Indian",
    "Archaic",
    "Early Woodland",
    "Middle Woodland",
    "Late Woodland / Ancestral Wendat",
    "Contact / Haudenosaunee",
    "Historic Indigenous / Colonial",
}
ENTITY_TYPES = {
    "person",
    "indigenous_nation",
    "municipality_gov",
    "railway_transit",
    "organization",
    "military_unit",
    "religious_community",
}
DEMOGRAPHIC_SOURCE_TYPES = {
    "census_official",
    "colonial_estimate",
    "archaeological_estimate",
}
DISPUTE_CATEGORIES = {
    "myth_debunked",
    "chronology_revision",
    "etymology",
    "treaty_legal",
    "archival_gap",
    "historiographical_debate",
}

LAT_MIN, LAT_MAX = 43.40, 44.75
LON_MIN, LON_MAX = -80.20, -78.50

BRACKET_SRC_RE = re.compile(r"\[[^\]]*SRC-[^\]]*\]")
SRC_TOKEN_RE = re.compile(r"SRC-[A-Za-z0-9-]+")
UNESCAPED_CURRENCY_RE = re.compile(r"(?<!\\)\$\s?\d")
# CommonMark-style inline code spans: `...`, ``...``, ```...```
INLINE_CODE_RE = re.compile(r"(`+)(?!`)(.*?)(?<!`)\1(?!`)")
FENCE_OPEN_RE = re.compile(r"^\s{0,3}(`{3,}|~{3,})")


def _reject_json_constant(token: str) -> Any:
    raise ValueError(f"Non-standard JSON numeric constant not allowed: {token}")


def _loads_strict_json(text: str) -> Any:
    return json.loads(text, parse_constant=_reject_json_constant)


def _is_int(value: Any) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def _is_number(value: Any) -> bool:
    return (
        isinstance(value, (int, float))
        and not isinstance(value, bool)
        and math.isfinite(float(value))
    )


def _is_nonempty_str(value: Any) -> bool:
    return isinstance(value, str) and len(value.strip()) > 0


def _is_str_list(value: Any, non_empty_items: bool = False) -> bool:
    if not isinstance(value, list):
        return False
    for item in value:
        if not isinstance(item, str):
            return False
        if non_empty_items and not item.strip():
            return False
    return True


def check_git_sha256(root: Path) -> tuple[str | None, str | None]:
    """Return (object_format, error_message)."""
    try:
        proc = subprocess.run(
            ["git", "rev-parse", "--show-object-format"],
            cwd=str(root),
            capture_output=True,
            text=True,
            check=False,
        )
    except FileNotFoundError:
        return None, "git executable not found on PATH"
    if proc.returncode != 0:
        err = (proc.stderr or proc.stdout).strip() or f"exit code {proc.returncode}"
        return None, f"git rev-parse --show-object-format failed: {err}"
    fmt = proc.stdout.strip()
    if fmt != "sha256":
        return fmt, f"Git object format must be 'sha256', found '{fmt}'"
    return fmt, None


def _rel(root: Path, path: Path) -> str:
    try:
        return path.relative_to(root).as_posix()
    except ValueError:
        return path.as_posix()


def _validate_source_ids(
    rec: dict[str, Any],
    ctx: str,
    errors: list[str],
) -> list[str]:
    sids = rec.get("source_ids")
    if not isinstance(sids, list) or len(sids) == 0:
        errors.append(f"{ctx}: 'source_ids' must be a non-empty list of strings")
        return []
    valid: list[str] = []
    for idx, sid in enumerate(sids):
        if not isinstance(sid, str) or not SRC_ID_RE.match(sid):
            errors.append(
                f"{ctx}: source_ids[{idx}]={sid!r} does not match ^SRC-[A-Z]{{2,4}}-\\d{{3}}$"
            )
        else:
            valid.append(sid)
    return valid


def _check_keys(
    rec: dict[str, Any],
    required: set[str],
    optional: set[str],
    ctx: str,
    errors: list[str],
    *,
    forbid_coords: bool = False,
) -> None:
    missing = sorted(required - rec.keys())
    if missing:
        errors.append(f"{ctx}: missing required field(s): {', '.join(missing)}")
    extra = sorted(rec.keys() - (required | optional))
    if extra:
        if forbid_coords and ({"lat", "lon", "latitude", "longitude"} & set(extra)):
            errors.append(
                f"{ctx}: coordinates are strictly forbidden on archaeological records "
                f"(METHODOLOGY.md §4 site protection); found extra field(s): {', '.join(extra)}"
            )
        else:
            errors.append(
                f"{ctx}: unexpected extra field(s) forbidden by schema additionalProperties=false: "
                f"{', '.join(extra)}"
            )


def _validate_record(
    domain: str,
    rec: Any,
    ctx: str,
    errors: list[str],
) -> tuple[str | None, list[str], list[str], list[str]]:
    """Validate one record.

    Returns (record_id, referenced_source_ids, referenced_place_ids, referenced_entity_ids).
    """
    if not isinstance(rec, dict):
        errors.append(f"{ctx}: record must be a JSON object")
        return None, [], [], []

    _, _, id_re = DOMAIN_SPECS[domain]
    rec_id = rec.get("id")
    if not isinstance(rec_id, str) or not id_re.match(rec_id):
        errors.append(f"{ctx}: invalid or missing 'id' ({rec_id!r}; expected {id_re.pattern})")
        rec_id_valid: str | None = None
    else:
        rec_id_valid = rec_id
        ctx = f"{ctx} [{rec_id}]"

    ref_sources: list[str] = []
    ref_places: list[str] = []
    ref_entities: list[str] = []

    if domain == "sources":
        req = {
            "id",
            "title",
            "authors",
            "year",
            "publisher",
            "source_type",
            "tier",
            "url",
            "identifier",
            "notes",
        }
        _check_keys(rec, req, set(), ctx, errors)
        if "title" in rec and not _is_nonempty_str(rec["title"]):
            errors.append(f"{ctx}: 'title' must be a non-empty string")
        if "authors" in rec and not _is_str_list(rec["authors"], non_empty_items=True):
            errors.append(f"{ctx}: 'authors' must be a list of non-empty strings")
        if "year" in rec:
            yr = rec["year"]
            if not (_is_int(yr) or _is_nonempty_str(yr)):
                errors.append(f"{ctx}: 'year' must be an integer or non-empty string")
        if "publisher" in rec and not isinstance(rec["publisher"], str):
            errors.append(f"{ctx}: 'publisher' must be a string")
        if "source_type" in rec and rec["source_type"] not in SOURCE_TYPES:
            errors.append(f"{ctx}: invalid source_type {rec['source_type']!r}")
        if "tier" in rec and rec["tier"] not in SOURCE_TIERS:
            errors.append(f"{ctx}: invalid tier {rec['tier']!r}")
        if "url" in rec and rec["url"] is not None:
            if not isinstance(rec["url"], str) or not HTTP_URL_RE.match(rec["url"]):
                errors.append(
                    f"{ctx}: 'url' must be null or a valid http:// / https:// URL (found {rec['url']!r})"
                )
        if (
            "identifier" in rec
            and rec["identifier"] is not None
            and not isinstance(rec["identifier"], str)
        ):
            errors.append(f"{ctx}: 'identifier' must be a string or null")
        if "notes" in rec and not isinstance(rec["notes"], str):
            errors.append(f"{ctx}: 'notes' must be a string")

    elif domain == "timeline":
        req = {
            "id",
            "title",
            "era",
            "date_start",
            "date_end",
            "date_display",
            "date_precision",
            "sort_year",
            "summary",
            "significance",
            "themes",
            "place_names",
            "confidence",
            "source_ids",
        }
        opt = {"place_ids", "entity_ids"}
        _check_keys(rec, req, opt, ctx, errors)
        for field in ("title", "date_start", "date_display", "summary", "significance"):
            if field in rec and not _is_nonempty_str(rec[field]):
                errors.append(f"{ctx}: '{field}' must be a non-empty string")
        if "era" in rec and rec["era"] not in EVENT_ERAS:
            errors.append(f"{ctx}: invalid era {rec['era']!r}")
        if "date_end" in rec and rec["date_end"] is not None and not isinstance(rec["date_end"], str):
            errors.append(f"{ctx}: 'date_end' must be a string or null")
        if "date_precision" in rec and rec["date_precision"] not in DATE_PRECISIONS:
            errors.append(f"{ctx}: invalid date_precision {rec['date_precision']!r}")
        if "sort_year" in rec and not _is_number(rec["sort_year"]):
            errors.append(f"{ctx}: 'sort_year' must be a finite number")
        if "themes" in rec:
            themes = rec["themes"]
            if not isinstance(themes, list) or len(themes) == 0:
                errors.append(f"{ctx}: 'themes' must be a non-empty list")
            else:
                seen_themes: set[str] = set()
                for t in themes:
                    if not isinstance(t, str) or t not in EVENT_THEMES:
                        errors.append(f"{ctx}: invalid theme {t!r}")
                    elif t in seen_themes:
                        errors.append(f"{ctx}: duplicate theme {t!r} violates uniqueItems")
                    else:
                        seen_themes.add(t)
        if "place_names" in rec and not _is_str_list(rec["place_names"], non_empty_items=True):
            errors.append(f"{ctx}: 'place_names' must be a list of non-empty strings")
        if "place_ids" in rec:
            pids = rec["place_ids"]
            if not isinstance(pids, list):
                errors.append(f"{ctx}: 'place_ids' must be a list of strings")
            else:
                for pid in pids:
                    if not isinstance(pid, str) or not PLC_ID_RE.match(pid):
                        errors.append(f"{ctx}: invalid place_id {pid!r}")
                    else:
                        ref_places.append(pid)
        if "entity_ids" in rec:
            eids = rec["entity_ids"]
            if not isinstance(eids, list):
                errors.append(f"{ctx}: 'entity_ids' must be a list of strings")
            else:
                for eid in eids:
                    if not isinstance(eid, str) or not ENT_ID_RE.match(eid):
                        errors.append(f"{ctx}: invalid entity_id {eid!r}")
                    else:
                        ref_entities.append(eid)
        if "confidence" in rec and rec["confidence"] not in CONFIDENCE_LEVELS:
            errors.append(f"{ctx}: invalid confidence {rec['confidence']!r}")
        if "source_ids" in rec:
            ref_sources = _validate_source_ids(rec, ctx, errors)

    elif domain == "places":
        req = {
            "id",
            "name",
            "alternate_names",
            "place_type",
            "lat",
            "lon",
            "coord_precision",
            "watershed",
            "municipality_modern",
            "historic_jurisdiction",
            "era_active",
            "description",
            "source_ids",
        }
        _check_keys(rec, req, set(), ctx, errors)
        for field in ("name", "description"):
            if field in rec and not _is_nonempty_str(rec[field]):
                errors.append(f"{ctx}: '{field}' must be a non-empty string")
        if "alternate_names" in rec and not _is_str_list(
            rec["alternate_names"], non_empty_items=True
        ):
            errors.append(f"{ctx}: 'alternate_names' must be a list of non-empty strings")
        if "place_type" in rec and rec["place_type"] not in PLACE_TYPES:
            errors.append(f"{ctx}: invalid place_type {rec['place_type']!r}")
        if "lat" in rec:
            lat = rec["lat"]
            if not _is_number(lat):
                errors.append(f"{ctx}: 'lat' must be a finite number")
            elif not (LAT_MIN <= float(lat) <= LAT_MAX):
                errors.append(
                    f"{ctx}: lat {lat} out of corridor bounds [{LAT_MIN}, {LAT_MAX}]"
                )
        if "lon" in rec:
            lon = rec["lon"]
            if not _is_number(lon):
                errors.append(f"{ctx}: 'lon' must be a finite number")
            elif not (LON_MIN <= float(lon) <= LON_MAX):
                errors.append(
                    f"{ctx}: lon {lon} out of corridor bounds [{LON_MIN}, {LON_MAX}]"
                )
        if "coord_precision" in rec and rec["coord_precision"] not in COORD_PRECISIONS:
            errors.append(f"{ctx}: invalid coord_precision {rec['coord_precision']!r}")
        for field in ("watershed", "municipality_modern", "historic_jurisdiction", "era_active"):
            if field in rec and not isinstance(rec[field], str):
                errors.append(f"{ctx}: '{field}' must be a string")
        if "source_ids" in rec:
            ref_sources = _validate_source_ids(rec, ctx, errors)

    elif domain == "treaties":
        req = {
            "id",
            "name",
            "official_number",
            "date_signed",
            "sort_year",
            "parties_indigenous",
            "parties_crown",
            "geographic_scope",
            "area_reported",
            "consideration_terms",
            "disputes_and_settlements",
            "status",
            "source_ids",
        }
        _check_keys(rec, req, set(), ctx, errors)
        for field in ("name", "date_signed", "geographic_scope"):
            if field in rec and not _is_nonempty_str(rec[field]):
                errors.append(f"{ctx}: '{field}' must be a non-empty string")
        if (
            "official_number" in rec
            and rec["official_number"] is not None
            and not isinstance(rec["official_number"], str)
        ):
            errors.append(f"{ctx}: 'official_number' must be a string or null")
        if "sort_year" in rec and not _is_number(rec["sort_year"]):
            errors.append(f"{ctx}: 'sort_year' must be a finite number")
        for field in ("parties_indigenous", "parties_crown"):
            if field in rec and not _is_str_list(rec[field], non_empty_items=True):
                errors.append(f"{ctx}: '{field}' must be a list of non-empty strings")
        for field in ("area_reported", "consideration_terms", "disputes_and_settlements"):
            if field in rec and not isinstance(rec[field], str):
                errors.append(f"{ctx}: '{field}' must be a string")
        if "status" in rec and rec["status"] not in TREATY_STATUSES:
            errors.append(f"{ctx}: invalid status {rec['status']!r}")
        if "source_ids" in rec:
            ref_sources = _validate_source_ids(rec, ctx, errors)

    elif domain == "archaeology":
        req = {
            "id",
            "name",
            "alternate_names",
            "borden_number",
            "period",
            "cultural_affiliation",
            "date_range_display",
            "sort_year",
            "watershed",
            "general_location",
            "key_findings",
            "excavation_history",
            "chronology_notes",
            "heritage_status",
            "source_ids",
        }
        _check_keys(rec, req, set(), ctx, errors, forbid_coords=True)
        for field in ("name", "date_range_display", "key_findings"):
            if field in rec and not _is_nonempty_str(rec[field]):
                errors.append(f"{ctx}: '{field}' must be a non-empty string")
        if "alternate_names" in rec and not _is_str_list(
            rec["alternate_names"], non_empty_items=True
        ):
            errors.append(f"{ctx}: 'alternate_names' must be a list of non-empty strings")
        if (
            "borden_number" in rec
            and rec["borden_number"] is not None
            and not isinstance(rec["borden_number"], str)
        ):
            errors.append(f"{ctx}: 'borden_number' must be a string or null")
        if "period" in rec and rec["period"] not in ARCHAEOLOGY_PERIODS:
            errors.append(f"{ctx}: invalid period {rec['period']!r}")
        if "sort_year" in rec and not _is_number(rec["sort_year"]):
            errors.append(f"{ctx}: 'sort_year' must be a finite number")
        for field in (
            "cultural_affiliation",
            "watershed",
            "general_location",
            "excavation_history",
            "chronology_notes",
            "heritage_status",
        ):
            if field in rec and not isinstance(rec[field], str):
                errors.append(f"{ctx}: '{field}' must be a string")
        if "source_ids" in rec:
            ref_sources = _validate_source_ids(rec, ctx, errors)

    elif domain == "entities":
        req = {
            "id",
            "name",
            "entity_type",
            "lifespan_or_active",
            "role",
            "biography_or_summary",
            "corridor_connection",
            "source_ids",
        }
        _check_keys(rec, req, set(), ctx, errors)
        for field in ("name", "biography_or_summary"):
            if field in rec and not _is_nonempty_str(rec[field]):
                errors.append(f"{ctx}: '{field}' must be a non-empty string")
        if "entity_type" in rec and rec["entity_type"] not in ENTITY_TYPES:
            errors.append(f"{ctx}: invalid entity_type {rec['entity_type']!r}")
        for field in ("lifespan_or_active", "role", "corridor_connection"):
            if field in rec and not isinstance(rec[field], str):
                errors.append(f"{ctx}: '{field}' must be a string")
        if "source_ids" in rec:
            ref_sources = _validate_source_ids(rec, ctx, errors)

    elif domain == "demographics":
        req = {
            "id",
            "jurisdiction",
            "year",
            "population",
            "boundary_note",
            "source_type",
            "source_ids",
        }
        _check_keys(rec, req, set(), ctx, errors)
        if "jurisdiction" in rec and not _is_nonempty_str(rec["jurisdiction"]):
            errors.append(f"{ctx}: 'jurisdiction' must be a non-empty string")
        if "year" in rec and not _is_int(rec["year"]):
            errors.append(f"{ctx}: 'year' must be an integer")
        if "population" in rec:
            pop = rec["population"]
            if not _is_int(pop) or pop < 0:
                errors.append(f"{ctx}: 'population' must be a non-negative integer")
        if "boundary_note" in rec and not isinstance(rec["boundary_note"], str):
            errors.append(f"{ctx}: 'boundary_note' must be a string")
        if "source_type" in rec and rec["source_type"] not in DEMOGRAPHIC_SOURCE_TYPES:
            errors.append(f"{ctx}: invalid source_type {rec['source_type']!r}")
        if "source_ids" in rec:
            ref_sources = _validate_source_ids(rec, ctx, errors)

    elif domain == "disputes":
        req = {
            "id",
            "title",
            "category",
            "era",
            "claim_or_question",
            "competing_positions",
            "current_scholarly_consensus",
            "open_questions",
            "source_ids",
        }
        _check_keys(rec, req, set(), ctx, errors)
        for field in ("title", "claim_or_question", "current_scholarly_consensus"):
            if field in rec and not _is_nonempty_str(rec[field]):
                errors.append(f"{ctx}: '{field}' must be a non-empty string")
        if "category" in rec and rec["category"] not in DISPUTE_CATEGORIES:
            errors.append(f"{ctx}: invalid category {rec['category']!r}")
        for field in ("era", "open_questions"):
            if field in rec and not isinstance(rec[field], str):
                errors.append(f"{ctx}: '{field}' must be a string")
        if "competing_positions" in rec:
            cps = rec["competing_positions"]
            if not isinstance(cps, list) or len(cps) == 0:
                errors.append(f"{ctx}: 'competing_positions' must be a non-empty list")
            else:
                for cp_idx, cp in enumerate(cps):
                    if not isinstance(cp, dict):
                        errors.append(f"{ctx}: competing_positions[{cp_idx}] must be an object")
                        continue
                    _check_keys(
                        cp,
                        {"position", "evidence", "proponents"},
                        set(),
                        f"{ctx}.competing_positions[{cp_idx}]",
                        errors,
                    )
                    for sub in ("position", "evidence", "proponents"):
                        if sub in cp and not _is_nonempty_str(cp[sub]):
                            errors.append(
                                f"{ctx}.competing_positions[{cp_idx}]: '{sub}' must be a non-empty string"
                            )
        if "source_ids" in rec:
            ref_sources = _validate_source_ids(rec, ctx, errors)

    return rec_id_valid, ref_sources, ref_places, ref_entities


def _scan_markdown_file(
    md_path: Path,
    check_citations: bool,
) -> tuple[bool, list[tuple[int, str]], list[tuple[int, str]]]:
    """Scan a Markdown file outside fenced code blocks and inline code spans.

    Returns:
      has_bom: whether raw bytes start with UTF-8 BOM
      citations: list of (line_no, source_id) found inside [SRC-...] brackets
      currency_traps: list of (line_no, line_snippet) with unescaped $ + digit
    """
    raw = md_path.read_bytes()
    has_bom = raw.startswith(b"\xef\xbb\xbf")
    text = raw.decode("utf-8-sig")
    citations: list[tuple[int, str]] = []
    currency_traps: list[tuple[int, str]] = []

    in_fence = False
    fence_char = ""
    fence_len = 0
    for line_no, line in enumerate(text.splitlines(), start=1):
        fence_match = FENCE_OPEN_RE.match(line)
        if fence_match:
            run = fence_match.group(1)
            ch = run[0]
            ln = len(run)
            if not in_fence:
                in_fence = True
                fence_char = ch
                fence_len = ln
                continue
            elif ch == fence_char and ln >= fence_len and line[fence_match.end() :].strip() == "":
                in_fence = False
                fence_char = ""
                fence_len = 0
                continue
        if in_fence:
            continue

        stripped = INLINE_CODE_RE.sub("", line)

        if check_citations:
            for bracket_match in BRACKET_SRC_RE.finditer(stripped):
                for tok in SRC_TOKEN_RE.findall(bracket_match.group(0)):
                    citations.append((line_no, tok))

        if UNESCAPED_CURRENCY_RE.search(stripped):
            snippet = line.strip()
            if len(snippet) > 100:
                snippet = snippet[:97] + "..."
            currency_traps.append((line_no, snippet))

    return has_bom, citations, currency_traps


def validate_repository(
    root: Path,
    *,
    strict: bool = False,
    check_git: bool = True,
) -> dict[str, Any]:
    """Run all validation checks against a GENGTA repository root."""
    errors: list[str] = []
    warnings: list[str] = []

    git_format: str | None = None
    if check_git:
        git_format, git_err = check_git_sha256(root)
        if git_err:
            errors.append(git_err)

    # Verify JSON Schema files exist and parse cleanly
    schemas_dir = root / "data" / "schemas"
    for _, (_, schema_file, _) in DOMAIN_SPECS.items():
        sp = schemas_dir / schema_file
        if not sp.is_file():
            errors.append(f"Missing required schema file: {_rel(root, sp)}")
            continue
        try:
            _loads_strict_json(sp.read_text(encoding="utf-8"))
        except Exception as exc:
            errors.append(f"Invalid JSON in schema {_rel(root, sp)}: {exc}")

    # Load all domain shards
    counts: dict[str, int] = {d: 0 for d in DOMAIN_SPECS}
    shard_counts: dict[str, int] = {d: 0 for d in DOMAIN_SPECS}

    global_ids: dict[str, str] = {}  # id -> first seen location
    source_ids_defined: set[str] = set()
    place_ids_defined: set[str] = set()
    entity_ids_defined: set[str] = set()

    pending_source_refs: list[tuple[str, str]] = []  # (ctx, src_id)
    pending_place_refs: list[tuple[str, str]] = []  # (ctx, plc_id)
    pending_entity_refs: list[tuple[str, str]] = []  # (ctx, ent_id)

    for domain in DOMAIN_SPECS:
        domain_dir = root / "data" / domain
        if not domain_dir.is_dir():
            continue
        shard_files = sorted(domain_dir.glob("*.json"))
        shard_counts[domain] = len(shard_files)

        for shard_path in shard_files:
            rel_path = _rel(root, shard_path)
            raw_bytes = shard_path.read_bytes()
            if raw_bytes.startswith(b"\xef\xbb\xbf"):
                warnings.append(f"{rel_path}: file has UTF-8 BOM (prefer BOM-free UTF-8)")
            try:
                payload = _loads_strict_json(raw_bytes.decode("utf-8-sig"))
            except Exception as exc:
                errors.append(f"{rel_path}: JSON parse error: {exc}")
                continue

            if not isinstance(payload, dict):
                errors.append(f"{rel_path}: top-level payload must be a JSON object")
                continue

            if payload.get("schema_version") != "1.0":
                errors.append(
                    f"{rel_path}: 'schema_version' must be '1.0' (found {payload.get('schema_version')!r})"
                )
            if not _is_nonempty_str(payload.get("shard")):
                errors.append(f"{rel_path}: 'shard' must be a non-empty string")
            extra_top = sorted(set(payload.keys()) - {"schema_version", "shard", "records"})
            if extra_top:
                errors.append(
                    f"{rel_path}: unexpected top-level key(s) forbidden by schema: {', '.join(extra_top)}"
                )

            records = payload.get("records")
            if not isinstance(records, list):
                errors.append(f"{rel_path}: 'records' must be a JSON array")
                continue

            counts[domain] += len(records)
            for idx, rec in enumerate(records):
                rec_ctx = f"{rel_path}#records[{idx}]"
                rec_id, ref_srcs, ref_plcs, ref_ents = _validate_record(
                    domain, rec, rec_ctx, errors
                )
                if rec_id is not None:
                    if rec_id in global_ids:
                        errors.append(
                            f"Duplicate global ID '{rec_id}' in {rel_path} (already defined in {global_ids[rec_id]})"
                        )
                    else:
                        global_ids[rec_id] = rel_path
                    if domain == "sources":
                        source_ids_defined.add(rec_id)
                    elif domain == "places":
                        place_ids_defined.add(rec_id)
                    elif domain == "entities":
                        entity_ids_defined.add(rec_id)

                ref_label = f"{rel_path} [{rec_id or f'index {idx}'}]"
                for sid in ref_srcs:
                    pending_source_refs.append((ref_label, sid))
                for pid in ref_plcs:
                    pending_place_refs.append((ref_label, pid))
                for eid in ref_ents:
                    pending_entity_refs.append((ref_label, eid))

    # Referential integrity across JSON shards
    cited_sources: set[str] = set()
    for ctx, sid in pending_source_refs:
        if sid not in source_ids_defined:
            errors.append(f"{ctx}: unresolved source_id '{sid}'")
        else:
            cited_sources.add(sid)

    for ctx, pid in pending_place_refs:
        if pid not in place_ids_defined:
            errors.append(f"{ctx}: unresolved place_id '{pid}'")

    for ctx, eid in pending_entity_refs:
        if eid not in entity_ids_defined:
            errors.append(f"{ctx}: unresolved entity_id '{eid}'")

    # Scan docs/**/*.md (eras/, gazetteer/, themes/, etc.) for BOM, [SRC-...] citations, and unescaped $ traps
    docs_dir = root / "docs"
    doc_files_scanned = 0
    doc_citations_checked = 0
    docs_by_category: dict[str, int] = {}
    if docs_dir.is_dir():
        for md_path in sorted(docs_dir.rglob("*.md")):
            doc_files_scanned += 1
            rel_under_docs = md_path.relative_to(docs_dir)
            category = rel_under_docs.parts[0] if len(rel_under_docs.parts) > 1 else "general"
            docs_by_category[category] = docs_by_category.get(category, 0) + 1
            rel_md = _rel(root, md_path)
            has_bom, cites, traps = _scan_markdown_file(md_path, check_citations=True)
            if has_bom:
                warnings.append(f"{rel_md}: file has UTF-8 BOM (prefer BOM-free UTF-8)")
            for line_no, sid in cites:
                doc_citations_checked += 1
                if not SRC_ID_RE.match(sid) or sid not in source_ids_defined:
                    errors.append(f"{rel_md}:{line_no}: unresolved citation [{sid}]")
                else:
                    cited_sources.add(sid)
            for line_no, snippet in traps:
                warnings.append(
                    f"{rel_md}:{line_no}: unescaped '$' currency trap in Markdown -> {snippet}"
                )

    # Also check root docs for BOM and unescaped $ currency traps (not live citations)
    for root_md_name in ("README.md", "METHODOLOGY.md", "CITATIONS.md"):
        root_md = root / root_md_name
        if root_md.is_file():
            has_bom, _, traps = _scan_markdown_file(root_md, check_citations=False)
            if has_bom:
                warnings.append(f"{root_md_name}: file has UTF-8 BOM (prefer BOM-free UTF-8)")
            for line_no, snippet in traps:
                warnings.append(
                    f"{root_md_name}:{line_no}: unescaped '$' currency trap in Markdown -> {snippet}"
                )

    # Orphan source check (warning)
    orphan_sources = sorted(source_ids_defined - cited_sources)
    for sid in orphan_sources:
        warnings.append(
            f"Orphan source '{sid}' ({global_ids.get(sid, 'unknown')}): never cited in data/ or docs/"
        )

    ok = len(errors) == 0 and (not strict or len(warnings) == 0)
    return {
        "ok": ok,
        "strict": strict,
        "git_object_format": git_format,
        "counts": counts,
        "shard_counts": shard_counts,
        "docs_scanned": doc_files_scanned,
        "docs_by_category": docs_by_category,
        "doc_citations_checked": doc_citations_checked,
        "orphan_source_count": len(orphan_sources),
        "error_count": len(errors),
        "warning_count": len(warnings),
        "errors": errors,
        "warnings": warnings,
    }


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    parser = argparse.ArgumentParser(
        description="Validate GENGTA SHA-256 repository, JSON shards, citations, and Markdown hygiene."
    )
    parser.add_argument(
        "--root",
        type=Path,
        default=Path(__file__).resolve().parent.parent,
        help="Path to GENGTA repository root.",
    )
    parser.add_argument(
        "--strict",
        action="store_true",
        help="Treat warnings (e.g., orphan sources, unescaped '$' traps) as errors.",
    )
    parser.add_argument(
        "--json-report",
        action="store_true",
        help="Emit validation report as JSON to stdout.",
    )
    parser.add_argument(
        "--skip-git-check",
        action="store_true",
        help="Skip Git SHA-256 object-format verification (for non-git fixture directories).",
    )
    args = parser.parse_args(argv)

    report = validate_repository(
        args.root.resolve(),
        strict=args.strict,
        check_git=not args.skip_git_check,
    )

    if args.json_report:
        print(json.dumps(report, indent=2, ensure_ascii=False))
    else:
        status = "PASS" if report["ok"] else "FAIL"
        print(f"GENGTA Validation: {status}")
        if report["git_object_format"] is not None:
            print(f"Git object format: {report['git_object_format']}")
        counts_str = ", ".join(f"{k}={v}" for k, v in report["counts"].items())
        print(f"Records: {counts_str}")
        cat_str = ", ".join(f"{k}={v}" for k, v in sorted(report["docs_by_category"].items()))
        cat_suffix = f" [{cat_str}]" if cat_str else ""
        print(
            f"Docs scanned: {report['docs_scanned']}{cat_suffix} "
            f"(citations checked: {report['doc_citations_checked']})"
        )
        print(f"Errors: {report['error_count']} | Warnings: {report['warning_count']}")
        if report["errors"]:
            print("\nERRORS:")
            for err in report["errors"]:
                print(f"  [ERROR] {err}")
        if report["warnings"]:
            print("\nWARNINGS:")
            for warn in report["warnings"]:
                print(f"  [WARN]  {warn}")

    return 0 if report["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
