#!/usr/bin/env python3
"""Read-only diagnostics and cross-shard link-suggestion auditor for GENGTA.

Reports:
  1. Source-tier distribution per shard and per historical era.
  2. Chapter word counts, citation counts, and citation density (citations / 1,000 words).
  3. Timeline temporal coverage, multi-decade gaps after 1790, and underrepresented themes/watersheds.
  4. Cross-shard place, entity, and source overlap detection.
  5. Optional (--suggest-links) cross-shard place_ids & entity_ids enrichment suggestions for timeline/*.json.
  6. Extended Markdown hygiene checks (including backtick-wrapped `\\$...` literal backslash traps).

Stdlib-only (Python 3.13+). Zero external dependencies. Read-only.
"""

from __future__ import annotations

import argparse
import json
import math
import re
import sys
import unicodedata
from pathlib import Path
from typing import Any

_SCRIPTS_DIR = Path(__file__).resolve().parent
if str(_SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS_DIR))

from build_db import load_corpus  # noqa: E402
from validate_kb import EVENT_ERAS, EVENT_THEMES, SOURCE_TIERS  # noqa: E402

FENCE_OPEN_RE = re.compile(r"^\s{0,3}(`{3,}|~{3,})")
INLINE_CODE_RE = re.compile(r"(`+)(?!`)(.*?)(?<!`)\1(?!`)")
BRACKET_SRC_RE = re.compile(r"\[[^\]]*SRC-[^\]]*\]")
SRC_TOKEN_RE = re.compile(r"SRC-[A-Z]{2,4}-\d{3}")
UNESCAPED_CURRENCY_RE = re.compile(r"(?<!\\)\$\s?\d")
EMPTY_MD_LINK_RE = re.compile(r"\[[^\]]*\]\(\s*\)")
HEADING_RE = re.compile(r"^(#{1,6})\s+(.*)$")

ERA_ORDER = (
    "deep_time",
    "pre_contact",
    "contact_fur_trade",
    "upper_canada",
    "industrial_rail",
    "modern_corridor",
)

# Ambiguous short names that should only match exact place_names, not loose prose substrings
PROSE_MATCH_STOPNAMES = {
    "york",
    "peel",
    "king",
    "credit",
    "don",
    "rouge",
    "simcoe",
    "ontario",
    "canada",
    "toronto",
    "ajax",
    "aurora",
    "barrie",
    "markham",
    "vaughan",
    "pickering",
    "whitby",
    "oshawa",
    "brampton",
    "caledon",
    "milton",
    "innisfil",
    "bradford",
    "newmarket",
    "georgina",
    "uxbridge",
    "scugog",
    "brock",
    "ora",
    "oro",
}


def _norm(text: str) -> str:
    decomposed = unicodedata.normalize("NFKD", text or "")
    stripped = "".join(ch for ch in decomposed if not unicodedata.combining(ch))
    return re.sub(r"\s+", " ", stripped.casefold()).strip()


def _haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    r = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(min(1.0, math.sqrt(a)))


