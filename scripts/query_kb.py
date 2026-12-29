#!/usr/bin/env python3
"""Command-line query interface for the compiled GENGTA SQLite knowledge base.

Stdlib-only (Python 3.13+). Zero external dependencies.
"""

from __future__ import annotations

import argparse
import json
import re
import sqlite3
import sys
import unicodedata
from pathlib import Path
from typing import Any

DEFAULT_DB = Path(__file__).resolve().parent.parent / "dist" / "gengta.sqlite"

FTS_OPERATOR_RE = re.compile(r'\b(AND|OR|NOT|NEAR)\b|["*]')


def _norm_text(value: str | None) -> str:
    if value is None:
        return ""
    decomposed = unicodedata.normalize("NFKD", str(value))
    stripped = "".join(ch for ch in decomposed if not unicodedata.combining(ch))
    return stripped.casefold()


def _fmt_coords(lat: float, lon: float) -> str:
    ns = "N" if lat >= 0 else "S"
    ew = "E" if lon >= 0 else "W"
    return f"{abs(lat):.4f}° {ns}, {abs(lon):.4f}° {ew}"


def _connect(db_path: Path) -> sqlite3.Connection:
    if not db_path.is_file():
        raise FileNotFoundError(
            f"SQLite database not found at {db_path}. Run 'python scripts/build_db.py' first."
        )
    conn = sqlite3.connect(str(db_path))
    conn.row_factory = sqlite3.Row
    conn.create_function("norm_text", 1, _norm_text)
    return conn


def _safe_fts_query(raw: str) -> str:
    tokens = [tok for tok in raw.strip().split() if tok]
    if not tokens:
        return '""'
    return " ".join('"' + tok.replace('"', '""') + '"' for tok in tokens)


def _load_json(text: str | None) -> Any:
    if not text:
        return []
    return json.loads(text)


def cmd_stats(conn: sqlite3.Connection, as_json: bool) -> int:
    meta = {r["key"]: r["value"] for r in conn.execute("SELECT key, value FROM meta")}
    tables = [
        "sources",
        "events",
        "places",
        "treaties",
        "archaeology",
        "entities",
        "demographics",
        "disputes",
        "doc_chapters",
        "doc_sections",
    ]
    counts: dict[str, int] = {}
    for tbl in tables:
        counts[tbl] = conn.execute(f"SELECT COUNT(*) FROM {tbl}").fetchone()[0]

    total_words = conn.execute(
        "SELECT COALESCE(SUM(word_count), 0) FROM doc_chapters"
    ).fetchone()[0]
    counts["doc_words"] = int(total_words)

    events_by_era = dict(
        conn.execute(
            "SELECT era, COUNT(*) FROM events GROUP BY era ORDER BY COUNT(*) DESC, era"
        ).fetchall()
    )
    sources_by_tier = dict(
        conn.execute(
            "SELECT tier, COUNT(*) FROM sources GROUP BY tier ORDER BY tier"
        ).fetchall()
    )
    places_by_type = dict(
        conn.execute(
            "SELECT place_type, COUNT(*) FROM places GROUP BY place_type ORDER BY COUNT(*) DESC, place_type"
        ).fetchall()
    )
    treaties_by_status = dict(
        conn.execute(
            "SELECT status, COUNT(*) FROM treaties GROUP BY status ORDER BY status"
        ).fetchall()
    )
    arch_by_period = dict(
        conn.execute(
            "SELECT period, COUNT(*) FROM archaeology GROUP BY period ORDER BY COUNT(*) DESC, period"
        ).fetchall()
    )
    docs_by_category = dict(
        conn.execute(
            "SELECT category, COUNT(*) FROM doc_chapters GROUP BY category ORDER BY category"
        ).fetchall()
    )

    payload = {
        "git_object_format": meta.get("git_object_format", ""),
        "git_commit": meta.get("git_commit", ""),
        "built_at_utc": meta.get("built_at_utc", ""),
        "counts": counts,
        "events_by_era": events_by_era,
        "sources_by_tier": sources_by_tier,
        "places_by_type": places_by_type,
        "treaties_by_status": treaties_by_status,
        "archaeology_by_period": arch_by_period,
        "docs_by_category": docs_by_category,
    }
    if as_json:
        print(json.dumps(payload, indent=2, ensure_ascii=False))
        return 0

    print("=== GENGTA Knowledge Base Statistics ===")
    print(f"Built UTC:         {payload['built_at_utc'] or 'unknown'}")
    print(f"Git Object Format: {payload['git_object_format'] or 'unknown'}")
    if payload["git_commit"]:
        print(f"Git Commit:        {payload['git_commit']}")
    print("\nRecord Counts:")
    for k, v in counts.items():
        print(f"  {k:<16} {v:,}")

    def _print_group(title: str, mapping: dict[str, int]) -> None:
        if not mapping:
            return
        print(f"\n{title}:")
        for k, v in mapping.items():
            print(f"  {k:<36} {v:,}")

    _print_group("Events by Era", events_by_era)
    _print_group("Sources by Tier", sources_by_tier)
    _print_group("Places by Type", places_by_type)
    _print_group("Treaties by Status", treaties_by_status)
    _print_group("Archaeology by Period", arch_by_period)
    _print_group("Chapters by Category", docs_by_category)
    return 0


