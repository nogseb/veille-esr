#!/usr/bin/env python3
"""Build the source-controlled ESR watch into a portable static website."""
import csv
import html
import json
import shutil
import hashlib
import re
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "dist"
DATA = json.loads((ROOT / "content/editions.json").read_text(encoding="utf-8"))
AXES = {axis["id"]: axis for axis in DATA["axes"]}
EDITIONS = sorted(DATA["editions"], key=lambda item: item["date"], reverse=True)
SITE = DATA["site"]
BASE = SITE["url"]
POLICY = DATA["editorialPolicy"]
TIMING = {"week": "", "context": "Actu hors période", "observation": "Dispositif observé"}


def esc(value):
    return html.escape(str(value), quote=True)


def arrow():
    return '<svg aria-hidden="true" viewBox="0 0 24 24" fill="none"><path d="M5 19 19 5M5 5h14v14" stroke="currentColor" stroke-width="1.7"/></svg>'


def external(url, label, css=""):
    if not url.startswith("https://"):
        raise ValueError(f"Invalid source URL: {url}")
    return f'<a class="{esc(css)}" href="{esc(url)}" target="_blank" rel="noopener noreferrer">{esc(label)}{arrow()}<span class="sr-only"> (nouvel onglet)</span></a>'


def featured_source(source):
    if not source["url"].startswith("https://"):
        raise ValueError(f"Invalid source URL: {source['url']}")
    return f'''<div class="featured-source"><span class="featured-source-label">Source</span><a class="featured-source-link" href="{esc(source["url"])}" target="_blank" rel="noopener noreferrer"><span>{esc(source["publisher"])}</span>{arrow()}<span class="sr-only"> (nouvel onglet)</span></a></div>'''

def prefix(route):
    return "../" * len([part for part in route.split("/") if part]) or "./"


def asset(path, name):
    version = hashlib.sha256((ROOT / "assets" / name).read_bytes()).hexdigest()[:10]
    return f"{path}assets/{name}?v={version}"


SOCIAL_SIZE = (1200, 630)
DEFAULT_SHARE_ALT = "Veille Concurrents & ESR de TBS Education : surveiller largement, publier peu, décider mieux."


def share_label(edition):
    """Numéro de semaine affiché dans les partages (S50), ou None pour une édition sans numéro."""
    match = re.search(r"S(\d+)", edition.get("status", "")) or re.search(r"-s(\d+)", edition["id"])
    return f"S{match.group(1)}" if match else None


def share_period(edition):
    """« 30 novembre – 6 décembre 2026 » devient « 30 novembre au 6 décembre 2026 »."""
    raw = edition["period"].split(" · ")[0]
    return raw.replace(" – ", " au ", 1) if " – " in raw else raw.replace("–", " au ", 1)


def edition_share(edition):
    """Titre, description et vignette de partage propres à une édition."""
    label = share_label(edition)
    short = edition["title"].split(" — ")[0]
    named = f"Veille {label}" if label else f'Veille du {edition["dateLabel"]}'
    image = f'social/{edition["id"]}.png'
    if not (ROOT / "assets" / image).is_file():
        raise ValueError(f'Missing share image assets/{image}: run scripts/social-images.cjs')
    count = len(edition["signals"])
    description = (f"Semaine du {share_period(edition)} · {count} signaux sourcés pour TBS Education. "
                   f'À retenir : {edition["featuredTitle"]}')
    return {
        "page_title": f"{named} · {short}",
        "title": f"Veille Concurrents & ESR {label} · {short}" if label else f"{named} · {short}",
        "description": description,
        "image": image,
        "alt": (f"Vignette de la veille Concurrents & ESR de TBS Education, semaine du {share_period(edition)} : {short}. "
                f'Signal à retenir ({edition["featuredFact"]}) : {edition["featuredTitle"]}'),
        "type": "article",
        "published": edition["date"],
    }


