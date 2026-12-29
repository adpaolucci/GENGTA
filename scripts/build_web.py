#!/usr/bin/env python3
"""Build the production, multi-asset, zero-CDN public website in dist/web/.

Produces:
  - dist/web/index.html                 (zero inline scripts; semantic HTML5, WCAG AA, light/dark)
  - dist/web/assets/theme-init.js       (render-blocking non-inline FOUC-prevention script)
  - dist/web/assets/styles.css          (color-scheme: light dark, light-dark(), focus-visible, print)
  - dist/web/assets/app.js              (SPA with hash deep-links, lazy chapter loading, SVG Map v2,
                                         Place/Entity Dossiers, Chicago/BibTeX export, Open Data tab)
  - dist/web/favicon.svg                (corridor emblem icon)
  - dist/web/og-card.svg                (1200x630 Open Graph preview graphic)
  - dist/web/robots.txt & sitemap.xml   (canonical https://gengta.eyeeh.ca/)
  - dist/web/_headers                   (Cloudflare Workers Static Assets security & cache headers)
  - dist/web/data/core.json             (fast initial payload + compact chapter search index)
  - dist/web/data/chapters/<slug>.json  (all rendered Era Volumes, Gazetteers & Thematic Monographs)
  - dist/web/downloads/*                (gengta.sqlite, places.geojson, bibliography.bib, Almanac,
                                         8 RFC 4180 CSVs, gengta-offline.html)

Stdlib-only (Python 3.13+). Zero external dependencies, zero CDN assets.
"""

from __future__ import annotations

import argparse
import json
import re
import shutil
import sys
from pathlib import Path
from typing import Any

_SCRIPTS_DIR = Path(__file__).resolve().parent
if str(_SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS_DIR))

from build_db import build_database, load_corpus  # noqa: E402
from build_site import build_site, render_markdown_to_html  # noqa: E402
from export_kb import export_all  # noqa: E402

SITE_ORIGIN = "https://gengta.eyeeh.ca"
GITHUB_REPO_URL = "https://github.com/adpaolucci/GENGTA"
CF_MAX_ASSET_BYTES = 25 * 1024 * 1024  # Cloudflare Workers Static Assets 25 MiB per-file limit

FAVICON_SVG = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64" role="img" aria-label="GENGTA Emblem">
  <rect width="64" height="64" rx="14" fill="#13293d"/>
  <path d="M10 15 C22 10, 42 10, 54 15 L54 22 C44 26, 20 26, 10 22 Z" fill="#63a4cc"/>
  <path d="M8 31 C20 26, 44 26, 56 31 L56 39 C44 35, 20 35, 8 39 Z" fill="#9fb27d"/>
  <path d="M8 47 C22 43, 42 43, 56 47 L56 54 L8 54 Z" fill="#4f8fb8"/>
  <path d="M31 18 C30 28, 34 36, 32 48" fill="none" stroke="#e2b96f" stroke-width="3" stroke-linecap="round" stroke-dasharray="3 3"/>
  <circle cx="31" cy="18" r="3" fill="#f6f4ef"/>
  <circle cx="32" cy="48" r="3" fill="#f6f4ef"/>
</svg>
"""


def _make_og_card_svg(manifest: dict[str, Any]) -> str:
    c = manifest["counts"]
    total_records = (
        c["sources"]
        + c["events"]
        + c["places"]
        + c["treaties"]
        + c["archaeology"]
        + c["entities"]
        + c["demographics"]
        + c["disputes"]
    )
    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1200 630" width="1200" height="630" role="img" aria-label="GENGTA — Historical Reference and Knowledge Base for the Lake Ontario to Lake Simcoe Corridor">
  <defs>
    <linearGradient id="bg" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0%" stop-color="#102538"/>
      <stop offset="60%" stop-color="#1a4661"/>
      <stop offset="100%" stop-color="#225750"/>
    </linearGradient>
  </defs>
  <rect width="1200" height="630" fill="url(#bg)"/>
  <rect x="36" y="36" width="1128" height="558" rx="18" fill="none" stroke="#c9a96e" stroke-opacity="0.55" stroke-width="2"/>
  <g transform="translate(835, 95)" opacity="0.92">
    <rect x="0" y="0" width="290" height="440" rx="14" fill="#0d1e2d" stroke="#4f84a3" stroke-width="1.5"/>
    <path d="M75 55 C120 35, 210 40, 235 88 C220 132, 165 148, 128 135 C95 124, 68 95, 75 55 Z" fill="#63a4cc" fill-opacity="0.72"/>
    <path d="M22 215 C95 198, 195 196, 268 212 L268 248 C195 234, 95 236, 22 252 Z" fill="#9fb27d" fill-opacity="0.72"/>
    <path d="M18 355 C95 332, 185 322, 272 342 L272 426 L18 426 Z" fill="#5291b8" fill-opacity="0.78"/>
    <path d="M134 134 C126 195, 138 258, 122 340" fill="none" stroke="#e2b96f" stroke-width="4" stroke-dasharray="7 6"/>
    <circle cx="134" cy="134" r="7" fill="#f6f4ef"/>
    <circle cx="122" cy="340" r="7" fill="#f6f4ef"/>
    <text x="145" y="96" text-anchor="middle" font-family="Georgia,serif" font-size="14" fill="#e8f3fa" letter-spacing="2">LAKE SIMCOE</text>
    <text x="145" y="232" text-anchor="middle" font-family="sans-serif" font-size="11" font-weight="700" fill="#102538" letter-spacing="1.4">OAK RIDGES MORAINE</text>
    <text x="145" y="395" text-anchor="middle" font-family="Georgia,serif" font-size="15" fill="#e8f3fa" letter-spacing="2">LAKE ONTARIO</text>
  </g>
  <text x="82" y="128" font-family="sans-serif" font-size="20" font-weight="700" fill="#e2b96f" letter-spacing="3">GENGTA.EYEEH.CA</text>
  <text x="82" y="210" font-family="Georgia,serif" font-size="64" font-weight="700" fill="#ffffff">GENGTA</text>
  <text x="82" y="264" font-family="Georgia,serif" font-size="28" fill="#d9e7f2">Historical Atlas &amp; Knowledge Base for the</text>
  <text x="82" y="302" font-family="Georgia,serif" font-size="28" fill="#d9e7f2">Lake Ontario&#x2013;Lake Simcoe Corridor</text>
  <text x="82" y="352" font-family="sans-serif" font-size="21" fill="#b7cfdf">Precambrian Deep Time (~1.3 Ga) through 2026 &#x2022; SHA-256 Verified</text>
  <g transform="translate(82, 412)" font-family="sans-serif">
    <rect x="0" y="0" width="204" height="84" rx="10" fill="#ffffff" fill-opacity="0.1"/>
    <text x="16" y="40" font-size="25" font-weight="700" fill="#ffffff">{c['doc_chapters']:,} Volumes</text>
    <text x="16" y="66" font-size="14" fill="#cbd9e6">{c['doc_words']:,} words</text>
    <rect x="220" y="0" width="204" height="84" rx="10" fill="#ffffff" fill-opacity="0.1"/>
    <text x="236" y="40" font-size="25" font-weight="700" fill="#ffffff">{c['sources']:,} Sources</text>
    <text x="236" y="66" font-size="14" fill="#cbd9e6">{total_records:,} structured records</text>
    <rect x="440" y="0" width="286" height="84" rx="10" fill="#ffffff" fill-opacity="0.1"/>
    <text x="456" y="39" font-size="19.5" font-weight="700" fill="#ffffff">{c['events']:,} Events &amp; {c['places']:,} Places</text>
    <text x="456" y="66" font-size="14" fill="#cbd9e6">Open SQLite, GeoJSON, CSV &amp; BibTeX</text>
  </g>
</svg>
"""


THEME_INIT_JS = """(function () {
  try {
    var stored = localStorage.getItem("gengta-color-scheme");
    var scheme = stored === "light" || stored === "dark" ? stored : "light dark";
    var meta = document.querySelector('meta[name="color-scheme"]');
    if (meta) meta.setAttribute("content", scheme);
    if (stored === "light" || stored === "dark") {
      document.documentElement.setAttribute("data-theme", stored);
    }
  } catch (_) {
    /* Storage disabled: follow system color-scheme gracefully */
  }
})();
"""


HEADERS_CONTENT = """/*
  X-Content-Type-Options: nosniff
  X-Frame-Options: DENY
  Referrer-Policy: strict-origin-when-cross-origin
  Permissions-Policy: accelerometer=(), camera=(), geolocation=(), gyroscope=(), magnetometer=(), microphone=(), payment=(), usb=()
  Content-Security-Policy: default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; font-src 'self'; connect-src 'self'; object-src 'none'; base-uri 'self'; form-action 'self'; frame-ancestors 'none'; upgrade-insecure-requests
  Cache-Control: public, max-age=300, stale-while-revalidate=3600

/assets/*
  Cache-Control: public, max-age=3600, stale-while-revalidate=86400

/data/*
  Cache-Control: public, max-age=1800, stale-while-revalidate=86400

/downloads/*
  Cache-Control: public, max-age=3600

/downloads/gengta-offline.html
  Content-Disposition: attachment; filename="gengta-offline.html"
  Content-Security-Policy: default-src 'self'; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; object-src 'none'; frame-ancestors 'none'
"""


ROBOTS_TXT = f"""User-agent: *
Allow: /

Sitemap: {SITE_ORIGIN}/sitemap.xml
"""


def _make_sitemap_xml(built_date: str) -> str:
    urls = [
        f"{SITE_ORIGIN}/",
        f"{SITE_ORIGIN}/downloads/places.geojson",
        f"{SITE_ORIGIN}/downloads/bibliography.bib",
        f"{SITE_ORIGIN}/downloads/GENGTA-Chronology-Almanac.md",
    ]
    items = "\n".join(
        f"  <url>\n    <loc>{u}</loc>\n    <lastmod>{built_date}</lastmod>\n  </url>"
        for u in urls
    )
    return (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
        f"{items}\n"
        "</urlset>\n"
    )