def cmd_search(
    conn: sqlite3.Connection,
    query: str,
    doc_type: str | None,
    limit: int,
    as_json: bool,
) -> int:
    sql_base = """
        SELECT doc_type, doc_id, title, subtitle,
               snippet(fts_documents, 4, '[', ']', '...', 18) AS excerpt,
               bm25(fts_documents) AS rank
        FROM fts_documents
        WHERE fts_documents MATCH ?
    """
    params_suffix: list[Any] = []
    if doc_type:
        sql_base += " AND doc_type = ?"
        params_suffix.append(doc_type)
    sql_base += " ORDER BY rank LIMIT ?"
    params_suffix.append(limit)

    raw_try = query.strip()
    fts_expr = raw_try if FTS_OPERATOR_RE.search(raw_try) else _safe_fts_query(raw_try)
    try:
        rows = conn.execute(sql_base, [fts_expr, *params_suffix]).fetchall()
    except sqlite3.OperationalError:
        rows = conn.execute(sql_base, [_safe_fts_query(raw_try), *params_suffix]).fetchall()

    results = [dict(r) for r in rows]
    if as_json:
        print(json.dumps({"query": query, "count": len(results), "results": results}, indent=2, ensure_ascii=False))
        return 0

    print(f"Search results for {query!r} ({len(results)} match(es)):")
    if not results:
        print("  (no matches)")
        return 0
    for idx, r in enumerate(results, start=1):
        print(f"\n{idx}. [{r['doc_type']}] {r['doc_id']} — {r['title']}")
        if r["subtitle"]:
            print(f"   {r['subtitle']}")
        if r["excerpt"]:
            print(f"   {r['excerpt']}")
    return 0


def cmd_timeline(
    conn: sqlite3.Connection,
    era: str | None,
    year_from: float | None,
    year_to: float | None,
    theme: str | None,
    confidence: str | None,
    limit: int | None,
    as_json: bool,
) -> int:
    clauses: list[str] = []
    params: list[Any] = []
    if era:
        clauses.append("e.era = ?")
        params.append(era)
    if year_from is not None:
        clauses.append("e.sort_year >= ?")
        params.append(year_from)
    if year_to is not None:
        clauses.append("e.sort_year <= ?")
        params.append(year_to)
    if confidence:
        clauses.append("e.confidence = ?")
        params.append(confidence)
    if theme:
        clauses.append(
            "EXISTS (SELECT 1 FROM event_themes et WHERE et.event_id = e.id AND et.theme = ?)"
        )
        params.append(theme)

    sql = "SELECT e.* FROM events e"
    if clauses:
        sql += " WHERE " + " AND ".join(clauses)
    sql += " ORDER BY e.sort_year ASC, e.id ASC"
    if limit is not None:
        sql += " LIMIT ?"
        params.append(limit)

    rows = [dict(r) for r in conn.execute(sql, params).fetchall()]
    for r in rows:
        r["themes"] = _load_json(r.pop("themes_json"))
        r["place_names"] = _load_json(r.pop("place_names_json"))
        r["place_ids"] = _load_json(r.pop("place_ids_json"))
        r["entity_ids"] = _load_json(r.pop("entity_ids_json"))
        r["source_ids"] = _load_json(r.pop("source_ids_json"))

    if as_json:
        print(json.dumps({"count": len(rows), "events": rows}, indent=2, ensure_ascii=False))
        return 0

    print(f"Timeline ({len(rows)} event(s)):")
    if not rows:
        print("  (no matching events)")
        return 0
    for ev in rows:
        print(f"\n[{ev['id']}] {ev['date_display']} ({ev['era']} | {ev['confidence']})")
        print(f"  {ev['title']}")
        print(f"  Summary:      {ev['summary']}")
        print(f"  Significance: {ev['significance']}")
        print(f"  Themes:       {', '.join(ev['themes'])}")
        if ev["place_names"]:
            print(f"  Places:       {', '.join(ev['place_names'])}")
        print(f"  Sources:      {', '.join(ev['source_ids'])}")
    return 0


