#!/usr/bin/env python3
"""Static assertions for the fleedfolio principles pass (2026-12-12).

Run: python3 scripts/verify-principles.py
Checks: no green-tinted chrome colours, --dim/--faint contrast tokens
(real oklab colour-mix math), hairline-removal overrides, accent swaps,
and focus-outline presence. Pure stdlib.

Contrast method: color-mix(in oklab, INK PCT%, transparent) is computed
the way CSS specifies it — premultiplied interpolation in oklab keeps the
ink's oklab channels and sets alpha = PCT; the result is then composited
over the paper colour (sRGB source-over) and the WCAG ratio taken.
Checked over every published palette (parsed from lib/portfolio.ts),
the print-CV palette, and worst-case glass-over-cream composites for the
dock/panel rgba tokens.

Documented exclusions (user content / data, not brand chrome):
- lib/portfolio.ts palette tints (user-selectable published themes) and
  the legacy ACCENT_MAP migration key '#c6ff3d' (rewrites stored neon
  accents to calm ones; never rendered as-is).
Language dot colours in SkillRail.tsx are NOT excluded: the green brand
hues (#178600, #89e051, #00b4ab, #41b883) were hue-rotated into the
blue-violet range at equal lightness (Draft 2). The same rotation was
applied to green fills in public/icons/*.svg (Draft 3, 12 colours), and
hardcoded placeholder/small-text greys that bypassed the tokens were
raised at source (refinement placeholder mixes now consume var(--faint)).
"""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "src"
failures = []


def check(name, ok, detail=""):
    print(f"{'PASS' if ok else 'FAIL'} {name}" + (f" ({detail})" if detail else ""))
    if not ok:
        failures.append(name)


# ── colour math ──────────────────────────────────────────────────────
def hex_rgb(hexc):
    h = hexc.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def lum_rgb(rgb):
    def lin(c):
        c = c / 255
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4
    r, g, b = (lin(c) for c in rgb)
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast_rgb(a, b):
    l1, l2 = sorted([lum_rgb(a), lum_rgb(b)], reverse=True)
    return (l1 + 0.05) / (l2 + 0.05)


def _lin(c255):
    c = c255 / 255
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def _enc(x):
    x = max(0.0, min(1.0, x))
    return (x * 12.92 if x <= 0.0031308 else 1.055 * x ** (1 / 2.4) - 0.055) * 255


def rgb_to_oklab(rgb):
    r, g, b = (_lin(c) for c in rgb)
    l = 0.4122214708 * r + 0.5363325363 * g + 0.0514459929 * b
    m = 0.2119034982 * r + 0.6806995451 * g + 0.1073969566 * b
    s = 0.0883024619 * r + 0.2817188376 * g + 0.6299787005 * b
    l, m, s = (x ** (1 / 3) for x in (l, m, s))
    return (
        0.2104542553 * l + 0.7936177850 * m - 0.0040720468 * s,
        1.9779984951 * l - 2.4285922050 * m + 0.4505937099 * s,
        0.0259040371 * l + 0.7827717662 * m - 0.8086757660 * s,
    )


def oklab_to_rgb(lab):
    L, a, b = lab
    l = (L + 0.3963377774 * a + 0.2158037573 * b) ** 3
    m = (L - 0.1055613458 * a - 0.0638541728 * b) ** 3
    s = (L - 0.0894841775 * a - 1.2914855480 * b) ** 3
    r = +4.0767416621 * l - 3.3077115913 * m + 0.2309699292 * s
    g = -1.2684380046 * l + 2.6097574011 * m - 0.3413193965 * s
    bl = -0.0041960863 * l - 0.7034186147 * m + 1.7076147010 * s
    return tuple(_enc(x) for x in (r, g, bl))


def mix_transparent_over(ink_hex, paper_hex, pct):
    """Effective rendered rgb of color-mix(in oklab, ink pct%, transparent)
    painted over paper."""
    lab = rgb_to_oklab(hex_rgb(ink_hex))          # premultiplied: channels kept
    a = pct / 100.0                                # alpha = pct
    fg = oklab_to_rgb(lab)
    bg = hex_rgb(paper_hex)
    return tuple(fg[i] * a + bg[i] * (1 - a) for i in range(3))


def composite_over(fg_rgb, alpha, bg_rgb):
    return tuple(fg_rgb[i] * alpha + bg_rgb[i] * (1 - alpha) for i in range(3))


def green_tinted(hex6):
    r, g, b = hex_rgb("#" + hex6)
    return g > r + 6 and g > b + 4


# ── file reads ───────────────────────────────────────────────────────
css_files = sorted(SRC.glob("*.css"))
css_text = {p.name: p.read_text() for p in css_files}
all_css = "\n".join(css_text.values())