WEB_STYLES_CSS = r"""/* GENGTA Public Atlas Stylesheet — Zero CDN, Native Light/Dark, WCAG AA */
:root {
  color-scheme: light dark;
  --bg: #f6f4ef;
  --surface: #ffffff;
  --surface-alt: #efebe2;
  --ink: #18232e;
  --ink-muted: #4b5a68;
  --border: #d5cfc2;
  --accent: #1b4d6b;
  --accent-ink: #ffffff;
  --accent-light: #e5eff5;
  --accent-2: #2e643a;
  --accent-warn: #944416;
  --gold: #c9a96e;
  --notice-bg: #fdf5e8;
  --notice-border: #e0bd88;
  --consensus-bg: #ebf5ee;
  --map-land: #f5f3ec;
  --map-frame: #b5ae9d;
  --map-grid: #e1dcd0;
  --map-water: #c7e1f0;
  --map-water-stroke: #568eb3;
  --map-moraine: #d8dec6;
  --map-moraine-stroke: #7f9162;
  --map-label: #18232e;
  --map-label-halo: #f5f3ec;
  --radius: 10px;
  --shadow: 0 2px 10px rgba(20, 32, 44, 0.07);
  --font-sans: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, "Helvetica Neue", Arial, sans-serif;
  --font-serif: Georgia, "Times New Roman", Cambria, serif;
  --font-mono: ui-monospace, SFMono-Regular, Consolas, "Liberation Mono", Menlo, monospace;
}

:root:has(> head > meta[name="color-scheme"][content="dark"]) {
  color-scheme: dark;
}
:root:has(> head > meta[name="color-scheme"][content="light"]) {
  color-scheme: light;
}

@supports (color: light-dark(white, black)) {
  :root {
    --bg: light-dark(#f6f4ef, #10171f);
    --surface: light-dark(#ffffff, #17212c);
    --surface-alt: light-dark(#efebe2, #1f2c3a);
    --ink: light-dark(#18232e, #e8eef5);
    --ink-muted: light-dark(#4b5a68, #a7b6c6);
    --border: light-dark(#d5cfc2, #2f3f50);
    --accent: light-dark(#1b4d6b, #6cb2db);
    --accent-ink: light-dark(#ffffff, #0d161f);
    --accent-light: light-dark(#e5eff5, #1b3145);
    --accent-2: light-dark(#2e643a, #6dc082);
    --accent-warn: light-dark(#944416, #eba06b);
    --notice-bg: light-dark(#fdf5e8, #2c2116);
    --notice-border: light-dark(#e0bd88, #70502c);
    --consensus-bg: light-dark(#ebf5ee, #182b20);
    --map-land: light-dark(#f5f3ec, #1b242e);
    --map-frame: light-dark(#b5ae9d, #3d4f62);
    --map-grid: light-dark(#e1dcd0, #283645);
    --map-water: light-dark(#c7e1f0, #193850);
    --map-water-stroke: light-dark(#568eb3, #4a82a8);
    --map-moraine: light-dark(#d8dec6, #283629);
    --map-moraine-stroke: light-dark(#7f9162, #658059);
    --map-label: light-dark(#18232e, #e8eef5);
    --map-label-halo: light-dark(#f5f3ec, #1b242e);
    --shadow: light-dark(0 2px 10px rgba(20, 32, 44, 0.07), 0 2px 14px rgba(0, 0, 0, 0.35));
  }
}

/* Fallback for browsers without light-dark() */
@supports not (color: light-dark(white, black)) {
  @media (prefers-color-scheme: dark) {
    :root:not([data-theme="light"]) {
      --bg: #10171f; --surface: #17212c; --surface-alt: #1f2c3a;
      --ink: #e8eef5; --ink-muted: #a7b6c6; --border: #2f3f50;
      --accent: #6cb2db; --accent-ink: #0d161f; --accent-light: #1b3145;
      --accent-2: #6dc082; --accent-warn: #eba06b;
      --notice-bg: #2c2116; --notice-border: #70502c; --consensus-bg: #182b20;
      --map-land: #1b242e; --map-frame: #3d4f62; --map-grid: #283645;
      --map-water: #193850; --map-water-stroke: #4a82a8;
      --map-moraine: #283629; --map-moraine-stroke: #658059;
      --map-label: #e8eef5; --map-label-halo: #1b242e;
    }
  }
  :root[data-theme="dark"] {
    --bg: #10171f; --surface: #17212c; --surface-alt: #1f2c3a;
    --ink: #e8eef5; --ink-muted: #a7b6c6; --border: #2f3f50;
    --accent: #6cb2db; --accent-ink: #0d161f; --accent-light: #1b3145;
    --accent-2: #6dc082; --accent-warn: #eba06b;
    --notice-bg: #2c2116; --notice-border: #70502c; --consensus-bg: #182b20;
    --map-land: #1b242e; --map-frame: #3d4f62; --map-grid: #283645;
    --map-water: #193850; --map-water-stroke: #4a82a8;
    --map-moraine: #283629; --map-moraine-stroke: #658059;
    --map-label: #e8eef5; --map-label-halo: #1b242e;
  }
}

* { box-sizing: border-box; }
html { scroll-behavior: smooth; }
body {
  margin: 0;
  font-family: var(--font-sans);
  color: var(--ink);
  background: var(--bg);
  line-height: 1.58;
}
body:has(dialog[open]) { overflow: hidden; }

a { color: var(--accent); }
a:hover { text-decoration-thickness: 2px; }

:where(a, button, input, select, summary, [tabindex]):focus-visible {
  outline: 3px solid var(--gold);
  outline-offset: 2px;
}

.visually-hidden:where(:not(:focus-within, :active)) {
  position: absolute !important;
  clip-path: inset(50%) !important;
  overflow: hidden !important;
  width: 1px !important;
  height: 1px !important;
  margin: -1px !important;
  padding: 0 !important;
  border: 0 !important;
  white-space: nowrap !important;
}
.skip-link:focus-visible {
  position: fixed;
  top: 10px;
  left: 10px;
  z-index: 1000;
  background: #13293d;
  color: #ffffff;
  padding: 10px 16px;
  border-radius: 8px;
  text-decoration: none;
  font-weight: 700;
  box-shadow: 0 4px 16px rgba(0, 0, 0, 0.35);
}

header.topbar {
  background: linear-gradient(135deg, #102538 0%, #1b4b69 65%, #225852 100%);
  color: #f8fafc;
  padding: 16px 22px 12px;
  border-bottom: 3px solid var(--gold);
  position: sticky;
  top: 0;
  z-index: 40;
  box-shadow: 0 3px 14px rgba(0, 0, 0, 0.18);
}
.topbar-row {
  max-width: 1440px;
  margin: 0 auto;
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
}
.brand {
  display: flex;
  align-items: center;
  gap: 12px;
}
.brand img {
  width: 38px;
  height: 38px;
  border-radius: 8px;
  flex-shrink: 0;
}
.brand h1 {
  margin: 0;
  font-family: var(--font-serif);
  font-size: 1.38rem;
  letter-spacing: 0.02em;
  color: #ffffff;
}
.brand p {
  margin: 2px 0 0;
  font-size: 0.82rem;
  color: #d2e0ec;
}
.topbar-controls {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 10px;
  flex: 1 1 320px;
  min-width: 0;
  max-width: 100%;
  justify-content: flex-end;
}
.search-box {
  flex: 1 1 240px;
  min-width: 0;
  max-width: 460px;
  position: relative;
}
.search-box input {
  width: 100%;
  min-block-size: 38px;
  padding: 8px 36px 8px 14px;
  border-radius: 999px;
  border: 1px solid rgba(255, 255, 255, 0.3);
  background: rgba(255, 255, 255, 0.14);
  color: #ffffff;
  font-size: 0.9rem;
}
.search-box input::placeholder { color: #d8e6f1; }
.search-box input:focus {
  background: var(--surface);
  color: var(--ink);
  border-color: var(--gold);
}
.search-box input:focus::placeholder { color: var(--ink-muted); }
.search-kbd {
  position: absolute;
  right: 12px;
  top: 50%;
  transform: translateY(-50%);
  font-family: var(--font-mono);
  font-size: 0.72rem;
  padding: 1px 6px;
  border-radius: 4px;
  background: rgba(255, 255, 255, 0.22);
  color: #eef5fa;
  pointer-events: none;
}
.theme-switcher {
  display: inline-flex;
  align-items: center;
  gap: 2px;
  background: rgba(255, 255, 255, 0.12);
  border: 1px solid rgba(255, 255, 255, 0.24);
  border-radius: 999px;
  padding: 2px;
}
.theme-switcher button {
  min-block-size: 30px;
  min-inline-size: 30px;
  padding: 4px 9px;
  border: 0;
  border-radius: 999px;
  background: transparent;
  color: #e6f0f8;
  font-size: 0.76rem;
  font-weight: 600;
  cursor: pointer;
}
.theme-switcher button[aria-pressed="true"] {
  background: #f6f4ef;
  color: #102538;
}
.repo-pill-link {
  display: inline-flex;
  align-items: center;
  min-block-size: 34px;
  padding: 5px 11px;
  border-radius: 999px;
  border: 1px solid rgba(255, 255, 255, 0.28);
  color: #f4f8fc;
  text-decoration: none;
  font-size: 0.8rem;
  font-weight: 600;
}
.repo-pill-link:hover { background: rgba(255, 255, 255, 0.16); }

nav.tabs-nav {
  max-width: 1440px;
  margin: 10px auto 0;
}
.tabs {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
}
.tabs button {
  min-block-size: 32px;
  background: rgba(255, 255, 255, 0.11);
  color: #e9f2f9;
  border: 1px solid rgba(255, 255, 255, 0.18);
  padding: 5px 11px;
  border-radius: 6px;
  font-size: 0.83rem;
  font-weight: 500;
  cursor: pointer;
  transition: background 0.14s, color 0.14s;
}
.tabs button:hover { background: rgba(255, 255, 255, 0.22); }
.tabs button[aria-selected="true"] {
  background: var(--bg);
  color: var(--ink);
  border-color: var(--bg);
  font-weight: 700;
}

main {
  max-width: 1440px;
  width: 100%;
  min-width: 0;
  margin: 22px auto 48px;
  padding: 0 20px;
}
section.panel { min-width: 0; max-width: 100%; }
section.panel[hidden] { display: none; }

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
  color: var(--ink);
}
.kpi-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(152px, 1fr));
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
  text-align: left;
  width: 100%;
  transition: transform 0.12s;
}
.kpi:hover { transform: translateY(-2px); }
.kpi-val {
  font-size: 1.65rem;
  font-weight: 700;
  color: var(--ink);
  line-height: 1.15;
}
.kpi-lbl {
  font-size: 0.76rem;
  text-transform: uppercase;
  letter-spacing: 0.04em;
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
  grid-template-columns: minmax(110px, 185px) minmax(0, 1fr) 48px;
  align-items: center;
  gap: 10px;
  margin-bottom: 8px;
  font-size: 0.85rem;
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
  min-block-size: 34px;
  padding: 6px 9px;
  border: 1px solid var(--border);
  border-radius: 6px;
  background: var(--surface);
  color: var(--ink);
  font-size: 0.86rem;
  max-width: 100%;
}
.btn {
  min-block-size: 32px;
  min-inline-size: 32px;
  padding: 5px 12px;
  border-radius: 6px;
  border: 1px solid var(--border);
  background: var(--surface);
  color: var(--ink);
  font-size: 0.84rem;
  font-weight: 500;
  cursor: pointer;
  text-decoration: none;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 5px;
}
.btn:hover { background: var(--accent-light); border-color: var(--accent); }
.btn.primary { background: var(--accent); color: var(--accent-ink); border-color: var(--accent); font-weight: 600; }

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
.pill.conf-estimated { background: #eceae4; color: #46535f; }

.cite-chip {
  font-family: var(--font-mono);
  font-size: 0.72rem;
  min-block-size: 24px;
  padding: 1px 6px;
  margin: 2px 3px 2px 0;
  border-radius: 4px;
  border: 1px solid var(--border);
  background: var(--accent-light);
  color: var(--accent);
  cursor: pointer;
}
.cite-chip:hover { background: var(--accent); color: var(--accent-ink); border-color: var(--accent); }

/* Map layout */
.map-layout {
  display: grid;
  grid-template-columns: minmax(0, 1.55fr) minmax(300px, 0.85fr);
  gap: 18px;
  align-items: start;
}
.map-layout > * { min-width: 0; max-width: 100%; }
@media (max-width: 980px) { .map-layout { grid-template-columns: minmax(0, 1fr); } }
.map-stage {
  background: var(--map-land);
  border: 1px solid var(--border);
  border-radius: var(--radius);
  overflow: hidden;
  position: relative;
}
#corridor-svg { width: 100%; height: auto; display: block; touch-action: pan-y; }
.map-tooltip {
  position: absolute;
  pointer-events: none;
  background: rgba(16, 37, 56, 0.95);
  color: #ffffff;
  font-size: 0.78rem;
  padding: 6px 10px;
  border-radius: 6px;
  display: none;
  z-index: 10;
  max-width: 240px;
  box-shadow: 0 3px 10px rgba(0, 0, 0, 0.28);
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
  min-width: 40px;
  text-align: center;
  color: var(--ink-muted);
}
.legend-pills { display: flex; flex-wrap: wrap; gap: 6px; margin-top: 10px; }
.legend-pill {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  min-block-size: 28px;
  padding: 3px 9px;
  border-radius: 999px;
  border: 1px solid var(--border);
  background: var(--surface);
  color: var(--ink);
  font-size: 0.76rem;
  cursor: pointer;
}
.legend-pill.off { opacity: 0.42; text-decoration: line-through; }
.legend-dot { width: 10px; height: 10px; border-radius: 50%; display: inline-block; }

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
.event-head { display: flex; flex-wrap: wrap; justify-content: space-between; gap: 8px; align-items: baseline; }
.event-date { font-family: var(--font-mono); font-size: 0.85rem; font-weight: 700; color: var(--accent); }
.event-title { margin: 4px 0 6px; font-family: var(--font-serif); font-size: 1.06rem; }
.muted { color: var(--ink-muted); font-size: 0.88rem; }

/* Responsive tables */
.table-wrap {
  display: block;
  width: 100%;
  max-width: 100%;
  overflow-x: auto;
  -webkit-overflow-scrolling: touch;
  margin: 14px 0;
}
table.data-table, table.md-table { width: 100%; border-collapse: collapse; font-size: 0.87rem; }
table.data-table caption, table.md-table caption {
  text-align: left;
  font-size: 0.82rem;
  color: var(--ink-muted);
  margin-bottom: 6px;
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
  color: var(--ink);
  white-space: nowrap;
}
table.data-table tbody tr:hover { background: var(--surface-alt); }

.notice-banner {
  background: var(--notice-bg);
  border: 1px solid var(--notice-border);
  border-left: 4px solid var(--accent-warn);
  border-radius: var(--radius);
  padding: 12px 16px;
  margin-bottom: 16px;
  font-size: 0.88rem;
}
.position-box {
  background: var(--surface-alt);
  border-left: 3px solid var(--accent);
  padding: 10px 14px;
  border-radius: 0 6px 6px 0;
  margin: 8px 0;
}
.consensus-box {
  background: var(--consensus-bg);
  border-left: 3px solid var(--accent-2);
  padding: 10px 14px;
  border-radius: 0 6px 6px 0;
  margin: 10px 0;
}

.chapters-layout {
  display: grid;
  grid-template-columns: 290px minmax(0, 1fr);
  gap: 18px;
  align-items: start;
}
.chapters-layout > * {
  min-width: 0;
  max-width: 100%;
}
@media (max-width: 860px) { .chapters-layout { grid-template-columns: minmax(0, 1fr); } }
.chapter-group-lbl {
  font-size: 0.74rem;
  font-weight: 700;
  text-transform: uppercase;
  letter-spacing: 0.06em;
  color: var(--ink-muted);
  margin: 10px 0 6px;
}
.chapter-list button {
  display: block;
  width: 100%;
  text-align: left;
  padding: 10px 12px;
  margin-bottom: 6px;
  border: 1px solid var(--border);
  border-radius: 8px;
  background: var(--surface);
  color: var(--ink);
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
  line-height: 1.72;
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
  color: var(--ink);
  margin-top: 1.35em;
}
.chapter-prose code, .chapter-prose a {
  overflow-wrap: anywhere;
}
.chapter-prose blockquote {
  margin: 12px 0;
  padding: 8px 16px;
  border-left: 3px solid var(--gold);
  background: var(--surface-alt);
}
.chapter-prose pre {
  background: #131e2a;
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

.jur-chips { display: flex; flex-wrap: wrap; gap: 6px; margin-bottom: 12px; }
.jur-chip {
  min-block-size: 28px;
  padding: 4px 10px;
  border-radius: 999px;
  border: 1px solid var(--border);
  background: var(--surface);
  color: var(--ink);
  font-size: 0.8rem;
  cursor: pointer;
}
.jur-chip.selected { color: #ffffff; border-color: transparent; }

.dossier-event {
  border-left: 3px solid var(--accent);
  background: var(--surface-alt);
  padding: 8px 11px;
  border-radius: 0 6px 6px 0;
  margin: 8px 0;
  font-size: 0.86rem;
}
.entity-card-clickable { cursor: pointer; transition: border-color 0.14s, transform 0.12s; }
.entity-card-clickable:hover { border-color: var(--accent); transform: translateY(-1px); }

.dl-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(min(290px, 100%), 1fr));
  gap: 14px;
  margin-bottom: 18px;
}
.dl-grid > * { min-width: 0; max-width: 100%; }
.dl-card {
  background: var(--surface);
  border: 1px solid var(--border);
  border-radius: var(--radius);
  padding: 16px;
  display: flex;
  flex-direction: column;
  justify-content: space-between;
  gap: 10px;
}
.dl-card h3 { margin: 0 0 4px; font-size: 1.02rem; }

dialog#src-modal, dialog#entity-modal {
  max-width: 720px;
  width: 92vw;
  max-height: 86vh;
  overflow-y: auto;
  background: var(--surface);
  color: var(--ink);
  border: 1px solid var(--border);
  border-radius: var(--radius);
  padding: 20px 24px;
  box-shadow: 0 12px 36px rgba(0, 0, 0, 0.35);
}
dialog#src-modal::backdrop, dialog#entity-modal::backdrop { background: rgba(12, 24, 36, 0.62); }
.modal-head { display: flex; justify-content: space-between; align-items: start; gap: 12px; }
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
.empty-state {
  padding: 28px;
  text-align: center;
  color: var(--ink-muted);
  background: var(--surface-alt);
  border-radius: var(--radius);
}
.highlight-pulse {
  outline: 3px solid var(--gold);
  outline-offset: 2px;
}
footer {
  max-width: 1440px;
  margin: 24px auto;
  padding: 16px 20px;
  border-top: 1px solid var(--border);
  color: var(--ink-muted);
  font-size: 0.82rem;
  display: flex;
  flex-wrap: wrap;
  justify-content: space-between;
  gap: 10px;
}

@media (pointer: coarse) {
  .tabs button, .btn, .legend-pill, .jur-chip, .cite-chip { min-block-size: 38px; }
}
@media (prefers-reduced-motion: reduce) {
  html { scroll-behavior: auto; }
  *, *::before, *::after { transition: none !important; animation: none !important; }
}
@media print {
  header.topbar, .filters, .map-zoom-bar, .legend-pills, .cite-export-bar, footer { display: none !important; }
  body { background: #ffffff; color: #000000; }
  .card { box-shadow: none; border: 1px solid #cccccc; break-inside: avoid; }
  section.panel[hidden] { display: none !important; }
}
"""


