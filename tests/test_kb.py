#!/usr/bin/env python3
"""Comprehensive unittest suite for the GENGTA pipeline and repository invariants.

Stdlib-only (Python 3.13+). Run via: python -m unittest discover -s tests -v
"""

from __future__ import annotations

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

import build_db  # noqa: E402
import build_site  # noqa: E402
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
                    "notes": "Primary treaty instrument confirming the 1787/1805 surrender; includes </script> safety test.",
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
        "The Oak Ridges Moraine forms the hydrological spine [SRC-GEO-001].\n\n"
        "## Treaty Settlement\n\n"
        "The 2010 settlement totalled \\$145 million [SRC-TRT-001].\n",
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
            self.assertEqual(report["doc_citations_checked"], 2)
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
            self.assertEqual(manifest["counts"]["places"], 2)
            self.assertEqual(manifest["counts"]["doc_chapters"], 1)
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
            conn = sqlite3.connect(str(out_db))
            try:
                hits = conn.execute(
                    "SELECT doc_type, doc_id FROM fts_documents WHERE fts_documents MATCH '\"Brule\"'"
                ).fetchall()
                self.assertTrue(any(h[1] == "ENT-CON-001" for h in hits))
            finally:
                conn.close()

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

            # Verify </script> inside source notes was safely escaped
            self.assertIn(r"<\/script>", content)
            self.assertEqual(content.count("</script>"), 1)

            # Verify core interactive sections & SVG map exist
            for marker in (
                'id="corridor-svg"',
                'id="panel-timeline"',
                'id="panel-treaties"',
                'id="panel-archaeology"',
                'id="panel-demographics"',
                'id="panel-disputes"',
                'id="panel-chapters"',
                'id="panel-bibliography"',
                'id="global-search"',
                "Oak Ridges Moraine",
                "Mantle Site",
                "cite-chip",
                "$145 million",
            ):
                self.assertIn(marker, content, f"Missing expected site marker: {marker}")


if __name__ == "__main__":
    unittest.main()