bad = [(p.name, h) for p in css_files for h in re.findall(r"#([0-9a-fA-F]{6})\b", p.read_text()) if green_tinted(h)]
check("no green-tinted hex in CSS layers", not bad, str(bad[:6]))

customize = (SRC / "components/portfolio/Customize.tsx").read_text()
bad_c = [h for h in re.findall(r"#([0-9a-fA-F]{6})\b", customize) if green_tinted(h)]
check("no green-tinted hex in Customize.tsx", not bad_c, str(bad_c))
check("neo accent is violet, not lime", "'#7a6fe0'" in customize and "#c7fa50" not in customize)
check("classic accent swapped", "accent: '#8f93a8'" in customize)

skillrail = (SRC / "components/portfolio/SkillRail.tsx").read_text()
check("SkillRail fallback is periwinkle-grey", "'#8f93a8'" in skillrail and "#a9b79c" not in skillrail)
for old, new in (("#89e051", "#5169e0"), ("#41b883", "#6d41b8"), ("#178600", "#000686"), ("#00b4ab", "#6a00b4")):
    check(f"SkillRail language green {old} rotated to {new}", old not in skillrail and new in skillrail)
bad_s = [h for h in re.findall(r"#([0-9a-fA-F]{6})\b", skillrail) if green_tinted(h)]
check("no green-tinted hex anywhere in SkillRail.tsx", not bad_s, str(bad_s))

lib = (SRC / "lib/portfolio.ts").read_text()
m = re.search(r"export const ACCENTS = \[\s*'(#[0-9a-f]+)'", lib)
check("ACCENTS[0] is periwinkle-grey", bool(m) and m.group(1) == "#8f93a8", m.group(1) if m else "not found")

# published palettes parsed from source: (paper, ink)
palettes = [(p, i) for p, i in re.findall(r"paper: '(#[0-9a-f]+)', ink: '(#[0-9a-f]+)'", lib)]
palettes.append(("#f4f2ec", "#171717"))  # .mode-cv print palette (styles.css)
check("parsed >=5 ink/paper palettes", len(palettes) >= 5, str(len(palettes)))

styles = css_text.get("styles.css", "")
dim_pcts = [int(x) for x in re.findall(r"--dim: color-mix\(in oklab, var\(--ink\) (\d+)%", styles)]
faint_pcts = [int(x) for x in re.findall(r"--faint: color-mix\(in oklab, var\(--ink\) (\d+)%", styles)]
check("--dim mixes >= 80% (both token blocks)", bool(dim_pcts) and min(dim_pcts) >= 80, str(dim_pcts))
check("--faint mixes >= 75% (both token blocks)", bool(faint_pcts) and min(faint_pcts) >= 75, str(faint_pcts))

worst = {}
for label, pcts in (("dim", dim_pcts), ("faint", faint_pcts)):
    pct = min(pcts)
    worst[label] = round(min(
        contrast_rgb(mix_transparent_over(ink, paper, pct), hex_rgb(paper))
        for paper, ink in palettes), 2)
check("dim/faint oklab-mix contrast >= 4.5:1 on every palette", worst["dim"] >= 4.5 and worst["faint"] >= 4.5, str(worst))

# dock .chrome rgba tokens (hamood-signature) over worst-case glass bg:
# dock paint rgba(17,17,20,.75) over cream paper is the lightest backdrop.
sig = css_text.get("hamood-signature.css", "")
chrome_block = re.search(r"\.app \.chrome \{(.*?)\n\}", sig, re.S)
rgba = {}
if chrome_block:
    for tok in ("dim", "faint"):
        mm = re.search(rf"--{tok}: rgba\(247,247,248,(\.\d+)\)", chrome_block.group(1))
        if mm:
            rgba[tok] = float(mm.group(1))
check("signature .chrome --dim/--faint alphas parsed", set(rgba) == {"dim", "faint"}, str(rgba))
if rgba:
    cream = hex_rgb("#f1ece2")
    dock_bg = composite_over((17, 17, 20), 0.75, cream)
    res = {t: round(contrast_rgb(composite_over((247, 247, 248), a, dock_bg), dock_bg), 2) for t, a in rgba.items()}
    check(".chrome tokens >= 4.5:1 over glass-over-cream dock bg", min(res.values()) >= 4.5, str(res))

# panel hex tokens (signature customize panel + chrome panel): panel paint
# rgba(17,17,20,.87) over cream is the lightest real backdrop.
panel_hexes = {}
for fname in ("hamood-signature.css", "portfolio-chrome.css"):
    for tok, hx in re.findall(r"--(dim|faint):\s*(#[0-9a-f]{6})", css_text.get(fname, "")):
        panel_hexes.setdefault(fname, {})[tok] = hx