def _make_web_index_html(manifest: dict[str, Any]) -> str:
    c = manifest["counts"]
    desc = (
        f"Verified historical encyclopedia, interactive geographic atlas, and open-data knowledge base "
        f"for the lands between Lake Ontario and Lake Simcoe (~1.3 Ga to 2026): "
        f"{c['doc_chapters']} volumes, {c['sources']} sources, {c['events']} timeline events, and {c['places']} places."
    )
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0" />
<meta name="color-scheme" content="light dark" />
<script src="/assets/theme-init.js"></script>
<title>GENGTA — Lake Ontario to Lake Simcoe Historical Atlas &amp; Knowledge Base</title>
<meta name="description" content="{desc}" />
<link rel="canonical" href="{SITE_ORIGIN}/" />
<link rel="icon" type="image/svg+xml" href="/favicon.svg" />
<meta property="og:type" content="website" />
<meta property="og:site_name" content="GENGTA" />
<meta property="og:title" content="GENGTA — Lake Ontario to Lake Simcoe Historical Atlas &amp; Knowledge Base" />
<meta property="og:description" content="{desc}" />
<meta property="og:url" content="{SITE_ORIGIN}/" />
<meta property="og:image" content="{SITE_ORIGIN}/og-card.svg" />
<meta name="twitter:card" content="summary_large_image" />
<meta name="twitter:title" content="GENGTA — Lake Ontario to Lake Simcoe Historical Atlas &amp; Knowledge Base" />
<meta name="twitter:description" content="{desc}" />
<meta name="twitter:image" content="{SITE_ORIGIN}/og-card.svg" />
<link rel="stylesheet" href="/assets/styles.css" />
</head>
<body>
<a href="#main-content" class="skip-link visually-hidden">Skip to main content</a>
<div id="sr-status" class="visually-hidden" aria-live="polite" aria-atomic="true"></div>

<header class="topbar">
  <div class="topbar-row">
    <div class="brand">
      <img src="/favicon.svg" alt="" width="38" height="38" />
      <div>
        <h1>GENGTA Corridor Atlas &amp; Knowledge Base</h1>
        <p>Lake Ontario to Lake Simcoe &bull; Deep Time (~1.3 Ga) to 2026 &bull; SHA-256 Verified Open Reference</p>
      </div>
    </div>
    <div class="topbar-controls">
      <search class="search-box">
        <label for="global-search" class="visually-hidden">Search across events, places, treaties, archaeology, volumes, and sources</label>
        <input id="global-search" type="search" placeholder="Search events, places, treaties, volumes, sources..." autocomplete="off" />
        <span class="search-kbd" aria-hidden="true">/</span>
      </search>
      <div class="theme-switcher" role="group" aria-label="Color theme">
        <button type="button" data-theme-set="system" aria-pressed="true">System</button>
        <button type="button" data-theme-set="light" aria-pressed="false">Light</button>
        <button type="button" data-theme-set="dark" aria-pressed="false">Dark</button>
      </div>
      <a class="repo-pill-link" href="{GITHUB_REPO_URL}" target="_blank" rel="noopener noreferrer">GitHub SHA-256</a>
    </div>
  </div>
  <nav class="tabs-nav" aria-label="Primary sections">
    <div class="tabs" id="nav-tabs" role="tablist">
      <button type="button" role="tab" id="tab-overview" aria-selected="true" aria-controls="panel-overview" data-tab="overview">Overview</button>
      <button type="button" role="tab" id="tab-map" aria-selected="false" aria-controls="panel-map" tabindex="-1" data-tab="map">Corridor Map</button>
      <button type="button" role="tab" id="tab-timeline" aria-selected="false" aria-controls="panel-timeline" tabindex="-1" data-tab="timeline">Timeline</button>
      <button type="button" role="tab" id="tab-treaties" aria-selected="false" aria-controls="panel-treaties" tabindex="-1" data-tab="treaties">Treaties &amp; Claims</button>
      <button type="button" role="tab" id="tab-archaeology" aria-selected="false" aria-controls="panel-archaeology" tabindex="-1" data-tab="archaeology">Archaeology</button>
      <button type="button" role="tab" id="tab-demographics" aria-selected="false" aria-controls="panel-demographics" tabindex="-1" data-tab="demographics">Demographics</button>
      <button type="button" role="tab" id="tab-disputes" aria-selected="false" aria-controls="panel-disputes" tabindex="-1" data-tab="disputes">Historiography &amp; Myths</button>
      <button type="button" role="tab" id="tab-entities" aria-selected="false" aria-controls="panel-entities" tabindex="-1" data-tab="entities">Entities</button>
      <button type="button" role="tab" id="tab-chapters" aria-selected="false" aria-controls="panel-chapters" tabindex="-1" data-tab="chapters">Era Volumes &amp; Gazetteers</button>
      <button type="button" role="tab" id="tab-themes" aria-selected="false" aria-controls="panel-themes" tabindex="-1" data-tab="themes">Thematic Monographs</button>
      <button type="button" role="tab" id="tab-bibliography" aria-selected="false" aria-controls="panel-bibliography" tabindex="-1" data-tab="bibliography">Bibliography</button>
      <button type="button" role="tab" id="tab-downloads" aria-selected="false" aria-controls="panel-downloads" tabindex="-1" data-tab="downloads">Open Data &amp; Downloads</button>
      <button type="button" role="tab" id="tab-search" aria-selected="false" aria-controls="panel-search" tabindex="-1" data-tab="search" hidden>Search Results</button>
    </div>
  </nav>
</header>