def _audit_markdown_file(root: Path, md_path: Path, is_corpus_doc: bool) -> dict[str, Any]:
    rel = md_path.relative_to(root).as_posix()
    raw = md_path.read_bytes()
    has_bom = raw.startswith(b"\xef\xbb\xbf")
    text = raw.decode("utf-8-sig")
    lines = text.splitlines()

    hygiene_issues: list[dict[str, Any]] = []
    if has_bom:
        hygiene_issues.append({"file": rel, "line": 1, "kind": "utf8_bom", "detail": "File has UTF-8 BOM"})

    in_fence = False
    fence_char = ""
    fence_len = 0
    fence_open_line = 0
    prev_heading_level = 0

    total_citations = 0
    unique_citations: set[str] = set()
    prose_words = 0

    for line_no, line in enumerate(lines, start=1):
        fm = FENCE_OPEN_RE.match(line)
        if fm:
            run = fm.group(1)
            ch, ln = run[0], len(run)
            if not in_fence:
                in_fence = True
                fence_char = ch
                fence_len = ln
                fence_open_line = line_no
                continue
            elif ch == fence_char and ln >= fence_len and line[fm.end() :].strip() == "":
                in_fence = False
                fence_char = ""
                fence_len = 0
                continue
        if in_fence:
            continue

        # Check backtick-wrapped `\$...` literal backslash traps inside inline code spans
        for cm in INLINE_CODE_RE.finditer(line):
            code_body = cm.group(2)
            if r"\$" in code_body:
                # Ignore documentation explicitly explaining the escape sequence itself
                if is_corpus_doc:
                    hygiene_issues.append(
                        {
                            "file": rel,
                            "line": line_no,
                            "kind": "backtick_escaped_dollar",
                            "detail": f"Literal backslash-dollar inside backticks: {cm.group(0)}",
                        }
                    )

        stripped_code = INLINE_CODE_RE.sub("", line)

        # Unescaped $ currency trap outside code
        if UNESCAPED_CURRENCY_RE.search(stripped_code):
            hygiene_issues.append(
                {
                    "file": rel,
                    "line": line_no,
                    "kind": "unescaped_currency_dollar",
                    "detail": line.strip()[:100],
                }
            )

        # Empty Markdown links []()
        if EMPTY_MD_LINK_RE.search(stripped_code):
            hygiene_issues.append(
                {
                    "file": rel,
                    "line": line_no,
                    "kind": "empty_markdown_link",
                    "detail": line.strip()[:100],
                }
            )

        # Heading jump check (e.g., H1 -> H4)
        hm = HEADING_RE.match(line)
        if hm:
            lvl = len(hm.group(1))
            if prev_heading_level > 0 and lvl > prev_heading_level + 1:
                hygiene_issues.append(
                    {
                        "file": rel,
                        "line": line_no,
                        "kind": "heading_level_jump",
                        "detail": f"H{prev_heading_level} -> H{lvl}: {hm.group(2).strip()[:60]}",
                    }
                )
            prev_heading_level = lvl

        # Citations & prose words
        if is_corpus_doc:
            for bm in BRACKET_SRC_RE.finditer(stripped_code):
                toks = SRC_TOKEN_RE.findall(bm.group(0))
                total_citations += len(toks)
                unique_citations.update(toks)
            prose_words += len(re.findall(r"\b\w+\b", stripped_code))

    if in_fence:
        hygiene_issues.append(
            {
                "file": rel,
                "line": fence_open_line,
                "kind": "unclosed_code_fence",
                "detail": f"Code fence opened at line {fence_open_line} was never closed",
            }
        )

    density = round((total_citations / prose_words) * 1000.0, 2) if prose_words > 0 else 0.0
    return {
        "rel_path": rel,
        "prose_words": prose_words,
        "total_citations": total_citations,
        "unique_citations": len(unique_citations),
        "citations_per_1000_words": density,
        "hygiene_issues": hygiene_issues,
    }