def shell(route, title, description, body, active="edition", edition=None, share=None):
    p = prefix(route)
    share = share or {}
    nav = [("edition", "", "La veille"), ("archives", "archives/", "Archives"),
           ("axes", "axes/", "Les 8 axes"), ("sources", "sources/", "Sources"),
           ("methode", "methode/", "La méthode")]
    nav_links = []
    for key, path, label in nav:
        current = ' aria-current="page"' if key == active else ""
        nav_links.append(f'<a href="{p}{path}"{current}>{label}</a>')
    links = "".join(nav_links)
    canonical = BASE + route
    robots = '<meta name="robots" content="noindex">' if route == "404/" else ""
    share_title = share.get("title", f"{title} — TBS Education")
    share_description = share.get("description", description)
    social_image = BASE + asset("", share.get("image", "social.png"))
    share_alt = share.get("alt", DEFAULT_SHARE_ALT)
    article_meta = (f'<meta property="article:published_time" content="{esc(share["published"])}">'
                    '<meta property="article:section" content="Veille Concurrents &amp; ESR">') if share.get("published") else ""
    readings = perspectives_footer(edition or EDITIONS[0], p) if route != "404/" and title != "Page introuvable" else ""
    perspectives_slot = "<!-- perspectives-slot -->"
    footer_readings = readings
    if readings and perspectives_slot in body:
        body = body.replace(perspectives_slot, readings, 1)
        footer_readings = ""
    reading_assets = f'<link rel="stylesheet" href="{asset(p, "perspectives.css")}"><script src="{asset(p, "perspectives.js")}" defer></script>' if readings else ""
    ambient_footer = ambient_footer_control() if readings else ""
    background = '''<div class="ambient-background" aria-hidden="true"><svg class="ambient-map" viewBox="0 0 1440 900" preserveAspectRatio="xMidYMid slice"><path class="ambient-trajectory" data-orbit-path="a" d="M-120 745C185 480 472 875 827 619S1266 316 1570 435"/><path class="ambient-trajectory ambient-trajectory-soft" data-orbit-path="b" d="M-110 168C234 45 436 305 733 228S1175 126 1530 315"/><path class="ambient-trajectory ambient-trajectory-faint" data-orbit-path="c" d="M62 948C398 719 549 490 906 724S1325 728 1530 550"/><g class="ambient-orbiter" data-ambient-orbiter="a" data-duration="42000" data-phase="0.08" transform="translate(135 650)"><circle class="ambient-planet-halo" r="13"/><circle class="ambient-planet" r="4.5"/><g class="ambient-satellite-orbit" data-satellite-orbit><circle class="ambient-satellite" cx="11" cy="-7" r="1.7"/></g><g class="ambient-satellite-orbit" data-satellite-orbit><circle class="ambient-satellite ambient-satellite-soft" cx="-10" cy="8" r="1.2"/></g></g><g class="ambient-orbiter ambient-orbiter-small" data-ambient-orbiter="b" data-duration="51000" data-phase="0.44" transform="translate(665 240)"><circle class="ambient-planet-halo" r="10"/><circle class="ambient-planet" r="3.6"/><g class="ambient-satellite-orbit" data-satellite-orbit><circle class="ambient-satellite" cx="8" cy="-6" r="1.35"/></g><g class="ambient-satellite-orbit" data-satellite-orbit><circle class="ambient-satellite ambient-satellite-soft" cx="-7" cy="7" r="1"/></g></g><g class="ambient-orbiter ambient-orbiter-faint" data-ambient-orbiter="c" data-duration="63000" data-phase="0.72" transform="translate(1120 720)"><circle class="ambient-planet-halo" r="11"/><circle class="ambient-planet" r="3.8"/><g class="ambient-satellite-orbit" data-satellite-orbit><circle class="ambient-satellite" cx="-9" cy="-5" r="1.25"/></g></g><circle class="ambient-static-satellite" cx="270" cy="288" r="1.5"/><circle class="ambient-static-satellite" cx="1194" cy="622" r="1.2"/></svg></div>''' if readings else ""
    return f'''<!doctype html>
<html lang="fr" data-theme="dark" data-ambient="on">
<head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{esc(title)} — TBS Education</title><meta name="description" content="{esc(description)}">
<link rel="canonical" href="{esc(canonical)}">{robots}
<meta name="theme-color" content="#111410">
<script src="{asset(p, 'theme-init.js')}"></script>
<meta property="og:locale" content="fr_FR"><meta property="og:type" content="{esc(share.get("type", "website"))}"><meta property="og:site_name" content="Veille Concurrents &amp; ESR · TBS Education">
<meta property="og:title" content="{esc(share_title)}"><meta property="og:description" content="{esc(share_description)}">
<meta property="og:url" content="{esc(canonical)}"><meta property="og:image" content="{esc(social_image)}">
<meta property="og:image:type" content="image/png"><meta property="og:image:width" content="{SOCIAL_SIZE[0]}"><meta property="og:image:height" content="{SOCIAL_SIZE[1]}"><meta property="og:image:alt" content="{esc(share_alt)}">{article_meta}
<meta name="twitter:card" content="summary_large_image"><meta name="twitter:title" content="{esc(share_title)}">
<meta name="twitter:description" content="{esc(share_description)}"><meta name="twitter:image" content="{esc(social_image)}"><meta name="twitter:image:alt" content="{esc(share_alt)}">
<link rel="icon" type="image/svg+xml" href="{asset(p, 'favicon.svg')}"><link rel="stylesheet" href="{asset(p, 'styles.css')}">
<link rel="stylesheet" href="{asset(p, 'theme.css')}">
<link rel="stylesheet" href="{asset(p, 'featured-source.css')}">
<script src="{asset(p, 'app.js')}" defer></script>
{reading_assets}
</head>
<body>
{background}
<a class="skip-link" href="#main">Aller au contenu</a>
<header class="site-header"><div class="header-inner">
<a class="wordmark" href="{p}" aria-label="Veille Concurrents et ESR, accueil"><span class="brand-symbol" aria-hidden="true"></span><span>VEILLE<span class="wordmark-small">CONCURRENTS & ESR</span></span></a>
<nav id="navigation" aria-label="Navigation principale">{links}</nav>
<div class="header-actions"><button class="theme-toggle" type="button" data-theme-toggle aria-pressed="true" aria-label="Activer le mode clair" hidden><svg class="theme-sun" aria-hidden="true" viewBox="0 0 24 24" fill="none"><circle cx="12" cy="12" r="4" stroke="currentColor" stroke-width="1.6"/><path d="M12 2v2m0 16v2M2 12h2m16 0h2M5 5l1.4 1.4M17.6 17.6 19 19M5 19l1.4-1.4M17.6 6.4 19 5" stroke="currentColor" stroke-width="1.6"/></svg><svg class="theme-moon" aria-hidden="true" viewBox="0 0 24 24" fill="none"><path d="M20 14.5A8.5 8.5 0 0 1 9.5 4 8.5 8.5 0 1 0 20 14.5Z" stroke="currentColor" stroke-width="1.6"/></svg><span class="theme-label">Clair</span></button><button class="menu-toggle" type="button" aria-expanded="false" aria-controls="navigation">Menu <span aria-hidden="true">+</span></button></div>
<span class="org">TBS Education</span>
</div></header>
<main id="main">{body}</main>
{footer_readings}
<footer class="site-footer"><div class="footer-inner"><div><span class="footer-brand">VEILLE CONCURRENTS & ESR</span><p>Surveiller largement. Publier peu. Décider mieux.</p></div><div class="footer-links"><a href="{p}methode/">Méthode & limites</a><a href="https://veilleiaweb.digital/" target="_blank" rel="noopener noreferrer">La veille IA & Web {arrow()}</a><a href="https://nogues.app/">nogues.app {arrow()}</a></div></div>{ambient_footer}<div class="footer-bottom"><span>TBS Education · Prototype éditorial sourcé</span><span>Sans cookies de suivi · Sans mesure d’audience</span></div></footer>
</body></html>'''