panel_bg = composite_over((17, 17, 20), 0.87, cream)
res2 = {f"{f}.{t}": round(contrast_rgb(hex_rgb(hx), panel_bg), 2)
        for f, toks in panel_hexes.items() for t, hx in toks.items()}
check("panel --dim/--faint hexes >= 4.5:1 over glass-over-cream panel bg",
      bool(res2) and min(res2.values()) >= 4.5, str(res2))

# --faint must actually be consumed by small text (not a dead token)
faint_uses = all_css.count("var(--faint)")
check("--faint consumed by small-text rules", faint_uses >= 5, f"{faint_uses} uses")

# focus visibility: a :focus-visible outline rule must exist for generic
# interactive elements (browser-probed separately; fields use .field-line)
check("generic :focus-visible outline rule present",
      ".app :is(button, a, input, textarea, select):focus-visible" in css_text.get("liquid-glass.css", ""))
check("dialog :focus-visible outline present",
      "outline: 2px solid #c5c7d8" in sig)

# ── Round 2 audit blockers: placeholders, literals, SVGs, inventory ──
# No ::placeholder rule may hardcode an ink mix below the --faint floor;
# editor placeholders must consume the token.
ph_mixes = []
for fname, text in css_text.items():
    for rule in re.findall(r"::placeholder[^{]*\{([^}]*)\}", text):
        for pct in re.findall(r"color-mix\(in oklab,\s*var\(--ink\)\s*(\d+)%", rule):
            ph_mixes.append((fname, int(pct)))
check("no ::placeholder ink-mix below 75%", all(p >= 75 for _, p in ph_mixes), str(ph_mixes))
refinement = css_text.get("portfolio-refinement.css", "")
check("refinement placeholders consume var(--faint)",
      ".mode-edit .field-input::placeholder { color: var(--faint); opacity:1; }" in refinement
      and ".mode-edit .pf-name .field-input::placeholder { color: var(--faint); }" in refinement
      and ".mode-edit .pf-chip-input::placeholder { color: var(--faint); }" in refinement)

# Hardcoded dark-panel greys that failed at real panel alphas must be gone.
for lit in ("#a6a6af", "#73737d", "#716b64"):
    check(f"literal {lit} absent from CSS", lit not in all_css.lower())

# Elements search placeholder vs its real backdrop (white .075 over the
# .87 panel over cream) and share handle placeholder vs opaque dialog bg.
mel = re.search(r"\.fleed-elements-panel \.el-search input::placeholder \{ color: (#[0-9a-f]{6}); \}", sig)
if mel:
    wrap_bg = composite_over((255, 255, 255), 0.075, composite_over((17, 17, 20), 0.87, cream))
    r = round(contrast_rgb(hex_rgb(mel.group(1)), wrap_bg), 2)
    check("elements search placeholder >= 4.5:1 on real wrap bg", r >= 4.5, f"{mel.group(1)} = {r}:1")
else:
    check("elements search placeholder found", False, "selector not parsed")

msh = re.search(r"\.share-handle-input::placeholder \{ color: (#[0-9a-f]{6}); \}", styles)
if msh:
    r = round(contrast_rgb(hex_rgb(msh.group(1)), hex_rgb("#171614")), 2)
    check("share handle placeholder >= 4.5:1 on dialog bg", r >= 4.5, f"{msh.group(1)} = {r}:1")
else:
    check("share handle placeholder found", False, "selector not parsed")

# SVG icon assets: no green-tinted fills remain (6- and 3-digit hexes).
svg_bad = []
for p in sorted((ROOT / "public" / "icons").glob("*.svg")):
    for h in re.findall(r"#([0-9a-fA-F]{6})\b", p.read_text()):
        if green_tinted(h):
            svg_bad.append((p.name, h))
    for h in re.findall(r"(?<![0-9a-fA-F#])#([0-9a-fA-F]{3})(?![0-9a-fA-F])", p.read_text()):
        if green_tinted("".join(c * 2 for c in h)):
            svg_bad.append((p.name, h))
check("no green-tinted hex in public/icons/*.svg", not svg_bad, str(svg_bad[:6]))

