#!/usr/bin/env python3
"""Generate the standalone, offline, zero-CDN GENGTA HTML explorer at dist/site/index.html.

Stdlib-only (Python 3.13+). Zero external dependencies, zero CDN assets.
"""

from __future__ import annotations

import argparse
import html
import json
import re
import sys
from pathlib import Path
from typing import Any

# Allow importing build_db whether invoked as a script or module
_SCRIPTS_DIR = Path(__file__).resolve().parent
if str(_SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS_DIR))

from build_db import load_corpus  # noqa: E402

SRC_CITE_INLINE_RE = re.compile(r"\[([^\]]*SRC-[A-Z]{2,4}-\d{3}[^\]]*)\]")
SRC_ID_FIND_RE = re.compile(r"SRC-[A-Z]{2,4}-\d{3}")
INLINE_CODE_RE = re.compile(r"(`+)(?!`)(.*?)(?<!`)\1(?!`)")
FENCE_OPEN_RE = re.compile(r"^\s{0,3}(`{3,}|~{3,})")
TABLE_SEP_RE = re.compile(r"^\s*\|?[\s:-]+\|[\s|:-]*$")


def _format_emphasis(text: str) -> str:
    """Format **bold** (including nested *italic*) and *italic* on already-escaped text."""
    text = re.sub(r"\*\*((?:[^*]|\*(?!\*))+?)\*\*", r"<strong>\1</strong>", text)
    text = re.sub(r"(?<!\*)\*([^*]+)\*(?!\*)", r"<em>\1</em>", text)
    return text


def _render_inline_md(text: str) -> str:
    """Render inline Markdown (code, links, [SRC-...] with locators, bold, italic, escaped $) safely."""
    stashed: list[str] = []

    def _stash(html_fragment: str) -> str:
        idx = len(stashed)
        stashed.append(html_fragment)
        return f"\x00TOK{idx}\x00"

    # 1. Preserve inline code spans (supporting `, ``, ```) before any escaping or replacement
    def _stash_code(match: re.Match[str]) -> str:
        code_inner = match.group(2)
        if len(code_inner) >= 2 and code_inner.startswith(" ") and code_inner.endswith(" ") and code_inner.strip():
            code_inner = code_inner[1:-1]
        return _stash(f"<code>{html.escape(code_inner)}</code>")

    work = INLINE_CODE_RE.sub(_stash_code, text)

    # 2. Unescape Markdown currency escape \$ -> $ for display, then HTML-escape
    work = work.replace(r"\$", "$")
    work = html.escape(work)

    # 3. Stash Markdown links [label](href) BEFORE bold/italic, validating scheme strictly
    def _link_repl(match: re.Match[str]) -> str:
        label = _format_emphasis(match.group(1))
        href = match.group(2).strip()
        if re.match(r"^(https?://|#)", href, re.IGNORECASE):
            return _stash(f'<a href="{href}" target="_blank" rel="noopener noreferrer">{label}</a>')
        return label

    work = re.sub(r"\[([^\]]+)\]\(([^)]+)\)", _link_repl, work)

    # 4. Interactive [SRC-...] badges, preserving page/section locators like [SRC-UPC-003, pp. 42-45]
    def _cite_badge(match: re.Match[str]) -> str:
        inner = match.group(1)
        if not SRC_ID_FIND_RE.search(inner):
            return match.group(0)
        rendered_inner = SRC_ID_FIND_RE.sub(
            lambda m: (
                f'<button type="button" class="cite-chip" data-src="{m.group(0)}" '
                f'title="Inspect {m.group(0)}">{m.group(0)}</button>'
            ),
            inner,
        )
        # Check if anything besides IDs, whitespace, semicolons, and commas exists (e.g. ", pp. 42-45")
        residual = SRC_ID_FIND_RE.sub("", inner).strip(" ,;")
        if residual:
            return _stash(f'<span class="cite-group">[{rendered_inner}]</span>')
        # Pure ID list: render clean chip group
        ids = SRC_ID_FIND_RE.findall(inner)
        chips = "".join(
            f'<button type="button" class="cite-chip" data-src="{sid}" title="Inspect {sid}">{sid}</button>'
            for sid in ids
        )
        return _stash(f'<span class="cite-group">{chips}</span>')

    work = SRC_CITE_INLINE_RE.sub(_cite_badge, work)

    # 5. Bold (including nested italic) and italic
    work = _format_emphasis(work)

    # 6. Restore stashed tokens (in reverse order in case of nesting)
    for idx in range(len(stashed) - 1, -1, -1):
        work = work.replace(f"\x00TOK{idx}\x00", stashed[idx])
    return work


def _starts_table(lines: list[str], idx: int) -> bool:
    return (
        idx + 1 < len(lines)
        and "|" in lines[idx]
        and bool(TABLE_SEP_RE.match(lines[idx + 1]))
    )


def render_markdown_to_html(md_text: str) -> str:
    """Convert GENGTA narrative Markdown into clean, safe HTML without external libraries."""
    lines = md_text.splitlines()
    out: list[str] = []
    i = 0
    n = len(lines)

    while i < n:
        line = lines[i]
        stripped = line.strip()

        if not stripped:
            i += 1
            continue

        # Fenced code block (CommonMark 3+ backticks or tildes)
        fm = FENCE_OPEN_RE.match(line)
        if fm:
            run = fm.group(1)
            fchar, flen = run[0], len(run)
            i += 1
            code_lines: list[str] = []
            while i < n:
                close_m = FENCE_OPEN_RE.match(lines[i])
                if (
                    close_m
                    and close_m.group(1)[0] == fchar
                    and len(close_m.group(1)) >= flen
                    and lines[i][close_m.end() :].strip() == ""
                ):
                    i += 1
                    break
                code_lines.append(lines[i])
                i += 1
            out.append(f"<pre><code>{html.escape(chr(10).join(code_lines))}</code></pre>")
            continue

        # Horizontal rule
        if re.match(r"^(\*{3,}|-{3,}|_{3,})$", stripped):
            out.append("<hr />")
            i += 1
            continue

        # Headings
        hm = re.match(r"^(#{1,6})\s+(.*)$", line)
        if hm:
            lvl = min(len(hm.group(1)), 5)
            out.append(f"<h{lvl}>{_render_inline_md(hm.group(2).strip())}</h{lvl}>")
            i += 1
            continue

        # Blockquote
        if stripped.startswith(">"):
            bq_lines: list[str] = []
            while i < n and lines[i].strip().startswith(">"):
                bq_lines.append(re.sub(r"^\s*>\s?", "", lines[i]))
                i += 1
            out.append(f"<blockquote><p>{_render_inline_md(' '.join(bq_lines))}</p></blockquote>")
            continue

        # Markdown Table
        if _starts_table(lines, i):
            def _split_row(row_str: str) -> list[str]:
                s = row_str.strip()
                if s.startswith("|"):
                    s = s[1:]
                if s.endswith("|"):
                    s = s[:-1]
                return [c.strip() for c in s.split("|")]

            headers = _split_row(lines[i])
            i += 2
            body_rows: list[list[str]] = []
            while i < n and "|" in lines[i] and lines[i].strip():
                body_rows.append(_split_row(lines[i]))
                i += 1
            th_html = "".join(f"<th>{_render_inline_md(h)}</th>" for h in headers)
            tr_html = "".join(
                "<tr>" + "".join(f"<td>{_render_inline_md(c)}</td>" for c in row) + "</tr>"
                for row in body_rows
            )
            out.append(
                f'<div class="table-wrap" tabindex="0" role="region" aria-label="Scrollable table">'
                f'<table class="md-table"><thead><tr>{th_html}</tr></thead>'
                f"<tbody>{tr_html}</tbody></table></div>"
            )
            continue

        # Unordered list
        if re.match(r"^\s*[-*+]\s+", line):
            items: list[str] = []
            while i < n and re.match(r"^\s*[-*+]\s+", lines[i]):
                item_text = re.sub(r"^\s*[-*+]\s+", "", lines[i]).strip()
                items.append(f"<li>{_render_inline_md(item_text)}</li>")
                i += 1
            out.append("<ul>" + "".join(items) + "</ul>")
            continue

        # Ordered list
        if re.match(r"^\s*\d+\.\s+", line):
            items = []
            while i < n and re.match(r"^\s*\d+\.\s+", lines[i]):
                item_text = re.sub(r"^\s*\d+\.\s+", "", lines[i]).strip()
                items.append(f"<li>{_render_inline_md(item_text)}</li>")
                i += 1
            out.append("<ol>" + "".join(items) + "</ol>")
            continue

        # Paragraph (stops cleanly before headings, fences, lists, blockquotes, HRs, or tables)
        para_lines: list[str] = []
        while (
            i < n
            and lines[i].strip()
            and not re.match(r"^(#{1,6}\s|\s*[-*+]\s|\s*\d+\.\s|\s*>)", lines[i])
            and not FENCE_OPEN_RE.match(lines[i])
            and not re.match(r"^(\*{3,}|-{3,}|_{3,})$", lines[i].strip())
            and not _starts_table(lines, i)
        ):
            para_lines.append(lines[i].strip())
            i += 1
        out.append(f"<p>{_render_inline_md(' '.join(para_lines))}</p>")

    return "\n".join(out)


def _safe_embed_json(obj: Any) -> str:
    """Serialize JSON safely for embedding inside an HTML <script> block."""
    raw = json.dumps(obj, ensure_ascii=False, separators=(",", ":"), allow_nan=False)
    return (
        raw.replace("&", "\\u0026")
        .replace("<", "\\u003c")
        .replace(">", "\\u003e")
        .replace("\u2028", "\\u2028")
        .replace("\u2029", "\\u2029")
    )


