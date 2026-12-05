#!/usr/bin/env python3
"""Build editable 60fps scenes or tracked talking-head footage in either ratio."""

import argparse
import html as html_tools
import json
import shutil
import sys
from pathlib import Path
from typing import Any, Dict

SCRIPT_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(SCRIPT_DIR))

from semantic_visual_architect import REFERENCE_STYLES
from sfx_generator import AUDIO_PROFILES
from studio_typography import PROFILES, typography_css
from talking_head_auto_editor import choreograph_talking_head_modes

VERSION = "5.1.0"


def build_style_specific_widget_html(style_id: str, acc_hero: str, acc_cont: str, acc_warn: str) -> str:
    """
    Returns distinct structural DOM overlays per style archetype (Fixes AMV-03 & AMV-15).
    """
    if style_id == "BENTO-07":
        return f"""
  <section class="style-widget bento-grid-3d" id="style-widget" data-layout="tilted-bento-grid">
    <div class="bento-cell bento-primary" id="bento-0">
      <div class="telemetry-label" id="label-a">METRIK UTAMA</div>
      <div class="telemetry-value" id="val-a" style="color:{acc_hero};">0</div>
      <div class="bar-track"><div class="bar-fill" id="bar-a" style="background:{acc_hero};"></div></div>
    </div>
    <div class="bento-cell" id="bento-1">
      <div class="telemetry-label" id="label-b">INDIKATOR SEKUNDER</div>
      <div class="telemetry-value" id="val-b" style="color:{acc_cont};">0</div>
      <div class="bar-track"><div class="bar-fill" id="bar-b" style="background:{acc_cont};"></div></div>
    </div>
    <div class="bento-cell bento-wide" id="bento-2">
      <div class="telemetry-label">RINGKASAN</div>
      <div class="bento-status-pill" id="bento-status" style="color:{acc_warn};">Ikuti penjelasan</div>
    </div>
  </section>"""

    if style_id == "NODE-08":
        return f"""
  <section class="style-widget node-flowchart-stage" id="style-widget" data-layout="contextual-node-flowchart">
    <svg class="node-svg-canvas" viewBox="0 0 860 220">
      <path id="node-pipe-1" d="M 140 110 C 260 40, 320 180, 430 110" stroke="{acc_hero}" stroke-width="5" fill="none" stroke-dasharray="14 8"/>
      <path id="node-pipe-2" d="M 430 110 C 540 40, 600 180, 720 110" stroke="{acc_cont}" stroke-width="5" fill="none" stroke-dasharray="14 8"/>
      <circle id="packet-dot" cx="140" cy="110" r="11" fill="{acc_warn}"/>
    </svg>
    <div class="node-cards-row">
      <div class="telemetry-card" id="card-a"><div class="telemetry-label" id="label-a">INPUT NODE</div><div class="telemetry-value" id="val-a" style="color:{acc_hero};">01</div><div class="bar-track"><div class="bar-fill" id="bar-a" style="background:{acc_hero};"></div></div></div>
      <div class="telemetry-card" id="card-b"><div class="telemetry-label" id="label-b">OUTPUT NODE</div><div class="telemetry-value" id="val-b" style="color:{acc_cont};">02</div><div class="bar-track"><div class="bar-fill" id="bar-b" style="background:{acc_cont};"></div></div></div>
    </div>
  </section>"""

    if style_id == "PAN-04":
        return f"""
  <section class="style-widget panning-workbench-track" id="style-widget" data-layout="horizontal-panning-workbench">
    <div class="workbench-ribbon" id="workbench-ribbon">
      <div class="telemetry-card" id="card-a"><div class="telemetry-label" id="label-a">STASIUN INSPEKSI A</div><div class="telemetry-value" id="val-a" style="color:{acc_hero};">0</div><div class="bar-track"><div class="bar-fill" id="bar-a" style="background:{acc_hero};"></div></div></div>
      <div class="telemetry-card" id="card-b"><div class="telemetry-label" id="label-b">STASIUN INSPEKSI B</div><div class="telemetry-value" id="val-b" style="color:{acc_cont};">0</div><div class="bar-track"><div class="bar-fill" id="bar-b" style="background:{acc_cont};"></div></div></div>
    </div>
  </section>"""

    if style_id == "RAD-03":
        return f"""
  <section class="style-widget radar-hud-stage" id="style-widget" data-layout="radar-orbital-hud">
    <svg class="radar-svg" viewBox="0 0 200 200" width="140" height="140">
      <circle cx="100" cy="100" r="86" stroke="{acc_hero}" stroke-width="2" fill="none" stroke-dasharray="6 6"/>
      <circle cx="100" cy="100" r="52" stroke="{acc_cont}" stroke-width="1.5" fill="none"/>
      <line id="radar-sweep-line" x1="100" y1="100" x2="100" y2="14" stroke="{acc_warn}" stroke-width="3"/>
    </svg>
    <div class="telemetry-grid-inner">
      <div class="telemetry-card" id="card-a"><div class="telemetry-label" id="label-a">VEKTOR ORBIT</div><div class="telemetry-value" id="val-a" style="color:{acc_hero};">0</div><div class="bar-track"><div class="bar-fill" id="bar-a" style="background:{acc_hero};"></div></div></div>
      <div class="telemetry-card" id="card-b"><div class="telemetry-label" id="label-b">SKALA STRUKTUR</div><div class="telemetry-value" id="val-b" style="color:{acc_cont};">0</div><div class="bar-track"><div class="bar-fill" id="bar-b" style="background:{acc_cont};"></div></div></div>
    </div>
  </section>"""

    # Default versatile telemetry comparison grid for VS-01, ISO-02, TH-05, DOC-06, SIM-09, SHADER-10
    return f"""
  <section class="style-widget telemetry-grid" id="style-widget" data-layout="telemetry-comparison-grid">
    <div class="telemetry-card" id="card-a">
      <div class="telemetry-label" id="label-a">PARAMETER UTAMA</div>
      <div class="telemetry-value" id="val-a" style="color:{acc_hero};">0</div>
      <div class="bar-track"><div class="bar-fill" id="bar-a" style="background:{acc_hero};"></div></div>
    </div>
    <div class="telemetry-card" id="card-b">
      <div class="telemetry-label" id="label-b">PEMBANDING</div>
      <div class="telemetry-value" id="val-b" style="color:{acc_cont};">0</div>
      <div class="bar-track"><div class="bar-fill" id="bar-b" style="background:{acc_cont};"></div></div>
    </div>
  </section>"""


