#!/usr/bin/env python3
"""GlassFilmChart.com static site generator.

Reads data/*.yaml, copies static/ verbatim and writes the finished site to
docs/ (served by GitHub Pages from /docs on main). No framework, no Node.

    python3 generate.py

Rules this file enforces at build time:
  * every page has a unique meta description of 120-160 characters
  * every internal link points at a page that exists
"""
import datetime
import html
import json
import math
import re
import shutil
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).parent
DATA = ROOT / "data"
STATIC = ROOT / "static"
OUT = ROOT / "docs"

SITE = "https://glassfilmchart.com"
SITE_NAME = "GlassFilmChart"
DOMAIN = "glassfilmchart.com"
EMAIL = "info@glassfilmchart.com"
CSS_V = "3"

# Analytics and ads stay off until the IDs exist. With GA_ID set, the consent
# block is emitted first in <head>, before any Google tag (see head()).
GA_ID = "G-C5R70TBTSY"
AHREFS_KEY = "ApGcYoxVb3YgPm2ejY1vng"   # Ahrefs Web Analytics (cookieless)
ADSENSE_PUB = ""          # e.g. ca-pub-5861928596436289 once the site is approved
AMAZON_TAG = ""           # Amazon Associates tag once this site is on the account
CONSENT_DENIED_REGIONS = [
    "BE", "BG", "CZ", "DK", "DE", "EE", "IE", "GR", "ES", "FR", "HR", "IT", "CY",
    "LV", "LT", "LU", "HU", "MT", "NL", "AT", "PL", "PT", "RO", "SI", "SK", "FI",
    "SE", "GB", "CH", "IS", "LI", "NO",
]

TODAY = datetime.date.today()
UPDATED = TODAY.strftime("%-d %B %Y")

PAGES = {}       # path -> html
DESCS = {}       # path -> description
NOINDEX = set()


def esc(s):
    return html.escape(str(s), quote=True)


def load(name):
    return yaml.safe_load((DATA / name).read_text(encoding="utf-8"))


TINTS = load("tints.yaml")
GUIDES = load("guides.yaml")["guides"]
LAWS = load("states.yaml")
STATES = LAWS["states"]
LAW_CHECKED = LAWS["checked"].strftime("%-d %B %Y")
BANDS = TINTS["bands"]
TINT_LIST = TINTS["tints"]
PCTS = [t["pct"] for t in TINT_LIST]


def band_for(pct):
    for b in BANDS:
        if pct <= b["max"]:
            return b
    return BANDS[-1]


def op_in(pct):
    """Overlay opacity when looking out through the film (one pass)."""
    return 1 - (pct / 100) ** (1 / 2.2)


def op_out(pct):
    """Overlay opacity when looking in from outside (about 1.5 passes)."""
    return 1 - (pct / 100) ** (1.5 / 2.2)


def tint_url(pct):
    return f"/tint-percentages/{pct}-percent-tint/"


# --------------------------------------------------------------------------
# Layout
# --------------------------------------------------------------------------

LOGO = (
    # Glass pane with the film corner peeling back.
    '<svg viewBox="0 0 32 32" aria-hidden="true"><rect x="2" y="2" width="28" '
    'height="28" rx="6.5" fill="#BFE3E8"/><path d="M8.5 2H17L30 15v8.5a6.5 6.5 0 0 1'
    '-6.5 6.5h-15A6.5 6.5 0 0 1 2 23.5v-15A6.5 6.5 0 0 1 8.5 2Z" fill="#0B6E78"/>'
    '<path d="M17 2 30 15h-9.5A3.5 3.5 0 0 1 17 11.5Z" fill="#E9A820"/></svg>'
)

NAV = [
    ("/tint-visualizer/", "Tint visualiser"),
    ("/tint-percentages/", "Tint percentages"),
    ("/tint-laws/", "Tint laws"),
    ("/vlt-calculator/", "VLT calculator"),
    ("/film-specs/", "Film specs"),
    ("/window-tint-types/", "Film types"),
    ("/home-window-film/", "Home film"),
]


def ldjson(obj):
    return ('<script type="application/ld+json">'
            + json.dumps(obj, ensure_ascii=False).replace("</", "<\\/")
            + "</script>\n")


def head(title, desc, path, ld=None, noindex=False):
    canon = SITE + path
    consent = analytics = ads = ""
    if GA_ID:
        regions = json.dumps(CONSENT_DENIED_REGIONS).replace('"', "'")
        consent = (
            "<script>window.dataLayer=window.dataLayer||[];"
            "function gtag(){dataLayer.push(arguments);}"
            "gtag('consent','default',{'analytics_storage':'denied',"
            "'ad_storage':'denied','ad_user_data':'denied',"
            "'ad_personalization':'denied','wait_for_update':500,"
            f"'region':{regions}}});"
            "gtag('consent','default',{'analytics_storage':'granted',"
            "'ad_storage':'granted','ad_user_data':'granted',"
            "'ad_personalization':'granted'});</script>\n"
        )
        analytics = (
            f'<script async src="https://www.googletagmanager.com/gtag/js?id={GA_ID}"></script>\n'
            f"<script>gtag('js',new Date());gtag('config','{GA_ID}');</script>\n"
        )
    if ADSENSE_PUB:
        ads = ('<script async src="https://pagead2.googlesyndication.com/pagead/js/'
               f'adsbygoogle.js?client={ADSENSE_PUB}" crossorigin="anonymous"></script>\n')
    ahrefs = (f'<script src="https://analytics.ahrefs.com/analytics.js" data-key="{AHREFS_KEY}" async></script>\n'
              if AHREFS_KEY else "")
    robots = '<meta name="robots" content="noindex,follow">\n' if noindex else ""
    lds = "".join(ldjson(o) for o in (ld or []))
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
{consent}{ads}{analytics}{ahrefs}<title>{esc(title)}</title>
<meta name="description" content="{esc(desc)}">
{robots}<link rel="canonical" href="{esc(canon)}">
<meta property="og:type" content="website">
<meta property="og:title" content="{esc(title)}">
<meta property="og:description" content="{esc(desc)}">
<meta property="og:url" content="{esc(canon)}">
<meta property="og:site_name" content="{SITE_NAME}">
<meta property="og:image" content="{SITE}/og-default.png">
<meta name="twitter:card" content="summary_large_image">
<meta name="theme-color" content="#0F1A20">
<link rel="icon" href="/favicon.svg" type="image/svg+xml">
<link rel="preload" href="/fonts/inter-latin.woff2" as="font" type="font/woff2" crossorigin>
<link rel="stylesheet" href="/css/style.css?v={CSS_V}">
{lds}</head>
"""


def header(path):
    links = "".join(
        f'<a href="{u}"{" aria-current=" + chr(34) + "page" + chr(34) if path.startswith(u) else ""}>{esc(t)}</a>'
        for u, t in NAV
    )
    return f"""<body>
<a class="skip-link" href="#main-content">Skip to main content</a>
<header class="site-header">
  <div class="wrap">
    <a class="brand" href="/">{LOGO}<span>GlassFilm<span>Chart</span></span></a>
    <nav class="nav" aria-label="Main">{links}</nav>
  </div>
</header>
"""


def footer():
    pct_links = "".join(f'<li><a href="{tint_url(p)}">{p}% tint</a></li>' for p in PCTS[:4])
    pct_links2 = "".join(f'<li><a href="{tint_url(p)}">{p}% tint</a></li>' for p in PCTS[4:])
    home_links = "".join(
        f'<li><a href="/{g["slug"]}/">{esc(g["nav"])}</a></li>' for g in GUIDES if g["group"] == "home"
    )
    return f"""<footer class="site-footer">
  <div class="wrap">
    <div class="foot-grid">
      <div>
        <a class="brand" href="/">{LOGO}<span>GlassFilm<span>Chart</span></span></a>
        <p>Independent reference for window tint and glass film. We do not sell or install film.</p>
      </div>
      <div><h2>Car tint</h2><ul>
        <li><a href="/tint-visualizer/">Tint visualiser</a></li>
        <li><a href="/tint-percentages/">Tint percentage chart</a></li>
        <li><a href="/vlt-calculator/">VLT calculator</a></li>
        <li><a href="/window-tint-types/">Film types</a></li>
        <li><a href="/film-to-glass-chart/">Film to glass chart</a></li>
        <li><a href="/film-specs/">Film specs</a></li>
      </ul></div>
      <div><h2>Percentages</h2><ul>{pct_links}{pct_links2}</ul></div>
      <div><h2>Home film</h2><ul><li><a href="/home-window-film/">All home film guides</a></li>{home_links}</ul></div>
    </div>
    <p class="foot-note">&copy; {TODAY.year} {SITE_NAME}.
      <a href="/about/">About</a> &middot; <a href="/contact/">Contact</a> &middot;
      <a href="/privacy/">Privacy</a> &middot; <a href="/terms/">Terms</a><br>
      Tint previews are illustrations. Laws change and differ by place, so confirm the rule for your vehicle or building before fitting film.</p>
  </div>