def _strip_internal(records: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return [{k: v for k, v in r.items() if not k.startswith("_")} for r in records]


def _prepare_site_payload(corpus: dict[str, Any]) -> dict[str, Any]:
    docs_rendered = []
    for doc in corpus["docs"]:
        docs_rendered.append(
            {
                "slug": doc["slug"],
                "rel_path": doc["rel_path"],
                "category": doc["category"],
                "title": doc["title"],
                "word_count": doc["word_count"],
                "source_ids": doc["source_ids"],
                "html": render_markdown_to_html(doc["content_md"]),
                "sections": [
                    {
                        "heading": s["heading"],
                        "order": s["order"],
                        "excerpt": re.sub(r"\s+", " ", s["content_md"])[:320],
                        "search_text": s["heading"] + " " + s["content_md"],
                    }
                    for s in doc["sections"]
                ],
            }
        )

    return {
        "manifest": corpus["manifest"],
        "sources": _strip_internal(corpus["data"]["sources"]),
        "events": _strip_internal(corpus["data"]["timeline"]),
        "places": _strip_internal(corpus["data"]["places"]),
        "treaties": _strip_internal(corpus["data"]["treaties"]),
        "archaeology": _strip_internal(corpus["data"]["archaeology"]),
        "entities": _strip_internal(corpus["data"]["entities"]),
        "demographics": _strip_internal(corpus["data"]["demographics"]),
        "disputes": _strip_internal(corpus["data"]["disputes"]),
        "docs": docs_rendered,
    }


HTML_TEMPLATE = r"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0" />
<title>GENGTA — Lake Ontario to Lake Simcoe Historical Atlas & Knowledge Base</title>
<style>
:root {
  --bg: #f6f4ef;
  --surface: #ffffff;
  --surface-alt: #f0ece3;
  --ink: #1a2430;
  --ink-muted: #52606d;
  --border: #d9d3c7;
  --accent: #1d4e6b;
  --accent-light: #e7f0f5;
  --accent-2: #3c6e47;
  --accent-warn: #9c4a1a;
  --accent-danger: #9b2226;
  --water: #cfe5f2;
  --water-stroke: #5f95b8;
  --moraine: #d9dfc8;
  --moraine-stroke: #7a8d5b;
  --radius: 10px;
  --shadow: 0 2px 10px rgba(26, 36, 48, 0.06);
  --font-sans: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, "Helvetica Neue", Arial, sans-serif;
  --font-serif: Georgia, "Times New Roman", Cambria, serif;
  --font-mono: ui-monospace, SFMono-Regular, Consolas, "Liberation Mono", Menlo, monospace;
}
* { box-sizing: border-box; }
body {
  margin: 0;
  font-family: var(--font-sans);
  color: var(--ink);
  background: var(--bg);
  line-height: 1.55;
}
header.topbar {
  background: linear-gradient(135deg, #13293d 0%, #1d4e6b 65%, #245f59 100%);
  color: #f8fafc;
  padding: 18px 24px 14px;
  border-bottom: 3px solid #c9a96e;
  position: sticky;
  top: 0;
  z-index: 40;
  box-shadow: 0 3px 12px rgba(0,0,0,0.14);
}
.topbar-row {
  max-width: 1440px;
  margin: 0 auto;
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 14px;
}
.brand h1 {
  margin: 0;
  font-family: var(--font-serif);
  font-size: 1.45rem;
  letter-spacing: 0.03em;
}
.brand p {
  margin: 2px 0 0;
  font-size: 0.85rem;
  color: #cbd9e6;
}
.search-box {
  flex: 1 1 320px;
  max-width: 480px;
  position: relative;
}
.search-box input {
  width: 100%;
  padding: 9px 38px 9px 14px;
  border-radius: 999px;
  border: 1px solid rgba(255,255,255,0.28);
  background: rgba(255,255,255,0.14);
  color: #ffffff;
  font-size: 0.92rem;
  outline: none;
}
.search-box input::placeholder { color: #d7e5f0; }
.search-box input:focus {
  background: #ffffff;
  color: var(--ink);
  border-color: #c9a96e;
}
.search-box input:focus::placeholder { color: #7c8a97; }
.search-kbd {
  position: absolute;
  right: 12px;
  top: 50%;
  transform: translateY(-50%);
  font-family: var(--font-mono);
  font-size: 0.72rem;
  padding: 1px 6px;
  border-radius: 4px;
  background: rgba(255,255,255,0.2);
  color: #e9f2f8;
  pointer-events: none;
}
nav.tabs {
  max-width: 1440px;
  margin: 12px auto 0;
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
}
nav.tabs button {
  background: rgba(255,255,255,0.11);
  color: #e8f1f8;
  border: 1px solid rgba(255,255,255,0.18);
  padding: 6px 12px;
  border-radius: 6px;
  font-size: 0.84rem;
  font-weight: 500;
  cursor: pointer;
  transition: background 0.15s, color 0.15s;
}
nav.tabs button:hover { background: rgba(255,255,255,0.22); }
nav.tabs button.active {
  background: #f6f4ef;
  color: #13293d;
  border-color: #f6f4ef;
  font-weight: 700;
}
main {
  max-width: 1440px;
  width: 100%;
  min-width: 0;
  margin: 22px auto 48px;
  padding: 0 20px;
}
section.panel { display: none; min-width: 0; max-width: 100%; }
section.panel.active { display: block; }
.card {
  background: var(--surface);
  border: 1px solid var(--border);
  border-radius: var(--radius);
  padding: 18px 20px;
  box-shadow: var(--shadow);
  margin-bottom: 18px;
  min-width: 0;
  max-width: 100%;
}
.card h2, .card h3 {
  margin-top: 0;
  font-family: var(--font-serif);
  color: #13293d;
}
.kpi-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(150px, 1fr));
  gap: 12px;
  margin-bottom: 18px;
}
.kpi {
  background: var(--surface);
  border: 1px solid var(--border);
  border-top: 3px solid var(--accent);
  border-radius: var(--radius);
  padding: 14px 16px;
  box-shadow: var(--shadow);
  cursor: pointer;
  transition: transform 0.12s;
}
.kpi:hover { transform: translateY(-2px); }
.kpi-val {
  font-size: 1.7rem;
  font-weight: 700;
  color: #13293d;
  line-height: 1.15;
}
.kpi-lbl {
  font-size: 0.78rem;
  text-transform: uppercase;
  letter-spacing: 0.05em;
  color: var(--ink-muted);
  margin-top: 4px;
}
.two-col {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(min(340px, 100%), 1fr));
  gap: 18px;
}
.two-col > * { min-width: 0; max-width: 100%; }
.bar-row {
  display: grid;
  grid-template-columns: 165px 1fr 44px;
  align-items: center;
  gap: 10px;
  margin-bottom: 8px;
  font-size: 0.86rem;
}
.bar-track {
  background: var(--surface-alt);
  border-radius: 999px;
  height: 11px;
  overflow: hidden;
}
.bar-fill {
  background: var(--accent);
  height: 100%;
  border-radius: 999px;
}
.filters {
  display: flex;
  flex-wrap: wrap;
  gap: 10px;
  align-items: center;
  margin-bottom: 16px;
  padding: 12px 14px;
  background: var(--surface-alt);
  border: 1px solid var(--border);
  border-radius: var(--radius);
}
.filters label {
  font-size: 0.8rem;
  font-weight: 600;
  color: var(--ink-muted);
  display: flex;
  flex-direction: column;
  gap: 3px;
  min-width: 0;
  max-width: 100%;
}
.filters select, .filters input[type="text"], .filters input[type="number"] {
  padding: 6px 9px;
  border: 1px solid var(--border);
  border-radius: 6px;
  background: #ffffff;
  color: var(--ink);
  font-size: 0.86rem;
  max-width: 100%;
}
.btn {
  padding: 6px 12px;
  border-radius: 6px;
  border: 1px solid var(--border);
  background: #ffffff;
  color: var(--ink);
  font-size: 0.84rem;
  cursor: pointer;
}
.btn:hover { background: var(--accent-light); border-color: var(--accent); }
.btn.active { background: var(--accent); color: #fff; border-color: var(--accent); }
.pill {
  display: inline-block;
  font-size: 0.74rem;
  font-weight: 600;
  padding: 2px 8px;
  border-radius: 999px;
  background: var(--accent-light);
  color: var(--accent);
  margin: 2px 4px 2px 0;
}
.pill.era-deep_time { background: #e8e2f4; color: #4a2e7b; }
.pill.era-pre_contact { background: #dff1e5; color: #1e5c35; }
.pill.era-contact_fur_trade { background: #fbe9d7; color: #8c450d; }
.pill.era-upper_canada { background: #fce2e2; color: #8a2020; }
.pill.era-industrial_rail { background: #e2ecf6; color: #1d4e6b; }
.pill.era-modern_corridor { background: #e3f0ee; color: #145b57; }
.pill.conf-verified { background: #dff1e5; color: #1e5c35; }
.pill.conf-scholarly_consensus { background: #e2ecf6; color: #1d4e6b; }
.pill.conf-contested { background: #fbe9d7; color: #8c450d; }
.pill.conf-estimated { background: #eceae4; color: #52606d; }
.cite-chip {
  font-family: var(--font-mono);
  font-size: 0.72rem;
  padding: 1px 6px;
  margin: 1px 3px 1px 0;
  border-radius: 4px;
  border: 1px solid #b8cbd8;
  background: #eff6fa;
  color: #16425b;
  cursor: pointer;
}
.cite-chip:hover { background: #1d4e6b; color: #ffffff; border-color: #1d4e6b; }

/* Map layout */
.map-layout {
  display: grid;
  grid-template-columns: minmax(0, 1.55fr) minmax(300px, 0.85fr);
  gap: 18px;
  align-items: start;
}
.map-layout > * { min-width: 0; max-width: 100%; }
@media (max-width: 980px) {
  .map-layout { grid-template-columns: minmax(0, 1fr); }
}
.map-stage {
  background: #f3f6f2;
  border: 1px solid var(--border);
  border-radius: var(--radius);
  overflow: hidden;
  position: relative;
}
#corridor-svg {
  width: 100%;
  height: auto;
  display: block;
}
.map-tooltip {
  position: absolute;
  pointer-events: none;
  background: rgba(19, 41, 61, 0.94);
  color: #ffffff;
  font-size: 0.78rem;
  padding: 6px 10px;
  border-radius: 6px;
  display: none;
  z-index: 10;
  max-width: 240px;
  box-shadow: 0 3px 10px rgba(0,0,0,0.22);
}
.legend-pills {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
  margin-top: 10px;
}
.legend-pill {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 4px 9px;
  border-radius: 999px;
  border: 1px solid var(--border);
  background: #ffffff;
  font-size: 0.76rem;
  cursor: pointer;
}
.legend-pill.off { opacity: 0.4; text-decoration: line-through; }
.legend-dot {
  width: 10px;
  height: 10px;
  border-radius: 50%;
  display: inline-block;
}

/* Timeline cards */
.event-card {
  border-left: 4px solid var(--accent);
  background: var(--surface);
  border-top: 1px solid var(--border);
  border-right: 1px solid var(--border);
  border-bottom: 1px solid var(--border);
  border-radius: 0 var(--radius) var(--radius) 0;
  padding: 14px 18px;
  margin-bottom: 12px;
  box-shadow: var(--shadow);
}
.event-head {
  display: flex;
  flex-wrap: wrap;
  justify-content: space-between;
  gap: 8px;
  align-items: baseline;
}
.event-date {
  font-family: var(--font-mono);
  font-size: 0.86rem;
  font-weight: 700;
  color: var(--accent);
}
.event-title {
  margin: 4px 0 6px;
  font-family: var(--font-serif);
  font-size: 1.08rem;
}
.muted { color: var(--ink-muted); font-size: 0.88rem; }

/* Tables */
.table-wrap {
  display: block;
  width: 100%;
  max-width: 100%;
  overflow-x: auto;
  -webkit-overflow-scrolling: touch;
  margin: 14px 0;
}
table.data-table, table.md-table {
  width: 100%;
  border-collapse: collapse;
  font-size: 0.87rem;
}
table.data-table th, table.data-table td,
table.md-table th, table.md-table td {
  text-align: left;
  padding: 9px 10px;
  border-bottom: 1px solid var(--border);
  vertical-align: top;
}
table.data-table th, table.md-table th {
  background: var(--surface-alt);
  font-weight: 700;
  color: #13293d;
  white-space: nowrap;
}
table.data-table tbody tr:hover { background: #faf8f4; }

/* Ethics banner */
.notice-banner {
  background: #fdf6ec;
  border: 1px solid #e5c494;
  border-left: 4px solid var(--accent-warn);
  border-radius: var(--radius);
  padding: 12px 16px;
  margin-bottom: 16px;
  font-size: 0.88rem;
}

/* Disputes */
.position-box {
  background: var(--surface-alt);
  border-left: 3px solid var(--accent);
  padding: 10px 14px;
  border-radius: 0 6px 6px 0;
  margin: 8px 0;
}
.consensus-box {
  background: #eef6f0;
  border-left: 3px solid var(--accent-2);
  padding: 10px 14px;
  border-radius: 0 6px 6px 0;
  margin: 10px 0;
}

/* Chapters layout */
.chapters-layout {
  display: grid;
  grid-template-columns: 280px minmax(0, 1fr);
  gap: 18px;
  align-items: start;
}
.chapters-layout > * {
  min-width: 0;
  max-width: 100%;
}
@media (max-width: 860px) {
  .chapters-layout { grid-template-columns: minmax(0, 1fr); }
}
.chapter-list button {
  display: block;
  width: 100%;
  text-align: left;
  padding: 10px 12px;
  margin-bottom: 6px;
  border: 1px solid var(--border);
  border-radius: 8px;
  background: #ffffff;
  cursor: pointer;
}
.chapter-list button.active {
  background: var(--accent-light);
  border-color: var(--accent);
  font-weight: 700;
}
.chapter-prose {
  font-family: var(--font-serif);
  font-size: 1.01rem;
  line-height: 1.7;
  min-width: 0;
  max-width: 100%;
  overflow-wrap: break-word;
}
.chapter-body {
  min-width: 0;
  max-width: 100%;
}
.chapter-prose h1, .chapter-prose h2, .chapter-prose h3 {
  font-family: var(--font-serif);
  color: #13293d;
  margin-top: 1.4em;
}
.chapter-prose code, .chapter-prose a {
  overflow-wrap: anywhere;
}
.chapter-prose blockquote {
  margin: 12px 0;
  padding: 8px 16px;
  border-left: 3px solid #c9a96e;
  background: var(--surface-alt);
}
.chapter-prose pre {
  background: #1a2430;
  color: #f1f5f9;
  padding: 12px;
  border-radius: 8px;
  max-width: 100%;
  overflow-x: auto;
  font-family: var(--font-mono);
  font-size: 0.85rem;
}
.chapter-prose pre code {
  overflow-wrap: normal;
}

/* Demographics chips */
.jur-chips {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
  margin-bottom: 12px;
}
.jur-chip {
  padding: 4px 10px;
  border-radius: 999px;
  border: 1px solid var(--border);
  background: #ffffff;
  font-size: 0.8rem;
  cursor: pointer;
}
.jur-chip.selected {
  color: #ffffff;
  border-color: transparent;
}

/* Modal for source & entity inspection */
dialog#src-modal, dialog#entity-modal {
  max-width: 720px;
  width: 92vw;
  max-height: 86vh;
  overflow-y: auto;
  border: 1px solid var(--border);
  border-radius: var(--radius);
  padding: 20px 24px;
  box-shadow: 0 12px 36px rgba(0,0,0,0.28);
}
dialog#src-modal::backdrop, dialog#entity-modal::backdrop { background: rgba(19, 41, 61, 0.55); }
.modal-head {
  display: flex;
  justify-content: space-between;
  align-items: start;
  gap: 12px;
}
.cite-export-bar {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  align-items: center;
  margin-top: 12px;
  padding-top: 12px;
  border-top: 1px solid var(--border);
}
.cite-preview {
  margin: 10px 0 0;
  padding: 10px 12px;
  background: var(--surface-alt);
  border: 1px solid var(--border);
  border-radius: 6px;
  font-family: var(--font-mono);
  font-size: 0.78rem;
  white-space: pre-wrap;
  word-break: break-word;
  display: none;
}
.dossier-event {
  border-left: 3px solid var(--accent);
  background: var(--surface-alt);
  padding: 8px 11px;
  border-radius: 0 6px 6px 0;
  margin: 8px 0;
  font-size: 0.86rem;
}
.map-zoom-bar {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  margin-top: 14px;
}
.map-zoom-bar span {
  font-family: var(--font-mono);
  font-size: 0.78rem;
  min-width: 38px;
  text-align: center;
  color: var(--ink-muted);
}
.chapter-group-lbl {
  font-size: 0.74rem;
  font-weight: 700;
  text-transform: uppercase;
  letter-spacing: 0.06em;
  color: var(--ink-muted);
  margin: 10px 0 6px;
}
.entity-card-clickable {
  cursor: pointer;
  transition: border-color 0.14s, transform 0.12s;
}
.entity-card-clickable:hover {
  border-color: var(--accent);
  transform: translateY(-1px);
}
.empty-state {
  padding: 28px;
  text-align: center;
  color: var(--ink-muted);
  background: var(--surface-alt);
  border-radius: var(--radius);
}
footer {
  max-width: 1440px;
  margin: 24px auto;
  padding: 16px 20px;
  border-top: 1px solid var(--border);
  color: var(--ink-muted);
  font-size: 0.8rem;
  display: flex;
  flex-wrap: wrap;
  justify-content: space-between;
  gap: 10px;
}
</style>
</head>
<body>
<header class="topbar">
  <div class="topbar-row">
    <div class="brand">
      <h1>GENGTA Corridor Atlas &amp; Historical Knowledge Base</h1>
      <p>Lake Ontario to Lake Simcoe &bull; Deep Time (~1.1 Ga) to 2026 &bull; Offline Source-Cited Edition</p>
    </div>
    <div class="search-box">
      <input id="global-search" type="search" placeholder="Instant search across events, places, treaties, archaeology, chapters, sources..." autocomplete="off" />
      <span class="search-kbd">/</span>
    </div>
  </div>
  <nav class="tabs" id="nav-tabs" role="tablist">
    <button class="active" data-tab="overview">Overview</button>
    <button data-tab="map">Corridor Map</button>
    <button data-tab="timeline">Timeline</button>
    <button data-tab="treaties">Treaties &amp; Claims</button>
    <button data-tab="archaeology">Archaeology</button>
    <button data-tab="demographics">Demographics</button>
    <button data-tab="disputes">Historiography &amp; Myths</button>
    <button data-tab="entities">Entities</button>
    <button data-tab="chapters">Era Volumes &amp; Gazetteers</button>
    <button data-tab="themes">Thematic Monographs</button>
    <button data-tab="bibliography">Bibliography</button>
    <button data-tab="search" id="search-tab-btn" style="display:none;">Search Results</button>
  </nav>
</header>

<main>
  <!-- OVERVIEW -->
  <section id="panel-overview" class="panel active">
    <div class="kpi-grid" id="kpi-grid"></div>
    <div class="two-col">
      <div class="card">
        <h2>The Lake Ontario&ndash;Lake Simcoe Corridor</h2>
        <p>
          Bounded between <strong>43.40&deg; N</strong> and <strong>44.75&deg; N</strong> latitude and
          <strong>80.20&deg; W</strong> to <strong>78.50&deg; W</strong> longitude, this land bridge links
          the Lower Great Lakes with Lake Simcoe and Georgian Bay across the <strong>Oak Ridges Moraine</strong>.
          From Grenville basement tectonics and Lake Iroquois shorelines to Ancestral Wendat villages,
          the Humber&ndash;Holland Carrying-Place Trail, Haudenosaunee and Anishinaabe stewardship, Crown treaties,
          Yonge Street, the Northern Railway, and modern transit and Greenbelt governance, every record in GENGTA
          is verified against structured citations.
        </p>
        <p class="muted" id="provenance-line"></p>
      </div>
      <div class="card">
        <h2>Events by Historical Era</h2>
        <div id="era-bars"></div>
      </div>
    </div>
    <div class="two-col">
      <div class="card">
        <h2>Source Evidentiary Tiers</h2>
        <div id="tier-bars"></div>
      </div>
      <div class="card">
        <h2>Corridor Place Types</h2>
        <div id="placetype-bars"></div>
      </div>
    </div>
  </section>

  <!-- INTERACTIVE SVG CORRIDOR MAP v2 -->
  <section id="panel-map" class="panel">
    <div class="card">
      <div class="filters">
        <label>Filter Places
          <input type="text" id="map-search" placeholder="Name, alternate name, watershed..." />
        </label>
        <label>Watershed
          <select id="map-watershed"><option value="">All Watersheds</option></select>
        </label>
        <div class="map-zoom-bar" aria-label="Map zoom controls">
          <button type="button" class="btn" id="map-zoom-in" title="Zoom in">+</button>
          <span id="map-zoom-readout">1.0&times;</span>
          <button type="button" class="btn" id="map-zoom-out" title="Zoom out">&minus;</button>
          <button type="button" class="btn" id="map-zoom-reset" title="Reset pan and zoom">Reset</button>
        </div>
        <button type="button" class="btn" id="map-reset-types" style="margin-top:14px;">All Types</button>
      </div>
      <div class="filters" style="padding:8px 14px;gap:12px;">
        <strong style="font-size:0.78rem;color:var(--ink-muted);text-transform:uppercase;letter-spacing:0.04em;">Layers:</strong>
        <label style="flex-direction:row;align-items:center;gap:5px;"><input type="checkbox" id="layer-moraine" checked /> Oak Ridges Moraine</label>
        <label style="flex-direction:row;align-items:center;gap:5px;"><input type="checkbox" id="layer-iroquois" checked /> Lake Iroquois Shoreline</label>
        <label style="flex-direction:row;align-items:center;gap:5px;"><input type="checkbox" id="layer-escarpment" checked /> Niagara Escarpment</label>
        <label style="flex-direction:row;align-items:center;gap:5px;"><input type="checkbox" id="layer-rivers" checked /> Rivers</label>
        <label style="flex-direction:row;align-items:center;gap:5px;"><input type="checkbox" id="layer-trails" checked /> Carrying-Place Trails</label>
        <label style="flex-direction:row;align-items:center;gap:5px;"><input type="checkbox" id="layer-yonge" checked /> Yonge Street</label>
        <label style="flex-direction:row;align-items:center;gap:5px;"><input type="checkbox" id="layer-rail1853" checked /> 1853 Northern Railway</label>
        <label style="flex-direction:row;align-items:center;gap:5px;"><input type="checkbox" id="layer-highways" checked /> Hwys 400/401/404/407</label>
        <label style="flex-direction:row;align-items:center;gap:5px;"><input type="checkbox" id="layer-labels" /> Place Labels</label>
      </div>
      <div class="map-layout">
        <div>
          <div class="map-stage" id="map-stage">
            <svg id="corridor-svg" viewBox="0 0 720 770" style="cursor:grab;" role="img" aria-label="Interactive Geographic Map of the Lake Ontario to Lake Simcoe Corridor"></svg>
            <div class="map-tooltip" id="map-tooltip"></div>
          </div>
          <div class="legend-pills" id="map-legend"></div>
        </div>
        <div class="card" style="margin-bottom:0;max-height:790px;overflow-y:auto;" id="place-inspector">
          <h3>Place Dossier</h3>
          <p class="muted">Drag to pan and use +/&minus;/scroll to zoom. Click any marker on the corridor map to open its full Place Dossier with coordinates, watershed, jurisdictions, linked timeline events across all eras, and citations.</p>
          <p class="muted" id="map-count-summary"></p>
        </div>
      </div>
    </div>
  </section>

  <!-- TIMELINE -->
  <section id="panel-timeline" class="panel">
    <div class="filters">
      <label>Era
        <select id="tl-era"><option value="">All Eras</option></select>
      </label>
      <label>Theme
        <select id="tl-theme"><option value="">All Themes</option></select>
      </label>
      <label>Confidence
        <select id="tl-conf"><option value="">All Levels</option></select>
      </label>
      <label>From Year
        <input type="number" id="tl-from" placeholder="e.g. 1780" style="width:110px;" />
      </label>
      <label>To Year
        <input type="number" id="tl-to" placeholder="e.g. 2026" style="width:110px;" />
      </label>
      <label>Order
        <select id="tl-order">
          <option value="asc">Oldest First</option>
          <option value="desc">Newest First</option>
        </select>
      </label>
      <label>Keyword
        <input type="text" id="tl-text" placeholder="Filter events..." />
      </label>
    </div>
    <p class="muted" id="tl-count"></p>
    <div id="tl-list"></div>
  </section>

  <!-- TREATIES -->
  <section id="panel-treaties" class="panel">
    <div class="filters">
      <label>Status
        <select id="trt-status"><option value="">All Statuses</option></select>
      </label>
      <label>Filter
        <input type="text" id="trt-text" placeholder="Treaty name, nation, scope..." />
      </label>
    </div>
    <div class="card">
      <h2>Treaties, Covenants, Proclamations &amp; Land Claims</h2>
      <div class="table-wrap">
        <table class="data-table" id="trt-table">
          <thead>
            <tr>
              <th>ID &amp; Date</th>
              <th>Treaty / Instrument</th>
              <th>Parties</th>
              <th>Geographic Scope &amp; Area</th>
              <th>Terms, Disputes &amp; Settlements</th>
              <th>Status &amp; Sources</th>
            </tr>
          </thead>
          <tbody></tbody>
        </table>
      </div>
    </div>
  </section>

  <!-- ARCHAEOLOGY -->
  <section id="panel-archaeology" class="panel">
    <div class="notice-banner">
      <strong>Archaeological Site Protection Ethics:</strong> Precise latitude and longitude coordinates are
      intentionally omitted from all archaeological records to protect ancestral Indigenous villages, ossuaries,
      and heritage deposits from disturbance. Locations are reported only at the watershed and general municipal level.
    </div>
    <div class="filters">
      <label>Period
        <select id="arc-period"><option value="">All Periods</option></select>
      </label>
      <label>Watershed
        <select id="arc-watershed"><option value="">All Watersheds</option></select>
      </label>
      <label>Keyword
        <input type="text" id="arc-text" placeholder="Site name, Borden #, findings..." />
      </label>
    </div>
    <p class="muted" id="arc-count"></p>
    <div id="arc-list"></div>
  </section>

  <!-- DEMOGRAPHICS -->
  <section id="panel-demographics" class="panel">
    <div class="card">
      <h2>Corridor Population Trajectories</h2>
      <div class="filters">
        <label>Source Type
          <select id="dem-type"><option value="">All Source Types</option></select>
        </label>
        <label>Scale
          <select id="dem-scale">
            <option value="linear">Linear Scale</option>
            <option value="log">Logarithmic Scale</option>
          </select>
        </label>
        <label>Filter Jurisdiction
          <input type="text" id="dem-text" placeholder="Toronto, York, Simcoe..." />
        </label>
      </div>
      <div class="jur-chips" id="dem-chips"></div>
      <div id="dem-legend" class="legend-pills" style="margin:0 0 10px;"></div>
      <div class="map-stage" style="background:#ffffff;padding:8px;">
        <svg id="dem-svg" viewBox="0 0 880 340" style="width:100%;height:auto;display:block;"></svg>
      </div>
    </div>
    <div class="card">
      <h3>Census &amp; Historical Population Records</h3>
      <div class="table-wrap">
        <table class="data-table" id="dem-table">
          <thead>
            <tr>
              <th>ID</th>
              <th>Jurisdiction</th>
              <th>Year</th>
              <th>Population</th>
              <th>Source Type</th>
              <th>Boundary Note</th>
              <th>Sources</th>
            </tr>
          </thead>
          <tbody></tbody>
        </table>
      </div>
    </div>
  </section>

  <!-- DISPUTES & MYTHS -->
  <section id="panel-disputes" class="panel">
    <div class="filters">
      <label>Category
        <select id="dsp-cat"><option value="">All Categories</option></select>
      </label>
      <label>Keyword
        <input type="text" id="dsp-text" placeholder="Etymology, myth, treaty, chronology..." />
      </label>
    </div>
    <p class="muted" id="dsp-count"></p>
    <div id="dsp-list"></div>
  </section>

  <!-- ENTITIES -->
  <section id="panel-entities" class="panel">
    <div class="filters">
      <label>Entity Type
        <select id="ent-type"><option value="">All Types</option></select>
      </label>
      <label>Keyword
        <input type="text" id="ent-text" placeholder="Person, nation, railway, municipality..." />
      </label>
    </div>
    <p class="muted" id="ent-count"></p>
    <div id="ent-list"></div>
  </section>

  <!-- ERA VOLUMES & GAZETTEERS -->
  <section id="panel-chapters" class="panel">
    <div class="chapters-layout">
      <div class="card" style="padding:14px;">
        <h3 style="margin-bottom:8px;">Era Volumes &amp; Gazetteers</h3>
        <div class="chapter-list" id="chapter-list"></div>
      </div>
      <div class="card chapter-prose" id="chapter-view">
        <div class="empty-state">Select a volume or gazetteer to read.</div>
      </div>
    </div>
  </section>

  <!-- THEMATIC MONOGRAPHS (docs/themes/) -->
  <section id="panel-themes" class="panel">
    <div class="chapters-layout">
      <div class="card" style="padding:14px;">
        <h3 style="margin-bottom:8px;">Thematic Monographs</h3>
        <div class="chapter-list" id="themes-list"></div>
      </div>
      <div class="card chapter-prose" id="themes-view">
        <div class="empty-state">Thematic monographs under <code>docs/themes/</code> will appear here.</div>
      </div>
    </div>
  </section>

  <!-- BIBLIOGRAPHY -->
  <section id="panel-bibliography" class="panel">
    <div class="filters">
      <label>Tier
        <select id="bib-tier"><option value="">All Tiers</option></select>
      </label>
      <label>Source Type
        <select id="bib-type"><option value="">All Types</option></select>
      </label>
      <label>Search Bibliography
        <input type="text" id="bib-text" placeholder="Author, title, publisher, ID..." />
      </label>
    </div>
    <p class="muted" id="bib-count"></p>
    <div id="bib-list"></div>
  </section>

  <!-- GLOBAL SEARCH RESULTS -->
  <section id="panel-search" class="panel">
    <div class="card">
      <h2 id="search-heading">Search Results</h2>
      <div id="search-results"></div>
    </div>
  </section>
</main>

<dialog id="src-modal">
  <div class="modal-head">
    <h3 id="modal-src-title" style="margin:0;font-family:var(--font-serif);"></h3>
    <button type="button" class="btn" id="modal-close">Close</button>
  </div>
  <div id="modal-src-body" style="margin-top:12px;"></div>
  <div class="cite-export-bar" id="modal-cite-bar" style="display:none;">
    <strong style="font-size:0.8rem;color:var(--ink-muted);">Export Citation:</strong>
    <button type="button" class="btn" id="btn-copy-chicago">Copy Chicago</button>
    <button type="button" class="btn" id="btn-copy-bibtex">Copy BibTeX</button>
    <span id="modal-copy-status" class="muted" style="font-size:0.8rem;"></span>
  </div>
  <pre id="modal-cite-preview" class="cite-preview"></pre>
</dialog>

<dialog id="entity-modal">
  <div class="modal-head">
    <h3 id="modal-ent-title" style="margin:0;font-family:var(--font-serif);"></h3>
    <button type="button" class="btn" id="ent-modal-close">Close</button>
  </div>
  <div id="modal-ent-body" style="margin-top:12px;"></div>
</dialog>

<footer>
  <div>GENGTA — Lake Ontario to Lake Simcoe Corridor Historical Knowledge Base (Offline Zero-CDN Build)</div>
  <div id="footer-meta"></div>
</footer>

<script>
const KB = __GENGTA_DATA_JSON__;

const ERA_LABELS = {
  deep_time: "Deep Time & Glaciation",
  pre_contact: "Pre-Contact Indigenous Era",
  contact_fur_trade: "Contact, Haudenosaunee & Fur Trade",
  upper_canada: "Upper Canada & Settlement",
  industrial_rail: "Industrial & Rail Corridor",
  modern_corridor: "Modern Metropolitan Corridor"
};
const ERA_ORDER = ["deep_time", "pre_contact", "contact_fur_trade", "upper_canada", "industrial_rail", "modern_corridor"];
const TIER_LABELS = {
  tier1_primary: "Tier 1 — Primary & Legal",
  tier2_scholarly: "Tier 2 — Peer-Reviewed & Archaeological",
  tier3_official: "Tier 3 — Official & Museum",
  tier4_reference: "Tier 4 — Reference & Contemporary"
};
const PLACE_COLORS = {
  watershed: "#2b6cb0",
  waterbody: "#1d70a2",
  landform: "#6b705c",
  wetland: "#388659",
  indigenous_settlement: "#a44a3f",
  portage_trail: "#bc6c25",
  fort_post: "#7f1d1d",
  historic_township: "#8d6a9f",
  hamlet_village: "#b07d2b",
  municipality: "#13293d",
  region_county: "#4a5568",
  infrastructure: "#0f766e",
  landmark: "#9d174d",
  reserve_first_nation: "#2f855a"
};
const CHART_COLORS = ["#1d4e6b", "#a44a3f", "#3c6e47", "#bc6c25", "#6b4c9a", "#0f766e", "#9d174d", "#4a5568"];

const SOURCE_MAP = Object.fromEntries(KB.sources.map(s => [s.id, s]));
const SOURCE_CITE_COUNT = {};
function countCites(list) {
  for (const r of list) {
    for (const sid of (r.source_ids || [])) {
      SOURCE_CITE_COUNT[sid] = (SOURCE_CITE_COUNT[sid] || 0) + 1;
    }
  }
}
countCites(KB.events);
countCites(KB.places);
countCites(KB.treaties);
countCites(KB.archaeology);
countCites(KB.entities);
countCites(KB.demographics);
countCites(KB.disputes);
countCites(KB.docs);

function esc(str) {
  return String(str == null ? "" : str)
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#39;");
}

function norm(str) {
  return String(str == null ? "" : str)
    .normalize("NFD")
    .replace(/[\u0300-\u036f]/g, "")
    .toLowerCase();
}

function safeHref(url) {
  if (typeof url !== "string") return null;
  const trimmed = url.trim();
  return /^https?:\/\/\S+$/i.test(trimmed) ? trimmed : null;
}

function fmtCoords(lat, lon) {
  const la = Number(lat), lo = Number(lon);
  return `${Math.abs(la).toFixed(4)}° ${la >= 0 ? "N" : "S"}, ${Math.abs(lo).toFixed(4)}° ${lo >= 0 ? "E" : "W"}`;
}

function citeButtons(ids) {
  if (!ids || !ids.length) return "";
  return ids.map(id => `<button type="button" class="cite-chip" data-src="${esc(id)}">${esc(id)}</button>`).join("");
}

function fmtNum(n) {
  return Number(n || 0).toLocaleString("en-US");
}

/* Offline Citation Generators (Chicago 17th & BibTeX) + Source Modal */
function formatChicago(s) {
  const authors = (s.authors || []).filter(Boolean);
  let authorStr = "Unknown Author";
  if (authors.length === 1) authorStr = authors[0];
  else if (authors.length === 2) authorStr = `${authors[0]} and ${authors[1]}`;
  else if (authors.length > 2) authorStr = `${authors.slice(0, -1).join(", ")}, and ${authors[authors.length - 1]}`;
  if (!/[.?!]$/.test(authorStr)) authorStr += ".";

  const isArticle = s.source_type === "peer_reviewed" || s.source_type === "news_contemporary";
  const rawTitle = String(s.title || "").trim();
  const endedTitle = /[.?!]$/.test(rawTitle) ? rawTitle : `${rawTitle}.`;
  const titleStr = isArticle ? `"${endedTitle}"` : endedTitle;
  const pubParts = [s.publisher, String(s.year)].filter(Boolean).join(", ");
  const extras = [];
  if (s.identifier) extras.push(s.identifier);
  const href = safeHref(s.url);
  if (href) extras.push(href);
  return [authorStr, titleStr, pubParts ? pubParts + "." : "", extras.join(". ")].filter(Boolean).join(" ").trim();
}

const BIB_ESC_MAP = {
  "\\": "\\textbackslash{}",
  "{": "\\{",
  "}": "\\}",
  "$": "\\$",
  "%": "\\%",
  "&": "\\&",
  "#": "\\#",
  "_": "\\_",
  "~": "\\textasciitilde{}",
  "^": "\\textasciicircum{}"
};

function bibEsc(str) {
  return String(str == null ? "" : str).replace(/[\\{}$%&#_~^]/g, ch => BIB_ESC_MAP[ch]);
}

function bibVerbatim(str) {
  return String(str == null ? "" : str).replace(/[{}]/g, ch => "\\" + ch);
}

function formatBibTeX(s) {
  const typeMap = {
    peer_reviewed: "article",
    academic_monograph: "book",
    archaeological_report: "techreport",
    government_official: "techreport",
    reference_encyclopedia: "incollection"
  };
  const entryType = typeMap[s.source_type] || "misc";
  const key = "gengta_" + String(s.id || "src").toLowerCase().replace(/[^a-z0-9]+/g, "_");
  const fields = [
    `  author = {${bibEsc((s.authors || []).join(" and ") || "Unknown")}}`,
    `  title = {{${bibEsc(s.title)}}}`,
    `  year = {${bibEsc(s.year)}}`
  ];
  if (s.publisher) {
    const pubField = entryType === "article" ? "journal" : (entryType === "techreport" ? "institution" : "publisher");
    fields.push(`  ${pubField} = {${bibEsc(s.publisher)}}`);
  }
  if (s.identifier) {
    const ident = String(s.identifier).trim();
    if (/^doi:/i.test(ident)) fields.push(`  doi = {${bibVerbatim(ident.replace(/^doi:\s*/i, ""))}}`);
    else if (/^10\.\d{4,9}\//.test(ident)) fields.push(`  doi = {${bibVerbatim(ident)}}`);
    else if (/^isbn/i.test(ident)) fields.push(`  isbn = {${bibVerbatim(ident.replace(/^isbn[-:\s]*/i, ""))}}`);
    else fields.push(`  note = {${bibEsc(ident)}}`);
  }
  const href = safeHref(s.url);
  if (href) fields.push(`  url = {${bibVerbatim(href)}}`);
  return `@${entryType}{${key},\n${fields.join(",\n")}\n}`;
}

async function copyOfflineText(text) {
  if (navigator.clipboard && typeof navigator.clipboard.writeText === "function") {
    try {
      await navigator.clipboard.writeText(text);
      return true;
    } catch (_) { /* fall back to execCommand below */ }
  }
  const ta = document.createElement("textarea");
  ta.value = text;
  ta.setAttribute("readonly", "");
  ta.style.position = "fixed";
  ta.style.opacity = "0";
  document.body.appendChild(ta);
  ta.select();
  let ok = false;
  try { ok = document.execCommand("copy"); } catch (_) { ok = false; }
  document.body.removeChild(ta);
  return ok;
}

const srcModal = document.getElementById("src-modal");
let activeModalSource = null;
document.getElementById("modal-close").addEventListener("click", () => srcModal.close());
srcModal.addEventListener("click", e => { if (e.target === srcModal) srcModal.close(); });

document.getElementById("btn-copy-chicago").addEventListener("click", async () => {
  if (!activeModalSource) return;
  const txt = formatChicago(activeModalSource);
  const pre = document.getElementById("modal-cite-preview");
  pre.textContent = txt;
  pre.style.display = "block";
  const ok = await copyOfflineText(txt);
  document.getElementById("modal-copy-status").textContent = ok ? "Copied Chicago citation!" : "Ready to copy below.";
});

document.getElementById("btn-copy-bibtex").addEventListener("click", async () => {
  if (!activeModalSource) return;
  const txt = formatBibTeX(activeModalSource);
  const pre = document.getElementById("modal-cite-preview");
  pre.textContent = txt;
  pre.style.display = "block";
  const ok = await copyOfflineText(txt);
  document.getElementById("modal-copy-status").textContent = ok ? "Copied BibTeX entry!" : "Ready to copy below.";
});

document.addEventListener("click", e => {
  const btn = e.target.closest(".cite-chip[data-src]");
  if (!btn) return;
  e.stopPropagation();
  openSourceModal(btn.getAttribute("data-src"));
});

function openSourceModal(id) {
  const s = SOURCE_MAP[id];
  activeModalSource = s || null;
  const titleEl = document.getElementById("modal-src-title");
  const bodyEl = document.getElementById("modal-src-body");
  const barEl = document.getElementById("modal-cite-bar");
  const preEl = document.getElementById("modal-cite-preview");
  document.getElementById("modal-copy-status").textContent = "";
  preEl.style.display = "none";
  preEl.textContent = "";

  if (!s) {
    titleEl.textContent = id;
    bodyEl.innerHTML = "<p>Source metadata not found in compiled index.</p>";
    barEl.style.display = "none";
  } else {
    titleEl.textContent = `${s.id}: ${s.title}`;
    const href = safeHref(s.url);
    const urlLine = href
      ? `<p><strong>URL:</strong> <a href="${esc(href)}" target="_blank" rel="noopener noreferrer">${esc(href)}</a></p>`
      : (s.url ? `<p><strong>URL:</strong> <code>${esc(s.url)}</code></p>` : "");
    const idLine = s.identifier
      ? `<p><strong>Identifier:</strong> <code>${esc(s.identifier)}</code></p>`
      : "";
    bodyEl.innerHTML = `
      <p><span class="pill">${esc(TIER_LABELS[s.tier] || s.tier)}</span> <span class="pill">${esc(s.source_type)}</span></p>
      <p><strong>Authors:</strong> ${esc((s.authors || []).join("; "))}</p>
      <p><strong>Year:</strong> ${esc(s.year)} &bull; <strong>Publisher:</strong> ${esc(s.publisher)}</p>
      ${idLine}
      ${urlLine}
      <p><strong>Notes:</strong> ${esc(s.notes)}</p>
      <p class="muted">Referenced ${SOURCE_CITE_COUNT[s.id] || 0} time(s) across GENGTA.</p>
    `;
    barEl.style.display = "flex";
  }
  if (!srcModal.open) srcModal.showModal();
}

/* Entity Dossier Modal */
const entityModal = document.getElementById("entity-modal");
document.getElementById("ent-modal-close").addEventListener("click", () => entityModal.close());
entityModal.addEventListener("click", e => { if (e.target === entityModal) entityModal.close(); });

function jumpToTimelineEvent(eventId) {
  if (entityModal.open) entityModal.close();
  switchTab("timeline");
  let target = document.getElementById(`rec-${eventId}`);
  if (!target) {
    resetTabFilters("timeline");
    target = document.getElementById(`rec-${eventId}`);
  }
  if (target) target.scrollIntoView({ behavior: "smooth", block: "center" });
}

function containsWholePhrase(hay, needle) {
  if (!needle) return false;
  let pos = 0;
  while (true) {
    const idx = hay.indexOf(needle, pos);
    if (idx === -1) return false;
    const before = idx === 0 ? " " : hay[idx - 1];
    const after = idx + needle.length >= hay.length ? " " : hay[idx + needle.length];
    if (!/[a-z0-9]/.test(before) && !/[a-z0-9]/.test(after)) return true;
    pos = idx + 1;
  }
}

function getLinkedEventsForEntity(ent) {
  const baseName = norm(String(ent.name || "").replace(/\s*\([^)]*\)\s*/g, " ").trim());
  const fullName = norm(ent.name || "");
  const cands = [...new Set([fullName, baseName])].filter(x => x.length >= 5);
  const res = [];
  for (const ev of KB.events) {
    const isDirect = (ev.entity_ids || []).includes(ent.id);
    let isMention = false;
    if (!isDirect && cands.length) {
      const hay = norm(`${ev.title} ${ev.summary} ${ev.significance}`);
      isMention = cands.some(c => containsWholePhrase(hay, c));
    }
    if (isDirect || isMention) {
      res.push({ ev, matchType: isDirect ? "Direct Link" : "Cross-Era Mention" });
    }
  }
  return res;
}

function openEntityDossier(entId) {
  const ent = KB.entities.find(x => x.id === entId);
  if (!ent) return;
  const linked = getLinkedEventsForEntity(ent);
  const allSources = [...new Set([...(ent.source_ids || []), ...linked.flatMap(x => x.ev.source_ids || [])])];

  document.getElementById("modal-ent-title").textContent = ent.name;
  const evHtml = linked.length
    ? linked.map(({ ev, matchType }) => `
        <div class="dossier-event">
          <div class="event-head">
            <strong>${esc(ev.date_display)} &mdash; ${esc(ev.title)}</strong>
            <div>
              <span class="pill era-${esc(ev.era)}">${esc(ERA_LABELS[ev.era] || ev.era)}</span>
              <span class="pill">${esc(matchType)}</span>
            </div>
          </div>
          <p style="margin:4px 0;">${esc(ev.summary)}</p>
          <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:6px;">
            <div>${citeButtons(ev.source_ids)}</div>
            <button type="button" class="btn ent-jump-ev" data-evid="${esc(ev.id)}" style="padding:3px 8px;font-size:0.76rem;">View in Timeline</button>
          </div>
        </div>
      `).join("")
    : '<p class="muted">No timeline events currently linked to this entity.</p>';

  const bodyEl = document.getElementById("modal-ent-body");
  bodyEl.innerHTML = `
    <p><span class="pill">${esc(ent.id)}</span> <span class="pill">${esc(ent.entity_type.replace(/_/g, " "))}</span> <span class="pill">${esc(ent.lifespan_or_active)}</span></p>
    <p><strong>Role:</strong> ${esc(ent.role)}</p>
    <p>${esc(ent.biography_or_summary)}</p>
    <p class="muted"><strong>Corridor Connection:</strong> ${esc(ent.corridor_connection)}</p>
    <p><strong>Primary Entity Sources:</strong> ${citeButtons(ent.source_ids)}</p>
    <h4 style="margin:14px 0 6px;font-family:var(--font-serif);">Linked Timeline Events Across Eras (${linked.length})</h4>
    ${evHtml}
    ${allSources.length > (ent.source_ids || []).length ? `<p style="margin-top:12px;"><strong>All Dossier Sources (${allSources.length}):</strong> ${citeButtons(allSources)}</p>` : ""}
  `;
  bodyEl.querySelectorAll(".ent-jump-ev").forEach(btn => {
    btn.addEventListener("click", () => jumpToTimelineEvent(btn.getAttribute("data-evid")));
  });
  if (!entityModal.open) entityModal.showModal();
}

/* Tab switching */
let lastNonSearchTab = "overview";
function switchTab(tabName) {
  if (tabName !== "search") lastNonSearchTab = tabName;
  document.querySelectorAll("nav.tabs button").forEach(b => {
    b.classList.toggle("active", b.dataset.tab === tabName);
  });
  document.querySelectorAll("section.panel").forEach(p => {
    p.classList.toggle("active", p.id === `panel-${tabName}`);
  });
}
document.getElementById("nav-tabs").addEventListener("click", e => {
  const btn = e.target.closest("button[data-tab]");
  if (btn) switchTab(btn.dataset.tab);
});

/* 1. OVERVIEW */
function renderOverview() {
  const c = KB.manifest.counts;
  const themeDocs = KB.docs.filter(d => d.category === "themes");
  const coreDocs = KB.docs.filter(d => d.category !== "themes");
  const coreWords = coreDocs.reduce((acc, d) => acc + Number(d.word_count || 0), 0);
  const themeWords = themeDocs.reduce((acc, d) => acc + Number(d.word_count || 0), 0);
  const kpis = [
    { val: c.events, lbl: "Timeline Events", tab: "timeline" },
    { val: c.places, lbl: "Corridor Places", tab: "map" },
    { val: c.treaties, lbl: "Treaties & Claims", tab: "treaties" },
    { val: c.archaeology, lbl: "Archaeological Sites", tab: "archaeology" },
    { val: c.entities, lbl: "Entities & Figures", tab: "entities" },
    { val: c.demographics, lbl: "Census Data Points", tab: "demographics" },
    { val: c.disputes, lbl: "Disputes & Myths", tab: "disputes" },
    { val: c.sources, lbl: "Verified Sources", tab: "bibliography" },
    { val: coreDocs.length, lbl: `Era & Gazetteer Docs (${fmtNum(coreWords)} words)`, tab: "chapters" },
    { val: themeDocs.length, lbl: themeDocs.length ? `Thematic Monographs (${fmtNum(themeWords)} words)` : "Thematic Monographs", tab: "themes" }
  ];
  document.getElementById("kpi-grid").innerHTML = kpis.map(k => `
    <div class="kpi" data-jump="${k.tab}">
      <div class="kpi-val">${fmtNum(k.val)}</div>
      <div class="kpi-lbl">${esc(k.lbl)}</div>
    </div>
  `).join("");
  document.querySelectorAll(".kpi[data-jump]").forEach(el => {
    el.addEventListener("click", () => switchTab(el.dataset.jump));
  });

  const commitShort = KB.manifest.git_commit ? KB.manifest.git_commit.slice(0, 16) + "..." : "uncommitted";
  document.getElementById("provenance-line").textContent =
    `Git format: ${KB.manifest.git_object_format || "sha256"} | Commit: ${commitShort} | Built: ${KB.manifest.built_at_utc}`;
  document.getElementById("footer-meta").textContent =
    `SHA-256: ${commitShort} | Built ${KB.manifest.built_at_utc}`;

  function renderBars(targetId, entries) {
    const el = document.getElementById(targetId);
    const maxV = Math.max(1, ...entries.map(x => x[1]));
    if (!entries.length) {
      el.innerHTML = '<div class="empty-state">No records loaded yet.</div>';
      return;
    }
    el.innerHTML = entries.map(([label, count]) => `
      <div class="bar-row">
        <span>${esc(label)}</span>
        <div class="bar-track"><div class="bar-fill" style="width:${(count / maxV * 100).toFixed(1)}%"></div></div>
        <strong style="text-align:right;">${fmtNum(count)}</strong>
      </div>
    `).join("");
  }

  const eraCounts = ERA_ORDER.map(e => [ERA_LABELS[e], KB.manifest.era_counts[e] || 0]).filter(x => x[1] > 0);
  renderBars("era-bars", eraCounts);

  const tierOrder = ["tier1_primary", "tier2_scholarly", "tier3_official", "tier4_reference"];
  const tierCounts = tierOrder.map(t => [TIER_LABELS[t], KB.manifest.source_tier_counts[t] || 0]).filter(x => x[1] > 0);
  renderBars("tier-bars", tierCounts);

  const ptMap = {};
  for (const p of KB.places) ptMap[p.place_type] = (ptMap[p.place_type] || 0) + 1;
  renderBars("placetype-bars", Object.entries(ptMap).sort((a, b) => b[1] - a[1]));
}

/* 2. INTERACTIVE SVG CORRIDOR MAP (cos(44.075°) aspect-true: plotW/plotH = 640/706 = 0.9065) */
const MAP_BOUNDS = { latMin: 43.40, latMax: 44.75, lonMin: -80.20, lonMax: -78.50 };
const SVG_W = 720, SVG_H = 770, PAD_L = 56, PAD_R = 24, PAD_T = 24, PAD_B = 40;
function proj(lat, lon) {
  const x = PAD_L + ((lon - MAP_BOUNDS.lonMin) / (MAP_BOUNDS.lonMax - MAP_BOUNDS.lonMin)) * (SVG_W - PAD_L - PAD_R);
  const y = PAD_T + ((MAP_BOUNDS.latMax - lat) / (MAP_BOUNDS.latMax - MAP_BOUNDS.latMin)) * (SVG_H - PAD_T - PAD_B);
  return [Number(x.toFixed(1)), Number(y.toFixed(1))];
}
function ptsToPath(coords, close = false) {
  return coords.map((pt, i) => {
    const [x, y] = proj(pt[0], pt[1]);
    return `${i === 0 ? "M" : "L"}${x},${y}`;
  }).join(" ") + (close ? " Z" : "");
}

const LAKE_ONTARIO = [
  [43.40, -79.75], [43.45, -79.67], [43.55, -79.58], [43.62, -79.48],
  [43.63, -79.41], [43.62, -79.35], [43.67, -79.29], [43.72, -79.22],
  [43.78, -79.13], [43.81, -79.08], [43.83, -79.00], [43.85, -78.93],
  [43.86, -78.82], [43.88, -78.68], [43.90, -78.50], [43.40, -78.50]
];
const LAKE_SIMCOE = [
  [44.38, -79.69], [44.41, -79.63], [44.48, -79.50], [44.56, -79.41],
  [44.60, -79.36], [44.57, -79.26], [44.51, -79.18], [44.43, -79.15],
  [44.34, -79.21], [44.32, -79.31], [44.33, -79.39], [44.27, -79.49],
  [44.20, -79.52], [44.24, -79.56], [44.32, -79.54], [44.40, -79.48],
  [44.37, -79.65]
];
const GEORGINA_ISLAND = [
  [44.37, -79.32], [44.38, -79.27], [44.35, -79.25], [44.34, -79.30]
];
const OAK_RIDGES_MORAINE = [
  [43.92, -80.02], [43.96, -79.82], [43.99, -79.60], [44.03, -79.42],
  [44.06, -79.20], [44.10, -78.95], [44.13, -78.72], [44.14, -78.52],
  [44.04, -78.52], [44.00, -78.75], [43.96, -79.02], [43.94, -79.26],
  [43.91, -79.48], [43.88, -79.72], [43.84, -79.96]
];
const ESCARPMENT = [
  [43.43, -79.94], [43.54, -79.91], [43.68, -79.96], [43.82, -80.00],
  [43.98, -80.02], [44.15, -80.06], [44.34, -80.10]
];
const RIVERS = [
  { name: "Credit River", pts: [[43.91,-80.01],[43.78,-79.93],[43.68,-79.78],[43.59,-79.67],[43.55,-79.58]] },
  { name: "Humber River", pts: [[43.95,-79.84],[43.85,-79.65],[43.77,-79.58],[43.70,-79.52],[43.63,-79.47]] },
  { name: "Don River", pts: [[43.92,-79.43],[43.82,-79.40],[43.73,-79.36],[43.65,-79.35]] },
  { name: "Rouge River", pts: [[43.97,-79.28],[43.89,-79.24],[43.82,-79.18],[43.79,-79.12]] },
  { name: "Duffins Creek", pts: [[44.01,-79.12],[43.91,-79.08],[43.82,-79.04]] },
  { name: "Holland River (West)", pts: [[44.01,-79.68],[44.11,-79.56],[44.15,-79.51],[44.20,-79.52]] },
  { name: "East Holland River", pts: [[43.97,-79.45],[44.05,-79.46],[44.10,-79.48],[44.15,-79.51]] },
  { name: "Black River", pts: [[44.08,-79.26],[44.20,-79.32],[44.32,-79.35]] },
  { name: "Pefferlaw River", pts: [[44.11,-79.06],[44.23,-79.16],[44.33,-79.22]] }
];
const LAKE_IROQUOIS_SHORE = [
  [43.44, -79.80], [43.51, -79.71], [43.57, -79.63], [43.62, -79.55],
  [43.66, -79.48], [43.68, -79.41], [43.69, -79.35], [43.71, -79.28],
  [43.73, -79.22], [43.79, -79.15], [43.84, -79.07], [43.88, -78.96],
  [43.91, -78.84], [43.94, -78.68], [43.97, -78.52]
];
const CARRYING_PLACE_WEST = [
  [43.63,-79.47],[43.73,-79.54],[43.85,-79.61],[43.96,-79.56],[44.08,-79.52],[44.15,-79.51]
];
const CARRYING_PLACE_EAST = [
  [43.79,-79.12],[43.87,-79.22],[43.96,-79.30],[44.05,-79.41],[44.12,-79.49],[44.15,-79.51]
];
const YONGE_AXIS = [
  [43.64,-79.38],[43.76,-79.41],[43.88,-79.44],[44.00,-79.47],[44.10,-79.49],[44.12,-79.56],[44.38,-79.69]
];
const NORTHERN_RAILWAY_1853 = [
  [43.64,-79.38],[43.70,-79.52],[43.85,-79.51],[43.93,-79.52],[44.00,-79.46],
  [44.05,-79.46],[44.10,-79.49],[44.11,-79.56],[44.26,-79.56],[44.37,-79.69],
  [44.41,-79.88],[44.47,-80.08]
];
const HIGHWAYS = [
  { name: "Highway 401", pts: [[43.52,-79.96],[43.62,-79.68],[43.71,-79.53],[43.75,-79.41],[43.78,-79.26],[43.83,-79.08],[43.87,-78.94],[43.89,-78.82],[43.92,-78.52]] },
  { name: "Highway 400", pts: [[43.71,-79.53],[43.82,-79.54],[43.95,-79.57],[44.11,-79.61],[44.25,-79.66],[44.39,-79.70],[44.55,-79.72]] },
  { name: "Highway 404", pts: [[43.77,-79.34],[43.85,-79.37],[43.96,-79.40],[44.06,-79.42],[44.17,-79.44]] },
  { name: "Highway 407 ETR", pts: [[43.53,-79.84],[43.66,-79.74],[43.78,-79.60],[43.83,-79.44],[43.86,-79.24],[43.91,-79.06],[43.95,-78.88],[43.97,-78.70]] }
];

const activePlaceTypes = new Set(Object.keys(PLACE_COLORS));
let selectedPlaceId = null;
let mapZoom = 1;
let mapPanX = 0;
let mapPanY = 0;
let isPanning = false;
let panMoved = false;
let panStartClientX = 0;
let panStartClientY = 0;
let panStartX = 0;
let panStartY = 0;

function clampMapView() {
  mapZoom = Math.min(6, Math.max(1, mapZoom));
  const vw = SVG_W / mapZoom;
  const vh = SVG_H / mapZoom;
  mapPanX = Math.min(SVG_W - vw, Math.max(0, mapPanX));
  mapPanY = Math.min(SVG_H - vh, Math.max(0, mapPanY));
}

function zoomMap(factor, anchorSvgX = null, anchorSvgY = null) {
  const prevW = SVG_W / mapZoom;
  const prevH = SVG_H / mapZoom;
  const cx = anchorSvgX == null ? (mapPanX + prevW / 2) : anchorSvgX;
  const cy = anchorSvgY == null ? (mapPanY + prevH / 2) : anchorSvgY;
  const relX = (cx - mapPanX) / prevW;
  const relY = (cy - mapPanY) / prevH;
  mapZoom = Math.min(6, Math.max(1, mapZoom * factor));
  const nextW = SVG_W / mapZoom;
  const nextH = SVG_H / mapZoom;
  mapPanX = cx - relX * nextW;
  mapPanY = cy - relY * nextH;
  clampMapView();
  renderMap();
}

function initMapControls() {
  const wsSel = document.getElementById("map-watershed");
  const watersheds = [...new Set(KB.places.map(p => p.watershed).filter(Boolean))].sort();
  for (const w of watersheds) {
    wsSel.insertAdjacentHTML("beforeend", `<option value="${esc(w)}">${esc(w)}</option>`);
  }

  const legend = document.getElementById("map-legend");
  const presentTypes = [...new Set(KB.places.map(p => p.place_type))].sort();
  const typesToShow = presentTypes.length ? presentTypes : Object.keys(PLACE_COLORS);
  legend.innerHTML = typesToShow.map(t => `
    <button type="button" class="legend-pill" data-ptype="${esc(t)}">
      <span class="legend-dot" style="background:${PLACE_COLORS[t] || "#13293d"}"></span>
      ${esc(t.replace(/_/g, " "))}
    </button>
  `).join("");

  legend.addEventListener("click", e => {
    const pill = e.target.closest(".legend-pill[data-ptype]");
    if (!pill) return;
    const pt = pill.dataset.ptype;
    if (activePlaceTypes.has(pt)) {
      activePlaceTypes.delete(pt);
      pill.classList.add("off");
    } else {
      activePlaceTypes.add(pt);
      pill.classList.remove("off");
    }
    renderMap();
  });

  document.getElementById("map-reset-types").addEventListener("click", () => {
    Object.keys(PLACE_COLORS).forEach(t => activePlaceTypes.add(t));
    document.querySelectorAll(".legend-pill").forEach(p => p.classList.remove("off"));
    document.getElementById("map-search").value = "";
    document.getElementById("map-watershed").value = "";
    renderMap();
  });

  document.getElementById("map-zoom-in").addEventListener("click", () => zoomMap(1.35));
  document.getElementById("map-zoom-out").addEventListener("click", () => zoomMap(1 / 1.35));
  document.getElementById("map-zoom-reset").addEventListener("click", () => {
    mapZoom = 1; mapPanX = 0; mapPanY = 0; renderMap();
  });

  const svgEl = document.getElementById("corridor-svg");
  svgEl.addEventListener("wheel", ev => {
    ev.preventDefault();
    const rect = svgEl.getBoundingClientRect();
    const fracX = (ev.clientX - rect.left) / Math.max(1, rect.width);
    const fracY = (ev.clientY - rect.top) / Math.max(1, rect.height);
    const anchorX = mapPanX + fracX * (SVG_W / mapZoom);
    const anchorY = mapPanY + fracY * (SVG_H / mapZoom);
    zoomMap(ev.deltaY < 0 ? 1.2 : 1 / 1.2, anchorX, anchorY);
  }, { passive: false });

  svgEl.addEventListener("mousedown", ev => {
    if (ev.button !== 0) return;
    isPanning = true;
    panMoved = false;
    panStartClientX = ev.clientX;
    panStartClientY = ev.clientY;
    panStartX = mapPanX;
    panStartY = mapPanY;
    svgEl.style.cursor = "grabbing";
  });
  window.addEventListener("mousemove", ev => {
    if (!isPanning) return;
    const dxPx = ev.clientX - panStartClientX;
    const dyPx = ev.clientY - panStartClientY;
    if (Math.abs(dxPx) > 3 || Math.abs(dyPx) > 3) panMoved = true;
    const rect = svgEl.getBoundingClientRect();
    const scaleX = (SVG_W / mapZoom) / Math.max(1, rect.width);
    const scaleY = (SVG_H / mapZoom) / Math.max(1, rect.height);
    mapPanX = panStartX - dxPx * scaleX;
    mapPanY = panStartY - dyPx * scaleY;
    clampMapView();
    svgEl.setAttribute("viewBox", `${mapPanX.toFixed(1)} ${mapPanY.toFixed(1)} ${(SVG_W / mapZoom).toFixed(1)} ${(SVG_H / mapZoom).toFixed(1)}`);
  });
  window.addEventListener("mouseup", () => {
    if (!isPanning) return;
    isPanning = false;
    svgEl.style.cursor = "grab";
    if (panMoved) renderMap();
  });

  [
    "map-search", "map-watershed", "layer-moraine", "layer-iroquois",
    "layer-escarpment", "layer-rivers", "layer-trails", "layer-yonge",
    "layer-rail1853", "layer-highways", "layer-labels"
  ].forEach(id => {
    document.getElementById(id).addEventListener("input", renderMap);
    document.getElementById(id).addEventListener("change", renderMap);
  });
}

function renderMap() {
  clampMapView();
  const svg = document.getElementById("corridor-svg");
  const tooltip = document.getElementById("map-tooltip");
  tooltip.style.display = "none";
  const vw = SVG_W / mapZoom;
  const vh = SVG_H / mapZoom;
  svg.setAttribute("viewBox", `${mapPanX.toFixed(1)} ${mapPanY.toFixed(1)} ${vw.toFixed(1)} ${vh.toFixed(1)}`);
  document.getElementById("map-zoom-readout").textContent = `${mapZoom.toFixed(1)}×`;

  const q = norm(document.getElementById("map-search").value.trim());
  const ws = document.getElementById("map-watershed").value;
  const showMoraine = document.getElementById("layer-moraine").checked;
  const showIroquois = document.getElementById("layer-iroquois").checked;
  const showEscarpment = document.getElementById("layer-escarpment").checked;
  const showRivers = document.getElementById("layer-rivers").checked;
  const showTrails = document.getElementById("layer-trails").checked;
  const showYonge = document.getElementById("layer-yonge").checked;
  const showRail = document.getElementById("layer-rail1853").checked;
  const showHighways = document.getElementById("layer-highways").checked;
  const showLabels = document.getElementById("layer-labels").checked;

  const filtered = KB.places.filter(p => {
    if (!activePlaceTypes.has(p.place_type)) return false;
    if (ws && p.watershed !== ws) return false;
    if (q) {
      const hay = norm(`${p.name} ${(p.alternate_names || []).join(" ")} ${p.watershed} ${p.municipality_modern} ${p.historic_jurisdiction} ${p.description}`);
      if (!hay.includes(q)) return false;
    }
    return true;
  });

  document.getElementById("map-count-summary").textContent =
    `Showing ${filtered.length} of ${KB.places.length} corridor places.`;

  const invS = 1 / Math.sqrt(mapZoom);
  const parts = [];
  parts.push(`<defs><clipPath id="map-clip"><rect x="${PAD_L}" y="${PAD_T}" width="${SVG_W - PAD_L - PAD_R}" height="${SVG_H - PAD_T - PAD_B}" /></clipPath></defs>`);
  parts.push(`<rect x="${PAD_L}" y="${PAD_T}" width="${SVG_W - PAD_L - PAD_R}" height="${SVG_H - PAD_T - PAD_B}" fill="#f5f3ec" stroke="#b9b2a2" stroke-width="${(1.2 * invS).toFixed(2)}" />`);

  // Graticule
  for (let lat = 43.50; lat <= 44.75; lat += 0.25) {
    const [, y] = proj(lat, MAP_BOUNDS.lonMin);
    parts.push(`<line x1="${PAD_L}" y1="${y}" x2="${SVG_W - PAD_R}" y2="${y}" stroke="#e2ddd2" stroke-width="${invS.toFixed(2)}" stroke-dasharray="3,4" />`);
    parts.push(`<text x="${PAD_L - 6}" y="${y + 3}" text-anchor="end" font-size="${(10 * invS).toFixed(1)}" fill="#64748b">${lat.toFixed(2)}°N</text>`);
  }
  for (let lon = -80.0; lon <= -78.5; lon += 0.5) {
    const [x] = proj(MAP_BOUNDS.latMin, lon);
    parts.push(`<line x1="${x}" y1="${PAD_T}" x2="${x}" y2="${SVG_H - PAD_B}" stroke="#e2ddd2" stroke-width="${invS.toFixed(2)}" stroke-dasharray="3,4" />`);
    parts.push(`<text x="${x}" y="${SVG_H - PAD_B + 15}" text-anchor="middle" font-size="${(10 * invS).toFixed(1)}" fill="#64748b">${Math.abs(lon).toFixed(1)}°W</text>`);
  }

  parts.push(`<g clip-path="url(#map-clip)">`);
  // Niagara Escarpment
  if (showEscarpment) {
    parts.push(`<path d="${ptsToPath(ESCARPMENT)}" fill="none" stroke="#a69a88" stroke-width="${(2.2 * invS).toFixed(2)}" stroke-dasharray="6,4"><title>Niagara Escarpment Western Flank</title></path>`);
    const [ex, ey] = proj(43.95, -80.06);
    parts.push(`<text x="${ex + 6}" y="${ey}" font-size="${(10 * invS).toFixed(1)}" fill="#7c7060" transform="rotate(-82 ${ex + 6} ${ey})">Niagara Escarpment</text>`);
  }

  // Oak Ridges Moraine
  if (showMoraine) {
    parts.push(`<path d="${ptsToPath(OAK_RIDGES_MORAINE, true)}" fill="#d9dfc8" fill-opacity="0.72" stroke="#859668" stroke-width="${(1.2 * invS).toFixed(2)}"><title>Oak Ridges Moraine</title></path>`);
    const [mx, my] = proj(44.01, -79.22);
    parts.push(`<text x="${mx}" y="${my}" text-anchor="middle" font-size="${(10.5 * invS).toFixed(1)}" font-weight="600" fill="#4f6036" letter-spacing="1">OAK RIDGES MORAINE</text>`);
  }

  // Glacial Lake Iroquois Shoreline
  if (showIroquois) {
    parts.push(`<path d="${ptsToPath(LAKE_IROQUOIS_SHORE)}" fill="none" stroke="#b5832d" stroke-width="${(2.0 * invS).toFixed(2)}" stroke-dasharray="7,3,2,3" opacity="0.88"><title>Glacial Lake Iroquois Shoreline (c. 12.5–11.8 ka)</title></path>`);
    const [ix, iy] = proj(43.90, -78.92);
    parts.push(`<text x="${ix}" y="${iy - 5}" text-anchor="middle" font-size="${(8.8 * invS).toFixed(1)}" fill="#8f6318">Lake Iroquois Bluff</text>`);
  }

  // Lakes
  parts.push(`<path d="${ptsToPath(LAKE_ONTARIO, true)}" fill="#c8e1f0" stroke="#5a90b5" stroke-width="${(1.4 * invS).toFixed(2)}" />`);
  const [ox, oy] = proj(43.52, -79.10);
  parts.push(`<text x="${ox}" y="${oy}" text-anchor="middle" font-size="${(14 * invS).toFixed(1)}" font-family="Georgia,serif" font-style="italic" fill="#2a5c7d" letter-spacing="2">LAKE ONTARIO</text>`);

  parts.push(`<path d="${ptsToPath(LAKE_SIMCOE, true)}" fill="#c8e1f0" stroke="#5a90b5" stroke-width="${(1.4 * invS).toFixed(2)}" />`);
  parts.push(`<path d="${ptsToPath(GEORGINA_ISLAND, true)}" fill="#e5e2d5" stroke="#5a90b5" stroke-width="${invS.toFixed(2)}" />`);
  const [sx, sy] = proj(44.44, -79.35);
  parts.push(`<text x="${sx}" y="${sy}" text-anchor="middle" font-size="${(12.5 * invS).toFixed(1)}" font-family="Georgia,serif" font-style="italic" fill="#2a5c7d" letter-spacing="1.4">LAKE SIMCOE</text>`);

  // Rivers
  if (showRivers) {
    for (const rv of RIVERS) {
      parts.push(`<path d="${ptsToPath(rv.pts)}" fill="none" stroke="#5b96bd" stroke-width="${(1.8 * invS).toFixed(2)}" stroke-linecap="round" opacity="0.85"><title>${esc(rv.name)}</title></path>`);
    }
  }

  // Highways 400 / 401 / 404 / 407
  if (showHighways) {
    for (const hw of HIGHWAYS) {
      parts.push(`<path d="${ptsToPath(hw.pts)}" fill="none" stroke="#64748b" stroke-width="${(1.7 * invS).toFixed(2)}" opacity="0.55"><title>${esc(hw.name)}</title></path>`);
    }
  }

  // Carrying-Place Trails (Western Humber-Holland & Eastern Rouge-Holland)
  if (showTrails) {
    parts.push(`<path d="${ptsToPath(CARRYING_PLACE_WEST)}" fill="none" stroke="#b35a1f" stroke-width="${(2.2 * invS).toFixed(2)}" stroke-dasharray="5,4" opacity="0.88"><title>Toronto Carrying-Place Trail (Western Humber–Holland Branch)</title></path>`);
    parts.push(`<path d="${ptsToPath(CARRYING_PLACE_EAST)}" fill="none" stroke="#b35a1f" stroke-width="${(1.8 * invS).toFixed(2)}" stroke-dasharray="4,4" opacity="0.72"><title>Toronto Carrying-Place Trail (Eastern Rouge–Holland Branch)</title></path>`);
  }

  // Yonge Street (1796)
  if (showYonge) {
    parts.push(`<path d="${ptsToPath(YONGE_AXIS)}" fill="none" stroke="#8b1e24" stroke-width="${(1.8 * invS).toFixed(2)}" stroke-dasharray="2,3" opacity="0.82"><title>Yonge Street Historic Military Road (1796)</title></path>`);
  }

  // 1853 Northern Railway (Ontario, Simcoe & Huron)
  if (showRail) {
    parts.push(`<path d="${ptsToPath(NORTHERN_RAILWAY_1853)}" fill="none" stroke="#312e81" stroke-width="${(1.8 * invS).toFixed(2)}" stroke-dasharray="8,3" opacity="0.82"><title>1853 Ontario, Simcoe &amp; Huron / Northern Railway</title></path>`);
  }

  // Plotted Places: draw non-selected pins first, then selected pin + label LAST on top
  const orderedPins = [
    ...filtered.filter(p => p.id !== selectedPlaceId),
    ...filtered.filter(p => p.id === selectedPlaceId)
  ];
  for (const p of orderedPins) {
    const [x, y] = proj(p.lat, p.lon);
    const color = PLACE_COLORS[p.place_type] || "#13293d";
    const isSel = p.id === selectedPlaceId;
    const r = (isSel ? 7.5 : 5.2) * invS;
    parts.push(
      `<circle class="map-pin" data-pid="${esc(p.id)}" cx="${x}" cy="${y}" r="${r.toFixed(2)}" fill="${color}" stroke="${isSel ? "#f59e0b" : "#ffffff"}" stroke-width="${((isSel ? 2.5 : 1.4) * invS).toFixed(2)}" style="cursor:pointer;" />`
    );
    if (showLabels || isSel) {
      parts.push(`<text x="${(x + 8 * invS).toFixed(1)}" y="${(y + 3 * invS).toFixed(1)}" font-size="${(10.5 * invS).toFixed(1)}" font-weight="${isSel ? "700" : "500"}" fill="#1a2430" stroke="#f5f3ec" stroke-width="${(2.5 * invS).toFixed(2)}" paint-order="stroke" pointer-events="none">${esc(p.name)}</text>`);
    }
  }
  parts.push(`</g>`);

  // Zoom-aware North arrow & Scale bar anchored strictly inside both the plot frame and active viewport
  const kmPerUnit = 135.96 / (SVG_W - PAD_L - PAD_R);
  const targetKm = mapZoom >= 4 ? 5 : (mapZoom >= 2 ? 10 : 20);
  const barW = targetKm / kmPerUnit;
  const hudScale = 1 / mapZoom;
  const hudRight = Math.min(mapPanX + vw, SVG_W - PAD_R);
  const hudBottom = Math.min(mapPanY + vh, SVG_H - PAD_B);
  const hudTop = Math.max(mapPanY, PAD_T);
  const sbX = hudRight - barW - 22 * hudScale;
  const sbY = hudBottom - 24 * hudScale;
  parts.push(`<g transform="translate(${sbX.toFixed(1)}, ${sbY.toFixed(1)})">`);
  parts.push(`<rect x="${(-9 * hudScale).toFixed(1)}" y="${(-16 * hudScale).toFixed(1)}" width="${(barW + 18 * hudScale).toFixed(1)}" height="${(30 * hudScale).toFixed(1)}" rx="${(4 * hudScale).toFixed(1)}" fill="rgba(255,255,255,0.92)" stroke="#d9d3c7" stroke-width="${hudScale.toFixed(2)}" />`);
  parts.push(`<line x1="0" y1="${(2 * hudScale).toFixed(1)}" x2="${barW.toFixed(1)}" y2="${(2 * hudScale).toFixed(1)}" stroke="#1a2430" stroke-width="${(2.2 * hudScale).toFixed(2)}" />`);
  parts.push(`<line x1="0" y1="${(-2 * hudScale).toFixed(1)}" x2="0" y2="${(6 * hudScale).toFixed(1)}" stroke="#1a2430" stroke-width="${(1.4 * hudScale).toFixed(2)}" />`);
  parts.push(`<line x1="${barW.toFixed(1)}" y1="${(-2 * hudScale).toFixed(1)}" x2="${barW.toFixed(1)}" y2="${(6 * hudScale).toFixed(1)}" stroke="#1a2430" stroke-width="${(1.4 * hudScale).toFixed(2)}" />`);
  parts.push(`<text x="${(barW / 2).toFixed(1)}" y="${(-4 * hudScale).toFixed(1)}" text-anchor="middle" font-size="${(9.5 * hudScale).toFixed(1)}" fill="#1a2430">${targetKm} km</text>`);
  parts.push(`</g>`);

  const naX = hudRight - 22 * hudScale;
  const naY = hudTop + 26 * hudScale;
  parts.push(`<g transform="translate(${naX.toFixed(1)}, ${naY.toFixed(1)}) scale(${hudScale.toFixed(3)})">`);
  parts.push(`<polygon points="0,-16 6,4 0,0 -6,4" fill="#13293d" />`);
  parts.push(`<text x="0" y="16" text-anchor="middle" font-size="10" font-weight="700" fill="#13293d">N</text>`);
  parts.push(`</g>`);

  svg.innerHTML = parts.join("");

  const stage = document.getElementById("map-stage");
  svg.querySelectorAll(".map-pin").forEach(pin => {
    const pid = pin.getAttribute("data-pid");
    const place = KB.places.find(x => x.id === pid);
    pin.addEventListener("mouseenter", ev => {
      if (isPanning) return;
      const rect = stage.getBoundingClientRect();
      tooltip.innerHTML = `<strong>${esc(place.name)}</strong><br/>${esc(place.place_type.replace(/_/g, " "))} &bull; ${esc(place.watershed)}`;
      tooltip.style.left = Math.min(rect.width - 210, Math.max(8, ev.clientX - rect.left + 12)) + "px";
      tooltip.style.top = Math.max(8, ev.clientY - rect.top - 40) + "px";
      tooltip.style.display = "block";
    });
    pin.addEventListener("mouseleave", () => { tooltip.style.display = "none"; });
    pin.addEventListener("click", ev => {
      if (panMoved) return;
      ev.stopPropagation();
      tooltip.style.display = "none";
      selectedPlaceId = pid;
      inspectPlace(place);
      renderMap();
    });
  });
}

function getLinkedEventsForPlace(p) {
  const normNames = new Set([p.name, ...(p.alternate_names || [])].map(norm).filter(x => x.length >= 3));
  const res = [];
  for (const ev of KB.events) {
    const isDirect = (ev.place_ids || []).includes(p.id);
    const isNameMatch = !isDirect && (ev.place_names || []).some(pn => normNames.has(norm(pn)));
    if (isDirect || isNameMatch) {
      res.push({ ev, matchType: isDirect ? "Direct Link" : "Place Name Match" });
    }
  }
  return res;
}

function inspectPlace(p) {
  const linked = getLinkedEventsForPlace(p);
  const allSources = [...new Set([...(p.source_ids || []), ...linked.flatMap(x => x.ev.source_ids || [])])];
  const evHtml = linked.length
    ? `<h4 style="margin:12px 0 6px;font-family:var(--font-serif);">Linked Timeline Events Across Eras (${linked.length})</h4>` +
      linked.map(({ ev, matchType }) => `
        <div class="dossier-event">
          <div class="event-head">
            <strong>${esc(ev.date_display)} &mdash; ${esc(ev.title)}</strong>
            <div>
              <span class="pill era-${esc(ev.era)}">${esc(ERA_LABELS[ev.era] || ev.era)}</span>
              <span class="pill">${esc(matchType)}</span>
            </div>
          </div>
          <p style="margin:4px 0;">${esc(ev.summary)}</p>
          <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:6px;">
            <div>${citeButtons(ev.source_ids)}</div>
            <button type="button" class="btn plc-jump-ev" data-evid="${esc(ev.id)}" style="padding:3px 8px;font-size:0.76rem;">View in Timeline</button>
          </div>
        </div>
      `).join("")
    : `<p class="muted" style="margin-top:10px;">No timeline events explicitly linked to this place yet.</p>`;
  const alts = (p.alternate_names || []).length
    ? `<p><strong>Alternate Names:</strong> ${esc(p.alternate_names.join("; "))}</p>`
    : "";
  const box = document.getElementById("place-inspector");
  box.innerHTML = `
    <span class="pill">${esc(p.id)}</span>
    <span class="pill" style="background:${PLACE_COLORS[p.place_type] || "#13293d"};color:#fff;">${esc(p.place_type.replace(/_/g, " "))}</span>
    <span class="pill">${esc(p.coord_precision)}</span>
    <h3 style="margin:8px 0 6px;">${esc(p.name)}</h3>
    ${alts}
    <p class="muted" style="font-family:var(--font-mono);font-size:0.8rem;">${esc(fmtCoords(p.lat, p.lon))}</p>
    <p><strong>Watershed:</strong> ${esc(p.watershed)}<br/>
       <strong>Modern Municipality:</strong> ${esc(p.municipality_modern)}<br/>
       <strong>Historic Jurisdiction:</strong> ${esc(p.historic_jurisdiction)}<br/>
       <strong>Era Active:</strong> ${esc(p.era_active)}</p>
    <p>${esc(p.description)}</p>
    <div><strong>Place Sources:</strong> ${citeButtons(p.source_ids)}</div>
    ${evHtml}
    ${allSources.length > (p.source_ids || []).length ? `<div style="margin-top:10px;"><strong>All Dossier Sources (${allSources.length}):</strong> ${citeButtons(allSources)}</div>` : ""}
  `;
  box.querySelectorAll(".plc-jump-ev").forEach(btn => {
    btn.addEventListener("click", () => jumpToTimelineEvent(btn.getAttribute("data-evid")));
  });
}

/* 3. TIMELINE */
function initTimeline() {
  const eraSel = document.getElementById("tl-era");
  for (const e of ERA_ORDER) eraSel.insertAdjacentHTML("beforeend", `<option value="${e}">${esc(ERA_LABELS[e])}</option>`);
  const themeSel = document.getElementById("tl-theme");
  const themes = [...new Set(KB.events.flatMap(e => e.themes || []))].sort();
  for (const t of themes) themeSel.insertAdjacentHTML("beforeend", `<option value="${esc(t)}">${esc(t)}</option>`);
  const confSel = document.getElementById("tl-conf");
  for (const c of ["verified", "scholarly_consensus", "contested", "estimated"]) {
    confSel.insertAdjacentHTML("beforeend", `<option value="${c}">${esc(c.replace(/_/g, " "))}</option>`);
  }
  ["tl-era", "tl-theme", "tl-conf", "tl-from", "tl-to", "tl-order", "tl-text"].forEach(id => {
    document.getElementById(id).addEventListener("input", renderTimeline);
    document.getElementById(id).addEventListener("change", renderTimeline);
  });
  renderTimeline();
}

function renderTimeline() {
  const era = document.getElementById("tl-era").value;
  const theme = document.getElementById("tl-theme").value;
  const conf = document.getElementById("tl-conf").value;
  const fromV = document.getElementById("tl-from").value;
  const toV = document.getElementById("tl-to").value;
  const order = document.getElementById("tl-order").value;
  const q = norm(document.getElementById("tl-text").value.trim());

  let list = KB.events.filter(ev => {
    if (era && ev.era !== era) return false;
    if (theme && !(ev.themes || []).includes(theme)) return false;
    if (conf && ev.confidence !== conf) return false;
    if (fromV !== "" && Number(ev.sort_year) < Number(fromV)) return false;
    if (toV !== "" && Number(ev.sort_year) > Number(toV)) return false;
    if (q) {
      const hay = norm(`${ev.id} ${ev.title} ${ev.date_display} ${ev.summary} ${ev.significance} ${(ev.place_names || []).join(" ")} ${(ev.themes || []).join(" ")}`);
      if (!hay.includes(q)) return false;
    }
    return true;
  });
  if (order === "desc") list = [...list].reverse();

  document.getElementById("tl-count").textContent = `Showing ${list.length} of ${KB.events.length} chronological events.`;
  const container = document.getElementById("tl-list");
  if (!list.length) {
    container.innerHTML = '<div class="empty-state">No timeline events match the active filters.</div>';
    return;
  }
  container.innerHTML = list.map(ev => `
    <article class="event-card" id="rec-${esc(ev.id)}">
      <div class="event-head">
        <span class="event-date">${esc(ev.date_display)} &bull; ${esc(ev.id)}</span>
        <div>
          <span class="pill era-${esc(ev.era)}">${esc(ERA_LABELS[ev.era] || ev.era)}</span>
          <span class="pill conf-${esc(ev.confidence)}">${esc(ev.confidence.replace(/_/g, " "))}</span>
        </div>
      </div>
      <h3 class="event-title">${esc(ev.title)}</h3>
      <p style="margin:4px 0 8px;">${esc(ev.summary)}</p>
      <p class="muted" style="margin:0 0 8px;"><strong>Significance:</strong> ${esc(ev.significance)}</p>
      <div style="margin-bottom:6px;">
        ${(ev.themes || []).map(t => `<span class="pill">${esc(t)}</span>`).join("")}
        ${(ev.place_names || []).length ? `<span class="muted"> &bull; Places: ${esc(ev.place_names.join(", "))}</span>` : ""}
      </div>
      <div>${citeButtons(ev.source_ids)}</div>
    </article>
  `).join("");
}

/* 4. TREATIES */
function initTreaties() {
  const sel = document.getElementById("trt-status");
  for (const s of [...new Set(KB.treaties.map(t => t.status))].sort()) {
    sel.insertAdjacentHTML("beforeend", `<option value="${esc(s)}">${esc(s.replace(/_/g, " "))}</option>`);
  }
  ["trt-status", "trt-text"].forEach(id => {
    document.getElementById(id).addEventListener("input", renderTreaties);
    document.getElementById(id).addEventListener("change", renderTreaties);
  });
  renderTreaties();
}
function renderTreaties() {
  const st = document.getElementById("trt-status").value;
  const q = norm(document.getElementById("trt-text").value.trim());
  const rows = KB.treaties.filter(t => {
    if (st && t.status !== st) return false;
    if (q) {
      const hay = norm(`${t.id} ${t.name} ${t.official_number || ""} ${(t.parties_indigenous || []).join(" ")} ${(t.parties_crown || []).join(" ")} ${t.geographic_scope} ${t.area_reported} ${t.consideration_terms} ${t.disputes_and_settlements}`);
      if (!hay.includes(q)) return false;
    }
    return true;
  });
  const tbody = document.querySelector("#trt-table tbody");
  if (!rows.length) {
    tbody.innerHTML = '<tr><td colspan="6"><div class="empty-state">No treaty records match.</div></td></tr>';
    return;
  }
  tbody.innerHTML = rows.map(t => `
    <tr id="rec-${esc(t.id)}">
      <td><strong>${esc(t.id)}</strong><br/><span class="muted">${esc(t.date_signed)}</span></td>
      <td><strong>${esc(t.name)}</strong>${t.official_number ? `<br/><span class="pill">${esc(t.official_number)}</span>` : ""}</td>
      <td><strong>Indigenous:</strong> ${esc((t.parties_indigenous || []).join("; "))}<br/><strong>Crown:</strong> ${esc((t.parties_crown || []).join("; "))}</td>
      <td>${esc(t.geographic_scope)}<br/><span class="muted"><strong>Area:</strong> ${esc(t.area_reported)}</span></td>
      <td><strong>Terms:</strong> ${esc(t.consideration_terms)}<br/><strong>Disputes/Settlements:</strong> ${esc(t.disputes_and_settlements)}</td>
      <td><span class="pill">${esc(t.status.replace(/_/g, " "))}</span><br/>${citeButtons(t.source_ids)}</td>
    </tr>
  `).join("");
}

/* 5. ARCHAEOLOGY */
function initArchaeology() {
  const pSel = document.getElementById("arc-period");
  for (const p of [...new Set(KB.archaeology.map(a => a.period))]) {
    pSel.insertAdjacentHTML("beforeend", `<option value="${esc(p)}">${esc(p)}</option>`);
  }
  const wSel = document.getElementById("arc-watershed");
  for (const w of [...new Set(KB.archaeology.map(a => a.watershed).filter(Boolean))].sort()) {
    wSel.insertAdjacentHTML("beforeend", `<option value="${esc(w)}">${esc(w)}</option>`);
  }
  ["arc-period", "arc-watershed", "arc-text"].forEach(id => {
    document.getElementById(id).addEventListener("input", renderArchaeology);
    document.getElementById(id).addEventListener("change", renderArchaeology);
  });
  renderArchaeology();
}
function renderArchaeology() {
  const per = document.getElementById("arc-period").value;
  const ws = document.getElementById("arc-watershed").value;
  const q = norm(document.getElementById("arc-text").value.trim());
  const list = KB.archaeology.filter(a => {
    if (per && a.period !== per) return false;
    if (ws && a.watershed !== ws) return false;
    if (q) {
      const hay = norm(`${a.id} ${a.name} ${(a.alternate_names || []).join(" ")} ${a.borden_number || ""} ${a.cultural_affiliation} ${a.watershed} ${a.general_location} ${a.key_findings} ${a.excavation_history} ${a.chronology_notes} ${a.heritage_status}`);
      if (!hay.includes(q)) return false;
    }
    return true;
  });
  document.getElementById("arc-count").textContent = `Showing ${list.length} of ${KB.archaeology.length} archaeological site summaries.`;
  const el = document.getElementById("arc-list");
  if (!list.length) {
    el.innerHTML = '<div class="empty-state">No archaeological records match.</div>';
    return;
  }
  el.innerHTML = list.map(a => `
    <article class="card" id="rec-${esc(a.id)}">
      <div class="event-head">
        <h3 style="margin:0;">${esc(a.name)}</h3>
        <div>
          <span class="pill">${esc(a.id)}</span>
          ${a.borden_number ? `<span class="pill">Borden: ${esc(a.borden_number)}</span>` : ""}
          <span class="pill">${esc(a.period)}</span>
        </div>
      </div>
      <p class="muted" style="margin:4px 0 8px;">
        <strong>Date:</strong> ${esc(a.date_range_display)} &bull;
        <strong>Affiliation:</strong> ${esc(a.cultural_affiliation)} &bull;
        <strong>Location:</strong> ${esc(a.general_location)} (${esc(a.watershed)})
      </p>
      <p><strong>Key Findings:</strong> ${esc(a.key_findings)}</p>
      <p class="muted"><strong>Excavation History:</strong> ${esc(a.excavation_history)}</p>
      <p class="muted"><strong>Chronology Notes:</strong> ${esc(a.chronology_notes)}</p>
      <p class="muted"><strong>Heritage Status:</strong> ${esc(a.heritage_status)}</p>
      <div>${citeButtons(a.source_ids)}</div>
    </article>
  `).join("");
}

/* 6. DEMOGRAPHICS COMPARATOR */
const selectedJurisdictions = new Set();
function initDemographics() {
  const typeSel = document.getElementById("dem-type");
  for (const t of [...new Set(KB.demographics.map(d => d.source_type))].sort()) {
    typeSel.insertAdjacentHTML("beforeend", `<option value="${esc(t)}">${esc(t.replace(/_/g, " "))}</option>`);
  }
  const jurs = [...new Set(KB.demographics.map(d => d.jurisdiction))].sort();
  jurs.slice(0, 5).forEach(j => selectedJurisdictions.add(j));

  const chipsEl = document.getElementById("dem-chips");
  function renderChips() {
    chipsEl.innerHTML = jurs.map((j, idx) => {
      const sel = selectedJurisdictions.has(j);
      const col = CHART_COLORS[idx % CHART_COLORS.length];
      return `<button type="button" class="jur-chip ${sel ? "selected" : ""}" data-jur="${esc(j)}" style="${sel ? `background:${col}` : ""}">${esc(j)}</button>`;
    }).join("");
  }
  chipsEl.addEventListener("click", e => {
    const btn = e.target.closest(".jur-chip[data-jur]");
    if (!btn) return;
    const j = btn.dataset.jur;
    if (selectedJurisdictions.has(j)) selectedJurisdictions.delete(j);
    else selectedJurisdictions.add(j);
    renderChips();
    renderDemographics();
  });
  renderChips();

  ["dem-type", "dem-scale", "dem-text"].forEach(id => {
    document.getElementById(id).addEventListener("input", renderDemographics);
    document.getElementById(id).addEventListener("change", renderDemographics);
  });
  renderDemographics();
}

function renderDemographics() {
  const st = document.getElementById("dem-type").value;
  const scale = document.getElementById("dem-scale").value;
  const q = norm(document.getElementById("dem-text").value.trim());
  const rows = KB.demographics.filter(d => {
    if (st && d.source_type !== st) return false;
    if (q && !norm(`${d.jurisdiction} ${d.year} ${d.boundary_note}`).includes(q)) return false;
    return true;
  });

  // Table
  const tbody = document.querySelector("#dem-table tbody");
  tbody.innerHTML = rows.length
    ? rows.map(d => `
      <tr id="rec-${esc(d.id)}">
        <td>${esc(d.id)}</td>
        <td><strong>${esc(d.jurisdiction)}</strong></td>
        <td>${esc(d.year)}</td>
        <td style="font-family:var(--font-mono);text-align:right;">${fmtNum(d.population)}</td>
        <td><span class="pill">${esc(d.source_type.replace(/_/g, " "))}</span></td>
        <td class="muted">${esc(d.boundary_note)}</td>
        <td>${citeButtons(d.source_ids)}</td>
      </tr>
    `).join("")
    : '<tr><td colspan="7"><div class="empty-state">No demographic records match.</div></td></tr>';

  // SVG Chart + Legend
  const svg = document.getElementById("dem-svg");
  const legendEl = document.getElementById("dem-legend");
  const jursAll = [...new Set(KB.demographics.map(d => d.jurisdiction))].sort();
  if (selectedJurisdictions.size === 0) {
    legendEl.innerHTML = "";
    svg.innerHTML = `<text x="440" y="170" text-anchor="middle" fill="#64748b" font-size="14">Select one or more jurisdictions above to compare population trajectories.</text>`;
    return;
  }
  const chartRows = rows.filter(d => selectedJurisdictions.has(d.jurisdiction));
  if (!chartRows.length) {
    legendEl.innerHTML = "";
    svg.innerHTML = `<text x="440" y="170" text-anchor="middle" fill="#64748b" font-size="14">No matching census records for the selected jurisdiction(s).</text>`;
    return;
  }
  const minY = Math.min(...chartRows.map(r => r.year));
  const maxY = Math.max(...chartRows.map(r => r.year));
  const singleYear = minY === maxY;
  const spanY = Math.max(1, maxY - minY);
  const maxPop = Math.max(10, ...chartRows.map(r => r.population));
  const W = 880, H = 340, PL = 78, PR = 24, PT = 22, PB = 44;

  const yVal = pop => {
    const ratio = scale === "log"
      ? Math.log10(Math.max(1, pop)) / Math.log10(Math.max(10, maxPop))
      : pop / maxPop;
    return PT + (1 - ratio) * (H - PT - PB);
  };
  const xVal = yr => singleYear ? (PL + (W - PL - PR) / 2) : (PL + ((yr - minY) / spanY) * (W - PL - PR));

  const parts = [];
  for (let i = 0; i <= 4; i++) {
    const val = scale === "log"
      ? Math.round(Math.pow(10, (i / 4) * Math.log10(Math.max(10, maxPop))))
      : Math.round((i / 4) * maxPop);
    const y = yVal(val);
    parts.push(`<line x1="${PL}" y1="${y}" x2="${W - PR}" y2="${y}" stroke="#e6e1d6" />`);
    parts.push(`<text x="${PL - 8}" y="${y + 4}" text-anchor="end" font-size="10.5" fill="#52606d">${fmtNum(val)}</text>`);
  }
  if (singleYear) {
    const x = xVal(minY);
    parts.push(`<line x1="${x}" y1="${PT}" x2="${x}" y2="${H - PB}" stroke="#f0ece3" />`);
    parts.push(`<text x="${x}" y="${H - PB + 18}" text-anchor="middle" font-size="10.5" fill="#52606d">${minY}</text>`);
  } else {
    const tickYears = new Set();
    const ticks = Math.min(6, maxY - minY);
    for (let i = 0; i <= ticks; i++) {
      tickYears.add(Math.round(minY + (i / ticks) * spanY));
    }
    for (const yr of [...tickYears].sort((a, b) => a - b)) {
      const x = xVal(yr);
      parts.push(`<line x1="${x}" y1="${PT}" x2="${x}" y2="${H - PB}" stroke="#f0ece3" />`);
      parts.push(`<text x="${x}" y="${H - PB + 18}" text-anchor="middle" font-size="10.5" fill="#52606d">${yr}</text>`);
    }
  }

  const byJur = {};
  for (const r of chartRows) {
    (byJur[r.jurisdiction] = byJur[r.jurisdiction] || []).push(r);
  }
  const legendItems = [];
  for (const [jur, pts] of Object.entries(byJur)) {
    pts.sort((a, b) => a.year - b.year);
    const col = CHART_COLORS[Math.max(0, jursAll.indexOf(jur)) % CHART_COLORS.length];
    legendItems.push(`<span class="legend-pill" style="cursor:default;"><span class="legend-dot" style="background:${col}"></span>${esc(jur)}</span>`);
    if (pts.length > 1) {
      const pathD = pts.map((p, i) => `${i === 0 ? "M" : "L"}${xVal(p.year).toFixed(1)},${yVal(p.population).toFixed(1)}`).join(" ");
      parts.push(`<path d="${pathD}" fill="none" stroke="${col}" stroke-width="2.4" />`);
    }
    for (const p of pts) {
      parts.push(`<circle cx="${xVal(p.year).toFixed(1)}" cy="${yVal(p.population).toFixed(1)}" r="4.5" fill="${col}" stroke="#fff" stroke-width="1.2"><title>${esc(jur)} (${p.year}): ${fmtNum(p.population)}</title></circle>`);
    }
  }
  legendEl.innerHTML = legendItems.join("");
  svg.innerHTML = parts.join("");
}

/* 7. DISPUTES & MYTHS */
function initDisputes() {
  const sel = document.getElementById("dsp-cat");
  for (const c of [...new Set(KB.disputes.map(d => d.category))].sort()) {
    sel.insertAdjacentHTML("beforeend", `<option value="${esc(c)}">${esc(c.replace(/_/g, " "))}</option>`);
  }
  ["dsp-cat", "dsp-text"].forEach(id => {
    document.getElementById(id).addEventListener("input", renderDisputes);
    document.getElementById(id).addEventListener("change", renderDisputes);
  });
  renderDisputes();
}
function renderDisputes() {
  const cat = document.getElementById("dsp-cat").value;
  const q = norm(document.getElementById("dsp-text").value.trim());
  const list = KB.disputes.filter(d => {
    if (cat && d.category !== cat) return false;
    if (q) {
      const cpText = (d.competing_positions || []).map(p => `${p.position} ${p.evidence} ${p.proponents}`).join(" ");
      const hay = norm(`${d.id} ${d.title} ${d.era} ${d.claim_or_question} ${cpText} ${d.current_scholarly_consensus} ${d.open_questions}`);
      if (!hay.includes(q)) return false;
    }
    return true;
  });
  document.getElementById("dsp-count").textContent = `Showing ${list.length} of ${KB.disputes.length} historiographical disputes and debunked myths.`;
  const el = document.getElementById("dsp-list");
  if (!list.length) {
    el.innerHTML = '<div class="empty-state">No disputes match.</div>';
    return;
  }
  el.innerHTML = list.map(d => `
    <article class="card" id="rec-${esc(d.id)}">
      <div class="event-head">
        <h3 style="margin:0;">${esc(d.title)}</h3>
        <div><span class="pill">${esc(d.id)}</span><span class="pill">${esc(d.category.replace(/_/g, " "))}</span><span class="pill">${esc(d.era)}</span></div>
      </div>
      <p><strong>Claim / Question:</strong> ${esc(d.claim_or_question)}</p>
      ${(d.competing_positions || []).map((p, idx) => `
        <div class="position-box">
          <strong>Position ${idx + 1}:</strong> ${esc(p.position)}<br/>
          <span class="muted"><strong>Evidence:</strong> ${esc(p.evidence)} &bull; <strong>Proponents:</strong> ${esc(Array.isArray(p.proponents) ? p.proponents.join(", ") : p.proponents)}</span>
        </div>
      `).join("")}
      <div class="consensus-box">
        <strong>Current Scholarly Consensus:</strong> ${esc(d.current_scholarly_consensus)}
      </div>
      <p class="muted"><strong>Open Questions:</strong> ${esc(d.open_questions)}</p>
      <div>${citeButtons(d.source_ids)}</div>
    </article>
  `).join("");
}

/* 8. ENTITIES */
function initEntities() {
  const sel = document.getElementById("ent-type");
  for (const t of [...new Set(KB.entities.map(e => e.entity_type))].sort()) {
    sel.insertAdjacentHTML("beforeend", `<option value="${esc(t)}">${esc(t.replace(/_/g, " "))}</option>`);
  }
  ["ent-type", "ent-text"].forEach(id => {
    document.getElementById(id).addEventListener("input", renderEntities);
    document.getElementById(id).addEventListener("change", renderEntities);
  });
  renderEntities();
}
function renderEntities() {
  const et = document.getElementById("ent-type").value;
  const q = norm(document.getElementById("ent-text").value.trim());
  const list = KB.entities.filter(e => {
    if (et && e.entity_type !== et) return false;
    if (q) {
      const hay = norm(`${e.id} ${e.name} ${e.role} ${e.lifespan_or_active} ${e.biography_or_summary} ${e.corridor_connection}`);
      if (!hay.includes(q)) return false;
    }
    return true;
  });
  document.getElementById("ent-count").textContent = `Showing ${list.length} of ${KB.entities.length} entities.`;
  const el = document.getElementById("ent-list");
  if (!list.length) {
    el.innerHTML = '<div class="empty-state">No entities match.</div>';
    return;
  }
  el.innerHTML = list.map(e => `
    <article class="card entity-card-clickable" id="rec-${esc(e.id)}" data-entid="${esc(e.id)}">
      <div class="event-head">
        <h3 style="margin:0;">${esc(e.name)}</h3>
        <div>
          <span class="pill">${esc(e.id)}</span>
          <span class="pill">${esc(e.entity_type.replace(/_/g, " "))}</span>
          <button type="button" class="btn open-ent-dossier" data-entid="${esc(e.id)}" style="padding:3px 9px;font-size:0.78rem;">Open Dossier</button>
        </div>
      </div>
      <p class="muted" style="margin:4px 0 8px;"><strong>Active:</strong> ${esc(e.lifespan_or_active)} &bull; <strong>Role:</strong> ${esc(e.role)}</p>
      <p>${esc(e.biography_or_summary)}</p>
      <p class="muted"><strong>Corridor Connection:</strong> ${esc(e.corridor_connection)}</p>
      <div>${citeButtons(e.source_ids)}</div>
    </article>
  `).join("");
  el.querySelectorAll(".entity-card-clickable").forEach(card => {
    card.addEventListener("click", ev => {
      if (ev.target.closest(".cite-chip")) return;
      openEntityDossier(card.getAttribute("data-entid"));
    });
  });
}

/* 9. ERA VOLUMES, GAZETTEERS & THEMATIC MONOGRAPHS */
function _renderDocView(viewEl, doc) {
  viewEl.innerHTML = `
    <div style="margin-bottom:12px;">
      <span class="pill">${esc(doc.category)}</span>
      <span class="pill">${esc(doc.rel_path)}</span>
      <span class="pill">${fmtNum(doc.word_count)} words</span>
      <span class="pill">${(doc.source_ids || []).length} unique sources</span>
    </div>
    <div class="chapter-body">${doc.html}</div>
  `;
}

function initChapters() {
  const listEl = document.getElementById("chapter-list");
  const viewEl = document.getElementById("chapter-view");
  const coreDocs = KB.docs.filter(d => d.category !== "themes");
  if (!coreDocs.length) {
    listEl.innerHTML = '<p class="muted">No era volumes or gazetteers present yet.</p>';
    viewEl.innerHTML = '<div class="empty-state">Era volumes and gazetteers under <code>docs/eras/</code> and <code>docs/gazetteer/</code> will appear here.</div>';
  } else {
    const eraDocs = coreDocs.filter(d => d.category === "eras");
    const gazDocs = coreDocs.filter(d => d.category !== "eras");
    const renderBtn = d => `
      <button type="button" data-slug="${esc(d.slug)}">
        <div>${esc(d.title)}</div>
        <div class="muted" style="font-size:0.75rem;">${esc(d.category)} &bull; ${fmtNum(d.word_count)} words &bull; ${(d.source_ids || []).length} citations</div>
      </button>
    `;
    let html = "";
    if (eraDocs.length) html += `<div class="chapter-group-lbl">Era Volumes (${eraDocs.length})</div>` + eraDocs.map(renderBtn).join("");
    if (gazDocs.length) html += `<div class="chapter-group-lbl">Gazetteers &amp; Guides (${gazDocs.length})</div>` + gazDocs.map(renderBtn).join("");
    listEl.innerHTML = html;

    function openChapter(slug) {
      const doc = coreDocs.find(x => x.slug === slug);
      if (!doc) return;
      listEl.querySelectorAll("button").forEach(b => b.classList.toggle("active", b.dataset.slug === slug));
      _renderDocView(viewEl, doc);
    }
    listEl.addEventListener("click", e => {
      const btn = e.target.closest("button[data-slug]");
      if (btn) openChapter(btn.dataset.slug);
    });
    openChapter(coreDocs[0].slug);
    window._openChapter = openChapter;
  }

  // Thematic Monographs (docs/themes/)
  const tListEl = document.getElementById("themes-list");
  const tViewEl = document.getElementById("themes-view");
  const themeDocs = KB.docs.filter(d => d.category === "themes");
  if (!themeDocs.length) {
    tListEl.innerHTML = '<p class="muted">No thematic monographs loaded yet.</p>';
    tViewEl.innerHTML = '<div class="empty-state">Deep-dive thematic monographs under <code>docs/themes/</code> will appear here automatically upon rebuild.</div>';
  } else {
    tListEl.innerHTML = themeDocs.map(d => `
      <button type="button" data-slug="${esc(d.slug)}">
        <div>${esc(d.title)}</div>
        <div class="muted" style="font-size:0.75rem;">monograph &bull; ${fmtNum(d.word_count)} words &bull; ${(d.source_ids || []).length} citations</div>
      </button>
    `).join("");
    function openMonograph(slug) {
      const doc = themeDocs.find(x => x.slug === slug);
      if (!doc) return;
      tListEl.querySelectorAll("button").forEach(b => b.classList.toggle("active", b.dataset.slug === slug));
      _renderDocView(tViewEl, doc);
    }
    tListEl.addEventListener("click", e => {
      const btn = e.target.closest("button[data-slug]");
      if (btn) openMonograph(btn.dataset.slug);
    });
    openMonograph(themeDocs[0].slug);
    window._openMonograph = openMonograph;
  }
}

/* 10. BIBLIOGRAPHY */
function initBibliography() {
  const tSel = document.getElementById("bib-tier");
  for (const t of ["tier1_primary", "tier2_scholarly", "tier3_official", "tier4_reference"]) {
    tSel.insertAdjacentHTML("beforeend", `<option value="${t}">${esc(TIER_LABELS[t])}</option>`);
  }
  const stSel = document.getElementById("bib-type");
  for (const st of [...new Set(KB.sources.map(s => s.source_type))].sort()) {
    stSel.insertAdjacentHTML("beforeend", `<option value="${esc(st)}">${esc(st.replace(/_/g, " "))}</option>`);
  }
  ["bib-tier", "bib-type", "bib-text"].forEach(id => {
    document.getElementById(id).addEventListener("input", renderBibliography);
    document.getElementById(id).addEventListener("change", renderBibliography);
  });
  renderBibliography();
}
function renderBibliography() {
  const tier = document.getElementById("bib-tier").value;
  const st = document.getElementById("bib-type").value;
  const q = norm(document.getElementById("bib-text").value.trim());
  const list = KB.sources.filter(s => {
    if (tier && s.tier !== tier) return false;
    if (st && s.source_type !== st) return false;
    if (q) {
      const hay = norm(`${s.id} ${s.title} ${(s.authors || []).join(" ")} ${s.year} ${s.publisher} ${s.identifier || ""} ${s.notes}`);
      if (!hay.includes(q)) return false;
    }
    return true;
  });
  document.getElementById("bib-count").textContent = `Showing ${list.length} of ${KB.sources.length} bibliographic sources.`;
  const el = document.getElementById("bib-list");
  if (!list.length) {
    el.innerHTML = '<div class="empty-state">No sources match.</div>';
    return;
  }
  el.innerHTML = list.map(s => {
    const href = safeHref(s.url);
    const linkHtml = href
      ? ` <a href="${esc(href)}" target="_blank" rel="noopener noreferrer">Link</a>`
      : (s.url ? ` <code>${esc(s.url)}</code>` : "");
    return `
    <article class="card" style="padding:14px 16px;" id="rec-${esc(s.id)}">
      <div class="event-head">
        <strong>${esc(s.id)} &mdash; ${esc(s.title)}</strong>
        <div>
          <span class="pill">${esc(TIER_LABELS[s.tier] || s.tier)}</span>
          <span class="pill">${esc(s.source_type)}</span>
          <span class="pill">${SOURCE_CITE_COUNT[s.id] || 0} citation(s)</span>
        </div>
      </div>
      <p class="muted" style="margin:4px 0;">
        ${esc((s.authors || []).join("; "))} (${esc(s.year)}). <em>${esc(s.publisher)}</em>.
        ${s.identifier ? ` Identifier: <code>${esc(s.identifier)}</code>.` : ""}
        ${linkHtml}
      </p>
      <p style="margin:4px 0 0;font-size:0.88rem;">${esc(s.notes)}</p>
    </article>
  `;
  }).join("");
}

/* 11. INSTANT GLOBAL SEARCH */
const SEARCH_INDEX = [];
function buildSearchIndex() {
  const push = item => {
    item.normHay = norm(`${item.id} ${item.title} ${item.body}`);
    SEARCH_INDEX.push(item);
  };
  for (const e of KB.events) push({ type: "Event", tab: "timeline", id: e.id, title: `${e.date_display} — ${e.title}`, body: `${e.summary} ${e.significance} ${(e.place_names || []).join(" ")} ${(e.themes || []).join(" ")}` });
  for (const p of KB.places) push({ type: "Place", tab: "map", id: p.id, title: `${p.name} (${p.place_type})`, body: `${(p.alternate_names || []).join(" ")} ${p.watershed} ${p.municipality_modern} ${p.historic_jurisdiction} ${p.era_active} ${p.description}` });
  for (const t of KB.treaties) push({ type: "Treaty", tab: "treaties", id: t.id, title: `${t.name} (${t.date_signed})`, body: `${t.official_number || ""} ${(t.parties_indigenous || []).join(" ")} ${(t.parties_crown || []).join(" ")} ${t.geographic_scope} ${t.area_reported} ${t.consideration_terms} ${t.disputes_and_settlements}` });
  for (const a of KB.archaeology) push({ type: "Archaeology", tab: "archaeology", id: a.id, title: `${a.name} (${a.period})`, body: `${(a.alternate_names || []).join(" ")} ${a.borden_number || ""} ${a.cultural_affiliation} ${a.watershed} ${a.general_location} ${a.key_findings} ${a.excavation_history} ${a.chronology_notes} ${a.heritage_status}` });
  for (const e of KB.entities) push({ type: "Entity", tab: "entities", id: e.id, title: `${e.name} (${e.entity_type})`, body: `${e.lifespan_or_active} ${e.role} ${e.biography_or_summary} ${e.corridor_connection}` });
  for (const d of KB.demographics) push({ type: "Demographics", tab: "demographics", id: d.id, title: `${d.jurisdiction} (${d.year}): ${fmtNum(d.population)}`, body: `${d.source_type} ${d.boundary_note}` });
  for (const d of KB.disputes) {
    const posText = (d.competing_positions || []).map(p => `${p.position} ${p.evidence} ${p.proponents}`).join(" ");
    push({ type: "Dispute", tab: "disputes", id: d.id, title: d.title, body: `${d.era} ${d.claim_or_question} ${posText} ${d.current_scholarly_consensus} ${d.open_questions}` });
  }
  for (const s of KB.sources) push({ type: "Source", tab: "bibliography", id: s.id, title: `${s.id} — ${s.title}`, body: `${(s.authors || []).join(" ")} ${s.year} ${s.publisher} ${s.identifier || ""} ${s.source_type} ${s.tier} ${s.notes}` });
  for (const doc of KB.docs) {
    const isTheme = doc.category === "themes";
    const label = isTheme ? "Monograph" : (doc.category === "eras" ? "Era Volume" : "Gazetteer");
    const tab = isTheme ? "themes" : "chapters";
    for (const sec of (doc.sections || [])) {
      push({ type: label, tab, id: doc.slug, title: `${doc.title} — ${sec.heading}`, body: sec.search_text, excerpt: sec.excerpt });
    }
  }
}

function resetTabFilters(tab) {
  if (tab === "timeline") {
    ["tl-era", "tl-theme", "tl-conf", "tl-from", "tl-to", "tl-text"].forEach(id => { document.getElementById(id).value = ""; });
    renderTimeline();
  } else if (tab === "treaties") {
    ["trt-status", "trt-text"].forEach(id => { document.getElementById(id).value = ""; });
    renderTreaties();
  } else if (tab === "archaeology") {
    ["arc-period", "arc-watershed", "arc-text"].forEach(id => { document.getElementById(id).value = ""; });
    renderArchaeology();
  } else if (tab === "demographics") {
    ["dem-type", "dem-text"].forEach(id => { document.getElementById(id).value = ""; });
    renderDemographics();
  } else if (tab === "disputes") {
    ["dsp-cat", "dsp-text"].forEach(id => { document.getElementById(id).value = ""; });
    renderDisputes();
  } else if (tab === "entities") {
    ["ent-type", "ent-text"].forEach(id => { document.getElementById(id).value = ""; });
    renderEntities();
  } else if (tab === "bibliography") {
    ["bib-tier", "bib-type", "bib-text"].forEach(id => { document.getElementById(id).value = ""; });
    renderBibliography();
  }
}

const searchInput = document.getElementById("global-search");
const searchTabBtn = document.getElementById("search-tab-btn");
document.addEventListener("keydown", e => {
  if (e.key === "/" && document.activeElement !== searchInput && !["INPUT", "TEXTAREA", "SELECT"].includes(document.activeElement.tagName)) {
    e.preventDefault();
    searchInput.focus();
  }
});

searchInput.addEventListener("input", () => {
  const raw = searchInput.value.trim();
  if (!raw) {
    searchTabBtn.style.display = "none";
    const searchPanel = document.getElementById("panel-search");
    if (searchPanel.classList.contains("active")) {
      switchTab(lastNonSearchTab || "overview");
    }
    return;
  }
  const terms = norm(raw).split(/\s+/).filter(Boolean);
  const hits = SEARCH_INDEX.filter(item => terms.every(t => item.normHay.includes(t))).slice(0, 80);

  searchTabBtn.style.display = "";
  searchTabBtn.textContent = `Search (${hits.length})`;
  switchTab("search");
  document.getElementById("search-heading").textContent = `Search results for "${raw}" (${hits.length}${hits.length === 80 ? "+" : ""})`;
  const resEl = document.getElementById("search-results");
  if (!hits.length) {
    resEl.innerHTML = '<div class="empty-state">No matches across the knowledge base.</div>';
    return;
  }
  resEl.innerHTML = hits.map((h, idx) => `
    <div style="padding:10px 0;border-bottom:1px solid var(--border);display:flex;justify-content:space-between;gap:12px;align-items:start;">
      <div>
        <span class="pill">${esc(h.type)}</span> <strong>${esc(h.title)}</strong>
        <p class="muted" style="margin:4px 0 0;">${esc((h.excerpt || h.body).slice(0, 220))}...</p>
      </div>
      <button type="button" class="btn search-jump" data-idx="${idx}">Open</button>
    </div>
  `).join("");
  resEl.querySelectorAll(".search-jump").forEach(btn => {
    btn.addEventListener("click", () => {
      const hit = hits[Number(btn.dataset.idx)];
      switchTab(hit.tab);
      if (hit.tab === "map") {
        const place = KB.places.find(x => x.id === hit.id);
        if (place) {
          activePlaceTypes.add(place.place_type);
          document.querySelectorAll(".legend-pill").forEach(pill => {
            if (pill.dataset.ptype === place.place_type) pill.classList.remove("off");
          });
          document.getElementById("map-search").value = "";
          document.getElementById("map-watershed").value = "";
          selectedPlaceId = place.id;
          inspectPlace(place);
          renderMap();
        }
      } else if (hit.tab === "chapters" && window._openChapter) {
        window._openChapter(hit.id);
      } else if (hit.tab === "themes" && window._openMonograph) {
        window._openMonograph(hit.id);
      } else if (hit.tab === "entities") {
        let target = document.getElementById(`rec-${hit.id}`);
        if (!target) {
          resetTabFilters("entities");
          target = document.getElementById(`rec-${hit.id}`);
        }
        if (target) target.scrollIntoView({ behavior: "smooth", block: "center" });
        openEntityDossier(hit.id);
      } else {
        let target = document.getElementById(`rec-${hit.id}`);
        if (!target) {
          resetTabFilters(hit.tab);
          target = document.getElementById(`rec-${hit.id}`);
        }
        if (target) target.scrollIntoView({ behavior: "smooth", block: "center" });
      }
    });
  });
});

/* Bootstrap */
renderOverview();
initMapControls();
renderMap();
initTimeline();
initTreaties();
initArchaeology();
initDemographics();
initDisputes();
initEntities();
initChapters();
initBibliography();
buildSearchIndex();
</script>
</body>
</html>
"""


def build_site(root: Path, *, out_html: Path | None = None) -> Path:
    """Build the self-contained offline static explorer HTML file."""
    root = root.resolve()
    out_html = (out_html or (root / "dist" / "site" / "index.html")).resolve()
    corpus = load_corpus(root)
    payload = _prepare_site_payload(corpus)
    embedded_json = _safe_embed_json(payload)
    html_output = HTML_TEMPLATE.replace("__GENGTA_DATA_JSON__", embedded_json)

    out_html.parent.mkdir(parents=True, exist_ok=True)
    out_html.write_text(html_output, encoding="utf-8")
    return out_html


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    parser = argparse.ArgumentParser(
        description="Build offline, zero-CDN static HTML explorer at dist/site/index.html."
    )
    parser.add_argument(
        "--root",
        type=Path,
        default=Path(__file__).resolve().parent.parent,
        help="Path to GENGTA repository root.",
    )
    parser.add_argument(
        "--out",
        type=Path,
        default=None,
        help="Output HTML file path (default: dist/site/index.html).",
    )
    parser.add_argument(
        "--web-dir",
        type=Path,
        default=None,
        help="Optional directory to also build the multi-asset public website (e.g., dist/web).",
    )
    parser.add_argument("--quiet", action="store_true", help="Suppress summary output.")
    args = parser.parse_args(argv)

    out_path = build_site(args.root, out_html=args.out)
    if not args.quiet:
        size_kb = out_path.stat().st_size / 1024.0
        print(f"Built offline GENGTA explorer: {out_path} ({size_kb:.1f} KiB)")
    if args.web_dir is not None:
        from build_web import build_web  # noqa: E402

        summary = build_web(args.root, web_dir=args.web_dir)
        if not args.quiet:
            print(
                f"Built multi-asset GENGTA web site: {summary['web_dir']} "
                f"({summary['total_files']} files, {summary['chapters_written']} lazy chapters)"
            )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