def cmd_place(conn: sqlite3.Connection, name: str, as_json: bool) -> int:
    norm_q = _norm_text(name.strip())
    like = f"%{norm_q}%"
    rows = conn.execute(
        """
        SELECT * FROM places
        WHERE norm_text(name) LIKE ?
           OR norm_text(alternate_names_text) LIKE ?
           OR norm_text(watershed) LIKE ?
           OR norm_text(municipality_modern) LIKE ?
           OR upper(id) = upper(?)
        ORDER BY CASE WHEN norm_text(name) = ? THEN 0 ELSE 1 END, name ASC
        """,
        (like, like, like, like, name.strip(), norm_q),
    ).fetchall()

    places: list[dict[str, Any]] = []
    for row in rows:
        p = dict(row)
        p["alternate_names"] = _load_json(p.pop("alternate_names_json"))
        p["source_ids"] = _load_json(p.pop("source_ids_json"))
        linked = conn.execute(
            """
            SELECT e.id, e.date_display, e.title
            FROM events e
            JOIN event_places ep ON ep.event_id = e.id
            WHERE ep.place_id = ?
            ORDER BY e.sort_year ASC
            """,
            (p["id"],),
        ).fetchall()
        p["linked_events"] = [dict(le) for le in linked]
        places.append(p)

    if as_json:
        print(json.dumps({"query": name, "count": len(places), "places": places}, indent=2, ensure_ascii=False))
        return 0

    print(f"Places matching {name!r} ({len(places)} match(es)):")
    if not places:
        print("  (no matching places)")
        return 0
    for p in places:
        print(f"\n[{p['id']}] {p['name']} ({p['place_type']})")
        if p["alternate_names"]:
            print(f"  Alternate names: {', '.join(p['alternate_names'])}")
        print(f"  Coordinates:     {_fmt_coords(float(p['lat']), float(p['lon']))} ({p['coord_precision']})")
        print(f"  Watershed:       {p['watershed']}")
        print(f"  Modern Muni:     {p['municipality_modern']}")
        print(f"  Historic Juris:  {p['historic_jurisdiction']}")
        print(f"  Era Active:      {p['era_active']}")
        print(f"  Description:     {p['description']}")
        if p["linked_events"]:
            ev_list = "; ".join(f"{e['id']} ({e['date_display']}): {e['title']}" for e in p["linked_events"])
            print(f"  Linked Events:   {ev_list}")
        print(f"  Sources:         {', '.join(p['source_ids'])}")
    return 0


def cmd_treaties(conn: sqlite3.Connection, status: str | None, as_json: bool) -> int:
    sql = "SELECT * FROM treaties"
    params: list[Any] = []
    if status:
        sql += " WHERE status = ?"
        params.append(status)
    sql += " ORDER BY sort_year ASC, id ASC"

    rows = []
    for row in conn.execute(sql, params).fetchall():
        t = dict(row)
        t["parties_indigenous"] = _load_json(t.pop("parties_indigenous_json"))
        t["parties_crown"] = _load_json(t.pop("parties_crown_json"))
        t["source_ids"] = _load_json(t.pop("source_ids_json"))
        rows.append(t)

    if as_json:
        print(json.dumps({"count": len(rows), "treaties": rows}, indent=2, ensure_ascii=False))
        return 0

    print(f"Treaties & Covenants ({len(rows)} record(s)):")
    if not rows:
        print("  (no records)")
        return 0
    for t in rows:
        num = f" [{t['official_number']}]" if t["official_number"] else ""
        print(f"\n[{t['id']}] {t['name']}{num} — {t['date_signed']} ({t['status']})")
        print(f"  Indigenous Parties: {', '.join(t['parties_indigenous'])}")
        print(f"  Crown Parties:      {', '.join(t['parties_crown'])}")
        print(f"  Geographic Scope:   {t['geographic_scope']}")
        print(f"  Area Reported:      {t['area_reported']}")
        print(f"  Consideration:      {t['consideration_terms']}")
        print(f"  Disputes/Settlmts:  {t['disputes_and_settlements']}")
        print(f"  Sources:            {', '.join(t['source_ids'])}")
    return 0


