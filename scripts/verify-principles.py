#!/usr/bin/env python3
"""Static assertions for the fleedfolio principles pass (2026-12-12).

Run: python3 scripts/verify-principles.py
Checks: no green-tinted chrome colours, --dim/--faint contrast tokens,
hairline-removal overrides, and the accent swaps. Pure stdlib.

Documented exclusions (user content / data, not brand chrome):
- SkillRail.tsx language brand colours (third-party brand data).
- lib/portfolio.ts palette tints (user-selectable published themes) and
  the legacy ACCENT_MAP migration key '#c6ff3d' (rewrites stored neon
  accents to calm ones; never rendered as-is).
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


def luminance(hexc):
    h = hexc.lstrip("#")
    rgb = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    rgb = [c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in rgb]
    return 0.2126 * rgb[0] + 0.7152 * rgb[1] + 0.0722 * rgb[2]


def contrast(a, b):
    l1, l2 = sorted([luminance(a), luminance(b)], reverse=True)
    return (l1 + 0.05) / (l2 + 0.05)


def blend(fg_hex, bg_hex, pct):
    f = [int(fg_hex.lstrip("#")[i:i + 2], 16) for i in (0, 2, 4)]
    b = [int(bg_hex.lstrip("#")[i:i + 2], 16) for i in (0, 2, 4)]
    out = [round((f[i] * pct + b[i] * (100 - pct)) / 100) for i in range(3)]
    return "#%02x%02x%02x" % tuple(out)


def green_tinted(hex6):
    r, g, b = (int(hex6[i:i + 2], 16) for i in (0, 2, 4))
    return g > r + 6 and g > b + 4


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

lib = (SRC / "lib/portfolio.ts").read_text()
m = re.search(r"export const ACCENTS = \[\s*'(#[0-9a-f]+)'", lib)
check("ACCENTS[0] is periwinkle-grey", bool(m) and m.group(1) == "#8f93a8", m.group(1) if m else "not found")

styles = css_text.get("styles.css", "")
dim_pcts = [int(x) for x in re.findall(r"--dim: color-mix\(in oklab, var\(--ink\) (\d+)%", styles)]
faint_pcts = [int(x) for x in re.findall(r"--faint: color-mix\(in oklab, var\(--ink\) (\d+)%", styles)]
check("--dim mixes >= 70%", bool(dim_pcts) and min(dim_pcts) >= 70, str(dim_pcts))
check("--faint mixes >= 60%", bool(faint_pcts) and min(faint_pcts) >= 60, str(faint_pcts))

if dim_pcts and faint_pcts:
    palettes = [("#25221d", "#f1ece2"), ("#e9e5dc", "#121110")]
    worst = {}
    for label, pcts in (("dim", dim_pcts), ("faint", faint_pcts)):
        pct = min(pcts)
        worst[label] = min(round(contrast(blend(ink, paper, pct), paper), 2) for ink, paper in palettes)
    check("dim/faint effective contrast >= 4.5:1 (sRGB approx of oklab mix)",
          worst["dim"] >= 4.5 and worst["faint"] >= 4.5, str(worst))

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
    ".cz-toggles { border-top-color: transparent; }",
    ".cz-toggle { border-bottom-color: transparent; }",
    ".share-footnote { border-top-color: transparent; }",
    ".field::after { background: transparent; }",
    ".field:hover::after { background: transparent; }",
]:
    check(f"hairline out: {selector.split(' ')[0]}", selector in principles)

check("reduced-motion handling present in CSS layers", "prefers-reduced-motion" in all_css)
root_tsx = (SRC / "routes/__root.tsx").read_text()
check("principles layer imported last", root_tsx.rfind("portfolio-principles.css") > root_tsx.rfind("hamood-signature.css"))

print(f"\nFAILURES: {len(failures)}")
sys.exit(1 if failures else 0)
