#!/usr/bin/env python3
"""Compile GENGTA JSON shards and Markdown chapters into SQLite (with FTS5) and unified JSON.

Stdlib-only (Python 3.13+). Zero external dependencies.
"""

from __future__ import annotations

import argparse
import json
import re
import sqlite3
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

DOMAINS = (
    "sources",
    "timeline",
    "places",
    "treaties",
    "archaeology",
    "entities",
    "demographics",
    "disputes",
)

COMPILED_NAMES = {
    "sources": "sources.json",
    "timeline": "events.json",
    "places": "places.json",
    "treaties": "treaties.json",
    "archaeology": "archaeology.json",
    "entities": "entities.json",
    "demographics": "demographics.json",
    "disputes": "disputes.json",
}

HEADING_RE = re.compile(r"^(#{1,6})\s+(.*)$")
BRACKET_SRC_RE = re.compile(r"\[[^\]]*SRC-[^\]]*\]")
SRC_TOKEN_RE = re.compile(r"SRC-[A-Z]{2,4}-\d{3}")
FENCE_OPEN_RE = re.compile(r"^\s{0,3}(`{3,}|~{3,})")
INLINE_CODE_RE = re.compile(r"(`+)(?!`)(.*?)(?<!`)\1(?!`)")


def _reject_json_constant(token: str) -> Any:
    raise ValueError(f"Non-standard JSON numeric constant not allowed: {token}")


def _git_info(root: Path) -> tuple[str | None, str | None]:
    obj_fmt = None
    commit = None
    try:
        p1 = subprocess.run(
            ["git", "rev-parse", "--show-object-format"],
            cwd=str(root),
            capture_output=True,
            text=True,
            check=False,
        )
        if p1.returncode == 0:
            obj_fmt = p1.stdout.strip()
        p2 = subprocess.run(
            ["git", "rev-parse", "HEAD"],
            cwd=str(root),
            capture_output=True,
            text=True,
            check=False,
        )
        if p2.returncode == 0:
            commit = p2.stdout.strip()
    except FileNotFoundError:
        pass
    return obj_fmt, commit


def parse_markdown_doc(root: Path, md_path: Path) -> dict[str, Any]:
    """Parse a Markdown chapter under docs/ into metadata and section chunks."""
    rel_path = md_path.relative_to(root).as_posix()
    rel_under_docs = md_path.relative_to(root / "docs")
    category = rel_under_docs.parts[0] if len(rel_under_docs.parts) > 1 else "general"
    slug = rel_under_docs.with_suffix("").as_posix().replace("/", "__")

    text = md_path.read_bytes().decode("utf-8-sig")
    lines = text.splitlines()

    title = md_path.stem.replace("_", " ").replace("-", " ").title()
    sections: list[dict[str, Any]] = []
    cur_heading = title
    cur_level = 1
    cur_lines: list[str] = []
    found_first_h1 = False
    in_fence = False
    fence_char = ""
    fence_len = 0
    cited_sources: set[str] = set()

    def flush_section() -> None:
        body = "\n".join(cur_lines).strip()
        if body or sections:
            sections.append(
                {
                    "heading": cur_heading,
                    "level": cur_level,
                    "order": len(sections),
                    "content_md": body,
                }
            )

    for line in lines:
        fm = FENCE_OPEN_RE.match(line)
        if fm:
            run = fm.group(1)
            ch = run[0]
            ln = len(run)
            if not in_fence:
                in_fence = True
                fence_char = ch
                fence_len = ln
                cur_lines.append(line)
                continue
            elif ch == fence_char and ln >= fence_len and line[fm.end() :].strip() == "":
                in_fence = False
                fence_char = ""
                fence_len = 0
                cur_lines.append(line)
                continue

        if not in_fence:
            stripped_code = INLINE_CODE_RE.sub("", line)
            for bmatch in BRACKET_SRC_RE.finditer(stripped_code):
                for tok in SRC_TOKEN_RE.findall(bmatch.group(0)):
                    cited_sources.add(tok)

            hm = HEADING_RE.match(line)
            if hm:
                level = len(hm.group(1))
                heading_text = hm.group(2).strip()
                if level == 1 and not found_first_h1:
                    title = heading_text
                    found_first_h1 = True
                    if cur_lines:
                        flush_section()
                        cur_lines = []
                    cur_heading = heading_text
                    cur_level = 1
                    continue
                flush_section()
                cur_heading = heading_text
                cur_level = level
                cur_lines = []
                continue
        cur_lines.append(line)

    flush_section()
    if not sections:
        sections.append(
            {
                "heading": title,
                "level": 1,
                "order": 0,
                "content_md": text.strip(),
            }
        )

    word_count = len(re.findall(r"\b\w+\b", text))
    return {
        "slug": slug,
        "rel_path": rel_path,
        "category": category,
        "title": title,
        "word_count": word_count,
        "source_ids": sorted(cited_sources),
        "content_md": text,
        "sections": sections,
    }