def ambient_footer_control():
    return """<section class=\"ambient-proposal ambient-footer-control\" aria-labelledby=\"ambient-title\"><div><p class=\"ambient-kicker\">PRÉFÉRENCES D’AFFICHAGE</p><h2 id=\"ambient-title\">Fond animé de la veille</h2><p>Actif par défaut : des trajectoires, points-planètes et satellites évoluent discrètement derrière la lecture. Vous pouvez le désactiver à tout moment.</p></div><button class=\"ambient-toggle\" type=\"button\" data-ambient-toggle aria-pressed=\"true\">Désactiver le fond animé</button></section>"""


def perspectives_footer(edition, p):
    readings = edition.get("perspectives", [])
    if not readings:
        return ""
    signals = {signal["id"]: signal for signal in edition["signals"]}
    controls, panels = [], []
    for index, reading in enumerate(readings):
        number = f"{index + 1:02d}"
        panel_id = f'facet-{reading["id"]}'
        controls.append(f'<button type="button" class="facet-selector" data-facet-select="{index}" data-facet-name="{esc(reading["name"])}" aria-controls="{panel_id}" aria-pressed="false"><span>{number}</span><span>{esc(reading["name"])}</span></button>')
        refs = "".join(f'<a href="{p}editions/{esc(edition["id"])}/#signal-{esc(key)}">{esc(signals[key]["actor"])}</a>' for key in reading.get("signals", []))
        panels.append(f'''<article class="facet-panel" data-facet-panel id="{panel_id}" style="--facet-index:{index}" role="group" aria-label="{number} sur 04 — {esc(reading["name"])}"><p class="facet-kicker"><span>{esc(reading["name"])}</span><span>{number}</span></p><h3>{esc(reading["question"])}</h3><p class="facet-text">{esc(reading["text"])}</p><div class="facet-references"><span>Revenir aux signaux</span>{refs}</div></article>''')
    return f'''<section class="facets-module container" data-facets aria-labelledby="perspectives-title"><div class="facets-heading"><div><p class="eyebrow">PRENDRE DU RECUL</p><h2 id="perspectives-title">Une édition.<br><em>Quatre regards.</em></h2></div><p>Édition du {esc(edition["dateLabel"])}.<br>Quatre angles pour comprendre les dynamiques du secteur, avant d’en tirer des suites opérationnelles.</p></div><div class="facets-layout"><div class="facets-nav" role="group" aria-label="Choisir un angle de lecture" hidden>{''.join(controls)}</div><div class="facet-scene"><div class="facet-cube">{''.join(panels)}</div></div></div><div class="facets-toolbar" hidden><div class="facet-playback"><span class="facet-count" data-facet-count aria-label="Facette en cours">01 / 04</span><button class="facet-motion-button" type="button" data-facet-playback aria-pressed="false">Mettre en pause</button></div><span data-facet-note>Rotation lente · 24 secondes par facette</span></div><p class="sr-only" data-facet-announcement aria-live="polite" aria-atomic="true"></p></section>'''