def _detect_overlaps(corpus: dict[str, Any]) -> dict[str, Any]:
    places = corpus["data"]["places"]
    entities = corpus["data"]["entities"]
    sources = corpus["data"]["sources"]

    # Place name / alternate-name overlaps across shards
    place_name_index: dict[str, list[dict[str, Any]]] = {}
    for p in places:
        names = [p["name"], *(p.get("alternate_names") or [])]
        seen_for_place: set[str] = set()
        for nm in names:
            k = _norm(nm)
            if len(k) < 3 or k in seen_for_place:
                continue
            seen_for_place.add(k)
            place_name_index.setdefault(k, []).append(
                {"id": p["id"], "name": p["name"], "shard": p["_shard"], "place_type": p["place_type"]}
            )

    place_name_overlaps = []
    for k, items in sorted(place_name_index.items()):
        shards = {it["shard"] for it in items}
        if len(items) > 1 and len(shards) > 1:
            place_name_overlaps.append({"normalized_name": k, "matches": items})

    # Place coordinate proximity (< 0.4 km across different shards)
    place_coord_overlaps = []
    for i in range(len(places)):
        p1 = places[i]
        for j in range(i + 1, len(places)):
            p2 = places[j]
            if p1["_shard"] == p2["_shard"]:
                continue
            dist_km = _haversine_km(float(p1["lat"]), float(p1["lon"]), float(p2["lat"]), float(p2["lon"]))
            if dist_km <= 0.4:
                place_coord_overlaps.append(
                    {
                        "distance_km": round(dist_km, 3),
                        "a": {"id": p1["id"], "name": p1["name"], "shard": p1["_shard"], "type": p1["place_type"]},
                        "b": {"id": p2["id"], "name": p2["name"], "shard": p2["_shard"], "type": p2["place_type"]},
                    }
                )
    place_coord_overlaps.sort(key=lambda x: x["distance_km"])

    # Entity name overlaps across shards
    entity_name_index: dict[str, list[dict[str, Any]]] = {}
    for e in entities:
        k = _norm(e["name"])
        entity_name_index.setdefault(k, []).append(
            {"id": e["id"], "name": e["name"], "shard": e["_shard"], "entity_type": e["entity_type"]}
        )
    entity_overlaps = [
        {"normalized_name": k, "matches": items}
        for k, items in sorted(entity_name_index.items())
        if len(items) > 1 and len({it["shard"] for it in items}) > 1
    ]

    # Source overlaps (same normalized title + year, or same non-null identifier across shards)
    src_key_index: dict[str, list[dict[str, Any]]] = {}
    for s in sources:
        tk = f"title:{_norm(s['title'])}|{str(s['year']).strip()}"
        src_key_index.setdefault(tk, []).append({"id": s["id"], "title": s["title"], "shard": s["_shard"]})
        ident = (s.get("identifier") or "").strip()
        if len(ident) >= 8:
            ik = f"id:{_norm(ident)}"
            src_key_index.setdefault(ik, []).append({"id": s["id"], "title": s["title"], "shard": s["_shard"]})
    source_overlaps = [
        {"key": k, "matches": items}
        for k, items in sorted(src_key_index.items())
        if len(items) > 1 and len({it["shard"] for it in items}) > 1
    ]

    return {
        "place_name_overlaps": place_name_overlaps,
        "place_coordinate_proximity_overlaps": place_coord_overlaps,
        "entity_name_overlaps": entity_overlaps,
        "source_overlaps": source_overlaps,
    }