def load_corpus(root: Path) -> dict[str, Any]:
    """Load and deterministically sort all shards and docs from the repository."""
    data: dict[str, list[dict[str, Any]]] = {d: [] for d in DOMAINS}
    shards_loaded: dict[str, list[str]] = {d: [] for d in DOMAINS}

    for domain in DOMAINS:
        domain_dir = root / "data" / domain
        if not domain_dir.is_dir():
            continue
        for shard_path in sorted(domain_dir.glob("*.json")):
            payload = json.loads(
                shard_path.read_bytes().decode("utf-8-sig"),
                parse_constant=_reject_json_constant,
            )
            shard_name = str(payload.get("shard", shard_path.stem))
            shards_loaded[domain].append(shard_path.relative_to(root).as_posix())
            for rec in payload.get("records", []):
                enriched = dict(rec)
                enriched["_shard"] = shard_name
                data[domain].append(enriched)

    # Deterministic sorting per domain
    data["sources"].sort(key=lambda r: r["id"])
    data["timeline"].sort(key=lambda r: (float(r["sort_year"]), r["id"]))
    data["places"].sort(key=lambda r: (r["name"].lower(), r["id"]))
    data["treaties"].sort(key=lambda r: (float(r["sort_year"]), r["id"]))
    data["archaeology"].sort(key=lambda r: (float(r["sort_year"]), r["id"]))
    data["entities"].sort(key=lambda r: (r["name"].lower(), r["id"]))
    data["demographics"].sort(key=lambda r: (r["jurisdiction"].lower(), int(r["year"]), r["id"]))
    data["disputes"].sort(key=lambda r: r["id"])

    docs: list[dict[str, Any]] = []
    docs_dir = root / "docs"
    if docs_dir.is_dir():
        for md_path in sorted(docs_dir.rglob("*.md")):
            docs.append(parse_markdown_doc(root, md_path))
    cat_rank = {"eras": 0, "gazetteer": 1, "themes": 2}
    docs.sort(key=lambda d: (cat_rank.get(d["category"], 99), d["rel_path"]))

    doc_category_counts: dict[str, int] = {}
    for d in docs:
        doc_category_counts[d["category"]] = doc_category_counts.get(d["category"], 0) + 1

    git_fmt, git_commit = _git_info(root)
    era_counts: dict[str, int] = {}
    for ev in data["timeline"]:
        era = ev.get("era", "unknown")
        era_counts[era] = era_counts.get(era, 0) + 1

    tier_counts: dict[str, int] = {}
    for src in data["sources"]:
        tier = src.get("tier", "unknown")
        tier_counts[tier] = tier_counts.get(tier, 0) + 1

    manifest = {
        "schema_version": "1.0",
        "built_at_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "git_object_format": git_fmt,
        "git_commit": git_commit,
        "counts": {
            "sources": len(data["sources"]),
            "events": len(data["timeline"]),
            "places": len(data["places"]),
            "treaties": len(data["treaties"]),
            "archaeology": len(data["archaeology"]),
            "entities": len(data["entities"]),
            "demographics": len(data["demographics"]),
            "disputes": len(data["disputes"]),
            "doc_chapters": len(docs),
            "doc_sections": sum(len(d["sections"]) for d in docs),
            "doc_words": sum(int(d["word_count"]) for d in docs),
        },
        "era_counts": era_counts,
        "source_tier_counts": tier_counts,
        "doc_category_counts": doc_category_counts,
        "shards": shards_loaded,
    }

    return {
        "manifest": manifest,
        "data": data,
        "docs": docs,
    }


