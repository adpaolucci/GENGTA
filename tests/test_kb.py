#!/usr/bin/env python3
"""Comprehensive unittest suite for the GENGTA pipeline and repository invariants.

Stdlib-only (Python 3.13+). Run via: python -m unittest discover -s tests -v
"""

from __future__ import annotations

import csv
import io
import json
import re
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
SCRIPTS_DIR = REPO_ROOT / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import audit_corpus  # noqa: E402
import build_db  # noqa: E402
import build_site  # noqa: E402
import build_web  # noqa: E402
import export_kb  # noqa: E402
import query_kb  # noqa: E402
import validate_kb  # noqa: E402


def _write_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def _create_synthetic_repo(base: Path, *, object_format: str = "sha256") -> Path:
    """Create a complete synthetic GENGTA repo with all 8 domains + Markdown docs."""
    base.mkdir(parents=True, exist_ok=True)
    subprocess.run(
        ["git", "init", f"--object-format={object_format}", "-b", "main"],
        cwd=str(base),
        check=True,
        capture_output=True,
        text=True,
    )
    shutil.copytree(REPO_ROOT / "data" / "schemas", base / "data" / "schemas")

    _write_json(
        base / "data" / "sources" / "core.json",
        {
            "schema_version": "1.0",
            "shard": "core",
            "records": [
                {
                    "id": "SRC-GEO-001",
                    "title": "Geology of the Oak Ridges Moraine",
                    "authors": ["Barnett, P. J.", "Sharpe, D. R."],
                    "year": 1998,
                    "publisher": "Geological Survey of Canada",
                    "source_type": "peer_reviewed",
                    "tier": "tier2_scholarly",
                    "url": "https://example.org/orm",
                    "identifier": "DOI:10.1000/orm.1998",
                    "notes": "Establishes glacial deposition of the Oak Ridges Moraine.",
                },
                {
                    "id": "SRC-TRT-001",
                    "title": "Toronto Purchase Treaty No. 13 (1805 Confirmation)",
                    "authors": ["Crown-Indigenous Relations and Northern Affairs Canada"],
                    "year": "1805",
                    "publisher": "Library and Archives Canada",
                    "source_type": "treaty_legal",
                    "tier": "tier1_primary",
                    "url": None,
                    "identifier": "RG10, Vol. 1840, Treaty 13",
                    "notes": "Primary treaty instrument confirming the 1787/1805 surrender; includes </script> and <!-- safety test.",
                },
            ],
        },
    )

    _write_json(
        base / "data" / "places" / "corridor.json",
        {
            "schema_version": "1.0",
            "shard": "corridor",
            "records": [
                {
                    "id": "PLC-GEO-001",
                    "name": "Oak Ridges Moraine",
                    "alternate_names": ["Height of Land"],
                    "place_type": "landform",
                    "lat": 43.96,
                    "lon": -79.45,
                    "coord_precision": "approximate",
                    "watershed": "Humber / Don / Holland Divide",
                    "municipality_modern": "Richmond Hill / King / Aurora",
                    "historic_jurisdiction": "York County",
                    "era_active": "c. 13.5 ka to present",
                    "description": "Glacial interlobate ridge separating Lake Ontario and Lake Simcoe drainage.",
                    "source_ids": ["SRC-GEO-001"],
                },
                {
                    "id": "PLC-UPC-001",
                    "name": "Holland Landing",
                    "alternate_names": ["St. Albans", "Lower Landing"],
                    "place_type": "hamlet_village",
                    "lat": 44.095,
                    "lon": -79.488,
                    "coord_precision": "exact",
                    "watershed": "East Holland River",
                    "municipality_modern": "East Gwillimbury",
                    "historic_jurisdiction": "East Gwillimbury Township, York County",
                    "era_active": "Late 18th century to present",
                    "description": "Northern terminus of Yonge Street and historic canoe portage access to Lake Simcoe.",
                    "source_ids": ["SRC-TRT-001"],
                },
                {
                    "id": "PLC-CON-001",
                    "name": "Fort Rouillé",
                    "alternate_names": ["Étienne Brûlé Park", "Fort Toronto"],
                    "place_type": "fort_post",
                    "lat": 43.6311,
                    "lon": -79.4233,
                    "coord_precision": "exact",
                    "watershed": "Humber / Lake Ontario Waterfront",
                    "municipality_modern": "Toronto",
                    "historic_jurisdiction": "New France / York Township",
                    "era_active": "1750–1759",
                    "description": "French trading fort on the north shore of Lake Ontario near the Toronto Carrying-Place.",
                    "source_ids": ["SRC-TRT-001"],
                },
            ],
        },
    )

    _write_json(
        base / "data" / "entities" / "core.json",
        {
            "schema_version": "1.0",
            "shard": "core",
            "records": [
                {
                    "id": "ENT-CON-001",
                    "name": "Étienne Brûlé",
                    "entity_type": "person",
                    "lifespan_or_active": "c. 1592–1633",
                    "role": "French interpreter and envoy among the Wendat",
                    "biography_or_summary": "Traveled the Toronto Carrying-Place corridor in 1615 with Wendat guides.",
                    "corridor_connection": "Documented European passage down the Humber River to Lake Ontario.",
                    "source_ids": ["SRC-GEO-001"],
                }
            ],
        },
    )

    _write_json(
        base / "data" / "timeline" / "core.json",
        {
            "schema_version": "1.0",
            "shard": "core",
            "records": [
                {
                    "id": "EVT-GEO-001",
                    "title": "Deposition of the Oak Ridges Moraine",
                    "era": "deep_time",
                    "date_start": "-13500",
                    "date_end": "-12500",
                    "date_display": "c. 13.5–12.5 ka",
                    "date_precision": "geological",
                    "sort_year": -13500,
                    "summary": "Glaciofluvial sediments accumulated between the Simcoe and Ontario ice lobes.",
                    "significance": "Created the corridor's central hydrological divide and headwater aquifers.",
                    "themes": ["geology", "glaciation", "watersheds"],
                    "place_names": ["Oak Ridges Moraine"],
                    "place_ids": ["PLC-GEO-001"],
                    "confidence": "scholarly_consensus",
                    "source_ids": ["SRC-GEO-001"],
                },
                {
                    "id": "EVT-UPC-001",
                    "title": "Confirmation of the Toronto Purchase (Treaty 13)",
                    "era": "upper_canada",
                    "date_start": "1805-08-01",
                    "date_end": None,
                    "date_display": "1 August 1805",
                    "date_precision": "exact_day",
                    "sort_year": 1805,
                    "summary": "Crown officials and Mississauga leaders signed Treaty 13 confirming the 1787 transaction.",
                    "significance": "Defined the core York/Toronto treaty tract and initiated two centuries of legal claims.",
                    "themes": ["treaties", "indigenous", "governance"],
                    "place_names": ["Toronto", "Holland Landing"],
                    "place_ids": ["PLC-UPC-001"],
                    "entity_ids": ["ENT-CON-001"],
                    "confidence": "verified",
                    "source_ids": ["SRC-TRT-001"],
                },
            ],
        },
    )

    _write_json(
        base / "data" / "treaties" / "core.json",
        {
            "schema_version": "1.0",
            "shard": "core",
            "records": [
                {
                    "id": "TRT-001",
                    "name": "Toronto Purchase (Treaty 13)",
                    "official_number": "Treaty 13",
                    "date_signed": "1805-08-01",
                    "sort_year": 1805,
                    "parties_indigenous": ["Mississaugas of the Credit"],
                    "parties_crown": ["British Crown (Upper Canada)"],
                    "geographic_scope": "Etobicoke Creek to Ashbridges Bay extending north ~28 miles.",
                    "area_reported": "250,880 acres",
                    "consideration_terms": "10 shillings in 1805 confirming 1787 goods valued around £1,700.",
                    "disputes_and_settlements": "Settled in 2010 for CAD 145 million under Specific Claims process.",
                    "status": "historical_surrender_settled",
                    "source_ids": ["SRC-TRT-001"],
                }
            ],
        },
    )

    _write_json(
        base / "data" / "archaeology" / "core.json",
        {
            "schema_version": "1.0",
            "shard": "core",
            "records": [
                {
                    "id": "ARC-001",
                    "name": "Mantle Site (Jean-Baptiste Lainé)",
                    "alternate_names": ["Jean-Baptiste Lainé Site"],
                    "borden_number": "AlGt-334",
                    "period": "Late Woodland / Ancestral Wendat",
                    "cultural_affiliation": "Ancestral Wendat",
                    "date_range_display": "c. 1587–1623 CE (Bayesian AMS)",
                    "sort_year": 1595,
                    "watershed": "Rouge River (Stouffville Creek)",
                    "general_location": "Whitchurch-Stouffville, York Region",
                    "key_findings": "95+ longhouses, multi-row palisade, early European iron axe head.",
                    "excavation_history": "Excavated 2003–2005 by Archaeological Services Inc.",
                    "chronology_notes": "AMS Bayesian re-dating shifted occupation ~80 years later than ceramic estimates.",
                    "heritage_status": "Excavated in advance of development; artifacts curated.",
                    "source_ids": ["SRC-GEO-001"],
                }
            ],
        },
    )

    _write_json(
        base / "data" / "demographics" / "core.json",
        {
            "schema_version": "1.0",
            "shard": "core",
            "records": [
                {
                    "id": "DEM-001",
                    "jurisdiction": "City of Toronto",
                    "year": 1834,
                    "population": 9254,
                    "boundary_note": "Original incorporated city boundaries.",
                    "source_type": "census_official",
                    "source_ids": ["SRC-TRT-001"],
                },
                {
                    "id": "DEM-002",
                    "jurisdiction": "City of Toronto",
                    "year": 2021,
                    "population": 2794356,
                    "boundary_note": "Post-1998 amalgamated municipality (Statistics Canada 2021).",
                    "source_type": "census_official",
                    "source_ids": ["SRC-TRT-001"],
                },
            ],
        },
    )

    _write_json(
        base / "data" / "disputes" / "core.json",
        {
            "schema_version": "1.0",
            "shard": "core",
            "records": [
                {
                    "id": "DSP-001",
                    "title": "Yonge Street 'Longest Street in the World' Myth",
                    "category": "myth_debunked",
                    "era": "upper_canada",
                    "claim_or_question": "Is Yonge Street really 1,896 km long from Lake Ontario to Rainy River?",
                    "competing_positions": [
                        {
                            "position": "Popular claim conflating Yonge Street with Provincial Highway 11.",
                            "evidence": "Legacy Guinness Book of World Records entry retired in 1999.",
                            "proponents": "Mid-20th-century tourism brochures",
                        },
                        {
                            "position": "Yonge Street ends at Lake Simcoe / Bradford corridor (~56–86 km).",
                            "evidence": "Original 1796 survey terminated at Holland Landing; Highway 11 is a distinct provincial route.",
                            "proponents": "Ontario municipal historians and archivists",
                        },
                    ],
                    "current_scholarly_consensus": "Yonge Street is historically ~56 km from Lake Ontario to Holland Landing (~86 km with modern Barrie extension), not 1,896 km.",
                    "open_questions": "None; documented in archival road surveys.",
                    "source_ids": ["SRC-TRT-001"],
                }
            ],
        },
    )

    doc_path = base / "docs" / "eras" / "01_corridor_sample.md"
    doc_path.parent.mkdir(parents=True, exist_ok=True)
    doc_path.write_text(
        "# Corridor Overview\n\n"
        "The **Oak Ridges *Moraine* spine** forms the hydrological divide [SRC-GEO-001].\n\n"
        "## Treaty Settlement\n\n"
        "The 2010 settlement totalled \\$145 million [SRC-TRT-001, pp. 42-45]. "
        "Inline code `` $500 [SRC-FAKE-999] `` must not trigger traps or citations.\n"
        "| Treaty | Year |\n"
        "| --- | --- |\n"
        "| Treaty 13 | 1805 |\n\n"
        "````markdown\n"
        "```text\n"
        "Nested $999 and [SRC-FAKE-888] inside 4-backtick outer fence\n"
        "```\n"
        "````\n",
        encoding="utf-8",
    )
    theme_path = base / "docs" / "themes" / "01_watershed_ecology.md"
    theme_path.parent.mkdir(parents=True, exist_ok=True)
    theme_path.write_text(
        "# Watersheds & Hydrogeology Monograph\n\n"
        "The Oak Ridges Moraine feeds the Humber, Don, and Holland rivers [SRC-GEO-001].\n",
        encoding="utf-8",
    )
    return base