def _suggest_cross_shard_links(corpus: dict[str, Any]) -> dict[str, Any]:
    """Match timeline place_names & prose against canonical PLC-* and ENT-* IDs across all shards."""
    places = corpus["data"]["places"]
    entities = corpus["data"]["entities"]
    events = corpus["data"]["timeline"]

    # Build normalized place lookup (exact name/alt -> list of place records)
    exact_place_map: dict[str, list[dict[str, Any]]] = {}
    prose_place_patterns: list[tuple[re.Pattern[str], dict[str, Any]]] = []
    for p in places:
        names = [p["name"], *(p.get("alternate_names") or [])]
        for nm in names:
            k = _norm(nm)
            if len(k) >= 3:
                exact_place_map.setdefault(k, []).append(p)
        canon_norm = _norm(p["name"])
        if len(canon_norm) >= 5 and canon_norm not in PROSE_MATCH_STOPNAMES:
            pat = re.compile(r"(?<![a-z0-9])" + re.escape(canon_norm) + r"(?![a-z0-9])")
            prose_place_patterns.append((pat, p))

    # Build entity patterns
    prose_entity_patterns: list[tuple[re.Pattern[str], dict[str, Any]]] = []
    for e in entities:
        # Strip parenthetical glosses for matching core name, e.g. "John Graves Simcoe"
        base = re.sub(r"\s*\([^)]*\)\s*", " ", e["name"]).strip()
        for cand in dict.fromkeys([_norm(e["name"]), _norm(base)]):
            if len(cand) >= 5 and cand not in PROSE_MATCH_STOPNAMES:
                pat = re.compile(r"(?<![a-z0-9])" + re.escape(cand) + r"(?![a-z0-9])")
                prose_entity_patterns.append((pat, e))

    suggestions: list[dict[str, Any]] = []
    total_place_suggestions = 0
    total_entity_suggestions = 0

    for ev in events:
        existing_pids = set(ev.get("place_ids") or [])
        existing_eids = set(ev.get("entity_ids") or [])
        prose_norm = _norm(f"{ev['title']} {ev['summary']} {ev['significance']}")

        suggested_places: dict[str, dict[str, Any]] = {}
        # 1. Exact place_names matches (high confidence)
        for pn in ev.get("place_names") or []:
            k = _norm(pn)
            for p in exact_place_map.get(k, []):
                if p["id"] not in existing_pids and p["id"] not in suggested_places:
                    suggested_places[p["id"]] = {
                        "id": p["id"],
                        "name": p["name"],
                        "shard": p["_shard"],
                        "match_basis": f"place_names_exact:{pn}",
                    }
        # 2. Whole-word canonical place name mentions in event prose
        for pat, p in prose_place_patterns:
            if p["id"] in existing_pids or p["id"] in suggested_places:
                continue
            if pat.search(prose_norm):
                suggested_places[p["id"]] = {
                    "id": p["id"],
                    "name": p["name"],
                    "shard": p["_shard"],
                    "match_basis": "prose_mention",
                }

        # 3. Whole-word entity mentions in event prose
        suggested_entities: dict[str, dict[str, Any]] = {}
        for pat, e in prose_entity_patterns:
            if e["id"] in existing_eids or e["id"] in suggested_entities:
                continue
            if pat.search(prose_norm):
                suggested_entities[e["id"]] = {
                    "id": e["id"],
                    "name": e["name"],
                    "shard": e["_shard"],
                    "entity_type": e["entity_type"],
                    "match_basis": "prose_mention",
                }

        if suggested_places or suggested_entities:
            # Put exact place_names matches before prose mentions
            sp_list = sorted(
                suggested_places.values(),
                key=lambda x: (0 if x["match_basis"].startswith("place_names_exact") else 1, x["id"]),
            )
            se_list = sorted(suggested_entities.values(), key=lambda x: x["id"])
            total_place_suggestions += len(sp_list)
            total_entity_suggestions += len(se_list)
            suggestions.append(
                {
                    "event_id": ev["id"],
                    "event_shard": ev["_shard"],
                    "era": ev["era"],
                    "title": ev["title"],
                    "suggested_place_ids": sp_list,
                    "suggested_entity_ids": se_list,
                }
            )

    return {
        "events_with_suggestions": len(suggestions),
        "total_place_id_suggestions": total_place_suggestions,
        "total_entity_id_suggestions": total_entity_suggestions,
        "suggestions": suggestions,
    }


