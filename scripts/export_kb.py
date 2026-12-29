#!/usr/bin/env python3
"""Generate reproducible research exports under dist/exports/ from GENGTA shards.

Produces:
  - dist/exports/places.geojson              (RFC 7946 WGS84 [lon, lat]; excludes ARC-* archaeology)
  - dist/exports/bibliography.bib            (valid BibTeX, single-pass LaTeX escaping, verbatim URL/DOI/ISBN)
  - dist/exports/csv/{timeline,places,treaties,archaeology,entities,demographics,disputes,sources}.csv
                                             (UTF-8 BOM-free RFC 4180 CSV tables)
  - dist/exports/GENGTA-Chronology-Almanac.md (era-grouped chronological almanac with citations)

Stdlib-only (Python 3.13+). Zero external dependencies.
"""

from __future__ import annotations

import argparse
import csv
import json
import re
import sys
from pathlib import Path
from typing import Any

_SCRIPTS_DIR = Path(__file__).resolve().parent
if str(_SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS_DIR))

from build_db import load_corpus  # noqa: E402

HTTP_URL_RE = re.compile(r"^https?://\S+$", re.IGNORECASE)
UNESCAPED_CURRENCY_RE = re.compile(r"(?<!\\)\$(\s?\d)")

BIB_ESC_MAP: dict[str, str] = {
    "\\": r"\textbackslash{}",
    "{": r"\{",
    "}": r"\}",
    "$": r"\$",
    "%": r"\%",
    "&": r"\&",
    "#": r"\#",
    "_": r"\_",
    "~": r"\textasciitilde{}",
    "^": r"\textasciicircum{}",
}
BIB_ESC_RE = re.compile(r"[\\{}$%&#_~^]")

BIB_TYPE_MAP: dict[str, str] = {
    "peer_reviewed": "article",
    "academic_monograph": "book",
    "archaeological_report": "techreport",
    "government_official": "techreport",
    "reference_encyclopedia": "incollection",
}

ERA_ORDER = (
    ("deep_time", "Era 1: Deep Time & Glaciation"),
    ("pre_contact", "Era 2: Pre-Contact Indigenous Era"),
    ("contact_fur_trade", "Era 3: Contact, Fur Trade & Indigenous Sovereignty"),
    ("upper_canada", "Era 4: Treaties, Upper Canada & Settlement"),
    ("industrial_rail", "Era 5: Industrialization, Railways & Radials"),
    ("modern_corridor", "Era 6: Modern Metropolitan Corridor"),
)

CSV_COLUMNS: dict[str, list[str]] = {
    "timeline": [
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
        "place_ids",
        "entity_ids",
        "confidence",
        "source_ids",
    ],
    "places": [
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
    ],
    "treaties": [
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
    ],
    "archaeology": [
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
    ],
    "entities": [
        "id",
        "name",
        "entity_type",
        "lifespan_or_active",
        "role",
        "biography_or_summary",
        "corridor_connection",
        "source_ids",
    ],
    "demographics": [
        "id",
        "jurisdiction",
        "year",
        "population",
        "boundary_note",
        "source_type",
        "source_ids",
    ],
    "disputes": [
        "id",
        "title",
        "category",
        "era",
        "claim_or_question",
        "competing_positions",
        "current_scholarly_consensus",
        "open_questions",
        "source_ids",
    ],
    "sources": [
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
    ],
}


def bib_escape(text: Any) -> str:
    """Single-pass LaTeX escaping for non-verbatim BibTeX text fields."""
    if text is None:
        return ""
    return BIB_ESC_RE.sub(lambda m: BIB_ESC_MAP[m.group(0)], str(text))


def bib_verbatim(text: Any) -> str:
    """Guard only unbalanced braces in verbatim BibTeX fields (url, doi, isbn)."""
    if text is None:
        return ""
    return str(text).replace("{", r"\{").replace("}", r"\}")