def generate_atelier_html(timeline: Dict[str, Any], blueprint: Dict[str, Any], offline: bool = False,
                          watermark: str = "") -> str:
    tl_json = json.dumps(timeline, ensure_ascii=False).replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026")
    bp_json = json.dumps(blueprint, ensure_ascii=False).replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026")
    arch = blueprint.get("archetype", {})
    style_id = arch.get("id", "VS-01")
    reference_style = style_id in REFERENCE_STYLES
    vendor_markup = ""
    if style_id == "D2":
        vendor_markup = '<script type="importmap">' + json.dumps({"imports": {
            "three": "./vendor/three/build/three.module.js",
            "three/addons/": "./vendor/three/examples/jsm/",
        }}) + "</script>"
    elif style_id == "D6":
        vendor_markup = '<script src="vendor/matter-js/build/matter.min.js"></script>'
    layout_mode = arch.get("layoutMode", "twin-track-xray")
    pal = arch.get("palette", {})
    bg1 = pal.get("bgPrimary", "#071713")
    bg2 = pal.get("bgSecondary", "#020806")
    acc_hero = pal.get("accentHero", "#00F5D4")
    acc_cont = pal.get("accentContender", "#F43F5E")
    acc_warn = pal.get("accentWarning", "#FACC15")
    ink = pal.get("textPrimary", "#FFFFFF")

    sz = timeline.get("safeZones", {"top": 160, "bottom": 380, "left": 80, "right": 80, "width": 1080, "height": 1920})
    stage_w = int(sz.get("width", 1080))
    stage_h = int(sz.get("height", 1920))
    is_landscape = stage_w > stage_h
    credit = (f'<small style="position:absolute;top:{sz["top"]}px;right:{sz["right"]}px;z-index:15;'
              f'color:{ink};font:650 25px Studio Display, sans-serif">{html_tools.escape(watermark)}</small>'
              if watermark else "")

    font_css, font_roles = typography_css(timeline.get("fontProfile"))
    font_link = "" if offline or font_roles else (
        '<link id="auto-motion-curated-fonts" rel="stylesheet" '
        'href="https://fonts.googleapis.com/css2?family=Bricolage+Grotesque:opsz,wght@12..96,600..800'
        '&family=Caveat:wght@600;700&family=Fraunces:ital,opsz,wght@0,9..144,700;1,9..144,600;1,9..144,700'
        '&family=Fredoka:wght@600;700&family=Instrument+Serif:ital@0;1&family=JetBrains+Mono:wght@600;700;800'
        '&family=Outfit:wght@500;700;800&family=Plus+Jakarta+Sans:ital,wght@0,500;0,600;0,700;0,800;1,600'
        '&family=Syne:wght@700;800&display=swap">'
    )
    widget_html = build_style_specific_widget_html(style_id, acc_hero, acc_cont, acc_warn)
    reference_css = ""
    if reference_style:
        reference_css = f"""
    {"@font-face { font-family: Studio Display; src: url('assets/fonts/BricolageGrotesque.woff2'); font-weight: 200 800; }" if not font_roles else ""}
    {"@font-face { font-family: Studio Mono; src: url('assets/fonts/SpaceMono.woff2'); }" if not font_roles else ""}
    .safe-header-stack {{ width: {stage_w - sz['left'] - sz['right']}px; }}
    .headline-hook {{
      font-family: 'Studio Display', var(--font-hook-display);
      font-size: {84 if is_landscape else 88}px; line-height: 1.08;
      color: {ink}; text-shadow: none;
    }}
    .header-subtitle {{ display: none; }}
    .caption-dock {{
      left: {sz['left']}px; right: {sz['right']}px; width: auto;
      border: 0; border-radius: 7px; padding: 12px 20px; min-height: 64px;
      background: #121c23; column-gap: 13px;
    }}
    .cap-word {{ color: #d2d9dc; font-weight: 650; }}
    """
    video_html = ""
    composition_head = ""
    if timeline.get("sourceVideo"):
        video_src = html_tools.escape(timeline["sourceVideo"]["file"], quote=True)
        video_html = f'<video id="source-video" preload="auto" muted playsinline src="{video_src}"></video><aside id="talking-head-card"></aside><div id="head-hook"></div><div class="hand-callout" id="hand-callout-0"></div><div class="hand-callout" id="hand-callout-1"></div>'
        if timeline["sourceVideo"].get("foregroundMask"):
            mask_src = html_tools.escape(timeline["sourceVideo"]["foregroundMask"], quote=True)
            video_html += (f'<video id="foreground-mask" preload="auto" muted playsinline hidden src="{mask_src}"></video>'
                           '<div id="foreground-title" aria-hidden="true"></div><div id="foreground-rule" aria-hidden="true"></div>'
                           '<canvas id="foreground-cutout" aria-hidden="true"></canvas>')
        shot_plan = timeline.get("talkingHead", {}).get("shotPlan")
        if shot_plan:
            video_html += '<div class="video-vignette" aria-hidden="true"></div>'
            for index, shot in enumerate(shot_plan["broll"]):
                layout = shot.get("layout", "cutaway")
                if "project" in shot:
                    video_html += f'<div class="broll authored-cutaway" data-layout="{layout}" id="broll-{index}" hidden></div>'
                else:
                    src = html_tools.escape(shot["file"], quote=True)
                    video_html += f'<video class="broll" data-layout="{layout}" id="broll-{index}" preload="auto" muted playsinline hidden src="{src}"></video>'
            if shot_plan.get("version") == 2:
                font_roles.extend([{"family": family, "weight": weight} for family, weight in
                    (("TH Archivo", 400), ("TH Instrument", 400), ("TH Space", 700), ("TH Barlow", 700), ("TH Caveat", 700))])
                composition_head = ('<link rel="stylesheet" href="src/talking_head_composition.css">'
                                    '<script src="src/talking_head_composition.js"></script>')
                video_html += ('<div id="th-background" hidden></div><div id="th-title" data-motion-label hidden></div>'
                               '<div id="th-depth-line" hidden></div><svg id="th-gesture-line" hidden aria-hidden="true">'
                               '<line stroke="var(--th-b)" stroke-width="3"/><circle r="8" fill="var(--th-a)" '
                               'stroke="#201724" stroke-width="2"/></svg>')
                for layer in ("background", "behind-subject", "front"):
                    video_html += f'<div id="th-layer-{layer}" hidden></div>'
        reference_css += f"""
    .video-vignette {{ position:absolute; inset:0; z-index:8; pointer-events:none;
      background:linear-gradient(180deg, #0a131497, transparent 23%, transparent 57%, #060d12d4); }}
    .broll {{ position:absolute; inset:0; z-index:7; width:100%; height:100%; object-fit:cover; }}
    .authored-cutaway {{ overflow:hidden; background:#141414; pointer-events:none; }}
    .headline-hook {{ color:#fff9ea; text-shadow:0 3px 15px #020907a6; }}
    .header-subtitle {{ display:none; }}
    #foreground-title {{ font-size:{112 if is_landscape else 140}px; line-height:1.36; letter-spacing:-.02em; }}
    .caption-dock {{
      border:0; background:none; min-height:0; padding:16px 4px;
      justify-content:flex-start; gap:4px 14px;
    }}
    .cap-word {{
      font-size:{46 if is_landscape else 57}px; line-height:1.18; color:#fff9ea;
      overflow-wrap:anywhere; max-width:100%; text-shadow:0 2px 4px #060a0c, 0 4px 16px #060a0cbf;
    }}
    .cap-word.active {{ color:#e4ff96; transform:none; }}
    """


    # Responsive CSS positioning for 9:16 Portrait vs 16:9 Landscape (Fixes AMV-04!)
    if is_landscape:
        layout_css = f"""
    .safe-header-stack {{
      position: absolute;
      top: {sz['top']}px;
      left: {sz['left']}px;
      width: 780px;
      z-index: 10;
      display: flex;
      flex-direction: column;
      align-items: flex-start;
      gap: 12px;
    }}
    .style-widget {{
      position: absolute;
      left: {sz['left']}px;
      width: 780px;
      bottom: 230px;
      z-index: 10;
    }}
    .caption-dock {{
      position: absolute;
      left: {sz['left']}px;
      width: 780px;
      bottom: {sz['bottom']}px;
      z-index: 12;
      min-height: 92px;
    }}
        """
    else:
        layout_css = f"""
    .safe-header-stack {{
      position: absolute;
      top: {sz['top']}px;
      left: {sz['left']}px;
      right: {sz['right']}px;
      z-index: 10;
      display: flex;
      flex-direction: column;
      align-items: flex-start;
      gap: 14px;
    }}
    .style-widget {{
      position: absolute;
      left: {sz['left']}px;
      right: {sz['right']}px;
      bottom: 530px;
      z-index: 10;
    }}
    .caption-dock {{
      position: absolute;
      left: {sz['left']}px;
      right: {sz['right']}px;
      bottom: {sz['bottom']}px;
      z-index: 12;
      min-height: 112px;
    }}
        """

    return f"""<!DOCTYPE html>
<html lang="id" data-style-archetype="{style_id}" data-layout-mode="{layout_mode}" data-version="{VERSION}">
<head>
  <meta charset="UTF-8">
  <meta name="viewport-stage" content="{stage_w}x{stage_h}">
  <title>Auto-Motion Studio v{VERSION} — {style_id} ({stage_w}x{stage_h})</title>
  {font_link}
  {vendor_markup}
  <script src="src/smooth_physics_engine.js"></script>
  <script src="src/scene_runtime.js"></script>
  <script src="src/visual_styles.js"></script>
  <script src="src/tracking_runtime.js"></script>
  <style>
    :root {{
      --font-hook-display: 'Bricolage Grotesque', 'Plus Jakarta Sans', 'Outfit', -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif;
      --font-editorial-italic: 'Fraunces', 'Instrument Serif', Georgia, serif;
      --font-ui-body: 'Plus Jakarta Sans', 'Outfit', -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif;
      --font-telemetry-num: 'JetBrains Mono', 'Consolas', monospace;
      --ease-out: cubic-bezier(0.23, 1, 0.32, 1);
      --ease-in-out: cubic-bezier(0.77, 0, 0.175, 1);
    }}
    * {{ box-sizing: border-box; margin: 0; padding: 0; }}
    body {{
      width: {stage_w}px;
      height: {stage_h}px;
      overflow: hidden;
      background: radial-gradient(circle at 50% 42%, var(--scene-bg-primary, {bg1}) 0%, var(--scene-bg-secondary, {bg2}) 78%);
      font-family: var(--font-ui-body);
      color: #FFFFFF;
      position: relative;
      -webkit-font-smoothing: antialiased;
    }}
    #webgl-stage, #offline-canvas {{
      position: absolute;
      inset: 0;
      width: {stage_w}px;
      height: {stage_h}px;
      z-index: 1;
      pointer-events: none;
    }}
    {layout_css}
    .headless-mode *, .headless-mode *::before, .headless-mode *::after {{ transition: none !important; animation: none !important; }}
    #source-video {{ position: absolute; inset: 0; width: 100%; height: 100%; object-fit: contain; z-index: 2; background: #071713; }}
    #foreground-title, #foreground-rule, #foreground-cutout {{ position: absolute; display: none; pointer-events: none; }}
    #foreground-rule {{ z-index:4; height:4px; border-radius:2px; background:#e4ff96; }}
    #foreground-title {{
      z-index: 4; color: #fff; text-align: center; overflow-wrap: anywhere;
      font: var(--studio-title-weight, 700) {54 if is_landscape else 62}px/var(--studio-title-leading, 1.25) var(--font-hook-display);
      text-shadow: 0 2px 14px #091016;
    }}
    #foreground-cutout {{ z-index: 5; }}
    #talking-head-card {{ position: absolute; left: {sz['left']}px; right: {sz['right']}px; bottom: {sz['bottom'] + 170}px; max-height: 18%; overflow: auto; z-index: 11; padding: 20px; border-radius: 16px; font-size: 24px; line-height: 1.4; }}
    #head-hook, .hand-callout {{ display: none; position: absolute; z-index: 15; width: 240px; padding: 12px 16px; font-size: 22px; font-weight: 700; line-height: 1.3; border-radius: 14px; background: #e8f7ef; color: #102e37; border: 2px solid {acc_hero}; overflow-wrap: break-word; }}
    .flow-endpoint {{ display:inline-block; padding:.08em .28em; border:2px solid currentColor; border-radius:.18em; }}
    .hand-callout {{ width: 210px; font-size: 20px; background: #fff3cf; border-color: {acc_warn}; }}
    .headline-hook {{
      font-family: var(--font-hook-display);
      font-size: {38 if is_landscape else 46}px;
      font-weight: 800;
      line-height: 1.2;
      letter-spacing: -0.03em;
      color: var(--scene-ink, #FFFFFF);
      text-shadow: 0 10px 28px rgba(0,0,0,0.45);
      max-width: 100%;
      overflow-wrap: break-word;
    }}
    .headline-hook em {{
      font-family: var(--font-editorial-italic);
      font-style: italic;
      font-weight: 600;
      color: {acc_hero};
      padding-right: 0.08em;
    }}
    body[data-design-preset="true"] .headline-hook {{ text-wrap: balance; }}
    body[data-design-preset="true"] .header-subtitle {{
      background: none; border: 0; border-radius: 0; padding: 0; backdrop-filter: none;
      max-inline-size: 55ch; text-wrap: pretty;
    }}
    .header-subtitle {{
      font-family: var(--font-ui-body);
      font-size: {20 if is_landscape else 23}px;
      font-weight: 600;
      line-height: 1.32;
      color: var(--scene-warning, {acc_warn});
      background: rgba(10, 20, 17, 0.78);
      border: 1.5px solid rgba(255,255,255,0.16);
      border-radius: 12px;
      padding: 10px 18px;
      backdrop-filter: blur(12px);
      max-width: 100%;
    }}
    .telemetry-grid, .node-cards-row, .telemetry-grid-inner, .workbench-ribbon {{
      display: grid;
      grid-template-columns: 1fr 1fr;
      gap: 18px;
    }}
    .bento-grid-3d {{
      display: grid;
      grid-template-columns: 1.2fr 1fr;
      gap: 16px;
      perspective: 1400px;
    }}
    .bento-wide {{
      grid-column: 1 / -1;
    }}
    .telemetry-card, .bento-cell {{
      background: rgba(9, 19, 16, 0.84);
      border: 1.5px solid rgba(255,255,255,0.14);
      border-radius: 20px;
      padding: 18px 22px;
      display: flex;
      flex-direction: column;
      gap: 8px;
      transition: transform 0.24s var(--ease-out), opacity 0.24s var(--ease-out);
    }}
    .telemetry-label {{
      font-size: 18px;
      font-weight: 700;
      color: #CBD5E1;
    }}
    .telemetry-value {{
      font-family: var(--font-telemetry-num);
      font-variant-numeric: tabular-nums;
      font-size: {30 if is_landscape else 36}px;
      font-weight: 800;
    }}
    .bar-track {{
      width: 100%;
      height: 11px;
      background: rgba(255,255,255,0.1);
      border-radius: 6px;
      overflow: hidden;
    }}
    .bar-fill {{
      height: 100%;
      border-radius: 6px;
      transform-origin: left center;
    }}
    .node-svg-canvas {{
      width: 100%;
      height: 110px;
      margin-bottom: 10px;
    }}
    .radar-hud-stage {{
      display: flex;
      align-items: center;
      gap: 20px;
    }}
    .caption-dock {{
      background: rgba(7, 15, 13, 0.90);
      border: 1.5px solid var(--scene-accent, {acc_hero});
      border-radius: 20px;
      padding: 18px 24px;
      display: flex;
      flex-wrap: wrap;
      justify-content: center;
      gap: 8px 12px;
      align-items: center;
    }}
    .cap-word {{
      font-family: var(--font-ui-body);
      font-size: {28 if is_landscape else 32}px;
      font-weight: 800;
      color: rgba(255,255,255,0.45);
      transition: transform 0.16s var(--ease-out), color 0.16s var(--ease-out);
    }}
    .cap-word.active {{
      color: {acc_warn};
      transform: translate3d(0, -3px, 0) scale(1.06);
    }}
    {reference_css}
    {font_css}
  </style>
  {composition_head}
</head>
<body data-design-preset="{str(not bool(timeline.get('sourceVideo'))).lower()}">
  <canvas id="offline-canvas" width="{stage_w}" height="{stage_h}"></canvas>
  <div id="webgl-stage"></div>
  {video_html}

  <header class="safe-header-stack" id="header-stack">
    <h1 class="headline-hook" id="main-headline"></h1>
    <div class="header-subtitle" id="sub-headline"></div>
  </header>

  {widget_html}

  <footer class="caption-dock" id="caption-dock"></footer>
  {credit}

  <svg width="0" height="0" style="position:absolute"><g><path d="M0,0 L10,10"/><circle cx="5" cy="5" r="2"/><rect width="2" height="2"/></g></svg>

  <script>
    const STAGE_WIDTH = {stage_w};
    const STAGE_HEIGHT = {stage_h};
    const STYLE_ARCHETYPE = "{style_id}";
    const TIMELINE = {tl_json};
    const BLUEPRINT = {bp_json};
    window.__TIMELINE = TIMELINE;
    window.__BLUEPRINT = BLUEPRINT;
    const requiredFonts = {json.dumps(font_roles, ensure_ascii=False)};
    const fontsReady = Promise.all(requiredFonts.map(async font => {{
      let loaded = false;
      try {{
        const faces = await document.fonts.load(font.weight + ' 32px "' + font.family + '"',
          'Judul Indonesia Rp1.250.000 \\u221212,5% \\u201ckutip\\u201d \\u2192');
        loaded = faces.length > 0 && faces.every(face => face.status === 'loaded');
      }} catch {{ }}
      return {{ ...font, loaded }};
    }})).then(faces => {{
      window.__studioTypography = {{ profile: TIMELINE.fontProfile || null, faces }};
    }});
    if (window.__HEADLESS_RENDER) document.body.classList.add('headless-mode');

    const offlineCanvas = document.getElementById('offline-canvas');
    const container = document.getElementById('webgl-stage');
    const referenceStyle = {json.dumps(reference_style)} ?
      fontsReady.then(() => import('./src/studio_reference_styles.js')).then(
        m => m.createReferenceStyle(container, TIMELINE, BLUEPRINT.archetype)) :
      Promise.resolve(null);
    referenceStyle.catch(error => {{ window.__previewError = error.message; }});
    async function renderExactFrame(frame, referenceRender) {{
      const scenes = TIMELINE.scenes || [];
      const activeScene = scenes.find(s => frame >= s.startFrame && frame < s.endFrame) || scenes[scenes.length - 1] || scenes[0];
      const roundIdx = (activeScene ? activeScene.round : 1) - 1;
      const localFrame = frame - (activeScene ? activeScene.startFrame : 0);
      const bpScenes = BLUEPRINT.scenes || [];
      const bpScene = bpScenes[roundIdx] || bpScenes[0] || {{}};
      const sceneStyle = TIMELINE.scenePlan ? bpScene.renderStyle : STYLE_ARCHETYPE;
      const scenePalette = TIMELINE.scenePlan ? bpScene.palette : BLUEPRINT.archetype.palette;
      if (TIMELINE.scenePlan && document.body.dataset.sceneRound !== String(activeScene.round)) {{
        document.body.dataset.sceneRound = String(activeScene.round);
        const css = document.body.style;
        css.setProperty('--scene-bg-primary', scenePalette.bgPrimary);
        css.setProperty('--scene-bg-secondary', scenePalette.bgSecondary);
        css.setProperty('--scene-ink', scenePalette.textPrimary);
        css.setProperty('--scene-warning', scenePalette.accentWarning);
        css.setProperty('--scene-accent', scenePalette.accentHero);
      }}

      // 1. Header Entrance & Bounded Auto-Shrink
      const footageEdit = Boolean(TIMELINE.sourceVideo);
      const editorial = ['D5','DOC-06'].includes(sceneStyle);
      const headerEnt = SmoothPhysicsEngine.emilEntrance(frame, activeScene.startFrame, {{
        durationFrames: footageEdit || editorial ? 18 : 14, fromScale: editorial && !footageEdit ? 1 : 0.94,
        fromY: editorial && !footageEdit ? 12 : 20,
      }});
      const mainH = document.getElementById('main-headline');
      const subH = document.getElementById('sub-headline');
      mainH.style.fontSize = '';
      subH.style.marginTop = '';
      mainH.textContent = activeScene.hookText || '';
      const direction = TIMELINE.talkingHead?.editDecisions[roundIdx]?.direction;
      if (direction?.treatment === 'flow') {{
        const [from, to] = direction.labels.map(label => {{
          const node = document.createElement('span');
          node.className = 'flow-endpoint'; node.textContent = label; return node;
        }});
        const arrow = document.createElement('span'); arrow.textContent = ' → ';
        arrow.style.opacity = String(.5 + .5 * Math.min(1, localFrame / 18));
        mainH.replaceChildren(from, arrow, to);
      }}
      subH.textContent = activeScene.uiCardText || '';
      const subtitle = subH.textContent.replace(/…$/, '');
      subH.style.display = !subtitle || mainH.textContent.startsWith(subtitle) ? 'none' : '';
      if (!footageEdit) {{
        const support = SmoothPhysicsEngine.emilEntrance(frame, activeScene.startFrame + (editorial ? 8 : 5), {{
          durationFrames: 12, fromScale: 1, fromY: 6,
        }});
        subH.style.opacity = support.opacity;
        subH.style.transform = support.cssTransform;
      }}
      document.getElementById('header-stack').style.opacity = headerEnt.opacity;
      document.getElementById('header-stack').style.transform = headerEnt.cssTransform;

      // 2. Style-Specific Widget Choreography & Per-Round Variation (Fixes AMV-15)
      if (TIMELINE.scenePlan) document.getElementById('style-widget').style.display = 'none';
      else StudioSceneRuntime.updateMetrics(activeScene, bpScene, frame);
      if (TIMELINE.sourceVideo) document.getElementById('style-widget').style.display = 'none';
      offlineCanvas.style.display = TIMELINE.sourceVideo ? 'none' : '';
      container.style.display = TIMELINE.sourceVideo ? 'none' : '';

      const packetDot = document.getElementById('packet-dot');
      if (packetDot) {{
        const pNorm = (localFrame % 90) / 90;
        packetDot.setAttribute('cx', String(140 + pNorm * 580));
      }}
      const radarLine = document.getElementById('radar-sweep-line');
      if (radarLine) {{
        const ang = (frame * 3) % 360;
        radarLine.setAttribute('transform', `rotate(${{ang}} 100 100)`);
      }}

      // 4. Phrase-Aware Synchronized Caption Dock
      const captionPlan = TIMELINE.talkingHead?.shotPlan;
      StudioSceneRuntime.renderCaption(activeScene, frame, STYLE_ARCHETYPE === 'D5', captionPlan?.captionPhrases,
        {{...StudioSceneRuntime.captionOptions(activeScene, frame, captionPlan, TIMELINE.fps), fps: TIMELINE.fps}});

      // 5. Runtime Anti-Leak & Bounded Anti-Overlap Reflow
      SmoothPhysicsEngine.purgeLeakedCornerBadges();
      const layout = SmoothPhysicsEngine.resolveTextCollisions();
      // Resolve the text first so the illustration fits the final free space.
      if (!TIMELINE.sourceVideo) StudioVisualStyles.render(offlineCanvas, frame, activeScene, bpScene,
        scenePalette, sceneStyle, TIMELINE, referenceRender);
      await StudioSceneRuntime.updateTalkingHead(TIMELINE, frame);
      return layout;
    }}

    window.seekToFrame = async (frame, fps = TIMELINE.fps) => {{
      document.body.classList.add('headless-mode');
      if (!Number.isInteger(frame) || frame < 0 || frame >= TIMELINE.totalFrames || fps !== TIMELINE.fps) {{
        throw new Error('Frame or frame rate is outside the production timeline.');
      }}
      await Promise.all([fontsReady, StudioSceneRuntime.prepareVideo(TIMELINE, frame, fps)]);
      if (window.SmoothPhysicsEngine) {{
        window.SmoothPhysicsEngine.purgeLeakedCornerBadges();
      }}
      return renderExactFrame(frame, await referenceStyle);
    }};

    const previewStart = performance.now();
    async function tickPreview(now) {{
      if (document.body.classList.contains('headless-mode')) return;
      const frame = Math.floor((now - previewStart) * TIMELINE.fps / 1000) % TIMELINE.totalFrames;
      try {{
        await Promise.all([fontsReady, StudioSceneRuntime.prepareVideo(TIMELINE, frame, TIMELINE.fps)]);
        const referenceRender = await referenceStyle;
        if (!document.body.classList.contains('headless-mode')) await renderExactFrame(frame, referenceRender);
      }} catch (error) {{ window.__previewError = error.message; }}
      if (!document.body.classList.contains('headless-mode')) requestAnimationFrame(tickPreview);
    }}
    if (!window.__HEADLESS_RENDER) requestAnimationFrame(tickPreview);
  </script>
</body>
</html>
"""