def filter_controls(items, label):
    tabs = '<button type="button" class="filter-button is-active" data-filter="all" aria-pressed="true">Tous</button>'
    tabs += "".join(f'<button type="button" class="filter-button" data-filter="{esc(axis["id"])}" aria-pressed="false">{esc(axis["short"])}</button>' for axis in items)
    return f'<div class="filter-bar" role="group" aria-label="{esc(label)}">{tabs}</div>'


def card(signal, number):
    axis = AXES[signal["axis"]]
    source = signal["sources"][0]
    sources = external(source["url"], source["publisher"], "source-link")
    source_details = "".join(f'<li>{external(source["url"], source["name"])}<span>{esc(source["type"])} · {esc(source["date"])}</span></li>' for source in signal["sources"])
    dark = " outside-card" if signal["axis"] == "horschamp" else ""
    heading = '<span class="outside-label">REGARD HORS ESR</span>' if dark else ""
    timing = signal["timing"]
    timing_badge = f'<span class="timing-badge timing-{timing}">{TIMING[timing]}</span>' if timing != "week" else ""
    timing_class = " timing-line-plain" if timing == "week" else ""
    verdict = f'<p class="editorial-verdict"><strong>Notre lecture</strong> · {esc(signal["verdict"])}</p>' if signal.get("verdict") else ""
    analysis = ""
    if signal.get("analysis"):
        paragraphs = "".join(f'<section><h4>{esc(item["title"])}</h4><p>{esc(item["text"])}</p></section>' for item in signal["analysis"])
        analysis = f'<details class="proof-details analysis-details"><summary>Lire le décryptage critique <span aria-hidden="true">+</span></summary><div class="details-content"><p class="analysis-notice">Appréciation éditoriale · ne mesure pas les résultats de l’établissement.</p>{paragraphs}</div></details>'
    return f'''<article class="signal-card{dark}" data-axis="{esc(signal["axis"])}" id="signal-{esc(signal["id"])}">
<div class="card-top"><span class="axis-label">{esc(axis["number"])} — {esc(axis["name"])}</span><span class="intent">{esc(signal["label"])}</span></div>
{heading}<h3>{esc(signal["title"])}</h3><div class="timing-line{timing_class}">{timing_badge}<span>{esc(signal["dateLabel"])}</span></div><p class="signal-fact">{esc(signal["fact"])}</p>
<div class="implication"><span>POUR TBS EDUCATION</span><p>{esc(signal["implication"])}</p></div>
{verdict}
<div class="card-bottom"><span class="proof-label">{esc(signal["status"])}</span>{sources}</div>
{analysis}
<details class="proof-details"><summary>Dates, sources & limites <span aria-hidden="true">+</span></summary><div class="details-content"><p class="source-date">{esc(signal["dateLabel"])}</p><p>{esc(signal["limits"])}</p><ul>{source_details}</ul></div></details>
</article>'''