def cmd_archaeology(
    conn: sqlite3.Connection,
    period: str | None,
    watershed: str | None,
    as_json: bool,
) -> int:
    clauses: list[str] = []
    params: list[Any] = []
    if period:
        clauses.append("period = ?")
        params.append(period)
    if watershed:
        clauses.append("norm_text(watershed) LIKE ?")
        params.append(f"%{_norm_text(watershed)}%")

    sql = "SELECT * FROM archaeology"
    if clauses:
        sql += " WHERE " + " AND ".join(clauses)
    sql += " ORDER BY sort_year ASC, id ASC"

    rows = []
    for row in conn.execute(sql, params).fetchall():
        a = dict(row)
        a["alternate_names"] = _load_json(a.pop("alternate_names_json"))
        a["source_ids"] = _load_json(a.pop("source_ids_json"))
        rows.append(a)

    if as_json:
        print(json.dumps({"count": len(rows), "archaeology": rows}, indent=2, ensure_ascii=False))
        return 0

    print(f"Archaeological Sites ({len(rows)} record(s)) — coordinates generalized/omitted for site protection:")
    if not rows:
        print("  (no records)")
        return 0
    for a in rows:
        borden = f" | Borden: {a['borden_number']}" if a["borden_number"] else ""
        print(f"\n[{a['id']}] {a['name']} ({a['period']} | {a['date_range_display']}{borden})")
        if a["alternate_names"]:
            print(f"  Also known as:  {', '.join(a['alternate_names'])}")
        print(f"  Affiliation:    {a['cultural_affiliation']}")
        print(f"  Location:       {a['general_location']} ({a['watershed']})")
        print(f"  Key Findings:   {a['key_findings']}")
        print(f"  Excavation:     {a['excavation_history']}")
        print(f"  Chronology:     {a['chronology_notes']}")
        print(f"  Heritage:       {a['heritage_status']}")
        print(f"  Sources:        {', '.join(a['source_ids'])}")
    return 0


def cmd_disputes(conn: sqlite3.Connection, category: str | None, as_json: bool) -> int:
    sql = "SELECT * FROM disputes"
    params: list[Any] = []
    if category:
        sql += " WHERE category = ?"
        params.append(category)
    sql += " ORDER BY id ASC"

    rows = []
    for row in conn.execute(sql, params).fetchall():
        d = dict(row)
        d["competing_positions"] = _load_json(d.pop("competing_positions_json"))
        d["source_ids"] = _load_json(d.pop("source_ids_json"))
        rows.append(d)

    if as_json:
        print(json.dumps({"count": len(rows), "disputes": rows}, indent=2, ensure_ascii=False))
        return 0

    print(f"Historiographical Disputes & Debunked Myths ({len(rows)} record(s)):")
    if not rows:
        print("  (no records)")
        return 0
    for d in rows:
        print(f"\n[{d['id']}] {d['title']} ({d['category']} | {d['era']})")
        print(f"  Claim/Question: {d['claim_or_question']}")
        for idx, pos in enumerate(d["competing_positions"], start=1):
            print(f"  Position {idx}:     {pos.get('position', '')}")
            print(f"    Evidence:     {pos.get('evidence', '')}")
            print(f"    Proponents:   {pos.get('proponents', '')}")
        print(f"  Consensus:      {d['current_scholarly_consensus']}")
        print(f"  Open Questions: {d['open_questions']}")
        print(f"  Sources:        {', '.join(d['source_ids'])}")
    return 0