</footer>
"""


def crumbs(items):
    """items: [(url or None, label)]. Returns (html, BreadcrumbList ld)."""
    parts, ld_items = ['<a href="/">Home</a>'], [
        {"@type": "ListItem", "position": 1, "name": "Home", "item": SITE + "/"}]
    for i, (u, label) in enumerate(items, start=2):
        parts.append(f'<a href="{u}">{esc(label)}</a>' if u else esc(label))
        it = {"@type": "ListItem", "position": i, "name": label}
        if u:
            it["item"] = SITE + u
        ld_items.append(it)
    return ('<p class="crumbs">' + " &rsaquo; ".join(parts) + "</p>",
            {"@context": "https://schema.org", "@type": "BreadcrumbList",
             "itemListElement": ld_items})


def page(path, title, desc, body, ld=None, hero="", scripts=(), noindex=False):
    if path in PAGES:
        sys.exit(f"duplicate path {path}")
    DESCS[path] = desc
    if noindex:
        NOINDEX.add(path)
    js = "".join(f'<script src="/js/{s}?v={CSS_V}" defer></script>\n' for s in scripts)
    PAGES[path] = (
        head(title, desc, path, ld, noindex) + header(path) + hero
        + f'<main id="main-content"><div class="wrap">\n{body}\n</div></main>\n'
        + footer() + js + "</body>\n</html>\n"
    )


def faq_block(faq):
    if not faq:
        return "", None
    items = "".join(
        f"<details><summary>{esc(f['q'])}</summary><p>{esc(f['a'])}</p></details>" for f in faq)
    ld = {"@context": "https://schema.org", "@type": "FAQPage", "mainEntity": [
        {"@type": "Question", "name": f["q"],
         "acceptedAnswer": {"@type": "Answer", "text": f["a"]}} for f in faq]}
    return f'<h2>Common questions</h2><div class="faq">{items}</div>', ld


# --------------------------------------------------------------------------
# Tint visualiser (inline SVG, works without JavaScript at the page's value)
# --------------------------------------------------------------------------

DAY = dict(sky1="#8EC1E6", sky2="#DDEEF7", b1="#B9C2C9", b2="#A3AEB7", b3="#C8CFD4",
           win="#7E97AB", lit="#7E97AB", walk="#C9C5BC", road="#6B7076", lane="#E8E6DC",
           trunk="#5B4634", leaf="#4E8B4A", leaf2="#6BA35E", person="#2F4A6B", skin="#D8A682",
           bike="#22272B", rider="#B5412F", car="#B33A2E", carwin="#5E7384", pole="#5D656B",
           lamp="#D9DEE2", light="#F4EBD0")
NIGHT = dict(sky1="#070B16", sky2="#111A2C", b1="#151C28", b2="#111722", b3="#19202D",
             win="#0C111B", lit="#F0C65A", walk="#23272E", road="#14171B", lane="#5F6158",
             trunk="#15120F", leaf="#10201A", leaf2="#142820", person="#1D222B", skin="#3A3431",
             bike="#0D0F12", rider="#2A1D1C", car="#1A2130", carwin="#0E131C", pole="#2A2F36",
             lamp="#FFE9A8", light="#FFF2C2")


def street_scene(p, night):
    """The view out of the driver's side window, drawn in palette p."""
    def building(x, y, w, h, fill, seed):
        out = [f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="{fill}"/>']
        cols, rows = max(2, w // 34), max(2, h // 38)
        gx, gy = w / cols, h / rows
        k = seed
        for r in range(rows):
            for c in range(cols):
                k = (k * 73 + 41) % 97
                fill_w = p["lit"] if (night and k % 5 == 0) else p["win"]
                out.append(f'<rect x="{x + c * gx + gx * .25:.0f}" y="{y + r * gy + gy * .25:.0f}" '
                           f'width="{gx * .5:.0f}" height="{gy * .5:.0f}" fill="{fill_w}"/>')
        return "".join(out)

    uid = "n" if night else "d"
    glow = ""
    beams = ""
    if night:
        glow = (f'<circle cx="196" cy="96" r="120" fill="url(#lampglow{uid})"/>'
                '<ellipse cx="200" cy="262" rx="150" ry="26" fill="#FFE9A8" opacity=".10"/>')
        beams = ('<path d="M612 300 L470 286 L470 330 Z" fill="#FFF2C2" opacity=".22"/>'
                 '<circle cx="614" cy="302" r="16" fill="#FFF2C2" opacity=".35"/>')
    return f"""<defs>
<linearGradient id="sky{uid}" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="{p['sky1']}"/><stop offset="1" stop-color="{p['sky2']}"/></linearGradient>
<radialGradient id="lampglow{uid}"><stop offset="0" stop-color="#FFE9A8" stop-opacity=".55"/><stop offset="1" stop-color="#FFE9A8" stop-opacity="0"/></radialGradient>
</defs>
<rect width="800" height="400" fill="url(#sky{uid})"/>
{building(30, 70, 150, 172, p['b1'], 3)}{building(196, 104, 120, 138, p['b2'], 11)}
{building(332, 58, 170, 184, p['b3'], 7)}{building(518, 112, 124, 130, p['b1'], 5)}
{building(656, 82, 144, 160, p['b2'], 9)}
<rect y="240" width="800" height="24" fill="{p['walk']}"/>
<rect y="262" width="800" height="138" fill="{p['road']}"/>
<g fill="{p['lane']}"><rect x="20" y="334" width="90" height="6"/><rect x="200" y="334" width="90" height="6"/><rect x="380" y="334" width="90" height="6"/><rect x="560" y="334" width="90" height="6"/><rect x="740" y="334" width="60" height="6"/></g>
<rect x="566" y="176" width="10" height="68" fill="{p['trunk']}"/>
<circle cx="571" cy="150" r="40" fill="{p['leaf']}"/><circle cx="550" cy="166" r="24" fill="{p['leaf2']}"/><circle cx="594" cy="168" r="22" fill="{p['leaf2']}"/>
{glow}
<rect x="146" y="92" width="6" height="170" fill="{p['pole']}"/><rect x="146" y="90" width="50" height="5" fill="{p['pole']}"/>
<rect x="180" y="93" width="30" height="8" rx="3" fill="{p['lamp']}"/>
<g><circle cx="282" cy="196" r="9" fill="{p['skin']}"/><rect x="273" y="206" width="18" height="34" rx="6" fill="{p['person']}"/>
<rect x="275" y="238" width="6" height="24" fill="{p['bike']}"/><rect x="284" y="238" width="6" height="24" fill="{p['bike']}"/></g>
<g><circle cx="392" cy="298" r="20" fill="none" stroke="{p['bike']}" stroke-width="4"/><circle cx="452" cy="298" r="20" fill="none" stroke="{p['bike']}" stroke-width="4"/>
<path d="M392 298 L414 270 L444 270 L452 298 M414 270 L426 298 L392 298 M444 270 L440 258" fill="none" stroke="{p['bike']}" stroke-width="4" stroke-linejoin="round"/>
<path d="M410 266 L424 236 L446 250" fill="none" stroke="{p['rider']}" stroke-width="11" stroke-linecap="round" stroke-linejoin="round"/>
<circle cx="428" cy="222" r="9" fill="{p['skin']}"/>{'<circle cx="388" cy="282" r="3.5" fill="#E23B2E"/>' if night else ''}</g>
{beams}
<g><path d="M612 322 L612 296 Q614 286 630 284 L664 282 Q682 258 712 256 L800 256 L800 322 Z" fill="{p['car']}"/>
<path d="M676 282 Q690 264 712 263 L800 263 L800 282 Z" fill="{p['carwin']}"/>
<circle cx="668" cy="322" r="19" fill="#0B0D0F"/><circle cx="668" cy="322" r="8" fill="{p['pole']}"/>
<rect x="612" y="296" width="9" height="10" rx="2" fill="{p['light']}"/></g>
"""


FRAME = (
    # Door and pillars: everything except the window opening.
    '<path fill-rule="evenodd" fill="#14181B" d="M0 0H800V400H0Z '
    'M46 34 H590 C646 34 700 118 752 318 H46 Z"/>'
    '<path d="M46 318 H752" stroke="#2B3237" stroke-width="5"/>'
    '<rect x="0" y="332" width="800" height="68" fill="#1B2024"/>'
    '<rect x="70" y="352" width="210" height="22" rx="11" fill="#262C31"/>'
    '<rect x="520" y="346" width="150" height="34" rx="8" fill="#262C31"/>'
)

CAR_WINDOWS = "M224 192 C256 158 296 140 344 137 L452 137 C494 139 528 158 562 192 Z"


def outside_scene():
    return f"""<defs>
<linearGradient id="osky" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#8EC1E6"/><stop offset="1" stop-color="#E4F1F8"/></linearGradient>
<linearGradient id="refl" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#fff" stop-opacity=".42"/><stop offset=".45" stop-color="#fff" stop-opacity=".08"/><stop offset="1" stop-color="#fff" stop-opacity="0"/></linearGradient>
<linearGradient id="shade" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#fff" stop-opacity=".25"/><stop offset=".5" stop-color="#000" stop-opacity="0"/><stop offset="1" stop-color="#000" stop-opacity=".28"/></linearGradient>
<clipPath id="glass"><path d="{CAR_WINDOWS}"/></clipPath>
</defs>
<rect width="800" height="400" fill="url(#osky)"/>
<g fill="#C3D3DD"><rect x="0" y="170" width="120" height="110"/><rect x="130" y="140" width="90" height="140"/><rect x="600" y="150" width="110" height="130"/><rect x="720" y="180" width="80" height="100"/></g>
<rect y="278" width="800" height="122" fill="#8D9297"/><rect y="278" width="800" height="8" fill="#B4B8BA"/>
<ellipse cx="400" cy="318" rx="330" ry="14" fill="#000" opacity=".28"/>
<circle cx="215" cy="277" r="58" fill="#1A1D20"/><circle cx="585" cy="277" r="58" fill="#1A1D20"/>
<path class="paint" d="M70 262 L70 226 Q72 206 96 201 L200 193 C240 150 286 126 342 123 L454 123 C502 125 544 150 588 191 L692 205 Q736 213 741 240 L743 262 Q743 277 728 277 L642 277 A57 57 0 0 0 528 277 L272 277 A57 57 0 0 0 158 277 L85 277 Q70 277 70 262 Z"/>
<path fill="url(#shade)" d="M70 262 L70 226 Q72 206 96 201 L200 193 C240 150 286 126 342 123 L454 123 C502 125 544 150 588 191 L692 205 Q736 213 741 240 L743 262 Q743 277 728 277 L642 277 A57 57 0 0 0 528 277 L272 277 A57 57 0 0 0 158 277 L85 277 Q70 277 70 262 Z"/>
<g clip-path="url(#glass)">
  <rect x="200" y="120" width="380" height="80" fill="#59636B"/>
  <rect x="200" y="120" width="380" height="34" fill="#9DB6C6"/>
  <rect x="296" y="160" width="34" height="40" rx="8" fill="#2E3438"/><rect x="302" y="146" width="22" height="16" rx="6" fill="#2E3438"/>
  <rect x="432" y="162" width="36" height="40" rx="8" fill="#2E3438"/>
  <circle cx="462" cy="158" r="13" fill="#23282C"/><path d="M440 200 Q444 174 464 174 Q486 174 492 200 Z" fill="#23282C"/>
  <path d="M512 196 Q520 172 536 178" fill="none" stroke="#23282C" stroke-width="6" stroke-linecap="round"/>
  <rect class="tint-out" x="200" y="120" width="380" height="80"/>
  <rect x="200" y="120" width="380" height="80" fill="url(#refl)"/>
</g>
<path d="{CAR_WINDOWS}" fill="none" stroke="#111518" stroke-width="5" stroke-linejoin="round"/>
<path d="M388 136 H398 V193 H388 Z" fill="#111518"/>
<path d="M290 150 L300 193" stroke="#111518" stroke-width="5"/>
<path d="M393 195 V268 M222 196 Q214 236 232 268 M560 196 Q574 236 566 268" fill="none" stroke="#000" stroke-opacity=".22" stroke-width="2"/>
<rect x="330" y="212" width="34" height="7" rx="3.5" fill="#000" opacity=".3"/><rect x="494" y="212" width="34" height="7" rx="3.5" fill="#000" opacity=".3"/>
<path d="M548 190 q14 -14 26 -2 l-4 10 z" fill="#111518"/>
<path d="M741 232 q-22 -4 -34 8 l36 6 z" fill="#FFF6D6"/><path d="M70 226 q14 -2 22 8 l-22 6 z" fill="#C8372C"/>
<rect x="70" y="262" width="673" height="9" fill="#000" opacity=".22"/>
<g><circle cx="215" cy="277" r="48" fill="#15181B"/><circle cx="215" cy="277" r="29" fill="#C9CED2"/><circle cx="215" cy="277" r="23" fill="#8A9298"/><circle cx="215" cy="277" r="7" fill="#C9CED2"/>
<circle cx="585" cy="277" r="48" fill="#15181B"/><circle cx="585" cy="277" r="29" fill="#C9CED2"/><circle cx="585" cy="277" r="23" fill="#8A9298"/><circle cx="585" cy="277" r="7" fill="#C9CED2"/></g>
"""


def visualizer(pct=20, view="out", heading_pcts=True):
    b = band_for(pct)
    chips = "".join(
        f'<button class="chip" type="button" data-pct="{p}" aria-pressed="{str(p == pct).lower()}">{p}%</button>'
        for p in PCTS)
    films = [("#07090b", "Charcoal"), ("#1F1206", "Bronze"), ("#05101C", "Blue-grey")]
    paints = [("#C9CED2", "Silver"), ("#F4F5F5", "White"), ("#17191C", "Black"),
              ("#9E2B25", "Red"), ("#274A78", "Blue")]
    film_btn = "".join(
        f'<button class="swatch" type="button" data-film="{c}" style="background:{c}" '
        f'aria-label="{n} film" title="{n}" aria-pressed="{str(i == 0).lower()}"></button>'
        for i, (c, n) in enumerate(films))
    paint_btn = "".join(
        f'<button class="swatch" type="button" data-paint="{c}" style="background:{c}" '
        f'aria-label="{n} paint" title="{n}" aria-pressed="{str(i == 0).lower()}"></button>'
        for i, (c, n) in enumerate(paints))
    tabs = [("out", "From outside"), ("day", "Driver's view, day"), ("night", "Driver's view, night")]
    tab_btn = "".join(
        f'<button type="button" data-view="{v}" aria-pressed="{str(v == view).lower()}">{t}</button>'
        for v, t in tabs)
    bands = esc(json.dumps(BANDS))
    return f"""<section class="viz" data-view="{view}" data-bands="{bands}" aria-label="Window tint visualiser"
 style="--op-in:{op_in(pct):.3f};--op-out:{op_out(pct):.3f}">
  <div class="viz-tabs" role="group" aria-label="Viewpoint">{tab_btn}</div>
  <div class="viz-stage">
    <svg class="viz-scene scene-out" viewBox="0 0 800 400" preserveAspectRatio="xMidYMid slice" role="img" aria-label="Side view of a car with tinted windows">{outside_scene()}</svg>
    <svg class="viz-scene scene-day" viewBox="0 0 800 400" preserveAspectRatio="xMidYMid slice" role="img" aria-label="View out of a tinted side window in daylight">{street_scene(DAY, False)}<rect class="tint-in" width="800" height="400"/>{FRAME}</svg>
    <svg class="viz-scene scene-night" viewBox="0 0 800 400" preserveAspectRatio="xMidYMid slice" role="img" aria-label="View out of a tinted side window at night">{street_scene(NIGHT, True)}<rect class="tint-in" width="800" height="400"/>{FRAME}</svg>
    <div class="viz-badge" aria-live="polite"><span class="viz-pct">{pct}%</span><small class="viz-blocks">blocks {100 - pct}% of visible light</small></div>
  </div>
  <div class="viz-controls">
    <label class="viz-slider"><span>5% darker</span>
      <input type="range" min="5" max="90" step="1" value="{pct}" aria-label="Tint percentage (VLT)">
      <span>lighter 90%</span></label>
    <div class="chips"><span class="lbl">Tint</span>{chips}</div>
    <div class="chips"><span class="lbl">Film tone</span>{film_btn}<span class="lbl" style="margin-left:14px">Paint</span>{paint_btn}</div>
    <div class="viz-read">
      <div><b>Look</b><span data-r="name">{esc(b['name'])}</span></div>
      <div><b>Privacy</b><span data-r="privacy">{esc(b['privacy'])}</span></div>
      <div><b>At night</b><span data-r="night">{esc(b['night'])}</span></div>
    </div>
    <p class="viz-foot">Illustration, not a photograph. The real look depends on your glass, interior colour and the light. The percentage is the film's VLT (visible light transmission): lower is darker.</p>
  </div>
</section>"""


def pane_cards(pcts):
    items = []
    for t in TINT_LIST:
        if t["pct"] not in pcts:
            continue
        items.append(
            f'<li><a class="card" href="{tint_url(t["pct"])}"><div class="pane" style="--o:{op_out(t["pct"]):.2f}"></div>'
            f'<b>{t["pct"]}% tint</b><span>{esc(band_for(t["pct"])["name"])}. Blocks {100 - t["pct"]}% of visible light.</span></a></li>')
    return '<ul class="cards">' + "".join(items) + "</ul>"


def chart_table():
    rows = "".join(
        f'<tr><th><span class="dot" style="--o:{op_out(t["pct"]):.2f}"></span>'
        f'<a href="{tint_url(t["pct"])}">{t["pct"]}%</a></th><td>{100 - t["pct"]}%</td>'
        f'<td>{esc(band_for(t["pct"])["name"])}</td><td>{esc(band_for(t["pct"])["privacy"])}</td>'
        f'<td>{esc(band_for(t["pct"])["night"])}</td></tr>' for t in TINT_LIST)
    return ('<div class="table-scroll"><table><thead><tr><th>Tint (VLT)</th><th>Light blocked</th>'
            '<th>Look</th><th>Daytime privacy</th><th>Night driving</th></tr></thead>'
            f'<tbody>{rows}</tbody></table></div>')


LAW_NOTE = ('<p class="note"><strong>About tint laws.</strong> Legal limits differ by state and by '
            'window position, and they are measured through the film and the factory glass together. '
            'See <a href="/tint-laws/">tint laws by state</a> for the states we have checked against '
            'their own statute so far. For any other state, confirm the limit with its motor vehicle '
            'agency or highway patrol.</p>')


# --------------------------------------------------------------------------
# Pages
# --------------------------------------------------------------------------

def build_home():
    hero = """<div class="hero"><div class="wrap">
<h1>See window tint before you pay for it</h1>
<p>Pick a tint percentage and see how it looks from outside the car and from the driver's seat, by day and at night. Then check what the number really means once it is on your glass.</p>
</div></div>
"""
    home_cards = "".join(
        f'<li><a class="card" href="/{g["slug"]}/"><b>{esc(g["nav"])}</b><span>{esc(g["desc"].split(". ")[0])}.</span></a></li>'
        for g in GUIDES if g["group"] == "home")
    body = f"""{visualizer(20)}
<h2>Window tint percentages</h2>
<p class="prose">The percentage is how much visible light the film lets through. A lower number is a darker window. Open a shade for the full picture of how it looks, how private it is and how it behaves at night.</p>
{pane_cards(PCTS)}
<p><a class="btn" href="/tint-percentages/">Compare all percentages in one chart</a></p>

<h2>The number on the box is not the number on your car</h2>
<div class="prose"><p>Factory glass is not perfectly clear. Most car windows let through roughly 70 to 85% of light before any film goes on. Film and glass multiply, so a 35% film on 75% glass measures about 26%. That measured figure is what a tint law limit applies to.</p>
<p><a class="btn" href="/vlt-calculator/">Work out your real tint with the VLT calculator</a></p></div>

<h2>Tools and guides for cars</h2>
<ul class="cards">
<li><a class="card" href="/tint-visualizer/"><b>Tint visualiser</b><span>Full-size preview from 5% to 90%, three viewpoints, film tones and paint colours.</span></a></li>
<li><a class="card" href="/tint-laws/"><b>Tint laws by state</b><span>Legal limits by window, checked against each state's own statute, with an is-my-tint-legal checker.</span></a></li>
<li><a class="card" href="/vlt-calculator/"><b>VLT calculator</b><span>Combine factory glass and film, or find the film that meets a legal limit.</span></a></li>
<li><a class="card" href="/film-to-glass-chart/"><b>Film to glass chart</b><span>What each film shade reads on factory glass and privacy glass, and which film meets a legal limit.</span></a></li>
<li><a class="card" href="/film-specs/"><b>Film specs by brand</b><span>VLT, heat rejection, infrared and UV figures for 3M, LLumar and XPEL films, from the makers' data sheets.</span></a></li>
<li><a class="card" href="/window-tint-types/"><b>Film types compared</b><span>Dyed, metalized, carbon and ceramic: heat, fading and signal problems.</span></a></li>
<li><a class="card" href="/tint-percentages/"><b>Tint percentage chart</b><span>Every common shade side by side with privacy and night-driving notes.</span></a></li>
</ul>

<h2>Window film for homes</h2>
<p class="prose">Film for house and office windows solves different problems: privacy, heat, glare and fading. These guides say plainly what each type does and where it fails.</p>
<ul class="cards">{home_cards}</ul>
{LAW_NOTE}"""
    ld = [{"@context": "https://schema.org", "@type": "WebSite", "name": SITE_NAME, "url": SITE + "/"},
          {"@context": "https://schema.org", "@type": "WebApplication", "name": "Window Tint Visualiser",
           "url": SITE + "/tint-visualizer/", "applicationCategory": "UtilitiesApplication",
           "operatingSystem": "Any", "offers": {"@type": "Offer", "price": "0", "priceCurrency": "USD"}}]
    page("/", "Window Tint Visualiser, Percentage Chart & Film Guides | GlassFilmChart",
         "See any window tint percentage on a car, from outside and from the driver's seat, day and night. Plus a VLT calculator and plain guides to home window film.",
         body, ld, hero=hero, scripts=["visualizer.js"])


def build_visualizer():
    c, cld = crumbs([(None, "Tint visualiser")])
    body = f"""{c}
<h1>Window tint visualiser</h1>
<p class="answer"><strong>Drag the slider to preview any tint from 5% to 90%.</strong> Switch between the view from outside, the driver's view by day and the driver's view at night. The night view is the one most people skip, and the one that decides whether a dark tint is liveable.</p>
{visualizer(20)}
<div class="prose">
<h2>How to read the preview</h2>
<ul>
<li><strong>From outside</strong> shows how much of the interior stays visible. Dark glass looks darker on a light car because of contrast, so try your paint colour.</li>
<li><strong>Driver's view, day</strong> shows the loss of brightness looking out. Your eyes adapt, so in real life this feels milder than it looks on a screen.</li>
<li><strong>Driver's view, night</strong> shows what is left of an already dark street. Watch the pedestrian and the cyclist as you go below 20%.</li>
</ul>
<h2>What the preview cannot show</h2>
<p>A screen cannot reproduce real sunlight, and every car's glass and interior differ. A black interior makes any tint look darker from outside than a beige one. Reflective and ceramic films also look different from dyed films at the same percentage. Use this to narrow your choice to two shades, then ask an installer to hold samples of both against your own window.</p>
<p>The preview shows the film's own percentage. To see what a tint meter would read on your car, combine film and factory glass in the <a href="/vlt-calculator/">VLT calculator</a>.</p>
<h2>Popular shades</h2>
</div>
{pane_cards(PCTS)}
{LAW_NOTE}
<p class="updated">Last updated {UPDATED}</p>"""
    ld = [cld, {"@context": "https://schema.org", "@type": "WebApplication", "name": "Window Tint Visualiser",
                "url": SITE + "/tint-visualizer/", "applicationCategory": "UtilitiesApplication",
                "operatingSystem": "Any", "offers": {"@type": "Offer", "price": "0", "priceCurrency": "USD"}}]
    page("/tint-visualizer/", "Window Tint Visualiser: Preview 5% to 90% Tint, Day and Night",
         "Free window tint visualiser. Preview any tint from 5% to 90% on a car from outside and from the driver's seat, in daylight and at night, before you buy.",
         body, ld, scripts=["visualizer.js"])


def build_percent_hub():
    c, cld = crumbs([(None, "Tint percentages")])
    body = f"""{c}
<h1>Window tint percentage chart</h1>
<p class="answer"><strong>The tint percentage is the share of visible light the film lets through, so lower means darker.</strong> 5% is limo tint, 20% is the dark SUV look, 35% is the popular medium shade, 50% is light, and 70% is almost clear.</p>
{chart_table()}
{pane_cards(PCTS)}
<div class="prose">
<h2>What the percentage measures</h2>
<p>The figure is called VLT, visible light transmission. A 20% film lets 20% of visible light through and stops 80%. It says nothing directly about heat: a pale ceramic film can reject more heat than a dark dyed film. See <a href="/window-tint-types/">film types compared</a>.</p>
<h2>How to choose a percentage</h2>
<ol>
<li><strong>Start with the law.</strong> Find the limit for each window position where the car is registered. That sets the darkest you can go on the front doors.</li>
<li><strong>Allow for the glass.</strong> Factory glass already blocks some light. Use the <a href="/film-to-glass-chart/">film to glass chart</a> or the <a href="/vlt-calculator/">VLT calculator</a> to see what a film will measure once fitted.</li>
<li><strong>Be honest about night driving.</strong> If you drive unlit roads, or already dislike driving at night, stay at 30% or lighter on the front doors.</li>
<li><strong>Decide what you want it for.</strong> For privacy you need 20% or darker. For heat alone, a light ceramic film does the job.</li>
<li><strong>Look before you buy.</strong> Try the shades in the <a href="/tint-visualizer/">tint visualiser</a>, then check samples on your own glass.</li>
</ol>
<h2>Front and rear do not have to match</h2>
<p>Many SUVs, vans and pickups leave the factory with dark privacy glass behind the front doors, commonly somewhere around 15 to 25% VLT, and lighter glass in front. Privacy glass is dyed in the glass itself. It gives privacy but less heat and UV protection than a good film, so some owners add a clear or light ceramic film over it.</p>
</div>
{LAW_NOTE}
<p class="updated">Last updated {UPDATED}</p>"""
    page("/tint-percentages/", "Window Tint Percentage Chart: 5% to 70% Compared",
         "Window tint percentages explained in one chart. Lower numbers are darker: 5% is limo tint, 35% is medium, 70% is almost clear. Compare privacy and night use.",
         body, [cld])


def shade_states(pct):
    """Where a window that meters at pct% is legal, from the checked state data."""
    def ok(v):
        return v == "any" or (isinstance(v, int) and v <= pct)
    def links(rows):
        return ", ".join(f'<a href="/tint-laws/{x["slug"]}/">{esc(x["name"])}</a>' for x in rows)
    front = sorted((x for x in STATES if ok(x["front"])), key=lambda x: x["name"])
    back = sorted((x for x in STATES if ok(x["back"]["car"])), key=lambda x: x["name"])
    n = len(STATES)
    def para(rows, where):
        if not rows:
            return f"<p><strong>{where}:</strong> none of the {n} states we have checked allow a window this dark.</p>"
        if len(rows) == n:
            return f"<p><strong>{where}:</strong> legal in all {n} states we have checked.</p>"
        return f"<p><strong>{where}:</strong> legal in {len(rows)} of {n} checked states: {links(rows)}.</p>"
    return (f'<h2>States where {pct}% tint is legal</h2>'
            f'<p>This list counts a window that meters at {pct}% through film and glass together. '
            f'A {pct}% film on factory glass reads lower, so it needs a limit a few points below {pct}%. '
            f'The numbers come from our <a href="/tint-laws/">state tint law pages</a>, each checked against the state\'s own source on {LAW_CHECKED}.</p>'
            + para(front, "Front side windows") + para(back, "Rear side windows of a car")
            + '<p>SUVs, pickups and vans are often allowed darker glass behind the driver. Each state page has the details.</p>')


def build_percent_pages():
    by = {t["pct"]: t for t in TINT_LIST}
    for i, t in enumerate(TINT_LIST):
        pct = t["pct"]
        b = band_for(pct)
        c, cld = crumbs([("/tint-percentages/", "Tint percentages"), (None, f"{pct}% tint")])
        net = round(pct * 0.75)
        vs = "".join(
            f'<tr><th><span class="dot" style="--o:{op_out(o):.2f}"></span><a href="{tint_url(o)}">{o}% tint</a></th>'
            f'<td>{"Darker" if o < pct else "Lighter"}: lets through {o}% of light, {"%.1f" % (o / pct) if o > pct else "%.1f" % (pct / o)} times '
            f'{"more" if o > pct else "less"} than {pct}%</td><td>{esc(band_for(o)["privacy"])}</td></tr>'
            for o in t["vs"])
        prev_t = TINT_LIST[i - 1] if i > 0 else None
        next_t = TINT_LIST[i + 1] if i + 1 < len(TINT_LIST) else None
        pn = '<div class="pn">'
        pn += (f'<a class="btn" href="{tint_url(prev_t["pct"])}">&larr; Darker: {prev_t["pct"]}%</a>' if prev_t else "<span></span>")
        pn += (f'<a class="btn" href="{tint_url(next_t["pct"])}">Lighter: {next_t["pct"]}% &rarr;</a>' if next_t else "<span></span>")
        pn += "</div>"
        faq = [
            {"q": f"What does {pct}% tint mean?",
             "a": f"It means the film lets {pct}% of visible light through and blocks {100 - pct}%. The lower the percentage, the darker the tint."},
            {"q": f"Can you see through {pct}% tint at night?",
             "a": b["night"]},
            {"q": f"Can people see into a car with {pct}% tint?",
             "a": b["privacy"]},
        ]
        fq, fld = faq_block(faq)
        body = f"""{c}
<h1>{pct}% window tint</h1>
<p class="answer">{t['answer']}</p>
{visualizer(pct)}
<div class="facts">
<div class="fact"><b>{pct}%</b><span>of visible light passes (VLT)</span></div>
<div class="fact"><b>{100 - pct}%</b><span>of visible light blocked</span></div>
<div class="fact"><b>~{net}%</b><span>measured on typical 75% factory glass</span></div>
<div class="fact"><b>{esc(b['name'])}</b><span>how most people describe it</span></div>
</div>
<div class="prose">
<h2>How {pct}% tint looks from outside</h2><p>{t['look']}</p>
<h2>Seeing out through {pct}% tint</h2><p>{t['inside']}</p>
<h2>Where {pct}% tint is used</h2><p>{t['uses']}</p>
<h2>Is {pct}% tint legal?</h2><p>{t['legal']}</p>
<p>Check your exact combination in the <a href="/vlt-calculator/">VLT calculator</a>.</p>
{shade_states(pct)}
</div>
{LAW_NOTE}
<h2>{pct}% compared with nearby shades</h2>
<div class="table-scroll"><table><thead><tr><th>Shade</th><th>Difference</th><th>Daytime privacy</th></tr></thead><tbody>{vs}</tbody></table></div>
<div class="prose"><p>Heat rejection depends more on the film type than on the shade. See <a href="/window-tint-types/">dyed, carbon and ceramic film compared</a>, or view <a href="/tint-percentages/">all percentages in one chart</a>.</p></div>
{fq}
{pn}
<p class="updated">Last updated {UPDATED}</p>"""
        title = f"{pct}% Tint: What {pct} Percent Window Tint Looks Like, Day and Night"
        page(tint_url(pct), title, t["desc"], body, [cld, fld], scripts=["visualizer.js"])


def build_calc():
    c, cld = crumbs([(None, "VLT calculator")])
    faq = [
        {"q": "How do you calculate combined VLT?",
         "a": "Multiply the transmissions as decimals. A 35% film on 75% glass is 0.35 times 0.75, which is 0.2625, or about 26% VLT."},
        {"q": "What is the VLT of factory car glass?",
         "a": "Ordinary factory side glass usually measures somewhere between 70 and 85% VLT. Factory privacy glass on the rear of SUVs and trucks is much darker, commonly around 15 to 25%. The only way to know your own glass is to measure it with a tint meter."},
        {"q": "What happens if I put tint over tint?",
         "a": "The layers multiply as well. Two layers of 35% film give about 12% before the glass is counted. Stacking film can also cause distortion and is not recommended by most manufacturers."},
    ]
    fq, fld = faq_block(faq)
    body = f"""{c}
<h1>VLT calculator: film plus factory glass</h1>
<p class="answer"><strong>Net VLT is the film percentage multiplied by the glass percentage.</strong> A 35% film on 75% factory glass measures about 26%, not 35%. Enter your numbers to see what a tint meter would read.</p>
<div class="calc">
  <div class="calc-grid">
    <div><label for="vlt-glass">Factory glass VLT (%)<span class="hint">Typical clear car glass is 70 to 85. Use 75 if unsure.</span></label>
      <input id="vlt-glass" type="number" inputmode="decimal" min="1" max="100" value="75"></div>
    <div><label for="vlt-film">Film VLT (%)<span class="hint">The percentage printed on the film.</span></label>
      <input id="vlt-film" type="number" inputmode="decimal" min="1" max="100" value="35"></div>
    <div><label for="vlt-film2">Second film layer (%)<span class="hint">Optional. Leave empty for one layer.</span></label>
      <input id="vlt-film2" type="number" inputmode="decimal" min="1" max="100" placeholder="none"></div>
    <div><label for="vlt-target">Legal limit to meet (%)<span class="hint">Optional. We work out the film you need.</span></label>
      <input id="vlt-target" type="number" inputmode="decimal" min="1" max="100" value="35"></div>
  </div>
  <div class="calc-out"><div class="calc-pane" id="vlt-pane"></div><div class="big" id="vlt-out" aria-live="polite">26%</div>
    <p><span id="vlt-txt">A tint meter on this window should read about 26% VLT.</span><br><strong id="vlt-need"></strong></p></div>
</div>
<div class="prose">
<h2>Why film and glass multiply</h2>
<p>Each layer passes a fraction of the light that reaches it. If the glass passes 75% and the film passes 35% of what is left, the total is 0.75 &times; 0.35 = 0.26. This is why a film can fail a roadside meter test even though its box shows a legal number.</p>
<h2>Common combinations</h2>
</div>
<div class="table-scroll"><table><thead><tr><th>Film</th><th>On 80% glass</th><th>On 75% glass</th><th>On 70% glass</th><th>On 20% privacy glass</th></tr></thead><tbody>
{"".join(f'<tr><th><a href="{tint_url(p)}">{p}%</a></th><td>{p*.80:.0f}%</td><td>{p*.75:.0f}%</td><td>{p*.70:.0f}%</td><td>{p*.20:.0f}%</td></tr>' for p in PCTS)}
</tbody></table></div>
<div class="prose">
<p>The full grid, with privacy glass and real film measurements, is in the <a href="/film-to-glass-chart/">film to glass chart</a>.</p>
<h2>Getting a real measurement</h2>
<p>The calculator is exact arithmetic, but it depends on knowing your glass. Tint shops and many inspection stations have a tint meter and will measure a window in seconds. Meters carry a small tolerance, and some states allow a few points of variance, so avoid choosing a film that lands exactly on the limit.</p>
</div>
{LAW_NOTE}
{fq}
<p class="updated">Last updated {UPDATED}</p>"""
    page("/vlt-calculator/", "VLT Calculator: Net Tint of Film Plus Factory Glass",
         "Work out your real tint percentage. Film and factory glass multiply, so 35% film on 75% glass reads about 26%. Find the film that meets a legal limit.",
         body, [cld, fld], scripts=["vlt.js"])


def shop_box(slug):
    if not AMAZON_TAG:
        return ""
    q = slug.replace("-", "+")
    return (f'<p class="shop">Looking for products? <a rel="sponsored nofollow noopener" target="_blank" '
            f'href="https://www.amazon.com/s?k={q}&tag={AMAZON_TAG}">See {slug.replace("-", " ")} on Amazon</a>. '
            'As an Amazon Associate we earn from qualifying purchases.</p>')


def build_guides():
    for g in GUIDES:
        path = f"/{g['slug']}/"
        trail = ([("/home-window-film/", "Home window film")] if g["group"] == "home" else []) + [(None, g["nav"])]
        c, cld = crumbs(trail)
        secs = "".join(f"<h2>{esc(s['h'])}</h2>\n{s['html']}" for s in g["sections"])
        fq, fld = faq_block(g.get("faq"))
        others = [o for o in GUIDES if o["group"] == g["group"] and o is not g]
        rel = ""
        if g["group"] == "home":
            rel = ('<h2>More home film guides</h2><ul class="cards">' + "".join(
                f'<li><a class="card" href="/{o["slug"]}/"><b>{esc(o["nav"])}</b><span>{esc(o["desc"].split(". ")[0])}.</span></a></li>'
                for o in others) + "</ul>")
        else:
            rel = ('<p><a class="btn" href="/tint-visualizer/">Preview tint shades in the visualiser</a></p>')
        body = f"""{c}
<h1>{esc(g['h1'])}</h1>
<p class="answer">{g['answer']}</p>
<div class="prose">{secs}</div>
{shop_box(g['slug']) if g['group'] == 'home' and g.get('shop', True) else ''}
{fq}
{rel}
<p class="updated">Last updated {UPDATED}</p>"""
        ld = [cld, fld, {"@context": "https://schema.org", "@type": "Article", "headline": g["h1"],
                         "description": g["desc"], "dateModified": TODAY.isoformat(),
                         "mainEntityOfPage": SITE + path,
                         "publisher": {"@type": "Organization", "name": SITE_NAME, "url": SITE + "/"}}]
        page(path, g["title"], g["desc"], body, [x for x in ld if x])


def build_home_hub():
    c, cld = crumbs([(None, "Home window film")])
    cards = "".join(
        f'<li><a class="card" href="/{g["slug"]}/"><b>{esc(g["nav"])}</b><span>{esc(g["desc"])}</span></a></li>'
        for g in GUIDES if g["group"] == "home")
    body = f"""{c}
<h1>Window film for homes and offices</h1>
<p class="answer"><strong>Choose home window film by the problem you want solved.</strong> For privacy at night use frosted film. For daytime privacy with a view use one-way mirror film. For heat use a solar control film rated by TSER. For fading, any quality film blocks about 99% of UV.</p>
<div class="table-scroll"><table>
<thead><tr><th>Your problem</th><th>Film to look at</th><th>Main trade-off</th></tr></thead><tbody>
<tr><th>People can see in, day and night</th><td><a href="/frosted-window-film/">Frosted film</a></td><td>You cannot see out</td></tr>
<tr><th>People can see in during the day</th><td><a href="/one-way-window-film/">One-way mirror film</a></td><td>Reverses at night with lights on</td></tr>
<tr><th>Room overheats in the sun</th><td><a href="/heat-blocking-window-film/">Heat-blocking film</a></td><td>Must be approved for your glass type</td></tr>
<tr><th>Furniture and floors are fading</th><td><a href="/uv-window-film/">UV film</a></td><td>Slows fading, does not stop it</td></tr>
<tr><th>Not sure which privacy type</th><td><a href="/privacy-window-film/">Privacy film comparison</a></td><td>None, start here</td></tr>
</tbody></table></div>
<ul class="cards">{cards}</ul>
<div class="prose">
<h2>Two checks before any purchase</h2>
<ul>
<li><strong>Glass compatibility.</strong> Dark and reflective films heat the glass. On double-glazed, laminated, wired or tinted panes, ask for the manufacturer's film-to-glass chart and follow it.</li>
<li><strong>Which side it goes on.</strong> Most films are fitted indoors. Exterior films exist for glass that cannot take an interior film, and they wear faster.</li>
</ul>
</div>
<p class="updated">Last updated {UPDATED}</p>"""
    page("/home-window-film/", "Home Window Film Guide: Privacy, Heat, UV and Frosted",
         "Pick home window film by the problem: frosted for night privacy, mirror film for daytime privacy, solar film for heat, clear UV film for fading. Start here.",
         body, [cld])


# --------------------------------------------------------------------------
# State tint laws (data/states.yaml, each state verified against its source)
# --------------------------------------------------------------------------

def lim(v):
    if v == "any":
        return "Any darkness"
    if v == "none":
        return "No film"
    return f"{v}% or lighter"


def lim_short(v):
    return {"any": "any", "none": "no film"}.get(v, f"{v}%")


def law_checker(pre=None):
    opts = "".join(
        f'<option value="{s["abbr"]}"{" selected" if s["abbr"] == pre else ""}>{esc(s["name"])}</option>'
        for s in STATES)
    data = {s["abbr"]: {"n": s["name"], "f": s["front"], "b": s["back"], "r": s["rear"],
                        "u": f'/tint-laws/{s["slug"]}/'} for s in STATES}
    return f"""<div class="calc" id="law-check" data-laws='{json.dumps(data, separators=(",", ":"))}'>
  <div class="calc-grid">
    <div><label for="lc-state">State</label><select id="lc-state">{opts}</select></div>
    <div><label for="lc-veh">Vehicle<span class="hint">SUVs, pickups and vans are usually multipurpose vehicles.</span></label>
      <select id="lc-veh"><option value="car">Car (sedan, coupe, hatchback, wagon)</option><option value="mpv">SUV, pickup, van or minivan</option></select></div>
    <div><label for="lc-win">Window</label>
      <select id="lc-win"><option value="f">Front side windows</option><option value="b">Rear side windows</option><option value="r">Rear window</option></select></div>
    <div><label for="lc-vlt">Your tint (% VLT)<span class="hint">The meter reading through film and glass.</span></label>
      <input id="lc-vlt" type="number" inputmode="decimal" min="1" max="100" value="20"></div>
  </div>
  <div class="calc-out"><div class="big" id="lc-out" aria-live="polite"></div>
    <p><span id="lc-txt">Choose a state, vehicle and window to compare your tint with the limit.</span></p></div>
</div>"""


def law_table(rows):
    body = "".join(
        f'<tr><th><a href="/tint-laws/{s["slug"]}/">{esc(s["name"])}</a></th>'
        f'<td>{lim_short(s["front"])}</td><td>{lim_short(s["back"]["car"])}</td>'
        f'<td>{lim_short(s["rear"]["car"])}</td><td>{lim_short(s["back"]["mpv"])}</td></tr>'
        for s in rows)
    return ('<div class="table-scroll"><table><thead><tr><th>State</th><th>Front sides</th>'
            '<th>Rear sides, car</th><th>Rear window, car</th><th>Behind driver, SUV or truck</th>'
            f'</tr></thead><tbody>{body}</tbody></table></div>')


def build_laws():
    n = len(STATES)
    c, cld = crumbs([(None, "Tint laws by state")])
    faq = [
        {"q": "What does the percentage in a tint law mean?",
         "a": "It is the minimum visible light transmission (VLT) the window must have, measured through the film and the factory glass together. A 35% limit means at least 35% of light must pass, so a lower number is darker and fails."},
        {"q": "Why are SUVs and trucks treated differently?",
         "a": "Many states exempt the windows behind the driver on multipurpose passenger vehicles, a federal class that covers most SUVs, pickups and vans. The class is printed on the label inside the driver's door."},
        {"q": "Does my home state's law apply when I drive in another state?",
         "a": "Not reliably. Some states, such as North Carolina, accept a vehicle that meets the rules of the state where it is registered. Others, such as Georgia, apply their limit to visiting vehicles as well."},
    ]
    fq, fld = faq_block(faq)
    body = f"""{c}
<h1>Window tint laws by state</h1>
<p class="answer"><strong>Every state sets its own tint limit, from no front film at all to {min(x["front"] for x in STATES if isinstance(x["front"], int))}% VLT.</strong> The table shows the minimum VLT for each window. We publish a state only after reading its own statute or agency page, so the list grows as each one is checked.</p>
<h2>Is my tint legal?</h2>
{law_checker()}
<h2>Legal tint limits, {n} states checked so far</h2>
{law_table(STATES)}
<p class="updated">Numbers are minimum VLT. "any" means no darkness limit, usually with a requirement for mirrors on both sides. Checked against each state's source on {LAW_CHECKED}.</p>
<div class="prose">
<h2>How to read a tint law</h2>
<p>Limits are set per window: windshield, front side windows, rear side windows and rear window. The front side windows nearly always have the strictest rule, because officers and other drivers need to see the driver. The number is what a tint meter reads on the finished window, which is lower than the number on the film box. Use the <a href="/vlt-calculator/">VLT calculator</a> to work out your real figure, and the <a href="/tint-visualizer/">tint visualiser</a> to see how dark each limit looks.</p>
<h2>What we check, and what we do not</h2>
<p>Each state page links the statute, regulation or agency page its numbers came from and the date we read it. Laws change, officers have discretion, and this is general information, not legal advice. If a ticket or an inspection depends on it, read the linked source or ask the state agency.</p>
</div>
{fq}
<p class="updated">Last updated {UPDATED}</p>"""
    page("/tint-laws/", "Window Tint Laws by State: Legal Limits Chart and Checker",
         f"Legal window tint limits by state in one chart, with an is-my-tint-legal checker. {n} states checked against their own statutes so far, each with its source.",
         body, [cld, fld], scripts=["laws.js"])

    for s in STATES:
        name, front = s["name"], s["front"]
        c, cld = crumbs([("/tint-laws/", "Tint laws"), (None, name)])
        if front == "none":
            lead = (f"<strong>{name} does not allow film on the front side windows.</strong> "
                    f"Windows behind the driver can be any darkness.")
            dshort = "no film on the front side windows"
        else:
            same = s["back"]["car"] == front
            lead = (f"<strong>The legal tint limit in {name} is {front}% VLT on the front side windows.</strong> "
                    + ("The same limit applies to the rear side windows of a car."
                       if same else
                       f"Rear side windows on a car: {lim(s['back']['car']).lower()}."))
            dshort = f"{front}% VLT on the front side windows"
        rows = [
            ("Windshield", s["windshield"], s["windshield"]),
            ("Front side windows", s["front_text"], s["front_text"]),
            ("Rear side windows", lim(s["back"]["car"]), lim(s["back"]["mpv"])),
            ("Rear window", lim(s["rear"]["car"]), lim(s["rear"]["mpv"])),
        ]
        trs = "".join(
            (f'<tr><th>{w}</th><td colspan="2">{esc(a)}</td></tr>' if a == b else
             f'<tr><th>{w}</th><td>{esc(a)}</td><td>{esc(b)}</td></tr>') for w, a, b in rows)
        nums = [v for v in (front, s["back"]["car"]) if isinstance(v, int)]
        see = ""
        if nums:
            links = ", ".join(
                f'<a href="{tint_url(min(PCTS, key=lambda p: abs(p - v)))}">{min(PCTS, key=lambda p: abs(p - v))}% tint</a>'
                for v in dict.fromkeys(nums))
            see = f"<p>To see how dark the limit looks from outside and from the driver's seat, open {links}.</p>"
        srcs = "".join(f'<li><a href="{x["url"]}" rel="noopener">{esc(x["label"])}</a></li>' for x in s["sources"])
        faq = [
            {"q": f"What is the darkest legal tint in {name}?",
             "a": (f"On the front side windows, none: {s['front_text']}" if front == "none"
                   else f"On the front side windows the limit is {front}% VLT. {s['front_text']}")
                  + f" Rear side windows on a car: {lim(s['back']['car']).lower()}."},
            {"q": f"Is 20% tint legal in {name}?",
             "a": ("Not on the front side windows. " if front == "none" or front > 20 else "Yes on the front side windows. ")
                  + ("On the rear side windows of a car it is legal."
                     if s["back"]["car"] == "any" or (isinstance(s["back"]["car"], int) and s["back"]["car"] <= 20)
                     else "It is also too dark for the rear side windows of a car.")
                  + (" Behind the driver on an SUV, pickup or van it is legal."
                     if s["back"]["mpv"] == "any" or (isinstance(s["back"]["mpv"], int) and s["back"]["mpv"] <= 20)
                     else " It is too dark behind the driver on an SUV, pickup or van as well.")},
            {"q": f"Is there a medical exemption for window tint in {name}?", "a": s["medical"]},
        ]
        fq, fld = faq_block(faq)
        others = "".join(f'<li><a href="/tint-laws/{o["slug"]}/">{esc(o["name"])}</a></li>'
                         for o in STATES if o is not s)
        body = f"""{c}
<h1>{name} window tint law</h1>
<p class="answer">{lead} Checked against the state's own source on {LAW_CHECKED}.</p>
<div class="table-scroll"><table><thead><tr><th>Window</th><th>Car</th><th>SUV, pickup or van</th></tr></thead><tbody>
{trs}
</tbody></table></div>
<p class="updated">Percentages are minimum VLT through film and glass together. A lower number is darker.</p>
<div class="prose">
<h2>Rear window</h2>
<p>{esc(s["rear_text"])}</p>
<h2>Reflective and coloured film</h2>
<p>{esc(s["reflect"])}</p>
<h2>Tolerance when the window is metered</h2>
<p>{esc(s["tolerance"])} Because factory glass already blocks some light, a film printed with the legal number will usually read below it. The <a href="/vlt-calculator/">VLT calculator</a> shows the film you need to stay legal.</p>
<h2>Medical exemption</h2>
<p>{esc(s["medical"])}</p>
<h2>Also worth knowing</h2>
<p>{esc(s["extra"])}</p>
{see}
</div>
<h2>Check your tint in {name}</h2>
{law_checker(s["abbr"])}
<div class="prose">
<h2>Source</h2>
<p>The numbers on this page come from {esc(s["cite"])}, read on {LAW_CHECKED}:</p>
<ul>{srcs}</ul>
<p>This page is general information, not legal advice. Laws change, so read the linked source if a ticket or inspection depends on it.</p>
</div>
{fq}
<h2>Other states</h2>
<ul class="inline-list">{others}</ul>
<p class="updated">Last updated {UPDATED}</p>"""
        desc = (f"{name} tint law: {dshort}, rear sides {lim_short(s['back']['car'])} on cars. "
                f"Limits by window for cars and SUVs, checked against the state's own source.")
        page(f"/tint-laws/{s['slug']}/", f"{name} Window Tint Law: Legal Tint Percentages by Window",
             desc, body, [cld, fld], scripts=["laws.js"])


# --------------------------------------------------------------------------
# Film to glass chart and film spec pages
# --------------------------------------------------------------------------

FILMS = load("films.yaml")
MAKERS = FILMS["makers"]
SERIES = FILMS["series"]
FILM_CHECKED = FILMS["checked"].strftime("%-d %B %Y")
GLASS_COLS = [90, 85, 80, 75, 70]
PRIVACY_COLS = [25, 20, 15]
FILM_ROWS = [5, 15, 20, 25, 30, 35, 40, 50, 60, 70, 80]


def series_title(s):
    return f"{MAKERS[s['maker']]['name']} {s['name']}"


def series_url(s):
    return f"/film-specs/{s['slug']}/"


def rng(vals):
    return f"{min(vals)}%" if min(vals) == max(vals) else f"{min(vals)} to {max(vals)}%"


def spec_table(s, t):
    m = MAKERS[s["maker"]]
    rows = "".join(
        f'<tr><th>{esc(series_title(s))} {esc(r[0])}</th><td>{r[1]}%</td><td>{r[2]}%</td><td>{r[3]}%</td>'
        f'<td>{esc(str(r[4]))}%</td><td>{esc(str(r[5]))}%</td><td>{r[6]}%</td><td>{r[7]}%</td></tr>'
        for r in t["rows"])
    return ('<div class="table-scroll"><table><thead><tr><th>Film</th><th>VLT</th>'
            '<th>Heat rejected (TSER)</th><th>IR energy (IRER)</th>'
            f'<th>{esc(m["ir_short"])}</th><th>UV block</th><th>Glare cut</th>'
            f'<th>Reflectance</th></tr></thead><tbody>{rows}</tbody></table></div>')


def measured_on_auto_glass():
    """3M publishes each shade on 73% green automotive glass. Compare it with
    the simple multiplication of the clear-glass figure."""
    out = []
    for s in SERIES:
        auto = [t for t in s["tables"] if t.get("auto")]
        if not auto:
            continue
        for r in auto[0]["rows"]:
            out.append(f'<tr><th><a href="{series_url(s)}">{esc(series_title(s))} {esc(r[0])}</a></th>'
                       f'<td>{esc(r[0])}%</td><td>{r[1]}%</td></tr>')
    return ('<div class="table-scroll"><table><thead><tr><th>Film</th><th>Shade name</th>'
            '<th>Measured on 73% VLT car glass</th></tr></thead>'
            f'<tbody>{"".join(out)}</tbody></table></div>')


def build_film_glass():
    c, cld = crumbs([(None, "Film to glass chart")])
    head_cells = "".join(f"<th>{g}% glass</th>" for g in GLASS_COLS + PRIVACY_COLS)
    rows = "".join(
        "<tr><th>" + (f'<a href="{tint_url(p)}">{p}% film</a>' if p in PCTS else f"{p}% film") + "</th>"
        + "".join(f"<td>{p * g / 100:.0f}%</td>" for g in GLASS_COLS + PRIVACY_COLS) + "</tr>"
        for p in FILM_ROWS)
    limits = sorted({s["front"] for s in STATES if isinstance(s["front"], int)}, reverse=True)

    def need(limit, glass):
        f = math.ceil(limit * 100 / glass - 1e-9)
        return "No film fits" if f > 100 else f"{f}% or lighter"

    def states_at(limit):
        names = [s for s in STATES if s["front"] == limit]
        if len(names) > 4:
            return f"{len(names)} states"
        return ", ".join(f'<a href="/tint-laws/{s["slug"]}/">{esc(s["name"])}</a>' for s in names)

    lrows = "".join(
        f"<tr><th>{l}%</th>" + "".join(f"<td>{need(l, g)}</td>" for g in (80, 75, 70))
        + f"<td>{states_at(l)}</td></tr>" for l in limits)
    faq = [
        {"q": "What does 35% film measure on factory glass?",
         "a": "It depends on the glass. By multiplication, a film that passes 35% reads about 28% on 80% glass, 26% on 75% glass and 25% on 70% glass. 3M's own data sheet shows its Color Stable 35 at 32% on 73% car glass, because the bare film is lighter than its name."},
        {"q": "Can I put film over factory privacy glass?",
         "a": "Yes, and many owners do it for heat and UV protection. The result gets dark quickly: a 35% film over 20% privacy glass reads about 7%. A 70% or 80% film keeps the look almost unchanged."},
        {"q": "Why does my tint meter read differently from this chart?",
         "a": "The chart is exact arithmetic for the numbers you put in, but glass varies between cars and film shade names are nominal. A film sold as 35 may pass a few points more or less than 35% on its own. Meters also carry a tolerance of a few points."},
    ]
    fq, fld = faq_block(faq)
    body = f"""{c}
<h1>Film to glass chart: net tint by film and glass</h1>
<p class="answer"><strong>Find the film in the left column and your glass along the top. The cell is what a tint meter should read.</strong> Film and glass multiply, so 35% film on 75% glass gives about 26%, and the same film over 20% privacy glass gives 7%.</p>
<div class="table-scroll"><table><thead><tr><th>Film VLT</th>{head_cells}</tr></thead><tbody>
{rows}
</tbody></table></div>
<p class="prose">Columns from 70 to 90% cover ordinary factory side glass. The 15 to 25% columns are the dark privacy glass fitted behind the front doors of many SUVs, vans and pickups. For any other pair of numbers, use the <a href="/vlt-calculator/">VLT calculator</a>.</p>
<div class="prose">
<h2>Which film meets a front window limit</h2>
<p>State limits apply to the film and glass together. This table turns each front side window limit found in the <a href="/tint-laws/">state tint laws</a> we have checked into the lightest film that still meets it on three common glass values. Leave a few points of margin, because meters and film both vary.</p>
</div>
<div class="table-scroll"><table><thead><tr><th>Legal limit (net VLT)</th><th>Film on 80% glass</th><th>Film on 75% glass</th><th>Film on 70% glass</th><th>Where the front limit applies</th></tr></thead><tbody>
{lrows}
</tbody></table></div>
<div class="prose">
<h2>What real films measure on car glass</h2>
<p>The shade name on a film is a label, not a measurement. 3M publishes what each of its films reads when applied to 6 mm green automotive glass with 73% VLT, which is close to the side glass on many cars. These are the maker's own figures, taken from the data sheets linked on each <a href="/film-specs/">film spec page</a>.</p>
</div>
{measured_on_auto_glass()}
<div class="prose">
<p>Notice that several films read lighter than multiplication of the shade name would suggest. A film named 35 would give about 26% on 73% glass if it passed exactly 35%, yet the three films named 35 above read between 32 and 37%. Other films run darker than their name. Ask the shop for the film's data sheet, or have a sample metered on your own window.</p>
<h2>How to find your glass value</h2>
<p>There is no reliable list by car model, since glass differs by trim, year and supplier. A tint shop or inspection station can meter bare glass in seconds. If you cannot measure, 75% is a reasonable working figure for clear side glass and 20% for privacy glass, and the answer will be within a few points.</p>
</div>
{LAW_NOTE}
{fq}
<p class="updated">Film figures read from the makers' data sheets on {FILM_CHECKED}. Last updated {UPDATED}</p>"""
    page("/film-to-glass-chart/", "Film to Glass Chart: Net VLT of Tint on Factory Glass",
         "Film to glass chart: the net tint of 5 to 80% film on 70 to 90% factory glass and on privacy glass. 35% film on 75% glass reads 26%. With legal limit table.",
         body, [cld, fld])


def build_film_specs():
    c, cld = crumbs([(None, "Film specs")])

    def first(s):
        return s["tables"][0]["rows"]

    rows = "".join(
        f'<tr><th><a href="{series_url(s)}">{esc(series_title(s))}</a></th><td>{esc(s["type"].capitalize())}</td>'
        f'<td>{len(first(s))}</td><td>{rng([r[1] for r in first(s)])}</td><td>{rng([r[2] for r in first(s)])}</td>'
        f'<td>{rng([r[3] for r in first(s)])}</td></tr>' for s in SERIES)
    mid = []
    for s in SERIES:
        r = next((r for r in first(s) if r[0] == "35"), None)
        if r:
            mid.append(f'<tr><th><a href="{series_url(s)}">{esc(series_title(s))} 35</a></th><td>{r[1]}%</td>'
                       f'<td>{r[2]}%</td><td>{r[3]}%</td><td>{r[6]}%</td>'
                       f'<td>{esc(s["tables"][0]["glass"])}</td></tr>')
    methods = "".join(f"<li><strong>{esc(m['name'])}.</strong> {esc(m['method'])}</li>" for m in MAKERS.values())
    nfilms = sum(len(first(s)) for s in SERIES)
    body = f"""{c}
<h1>Window film specs by brand and series</h1>
<p class="answer"><strong>{nfilms} automotive films in {len(SERIES)} series from 3M, LLumar and XPEL, with the numbers each maker publishes.</strong> Every figure is copied from the maker's own data sheet, which is linked on the series page. Nothing here is estimated or measured by us.</p>
<div class="table-scroll"><table><thead><tr><th>Series</th><th>Film type</th><th>Shades</th><th>VLT range</th><th>Total solar energy rejected</th><th>IR energy rejection</th></tr></thead><tbody>
{rows}
</tbody></table></div>
<div class="prose">
<h2>The 35 shade in each series</h2>
<p>The medium shade is the easiest place to see how film type changes heat rejection at a similar darkness. Compare within one brand first. Figures from different brands are measured on different test glass, so small gaps between brands do not mean much.</p>
</div>
<div class="table-scroll"><table><thead><tr><th>Film</th><th>VLT</th><th>Total solar energy rejected</th><th>IR energy rejection</th><th>Glare reduction</th><th>Test glass</th></tr></thead><tbody>
{"".join(mid)}
</tbody></table></div>
<div class="prose">
<h2>How to read the numbers</h2>
<ul>
<li><strong>VLT</strong> is visible light transmission: how much light gets through the film and the test glass. It is rarely equal to the shade name. See the <a href="/film-to-glass-chart/">film to glass chart</a> for what a film reads on car glass.</li>
<li><strong>Total solar energy rejected (TSER)</strong> is the share of all the sun's energy the window keeps out. It is the best single number for how much cooler the car will feel.</li>
<li><strong>IR energy rejection</strong> covers the infrared band from 780 to 2,500 nm, including heat the film absorbs and passes inward. It is a fair way to compare films.</li>
<li><strong>Headline IR rejection</strong> figures in the high 90s are measured over a narrow band or at one wavelength. They look impressive and say less. Each series page labels which one the maker uses.</li>
<li><strong>UV block</strong> is near 99% for every film here, including the cheapest dyed ones.</li>
</ul>
<h2>How each maker tests</h2>
<ul>{methods}</ul>
<p>For what the film types are and how they age, see <a href="/window-tint-types/">film types compared</a>.</p>
</div>
<p class="note"><strong>Independent reference.</strong> {SITE_NAME} is not affiliated with 3M, LLumar, Eastman or XPEL. Product names belong to their owners. Makers revise their films and data sheets, so confirm current figures with the maker or an authorised installer before you buy.</p>
<p class="updated">Data sheets read on {FILM_CHECKED}. Last updated {UPDATED}</p>"""
    page("/film-specs/", "Window Film Specs: 3M, LLumar and XPEL Compared",
         f"Specs for {nfilms} car window films from 3M, LLumar and XPEL: VLT, total solar energy rejected, infrared, UV and glare, copied from each maker's data sheet.",
         body, [cld])

    for s in SERIES:
        m = MAKERS[s["maker"]]
        title = series_title(s)
        path = series_url(s)
        c, cld = crumbs([("/film-specs/", "Film specs"), (None, title)])
        base = first(s)
        vl, ts = [r[1] for r in base], [r[2] for r in base]
        best = max(base, key=lambda r: r[2])
        tables = "".join(f"<h2>{esc(title)} on {esc(t['glass'])}</h2>\n{spec_table(s, t)}" for t in s["tables"])
        auto_note = ""
        if len(s["tables"]) > 1:
            auto_note = ("<p>The second table is the useful one for tint laws. It shows what each shade reads on green "
                         "automotive glass with 73% VLT, which is the kind of number a roadside tint meter gives.</p>")
        sibs = [o for o in SERIES if o["maker"] == s["maker"] and o is not s]
        rel = ('<h2>More ' + esc(m["name"]) + ' series</h2><ul class="cards">' + "".join(
            f'<li><a class="card" href="{series_url(o)}"><b>{esc(series_title(o))}</b><span>{esc(o["type"].capitalize())} film. '
            f'TSER {rng([r[2] for r in first(o)])}.</span></a></li>' for o in sibs) + "</ul>") if sibs else ""
        body = f"""{c}
<h1>{esc(title)} specs: VLT, heat rejection and UV by shade</h1>
<p class="answer"><strong>{esc(title)} comes in {len(base)} shades that measure {rng(vl)} VLT and reject {rng(ts)} of total solar energy on {esc(s['tables'][0]['glass'])}.</strong> {esc(s['blurb'])} The highest heat rejection is {esc(title)} {esc(best[0])} at {best[2]}%.</p>
{tables}
<div class="prose">
{auto_note}
<h2>Reading this table</h2>
<p>The shade name is a label. The VLT column is what the maker measured, and it can sit several points above or below the name. Total solar energy rejected (TSER) is the number to compare for comfort. IRER is infrared energy rejection across 780 to 2,500 nm. The column headed "{esc(m['ir_short'])}" is the maker's headline infrared figure ({esc(m['ir_label'])}), which is measured more narrowly than IRER. The <a href="/film-specs/">film specs overview</a> explains each term.</p>
<h2>How these figures were measured</h2>
<p>{esc(m['method'])}</p>
<p>Source: <a href="{esc(s['url'])}" rel="noopener nofollow" target="_blank">{esc(s['doc'])}</a>, read on {FILM_CHECKED}.</p>
<h2>Will it be legal on your car?</h2>
<p>Take the VLT from the table, allow for your own glass with the <a href="/film-to-glass-chart/">film to glass chart</a>, then compare the result with your state in <a href="/tint-laws/">tint laws by state</a>.</p>
</div>
{rel}
<p class="note"><strong>Independent reference.</strong> {SITE_NAME} is not affiliated with {esc(m['name'])}. Makers revise their films and data sheets, so confirm current figures with the maker or an authorised installer.</p>
<p class="updated">Data sheet read on {FILM_CHECKED}. Last updated {UPDATED}</p>"""
        desc = (f"{title} specs for all {len(base)} shades: VLT {rng(vl)}, total solar energy rejected {rng(ts)}. "
                f"UV, glare and infrared figures from the maker's data sheet.")
        page(path, f"{title} Specs: VLT, TSER and IR Rejection by Shade", desc, body, [cld])


def email_link():
    return f'<!--email_off--><a href="mailto:{EMAIL}">{EMAIL}</a><!--/email_off-->'


def build_static_pages():
    c, cld = crumbs([(None, "About")])
    page("/about/", "About GlassFilmChart",
         "GlassFilmChart is an independent reference for window tint and glass film. We sell nothing and install nothing. Here is how the pages and tools are made.",
         f"""{c}<h1>About GlassFilmChart</h1><div class="prose">
<p>GlassFilmChart is an independent reference site about window tint for cars and window film for buildings. We do not sell film and we are not installers, so we have no reason to push you towards a darker shade or a dearer product.</p>
<h2>How we work</h2>
<ul>
<li><strong>Answers first.</strong> Every page opens with the answer, then explains it.</li>
<li><strong>No invented numbers.</strong> Where a figure varies by product or by vehicle, we say so and give a range rather than false precision.</li>
<li><strong>Laws from the source.</strong> State tint law pages are published only after the figures have been checked against the state's own statute or agency page, with a link and a verification date on each page.</li>
<li><strong>Honest previews.</strong> The tint visualiser is an illustration based on simple light arithmetic. It is a guide for narrowing your choice, not a promise of how your car will look.</li>
</ul>
<h2>Corrections</h2>
<p>If you spot an error, please tell us at {email_link()} and we will check it and fix it.</p></div>""", [cld])

    c, cld = crumbs([(None, "Contact")])
    page("/contact/", "Contact GlassFilmChart",
         "Contact GlassFilmChart by email to report an error, suggest a page or ask about the tint visualiser. We read every message and correct mistakes quickly.",
         f"""{c}<h1>Contact</h1><div class="prose">
<p>Email us at {email_link()}.</p>
<p>We welcome corrections, suggestions for new charts and questions about how the tools work. We cannot give legal advice on a specific tint ticket, and we do not recommend individual installers.</p></div>""", [cld])

    c, cld = crumbs([(None, "Privacy")])
    page("/privacy/", "Privacy Policy | GlassFilmChart",
         "GlassFilmChart privacy policy: the site needs no account and the tools run in your browser. This page explains cookies, analytics and advertising partners.",
         f"""{c}<h1>Privacy policy</h1><div class="prose">
<p>Last updated {UPDATED}.</p>
<p>GlassFilmChart ({DOMAIN}) is a reference website. You do not need an account, and the tint visualiser and VLT calculator run entirely in your browser. The values you enter are not sent to us.</p>
<h2>Hosting and server logs</h2>
<p>The site is hosted on GitHub Pages. GitHub may log technical data such as your IP address when your browser requests a page, as described in GitHub's privacy statement.</p>
<h2>Analytics and advertising</h2>
<p>We use Google Analytics and Ahrefs Web Analytics to count visits. Ahrefs Web Analytics sets no cookies and does not identify individual visitors. We may use advertising to fund the site. Where these services set cookies or process personal data, visitors in the European Economic Area, the United Kingdom and Switzerland are asked for consent first, and nothing is stored for those purposes until consent is given. Third-party vendors, including Google, may use cookies to serve ads based on your prior visits to this or other websites. You can opt out of personalised advertising at <a href="https://www.google.com/settings/ads" rel="noopener">Google Ads Settings</a>.</p>
<h2>Affiliate links</h2>
<p>Some pages may contain affiliate links. If you buy through such a link we may earn a commission at no extra cost to you. Affiliate links are marked as sponsored.</p>
<h2>Your rights</h2>
<p>Depending on where you live, you may have the right to access, correct or delete personal data held about you. We hold no accounts or profiles, but you can contact us with any request at {email_link()}.</p></div>""", [cld])

    c, cld = crumbs([(None, "Terms")])
    page("/terms/", "Terms of Use | GlassFilmChart",
         "GlassFilmChart terms of use: content is general information, not legal or professional advice. Check tint laws and glass compatibility before fitting any film.",
         f"""{c}<h1>Terms of use</h1><div class="prose">
<p>Last updated {UPDATED}.</p>
<p>The content on {DOMAIN} is general information. It is not legal advice, and it is not a substitute for the instructions of a film manufacturer, a qualified installer or a glazing professional.</p>
<ul>
<li><strong>Laws.</strong> Window tint rules differ by jurisdiction and change over time. Confirm the current rule with the relevant authority before fitting film to a vehicle.</li>
<li><strong>Previews and calculators.</strong> The tint visualiser is an illustration and the calculator depends on the numbers you enter. Actual appearance and meter readings will differ.</li>
<li><strong>Glass safety.</strong> Fitting film to glass that is not approved for it can cause damage. Follow the manufacturer's film-to-glass guidance.</li>
<li><strong>No warranty.</strong> The site is provided as is, without warranties of any kind. To the extent permitted by law we accept no liability for loss arising from use of the site.</li>
</ul>
<p>Questions: {email_link()}.</p></div>""", [cld])

    PAGES["/404.html"] = (
        head("Page not found | GlassFilmChart", "Page not found.", "/404.html", noindex=True)
        + header("/404.html")
        + '<main id="main-content"><div class="wrap"><h1>Page not found</h1>'
          '<p>That page does not exist. Try the <a href="/tint-visualizer/">tint visualiser</a> '
          'or the <a href="/tint-percentages/">tint percentage chart</a>.</p></div></main>\n'
        + footer() + "</body>\n</html>\n")


# --------------------------------------------------------------------------
# Output and checks
# --------------------------------------------------------------------------

FAVICON = ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 32 32">'
           + LOGO.split(">", 1)[1])


def check():
    errors = []
    seen = {}
    for path, d in DESCS.items():
        if not 120 <= len(d) <= 160:
            errors.append(f"description length {len(d)} on {path}")
        if d in seen:
            errors.append(f"duplicate description on {path} and {seen[d]}")
        seen[d] = path
    titles = {}
    for path, doc in PAGES.items():
        t = re.search(r"<title>(.*?)</title>", doc).group(1)
        if t in titles:
            errors.append(f"duplicate title on {path} and {titles[t]}")
        titles[t] = path
        for href in re.findall(r'href="(/[^"#?]*)', doc):
            if href in PAGES or (STATIC / href.lstrip("/")).exists() or href == "/favicon.svg":
                continue
            errors.append(f"broken link {href} on {path}")
        if "—" in doc:
            errors.append(f"em dash on {path}")
    if errors:
        sys.exit("QC failed:\n  " + "\n  ".join(sorted(set(errors))))


def write():
    if OUT.exists():
        shutil.rmtree(OUT)
    shutil.copytree(STATIC, OUT)
    for path, doc in PAGES.items():
        f = OUT / path.lstrip("/")
        if path.endswith("/"):
            f = f / "index.html"
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(doc, encoding="utf-8")
    (OUT / "favicon.svg").write_text(FAVICON, encoding="utf-8")
    (OUT / "CNAME").write_text(DOMAIN + "\n")
    (OUT / ".nojekyll").write_text("")
    urls = sorted(p for p in PAGES if p.endswith("/") and p not in NOINDEX)
    sm = ('<?xml version="1.0" encoding="UTF-8"?>\n'
          '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
          + "".join(f"<url><loc>{SITE}{u}</loc><lastmod>{TODAY.isoformat()}</lastmod></url>\n" for u in urls)
          + "</urlset>\n")
    (OUT / "sitemap.xml").write_text(sm)
    (OUT / "robots.txt").write_text(f"User-agent: *\nAllow: /\n\nSitemap: {SITE}/sitemap.xml\n")
    return len(urls)


def main():
    build_home()
    build_visualizer()
    build_percent_hub()
    build_percent_pages()
    build_calc()
    build_laws()
    build_film_glass()
    build_film_specs()
    build_guides()
    build_home_hub()
    build_static_pages()
    check()
    n = write()
    print(f"Built {len(PAGES)} files ({n} indexable pages) into {OUT}")


if __name__ == "__main__":
    main()