def format_bibtex_entry(src: dict[str, Any]) -> str:
    """Format one GENGTA source record as a valid BibTeX entry."""
    entry_type = BIB_TYPE_MAP.get(src.get("source_type", ""), "misc")
    key = "gengta_" + re.sub(r"[^a-z0-9]+", "_", str(src.get("id", "src")).lower()).strip("_")

    authors = " and ".join(src.get("authors") or []) or "Unknown"
    fields = [
        f"  author = {{{bib_escape(authors)}}}",
        f"  title = {{{{{bib_escape(src.get('title', ''))}}}}}",
        f"  year = {{{bib_escape(src.get('year', ''))}}}",
    ]

    publisher = (src.get("publisher") or "").strip()
    if publisher:
        pub_field = (
            "journal"
            if entry_type == "article"
            else ("institution" if entry_type == "techreport" else "publisher")
        )
        fields.append(f"  {pub_field} = {{{bib_escape(publisher)}}}")

    ident = (src.get("identifier") or "").strip()
    if ident:
        m_doi = re.match(r"^(?:doi:\s*)?(10\.\d{4,9}/\S+?)(?:[;,]\s*(.*))?$", ident, re.IGNORECASE)
        m_isbn = re.match(
            r"^isbn(?:[-:\s]*(?:10|13)(?=[-:\s]))?[-:\s]*([0-9X-]+)(.*)$",
            ident,
            re.IGNORECASE,
        )
        if m_doi:
            fields.append(f"  doi = {{{bib_verbatim(m_doi.group(1).rstrip('.;,'))}}}")
            if m_doi.group(2) and m_doi.group(2).strip():
                fields.append(f"  note = {{{bib_escape(ident)}}}")
        elif m_isbn:
            fields.append(f"  isbn = {{{bib_verbatim(m_isbn.group(1))}}}")
            if m_isbn.group(2).strip(" ;,"):
                fields.append(f"  note = {{{bib_escape(ident)}}}")
        else:
            fields.append(f"  note = {{{bib_escape(ident)}}}")

    url = (src.get("url") or "").strip()
    if url and HTTP_URL_RE.match(url):
        fields.append(f"  url = {{{bib_verbatim(url)}}}")

    return f"@{entry_type}{{{key},\n" + ",\n".join(fields) + "\n}"


def _escape_md_currency(text: str) -> str:
    return UNESCAPED_CURRENCY_RE.sub(r"\\$\1", text or "")


def _export_geojson(corpus: dict[str, Any], out_path: Path) -> int:
    """Export places ONLY as RFC 7946 GeoJSON FeatureCollection ([lon, lat] WGS84)."""
    manifest = corpus["manifest"]
    features: list[dict[str, Any]] = []
    for p in corpus["data"]["places"]:
        pid = str(p["id"])
        if pid.startswith("ARC-"):
            raise ValueError(f"Archaeological record {pid} must never appear in GeoJSON exports")
        lon = float(p["lon"])
        lat = float(p["lat"])
        props = {
            "id": pid,
            "name": p["name"],
            "alternate_names": list(p.get("alternate_names") or []),
            "place_type": p["place_type"],
            "coord_precision": p["coord_precision"],
            "watershed": p["watershed"],
            "municipality_modern": p["municipality_modern"],
            "historic_jurisdiction": p["historic_jurisdiction"],
            "era_active": p["era_active"],
            "description": p["description"],
            "source_ids": list(p.get("source_ids") or []),
            "shard": p.get("_shard", ""),
        }
        features.append(
            {
                "type": "Feature",
                "id": pid,
                "geometry": {
                    "type": "Point",
                    "coordinates": [lon, lat],
                },
                "properties": props,
            }
        )

    fc = {
        "type": "FeatureCollection",
        "name": "GENGTA Corridor Places (Lake Ontario to Lake Simcoe)",
        "metadata": {
            "schema_version": manifest["schema_version"],
            "generated_at_utc": manifest["built_at_utc"],
            "git_object_format": manifest["git_object_format"],
            "git_commit": manifest["git_commit"],
            "feature_count": len(features),
            "site_protection_notice": (
                "Protected archaeological site summaries (data/archaeology/sites.json, ARC-*) "
                "are intentionally excluded from GeoJSON coordinate exports per METHODOLOGY.md §4."
            ),
        },
        "features": features,
    }
    out_path.write_text(
        json.dumps(fc, indent=2, ensure_ascii=False, allow_nan=False) + "\n",
        encoding="utf-8",
    )
    return len(features)