def cmd_demographics(
    conn: sqlite3.Connection,
    jurisdiction: str | None,
    source_type: str | None,
    as_json: bool,
) -> int:
    clauses: list[str] = []
    params: list[Any] = []
    if jurisdiction:
        clauses.append("norm_text(jurisdiction) LIKE ?")
        params.append(f"%{_norm_text(jurisdiction)}%")
    if source_type:
        clauses.append("source_type = ?")
        params.append(source_type)

    sql = "SELECT * FROM demographics"
    if clauses:
        sql += " WHERE " + " AND ".join(clauses)
    sql += " ORDER BY jurisdiction ASC, year ASC, id ASC"

    rows = []
    for row in conn.execute(sql, params).fetchall():
        d = dict(row)
        d["source_ids"] = _load_json(d.pop("source_ids_json"))
        rows.append(d)

    if as_json:
        print(json.dumps({"count": len(rows), "demographics": rows}, indent=2, ensure_ascii=False))
        return 0

    print(f"Demographics ({len(rows)} data point(s)):")
    if not rows:
        print("  (no records)")
        return 0
    print(f"{'ID':<9} {'Jurisdiction':<30} {'Year':>6} {'Population':>12}  {'Type':<22} Boundary Note")
    print("-" * 105)
    for d in rows:
        note = d["boundary_note"]
        if len(note) > 45:
            note = note[:42] + "..."
        print(
            f"{d['id']:<9} {d['jurisdiction'][:30]:<30} {d['year']:>6} "
            f"{d['population']:>12,}  {d['source_type']:<22} {note}"
        )
    return 0


def cmd_docs(conn: sqlite3.Connection, category: str | None, as_json: bool) -> int:
    sql = "SELECT slug, rel_path, category, title, word_count, source_ids_json FROM doc_chapters"
    params: list[Any] = []
    if category:
        sql += " WHERE category = ?"
        params.append(category)
    sql += " ORDER BY CASE category WHEN 'eras' THEN 0 WHEN 'gazetteer' THEN 1 WHEN 'themes' THEN 2 ELSE 9 END, rel_path ASC"

    rows = []
    for row in conn.execute(sql, params).fetchall():
        d = dict(row)
        d["source_ids"] = _load_json(d.pop("source_ids_json"))
        rows.append(d)

    if as_json:
        print(json.dumps({"count": len(rows), "docs": rows}, indent=2, ensure_ascii=False))
        return 0

    print(f"Narrative Chapters ({len(rows)} document(s)):")
    if not rows:
        print("  (no documents)")
        return 0
    for d in rows:
        print(
            f"  [{d['category']:<9}] {d['title']} ({d['word_count']:,} words, "
            f"{len(d['source_ids'])} unique sources) — {d['rel_path']}"
        )
    return 0