class TestLiveRepository(unittest.TestCase):
    def test_live_git_sha256_format(self) -> None:
        fmt, err = validate_kb.check_git_sha256(REPO_ROOT)
        self.assertIsNone(err)
        self.assertEqual(fmt, "sha256")

    def test_live_schemas_draft_2020_12(self) -> None:
        schemas_dir = REPO_ROOT / "data" / "schemas"
        expected = {
            "source.schema.json",
            "event.schema.json",
            "place.schema.json",
            "treaty.schema.json",
            "archaeology.schema.json",
            "entity.schema.json",
            "demographic.schema.json",
            "dispute.schema.json",
        }
        for name in expected:
            path = schemas_dir / name
            self.assertTrue(path.is_file(), f"Missing schema: {name}")
            schema = json.loads(path.read_text(encoding="utf-8"))
            self.assertEqual(schema.get("$schema"), "https://json-schema.org/draft/2020-12/schema")
            self.assertEqual(schema.get("required"), ["schema_version", "shard", "records"])
            self.assertIn("$defs", schema)

    def test_live_repo_validation_no_errors(self) -> None:
        report = validate_kb.validate_repository(REPO_ROOT, strict=False, check_git=True)
        self.assertEqual(report["git_object_format"], "sha256")
        self.assertEqual(report["errors"], [], f"Unexpected live errors: {report['errors']}")
        self.assertTrue(report["ok"])