def run_corpus_audit(
    root: Path,
    *,
    suggest_links: bool = False,
    gap_years: int = 20,
) -> dict[str, Any]:
    """Run all read-only corpus diagnostics and return a structured report."""
    root = root.resolve()
    corpus = load_corpus(root)
    data = corpus["data"]
    sources_by_id = {s["id"]: s for s in data["sources"]}

    # 1. Source-tier distribution per shard
    source_tiers_by_shard: dict[str, dict[str, Any]] = {}
    for s in data["sources"]:
        shard = s["_shard"]
        bucket = source_tiers_by_shard.setdefault(
            shard,
            {"total": 0, **{t: 0 for t in sorted(SOURCE_TIERS)}},
        )
        bucket["total"] += 1
        tier = s["tier"]
        bucket[tier] = bucket.get(tier, 0) + 1
    for bucket in source_tiers_by_shard.values():
        t12 = bucket.get("tier1_primary", 0) + bucket.get("tier2_scholarly", 0)
        bucket["tier1_tier2_pct"] = round((t12 / bucket["total"]) * 100.0, 1) if bucket["total"] else 0.0

    # Source-tier distribution per era (unique sources cited by events in each era)
    era_source_sets: dict[str, set[str]] = {e: set() for e in ERA_ORDER}
    for ev in data["timeline"]:
        era_source_sets.setdefault(ev["era"], set()).update(ev.get("source_ids") or [])
    source_tiers_by_era: dict[str, dict[str, Any]] = {}
    for era in ERA_ORDER:
        sids = era_source_sets.get(era, set())
        bucket: dict[str, Any] = {"unique_sources": len(sids), **{t: 0 for t in sorted(SOURCE_TIERS)}}
        for sid in sids:
            src = sources_by_id.get(sid)
            if src:
                bucket[src["tier"]] = bucket.get(src["tier"], 0) + 1
        t12 = bucket["tier1_primary"] + bucket["tier2_scholarly"]
        bucket["tier1_tier2_pct"] = round((t12 / len(sids)) * 100.0, 1) if sids else 0.0
        source_tiers_by_era[era] = bucket

    # 2. Chapters word count, citation density & extended Markdown hygiene
    chapter_metrics: list[dict[str, Any]] = []
    hygiene_issues: list[dict[str, Any]] = []
    docs_dir = root / "docs"
    if docs_dir.is_dir():
        for md_path in sorted(docs_dir.rglob("*.md")):
            rel_under_docs = md_path.relative_to(docs_dir)
            category = rel_under_docs.parts[0] if len(rel_under_docs.parts) > 1 else "general"
            m = _audit_markdown_file(root, md_path, is_corpus_doc=True)
            hygiene_issues.extend(m.pop("hygiene_issues"))
            m["category"] = category
            chapter_metrics.append(m)

    for root_md_name in ("README.md", "METHODOLOGY.md", "CITATIONS.md"):
        rp = root / root_md_name
        if rp.is_file():
            m = _audit_markdown_file(root, rp, is_corpus_doc=False)
            hygiene_issues.extend(m["hygiene_issues"])

    total_chapter_words = sum(c["prose_words"] for c in chapter_metrics)
    total_chapter_cites = sum(c["total_citations"] for c in chapter_metrics)
    overall_density = round((total_chapter_cites / total_chapter_words) * 1000.0, 2) if total_chapter_words else 0.0

    # 3. Timeline coverage, post-1790 gaps, themes & watersheds
    events = data["timeline"]
    era_coverage: dict[str, dict[str, Any]] = {}
    for era in ERA_ORDER:
        evs = [e for e in events if e["era"] == era]
        with_pids = sum(1 for e in evs if e.get("place_ids"))
        with_eids = sum(1 for e in evs if e.get("entity_ids"))
        era_coverage[era] = {
            "event_count": len(evs),
            "min_sort_year": min((e["sort_year"] for e in evs), default=None),
            "max_sort_year": max((e["sort_year"] for e in evs), default=None),
            "events_with_place_ids": with_pids,
            "events_with_entity_ids": with_eids,
        }

    post_1790 = sorted((e for e in events if float(e["sort_year"]) >= 1790.0), key=lambda e: (float(e["sort_year"]), e["id"]))
    all_gaps: list[dict[str, Any]] = []
    for i in range(1, len(post_1790)):
        prev_ev = post_1790[i - 1]
        cur_ev = post_1790[i]
        delta = round(float(cur_ev["sort_year"]) - float(prev_ev["sort_year"]), 2)
        if delta > 0:
            all_gaps.append(
                {
                    "gap_years": delta,
                    "from_year": prev_ev["sort_year"],
                    "from_event": f"{prev_ev['id']} ({prev_ev['title']})",
                    "to_year": cur_ev["sort_year"],
                    "to_event": f"{cur_ev['id']} ({cur_ev['title']})",
                }
            )
    all_gaps.sort(key=lambda g: -g["gap_years"])
    multi_decade_gaps = [g for g in all_gaps if g["gap_years"] >= gap_years]

    theme_counts: dict[str, int] = {t: 0 for t in sorted(EVENT_THEMES)}
    for ev in events:
        for t in ev.get("themes") or []:
            theme_counts[t] = theme_counts.get(t, 0) + 1
    underrepresented_themes = [t for t, c in sorted(theme_counts.items()) if c < 5]

    watershed_place_counts: dict[str, int] = {}
    for p in data["places"]:
        ws = (p.get("watershed") or "Unspecified").strip()
        watershed_place_counts[ws] = watershed_place_counts.get(ws, 0) + 1
    watershed_arch_counts: dict[str, int] = {}
    for a in data["archaeology"]:
        ws = (a.get("watershed") or "Unspecified").strip()
        watershed_arch_counts[ws] = watershed_arch_counts.get(ws, 0) + 1

    # 4. Overlaps
    overlaps = _detect_overlaps(corpus)

    report: dict[str, Any] = {
        "counts": corpus["manifest"]["counts"],
        "doc_categories": {
            cat: sum(1 for c in chapter_metrics if c["category"] == cat)
            for cat in sorted({c["category"] for c in chapter_metrics})
        },
        "source_tiers_by_shard": source_tiers_by_shard,
        "source_tiers_by_era": source_tiers_by_era,
        "chapters": {
            "total_chapters": len(chapter_metrics),
            "total_prose_words": total_chapter_words,
            "total_citations": total_chapter_cites,
            "overall_citations_per_1000_words": overall_density,
            "items": chapter_metrics,
        },
        "timeline_coverage": {
            "by_era": era_coverage,
            "gap_threshold_years": gap_years,
            "multi_decade_gaps_post_1790": multi_decade_gaps,
            "largest_gaps_post_1790": all_gaps[:5],
            "theme_counts": theme_counts,
            "underrepresented_themes": underrepresented_themes,
        },
        "watershed_coverage": {
            "unique_place_watersheds": len(watershed_place_counts),
            "unique_archaeology_watersheds": len(watershed_arch_counts),
            "places_by_watershed": dict(sorted(watershed_place_counts.items(), key=lambda kv: (-kv[1], kv[0]))),
            "archaeology_by_watershed": dict(sorted(watershed_arch_counts.items(), key=lambda kv: (-kv[1], kv[0]))),
        },
        "overlaps": overlaps,
        "markdown_hygiene": {
            "issue_count": len(hygiene_issues),
            "issues": hygiene_issues,
        },
    }

    if suggest_links:
        report["link_suggestions"] = _suggest_cross_shard_links(corpus)

    return report