def edition_body(edition, permanent=False):
    signals = edition["signals"]
    main_signals = [signal for signal in signals if signal["axis"] != "horschamp"]
    outside = [signal for signal in signals if signal["axis"] == "horschamp"]
    sources_count = len({source["url"] for signal in signals for source in signal["sources"]})
    featured_signal = next(signal for signal in signals if signal["id"] == edition["featuredSignal"])
    source = featured_signal["sources"][0]
    featured_timing = f' · {TIMING[featured_signal["timing"]].upper()}' if featured_signal["timing"] != "week" else ""
    label = "ARCHIVE · " if edition["id"] != EDITIONS[0]["id"] else ""
    controls = filter_controls(DATA["axes"], "Filtrer les signaux par axe")
    cards = "".join(card(signal, i) for i, signal in enumerate(main_signals, 1))
    cards += "".join(card(signal, len(main_signals) + i) for i, signal in enumerate(outside, 1))
    hero_meta = edition.get("heroMeta")
    meta = f'<span class="hero-meta-text">{esc(hero_meta)}</span>' if hero_meta else f'<span>{label}{esc(edition["status"]).upper()} · {esc(edition["dateLabel"])} </span><span class="meta-period">Fenêtre {esc(edition["period"])}</span>'
    summary = f'<div class="summary-content"><div class="summary-executive"><p class="summary-label">RÉSUMÉ DE LA SEMAINE</p><p>{esc(edition["intro"])}</p></div>'
    if edition.get("tbsStake"):
        summary += f'<div class="summary-stake"><p class="summary-label">ENJEUX POUR TBS EDUCATION</p><p>{esc(edition["tbsStake"])}</p></div>'
    summary += '</div>'
    actions = "".join(f'''<article class="action-card"><span class="action-number">0{i}</span><div><span class="action-horizon">{esc(action["horizon"])} · À VALIDER</span><h3>{esc(action["title"])}</h3><p class="action-owner">{esc(action["owner"])}</p><p><strong>Livrable attendu</strong> · {esc(action["result"])}</p></div></article>''' for i, action in enumerate(edition["actions"], 1))
    coverage = "".join(f'<li><strong>{esc(AXES[key]["name"])}</strong><span>{esc(value)}</span></li>' for key, value in edition.get("coverage", {}).items())
    qualifications = []
    context_count = sum(signal["timing"] == "context" for signal in signals)
    observation_count = sum(signal["timing"] == "observation" for signal in signals)
    if context_count:
        qualifications.append(f'{context_count} actu{("s" if context_count > 1 else "")} hors période')
    if observation_count:
        qualifications.append(f'{observation_count} dispositif{("s" if observation_count > 1 else "")} observé{("s" if observation_count > 1 else "")}')
    timing_summary = f'<p class="timing-summary">{" · ".join(qualifications)}. Ces sujets ne sont pas présentés comme des nouveautés de la fenêtre.</p>' if qualifications else ""
    action_heading = {0: "Aucune suite à engager par défaut.", 1: "Une piste. Pas un engagement.", 2: "Deux pistes. Pas deux engagements.", 3: "Trois pistes. Pas trois engagements."}[len(edition["actions"])]
    return f'''<section class="hero container">
			<div class="hero-ripple" data-hero-ripple aria-hidden="true"><span class="hero-ripple-instance" style="--ripple-x:38%;--ripple-y:31%"><span class="hero-ripple-ring hero-ripple-ring-one"></span><span class="hero-ripple-ring hero-ripple-ring-two"></span><span class="hero-ripple-ring hero-ripple-ring-three"></span><span class="hero-ripple-origin"></span></span><span class="hero-ripple-instance" style="--ripple-x:63%;--ripple-y:64%"><span class="hero-ripple-ring hero-ripple-ring-one"></span><span class="hero-ripple-ring hero-ripple-ring-two"></span><span class="hero-ripple-ring hero-ripple-ring-three"></span><span class="hero-ripple-origin"></span></span><span class="hero-ripple-instance" style="--ripple-x:19%;--ripple-y:72%"><span class="hero-ripple-ring hero-ripple-ring-one"></span><span class="hero-ripple-ring hero-ripple-ring-two"></span><span class="hero-ripple-ring hero-ripple-ring-three"></span><span class="hero-ripple-origin"></span></span></div>
		<div class="edition-meta"><span class="live-dot" aria-hidden="true"></span>{meta}</div>
		<div class="hero-grid"><div class="hero-title"><p class="eyebrow">TBS EDUCATION / RADAR HEBDOMADAIRE</p><h1>CONCURRENCE.<br>SECTEUR.<br><span>DÉCISIONS.</span></h1><p class="hero-subtitle">L’essentiel de ce qui change.<br>Et ce que nous pouvons en faire.</p></div>
		<aside class="featured"><span class="featured-kicker">LE SIGNAL À RETENIR{featured_timing}</span><p class="featured-number">{esc(edition["featuredFact"])}</p><h2>{esc(edition["featuredTitle"])}</h2><p class="featured-note">{esc(edition["featuredNote"])}</p><div class="featured-bottom"><span class="featured-label">{esc(edition["featuredLabel"])}</span>{featured_source(source)}</div></aside></div>
		<div class="edition-strip"><div><strong>{len(signals):02d}</strong><span>signaux sélectionnés</span></div><div><strong>{len(edition["actions"]):02d}</strong><span>suites proposées</span></div><div><strong>{edition["readingMinutes"]:02d}<small> min</small></strong><span>pour lire l’essentiel</span></div><div><strong>{sources_count:02d}</strong><span>sources consultables</span></div></div>
		</section>
	<section class="summary-box container" aria-labelledby="summary-title"><div><p class="eyebrow">LE POINT DE DÉPART</p><h2 id="summary-title">L’essentiel<br>en 30 secondes.</h2></div>{summary}</section>
	<section class="signals-section container" data-filter-scope aria-labelledby="signals-title"><div class="section-head"><div><p class="eyebrow">UNE SÉLECTION, PAS UNE REVUE DE PRESSE</p><h2 id="signals-title">Ce qui mérite votre attention.</h2></div><span class="section-counter" data-result-count aria-live="polite">{len(signals)} signaux</span></div>{timing_summary}{controls}<div class="signals-grid">{cards}</div><div class="empty-state" hidden><span class="empty-mark" aria-hidden="true">—</span><h3>Aucun signal retenu sur cet axe.</h3><p>La sélection est volontairement courte. Ce n’est pas une preuve d’absence d’actualité.</p><a href="{('../..' if permanent else '.')}/axes/">Comprendre le périmètre des huit axes {arrow()}</a></div></section>
	<!-- perspectives-slot -->
	<section class="actions-section container" aria-labelledby="actions-title"><div class="section-head"><div><p class="eyebrow">DE LA VEILLE À LA SUITE UTILE</p><h2 id="actions-title">{action_heading}</h2></div><span class="section-tag">PROPOSITIONS À ARBITRER</span></div><div class="actions-grid">{actions}</div><p class="fine-print">Pilotes, données et disponibilité à confirmer. Ces pistes ne constituent pas des engagements des équipes.</p></section>
<section class="coverage-box container"><details><summary><span>Ce que couvre — et ne couvre pas — cette édition</span><span aria-hidden="true">+</span></summary><p>{esc(edition["notice"])}</p><ul>{coverage}</ul><p>Les {len(signals)} signaux incluent le regard hors ESR ; celui-ci n’est pas nécessairement une nouveauté de semaine.</p></details></section>
<div class="edition-footer container"><span>Publication : {esc(edition["dateLabel"])} · Europe/Paris</span><div><button type="button" class="text-button" data-print>Imprimer cette édition</button><a href="{('../..' if permanent else '.')}/editions/{esc(edition["id"])}/">Lien permanent {arrow()}</a></div></div>'''