<main id="main-content" tabindex="-1">
  <div id="boot-loading" class="card">
    <h2>Loading GENGTA Corridor Knowledge Base&hellip;</h2>
    <p class="muted">Fetching verified structured datasets and corridor index.</p>
  </div>

  <!-- OVERVIEW -->
  <section id="panel-overview" class="panel" role="tabpanel" aria-labelledby="tab-overview" hidden>
    <div class="kpi-grid" id="kpi-grid"></div>
    <div class="two-col">
      <div class="card">
        <h2>The Lake Ontario&ndash;Lake Simcoe Corridor</h2>
        <p>
          Bounded between <strong>43.40&deg; N</strong> and <strong>44.75&deg; N</strong> latitude and
          <strong>80.20&deg; W</strong> to <strong>78.50&deg; W</strong> longitude, this land bridge links
          the Lower Great Lakes with Lake Simcoe and Georgian Bay across the <strong>Oak Ridges Moraine</strong>.
          From Grenville basement tectonics and Lake Iroquois shorelines to Ancestral Wendat villages,
          the Humber&ndash;Holland Carrying-Place Trail, Haudenosaunee and Anishinaabe sovereignty, Crown treaties,
          Yonge Street, the 1853 Northern Railway, civic law, faith communities, and modern transit and Greenbelt governance,
          every record in GENGTA is backed by verified primary and scholarly citations.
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
  <section id="panel-map" class="panel" role="tabpanel" aria-labelledby="tab-map" hidden>
    <div class="card">
      <h2 class="visually-hidden">Interactive Geographic Corridor Map</h2>
      <div class="filters">
        <label for="map-search">Filter Places
          <input type="text" id="map-search" placeholder="Name, alternate name, watershed..." />
        </label>
        <label for="map-watershed">Watershed
          <select id="map-watershed"><option value="">All Watersheds</option></select>
        </label>
        <div class="map-zoom-bar" role="group" aria-label="Map zoom controls">
          <button type="button" class="btn" id="map-zoom-in" aria-label="Zoom in">+</button>
          <span id="map-zoom-readout" aria-live="polite">1.0&times;</span>
          <button type="button" class="btn" id="map-zoom-out" aria-label="Zoom out">&minus;</button>
          <button type="button" class="btn" id="map-zoom-reset">Reset</button>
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
            <div class="map-tooltip" id="map-tooltip" aria-hidden="true"></div>
          </div>
          <div class="legend-pills" id="map-legend"></div>
        </div>
        <aside class="card" style="margin-bottom:0;max-height:790px;overflow-y:auto;" id="place-inspector" aria-label="Place Dossier">
          <h3>Place Dossier</h3>
          <p class="muted">Drag to pan and use +/&minus;/scroll to zoom. Click any marker on the corridor map to open its full Place Dossier with coordinates, watershed, jurisdictions, linked timeline events across all eras, and citations.</p>
          <p class="muted" id="map-count-summary"></p>
        </aside>
      </div>
    </div>
  </section>

  <!-- TIMELINE -->
  <section id="panel-timeline" class="panel" role="tabpanel" aria-labelledby="tab-timeline" hidden>
    <h2 class="visually-hidden">Chronological Timeline</h2>
    <div class="filters">
      <label for="tl-era">Era
        <select id="tl-era"><option value="">All Eras</option></select>
      </label>
      <label for="tl-theme">Theme
        <select id="tl-theme"><option value="">All Themes</option></select>
      </label>
      <label for="tl-conf">Confidence
        <select id="tl-conf"><option value="">All Levels</option></select>
      </label>
      <label for="tl-from">From Year
        <input type="number" id="tl-from" placeholder="e.g. 1780" style="width:110px;" />
      </label>
      <label for="tl-to">To Year
        <input type="number" id="tl-to" placeholder="e.g. 2026" style="width:110px;" />
      </label>
      <label for="tl-order">Order
        <select id="tl-order">
          <option value="asc">Oldest First</option>
          <option value="desc">Newest First</option>
        </select>
      </label>
      <label for="tl-text">Keyword
        <input type="text" id="tl-text" placeholder="Filter events..." />
      </label>
    </div>
    <p class="muted" id="tl-count"></p>
    <div id="tl-list"></div>
  </section>

  <!-- TREATIES -->
  <section id="panel-treaties" class="panel" role="tabpanel" aria-labelledby="tab-treaties" hidden>
    <div class="filters">
      <label for="trt-status">Status
        <select id="trt-status"><option value="">All Statuses</option></select>
      </label>
      <label for="trt-text">Filter
        <input type="text" id="trt-text" placeholder="Treaty name, nation, scope..." />
      </label>
    </div>
    <div class="card">
      <h2>Treaties, Covenants, Proclamations &amp; Land Claims</h2>
      <div class="table-wrap" tabindex="0" role="region" aria-label="Treaties and land claims table">
        <table class="data-table" id="trt-table">
          <caption>Chronological compendium of corridor treaties, wampum covenants, proclamations, and specific-claims settlements.</caption>
          <thead>
            <tr>
              <th scope="col">ID &amp; Date</th>
              <th scope="col">Treaty / Instrument</th>
              <th scope="col">Parties</th>
              <th scope="col">Geographic Scope &amp; Area</th>
              <th scope="col">Terms, Disputes &amp; Settlements</th>
              <th scope="col">Status &amp; Sources</th>
            </tr>
          </thead>
          <tbody></tbody>
        </table>
      </div>
    </div>
  </section>

  <!-- ARCHAEOLOGY -->
  <section id="panel-archaeology" class="panel" role="tabpanel" aria-labelledby="tab-archaeology" hidden>
    <h2 class="visually-hidden">Protected Archaeological Site Catalog</h2>
    <div class="notice-banner">
      <strong>Archaeological Site Protection Ethics:</strong> Precise latitude and longitude coordinates are
      intentionally omitted from all archaeological records and GeoJSON exports to protect ancestral Indigenous villages,
      ossuaries, and heritage deposits from disturbance. Locations are reported only at the watershed and municipal level.
    </div>
    <div class="filters">
      <label for="arc-period">Period
        <select id="arc-period"><option value="">All Periods</option></select>
      </label>
      <label for="arc-watershed">Watershed
        <select id="arc-watershed"><option value="">All Watersheds</option></select>
      </label>
      <label for="arc-text">Keyword
        <input type="text" id="arc-text" placeholder="Site name, Borden #, findings..." />
      </label>
    </div>
    <p class="muted" id="arc-count"></p>
    <div id="arc-list"></div>
  </section>

  <!-- DEMOGRAPHICS -->
  <section id="panel-demographics" class="panel" role="tabpanel" aria-labelledby="tab-demographics" hidden>
    <div class="card">
      <h2>Corridor Population Trajectories</h2>
      <div class="filters">
        <label for="dem-type">Source Type
          <select id="dem-type"><option value="">All Source Types</option></select>
        </label>
        <label for="dem-scale">Scale
          <select id="dem-scale">
            <option value="linear">Linear Scale</option>
            <option value="log">Logarithmic Scale</option>
          </select>
        </label>
        <label for="dem-text">Filter Jurisdiction
          <input type="text" id="dem-text" placeholder="Toronto, York, Simcoe..." />
        </label>
      </div>
      <div class="jur-chips" id="dem-chips"></div>
      <div id="dem-legend" class="legend-pills" style="margin:0 0 10px;"></div>
      <div class="map-stage" style="background:var(--surface);padding:8px;">
        <svg id="dem-svg" viewBox="0 0 880 340" style="width:100%;height:auto;display:block;" role="img" aria-label="Historical corridor population comparison chart"></svg>
      </div>
    </div>
    <div class="card">
      <h3>Census &amp; Historical Population Records</h3>
      <div class="table-wrap" tabindex="0" role="region" aria-label="Historical population census table">
        <table class="data-table" id="dem-table">
          <caption>Longitudinal census and historical population returns (1793&#x2013;2021) with boundary discontinuity notes.</caption>
          <thead>
            <tr>
              <th scope="col">ID</th>
              <th scope="col">Jurisdiction</th>
              <th scope="col">Year</th>
              <th scope="col">Population</th>
              <th scope="col">Source Type</th>
              <th scope="col">Boundary Note</th>
              <th scope="col">Sources</th>
            </tr>
          </thead>
          <tbody></tbody>
        </table>
      </div>
    </div>
  </section>

  <!-- DISPUTES & MYTHS -->
  <section id="panel-disputes" class="panel" role="tabpanel" aria-labelledby="tab-disputes" hidden>
    <h2 class="visually-hidden">Historiographical Disputes and Debunked Myths</h2>
    <div class="filters">
      <label for="dsp-cat">Category
        <select id="dsp-cat"><option value="">All Categories</option></select>
      </label>
      <label for="dsp-text">Keyword
        <input type="text" id="dsp-text" placeholder="Etymology, myth, treaty, chronology..." />
      </label>
    </div>
    <p class="muted" id="dsp-count"></p>
    <div id="dsp-list"></div>
  </section>

  <!-- ENTITIES -->
  <section id="panel-entities" class="panel" role="tabpanel" aria-labelledby="tab-entities" hidden>
    <h2 class="visually-hidden">People, Nations, and Institutions</h2>
    <div class="filters">
      <label for="ent-type">Entity Type
        <select id="ent-type"><option value="">All Types</option></select>
      </label>
      <label for="ent-text">Keyword
        <input type="text" id="ent-text" placeholder="Person, nation, railway, municipality..." />
      </label>
    </div>
    <p class="muted" id="ent-count"></p>
    <div id="ent-list"></div>
  </section>

  <!-- ERA VOLUMES & GAZETTEERS -->
  <section id="panel-chapters" class="panel" role="tabpanel" aria-labelledby="tab-chapters" hidden>
    <div class="chapters-layout">
      <aside class="card" style="padding:14px;" aria-label="Era Volumes and Gazetteers navigation">
        <h2 style="font-size:1.05rem;margin-bottom:8px;">Era Volumes &amp; Gazetteers</h2>
        <div class="chapter-list" id="chapter-list"></div>
      </aside>
      <article class="card chapter-prose" id="chapter-view">
        <div class="empty-state">Select a volume or gazetteer to read.</div>
      </article>
    </div>
  </section>

  <!-- THEMATIC MONOGRAPHS -->
  <section id="panel-themes" class="panel" role="tabpanel" aria-labelledby="tab-themes" hidden>
    <div class="chapters-layout">
      <aside class="card" style="padding:14px;" aria-label="Thematic Monographs navigation">
        <h2 style="font-size:1.05rem;margin-bottom:8px;">Thematic Monographs</h2>
        <div class="chapter-list" id="themes-list"></div>
      </aside>
      <article class="card chapter-prose" id="themes-view">
        <div class="empty-state">Select a thematic monograph to read.</div>
      </article>
    </div>
  </section>

  <!-- BIBLIOGRAPHY -->
  <section id="panel-bibliography" class="panel" role="tabpanel" aria-labelledby="tab-bibliography" hidden>
    <h2 class="visually-hidden">Verified Bibliography</h2>
    <div class="filters">
      <label for="bib-tier">Tier
        <select id="bib-tier"><option value="">All Tiers</option></select>
      </label>
      <label for="bib-type">Source Type
        <select id="bib-type"><option value="">All Types</option></select>
      </label>
      <label for="bib-text">Search Bibliography
        <input type="text" id="bib-text" placeholder="Author, title, publisher, ID..." />
      </label>
    </div>
    <p class="muted" id="bib-count"></p>
    <div id="bib-list"></div>
  </section>

  <!-- OPEN DATA & DOWNLOADS -->
  <section id="panel-downloads" class="panel" role="tabpanel" aria-labelledby="tab-downloads" hidden>
    <div class="card">
      <h2>Open Data, Research Exports &amp; Offline Bundles</h2>
      <p>
        Every structured dataset, GIS layer, bibliographic file, SQLite FTS5 database, and standalone offline explorer
        below is generated deterministically from the SHA-256 Git repository at
        <a href="{GITHUB_REPO_URL}" target="_blank" rel="noopener noreferrer">{GITHUB_REPO_URL}</a>.
        Protected archaeological site records (<code>ARC-*</code>) are intentionally excluded from GeoJSON coordinate exports.
      </p>
      <p class="muted" id="dl-provenance"></p>
    </div>
    <div class="dl-grid" id="dl-primary-grid"></div>
    <div class="card">
      <h3>RFC 4180 CSV Tables (UTF-8 BOM-Free)</h3>
      <div class="table-wrap" tabindex="0" role="region" aria-label="CSV dataset downloads table">
        <table class="data-table" id="dl-csv-table">
          <caption>Structured CSV exports for pandas, R, DuckDB, and spreadsheet analysis.</caption>
          <thead>
            <tr>
              <th scope="col">Dataset</th>
              <th scope="col">Rows</th>
              <th scope="col">File Size</th>
              <th scope="col">Download</th>
            </tr>
          </thead>
          <tbody></tbody>
        </table>
      </div>
    </div>
    <div class="card">
      <h3>How to Cite GENGTA</h3>
      <p>Cite the exact SHA-256 Git commit for reproducible scholarship:</p>
      <pre id="dl-cite-block" class="cite-preview" style="display:block;"></pre>
    </div>
  </section>

  <!-- GLOBAL SEARCH RESULTS -->
  <section id="panel-search" class="panel" role="tabpanel" aria-labelledby="tab-search" hidden>
    <div class="card">
      <h2 id="search-heading">Search Results</h2>
      <div id="search-results"></div>
    </div>
  </section>
</main>

<dialog id="src-modal" closedby="any" aria-labelledby="modal-src-title">
  <div class="modal-head">
    <h2 id="modal-src-title" style="margin:0;font-family:var(--font-serif);font-size:1.18rem;"></h2>
    <form method="dialog"><button type="submit" class="btn">Close</button></form>
  </div>
  <div id="modal-src-body" style="margin-top:12px;"></div>
  <div class="cite-export-bar" id="modal-cite-bar" style="display:none;">
    <strong style="font-size:0.8rem;color:var(--ink-muted);">Export Citation:</strong>
    <button type="button" class="btn" id="btn-copy-chicago">Copy Chicago</button>
    <button type="button" class="btn" id="btn-copy-bibtex">Copy BibTeX</button>
    <span id="modal-copy-status" class="muted" style="font-size:0.8rem;" role="status" aria-live="polite"></span>
  </div>
  <pre id="modal-cite-preview" class="cite-preview"></pre>
</dialog>

<dialog id="entity-modal" closedby="any" aria-labelledby="modal-ent-title">
  <div class="modal-head">
    <h2 id="modal-ent-title" style="margin:0;font-family:var(--font-serif);font-size:1.18rem;"></h2>
    <form method="dialog"><button type="submit" class="btn">Close</button></form>
  </div>
  <div id="modal-ent-body" style="margin-top:12px;"></div>
</dialog>

<footer>
  <div>GENGTA &mdash; Lake Ontario to Lake Simcoe Historical Atlas &amp; Knowledge Base (<a href="{GITHUB_REPO_URL}" target="_blank" rel="noopener noreferrer">GitHub SHA-256</a>)</div>
  <div id="footer-meta"></div>
</footer>

<script defer src="/assets/app.js"></script>
</body>
</html>
"""


WEB_APP_JS = r"""/* GENGTA Public Atlas SPA — Zero CDN, Lazy-Loaded Chapters, Deep-Link Hash Routing */
const SITE_TITLE = "GENGTA — Lake Ontario to Lake Simcoe Historical Atlas & Knowledge Base";
const GITHUB_REPO = "https://github.com/adpaolucci/GENGTA";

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
const TAB_TITLES = {
  overview: "Overview",
  map: "Corridor Map",
  timeline: "Timeline",
  treaties: "Treaties & Claims",
  archaeology: "Archaeology",
  demographics: "Demographics",
  disputes: "Historiography & Myths",
  entities: "Entities",
  chapters: "Era Volumes & Gazetteers",
  themes: "Thematic Monographs",
  bibliography: "Bibliography",
  downloads: "Open Data & Downloads",
  search: "Search Results"
};

let KB = null;
let SOURCE_MAP = {};
let SOURCE_CITE_COUNT = {};
const CHAPTER_CACHE = new Map();
let activeChapterSlug = null;
let activeThemeSlug = null;
let lastNonSearchTab = "overview";
let currentTab = "overview";
let suppressHashSync = false;
let lastFocusedBeforeSrcModal = null;
let lastFocusedBeforeEntityModal = null;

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

function fmtNum(n) {
  return Number(n || 0).toLocaleString("en-US");
}

function fmtBytes(bytes) {
  const b = Number(bytes || 0);
  if (b >= 1024 * 1024) return `${(b / (1024 * 1024)).toFixed(2)} MiB`;
  if (b >= 1024) return `${(b / 1024).toFixed(1)} KiB`;
  return `${b} B`;
}

function announce(msg) {
  const el = document.getElementById("sr-status");
  if (!el) return;
  el.textContent = "";
  setTimeout(() => { el.textContent = msg; }, 40);
}

function citeButtons(ids) {
  if (!ids || !ids.length) return "";
  return ids.map(id => `<button type="button" class="cite-chip" data-src="${esc(id)}">${esc(id)}</button>`).join("");
}

/* Theme switcher (modern-web-guidance: color-scheme meta + localStorage + cross-tab storage sync) */
function applyColorScheme(mode, persist) {
  const meta = document.querySelector('meta[name="color-scheme"]');
  const valid = mode === "light" || mode === "dark" ? mode : "system";
  if (meta) meta.setAttribute("content", valid === "system" ? "light dark" : valid);
  if (valid === "system") {
    document.documentElement.removeAttribute("data-theme");
  } else {
    document.documentElement.setAttribute("data-theme", valid);
  }
  if (persist) {
    try {
      if (valid === "system") localStorage.removeItem("gengta-color-scheme");
      else localStorage.setItem("gengta-color-scheme", valid);
    } catch (_) { /* ignore storage errors */ }
  }
  document.querySelectorAll("[data-theme-set]").forEach(btn => {
    btn.setAttribute("aria-pressed", btn.dataset.themeSet === valid ? "true" : "false");
  });
}

function initThemeSwitcher() {
  let initial = "system";
  try {
    const stored = localStorage.getItem("gengta-color-scheme");
    if (stored === "light" || stored === "dark") initial = stored;
  } catch (_) {}
  applyColorScheme(initial, false);

  document.querySelectorAll("[data-theme-set]").forEach(btn => {
    btn.addEventListener("click", () => {
      applyColorScheme(btn.dataset.themeSet, true);
      announce(`Theme set to ${btn.dataset.themeSet}`);
    });
  });
  window.addEventListener("storage", ev => {
    if (ev.key === "gengta-color-scheme") {
      applyColorScheme(ev.newValue || "system", false);
    }
  });
}

/* Offline Citation Generators (Chicago 17th & BibTeX) */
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
    const mDoi = ident.match(/^(?:doi:\s*)?(10\.\d{4,9}\/\S+?)(?:[;,]\s*(.*))?$/i);
    const mIsbn = ident.match(/^isbn(?:[-:\s]*(?:10|13)(?=[-:\s]))?[-:\s]*([0-9X-]+)(.*)$/i);
    if (mDoi) {
      fields.push(`  doi = {${bibVerbatim(mDoi[1].replace(/[.;,]+$/, ""))}}`);
      if (mDoi[2] && mDoi[2].trim()) fields.push(`  note = {${bibEsc(ident)}}`);
    } else if (mIsbn) {
      fields.push(`  isbn = {${bibVerbatim(mIsbn[1])}}`);
      if (mIsbn[2] && mIsbn[2].replace(/[\s;,]/g, "")) fields.push(`  note = {${bibEsc(ident)}}`);
    } else {
      fields.push(`  note = {${bibEsc(ident)}}`);
    }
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
    } catch (_) {}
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