class TestSyntheticPipeline(unittest.TestCase):
    def test_valid_synthetic_corpus_passes_strict_and_cli_json(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = _create_synthetic_repo(Path(tmp) / "gengta")
            report = validate_kb.validate_repository(root, strict=True, check_git=True)
            self.assertTrue(report["ok"], f"Errors: {report['errors']} Warnings: {report['warnings']}")
            self.assertEqual(report["git_object_format"], "sha256")
            self.assertEqual(report["doc_citations_checked"], 3)
            self.assertEqual(report["docs_by_category"].get("themes"), 1)
            self.assertEqual(report["orphan_source_count"], 0)

            buf = io.StringIO()
            with redirect_stdout(buf):
                rc = validate_kb.main(["--root", str(root), "--strict", "--json-report"])
            self.assertEqual(rc, 0)
            parsed = json.loads(buf.getvalue())
            self.assertTrue(parsed["ok"])

    def test_sha1_repo_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = _create_synthetic_repo(Path(tmp) / "gengta_sha1", object_format="sha1")
            report = validate_kb.validate_repository(root, strict=False, check_git=True)
            self.assertFalse(report["ok"])
            self.assertEqual(report["git_object_format"], "sha1")
            self.assertTrue(any("sha256" in e for e in report["errors"]))

    def test_validation_catches_bounds_ids_duplicates_and_refs(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = _create_synthetic_repo(Path(tmp) / "gengta_bad")

            # Add out-of-bounds place & duplicate ID
            places_file = root / "data" / "places" / "bad.json"
            _write_json(
                places_file,
                {
                    "schema_version": "1.0",
                    "shard": "bad",
                    "records": [
                        {
                            "id": "PLC-GEO-001",  # duplicate!
                            "name": "Far North",
                            "alternate_names": [],
                            "place_type": "invalid_type",
                            "lat": 46.20,  # out of bounds
                            "lon": -81.50,  # out of bounds
                            "coord_precision": "exact",
                            "watershed": "None",
                            "municipality_modern": "Elsewhere",
                            "historic_jurisdiction": "Elsewhere",
                            "era_active": "Now",
                            "description": "Out of corridor bounds.",
                            "source_ids": ["SRC-NON-999"],  # missing source
                        }
                    ],
                },
            )

            # Add broken doc citation & unescaped currency trap
            bad_md = root / "docs" / "eras" / "02_bad.md"
            bad_md.write_text(
                "# Bad Doc\n\nCost was $500 in 1805 [SRC-MISS-404].\n",
                encoding="utf-8",
            )

            # Add orphan source
            _write_json(
                root / "data" / "sources" / "orphan.json",
                {
                    "schema_version": "1.0",
                    "shard": "orphan",
                    "records": [
                        {
                            "id": "SRC-ORP-001",
                            "title": "Uncited Source",
                            "authors": ["Nobody"],
                            "year": 2020,
                            "publisher": "Test Press",
                            "source_type": "academic_monograph",
                            "tier": "tier2_scholarly",
                            "url": None,
                            "identifier": None,
                            "notes": "Never cited.",
                        }
                    ],
                },
            )

            report = validate_kb.validate_repository(root, strict=False, check_git=True)
            self.assertFalse(report["ok"])
            joined_err = "\n".join(report["errors"])
            joined_warn = "\n".join(report["warnings"])
            self.assertIn("Duplicate global ID 'PLC-GEO-001'", joined_err)
            self.assertIn("invalid place_type", joined_err)
            self.assertIn("lat 46.2 out of corridor bounds", joined_err)
            self.assertIn("lon -81.5 out of corridor bounds", joined_err)
            self.assertIn("unresolved source_id 'SRC-NON-999'", joined_err)
            self.assertIn("unresolved citation [SRC-MISS-404]", joined_err)
            self.assertIn("Orphan source 'SRC-ORP-001'", joined_warn)
            self.assertIn("unescaped '$' currency trap", joined_warn)

    def test_build_db_fts5_and_all_query_cli_commands(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = _create_synthetic_repo(Path(tmp) / "gengta_db")
            out_db = root / "dist" / "gengta.sqlite"
            out_compiled = root / "dist" / "compiled"

            manifest = build_db.build_database(root, out_db=out_db, out_compiled=out_compiled)
            self.assertTrue(out_db.is_file())
            self.assertEqual(manifest["counts"]["events"], 2)
            self.assertEqual(manifest["counts"]["places"], 3)
            self.assertEqual(manifest["counts"]["doc_chapters"], 2)
            self.assertEqual(manifest["doc_category_counts"].get("themes"), 1)
            for fname in (
                "sources.json",
                "events.json",
                "places.json",
                "treaties.json",
                "archaeology.json",
                "entities.json",
                "demographics.json",
                "disputes.json",
                "docs.json",
                "manifest.json",
            ):
                self.assertTrue((out_compiled / fname).is_file(), f"Missing compiled {fname}")

            # Direct FTS5 diacritic-insensitive search check ("Brule" matches "Étienne Brûlé")
            # and verify code-span/fenced [SRC-FAKE-999]/[SRC-FAKE-888] did NOT leak into record_sources
            conn = sqlite3.connect(str(out_db))
            try:
                hits = conn.execute(
                    "SELECT doc_type, doc_id FROM fts_documents WHERE fts_documents MATCH '\"Brule\"'"
                ).fetchall()
                self.assertTrue(any(h[1] == "ENT-CON-001" for h in hits))
                leaked = conn.execute(
                    "SELECT source_id FROM record_sources WHERE source_id LIKE 'SRC-FAKE-%'"
                ).fetchall()
                self.assertEqual(leaked, [], "Citations inside code spans/fences leaked into record_sources")
            finally:
                conn.close()

            # Verify diacritic & non-ASCII case folding in query_kb place lookup AND no double-negative lon
            for q_term in ("Rouille", "rouillé", "etienne", "étienne", "Brule"):
                buf = io.StringIO()
                with redirect_stdout(buf):
                    rc = query_kb.main(["--db", str(out_db), "place", q_term])
                self.assertEqual(rc, 0)
                out_place = buf.getvalue()
                self.assertIn("Fort Rouillé", out_place, f"place {q_term!r} missed Fort Rouillé")
                self.assertIn("43.6311° N, 79.4233° W", out_place)
                self.assertNotIn("-79.4233", out_place)

            # Exercise EVERY query_kb.py subcommand (both text and --json)
            commands = [
                ["--db", str(out_db), "stats"],
                ["--db", str(out_db), "--json", "stats"],
                ["--db", str(out_db), "--json", "search", "Oak Ridges Moraine"],
                ["--db", str(out_db), "--json", "search", "SRC-GEO-001"],
                ["--db", str(out_db), "--json", "timeline", "--era", "upper_canada", "--from", "1800", "--to", "1810", "--theme", "treaties"],
                ["--db", str(out_db), "--json", "place", "Holland Landing"],
                ["--db", str(out_db), "--json", "treaties"],
                ["--db", str(out_db), "--json", "archaeology"],
                ["--db", str(out_db), "--json", "disputes"],
                ["--db", str(out_db), "--json", "demographics", "--jurisdiction", "Toronto"],
                ["--db", str(out_db), "--json", "source", "SRC-TRT-001"],
                ["--db", str(out_db), "source", "SRC-GEO-001"],
                ["--db", str(out_db), "--json", "docs"],
                ["--db", str(out_db), "--json", "docs", "--category", "themes"],
            ]
            for argv in commands:
                buf = io.StringIO()
                with redirect_stdout(buf):
                    rc = query_kb.main(argv)
                self.assertEqual(rc, 0, f"Command failed: {argv}")
                out_text = buf.getvalue()
                if "--json" in argv:
                    data = json.loads(out_text)
                    self.assertIsInstance(data, dict)

            # Verify reverse-citation lookup on SRC-TRT-001
            buf = io.StringIO()
            with redirect_stdout(buf):
                query_kb.main(["--db", str(out_db), "--json", "source", "SRC-TRT-001"])
            src_data = json.loads(buf.getvalue())
            cited_types = {c["record_type"] for c in src_data["cited_by"]}
            self.assertIn("event", cited_types)
            self.assertIn("treaty", cited_types)
            self.assertIn("doc_chapter", cited_types)

    def test_build_site_offline_zero_cdn_and_script_safety(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = _create_synthetic_repo(Path(tmp) / "gengta_site")
            out_html = build_site.build_site(root)
            self.assertTrue(out_html.is_file())
            content = out_html.read_text(encoding="utf-8")

            # Verify zero CDN scripts/stylesheets
            self.assertIsNone(re.search(r'<script[^>]+src\s*=\s*["\']https?://', content, re.I))
            self.assertIsNone(re.search(r'<link[^>]+href\s*=\s*["\']https?://', content, re.I))
            self.assertIsNone(re.search(r'@import\s+url\(["\']?https?://', content, re.I))

            # Verify </script> and <!-- inside source notes were safely escaped as \u003c / \u003e
            self.assertIn(r"\u003c/script\u003e", content)
            self.assertIn(r"\u003c!--", content)
            self.assertEqual(content.count("</script>"), 1)

            # Parse embedded KB JSON back out to verify valid JSON + rendered chapter HTML
            kb_match = re.search(r"const KB = (\{.*?\});\n", content)
            self.assertIsNotNone(kb_match, "Embedded KB JSON assignment not found")
            kb_payload = json.loads(kb_match.group(1))
            chapter_html = kb_payload["docs"][0]["html"]
            for ch_marker in (
                "cite-chip",
                "$145 million",
                "pp. 42-45",
                "<strong>Oak Ridges <em>Moraine</em> spine</strong>",
                '<table class="md-table">',
                "<code>$500 [SRC-FAKE-999]</code>",
            ):
                self.assertIn(ch_marker, chapter_html, f"Missing rendered chapter HTML: {ch_marker}")

            # Verify core interactive sections, aspect-true SVG map, diacritic/XSS helpers
            for marker in (
                'id="corridor-svg" viewBox="0 0 720 770"',
                'id="panel-timeline"',
                'id="panel-treaties"',
                'id="panel-archaeology"',
                'id="panel-demographics"',
                'id="panel-disputes"',
                'id="panel-chapters"',
                'id="panel-bibliography"',
                'id="global-search"',
                "function safeHref(",
                "function norm(",
                "function fmtCoords(",
                "function formatChicago(",
                "function formatBibTeX(",
                "function openEntityDossier(",
                "function zoomMap(",
                'id="panel-themes"',
                'id="entity-modal"',
                'id="btn-copy-chicago"',
                'id="btn-copy-bibtex"',
                'id="layer-iroquois"',
                'id="layer-escarpment"',
                'id="layer-yonge"',
                'id="layer-rail1853"',
                'id="layer-highways"',
                'id="map-zoom-in"',
                "Oak Ridges Moraine",
                "Mantle Site",
            ):
                self.assertIn(marker, content, f"Missing expected site marker: {marker}")

            # Verify thematic monograph embedded with category 'themes'
            theme_docs = [d for d in kb_payload["docs"] if d["category"] == "themes"]
            self.assertEqual(len(theme_docs), 1)
            self.assertIn("Hydrogeology Monograph", theme_docs[0]["title"])

            # Verify generated JS parses, bundles cleanly, and BibTeX/Chicago/whole-phrase helpers behave correctly
            if shutil.which("bun"):
                m = re.search(r"<script>(.*)</script>", content, re.S)
                self.assertIsNotNone(m)
                js_src = m.group(1)
                js_path = out_html.parent / "verify_bundle.js"
                js_path.write_text(js_src, encoding="utf-8")
                res = subprocess.run(
                    ["bun", "build", str(js_path), "--outdir", str(out_html.parent / "bun_out")],
                    capture_output=True,
                    text=True,
                    check=False,
                )
                self.assertEqual(res.returncode, 0, f"bun build failed: {res.stdout}\n{res.stderr}")

                # Execute extracted pure JS helpers (safeHref, bibEsc, bibVerbatim, formatBibTeX, formatChicago, containsWholePhrase)
                helper_start = js_src.index("function safeHref(")
                helper_end = js_src.index("async function copyOfflineText(")
                cwp_start = js_src.index("function containsWholePhrase(")
                cwp_end = js_src.index("function getLinkedEventsForEntity(")
                test_js = (
                    js_src[helper_start:helper_end]
                    + "\n"
                    + js_src[cwp_start:cwp_end]
                    + r"""
const assert = (cond, msg) => { if (!cond) throw new Error("FAIL: " + msg); };
assert(bibEsc("A\\B $500 & 10% _ # ~ ^") === "A\\textbackslash{}B \\$500 \\& 10\\% \\_ \\# \\textasciitilde{} \\textasciicircum{}", "bibEsc single-pass");
const bib = formatBibTeX({
  id: "SRC-MD-015",
  title: "Greenbelt $145M Plan & Review_2025",
  authors: ["Province of Ontario"],
  year: 2025,
  publisher: "Ontario Ministry of Municipal Affairs",
  source_type: "government_official",
  identifier: "DOI:10.1000/greenbelt_2025",
  url: "https://example.org/files/Greenbelt_en.pdf?a=1&b=2#sec"
});
assert(bib.includes("title = {{Greenbelt \\$145M Plan \\& Review\\_2025}}"), "BibTeX title escaping: " + bib);
assert(bib.includes("url = {https://example.org/files/Greenbelt_en.pdf?a=1&b=2#sec}"), "BibTeX verbatim url: " + bib);
assert(bib.includes("doi = {10.1000/greenbelt_2025}"), "BibTeX verbatim doi: " + bib);
const chi = formatChicago({
  title: "Why Toronto?",
  authors: ["Jane Doe"],
  year: 2024,
  publisher: "Ontario History",
  source_type: "peer_reviewed",
  identifier: null,
  url: null
});
assert(chi.includes('"Why Toronto?"') && !chi.includes("?."), "Chicago no double punctuation: " + chi);
assert(containsWholePhrase("barries road led north to barrie town", "barrie") === true, "containsWholePhrase multi-occurrence");
assert(containsWholePhrase("barries road only", "barrie") === false, "containsWholePhrase rejects non-boundary");
console.log("JS_HELPERS_OK");
"""
                )
                helper_path = out_html.parent / "test_helpers.js"
                helper_path.write_text(test_js, encoding="utf-8")
                hres = subprocess.run(["bun", "run", str(helper_path)], capture_output=True, text=True, check=False)
                self.assertEqual(hres.returncode, 0, f"JS helper test failed: {hres.stdout}\n{hres.stderr}")
                self.assertIn("JS_HELPERS_OK", hres.stdout)

    def test_audit_corpus_diagnostics_suggest_links_and_hygiene(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = _create_synthetic_repo(Path(tmp) / "gengta_audit")

            # Add an event after 1790 with a >20y gap (1805 -> 1853) and unlinked Fort Rouille mention
            _write_json(
                root / "data" / "timeline" / "rail.json",
                {
                    "schema_version": "1.0",
                    "shard": "rail",
                    "records": [
                        {
                            "id": "EVT-IN-001",
                            "title": "Northern Railway Reaches Holland Landing near Fort Rouillé",
                            "era": "industrial_rail",
                            "date_start": "1853-06-13",
                            "date_end": None,
                            "date_display": "13 June 1853",
                            "date_precision": "exact_day",
                            "sort_year": 1853,
                            "summary": "Tracks reached Holland Landing while Étienne Brûlé's legacy remained famous near Fort Rouillé.",
                            "significance": "Linked Lake Ontario to Lake Simcoe by steam rail.",
                            "themes": ["railways", "transportation"],
                            "place_names": ["Holland Landing", "Fort Rouillé"],
                            "place_ids": [],
                            "entity_ids": [],
                            "confidence": "verified",
                            "source_ids": ["SRC-GEO-001"],
                        }
                    ],
                },
            )

            # Add a second place shard overlapping Fort Rouille + a backtick `\$145M` trap in a theme doc
            _write_json(
                root / "data" / "places" / "overlap.json",
                {
                    "schema_version": "1.0",
                    "shard": "overlap",
                    "records": [
                        {
                            "id": "PLC-OV-001",
                            "name": "Fort Rouille",
                            "alternate_names": ["Fort Toronto"],
                            "place_type": "fort_post",
                            "lat": 43.6312,
                            "lon": -79.4234,
                            "coord_precision": "exact",
                            "watershed": "Humber / Lake Ontario Waterfront",
                            "municipality_modern": "Toronto",
                            "historic_jurisdiction": "York Township",
                            "era_active": "1750–1759",
                            "description": "Synthetic overlap test.",
                            "source_ids": ["SRC-TRT-001"],
                        }
                    ],
                },
            )
            bad_theme = root / "docs" / "themes" / "02_hygiene_test.md"
            bad_theme.write_text(
                "# Hygiene Monograph\n\n"
                "Backtick literal trap: `\\$145M` should be flagged [SRC-TRT-001].\n",
                encoding="utf-8",
            )

            report = audit_corpus.run_corpus_audit(root, suggest_links=True, gap_years=20)
            self.assertIn("core", report["source_tiers_by_shard"])
            self.assertEqual(report["doc_categories"].get("themes"), 2)
            self.assertGreater(report["chapters"]["overall_citations_per_1000_words"], 0)
            self.assertTrue(
                any(g["gap_years"] == 48.0 for g in report["timeline_coverage"]["multi_decade_gaps_post_1790"])
            )
            self.assertGreaterEqual(len(report["overlaps"]["place_name_overlaps"]), 1)
            self.assertGreaterEqual(len(report["overlaps"]["place_coordinate_proximity_overlaps"]), 1)
            hyg_kinds = {iss["kind"] for iss in report["markdown_hygiene"]["issues"]}
            self.assertIn("backtick_escaped_dollar", hyg_kinds)

            sugg_by_ev = {s["event_id"]: s for s in report["link_suggestions"]["suggestions"]}
            self.assertIn("EVT-IN-001", sugg_by_ev)
            sp_ids = {p["id"] for p in sugg_by_ev["EVT-IN-001"]["suggested_place_ids"]}
            se_ids = {e["id"] for e in sugg_by_ev["EVT-IN-001"]["suggested_entity_ids"]}
            self.assertIn("PLC-UPC-001", sp_ids)
            self.assertIn("PLC-CON-001", sp_ids)
            self.assertIn("ENT-CON-001", se_ids)

            # Verify CLI --json --suggest-links exits 0
            buf = io.StringIO()
            with redirect_stdout(buf):
                rc = audit_corpus.main(["--root", str(root), "--suggest-links", "--json"])
            self.assertEqual(rc, 0)
            parsed = json.loads(buf.getvalue())
            self.assertIn("link_suggestions", parsed)

    def test_export_kb_geojson_bibtex_csv_and_almanac(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = _create_synthetic_repo(Path(tmp) / "gengta_export")

            # Add a source with special BibTeX characters ($ & _ % \) and an underscore URL/DOI
            _write_json(
                root / "data" / "sources" / "bib_edge.json",
                {
                    "schema_version": "1.0",
                    "shard": "bib_edge",
                    "records": [
                        {
                            "id": "SRC-EX-001",
                            "title": "Greenbelt $145M Plan & Review_2025 (100% A\\B)",
                            "authors": ["Province of Ontario"],
                            "year": 2025,
                            "publisher": "Ontario Ministry of Municipal Affairs",
                            "source_type": "government_official",
                            "tier": "tier3_official",
                            "url": "https://example.org/files/Greenbelt_en.pdf?a=1&b=2#top",
                            "identifier": "DOI:10.1000/greenbelt_2025",
                            "notes": "Exercises single-pass BibTeX escaping and verbatim url/doi.",
                        },
                        {
                            "id": "SRC-EX-002",
                            "title": "Corridor Atlas Companion",
                            "authors": ["Archive Press"],
                            "year": 2024,
                            "publisher": "Toronto Press",
                            "source_type": "academic_monograph",
                            "tier": "tier2_scholarly",
                            "url": None,
                            "identifier": "ISBN-13: 978-0-8020-3925-5 (2nd ed.)",
                            "notes": "Exercises ISBN-13 prefix extraction.",
                        },
                    ],
                },
            )

            out_dir = root / "dist" / "exports"
            buf = io.StringIO()
            with redirect_stdout(buf):
                rc = export_kb.main(["--root", str(root), "--out-dir", str(out_dir), "--json"])
            self.assertEqual(rc, 0)
            manifest = json.loads(buf.getvalue())

            # 1. RFC 7946 GeoJSON: [lon, lat], exact place count, zero ARC-* leakage
            geojson_path = out_dir / "places.geojson"
            self.assertTrue(geojson_path.is_file())
            self.assertFalse(geojson_path.read_bytes().startswith(b"\xef\xbb\xbf"))
            fc = json.loads(geojson_path.read_text(encoding="utf-8"))
            self.assertEqual(fc["type"], "FeatureCollection")
            self.assertEqual(len(fc["features"]), 3)
            for feat in fc["features"]:
                self.assertEqual(feat["type"], "Feature")
                self.assertFalse(str(feat["id"]).startswith("ARC-"))
                self.assertTrue(str(feat["id"]).startswith("PLC-"))
                self.assertEqual(feat["geometry"]["type"], "Point")
                lon, lat = feat["geometry"]["coordinates"]
                self.assertTrue(-80.20 <= lon <= -78.50, f"Invalid GeoJSON lon (check [lon,lat] order!): {lon}")
                self.assertTrue(43.40 <= lat <= 44.75, f"Invalid GeoJSON lat (check [lon,lat] order!): {lat}")
            self.assertNotIn("AlGt-334", geojson_path.read_text(encoding="utf-8"))
            self.assertNotIn("ARC-001", geojson_path.read_text(encoding="utf-8"))

            # 2. BibTeX: single-pass LaTeX escaping, verbatim url/doi, zero double-escaping
            bib_path = out_dir / "bibliography.bib"
            self.assertTrue(bib_path.is_file())
            bib_text = bib_path.read_text(encoding="utf-8")
            self.assertEqual(manifest["bibtex"]["entries"], 4)
            self.assertIn(
                r"title = {{Greenbelt \$145M Plan \& Review\_2025 (100\% A\textbackslash{}B)}}",
                bib_text,
            )
            self.assertNotIn(r"\textbackslash\{\}", bib_text)
            self.assertIn("url = {https://example.org/files/Greenbelt_en.pdf?a=1&b=2#top}", bib_text)
            self.assertIn("doi = {10.1000/greenbelt_2025}", bib_text)
            self.assertIn("isbn = {978-0-8020-3925-5}", bib_text)
            self.assertIn("note = {ISBN-13: 978-0-8020-3925-5 (2nd ed.)}", bib_text)

            # 3. RFC 4180 UTF-8 BOM-free CSVs with exact row counts & no archaeology coords
            expected_csv_counts = {
                "timeline": 2,
                "places": 3,
                "treaties": 1,
                "archaeology": 1,
                "entities": 1,
                "demographics": 2,
                "disputes": 1,
                "sources": 4,
            }
            for domain, exp_rows in expected_csv_counts.items():
                csv_path = out_dir / "csv" / f"{domain}.csv"
                self.assertTrue(csv_path.is_file(), f"Missing {domain}.csv")
                raw = csv_path.read_bytes()
                self.assertFalse(raw.startswith(b"\xef\xbb\xbf"), f"BOM found in {domain}.csv")
                self.assertIn(b"\r\n", raw, f"RFC 4180 CRLF missing in {domain}.csv")
                with csv_path.open("r", encoding="utf-8", newline="") as fh:
                    rows = list(csv.reader(fh))
                self.assertEqual(len(rows) - 1, exp_rows, f"Row count mismatch in {domain}.csv")
                if domain == "archaeology":
                    self.assertNotIn("lat", rows[0])
                    self.assertNotIn("lon", rows[0])

            # 4. Chronology Almanac Markdown
            almanac_path = out_dir / "GENGTA-Chronology-Almanac.md"
            self.assertTrue(almanac_path.is_file())
            almanac_text = almanac_path.read_text(encoding="utf-8")
            self.assertEqual(manifest["almanac"]["events"], 2)
            for marker in (
                "# GENGTA Chronological Almanac",
                "## Era 1: Deep Time & Glaciation",
                "## Era 4: Treaties, Upper Canada & Settlement",
                "EVT-GEO-001",
                "EVT-UPC-001",
                "Holland Landing (`PLC-UPC-001`)",
                "Étienne Brûlé (`ENT-CON-001`)",
                "[SRC-TRT-001]",
            ):
                self.assertIn(marker, almanac_text)
            # Ensure no unescaped $ currency traps in generated Almanac
            _, _, traps = validate_kb._scan_markdown_file(almanac_path, check_citations=False)
            self.assertEqual(traps, [], f"Unescaped $ trap in Almanac: {traps}")

    def test_build_web_multi_asset_downloads_security_and_js(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = _create_synthetic_repo(Path(tmp) / "gengta_web")
            web_dir = root / "dist" / "web"

            summary = build_web.build_web(root, web_dir=web_dir)
            self.assertEqual(summary["chapters_written"], 2)
            self.assertEqual(summary["downloads_primary"], 5)
            self.assertEqual(summary["downloads_csv"], 8)
            self.assertLess(summary["max_asset"]["size_bytes"], build_web.CF_MAX_ASSET_BYTES)

            # Required top-level web files & zero external CDN URLs
            for rel in (
                "index.html",
                "404.html",
                "favicon.svg",
                "og-card.svg",
                "manifest.webmanifest",
                "llms.txt",
                "robots.txt",
                "sitemap.xml",
                "_headers",
                "assets/theme-init.js",
                "assets/styles.css",
                "assets/app.js",
                "data/core.json",
                "downloads/gengta.sqlite",
                "downloads/places.geojson",
                "downloads/bibliography.bib",
                "downloads/GENGTA-Chronology-Almanac.md",
                "downloads/gengta-offline.html",
                "downloads/SHA256SUMS.txt",
            ):
                p = web_dir / rel
                self.assertTrue(p.is_file(), f"Missing web asset: {rel}")

            for dom in ("timeline", "places", "treaties", "archaeology", "entities", "demographics", "disputes", "sources"):
                self.assertTrue((web_dir / "downloads" / "csv" / f"{dom}.csv").is_file())

            # Verify index.html: zero executable inline <script> (only non-executable application/ld+json allowed),
            # zero external CDN stylesheet/script/preload links
            index_html = (web_dir / "index.html").read_text(encoding="utf-8")
            inline_scripts = re.findall(r"<script(?![^>]*\bsrc=)([^>]*)>(.*?)</script>", index_html, re.I | re.S)
            self.assertEqual(len(inline_scripts), 1, "Expected exactly one JSON-LD inline script block")
            self.assertIn('type="application/ld+json"', inline_scripts[0][0])
            json_ld = json.loads(inline_scripts[0][1])
            graph_types = {node.get("@type") for node in json_ld.get("@graph", [])}
            self.assertEqual(graph_types, {"WebSite", "Dataset"})

            self.assertIsNone(re.search(r'<script[^>]+src\s*=\s*["\']https?://', index_html, re.I))
            self.assertIsNone(
                re.search(
                    r'<link[^>]+rel\s*=\s*["\'](?:stylesheet|preload|modulepreload|icon|preconnect)["\'][^>]+href\s*=\s*["\']https?://',
                    index_html,
                    re.I,
                )
            )
            for marker in (
                'name="color-scheme" content="light dark"',
                'class="skip-link visually-hidden"',
                'id="main-content"',
                'role="tablist"',
                'closedby="any"',
                'id="panel-downloads"',
                'scope="col"',
                'src="/assets/theme-init.js"',
                'src="/assets/app.js"',
                'rel="manifest" href="/manifest.webmanifest"',
                "https://gengta.eyeeh.ca/",
            ):
                self.assertIn(marker, index_html, f"Missing index.html marker: {marker}")

            # Verify 404.html, llms.txt, manifest.webmanifest, and SHA256SUMS.txt
            html_404 = (web_dir / "404.html").read_text(encoding="utf-8")
            self.assertIn("Page Not Found", html_404)
            self.assertIn('/#search', html_404)
            self.assertIsNone(re.search(r"<script(?![^>]*\bsrc=)[^>]*>", html_404, re.I))

            llms_txt = (web_dir / "llms.txt").read_text(encoding="utf-8")
            self.assertIn("https://gengta.eyeeh.ca/data/core.json", llms_txt)
            self.assertIn("https://gengta.eyeeh.ca/downloads/SHA256SUMS.txt", llms_txt)

            manifest_web = json.loads((web_dir / "manifest.webmanifest").read_text(encoding="utf-8"))
            self.assertEqual(manifest_web["short_name"], "GENGTA")

            sha_lines = [ln for ln in (web_dir / "downloads" / "SHA256SUMS.txt").read_text(encoding="utf-8").splitlines() if ln.strip()]
            self.assertEqual(len(sha_lines), 13, "Expected 5 primary + 8 CSV checksums")
            for ln in sha_lines:
                digest, rel_name = ln.split("  ", 1)
                self.assertRegex(digest, r"^[0-9a-f]{64}$")
                self.assertTrue((web_dir / "downloads" / rel_name).is_file())

            # Verify styles.css has color-scheme, light-dark, WCAG 2.2 AA tokens, mobile & print rules
            css = (web_dir / "assets" / "styles.css").read_text(encoding="utf-8")
            for c_marker in (
                "color-scheme: light dark",
                "light-dark(",
                "--focus-ring:",
                "--control-border:",
                "--map-water-label:",
                ".chapters-layout > *",
                "prefers-reduced-motion",
                "@media print",
                ":focus-visible",
            ):
                self.assertIn(c_marker, css)

            # Verify app.js supports AbortController, complete deep-links, presets, human labels & safe async copy
            app_js = (web_dir / "assets" / "app.js").read_text(encoding="utf-8")
            for a_marker in (
                "AbortController",
                "DEM_PRESETS",
                "PLACE_TYPE_LABELS",
                'head === "event"',
                'head === "source"',
                'head === "dispute"',
                'head === "archaeology"',
                "const btn = e.currentTarget;",
            ):
                self.assertIn(a_marker, app_js)
            self.assertNotIn("flashButtonCopied(e.currentTarget", app_js)

            # Verify _headers strict CSP, single-value Cache-Control (not under /*), and ! CSP detach
            headers_txt = (web_dir / "_headers").read_text(encoding="utf-8")
            self.assertIn("script-src 'self'", headers_txt)
            self.assertIn("X-Content-Type-Options: nosniff", headers_txt)
            self.assertIn("X-Frame-Options: DENY", headers_txt)
            self.assertIn("! Content-Security-Policy", headers_txt)
            wildcard_block = headers_txt.split("\n\n", 1)[0]
            self.assertNotIn("Cache-Control:", wildcard_block, "Cache-Control must not be in /* to prevent Cloudflare header doubling")
            self.assertIn("https://gengta.eyeeh.ca/sitemap.xml", (web_dir / "robots.txt").read_text(encoding="utf-8"))
            sitemap_xml = (web_dir / "sitemap.xml").read_text(encoding="utf-8")
            self.assertIn("<loc>https://gengta.eyeeh.ca/</loc>", sitemap_xml)
            self.assertIn("<loc>https://gengta.eyeeh.ca/llms.txt</loc>", sitemap_xml)

            # Verify core.json & lazy chapter JSON files (strictly zero <h1> inside embedded chapter HTML)
            core = json.loads((web_dir / "data" / "core.json").read_text(encoding="utf-8"))
            self.assertEqual(len(core["docs"]), 2)
            self.assertIn("doc_inline_citations", core["manifest"]["counts"])
            self.assertIn("structured_records", core["manifest"]["counts"])
            for doc in core["docs"]:
                ch_path = web_dir / "data" / "chapters" / f"{doc['slug']}.json"
                self.assertTrue(ch_path.is_file(), f"Missing lazy chapter JSON: {doc['slug']}")
                ch_data = json.loads(ch_path.read_text(encoding="utf-8"))
                self.assertIn("html", ch_data)
                self.assertIn("cite-chip", ch_data["html"])
                self.assertNotIn("<h1>", ch_data["html"], "Chapter HTML must demote headings to preserve one <h1> per view")

            # Verify GeoJSON download excludes ARC-*
            gj = (web_dir / "downloads" / "places.geojson").read_text(encoding="utf-8")
            self.assertNotIn("ARC-001", gj)

            # Verify assets/app.js and assets/theme-init.js bundle cleanly with bun
            if shutil.which("bun"):
                for js_rel in ("assets/app.js", "assets/theme-init.js"):
                    res = subprocess.run(
                        ["bun", "build", str(web_dir / js_rel), "--outdir", str(web_dir.parent / "bun_web_check")],
                        capture_output=True,
                        text=True,
                        check=False,
                    )
                    self.assertEqual(res.returncode, 0, f"bun build failed on {js_rel}: {res.stdout}\n{res.stderr}")

    def test_regression_nan_url_scheme_arch_coords_and_md_bom(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = _create_synthetic_repo(Path(tmp) / "gengta_reg")

            # 1. NaN numeric constant in JSON must fail parsing
            nan_ev = root / "data" / "timeline" / "nan.json"
            nan_ev.write_text(
                '{"schema_version":"1.0","shard":"nan","records":[{"id":"EVT-NN-001",'
                '"title":"Bad","era":"deep_time","date_start":"0","date_end":null,'
                '"date_display":"0","date_precision":"year","sort_year":NaN,'
                '"summary":"x","significance":"y","themes":["geology"],"place_names":[],'
                '"confidence":"verified","source_ids":["SRC-GEO-001"]}]}',
                encoding="utf-8",
            )

            # 2. javascript: URL scheme in source must fail validation
            _write_json(
                root / "data" / "sources" / "badurl.json",
                {
                    "schema_version": "1.0",
                    "shard": "badurl",
                    "records": [
                        {
                            "id": "SRC-XSS-001",
                            "title": "Bad Scheme",
                            "authors": ["Tester"],
                            "year": 2026,
                            "publisher": "Test",
                            "source_type": "reference_encyclopedia",
                            "tier": "tier4_reference",
                            "url": "javascript:alert(1)",
                            "identifier": None,
                            "notes": "Should fail URL scheme check.",
                        }
                    ],
                },
            )

            # 3. lat/lon on archaeology record + empty alternate_name must be hard errors (even non-strict)
            _write_json(
                root / "data" / "archaeology" / "bad_coords.json",
                {
                    "schema_version": "1.0",
                    "shard": "bad_coords",
                    "records": [
                        {
                            "id": "ARC-099",
                            "name": "Leaky Site",
                            "alternate_names": [""],
                            "borden_number": None,
                            "period": "Archaic",
                            "cultural_affiliation": "Archaic",
                            "date_range_display": "5000 BCE",
                            "sort_year": -5000,
                            "watershed": "Humber",
                            "general_location": "York",
                            "key_findings": "Test",
                            "excavation_history": "Test",
                            "chronology_notes": "Test",
                            "heritage_status": "Test",
                            "lat": 43.9,
                            "lon": -79.5,
                            "source_ids": ["SRC-GEO-001"],
                        }
                    ],
                },
            )

            # 4. UTF-8 BOM in Markdown doc produces warning
            bom_md = root / "docs" / "eras" / "03_bom.md"
            bom_md.write_bytes(b"\xef\xbb\xbf# BOM Chapter\n\nCited [SRC-GEO-001].\n")

            report = validate_kb.validate_repository(root, strict=False, check_git=True)
            self.assertFalse(report["ok"])
            joined_err = "\n".join(report["errors"])
            joined_warn = "\n".join(report["warnings"])
            self.assertIn("Non-standard JSON numeric constant", joined_err)
            self.assertIn("valid http:// / https:// URL", joined_err)
            self.assertIn("coordinates are strictly forbidden on archaeological records", joined_err)
            self.assertIn("'alternate_names' must be a list of non-empty strings", joined_err)
            self.assertIn("03_bom.md: file has UTF-8 BOM", joined_warn)

            # 5. _safe_embed_json rejects NaN via allow_nan=False
            with self.assertRaises(ValueError):
                build_site._safe_embed_json({"x": float("nan")})

    def test_markdown_punctuation_section_anchors_and_wrangler_config(self) -> None:
        sample = (
            "# Volume Title\n\n"
            "## 1.1 Pioneer Crossroads\n\n"
            "Langstaff opened in 1912 [SRC-GEO-001] , closed in 1958 [SRC-TRT-001] .\n\n"
            "| Col A | Col B |\n"
            "| --- | --- |\n"
            "| One | Two |\n"
        )
        rendered = build_site.render_markdown_to_html(sample, heading_offset=1)
        self.assertIn("<h2>Volume Title</h2>", rendered)
        self.assertNotIn("<h1>", rendered)
        self.assertIn('<h3 id="sec-1-1-pioneer-crossroads">', rendered)
        self.assertIn('data-sec-id="sec-1-1-pioneer-crossroads"', rendered)
        self.assertIn("</span>,", rendered)
        self.assertIn("</span>.", rendered)
        self.assertNotIn("</span> ,", rendered)
        self.assertNotIn("</span> .", rendered)
        self.assertIn('<div class="table-wrap" tabindex="0" role="region" aria-label="Scrollable table"><table class="md-table">', rendered)

        # Verify live wrangler.jsonc enforces html_handling=none + cf_worker.js for / -> index.html & 404.html
        wrangler_txt = (REPO_ROOT / "wrangler.jsonc").read_text(encoding="utf-8")
        self.assertIn('"main": "scripts/cf_worker.js"', wrangler_txt)
        self.assertIn('"html_handling": "none"', wrangler_txt)
        self.assertIn('"not_found_handling": "none"', wrangler_txt)
        worker_path = REPO_ROOT / "scripts" / "cf_worker.js"
        self.assertTrue(worker_path.is_file(), "Missing scripts/cf_worker.js")
        worker_txt = worker_path.read_text(encoding="utf-8")
        self.assertIn('"/index.html"', worker_txt)
        self.assertIn('"/404.html"', worker_txt)
        self.assertIn("status: 404", worker_txt)


if __name__ == "__main__":
    unittest.main()
