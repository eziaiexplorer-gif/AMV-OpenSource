"""Local font roles used by the production renderer."""
import shutil
from pathlib import Path


FONT_ROOT = Path(__file__).resolve().parent / "studio_fonts"
PROFILES = {
    "tech": ("Space Grotesk", "SpaceGrotesk", 700, "300 700", 1.32, "-.025em"),
    "editorial": ("Instrument Serif", "InstrumentSerif", 400, "400", 1.35, "-.005em"),
    "broadcast": ("Barlow Condensed", "BarlowCondensed", 700, "700", 1.32, ".005em"),
    "campaign": ("Archivo Black", "ArchivoBlack", 400, "400", 1.40, "-.02em"),
}
STYLE_PROFILES = {
    "DOC-06": "editorial", "D5": "editorial",
    "RAD-03": "broadcast", "PAN-04": "broadcast", "TH-05": "broadcast", "SIM-09": "broadcast",
    "SHADER-10": "campaign", "D3": "campaign", "D4": "campaign",
    "D7": "campaign", "D8": "editorial",
}


def select_profile(style, preferred="auto"):
    if preferred == "auto":
        return STYLE_PROFILES.get(style, "tech")
    if preferred not in PROFILES:
        raise ValueError(f"Unknown font profile '{preferred}'. Choose auto, {', '.join(PROFILES)}.")
    return preferred


def font_assets(profile):
    return [
        PROFILES[profile][:4],
        ("Atkinson Hyperlegible Next", "AtkinsonHyperlegibleNext", 600, "200 800"),
        ("IBM Plex Mono", "IBMPlexMono", 600, "600"),
    ]


def copy_typography_assets(root, profile):
    if not profile:
        return
    directory = root / "assets" / "fonts"
    directory.mkdir(parents=True, exist_ok=True)
    for _, filename, _, _ in font_assets(profile):
        for suffix in (".ttf", "-OFL.txt"):
            shutil.copy2(FONT_ROOT / (filename + suffix), directory / (filename + suffix))


def typography_css(profile):
    if not profile:
        return "", []
    roles = font_assets(profile)
    faces = "\n".join(
        f"@font-face {{ font-family: '{family}'; src: url('assets/fonts/{file}.ttf'); font-weight: {weights}; font-display: block; }}"
        for family, file, _, weights in roles
    )
    title, body, number = (f"'{face[0]}'" for face in roles)
    *_, leading, tracking = PROFILES[profile]
    rules = f"""
    :root {{
      --font-hook-display: {title}, {body}, {number}, system-ui, sans-serif;
      --font-ui-body: {body}, {number}, system-ui, sans-serif;
      --font-telemetry-num: {number}, {body}, monospace;
      --studio-art-title: var(--font-hook-display);
      --studio-art-body: var(--font-ui-body);
      --studio-art-numeric: var(--font-telemetry-num);
      --studio-title-weight: {roles[0][2]};
      --studio-title-leading: {leading};
      --studio-body-weight: {roles[1][2]};
      --studio-numeric-weight: {roles[2][2]};
    }}
    .headline-hook {{ font-family: var(--font-hook-display); font-weight: var(--studio-title-weight);
      line-height: var(--studio-title-leading); letter-spacing: {tracking}; }}
    .cap-word, .telemetry-label {{ font-weight: var(--studio-body-weight); }}
    .telemetry-value {{ font-weight: var(--studio-numeric-weight); }}
    """
    return faces + rules, [{"family": family, "weight": weight} for family, _, weight, _ in roles]