/* Dialogs with closedby="any" + click-backdrop fallback + focus restoration */
const srcModal = document.getElementById("src-modal");
const entityModal = document.getElementById("entity-modal");
let activeModalSource = null;

srcModal.addEventListener("click", e => { if (e.target === srcModal) srcModal.close(); });
srcModal.addEventListener("close", () => {
  if (lastFocusedBeforeSrcModal && typeof lastFocusedBeforeSrcModal.focus === "function" && lastFocusedBeforeSrcModal.isConnected) {
    lastFocusedBeforeSrcModal.focus();
  }
  lastFocusedBeforeSrcModal = null;
});
entityModal.addEventListener("click", e => { if (e.target === entityModal) entityModal.close(); });
entityModal.addEventListener("close", () => {
  if (lastFocusedBeforeEntityModal && typeof lastFocusedBeforeEntityModal.focus === "function" && lastFocusedBeforeEntityModal.isConnected) {
    lastFocusedBeforeEntityModal.focus();
  }
  lastFocusedBeforeEntityModal = null;
});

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
  openSourceModal(btn.getAttribute("data-src"), btn);
});

function openSourceModal(id, triggerEl) {
  lastFocusedBeforeSrcModal = triggerEl || document.activeElement;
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

/* URL Hash Routing & ARIA Tablist Navigation */
function setHashQuietly(hashStr) {
  if (suppressHashSync) return;
  const normalized = hashStr.startsWith("#") ? hashStr : "#" + hashStr;
  if (window.location.hash !== normalized) {
    history.replaceState(null, "", normalized);
  }
}

function switchTab(tabName, opts = {}) {
  const validTab = TAB_TITLES[tabName] ? tabName : "overview";
  currentTab = validTab;
  if (validTab !== "search") lastNonSearchTab = validTab;

  document.querySelectorAll('#nav-tabs [role="tab"]').forEach(btn => {
    const isSel = btn.dataset.tab === validTab;
    btn.setAttribute("aria-selected", isSel ? "true" : "false");
    btn.setAttribute("tabindex", isSel ? "0" : "-1");
  });
  document.querySelectorAll("section.panel").forEach(p => {
    p.hidden = p.id !== `panel-${validTab}`;
  });
  document.title = `${TAB_TITLES[validTab]} | ${SITE_TITLE}`;
  if (!opts.skipHash) {
    if (validTab === "chapters" && activeChapterSlug) setHashQuietly(`#chapters/${activeChapterSlug}`);
    else if (validTab === "themes" && activeThemeSlug) setHashQuietly(`#themes/${activeThemeSlug}`);
    else if (validTab !== "search") setHashQuietly(`#${validTab}`);
  }
  if (!opts.skipAutoLoad) {
    if (validTab === "chapters" && activeChapterSlug && !CHAPTER_CACHE.has(activeChapterSlug) && window._openChapter) {
      window._openChapter(activeChapterSlug, { skipHash: opts.skipHash });
    }
    if (validTab === "themes" && activeThemeSlug && !CHAPTER_CACHE.has(activeThemeSlug) && window._openMonograph) {
      window._openMonograph(activeThemeSlug, { skipHash: opts.skipHash });
    }
  }
}

function initTabNavigation() {
  const tablist = document.getElementById("nav-tabs");
  tablist.addEventListener("click", e => {
    const btn = e.target.closest('button[role="tab"]');
    if (btn) switchTab(btn.dataset.tab);
  });
  tablist.addEventListener("keydown", e => {
    const visibleTabs = [...tablist.querySelectorAll('button[role="tab"]')].filter(b => !b.hidden);
    const idx = visibleTabs.indexOf(document.activeElement);
    if (idx === -1) return;
    let next = -1;
    if (e.key === "ArrowRight") next = (idx + 1) % visibleTabs.length;
    else if (e.key === "ArrowLeft") next = (idx - 1 + visibleTabs.length) % visibleTabs.length;
    else if (e.key === "Home") next = 0;
    else if (e.key === "End") next = visibleTabs.length - 1;
    if (next !== -1) {
      e.preventDefault();
      visibleTabs[next].focus();
      switchTab(visibleTabs[next].dataset.tab);
    }
  });
}

/* Entity Dossier & Whole-Phrase Matching */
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

function jumpToTimelineEvent(eventId) {
  if (entityModal.open) entityModal.close();
  switchTab("timeline");
  let target = document.getElementById(`rec-${eventId}`);
  if (!target) {
    resetTabFilters("timeline");
    target = document.getElementById(`rec-${eventId}`);
  }
  if (target) {
    target.scrollIntoView({ behavior: "smooth", block: "center" });
    target.classList.add("highlight-pulse");
    setTimeout(() => target.classList.remove("highlight-pulse"), 1800);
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

function openEntityDossier(entId, triggerEl, opts = {}) {
  const ent = KB.entities.find(x => x.id === entId);
  if (!ent) return;
  lastFocusedBeforeEntityModal = triggerEl || document.activeElement;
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
    <h3 style="margin:14px 0 6px;font-family:var(--font-serif);font-size:1.02rem;">Linked Timeline Events Across Eras (${linked.length})</h3>
    ${evHtml}
    ${allSources.length > (ent.source_ids || []).length ? `<p style="margin-top:12px;"><strong>All Dossier Sources (${allSources.length}):</strong> ${citeButtons(allSources)}</p>` : ""}
  `;
  bodyEl.querySelectorAll(".ent-jump-ev").forEach(btn => {
    btn.addEventListener("click", () => jumpToTimelineEvent(btn.getAttribute("data-evid")));
  });
  if (!opts.skipHash) setHashQuietly(`#entity/${ent.id}`);
  if (!entityModal.open) entityModal.showModal();
}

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
    { val: coreDocs.length, lbl: `Era & Gazetteer (${fmtNum(coreWords)} words)`, tab: "chapters" },
    { val: themeDocs.length, lbl: `Monographs (${fmtNum(themeWords)} words)`, tab: "themes" }
  ];
  document.getElementById("kpi-grid").innerHTML = kpis.map(k => `
    <button type="button" class="kpi" data-jump="${k.tab}">
      <div class="kpi-val">${fmtNum(k.val)}</div>
      <div class="kpi-lbl">${esc(k.lbl)}</div>
    </button>
  `).join("");
  document.querySelectorAll(".kpi[data-jump]").forEach(el => {
    el.addEventListener("click", () => switchTab(el.dataset.jump));
  });

  const commit = KB.manifest.git_commit || "";
  const commitShort = commit ? commit.slice(0, 16) + "..." : "uncommitted";
  const commitHtml = commit
    ? `<a href="${GITHUB_REPO}/commit/${esc(commit)}" target="_blank" rel="noopener noreferrer">${esc(commitShort)}</a>`
    : "uncommitted";
  document.getElementById("provenance-line").innerHTML =
    `Git format: <code>${esc(KB.manifest.git_object_format || "sha256")}</code> | Commit: ${commitHtml} | Built: ${esc(KB.manifest.built_at_utc)}`;
  document.getElementById("footer-meta").innerHTML =
    `SHA-256: ${commitHtml} | Built ${esc(KB.manifest.built_at_utc)}`;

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

  renderBars("era-bars", ERA_ORDER.map(e => [ERA_LABELS[e], KB.manifest.era_counts[e] || 0]).filter(x => x[1] > 0));
  const tierOrder = ["tier1_primary", "tier2_scholarly", "tier3_official", "tier4_reference"];
  renderBars("tier-bars", tierOrder.map(t => [TIER_LABELS[t], KB.manifest.source_tier_counts[t] || 0]).filter(x => x[1] > 0));
  const ptMap = {};
  for (const p of KB.places) ptMap[p.place_type] = (ptMap[p.place_type] || 0) + 1;
  renderBars("placetype-bars", Object.entries(ptMap).sort((a, b) => b[1] - a[1]));
}

/* 2. INTERACTIVE SVG CORRIDOR MAP v2 */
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
const GEORGINA_ISLAND = [[44.37, -79.32], [44.38, -79.27], [44.35, -79.25], [44.34, -79.30]];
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
const LAKE_IROQUOIS_SHORE = [
  [43.44, -79.80], [43.51, -79.71], [43.57, -79.63], [43.62, -79.55],
  [43.66, -79.48], [43.68, -79.41], [43.69, -79.35], [43.71, -79.28],
  [43.73, -79.22], [43.79, -79.15], [43.84, -79.07], [43.88, -78.96],
  [43.91, -78.84], [43.94, -78.68], [43.97, -78.52]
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
const CARRYING_PLACE_WEST = [[43.63,-79.47],[43.73,-79.54],[43.85,-79.61],[43.96,-79.56],[44.08,-79.52],[44.15,-79.51]];
const CARRYING_PLACE_EAST = [[43.79,-79.12],[43.87,-79.22],[43.96,-79.30],[44.05,-79.41],[44.12,-79.49],[44.15,-79.51]];
const YONGE_AXIS = [[43.64,-79.38],[43.76,-79.41],[43.88,-79.44],[44.00,-79.47],[44.10,-79.49],[44.12,-79.56],[44.38,-79.69]];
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
let mapZoom = 1, mapPanX = 0, mapPanY = 0;
let isPanning = false, panMoved = false, panStartClientX = 0, panStartClientY = 0, panStartX = 0, panStartY = 0;

function clampMapView() {
  mapZoom = Math.min(6, Math.max(1, mapZoom));
  const vw = SVG_W / mapZoom, vh = SVG_H / mapZoom;
  mapPanX = Math.min(SVG_W - vw, Math.max(0, mapPanX));
  mapPanY = Math.min(SVG_H - vh, Math.max(0, mapPanY));
}

function zoomMap(factor, anchorSvgX = null, anchorSvgY = null) {
  const prevW = SVG_W / mapZoom, prevH = SVG_H / mapZoom;
  const cx = anchorSvgX == null ? (mapPanX + prevW / 2) : anchorSvgX;
  const cy = anchorSvgY == null ? (mapPanY + prevH / 2) : anchorSvgY;
  const relX = (cx - mapPanX) / prevW, relY = (cy - mapPanY) / prevH;
  mapZoom = Math.min(6, Math.max(1, mapZoom * factor));
  const nextW = SVG_W / mapZoom, nextH = SVG_H / mapZoom;
  mapPanX = cx - relX * nextW;
  mapPanY = cy - relY * nextH;
  clampMapView();
  renderMap();
}

function initMapControls() {
  const wsSel = document.getElementById("map-watershed");
  const watersheds = [...new Set(KB.places.map(p => p.watershed).filter(Boolean))].sort();
  for (const w of watersheds) wsSel.insertAdjacentHTML("beforeend", `<option value="${esc(w)}">${esc(w)}</option>`);

  const legend = document.getElementById("map-legend");
  const presentTypes = [...new Set(KB.places.map(p => p.place_type))].sort();
  const typesToShow = presentTypes.length ? presentTypes : Object.keys(PLACE_COLORS);
  legend.innerHTML = typesToShow.map(t => `
    <button type="button" class="legend-pill" data-ptype="${esc(t)}" aria-pressed="true">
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
      pill.setAttribute("aria-pressed", "false");
    } else {
      activePlaceTypes.add(pt);
      pill.classList.remove("off");
      pill.setAttribute("aria-pressed", "true");
    }
    renderMap();
  });

  document.getElementById("map-reset-types").addEventListener("click", () => {
    Object.keys(PLACE_COLORS).forEach(t => activePlaceTypes.add(t));
    document.querySelectorAll(".legend-pill").forEach(p => {
      p.classList.remove("off");
      p.setAttribute("aria-pressed", "true");
    });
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
    zoomMap(ev.deltaY < 0 ? 1.2 : 1 / 1.2, mapPanX + fracX * (SVG_W / mapZoom), mapPanY + fracY * (SVG_H / mapZoom));
  }, { passive: false });

  svgEl.addEventListener("mousedown", ev => {
    if (ev.button !== 0) return;
    isPanning = true; panMoved = false;
    panStartClientX = ev.clientX; panStartClientY = ev.clientY;
    panStartX = mapPanX; panStartY = mapPanY;
    svgEl.style.cursor = "grabbing";
  });
  window.addEventListener("mousemove", ev => {
    if (!isPanning) return;
    const dxPx = ev.clientX - panStartClientX, dyPx = ev.clientY - panStartClientY;
    if (Math.abs(dxPx) > 3 || Math.abs(dyPx) > 3) panMoved = true;
    const rect = svgEl.getBoundingClientRect();
    mapPanX = panStartX - dxPx * ((SVG_W / mapZoom) / Math.max(1, rect.width));
    mapPanY = panStartY - dyPx * ((SVG_H / mapZoom) / Math.max(1, rect.height));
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
  const vw = SVG_W / mapZoom, vh = SVG_H / mapZoom;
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

  const summaryEl = document.getElementById("map-count-summary");
  if (summaryEl) summaryEl.textContent = `Showing ${filtered.length} of ${KB.places.length} corridor places.`;

  const invS = 1 / Math.sqrt(mapZoom);
  const parts = [];
  parts.push(`<defs><clipPath id="map-clip"><rect x="${PAD_L}" y="${PAD_T}" width="${SVG_W - PAD_L - PAD_R}" height="${SVG_H - PAD_T - PAD_B}" /></clipPath></defs>`);
  parts.push(`<rect x="${PAD_L}" y="${PAD_T}" width="${SVG_W - PAD_L - PAD_R}" height="${SVG_H - PAD_T - PAD_B}" fill="var(--map-land)" stroke="var(--map-frame)" stroke-width="${(1.2 * invS).toFixed(2)}" />`);

  for (let lat = 43.50; lat <= 44.75; lat += 0.25) {
    const [, y] = proj(lat, MAP_BOUNDS.lonMin);
    parts.push(`<line x1="${PAD_L}" y1="${y}" x2="${SVG_W - PAD_R}" y2="${y}" stroke="var(--map-grid)" stroke-width="${invS.toFixed(2)}" stroke-dasharray="3,4" />`);
    parts.push(`<text x="${PAD_L - 6}" y="${y + 3}" text-anchor="end" font-size="${(10 * invS).toFixed(1)}" fill="var(--ink-muted)">${lat.toFixed(2)}°N</text>`);
  }
  for (let lon = -80.0; lon <= -78.5; lon += 0.5) {
    const [x] = proj(MAP_BOUNDS.latMin, lon);
    parts.push(`<line x1="${x}" y1="${PAD_T}" x2="${x}" y2="${SVG_H - PAD_B}" stroke="var(--map-grid)" stroke-width="${invS.toFixed(2)}" stroke-dasharray="3,4" />`);
    parts.push(`<text x="${x}" y="${SVG_H - PAD_B + 15}" text-anchor="middle" font-size="${(10 * invS).toFixed(1)}" fill="var(--ink-muted)">${Math.abs(lon).toFixed(1)}°W</text>`);
  }

  parts.push(`<g clip-path="url(#map-clip)">`);
  if (showEscarpment) {
    parts.push(`<path d="${ptsToPath(ESCARPMENT)}" fill="none" stroke="#9b8f7d" stroke-width="${(2.2 * invS).toFixed(2)}" stroke-dasharray="6,4"><title>Niagara Escarpment Western Flank</title></path>`);
    const [ex, ey] = proj(43.95, -80.06);
    parts.push(`<text x="${ex + 6}" y="${ey}" font-size="${(10 * invS).toFixed(1)}" fill="var(--ink-muted)" transform="rotate(-82 ${ex + 6} ${ey})">Niagara Escarpment</text>`);
  }
  if (showMoraine) {
    parts.push(`<path d="${ptsToPath(OAK_RIDGES_MORAINE, true)}" fill="var(--map-moraine)" fill-opacity="0.78" stroke="var(--map-moraine-stroke)" stroke-width="${(1.2 * invS).toFixed(2)}"><title>Oak Ridges Moraine</title></path>`);
    const [mx, my] = proj(44.01, -79.22);
    parts.push(`<text x="${mx}" y="${my}" text-anchor="middle" font-size="${(10.5 * invS).toFixed(1)}" font-weight="600" fill="var(--accent-2)" letter-spacing="1">OAK RIDGES MORAINE</text>`);
  }
  if (showIroquois) {
    parts.push(`<path d="${ptsToPath(LAKE_IROQUOIS_SHORE)}" fill="none" stroke="#b5832d" stroke-width="${(2.0 * invS).toFixed(2)}" stroke-dasharray="7,3,2,3" opacity="0.9"><title>Glacial Lake Iroquois Shoreline (c. 14.7–13.0 cal ka BP)</title></path>`);
    const [ix, iy] = proj(43.90, -78.92);
    parts.push(`<text x="${ix}" y="${iy - 5}" text-anchor="middle" font-size="${(8.8 * invS).toFixed(1)}" fill="#b5832d">Lake Iroquois Bluff</text>`);
  }
  parts.push(`<path d="${ptsToPath(LAKE_ONTARIO, true)}" fill="var(--map-water)" stroke="var(--map-water-stroke)" stroke-width="${(1.4 * invS).toFixed(2)}" />`);
  const [ox, oy] = proj(43.52, -79.10);
  parts.push(`<text x="${ox}" y="${oy}" text-anchor="middle" font-size="${(14 * invS).toFixed(1)}" font-family="Georgia,serif" font-style="italic" fill="var(--map-water-stroke)" letter-spacing="2">LAKE ONTARIO</text>`);
  parts.push(`<path d="${ptsToPath(LAKE_SIMCOE, true)}" fill="var(--map-water)" stroke="var(--map-water-stroke)" stroke-width="${(1.4 * invS).toFixed(2)}" />`);
  parts.push(`<path d="${ptsToPath(GEORGINA_ISLAND, true)}" fill="var(--map-land)" stroke="var(--map-water-stroke)" stroke-width="${invS.toFixed(2)}" />`);
  const [sx, sy] = proj(44.44, -79.35);
  parts.push(`<text x="${sx}" y="${sy}" text-anchor="middle" font-size="${(12.5 * invS).toFixed(1)}" font-family="Georgia,serif" font-style="italic" fill="var(--map-water-stroke)" letter-spacing="1.4">LAKE SIMCOE</text>`);

  if (showRivers) {
    for (const rv of RIVERS) {
      parts.push(`<path d="${ptsToPath(rv.pts)}" fill="none" stroke="var(--map-water-stroke)" stroke-width="${(1.8 * invS).toFixed(2)}" stroke-linecap="round" opacity="0.85"><title>${esc(rv.name)}</title></path>`);
    }
  }
  if (showHighways) {
    for (const hw of HIGHWAYS) {
      parts.push(`<path d="${ptsToPath(hw.pts)}" fill="none" stroke="#64748b" stroke-width="${(1.7 * invS).toFixed(2)}" opacity="0.58"><title>${esc(hw.name)}</title></path>`);
    }
  }
  if (showTrails) {
    parts.push(`<path d="${ptsToPath(CARRYING_PLACE_WEST)}" fill="none" stroke="#c26323" stroke-width="${(2.2 * invS).toFixed(2)}" stroke-dasharray="5,4" opacity="0.9"><title>Toronto Carrying-Place Trail (Western Humber–Holland Branch)</title></path>`);
    parts.push(`<path d="${ptsToPath(CARRYING_PLACE_EAST)}" fill="none" stroke="#c26323" stroke-width="${(1.8 * invS).toFixed(2)}" stroke-dasharray="4,4" opacity="0.74"><title>Toronto Carrying-Place Trail (Eastern Rouge–Holland Branch)</title></path>`);
  }
  if (showYonge) {
    parts.push(`<path d="${ptsToPath(YONGE_AXIS)}" fill="none" stroke="#9e262c" stroke-width="${(1.8 * invS).toFixed(2)}" stroke-dasharray="2,3" opacity="0.84"><title>Yonge Street Historic Military Road (1796)</title></path>`);
  }
  if (showRail) {
    parts.push(`<path d="${ptsToPath(NORTHERN_RAILWAY_1853)}" fill="none" stroke="#4f46e5" stroke-width="${(1.8 * invS).toFixed(2)}" stroke-dasharray="8,3" opacity="0.82"><title>1853 Ontario, Simcoe &amp; Huron / Northern Railway</title></path>`);
  }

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
      `<circle class="map-pin" data-pid="${esc(p.id)}" cx="${x}" cy="${y}" r="${r.toFixed(2)}" fill="${color}" stroke="${isSel ? "#f59e0b" : "#ffffff"}" stroke-width="${((isSel ? 2.5 : 1.4) * invS).toFixed(2)}" style="cursor:pointer;"><title>${esc(p.name)}</title></circle>`
    );
    if (showLabels || isSel) {
      parts.push(`<text x="${(x + 8 * invS).toFixed(1)}" y="${(y + 3 * invS).toFixed(1)}" font-size="${(10.5 * invS).toFixed(1)}" font-weight="${isSel ? "700" : "500"}" fill="var(--map-label)" stroke="var(--map-label-halo)" stroke-width="${(2.5 * invS).toFixed(2)}" paint-order="stroke" pointer-events="none">${esc(p.name)}</text>`);
    }
  }
  parts.push(`</g>`);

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
  parts.push(`<rect x="${(-9 * hudScale).toFixed(1)}" y="${(-16 * hudScale).toFixed(1)}" width="${(barW + 18 * hudScale).toFixed(1)}" height="${(30 * hudScale).toFixed(1)}" rx="${(4 * hudScale).toFixed(1)}" fill="var(--surface)" fill-opacity="0.92" stroke="var(--border)" stroke-width="${hudScale.toFixed(2)}" />`);
  parts.push(`<line x1="0" y1="${(2 * hudScale).toFixed(1)}" x2="${barW.toFixed(1)}" y2="${(2 * hudScale).toFixed(1)}" stroke="var(--ink)" stroke-width="${(2.2 * hudScale).toFixed(2)}" />`);
  parts.push(`<line x1="0" y1="${(-2 * hudScale).toFixed(1)}" x2="0" y2="${(6 * hudScale).toFixed(1)}" stroke="var(--ink)" stroke-width="${(1.4 * hudScale).toFixed(2)}" />`);
  parts.push(`<line x1="${barW.toFixed(1)}" y1="${(-2 * hudScale).toFixed(1)}" x2="${barW.toFixed(1)}" y2="${(6 * hudScale).toFixed(1)}" stroke="var(--ink)" stroke-width="${(1.4 * hudScale).toFixed(2)}" />`);
  parts.push(`<text x="${(barW / 2).toFixed(1)}" y="${(-4 * hudScale).toFixed(1)}" text-anchor="middle" font-size="${(9.5 * hudScale).toFixed(1)}" fill="var(--ink)">${targetKm} km</text>`);
  parts.push(`</g>`);
  const naX = hudRight - 22 * hudScale, naY = hudTop + 26 * hudScale;
  parts.push(`<g transform="translate(${naX.toFixed(1)}, ${naY.toFixed(1)}) scale(${hudScale.toFixed(3)})">`);
  parts.push(`<polygon points="0,-16 6,4 0,0 -6,4" fill="var(--ink)" />`);
  parts.push(`<text x="0" y="16" text-anchor="middle" font-size="10" font-weight="700" fill="var(--ink)">N</text>`);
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
      selectPlaceOnMap(place.id);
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

function selectPlaceOnMap(placeId, opts = {}) {
  const place = KB.places.find(x => x.id === placeId);
  if (!place) return;
  activePlaceTypes.add(place.place_type);
  document.querySelectorAll(".legend-pill").forEach(pill => {
    if (pill.dataset.ptype === place.place_type) {
      pill.classList.remove("off");
      pill.setAttribute("aria-pressed", "true");
    }
  });
  selectedPlaceId = place.id;
  inspectPlace(place);
  renderMap();
  if (!opts.skipHash) setHashQuietly(`#place/${place.id}`);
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
    <p class="muted" id="map-count-summary" style="margin-top:10px;"></p>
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
  for (const t of [...new Set(KB.events.flatMap(e => e.themes || []))].sort()) {
    themeSel.insertAdjacentHTML("beforeend", `<option value="${esc(t)}">${esc(t)}</option>`);
  }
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
      <td><strong><a href="#treaty/${esc(t.id)}">${esc(t.id)}</a></strong><br/><span class="muted">${esc(t.date_signed)}</span></td>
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

/* 6. DEMOGRAPHICS */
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
      return `<button type="button" class="jur-chip ${sel ? "selected" : ""}" data-jur="${esc(j)}" aria-pressed="${sel ? "true" : "false"}" style="${sel ? `background:${col}` : ""}">${esc(j)}</button>`;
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

  const svg = document.getElementById("dem-svg");
  const legendEl = document.getElementById("dem-legend");
  const jursAll = [...new Set(KB.demographics.map(d => d.jurisdiction))].sort();
  if (selectedJurisdictions.size === 0) {
    legendEl.innerHTML = "";
    svg.innerHTML = `<text x="440" y="170" text-anchor="middle" fill="var(--ink-muted)" font-size="14">Select one or more jurisdictions above to compare population trajectories.</text>`;
    return;
  }
  const chartRows = rows.filter(d => selectedJurisdictions.has(d.jurisdiction));
  if (!chartRows.length) {
    legendEl.innerHTML = "";
    svg.innerHTML = `<text x="440" y="170" text-anchor="middle" fill="var(--ink-muted)" font-size="14">No matching census records for the selected jurisdiction(s).</text>`;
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
    parts.push(`<line x1="${PL}" y1="${y}" x2="${W - PR}" y2="${y}" stroke="var(--border)" />`);
    parts.push(`<text x="${PL - 8}" y="${y + 4}" text-anchor="end" font-size="10.5" fill="var(--ink-muted)">${fmtNum(val)}</text>`);
  }
  if (singleYear) {
    const x = xVal(minY);
    parts.push(`<line x1="${x}" y1="${PT}" x2="${x}" y2="${H - PB}" stroke="var(--surface-alt)" />`);
    parts.push(`<text x="${x}" y="${H - PB + 18}" text-anchor="middle" font-size="10.5" fill="var(--ink-muted)">${minY}</text>`);
  } else {
    const tickYears = new Set();
    const ticks = Math.min(6, maxY - minY);
    for (let i = 0; i <= ticks; i++) tickYears.add(Math.round(minY + (i / ticks) * spanY));
    for (const yr of [...tickYears].sort((a, b) => a - b)) {
      const x = xVal(yr);
      parts.push(`<line x1="${x}" y1="${PT}" x2="${x}" y2="${H - PB}" stroke="var(--surface-alt)" />`);
      parts.push(`<text x="${x}" y="${H - PB + 18}" text-anchor="middle" font-size="10.5" fill="var(--ink-muted)">${yr}</text>`);
    }
  }
  const byJur = {};
  for (const r of chartRows) (byJur[r.jurisdiction] = byJur[r.jurisdiction] || []).push(r);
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

/* 7. DISPUTES */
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
  if (!list.length) { el.innerHTML = '<div class="empty-state">No disputes match.</div>'; return; }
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
  if (!list.length) { el.innerHTML = '<div class="empty-state">No entities match.</div>'; return; }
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
      openEntityDossier(card.getAttribute("data-entid"), card.querySelector(".open-ent-dossier"));
    });
  });
}