principles = css_text.get("portfolio-principles.css", "")
for selector in [
    ".pf-works { border-top-color: transparent; }",
    ".pf-work { border-bottom-color: transparent; }",
    ".pf-timeline { border-top-color: transparent; }",
    ".pf-row { border-bottom-color: transparent; }",
    ".pf-social { border-bottom-color: transparent; }",
    ".pf-footer { border-top-color: transparent; }",
    ".mode-edit .pf-nav { border-bottom-color: transparent; }",
    ".app[data-look='editorial'] .pf-section-head { border-bottom-color: transparent; }",
    ".app[data-look='neo'] .pf-hero { border-bottom-color: transparent; }",
    ".app .pf-skill-editor { border-top-color: transparent; border-bottom-color: transparent; }",
    ".fleed-customize-panel .cz-panel-heading { border-bottom-color: transparent; }",
    ".app[data-look] .pf-section-rule { background: transparent; }",
    ".is-in .pf-section-rule { transform: none; }",
    ".app .pf-work-actions { border-color: transparent;",
    ".app .pf-add-icon { border-color: transparent;",
    ".app .pf-add:hover .pf-add-icon { border-color: transparent;",
    ".pf-github-disclosure { border-color: transparent;",
    ".pf-github-found span { border-color: transparent;",
    ".pf-chip { border-color: transparent;",
    ".cz-toggles { border-top-color: transparent; }",
    ".cz-toggle { border-bottom-color: transparent; }",
    ".share-footnote { border-top-color: transparent; }",
    ".field::after { background: transparent; }",
    ".field:hover::after { background: transparent; }",
    ".portfolio .pf-name .field:hover::after,",
    ".pf-skills { border-top-color: transparent; border-bottom-color: transparent; }",
    ".pf-email::after { background: transparent; }",
    ".app[data-work-layout='grid'] .pf-work,",
    ".app[data-work-layout='spotlight'] .pf-work { border-color: transparent; }",
    ".app[data-look='aero'] .pf-work { border-color: transparent; }",
    ".pf-chip-input:focus-visible { outline: 2px solid var(--accent-c); outline-offset: 2px; }",
]:
    check(f"hairline/fill override: {selector.split(' ')[0]}", selector in principles)
check("skill-editor override is .app-scoped (no unscoped leak)",
      "\n.pf-skill-editor {" not in principles)

check("reduced-motion handling present in CSS layers", "prefers-reduced-motion" in all_css)
root_tsx = (SRC / "routes/__root.tsx").read_text()
check("principles layer imported last", root_tsx.rfind("portfolio-principles.css") > root_tsx.rfind("hamood-signature.css"))

# ── T3 copy layer (2026-12-12 redesign): window, chrome, dock ──
t3copy = css_text.get("t3-copy.css", "")
check("t3-copy layer imported after principles", root_tsx.rfind("t3-copy.css") > root_tsx.rfind("portfolio-principles.css"))
check("t3-copy window canvas + white-window paper override",
      ".app.mode-view:has(> .dock)" in t3copy and "--paper: #ffffff !important" in t3copy)
check("t3-copy editorial/classic grotesque type",
      ".app[data-look='editorial'] .portfolio" in t3copy and "--font-display: var(--font-sans) !important" in t3copy)
check("t3-copy dock is white pill w/ transparent borders",
      ".app .dock.chrome" in t3copy and "border-radius: 999px" in t3copy and ".app .dock-sep { background: transparent; }" in t3copy)
t3_greens = [h for h in re.findall(r"#([0-9a-fA-F]{6})", t3copy) if green_tinted(h)]
check("no green-dominant hex in t3-copy.css", not t3_greens, str(t3_greens[:4]))
check("t3-copy declares no 1px solid borders",
      "1px solid" not in t3copy and "border: 1px" not in t3copy)
portfolio_tsx = (SRC / "components/portfolio/Portfolio.tsx").read_text()
check("chrome bar markup in Portfolio (editor-only prop)",
      'className="t3-chrome"' in portfolio_tsx and "chrome?: boolean" in portfolio_tsx)
index_tsx = (SRC / "routes/index.tsx").read_text()
check("editor shell passes chrome prop", "onChange={setData} chrome" in index_tsx)
# Round 4 blockers: dock states must win the cascade, so assert the exact
# signature-beating selectors (string presence of the (0,4,1)/(0,4,0) forms).
check("dock hide hover restated at signature specificity",
      ".app .dock .dock-hide:hover {" in t3copy and "color: #17141f; background: #f0eef7" in t3copy)
check("dock focus ring restated at (0,4,1) selector list",
      ".app .dock .dock-publish:focus-visible," in t3copy
      and ".app .dock .dock-toggle button:focus-visible {" in t3copy)
check("segmented track colour on mode-group element",
      ".app .dock-mode-group {\n  border-color: transparent;\n  background: #f0eef7;" in t3copy)
check("reopen label/hover/focus restated at winning specificity (Round 5)",
      ".app .dock-reopen.chrome span { color: #2a2735; text-shadow: none; }" in t3copy
      and ".app .dock-reopen.chrome:hover { color: #17141f; background: #f0eef7;" in t3copy
      and ".app .dock-reopen.chrome:focus-visible { outline: 2px solid var(--t3-lav-deep);" in t3copy)

print(f"\nFAILURES: {len(failures)}")
sys.exit(1 if failures else 0)