def _export_bibtex(corpus: dict[str, Any], out_path: Path) -> int:
    manifest = corpus["manifest"]
    sources = corpus["data"]["sources"]
    header = [
        "% GENGTA Bibliography Export (BibTeX)",
        f"% Generated UTC: {manifest['built_at_utc']}",
        f"% Git SHA-256 Commit: {manifest['git_commit'] or 'uncommitted'}",
        f"% Total Sources: {len(sources)}",
        "",
    ]
    entries = [format_bibtex_entry(s) for s in sources]
    out_path.write_text("\n".join(header) + "\n\n".join(entries) + "\n", encoding="utf-8")
    return len(entries)


def _csv_cell(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, list):
        if all(isinstance(x, str) for x in value):
            return "; ".join(value)
        return json.dumps(value, ensure_ascii=False, allow_nan=False)
    if isinstance(value, dict):
        return json.dumps(value, ensure_ascii=False, allow_nan=False)
    return str(value)


def _export_csv_tables(corpus: dict[str, Any], csv_dir: Path) -> dict[str, int]:
    csv_dir.mkdir(parents=True, exist_ok=True)
    counts: dict[str, int] = {}
    for domain, columns in CSV_COLUMNS.items():
        records = corpus["data"][domain]
        target = csv_dir / f"{domain}.csv"
        with target.open("w", encoding="utf-8", newline="") as fh:
            writer = csv.writer(fh, dialect="excel", lineterminator="\r\n")
            writer.writerow(columns)
            for rec in records:
                writer.writerow([_csv_cell(rec.get(col)) for col in columns])
        counts[domain] = len(records)
    return counts


def _export_chronology_almanac(corpus: dict[str, Any], out_path: Path) -> int:
    manifest = corpus["manifest"]
    events = corpus["data"]["timeline"]
    places_by_id = {p["id"]: p["name"] for p in corpus["data"]["places"]}
    entities_by_id = {e["id"]: e["name"] for e in corpus["data"]["entities"]}

    lines: list[str] = [
        "# GENGTA Chronological Almanac (Deep Time to 2026)",
        "",
        "Auto-generated chronological reference almanac for the **Lake Ontario–Lake Simcoe corridor**, "
        "compiled directly from validated GENGTA timeline shards.",
        "",
        f"- **Generated (UTC):** `{manifest['built_at_utc']}`",
        f"- **Git Object Format:** `{manifest['git_object_format'] or 'sha256'}`",
        f"- **Git Commit:** `{manifest['git_commit'] or 'uncommitted'}`",
        f"- **Total Chronological Events:** {len(events)}",
        f"- **Total Verified Sources:** {manifest['counts']['sources']}",
        "",
        "## Coverage Summary by Historical Era",
        "",
        "| Era | Event Count | Earliest Date | Latest Date |",
        "| :--- | ---: | :--- | :--- |",
    ]

    events_by_era: dict[str, list[dict[str, Any]]] = {key: [] for key, _ in ERA_ORDER}
    for ev in events:
        events_by_era.setdefault(ev["era"], []).append(ev)

    for era_key, era_title in ERA_ORDER:
        evs = events_by_era.get(era_key, [])
        if evs:
            first_disp = _escape_md_currency(evs[0]["date_display"])
            last_disp = _escape_md_currency(evs[-1]["date_display"])
        else:
            first_disp = "—"
            last_disp = "—"
        lines.append(f"| {era_title} (`{era_key}`) | {len(evs)} | {first_disp} | {last_disp} |")

    for era_key, era_title in ERA_ORDER:
        evs = events_by_era.get(era_key, [])
        lines.extend(["", f"## {era_title}", ""])
        if not evs:
            lines.append("_No events recorded in this era._")
            continue
        for ev in evs:
            date_disp = _escape_md_currency(ev["date_display"])
            title = _escape_md_currency(ev["title"])
            summary = _escape_md_currency(ev["summary"])
            significance = _escape_md_currency(ev["significance"])
            cites = "[" + "; ".join(ev["source_ids"]) + "]"

            lines.append(f"### {date_disp} — {title} (`{ev['id']}`)")
            lines.append("")
            lines.append(f"{summary} {cites}")
            lines.append("")
            lines.append(f"- **Significance:** {significance}")
            lines.append(
                f"- **Confidence:** `{ev['confidence']}` | **Themes:** {', '.join(ev['themes'])}"
            )

            place_labels: list[str] = []
            seen_place_labels: set[str] = set()
            for pid in ev.get("place_ids") or []:
                label = f"{places_by_id.get(pid, pid)} (`{pid}`)"
                place_labels.append(label)
                seen_place_labels.add(places_by_id.get(pid, "").lower())
            for pname in ev.get("place_names") or []:
                if pname.lower() not in seen_place_labels:
                    place_labels.append(_escape_md_currency(pname))
            if place_labels:
                lines.append(f"- **Places:** {', '.join(place_labels)}")

            entity_labels = [
                f"{entities_by_id.get(eid, eid)} (`{eid}`)"
                for eid in (ev.get("entity_ids") or [])
            ]
            if entity_labels:
                lines.append(f"- **Entities:** {', '.join(entity_labels)}")
            lines.append("")

    out_path.write_text("\n".join(lines).rstrip() + "\n", encoding="utf-8")
    return len(events)