def cmd_source(conn: sqlite3.Connection, source_id: str, as_json: bool) -> int:
    row = conn.execute(
        "SELECT * FROM sources WHERE upper(id) = upper(?)",
        (source_id.strip(),),
    ).fetchone()
    if row is None:
        if as_json:
            print(json.dumps({"error": f"Source not found: {source_id}"}, indent=2))
        else:
            print(f"Source not found: {source_id}", file=sys.stderr)
        return 1

    src = dict(row)
    src["authors"] = _load_json(src.pop("authors_json"))
    cited_by = [
        dict(r)
        for r in conn.execute(
            """
            SELECT record_type, record_id
            FROM record_sources
            WHERE source_id = ?
            ORDER BY record_type, record_id
            """,
            (src["id"],),
        ).fetchall()
    ]
    src["cited_by"] = cited_by

    if as_json:
        print(json.dumps(src, indent=2, ensure_ascii=False))
        return 0

    print(f"[{src['id']}] {src['title']}")
    print(f"  Authors:     {', '.join(src['authors'])}")
    print(f"  Year:        {src['year']}")
    print(f"  Publisher:   {src['publisher']}")
    print(f"  Type / Tier: {src['source_type']} / {src['tier']}")
    if src["identifier"]:
        print(f"  Identifier:  {src['identifier']}")
    if src["url"]:
        print(f"  URL:         {src['url']}")
    if src["notes"]:
        print(f"  Notes:       {src['notes']}")
    print(f"  Cited by ({len(cited_by)}):")
    if not cited_by:
        print("    (not cited)")
    else:
        grouped: dict[str, list[str]] = {}
        for ref in cited_by:
            grouped.setdefault(ref["record_type"], []).append(ref["record_id"])
        for rtype, ids in grouped.items():
            print(f"    {rtype:<13}: {', '.join(ids)}")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Query the compiled GENGTA SQLite knowledge base."
    )
    parser.add_argument(
        "--db",
        type=Path,
        default=DEFAULT_DB,
        help="Path to gengta.sqlite (default: dist/gengta.sqlite).",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        dest="as_json",
        help="Output machine-readable JSON.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("stats", help="Show corpus counts and breakdown statistics.")

    p_search = sub.add_parser("search", help="Full-text FTS5 search across records and docs.")
    p_search.add_argument("query", nargs="+", help="Search query terms.")
    p_search.add_argument("--type", dest="doc_type", default=None, help="Restrict by doc_type.")
    p_search.add_argument("--limit", type=int, default=20, help="Max results (default: 20).")

    p_tl = sub.add_parser("timeline", help="Query chronological events.")
    p_tl.add_argument("--era", default=None, help="Filter by era enum.")
    p_tl.add_argument("--from", dest="year_from", type=float, default=None, help="Min sort_year.")
    p_tl.add_argument("--to", dest="year_to", type=float, default=None, help="Max sort_year.")
    p_tl.add_argument("--theme", default=None, help="Filter by theme enum.")
    p_tl.add_argument("--confidence", default=None, help="Filter by confidence enum.")
    p_tl.add_argument("--limit", type=int, default=None, help="Max events.")

    p_pl = sub.add_parser("place", help="Look up a place by name, alternate name, or watershed.")
    p_pl.add_argument("name", nargs="+", help="Place name or substring.")

    p_tr = sub.add_parser("treaties", help="List treaties, covenants, and land claims.")
    p_tr.add_argument("--status", default=None, help="Filter by treaty status enum.")

    p_arc = sub.add_parser("archaeology", help="List protected archaeological sites.")
    p_arc.add_argument("--period", default=None, help="Filter by archaeological period.")
    p_arc.add_argument("--watershed", default=None, help="Filter by watershed substring.")

    p_dsp = sub.add_parser("disputes", help="List historiographical disputes and debunked myths.")
    p_dsp.add_argument("--category", default=None, help="Filter by dispute category.")

    p_dem = sub.add_parser("demographics", help="List historical population and census series.")
    p_dem.add_argument("--jurisdiction", default=None, help="Filter by jurisdiction substring.")
    p_dem.add_argument("--source-type", dest="source_type", default=None, help="Filter by source_type.")

    p_src = sub.add_parser("source", help="Inspect a bibliographic source and its reverse citations.")
    p_src.add_argument("id", help="Canonical source ID (e.g., SRC-GEO-001).")

    p_docs = sub.add_parser("docs", help="List narrative chapters across eras, gazetteer, and themes.")
    p_docs.add_argument("--category", default=None, help="Filter by category (eras, gazetteer, themes).")

    return parser


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    parser = build_parser()
    args = parser.parse_args(argv)

    try:
        conn = _connect(args.db.resolve())
    except FileNotFoundError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1

    try:
        if args.command == "stats":
            return cmd_stats(conn, args.as_json)
        if args.command == "search":
            return cmd_search(conn, " ".join(args.query), args.doc_type, args.limit, args.as_json)
        if args.command == "timeline":
            return cmd_timeline(
                conn,
                args.era,
                args.year_from,
                args.year_to,
                args.theme,
                args.confidence,
                args.limit,
                args.as_json,
            )
        if args.command == "place":
            return cmd_place(conn, " ".join(args.name), args.as_json)
        if args.command == "treaties":
            return cmd_treaties(conn, args.status, args.as_json)
        if args.command == "archaeology":
            return cmd_archaeology(conn, args.period, args.watershed, args.as_json)
        if args.command == "disputes":
            return cmd_disputes(conn, args.category, args.as_json)
        if args.command == "demographics":
            return cmd_demographics(conn, args.jurisdiction, args.source_type, args.as_json)
        if args.command == "source":
            return cmd_source(conn, args.id, args.as_json)
        if args.command == "docs":
            return cmd_docs(conn, args.category, args.as_json)
        return 1
    finally:
        conn.close()


if __name__ == "__main__":
    raise SystemExit(main())