def page_intro(kicker, title, intro):
    return f'<section class="page-intro container"><p class="eyebrow">{esc(kicker)}</p><h1>{title}</h1><p>{esc(intro)}</p></section>'


def archives_body():
    archived = EDITIONS[1:]
    cards = "".join(f'''<a class="archive-card" href="../editions/{edition["id"]}/"><div><span class="archive-date">{esc(edition["dateLabel"])}</span><span class="archive-status">{esc(edition["status"])}</span></div><h2>{esc(edition["title"])}</h2><p>Fenêtre {esc(edition["period"])} · {len(edition["signals"])} signaux · {len(edition["actions"])} suites</p><span class="archive-cta">Lire l’édition {arrow()}</span></a>''' for edition in archived)
    count = len(archived)
    note = f'{count} édition antérieure disponible.' if count == 1 else f'{count} éditions antérieures disponibles.'
    if not archived:
        note = "Aucune édition antérieure pour le moment. Aucune archive fictive n’est créée."
    return page_intro("LA MÉMOIRE DE LA VEILLE", "Les éditions.<br><span>Sans perdre le fil.</span>", "Retrouver les éditions précédentes dans leur contexte, avec leurs périodes, leurs sources et leurs limites.") + f'<section class="container archive-grid">{cards}</section><p class="container fine-print archive-note">{note} <a href="../">Lire l’édition courante</a>.</p>'


def axes_body():
    cards = "".join(f'''<article class="axis-card"><span class="axis-number">{esc(axis["number"])}</span><h2>{esc(axis["name"])}</h2><p>{esc(axis["description"])}</p><div class="axis-question">{esc(axis["question"])}</div></article>''' for axis in DATA["axes"])
    return page_intro("LE PÉRIMÈTRE", "Sept regards sur l’ESR.<br><span>Un pas de côté.</span>", "Les axes structurent la collecte, pas huit rubriques à remplir. Un sujet garde un axe principal ; les autres dimensions restent des tags.") + f'<section class="container axes-grid">{cards}</section>' + '''<section class="container editorial-note"><h2>Des frontières claires.</h2><div class="boundary-grid"><div><h3>Offre ≠ acquisition</h3><p>Ce qui est proposé et selon quelles conditions, d’un côté. La manière d’attirer et de faire progresser vers la candidature, de l’autre.</p></div><div><h3>Marque ≠ réputation</h3><p>La promesse et sa démonstration, d’un côté. Les reconnaissances et la trajectoire institutionnelle, de l’autre.</p></div><div><h3>International ≠ marché</h3><p>Le mouvement d’un établissement sur une destination, d’un côté. Les évolutions des flux ou règles sectorielles, de l’autre.</p></div></div></section>'''


def method_body():
    return page_intro("LA MÉTHODE", "Moins de bruit.<br><span>Plus de discernement.</span>", "Une veille utile distingue le fait, notre lecture et la suite possible. Le décryptage critique est une appréciation éditoriale, pas une preuve de performance.") + '''<section class="container method-grid"><article class="method-card"><span>01 / COLLECTER</span><h2>Partir des sources.</h2><p>Établissements, institutions, prestataires, partenaires étrangers et supports publics. Une source d’agence documente une contribution revendiquée, pas un ROI.</p></article><article class="method-card"><span>02 / QUALIFIER</span><h2>Garder les bonnes dates.</h2><p>Date de publication, événement, période des données et consultation ne sont pas interchangeables. Trois statuts restent visibles : actualité de la fenêtre, contexte hors période, dispositif observé. Une échéance active ne transforme pas une ancienne annonce en nouveauté. Une page non datée est une observation, pas une nouveauté prouvée.</p></article><article class="method-card"><span>03 / SÉLECTIONNER</span><h2>Publier peu.</h2><p>Une cible de 8 à 16 signaux, avec un plafond de 16. Chaque édition comprend au moins une inspiration hors ESR explicitement qualifiée. Aucun remplissage pour atteindre le volume ; un sujet sans preuve suffisante n’est pas ajouté. Le résumé se lit en 30 secondes, le décryptage détaillé reste optionnel.</p></article><article class="method-card"><span>04 / DÉCIDER</span><h2>Proposer une suite bornée.</h2><p>Zéro à trois recommandations : vérifier, comparer, tester ou surveiller. Pilote proposé, résultat attendu et horizon indicatif ; aucun engagement automatique des équipes.</p></article></section><section class="container editorial-note"><h2>Ce que cette veille ne promet pas.</h2><div class="boundary-grid"><div><h3>Pas d’exhaustivité</h3><p>Une absence de signal retenu ne signifie pas une absence d’activité. Les limites de couverture restent explicites.</p></div><div><h3>Pas de performance inventée</h3><p>Une campagne visible ne donne ni son coût d’acquisition ni son taux de conversion. Un investissement annoncé ne mesure pas un impact.</p></div><div><h3>Pas d’automatisation active</h3><p>La veille est préparée par édition datée. Aucun envoi de newsletter ni publication hebdomadaire automatique n’est activé. Les recommandations restent des propositions à arbitrer.</p></div></div></section><section class="container method-bottom"><h2>Un regard hors ESR, avec une limite.</h2><p>Une mécanique extérieure est retenue pour sa proximité avec un problème de TBS Education. Sa transposition reste une hypothèse à tester, pas une promesse de résultats identiques.</p><h2>Une publication de veille, pas une prise de position officielle.</h2><p>Les analyses et suites sont des propositions de travail. Elles ne remplacent ni les modalités approuvées des programmes, ni une expertise juridique, ni les décisions des équipes.</p><h2>Vie privée.</h2><p>Ce site ne dépose aucun cookie de suivi, ne charge aucun outil de mesure d’audience et ne collecte aucune donnée par formulaire. Le thème sombre est activé par défaut. Si vous changez de thème, seule cette préférence est enregistrée dans le stockage local du navigateur ; aucune donnée de mesure n’est envoyée. Les liens de sources ouvrent des sites tiers, dont les règles peuvent être différentes. Une police locale ou les polices de votre système assurent l’affichage sans service tiers.</p></section>'''