/* 9. LAZY-LOADED ERA VOLUMES, GAZETTEERS & THEMATIC MONOGRAPHS */
async function loadAndRenderChapter(docMeta, viewEl) {
  viewEl.innerHTML = `
    <div style="margin-bottom:12px;">
      <span class="pill">${esc(docMeta.category)}</span>
      <span class="pill">${esc(docMeta.rel_path)}</span>
      <span class="pill">${fmtNum(docMeta.word_count)} words</span>
    </div>
    <p class="muted">Loading volume&hellip;</p>
  `;
  let fullDoc = CHAPTER_CACHE.get(docMeta.slug);
  if (!fullDoc) {
    try {
      const resp = await fetch(`/data/chapters/${encodeURIComponent(docMeta.slug)}.json`);
      if (!resp.ok) throw new Error(`HTTP ${resp.status}`);
      fullDoc = await resp.json();
      CHAPTER_CACHE.set(docMeta.slug, fullDoc);
    } catch (err) {
      viewEl.innerHTML = `<div class="empty-state">Unable to load volume <code>${esc(docMeta.slug)}</code> (${esc(err.message)}).</div>`;
      return;
    }
  }
  viewEl.innerHTML = `
    <div style="margin-bottom:12px;">
      <span class="pill">${esc(fullDoc.category)}</span>
      <span class="pill">${esc(fullDoc.rel_path)}</span>
      <span class="pill">${fmtNum(fullDoc.word_count)} words</span>
      <span class="pill">${(fullDoc.source_ids || []).length} unique sources</span>
    </div>
    <div class="chapter-body">${fullDoc.html}</div>
  `;
}