def export_all(root: Path, *, out_dir: Path | None = None) -> dict[str, Any]:
    """Build all reproducible research exports under dist/exports/."""
    root = root.resolve()
    out_dir = (out_dir or (root / "dist" / "exports")).resolve()
    out_dir.mkdir(parents=True, exist_ok=True)

    corpus = load_corpus(root)

    geojson_path = out_dir / "places.geojson"
    bib_path = out_dir / "bibliography.bib"
    csv_dir = out_dir / "csv"
    almanac_path = out_dir / "GENGTA-Chronology-Almanac.md"

    geojson_count = _export_geojson(corpus, geojson_path)
    bib_count = _export_bibtex(corpus, bib_path)
    csv_counts = _export_csv_tables(corpus, csv_dir)
    almanac_count = _export_chronology_almanac(corpus, almanac_path)

    return {
        "out_dir": str(out_dir),
        "geojson": {"path": str(geojson_path), "features": geojson_count},
        "bibtex": {"path": str(bib_path), "entries": bib_count},
        "csv": {"dir": str(csv_dir), "row_counts": csv_counts},
        "almanac": {"path": str(almanac_path), "events": almanac_count},
    }


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    parser = argparse.ArgumentParser(
        description="Export GENGTA to RFC 7946 GeoJSON, BibTeX, RFC 4180 CSVs, and Markdown Chronology Almanac."
    )
    parser.add_argument(
        "--root",
        type=Path,
        default=Path(__file__).resolve().parent.parent,
        help="Path to GENGTA repository root.",
    )
    parser.add_argument(
        "--out-dir",
        type=Path,
        default=None,
        help="Output directory (default: dist/exports).",
    )
    parser.add_argument("--json", action="store_true", dest="as_json", help="Print export manifest as JSON.")
    parser.add_argument("--quiet", action="store_true", help="Suppress summary output.")
    args = parser.parse_args(argv)

    result = export_all(args.root, out_dir=args.out_dir)
    if args.as_json:
        print(json.dumps(result, indent=2, ensure_ascii=False))
    elif not args.quiet:
        print(f"GENGTA Research Exports written to: {result['out_dir']}")
        print(f"  GeoJSON:  {result['geojson']['features']} place feature(s) (ARC-* excluded)")
        print(f"  BibTeX:   {result['bibtex']['entries']} bibliographic entry(ies)")
        csv_summary = ", ".join(f"{k}={v}" for k, v in result["csv"]["row_counts"].items())
        print(f"  CSVs:     {csv_summary}")
        print(f"  Almanac:  {result['almanac']['events']} chronological event(s)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