def sources_body():
    rows = list(csv.DictReader((ROOT / "content/sources.csv").open(encoding="utf-8", newline=""), delimiter=";"))
    cards = []
    mapping = {"Marque et preuves": "marque", "Acquisition et conversion": "acquisition", "International et implantation": "international"}
    for row in rows:
        cards.append(f'''<article class="source-card" data-axis="{mapping[row['axe']]}"><div class="source-card-top"><span>{esc(row['axe'])}</span><span class="source-type">{esc(row['type'])}</span></div><h2>{esc(row['source'])}</h2><p>{esc(row['signal_observable'])}</p><div class="source-context"><p><strong>Statut</strong> · {esc(row['date_publication_ou_statut'])}</p><p><strong>Limite</strong> · {esc(row['limite'])}</p></div>{external(row['url'], 'Consulter la source', 'source-visit')}</article>''')
    controls = filter_controls([AXES[key] for key in ("marque", "acquisition", "international")], "Filtrer le corpus de sources")
    references = {source["url"]: source for signal in EDITIONS[0]["signals"] for source in signal["sources"]}
    primary = "".join(f'<li>{external(source["url"], source["publisher"] + " — " + source["name"])}<span>{esc(source["type"])} · {esc(source["date"])}</span></li>' for source in references.values())
    return page_intro("LA TRAÇABILITÉ", "Des sources.<br><span>Pas des suppositions.</span>", "Les références de l’édition courante et un corpus complémentaire pour mieux couvrir marque, acquisition et international.") + f'''<section class="container primary-sources"><h2>Les {len(references)} références de l’édition courante.</h2><ul>{primary}</ul><p class="fine-print">Les références des éditions précédentes restent accessibles dans chaque archive.</p></section><section class="container sources-section" data-filter-scope><div class="section-head"><div><p class="eyebrow">CORPUS COMPLÉMENTAIRE</p><h2>Élargir le regard.</h2></div><span class="section-counter" data-result-count aria-live="polite">{len(rows)} sources</span></div><p class="section-description">Corpus complémentaire constitué le 15 octobre 2026. Les bibliothèques publicitaires sont documentées, mais aucun inventaire d’annonces d’école n’a été interrogé lors de ce cadrage. Les pages historiques restent des références, pas des actualités de semaine.</p>{controls}<div class="source-grid">{''.join(cards)}</div><div class="empty-state" hidden><h3>Aucune source dans cette sélection.</h3></div></section>'''


def write_page(route, page):
    folder = OUT / route
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "index.html").write_text(page, encoding="utf-8")