function initChapters() {
  const listEl = document.getElementById("chapter-list");
  const viewEl = document.getElementById("chapter-view");
  const coreDocs = KB.docs.filter(d => d.category !== "themes");

  async function openChapter(slug, opts = {}) {
    const doc = coreDocs.find(x => x.slug === slug) || coreDocs[0];
    if (!doc) return;
    activeChapterSlug = doc.slug;
    listEl.querySelectorAll("button").forEach(b => b.classList.toggle("active", b.dataset.slug === doc.slug));
    if (!opts.skipHash && currentTab === "chapters") setHashQuietly(`#chapters/${doc.slug}`);
    await loadAndRenderChapter(doc, viewEl);
  }

  if (coreDocs.length) {
    const eraDocs = coreDocs.filter(d => d.category === "eras");
    const gazDocs = coreDocs.filter(d => d.category !== "eras");
    const renderBtn = d => `
      <button type="button" data-slug="${esc(d.slug)}">
        <div>${esc(d.title)}</div>
        <div class="muted" style="font-size:0.75rem;">${esc(d.category)} &bull; ${fmtNum(d.word_count)} words &bull; ${(d.source_ids || []).length} sources</div>
      </button>
    `;
    let html = "";
    if (eraDocs.length) html += `<div class="chapter-group-lbl">Era Volumes (${eraDocs.length})</div>` + eraDocs.map(renderBtn).join("");
    if (gazDocs.length) html += `<div class="chapter-group-lbl">Gazetteers &amp; Guides (${gazDocs.length})</div>` + gazDocs.map(renderBtn).join("");
    listEl.innerHTML = html;
    listEl.addEventListener("click", e => {
      const btn = e.target.closest("button[data-slug]");
      if (btn) openChapter(btn.dataset.slug);
    });
    activeChapterSlug = coreDocs[0].slug;
    window._openChapter = openChapter;
  }

  const tListEl = document.getElementById("themes-list");
  const tViewEl = document.getElementById("themes-view");
  const themeDocs = KB.docs.filter(d => d.category === "themes");

  async function openMonograph(slug, opts = {}) {
    const doc = themeDocs.find(x => x.slug === slug) || themeDocs[0];
    if (!doc) return;
    activeThemeSlug = doc.slug;
    tListEl.querySelectorAll("button").forEach(b => b.classList.toggle("active", b.dataset.slug === doc.slug));
    if (!opts.skipHash && currentTab === "themes") setHashQuietly(`#themes/${doc.slug}`);
    await loadAndRenderChapter(doc, tViewEl);
  }

  if (themeDocs.length) {
    tListEl.innerHTML = themeDocs.map(d => `
      <button type="button" data-slug="${esc(d.slug)}">
        <div>${esc(d.title)}</div>
        <div class="muted" style="font-size:0.75rem;">monograph &bull; ${fmtNum(d.word_count)} words &bull; ${(d.source_ids || []).length} sources</div>
      </button>
    `).join("");
    tListEl.addEventListener("click", e => {
      const btn = e.target.closest("button[data-slug]");
      if (btn) openMonograph(btn.dataset.slug);
    });
    activeThemeSlug = themeDocs[0].slug;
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
  if (!list.length) { el.innerHTML = '<div class="empty-state">No sources match.</div>'; return; }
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
          <button type="button" class="cite-chip" data-src="${esc(s.id)}">Cite</button>
        </div>
      </div>
      <p class="muted" style="margin:4px 0;">
        ${esc((s.authors || []).join("; "))} (${esc(s.year)}). <em>${esc(s.publisher)}</em>.
        ${s.identifier ? ` Identifier: <code>${esc(s.identifier)}</code>.` : ""}
        ${linkHtml}
      </p>
      <p style="margin:4px 0 0;font-size:0.88rem;">${esc(s.notes)}</p>
    </article>`;
  }).join("");
}

/* 11. OPEN DATA & DOWNLOADS */
function renderDownloads() {
  const dl = KB.manifest.downloads || {};
  const commit = KB.manifest.git_commit || "uncommitted";
  const commitLink = commit !== "uncommitted"
    ? `<a href="${GITHUB_REPO}/commit/${esc(commit)}" target="_blank" rel="noopener noreferrer"><code>${esc(commit)}</code></a>`
    : `<code>uncommitted</code>`;
  document.getElementById("dl-provenance").innerHTML =
    `SHA-256 Git Commit: ${commitLink} &bull; Built UTC: ${esc(KB.manifest.built_at_utc)}`;

  const primary = dl.primary || [];
  document.getElementById("dl-primary-grid").innerHTML = primary.map(item => `
    <article class="dl-card">
      <div>
        <span class="pill">${esc(item.format)}</span>
        <span class="pill">${esc(fmtBytes(item.size_bytes))}</span>
        <h3>${esc(item.label)}</h3>
        <p class="muted" style="margin:4px 0 0;">${esc(item.description)}</p>
      </div>
      <div>
        <a class="btn primary" href="${esc(item.href)}" download="${esc(item.filename)}">Download ${esc(item.filename)}</a>
      </div>
    </article>
  `).join("");

  const csvs = dl.csv || [];
  document.querySelector("#dl-csv-table tbody").innerHTML = csvs.map(item => `
    <tr>
      <td><strong>${esc(item.domain)}</strong> (<code>${esc(item.filename)}</code>)</td>
      <td style="font-family:var(--font-mono);">${fmtNum(item.rows)}</td>
      <td style="font-family:var(--font-mono);">${esc(fmtBytes(item.size_bytes))}</td>
      <td><a class="btn" href="${esc(item.href)}" download="${esc(item.filename)}">Download CSV</a></td>
    </tr>
  `).join("");

  const builtDate = (KB.manifest.built_at_utc || "").slice(0, 10) || "2026-12-29";
  document.getElementById("dl-cite-block").textContent =
`Chicago (17th ed.):
GENGTA Contributors. GENGTA: Historical Reference and Knowledge Base for the Lake Ontario–Lake Simcoe Corridor. Git SHA-256 commit ${commit}. https://gengta.eyeeh.ca/ (accessed ${builtDate}).

BibTeX:
@misc{gengta_${builtDate.replace(/-/g, "_")},
  author = {{GENGTA Contributors}},
  title = {{GENGTA: Historical Reference and Knowledge Base for the Lake Ontario--Lake Simcoe Corridor}},
  year = {${builtDate.slice(0, 4)}},
  url = {https://gengta.eyeeh.ca/},
  note = {Git SHA-256 commit ${commit}; source repository ${GITHUB_REPO}}
}`;
}

/* 12. INSTANT GLOBAL SEARCH */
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
      push({ type: label, tab, id: doc.slug, title: `${doc.title} — ${sec.heading}`, body: sec.excerpt, excerpt: sec.excerpt });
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

function runGlobalSearch(rawQuery, opts = {}) {
  const searchTabBtn = document.getElementById("tab-search");
  const raw = String(rawQuery || "").trim();
  if (!raw) {
    searchTabBtn.hidden = true;
    if (currentTab === "search") switchTab(lastNonSearchTab || "overview");
    return;
  }
  const terms = norm(raw).split(/\s+/).filter(Boolean);
  const hits = SEARCH_INDEX.filter(item => terms.every(t => item.normHay.includes(t))).slice(0, 80);

  searchTabBtn.hidden = false;
  searchTabBtn.textContent = `Search (${hits.length})`;
  switchTab("search", { skipHash: true });
  if (!opts.skipHash) setHashQuietly(`#search?q=${encodeURIComponent(raw)}`);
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
      if (hit.tab === "map") {
        switchTab("map", { skipHash: true });
        document.getElementById("map-search").value = "";
        document.getElementById("map-watershed").value = "";
        selectPlaceOnMap(hit.id);
      } else if (hit.tab === "chapters" && window._openChapter) {
        switchTab("chapters", { skipHash: true, skipAutoLoad: true });
        window._openChapter(hit.id);
      } else if (hit.tab === "themes" && window._openMonograph) {
        switchTab("themes", { skipHash: true, skipAutoLoad: true });
        window._openMonograph(hit.id);
      } else if (hit.tab === "entities") {
        switchTab("entities", { skipHash: true });
        let target = document.getElementById(`rec-${hit.id}`);
        if (!target) { resetTabFilters("entities"); target = document.getElementById(`rec-${hit.id}`); }
        if (target) target.scrollIntoView({ behavior: "smooth", block: "center" });
        openEntityDossier(hit.id, btn);
      } else if (hit.tab === "treaties") {
        switchTab("treaties", { skipHash: true });
        setHashQuietly(`#treaty/${hit.id}`);
        let target = document.getElementById(`rec-${hit.id}`);
        if (!target) { resetTabFilters("treaties"); target = document.getElementById(`rec-${hit.id}`); }
        if (target) {
          target.scrollIntoView({ behavior: "smooth", block: "center" });
          target.classList.add("highlight-pulse");
          setTimeout(() => target.classList.remove("highlight-pulse"), 1800);
        }
      } else {
        switchTab(hit.tab);
        let target = document.getElementById(`rec-${hit.id}`);
        if (!target) { resetTabFilters(hit.tab); target = document.getElementById(`rec-${hit.id}`); }
        if (target) target.scrollIntoView({ behavior: "smooth", block: "center" });
      }
    });
  });
}

function initSearchControl() {
  const searchInput = document.getElementById("global-search");
  document.addEventListener("keydown", e => {
    if (e.key === "/" && document.activeElement !== searchInput && !["INPUT", "TEXTAREA", "SELECT"].includes(document.activeElement.tagName)) {
      e.preventDefault();
      searchInput.focus();
    }
  });
  let timer = null;
  searchInput.addEventListener("input", () => {
    clearTimeout(timer);
    timer = setTimeout(() => runGlobalSearch(searchInput.value), 120);
  });
}