def main():
    from production_pipeline import produce_project
    from talking_head_auto_editor import CUT_STYLES
    from talking_head_styles import STYLES
    parser = argparse.ArgumentParser(description="Build a complete motion or talking-head production project")
    parser.add_argument("--prompt", default="")
    parser.add_argument("--script-file", help="UTF-8 script file")
    parser.add_argument("--input-video")
    parser.add_argument("--style", default=None, help="Studio style ID, or auto. Omit to route by intent.")
    parser.add_argument("--number-locale", choices=["auto", "id", "en"], default="auto",
                        help="Numeric notation for source metrics")
    parser.add_argument("--model-glb", help="Self-contained local .glb model for D2")
    parser.add_argument("--scene-plan", help="JSON design notes, or a DOC-06/BENTO-07 layout plan with optional design notes")
    parser.add_argument("--ratio", choices=["9:16", "16:9"], default="9:16")
    parser.add_argument("--rounds", type=int, default=0)
    parser.add_argument("--round-seconds", type=float, help="Duration of a motion-only round with procedural audio")
    parser.add_argument("--font-profile", choices=["auto", *PROFILES], default="auto")
    parser.add_argument("--audio-profile", choices=AUDIO_PROFILES, default="auto")
    parser.add_argument("--sound-library", help="Approved offline sound asset manifest")
    parser.add_argument("--sound-events", help="Version 1 professional frame-based event sheet")
    parser.add_argument("--sound-plan", help="Version 1 contextual or silent sound plan JSON")
    parser.add_argument("--offline", action="store_true")
    parser.add_argument("--out-dir", required=True, help="A new or empty project directory")
    parser.add_argument("--voiceover", choices=["none", "auto", "edge", "elevenlabs"], default="none",
                        help="Optional online voice provider. Use --audio-manifest for local recordings.")
    parser.add_argument("--voice", default=None)
    parser.add_argument("--audio-manifest", help="JSON with one supplied narration file and optional word timestamps per scene")
    parser.add_argument("--transcribe", choices=["auto", "off"], default="off", help="Draft captions with the selected local ASR backend")
    from speech_transcription import ASR_BACKENDS, ASR_PROFILES
    parser.add_argument("--asr-backend", choices=ASR_BACKENDS, default="faster-whisper")
    parser.add_argument("--asr-profile", choices=ASR_PROFILES, default="original")
    parser.add_argument("--asr-window", type=float, nargs=2, metavar=("START", "END"),
                        help="Whisper.cpp transcription window in original video seconds")
    parser.add_argument("--caption-highlight", choices=["auto", "phrase"], default="auto")
    parser.add_argument("--caption-reveal", choices=["phrase", "word"], default="phrase")
    parser.add_argument("--caption-alignment", choices=["standard", "consensus"], default="standard",
                        help="Use local Base and Small Whisper attention and acoustic agreement with phrase fallback")
    from talking_head_color import TONE_MAPS, COLOR_GRADES
    parser.add_argument("--tone-map", choices=TONE_MAPS, default="legacy")
    parser.add_argument("--color-grade", choices=COLOR_GRADES, default="none")
    parser.add_argument("--director-draft", action="store_true", help="Draft speaker shots with tracked caption placement, evidence-led camera moves and a private beat report")
    parser.add_argument("--transcription-python", help="Python interpreter in the dedicated ASR environment")
    parser.add_argument("--captions", help="JSON word timestamps in original-video seconds")
    parser.add_argument("--tracking", choices=["auto", "mediapipe", "opencv", "none"], default="auto")
    parser.add_argument("--tracking-python", default=None, help="Optional Python executable of a dedicated tracking environment")
    parser.add_argument("--reviewed-tracking", help="Reuse a private edited-clock pose file for the identical cut")
    parser.add_argument("--matte-window", type=float, nargs=2, metavar=("START", "END"),
                        help="Infer MODNet only in this edited-time interval (v2 shot plan).")
    parser.add_argument("--matte-profile", choices=["selfie","pose-consensus","pose-flow","modnet","modnet-stable"], default="selfie")
    parser.add_argument("--rotoscope", action="store_true", help="Composite titles behind the foreground with MediaPipe")
    parser.add_argument("--shot-plan", help="Version 1 or 2 JSON timed to the edited video")
    parser.add_argument("--talking-head-style", type=str.upper, choices=[*STYLES, "AUTO"],
                        help="Reusable production treatment for recorded footage (TH-01 through TH-05, or auto)")
    parser.add_argument("--talking-head-cues", help="Version 2 contextual footage, graphics, and treatment overrides in edited seconds")
    parser.add_argument("--reference-match", help="Private reference score with paired beats and version 2 shot treatment IDs")
    parser.add_argument("--cut-style", choices=CUT_STYLES, default="standard", help="Natural keeps short pauses and trims long ones")
    args = parser.parse_args()
    if args.prompt and args.script_file:
        parser.error("Choose --prompt or --script-file.")
    prompt = Path(args.script_file).read_text(encoding="utf-8") if args.script_file else args.prompt
    result = produce_project(prompt, args.out_dir, style=args.style, ratio=args.ratio, rounds=args.rounds,
                             offline=args.offline, input_video=args.input_video, voiceover=args.voiceover,
                             voice=args.voice, audio_manifest=args.audio_manifest, captions=args.captions,
                             tracking=args.tracking, tracking_python=args.tracking_python, model_glb=args.model_glb,
                             reviewed_tracking=args.reviewed_tracking,
                             transcribe=args.transcribe, transcription_python=args.transcription_python, asr_backend=args.asr_backend,
                             asr_profile=args.asr_profile, asr_window=args.asr_window, caption_highlight=args.caption_highlight,
                             round_seconds=args.round_seconds, font_profile=args.font_profile,
                             audio_profile=args.audio_profile, rotoscope=args.rotoscope, matte_profile=args.matte_profile, matte_window=args.matte_window, shot_plan=args.shot_plan,
                             number_locale=args.number_locale, scene_plan=args.scene_plan, sound_plan=args.sound_plan,
                             sound_library=args.sound_library, sound_events=args.sound_events,
                             cut_style=args.cut_style, director_draft=args.director_draft, caption_reveal=args.caption_reveal,
                             caption_alignment=args.caption_alignment,
                             tone_map=args.tone_map, color_grade=args.color_grade, reference_match=args.reference_match,
                             talking_head_style=args.talking_head_style, talking_head_cues=args.talking_head_cues)
    print(json.dumps(result, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print(json.dumps({"status": "ERROR", "error": str(exc)}), file=sys.stderr)
        sys.exit(1)