def _strip_internal(records: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return [{k: v for k, v in r.items() if not k.startswith("_")} for r in records]


def _write_compiled_json(corpus: dict[str, Any], out_compiled: Path) -> None:
    out_compiled.mkdir(parents=True, exist_ok=True)
    for domain, filename in COMPILED_NAMES.items():
        target = out_compiled / filename
        target.write_text(
            json.dumps(_strip_internal(corpus["data"][domain]), indent=2, ensure_ascii=False)
            + "\n",
            encoding="utf-8",
        )
    (out_compiled / "docs.json").write_text(
        json.dumps(corpus["docs"], indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    (out_compiled / "manifest.json").write_text(
        json.dumps(corpus["manifest"], indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )


def _init_sqlite_schema(conn: sqlite3.Connection) -> None:
    conn.executescript(
        """
        PRAGMA foreign_keys = ON;

        CREATE TABLE meta (
            key TEXT PRIMARY KEY,
            value TEXT NOT NULL
        );

        CREATE TABLE sources (
            id TEXT PRIMARY KEY,
            shard TEXT NOT NULL,
            title TEXT NOT NULL,
            authors_json TEXT NOT NULL,
            authors_text TEXT NOT NULL,
            year TEXT NOT NULL,
            publisher TEXT NOT NULL,
            source_type TEXT NOT NULL,
            tier TEXT NOT NULL,
            url TEXT,
            identifier TEXT,
            notes TEXT NOT NULL
        );
        CREATE INDEX idx_sources_tier ON sources(tier);
        CREATE INDEX idx_sources_type ON sources(source_type);

        CREATE TABLE events (
            id TEXT PRIMARY KEY,
            shard TEXT NOT NULL,
            title TEXT NOT NULL,
            era TEXT NOT NULL,
            date_start TEXT NOT NULL,
            date_end TEXT,
            date_display TEXT NOT NULL,
            date_precision TEXT NOT NULL,
            sort_year REAL NOT NULL,
            summary TEXT NOT NULL,
            significance TEXT NOT NULL,
            themes_json TEXT NOT NULL,
            place_names_json TEXT NOT NULL,
            place_ids_json TEXT NOT NULL,
            entity_ids_json TEXT NOT NULL,
            confidence TEXT NOT NULL,
            source_ids_json TEXT NOT NULL
        );
        CREATE INDEX idx_events_era ON events(era);
        CREATE INDEX idx_events_sort_year ON events(sort_year);
        CREATE INDEX idx_events_confidence ON events(confidence);

        CREATE TABLE event_themes (
            event_id TEXT NOT NULL,
            theme TEXT NOT NULL,
            PRIMARY KEY (event_id, theme),
            FOREIGN KEY (event_id) REFERENCES events(id)
        );
        CREATE INDEX idx_event_themes_theme ON event_themes(theme);

        CREATE TABLE places (
            id TEXT PRIMARY KEY,
            shard TEXT NOT NULL,
            name TEXT NOT NULL,
            alternate_names_json TEXT NOT NULL,
            alternate_names_text TEXT NOT NULL,
            place_type TEXT NOT NULL,
            lat REAL NOT NULL,
            lon REAL NOT NULL,
            coord_precision TEXT NOT NULL,
            watershed TEXT NOT NULL,
            municipality_modern TEXT NOT NULL,
            historic_jurisdiction TEXT NOT NULL,
            era_active TEXT NOT NULL,
            description TEXT NOT NULL,
            source_ids_json TEXT NOT NULL
        );
        CREATE INDEX idx_places_type ON places(place_type);
        CREATE INDEX idx_places_watershed ON places(watershed);
        CREATE INDEX idx_places_name ON places(name);

        CREATE TABLE treaties (
            id TEXT PRIMARY KEY,
            shard TEXT NOT NULL,
            name TEXT NOT NULL,
            official_number TEXT,
            date_signed TEXT NOT NULL,
            sort_year REAL NOT NULL,
            parties_indigenous_json TEXT NOT NULL,
            parties_crown_json TEXT NOT NULL,
            geographic_scope TEXT NOT NULL,
            area_reported TEXT NOT NULL,
            consideration_terms TEXT NOT NULL,
            disputes_and_settlements TEXT NOT NULL,
            status TEXT NOT NULL,
            source_ids_json TEXT NOT NULL
        );
        CREATE INDEX idx_treaties_sort_year ON treaties(sort_year);
        CREATE INDEX idx_treaties_status ON treaties(status);

        CREATE TABLE archaeology (
            id TEXT PRIMARY KEY,
            shard TEXT NOT NULL,
            name TEXT NOT NULL,
            alternate_names_json TEXT NOT NULL,
            borden_number TEXT,
            period TEXT NOT NULL,
            cultural_affiliation TEXT NOT NULL,
            date_range_display TEXT NOT NULL,
            sort_year REAL NOT NULL,
            watershed TEXT NOT NULL,
            general_location TEXT NOT NULL,
            key_findings TEXT NOT NULL,
            excavation_history TEXT NOT NULL,
            chronology_notes TEXT NOT NULL,
            heritage_status TEXT NOT NULL,
            source_ids_json TEXT NOT NULL
        );
        CREATE INDEX idx_archaeology_period ON archaeology(period);
        CREATE INDEX idx_archaeology_sort_year ON archaeology(sort_year);
        CREATE INDEX idx_archaeology_watershed ON archaeology(watershed);

        CREATE TABLE entities (
            id TEXT PRIMARY KEY,
            shard TEXT NOT NULL,
            name TEXT NOT NULL,
            entity_type TEXT NOT NULL,
            lifespan_or_active TEXT NOT NULL,
            role TEXT NOT NULL,
            biography_or_summary TEXT NOT NULL,
            corridor_connection TEXT NOT NULL,
            source_ids_json TEXT NOT NULL
        );
        CREATE INDEX idx_entities_type ON entities(entity_type);
        CREATE INDEX idx_entities_name ON entities(name);

        CREATE TABLE demographics (
            id TEXT PRIMARY KEY,
            shard TEXT NOT NULL,
            jurisdiction TEXT NOT NULL,
            year INTEGER NOT NULL,
            population INTEGER NOT NULL,
            boundary_note TEXT NOT NULL,
            source_type TEXT NOT NULL,
            source_ids_json TEXT NOT NULL
        );
        CREATE INDEX idx_demographics_jurisdiction ON demographics(jurisdiction, year);

        CREATE TABLE disputes (
            id TEXT PRIMARY KEY,
            shard TEXT NOT NULL,
            title TEXT NOT NULL,
            category TEXT NOT NULL,
            era TEXT NOT NULL,
            claim_or_question TEXT NOT NULL,
            competing_positions_json TEXT NOT NULL,
            current_scholarly_consensus TEXT NOT NULL,
            open_questions TEXT NOT NULL,
            source_ids_json TEXT NOT NULL
        );
        CREATE INDEX idx_disputes_category ON disputes(category);

        CREATE TABLE record_sources (
            record_type TEXT NOT NULL,
            record_id TEXT NOT NULL,
            source_id TEXT NOT NULL,
            PRIMARY KEY (record_type, record_id, source_id)
        );
        CREATE INDEX idx_record_sources_source_id ON record_sources(source_id);

        CREATE TABLE event_places (
            event_id TEXT NOT NULL,
            place_id TEXT NOT NULL,
            PRIMARY KEY (event_id, place_id)
        );
        CREATE INDEX idx_event_places_place_id ON event_places(place_id);

        CREATE TABLE event_entities (
            event_id TEXT NOT NULL,
            entity_id TEXT NOT NULL,
            PRIMARY KEY (event_id, entity_id)
        );
        CREATE INDEX idx_event_entities_entity_id ON event_entities(entity_id);

        CREATE TABLE doc_chapters (
            slug TEXT PRIMARY KEY,
            rel_path TEXT NOT NULL,
            category TEXT NOT NULL,
            title TEXT NOT NULL,
            word_count INTEGER NOT NULL,
            source_ids_json TEXT NOT NULL,
            content_md TEXT NOT NULL
        );

        CREATE TABLE doc_sections (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            chapter_slug TEXT NOT NULL,
            heading TEXT NOT NULL,
            level INTEGER NOT NULL,
            section_order INTEGER NOT NULL,
            content_md TEXT NOT NULL,
            FOREIGN KEY (chapter_slug) REFERENCES doc_chapters(slug)
        );

        CREATE VIRTUAL TABLE fts_documents USING fts5(
            doc_type,
            doc_id,
            title,
            subtitle,
            body,
            tags,
            tokenize='unicode61 remove_diacritics 2'
        );
        """
    )


def _populate_sqlite(conn: sqlite3.Connection, corpus: dict[str, Any]) -> None:
    cur = conn.cursor()
    manifest = corpus["manifest"]
    data = corpus["data"]
    docs = corpus["docs"]

    meta_rows = [
        ("schema_version", str(manifest["schema_version"])),
        ("built_at_utc", str(manifest["built_at_utc"])),
        ("git_object_format", str(manifest["git_object_format"] or "")),
        ("git_commit", str(manifest["git_commit"] or "")),
        ("manifest_json", json.dumps(manifest, ensure_ascii=False)),
    ]
    cur.executemany("INSERT INTO meta (key, value) VALUES (?, ?)", meta_rows)

    fts_rows: list[tuple[str, str, str, str, str, str]] = []
    rec_src_rows: list[tuple[str, str, str]] = []

    for r in data["sources"]:
        authors_text = "; ".join(r["authors"])
        cur.execute(
            """
            INSERT INTO sources
            (id, shard, title, authors_json, authors_text, year, publisher,
             source_type, tier, url, identifier, notes)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                r["id"],
                r["_shard"],
                r["title"],
                json.dumps(r["authors"], ensure_ascii=False),
                authors_text,
                str(r["year"]),
                r["publisher"],
                r["source_type"],
                r["tier"],
                r.get("url"),
                r.get("identifier"),
                r["notes"],
            ),
        )
        fts_rows.append(
            (
                "source",
                r["id"],
                r["title"],
                f"{authors_text} ({r['year']}) — {r['publisher']}",
                f"{r['notes']} {r.get('identifier') or ''}",
                f"{r['tier']} {r['source_type']}",
            )
        )

    for r in data["timeline"]:
        place_ids = r.get("place_ids") or []
        entity_ids = r.get("entity_ids") or []
        cur.execute(
            """
            INSERT INTO events
            (id, shard, title, era, date_start, date_end, date_display, date_precision,
             sort_year, summary, significance, themes_json, place_names_json,
             place_ids_json, entity_ids_json, confidence, source_ids_json)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                r["id"],
                r["_shard"],
                r["title"],
                r["era"],
                r["date_start"],
                r.get("date_end"),
                r["date_display"],
                r["date_precision"],
                float(r["sort_year"]),
                r["summary"],
                r["significance"],
                json.dumps(r["themes"], ensure_ascii=False),
                json.dumps(r["place_names"], ensure_ascii=False),
                json.dumps(place_ids, ensure_ascii=False),
                json.dumps(entity_ids, ensure_ascii=False),
                r["confidence"],
                json.dumps(r["source_ids"], ensure_ascii=False),
            ),
        )
        for theme in dict.fromkeys(r["themes"]):
            cur.execute(
                "INSERT INTO event_themes (event_id, theme) VALUES (?, ?)",
                (r["id"], theme),
            )
        for pid in dict.fromkeys(place_ids):
            cur.execute(
                "INSERT INTO event_places (event_id, place_id) VALUES (?, ?)",
                (r["id"], pid),
            )
        for eid in dict.fromkeys(entity_ids):
            cur.execute(
                "INSERT INTO event_entities (event_id, entity_id) VALUES (?, ?)",
                (r["id"], eid),
            )
        for sid in dict.fromkeys(r["source_ids"]):
            rec_src_rows.append(("event", r["id"], sid))
        fts_rows.append(
            (
                "event",
                r["id"],
                r["title"],
                f"{r['date_display']} | {r['era']}",
                f"{r['summary']} {r['significance']} {' '.join(r['place_names'])}",
                f"{r['era']} {r['confidence']} {' '.join(r['themes'])}",
            )
        )

    for r in data["places"]:
        alt_text = "; ".join(r["alternate_names"])
        cur.execute(
            """
            INSERT INTO places
            (id, shard, name, alternate_names_json, alternate_names_text, place_type,
             lat, lon, coord_precision, watershed, municipality_modern,
             historic_jurisdiction, era_active, description, source_ids_json)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                r["id"],
                r["_shard"],
                r["name"],
                json.dumps(r["alternate_names"], ensure_ascii=False),
                alt_text,
                r["place_type"],
                float(r["lat"]),
                float(r["lon"]),
                r["coord_precision"],
                r["watershed"],
                r["municipality_modern"],
                r["historic_jurisdiction"],
                r["era_active"],
                r["description"],
                json.dumps(r["source_ids"], ensure_ascii=False),
            ),
        )
        for sid in dict.fromkeys(r["source_ids"]):
            rec_src_rows.append(("place", r["id"], sid))
        fts_rows.append(
            (
                "place",
                r["id"],
                r["name"],
                f"{r['place_type']} | {r['watershed']} | {r['municipality_modern']}",
                f"{alt_text} {r['historic_jurisdiction']} {r['era_active']} {r['description']}",
                f"{r['place_type']} {r['coord_precision']} {r['watershed']}",
            )
        )

    for r in data["treaties"]:
        cur.execute(
            """
            INSERT INTO treaties
            (id, shard, name, official_number, date_signed, sort_year,
             parties_indigenous_json, parties_crown_json, geographic_scope,
             area_reported, consideration_terms, disputes_and_settlements,
             status, source_ids_json)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                r["id"],
                r["_shard"],
                r["name"],
                r.get("official_number"),
                r["date_signed"],
                float(r["sort_year"]),
                json.dumps(r["parties_indigenous"], ensure_ascii=False),
                json.dumps(r["parties_crown"], ensure_ascii=False),
                r["geographic_scope"],
                r["area_reported"],
                r["consideration_terms"],
                r["disputes_and_settlements"],
                r["status"],
                json.dumps(r["source_ids"], ensure_ascii=False),
            ),
        )
        for sid in dict.fromkeys(r["source_ids"]):
            rec_src_rows.append(("treaty", r["id"], sid))
        parties_str = " ".join(r["parties_indigenous"] + r["parties_crown"])
        fts_rows.append(
            (
                "treaty",
                r["id"],
                r["name"],
                f"{r['date_signed']} | {r.get('official_number') or 'Unnumbered'} | {r['status']}",
                f"{parties_str} {r['geographic_scope']} {r['area_reported']} "
                f"{r['consideration_terms']} {r['disputes_and_settlements']}",
                f"treaty {r['status']}",
            )
        )

    for r in data["archaeology"]:
        cur.execute(
            """
            INSERT INTO archaeology
            (id, shard, name, alternate_names_json, borden_number, period,
             cultural_affiliation, date_range_display, sort_year, watershed,
             general_location, key_findings, excavation_history,
             chronology_notes, heritage_status, source_ids_json)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                r["id"],
                r["_shard"],
                r["name"],
                json.dumps(r["alternate_names"], ensure_ascii=False),
                r.get("borden_number"),
                r["period"],
                r["cultural_affiliation"],
                r["date_range_display"],
                float(r["sort_year"]),
                r["watershed"],
                r["general_location"],
                r["key_findings"],
                r["excavation_history"],
                r["chronology_notes"],
                r["heritage_status"],
                json.dumps(r["source_ids"], ensure_ascii=False),
            ),
        )
        for sid in dict.fromkeys(r["source_ids"]):
            rec_src_rows.append(("archaeology", r["id"], sid))
        fts_rows.append(
            (
                "archaeology",
                r["id"],
                r["name"],
                f"{r['period']} | {r['date_range_display']} | {r['watershed']}",
                f"{' '.join(r['alternate_names'])} {r.get('borden_number') or ''} "
                f"{r['cultural_affiliation']} {r['general_location']} {r['key_findings']} "
                f"{r['excavation_history']} {r['chronology_notes']} {r['heritage_status']}",
                f"archaeology {r['period']} {r['watershed']}",
            )
        )

    for r in data["entities"]:
        cur.execute(
            """
            INSERT INTO entities
            (id, shard, name, entity_type, lifespan_or_active, role,
             biography_or_summary, corridor_connection, source_ids_json)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                r["id"],
                r["_shard"],
                r["name"],
                r["entity_type"],
                r["lifespan_or_active"],
                r["role"],
                r["biography_or_summary"],
                r["corridor_connection"],
                json.dumps(r["source_ids"], ensure_ascii=False),
            ),
        )
        for sid in dict.fromkeys(r["source_ids"]):
            rec_src_rows.append(("entity", r["id"], sid))
        fts_rows.append(
            (
                "entity",
                r["id"],
                r["name"],
                f"{r['entity_type']} | {r['lifespan_or_active']} | {r['role']}",
                f"{r['biography_or_summary']} {r['corridor_connection']}",
                f"entity {r['entity_type']}",
            )
        )

    for r in data["demographics"]:
        cur.execute(
            """
            INSERT INTO demographics
            (id, shard, jurisdiction, year, population, boundary_note,
             source_type, source_ids_json)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                r["id"],
                r["_shard"],
                r["jurisdiction"],
                int(r["year"]),
                int(r["population"]),
                r["boundary_note"],
                r["source_type"],
                json.dumps(r["source_ids"], ensure_ascii=False),
            ),
        )
        for sid in dict.fromkeys(r["source_ids"]):
            rec_src_rows.append(("demographic", r["id"], sid))
        fts_rows.append(
            (
                "demographic",
                r["id"],
                f"{r['jurisdiction']} ({r['year']})",
                f"Population: {int(r['population']):,} | {r['source_type']}",
                r["boundary_note"],
                f"demographics {r['source_type']} {r['jurisdiction']}",
            )
        )

    for r in data["disputes"]:
        cur.execute(
            """
            INSERT INTO disputes
            (id, shard, title, category, era, claim_or_question,
             competing_positions_json, current_scholarly_consensus,
             open_questions, source_ids_json)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                r["id"],
                r["_shard"],
                r["title"],
                r["category"],
                r["era"],
                r["claim_or_question"],
                json.dumps(r["competing_positions"], ensure_ascii=False),
                r["current_scholarly_consensus"],
                r["open_questions"],
                json.dumps(r["source_ids"], ensure_ascii=False),
            ),
        )
        for sid in dict.fromkeys(r["source_ids"]):
            rec_src_rows.append(("dispute", r["id"], sid))
        pos_text = " ".join(
            f"{p.get('position', '')} {p.get('evidence', '')} {p.get('proponents', '')}"
            for p in r["competing_positions"]
        )
        fts_rows.append(
            (
                "dispute",
                r["id"],
                r["title"],
                f"{r['category']} | {r['era']}",
                f"{r['claim_or_question']} {pos_text} "
                f"{r['current_scholarly_consensus']} {r['open_questions']}",
                f"dispute {r['category']} {r['era']}",
            )
        )

    for doc in docs:
        cur.execute(
            """
            INSERT INTO doc_chapters
            (slug, rel_path, category, title, word_count, source_ids_json, content_md)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                doc["slug"],
                doc["rel_path"],
                doc["category"],
                doc["title"],
                int(doc["word_count"]),
                json.dumps(doc["source_ids"], ensure_ascii=False),
                doc["content_md"],
            ),
        )
        for sid in dict.fromkeys(doc["source_ids"]):
            rec_src_rows.append(("doc_chapter", doc["slug"], sid))
        for sec in doc["sections"]:
            cur.execute(
                """
                INSERT INTO doc_sections
                (chapter_slug, heading, level, section_order, content_md)
                VALUES (?, ?, ?, ?, ?)
                """,
                (
                    doc["slug"],
                    sec["heading"],
                    int(sec["level"]),
                    int(sec["order"]),
                    sec["content_md"],
                ),
            )
            fts_rows.append(
                (
                    "doc_section",
                    f"{doc['rel_path']}#{sec['order']}",
                    f"{doc['title']} — {sec['heading']}",
                    f"{doc['category']} | {doc['rel_path']}",
                    sec["content_md"],
                    f"doc {doc['category']}",
                )
            )

    cur.executemany(
        "INSERT OR IGNORE INTO record_sources (record_type, record_id, source_id) VALUES (?, ?, ?)",
        rec_src_rows,
    )
    cur.executemany(
        "INSERT INTO fts_documents (doc_type, doc_id, title, subtitle, body, tags) VALUES (?, ?, ?, ?, ?, ?)",
        fts_rows,
    )
    conn.commit()


def build_database(
    root: Path,
    *,
    out_db: Path | None = None,
    out_compiled: Path | None = None,
) -> dict[str, Any]:
    """Build SQLite DB + compiled unified JSON artifacts and return manifest."""
    root = root.resolve()
    out_db = (out_db or (root / "dist" / "gengta.sqlite")).resolve()
    out_compiled = (out_compiled or (root / "dist" / "compiled")).resolve()

    corpus = load_corpus(root)
    _write_compiled_json(corpus, out_compiled)

    out_db.parent.mkdir(parents=True, exist_ok=True)
    tmp_db = out_db.with_suffix(".sqlite.tmp")
    if tmp_db.exists():
        tmp_db.unlink()

    conn = sqlite3.connect(str(tmp_db))
    try:
        _init_sqlite_schema(conn)
        _populate_sqlite(conn, corpus)
    finally:
        conn.close()

    tmp_db.replace(out_db)
    return corpus["manifest"]


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    parser = argparse.ArgumentParser(
        description="Build dist/gengta.sqlite (with FTS5) and dist/compiled/ unified JSON."
    )
    parser.add_argument(
        "--root",
        type=Path,
        default=Path(__file__).resolve().parent.parent,
        help="Path to GENGTA repository root.",
    )
    parser.add_argument("--out-db", type=Path, default=None, help="Output SQLite file path.")
    parser.add_argument(
        "--out-compiled",
        type=Path,
        default=None,
        help="Output directory for unified compiled JSON files.",
    )
    parser.add_argument("--quiet", action="store_true", help="Suppress summary output.")
    args = parser.parse_args(argv)

    manifest = build_database(
        args.root,
        out_db=args.out_db,
        out_compiled=args.out_compiled,
    )
    if not args.quiet:
        counts = manifest["counts"]
        print("Built GENGTA SQLite + compiled JSON successfully.")
        print(
            "Counts: "
            + ", ".join(f"{k}={v}" for k, v in counts.items())
        )
        db_path = args.out_db or (args.root.resolve() / "dist" / "gengta.sqlite")
        print(f"SQLite: {db_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