/* Deep-Link Hash Router (#overview, #map, #timeline, #chapters/<slug>, #themes/<slug>, #place/<id>, #entity/<id>, #treaty/<id>, #downloads, #search?q=...) */
async function applyHashRoute() {
  suppressHashSync = true;
  try {
    const raw = (window.location.hash || "#overview").replace(/^#/, "");
    if (!raw || raw === "overview") {
      switchTab("overview", { skipHash: true });
      return;
    }
    if (raw.startsWith("search")) {
      const qIdx = raw.indexOf("?");
      const params = new URLSearchParams(qIdx >= 0 ? raw.slice(qIdx + 1) : "");
      const q = params.get("q") || "";
      document.getElementById("global-search").value = q;
      runGlobalSearch(q, { skipHash: true });
      return;
    }
    const [head, ...rest] = raw.split("/");
    const tail = decodeURIComponent(rest.join("/"));
    if (head === "chapters") {
      switchTab("chapters", { skipHash: true, skipAutoLoad: true });
      if (window._openChapter) await window._openChapter(tail || activeChapterSlug, { skipHash: true });
      return;
    }
    if (head === "themes") {
      switchTab("themes", { skipHash: true, skipAutoLoad: true });
      if (window._openMonograph) await window._openMonograph(tail || activeThemeSlug, { skipHash: true });
      return;
    }
    if (head === "place" && tail) {
      switchTab("map", { skipHash: true });
      selectPlaceOnMap(tail, { skipHash: true });
      return;
    }
    if (head === "entity" && tail) {
      switchTab("entities", { skipHash: true });
      let target = document.getElementById(`rec-${tail}`);
      if (!target) { resetTabFilters("entities"); target = document.getElementById(`rec-${tail}`); }
      if (target) target.scrollIntoView({ behavior: "smooth", block: "center" });
      openEntityDossier(tail, null, { skipHash: true });
      return;
    }
    if (head === "treaty" && tail) {
      switchTab("treaties", { skipHash: true });
      let target = document.getElementById(`rec-${tail}`);
      if (!target) { resetTabFilters("treaties"); target = document.getElementById(`rec-${tail}`); }
      if (target) {
        target.scrollIntoView({ behavior: "smooth", block: "center" });
        target.classList.add("highlight-pulse");
        setTimeout(() => target.classList.remove("highlight-pulse"), 1800);
      }
      return;
    }
    if (TAB_TITLES[head]) {
      switchTab(head, { skipHash: true });
      if (head === "chapters" && window._openChapter) await window._openChapter(activeChapterSlug, { skipHash: true });
      if (head === "themes" && window._openMonograph) await window._openMonograph(activeThemeSlug, { skipHash: true });
      return;
    }
    switchTab("overview", { skipHash: true });
  } finally {
    suppressHashSync = false;
  }
}

/* Bootstrap */

async function bootstrap() {
  initThemeSwitcher();
  initTabNavigation();
  try {
    const resp = await fetch("/data/core.json");
    if (!resp.ok) throw new Error(`HTTP ${resp.status}`);
    KB = await resp.json();
  } catch (err) {
    document.getElementById("boot-loading").innerHTML =
      `<h2>Failed to load GENGTA data</h2><p class="muted">${esc(err.message)}</p>`;
    return;
  }

  SOURCE_MAP = Object.fromEntries(KB.sources.map(s => [s.id, s]));
  SOURCE_CITE_COUNT = {};
  const countCites = list => {
    for (const r of list) {
      for (const sid of (r.source_ids || [])) SOURCE_CITE_COUNT[sid] = (SOURCE_CITE_COUNT[sid] || 0) + 1;
    }
  };
  countCites(KB.events); countCites(KB.places); countCites(KB.treaties);
  countCites(KB.archaeology); countCites(KB.entities); countCites(KB.demographics);
  countCites(KB.disputes); countCites(KB.docs);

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
  renderDownloads();
  buildSearchIndex();
  initSearchControl();

  document.getElementById("boot-loading").hidden = true;
  await applyHashRoute();
  window.addEventListener("hashchange", () => { applyHashRoute(); });
}

bootstrap();
"""


def _strip_internal(records: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return [{k: v for k, v in r.items() if not k.startswith("_")} for r in records]


def build_web(root: Path, *, web_dir: Path | None = None, reuse_dist: bool = False) -> dict[str, Any]:
    """Build the multi-asset production public website in dist/web/."""
    root = root.resolve()
    web_dir = (web_dir or (root / "dist" / "web")).resolve()

    # Rebuild upstream dist artifacts by default so every download matches current HEAD SHA-256
    dist_db = root / "dist" / "gengta.sqlite"
    dist_exports = root / "dist" / "exports"
    dist_offline = root / "dist" / "site" / "index.html"
    if not reuse_dist or not dist_db.is_file():
        build_database(root, out_db=dist_db, out_compiled=root / "dist" / "compiled")
    if not reuse_dist or not (dist_exports / "places.geojson").is_file() or not (dist_exports / "bibliography.bib").is_file():
        export_all(root, out_dir=dist_exports)
    if not reuse_dist or not dist_offline.is_file():
        build_site(root, out_html=dist_offline)

    corpus = load_corpus(root)
    manifest = dict(corpus["manifest"])

    # Clean & recreate output directories
    if web_dir.exists():
        shutil.rmtree(web_dir)
    assets_dir = web_dir / "assets"
    data_dir = web_dir / "data"
    chapters_dir = data_dir / "chapters"
    downloads_dir = web_dir / "downloads"
    downloads_csv_dir = downloads_dir / "csv"
    for d in (assets_dir, chapters_dir, downloads_csv_dir):
        d.mkdir(parents=True, exist_ok=True)

    # Copy downloadable datasets into dist/web/downloads/
    primary_specs = [
        ("SQLite + FTS5", "gengta.sqlite", dist_db, "Full normalized relational database with diacritic-insensitive FTS5 full-text search across all records and volumes."),
        ("GeoJSON (RFC 7946)", "places.geojson", dist_exports / "places.geojson", "All georeferenced corridor places in WGS84 [lon, lat] for QGIS/ArcGIS (protected ARC-* archaeological sites excluded)."),
        ("BibTeX", "bibliography.bib", dist_exports / "bibliography.bib", "Complete verified bibliography with single-pass LaTeX escaping and verbatim URL/DOI/ISBN fields."),
        ("Markdown Almanac", "GENGTA-Chronology-Almanac.md", dist_exports / "GENGTA-Chronology-Almanac.md", "Complete era-grouped chronological reference almanac with resolved place/entity links and [SRC-...] citations."),
        ("Offline Single-File HTML", "gengta-offline.html", dist_offline, "Self-contained zero-CDN offline HTML explorer with all volumes and interactive map embedded in one file."),
    ]
    dl_primary_meta: list[dict[str, Any]] = []
    for fmt_lbl, fname, src_path, desc in primary_specs:
        dest = downloads_dir / fname
        shutil.copy2(src_path, dest)
        dl_primary_meta.append(
            {
                "format": fmt_lbl,
                "label": fmt_lbl,
                "filename": fname,
                "href": f"/downloads/{fname}",
                "size_bytes": dest.stat().st_size,
                "description": desc,
            }
        )

    csv_domains = ("timeline", "places", "treaties", "archaeology", "entities", "demographics", "disputes", "sources")
    dl_csv_meta: list[dict[str, Any]] = []
    for dom in csv_domains:
        src_csv = dist_exports / "csv" / f"{dom}.csv"
        dest_csv = downloads_csv_dir / f"{dom}.csv"
        shutil.copy2(src_csv, dest_csv)
        dl_csv_meta.append(
            {
                "domain": dom,
                "filename": f"{dom}.csv",
                "href": f"/downloads/csv/{dom}.csv",
                "rows": len(corpus["data"][dom]),
                "size_bytes": dest_csv.stat().st_size,
            }
        )

    manifest["downloads"] = {
        "primary": dl_primary_meta,
        "csv": dl_csv_meta,
    }

    # Write lazy-loaded chapter JSON payloads + compact metadata/search excerpts for core.json
    docs_core_meta: list[dict[str, Any]] = []
    for doc in corpus["docs"]:
        rendered_html = render_markdown_to_html(doc["content_md"])
        chapter_payload = {
            "slug": doc["slug"],
            "rel_path": doc["rel_path"],
            "category": doc["category"],
            "title": doc["title"],
            "word_count": doc["word_count"],
            "source_ids": doc["source_ids"],
            "html": rendered_html,
        }
        (chapters_dir / f"{doc['slug']}.json").write_text(
            json.dumps(chapter_payload, ensure_ascii=False, separators=(",", ":"), allow_nan=False),
            encoding="utf-8",
        )
        docs_core_meta.append(
            {
                "slug": doc["slug"],
                "rel_path": doc["rel_path"],
                "category": doc["category"],
                "title": doc["title"],
                "word_count": doc["word_count"],
                "source_ids": doc["source_ids"],
                "sections": [
                    {
                        "heading": s["heading"],
                        "order": s["order"],
                        "excerpt": re.sub(r"\s+", " ", s["content_md"])[:260],
                    }
                    for s in doc["sections"]
                ],
            }
        )

    core_payload = {
        "manifest": manifest,
        "sources": _strip_internal(corpus["data"]["sources"]),
        "events": _strip_internal(corpus["data"]["timeline"]),
        "places": _strip_internal(corpus["data"]["places"]),
        "treaties": _strip_internal(corpus["data"]["treaties"]),
        "archaeology": _strip_internal(corpus["data"]["archaeology"]),
        "entities": _strip_internal(corpus["data"]["entities"]),
        "demographics": _strip_internal(corpus["data"]["demographics"]),
        "disputes": _strip_internal(corpus["data"]["disputes"]),
        "docs": docs_core_meta,
    }
    (data_dir / "core.json").write_text(
        json.dumps(core_payload, ensure_ascii=False, separators=(",", ":"), allow_nan=False),
        encoding="utf-8",
    )

    # Write static assets & web metadata
    built_date = str(manifest["built_at_utc"])[:10]
    (web_dir / "index.html").write_text(_make_web_index_html(manifest), encoding="utf-8")
    (web_dir / "favicon.svg").write_text(FAVICON_SVG, encoding="utf-8")
    (web_dir / "og-card.svg").write_text(_make_og_card_svg(manifest), encoding="utf-8")
    (web_dir / "robots.txt").write_text(ROBOTS_TXT, encoding="utf-8")
    (web_dir / "sitemap.xml").write_text(_make_sitemap_xml(built_date), encoding="utf-8")
    (web_dir / "_headers").write_text(HEADERS_CONTENT, encoding="utf-8")
    (assets_dir / "theme-init.js").write_text(THEME_INIT_JS, encoding="utf-8")
    (assets_dir / "styles.css").write_text(WEB_STYLES_CSS, encoding="utf-8")
    (assets_dir / "app.js").write_text(WEB_APP_JS, encoding="utf-8")

    # Enforce Cloudflare Workers Static Assets 25 MiB per-file limit
    max_file_bytes = 0
    max_file_rel = ""
    total_files = 0
    total_bytes = 0
    for fpath in sorted(web_dir.rglob("*")):
        if fpath.is_file():
            sz = fpath.stat().st_size
            total_files += 1
            total_bytes += sz
            if sz > max_file_bytes:
                max_file_bytes = sz
                max_file_rel = fpath.relative_to(web_dir).as_posix()
            if sz >= CF_MAX_ASSET_BYTES:
                raise RuntimeError(
                    f"Asset exceeds Cloudflare 25 MiB limit: {fpath} ({sz} bytes)"
                )

    return {
        "web_dir": str(web_dir),
        "total_files": total_files,
        "total_bytes": total_bytes,
        "max_asset": {"rel_path": max_file_rel, "size_bytes": max_file_bytes},
        "chapters_written": len(docs_core_meta),
        "downloads_primary": len(dl_primary_meta),
        "downloads_csv": len(dl_csv_meta),
    }


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    parser = argparse.ArgumentParser(
        description="Build the multi-asset, zero-CDN public website in dist/web/."
    )
    parser.add_argument(
        "--root",
        type=Path,
        default=Path(__file__).resolve().parent.parent,
        help="Path to GENGTA repository root.",
    )
    parser.add_argument(
        "--web-dir",
        type=Path,
        default=None,
        help="Output directory (default: dist/web).",
    )
    parser.add_argument(
        "--reuse-dist",
        action="store_true",
        help="Reuse existing dist/gengta.sqlite, dist/exports, and dist/site/index.html if already built.",
    )
    parser.add_argument("--json", action="store_true", dest="as_json", help="Print build summary as JSON.")
    parser.add_argument("--quiet", action="store_true", help="Suppress summary output.")
    args = parser.parse_args(argv)

    summary = build_web(args.root, web_dir=args.web_dir, reuse_dist=args.reuse_dist)
    if args.as_json:
        print(json.dumps(summary, indent=2, ensure_ascii=False))
    elif not args.quiet:
        print(f"Built GENGTA public web site: {summary['web_dir']}")
        print(
            f"  Assets: {summary['total_files']} files ({summary['total_bytes'] / (1024 * 1024):.2f} MiB total); "
            f"largest: {summary['max_asset']['rel_path']} ({summary['max_asset']['size_bytes'] / (1024 * 1024):.2f} MiB < 25 MiB limit)"
        )
        print(
            f"  Chapters: {summary['chapters_written']} lazy JSONs | "
            f"Downloads: {summary['downloads_primary']} primary + {summary['downloads_csv']} CSVs"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