def validate_data():
    if len({edition["id"] for edition in EDITIONS}) != len(EDITIONS):
        raise ValueError("Duplicate edition ID")
    if len({edition["date"] for edition in EDITIONS}) != len(EDITIONS):
        raise ValueError("Duplicate edition date")
    for edition in EDITIONS:
        edition_date = date.fromisoformat(edition["date"])
        if ("periodStart" in edition) != ("periodEnd" in edition):
            raise ValueError("Both collection window dates are required together")
        window_start = date.fromisoformat(edition.get("periodStart", (edition_date - timedelta(days=6)).isoformat()))
        window_end = date.fromisoformat(edition.get("periodEnd", edition["date"]))
        if not window_start <= window_end <= edition_date or (window_end - window_start).days > 6:
            raise ValueError("Invalid collection window")
        if len(edition["signals"]) > POLICY["maxSignals"] or len(edition["actions"]) > POLICY["maxActions"]:
            raise ValueError("Editorial caps exceeded")
        if POLICY.get("requireHorschamp") and not any(signal["axis"] == "horschamp" for signal in edition["signals"]):
            raise ValueError("Each edition requires at least one Hors champ signal")
        ids = {signal["id"] for signal in edition["signals"]}
        if len(ids) != len(edition["signals"]):
            raise ValueError("Duplicate signal ID")
        if edition.get("featuredSignal") not in ids or not edition.get("featuredLabel"):
            raise ValueError("Featured card must point to a signal and provide a factual label")
        for signal in edition["signals"]:
            if signal["axis"] not in AXES or not signal["sources"]:
                raise ValueError("Invalid axis or missing source")
            if signal.get("timing") not in TIMING:
                raise ValueError("Missing or invalid temporal qualification")
            if signal["timing"] in ("week", "context"):
                published = date.fromisoformat(signal["publicationDate"])
                if (signal["timing"] == "week" and not window_start <= published <= window_end) or (signal["timing"] == "context" and published >= window_start):
                    raise ValueError("Publication date conflicts with temporal qualification")
        if any(action["signal"] not in ids for action in edition["actions"]):
            raise ValueError("Action points to an unknown signal")
        perspectives = edition.get("perspectives", [])
        if perspectives:
            if [item["id"] for item in perspectives] != ["panorama", "fil-rouge", "tensions", "concurrence"]:
                raise ValueError("Four editorial perspectives must retain their order")
            if perspectives[0]["text"] != edition["intro"]:
                raise ValueError("Panorama and main summary must remain consistent")
            if any(key not in ids for item in perspectives for key in item.get("signals", [])):
                raise ValueError("Perspective points to an unknown signal")


def main():
    validate_data()
    OUT.mkdir(exist_ok=True)
    shutil.copytree(ROOT / "assets", OUT / "assets", dirs_exist_ok=True)
    latest = EDITIONS[0]
    write_page("", shell("", "Veille Concurrents & ESR", SITE["description"], edition_body(latest)))
    routes = [("", "La veille"), ("archives/", "Archives"), ("axes/", "Les huit axes"), ("methode/", "La méthode"), ("sources/", "Sources")]
    write_page("archives/", shell("archives/", "Archives de la veille Concurrents & ESR", "Retrouver les éditions de veille, leurs sources et leurs suites proposées.", archives_body(), "archives"))
    write_page("axes/", shell("axes/", "Les huit axes de veille", "Sept axes concurrentiels et ESR, plus un regard hors champ pour enrichir les décisions.", axes_body(), "axes"))
    write_page("methode/", shell("methode/", "Méthode et limites de la veille", "Une méthode de collecte, qualification et sélection pour une veille courte et fiable.", method_body(), "methode"))
    write_page("sources/", shell("sources/", "Sources de veille Concurrents & ESR", "Sources de l’édition courante et corpus complémentaire pour marque, acquisition et international.", sources_body(), "sources"))
    for edition in EDITIONS:
        route = f'editions/{edition["id"]}/'
        routes.append((route, f'Édition du {edition["dateLabel"]}'))
        share = edition_share(edition)
        write_page(route, shell(route, share["page_title"], share["description"], edition_body(edition, True), edition=edition, share=share))
    missing = page_intro("PAGE INTROUVABLE", "Ce lien n’existe pas.<br><span>Revenons à l’essentiel.</span>", "L’adresse demandée ne correspond à aucune page de veille.") + '<div class="container missing-link"><a href="../">Revenir à la veille actuelle</a></div>'
    write_page("404/", shell("404/", "Page introuvable", "Cette page n’existe pas.", missing))
    error_html = shell("", "Page introuvable", "Cette page n’existe pas.", missing.replace('href="../"', 'href="./"'))
    error_html = error_html.replace(f'<link rel="canonical" href="{esc(BASE)}">', '<meta name="robots" content="noindex">')
    error_html = error_html.replace('href="./', 'href="/veille-esr/').replace('src="./', 'src="/veille-esr/')
    (OUT / "404.html").write_text(error_html, encoding="utf-8")
    manifest = {"routes": [{"path": "/" + path, "title": title} for path, title in routes]}
    (OUT / "manus-routes.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    sitemap = '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
    sitemap += "\n".join(f'<url><loc>{esc(BASE + path)}</loc><lastmod>{latest["date"]}</lastmod></url>' for path, _ in routes)
    (OUT / "sitemap.xml").write_text(sitemap + '\n</urlset>\n', encoding="utf-8")
    (OUT / ".htaccess").write_text('DirectoryIndex index.html\nErrorDocument 404 /veille-esr/404.html\nOptions -Indexes\n', encoding="utf-8")
    (OUT / ".nojekyll").touch()
    print(f"Built {len(routes)} pages in {OUT}; {len(latest['signals'])} signals and {len(latest['actions'])} proposed actions.")


if __name__ == "__main__":
    main()