def _print_human_report(report: dict[str, Any], show_suggestions: bool) -> None:
    print("=== GENGTA Corpus Diagnostics Audit ===")
    c = report["counts"]
    print(
        f"Corpus: sources={c['sources']}, events={c['events']}, places={c['places']}, "
        f"treaties={c['treaties']}, archaeology={c['archaeology']}, entities={c['entities']}, "
        f"demographics={c['demographics']}, disputes={c['disputes']}, "
        f"chapters={c['doc_chapters']} ({report['chapters']['total_prose_words']:,} prose words)"
    )

    print("\n1. Source-Tier Distribution by Shard:")
    print(f"  {'Shard':<24} {'Total':>5} {'T1':>4} {'T2':>4} {'T3':>4} {'T4':>4} {'T1+T2%':>7}")
    for shard, b in sorted(report["source_tiers_by_shard"].items()):
        print(
            f"  {shard:<24} {b['total']:>5} {b['tier1_primary']:>4} {b['tier2_scholarly']:>4} "
            f"{b['tier3_official']:>4} {b['tier4_reference']:>4} {b['tier1_tier2_pct']:>6.1f}%"
        )

    print("\n1b. Source-Tier Distribution by Historical Era (Unique Cited Sources):")
    print(f"  {'Era':<24} {'Uniq':>5} {'T1':>4} {'T2':>4} {'T3':>4} {'T4':>4} {'T1+T2%':>7}")
    for era, b in report["source_tiers_by_era"].items():
        print(
            f"  {era:<24} {b['unique_sources']:>5} {b['tier1_primary']:>4} {b['tier2_scholarly']:>4} "
            f"{b['tier3_official']:>4} {b['tier4_reference']:>4} {b['tier1_tier2_pct']:>6.1f}%"
        )

    print("\n2. Chapter Word Counts & Citation Density:")
    print(f"  {'Chapter':<56} {'Cat':<10} {'Words':>7} {'Cites':>6} {'Uniq':>5} {'/1kW':>6}")
    for ch in report["chapters"]["items"]:
        print(
            f"  {ch['rel_path'][:56]:<56} {ch['category']:<10} {ch['prose_words']:>7,} "
            f"{ch['total_citations']:>6} {ch['unique_citations']:>5} {ch['citations_per_1000_words']:>6.1f}"
        )
    print(
        f"  TOTAL: {report['chapters']['total_prose_words']:,} words, "
        f"{report['chapters']['total_citations']:,} citations "
        f"({report['chapters']['overall_citations_per_1000_words']:.1f} / 1,000 words)"
    )

    print("\n3. Timeline Temporal Coverage & Linkage:")
    tc = report["timeline_coverage"]
    print(f"  {'Era':<20} {'Events':>6} {'PlaceIDs':>9} {'EntityIDs':>10}  Span")
    for era, info in tc["by_era"].items():
        span = f"{info['min_sort_year']} .. {info['max_sort_year']}" if info["event_count"] else "(empty)"
        print(
            f"  {era:<20} {info['event_count']:>6} {info['events_with_place_ids']:>9} "
            f"{info['events_with_entity_ids']:>10}  {span}"
        )
    gaps = tc["multi_decade_gaps_post_1790"]
    print(f"  Post-1790 gaps >= {tc['gap_threshold_years']}y: {len(gaps)}")
    for g in gaps[:5]:
        print(f"    - {g['gap_years']}y: {g['from_year']} -> {g['to_year']} ({g['from_event']} -> {g['to_event']})")
    if tc["underrepresented_themes"]:
        print(f"  Underrepresented themes (<5 events): {', '.join(tc['underrepresented_themes'])}")
    else:
        print("  Underrepresented themes (<5 events): none")

    ov = report["overlaps"]
    print("\n4. Cross-Shard Overlap Detector:")
    print(
        f"  Place name overlaps: {len(ov['place_name_overlaps'])} | "
        f"Coord proximity (<=0.4km): {len(ov['place_coordinate_proximity_overlaps'])} | "
        f"Entity name overlaps: {len(ov['entity_name_overlaps'])} | "
        f"Source overlaps: {len(ov['source_overlaps'])}"
    )

    hyg = report["markdown_hygiene"]
    print(f"\n5. Extended Markdown Hygiene ({hyg['issue_count']} issue(s)):")
    for iss in hyg["issues"][:25]:
        print(f"  [{iss['kind']}] {iss['file']}:{iss['line']} -> {iss['detail']}")
    if hyg["issue_count"] > 25:
        print(f"  ... ({hyg['issue_count'] - 25} more; pass --json for full list)")

    if show_suggestions and "link_suggestions" in report:
        ls = report["link_suggestions"]
        print(
            f"\n6. Cross-Shard Link Suggestions: {ls['events_with_suggestions']} event(s), "
            f"{ls['total_place_id_suggestions']} place_id(s), {ls['total_entity_id_suggestions']} entity_id(s)"
        )
        for item in ls["suggestions"][:20]:
            p_str = ", ".join(f"{p['id']} ({p['name']})" for p in item["suggested_place_ids"][:4])
            e_str = ", ".join(f"{e['id']} ({e['name']})" for e in item["suggested_entity_ids"][:4])
            print(f"  [{item['event_id']}] {item['title']}")
            if p_str:
                print(f"    + places:   {p_str}")
            if e_str:
                print(f"    + entities: {e_str}")
        if len(ls["suggestions"]) > 20:
            print(f"  ... ({len(ls['suggestions']) - 20} more events; pass --json for complete export)")


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    parser = argparse.ArgumentParser(
        description="Run read-only corpus diagnostics, gap analysis, overlap checks, and cross-shard link suggestions."
    )
    parser.add_argument(
        "--root",
        type=Path,
        default=Path(__file__).resolve().parent.parent,
        help="Path to GENGTA repository root.",
    )
    parser.add_argument(
        "--suggest-links",
        action="store_true",
        help="Match timeline place_names & prose against canonical PLC-* and ENT-* IDs across all shards.",
    )
    parser.add_argument(
        "--gap-years",
        type=int,
        default=20,
        help="Post-1790 temporal gap threshold in years (default: 20).",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        dest="as_json",
        help="Emit full diagnostics report as JSON to stdout.",
    )
    args = parser.parse_args(argv)

    report = run_corpus_audit(
        args.root,
        suggest_links=args.suggest_links,
        gap_years=args.gap_years,
    )
    if args.as_json:
        print(json.dumps(report, indent=2, ensure_ascii=False))
    else:
        _print_human_report(report, show_suggestions=args.suggest_links)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
