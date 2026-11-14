#!/usr/bin/env python3
"""Method schematic: the causal-retail study flow, and where the refusal sits.
Card-first layout — wide aspect and large type so it stays legible at
gallery-thumbnail size and in the dialog. Follows the same method as the
sibling entries' method_schematic.py (retailPRED-satellite): 6.42x3.60 canvas
at default dpi (1x density), tracked all-caps title, sans subtitle, mono
caption, wing-padded to the gallery card's exact aspect at save time.
No metrics are drawn; every number shown is a committed artifact value
(results/week1/split_summary.json, results/week3/*).

Usage: python scripts/method_schematic.py [output.png]
"""

from __future__ import annotations

import io
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.colors
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.patches import FancyBboxPatch

# The site's loaded fonts (index.html): Source Sans 3 is the body voice,
# IBM Plex Mono the label/caption voice. Both are installed locally, so
# matplotlib resolves them instead of silently falling back to DejaVu Sans.
plt.rcParams["font.sans-serif"] = ["Source Sans 3", "Helvetica Neue", "Arial",
                                   "DejaVu Sans"]
plt.rcParams["font.monospace"] = ["IBM Plex Mono", "Courier New",
                                  "DejaVu Sans Mono"]

SURFACE = "#e4e4d7"  # the gallery card-art light green
INK = "#25251f"
INK2 = "#52514e"
MUTED = "#6e6d66"
SAGE = "#89927a"
GREEN = "#3F5147"    # sampled from the audited story figures
FOREST = "#1E342E"
CRIMSON = "#a43b36"  # the site's accent red — same shade the placeholder
                     # card art (artSVG) draws its accents with, so the
                     # gallery row reads as one system

plt.rcParams.update({
    "font.family": "sans-serif",
    "figure.facecolor": SURFACE,
    "axes.facecolor": SURFACE,
    "text.color": INK,
})

TITLE = " ".join("EXPERIMENT → EVIDENCE → REFUSAL")
SUBTITLE = "two uplift learners, one single-use holdout, one deploy-or-refuse decision"
CAPTION = ("randomized evidence for the average effect · held-out evidence\n"
           "for the targeting policy · an audit that reframed the claim")


def main() -> None:
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else (
        Path(__file__).resolve().parents[1] / "results" / "figures"
        / "method_schematic.png")
    out.parent.mkdir(parents=True, exist_ok=True)

    fig = plt.figure(figsize=(6.42, 3.60))  # card-first layout; the canvas is
    # padded to the exact .project-art aspect at save time (see below)
    ax = fig.add_axes([0.065, 0.015, 0.87, 0.97])
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.axis("off")

    # All-caps with manual tracking (matplotlib has no letter-spacing) to
    # echo the site's letter-spaced mono eyebrows.
    ax.text(0.0, 0.995, TITLE, fontsize=14, color=INK2, ha="left", va="top")
    ax.text(0.5, 0.878, SUBTITLE, fontsize=12.5, color=INK2, ha="center",
            va="center")

    def chip(x, y, w, h, text, fc, ec, tc="#fbf9f4", fs=8.5, dashed=False):
        ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.012",
                                    facecolor="none" if dashed else fc,
                                    edgecolor=ec, linewidth=1.2 if dashed else 1.4,
                                    linestyle=(0, (3, 2)) if dashed else "-", zorder=3))
        ax.text(x + w / 2, y + h / 2, text, ha="center", va="center",
                fontsize=fs, color=tc, zorder=4, fontweight="bold")

    def arrow(x0, y0, x1, y1):
        ax.annotate("", xy=(x1, y1), xytext=(x0, y0),
                    arrowprops=dict(arrowstyle="->", color=INK2, lw=1.8))

    # ---- band 1: the randomized experiment and its frozen split ----------
    r1y, r1h = 0.565, 0.25
    w1, g1 = 0.2225, 0.0367
    xs1 = [i * (w1 + g1) for i in range(4)]
    chip(xs1[0], r1y, w1, r1h, "randomized\nexperiment\n64,000 · 3 arms", GREEN, GREEN)
    chip(xs1[1], r1y, w1, r1h, "confirmatory\nITT effects\n9 contrasts", INK2, INK2)
    chip(xs1[2], r1y, w1, r1h, "frozen 60/40 split\ndev 38,399\neval 25,601", SAGE, SAGE)
    chip(xs1[3], r1y, w1, r1h, "T / X uplift\npolicies\ncap 10,000", FOREST, FOREST)
    for i in range(3):
        arrow(xs1[i] + w1, r1y + r1h / 2, xs1[i + 1], r1y + r1h / 2)

    # ---- elbow into the single-use evaluation ----------------------------
    r2y, r2h = 0.150, 0.285
    w2, g2 = 0.30, 0.05
    xs2 = [i * (w2 + g2) for i in range(3)]
    c2 = [x + w2 / 2 for x in xs2]
    midy = 0.497
    ax.plot([c2[0], xs1[3] + w1 / 2], [midy, midy], color=INK2, lw=1.8,
            zorder=2, solid_capstyle="round")
    ax.plot([xs1[3] + w1 / 2, xs1[3] + w1 / 2], [r1y, midy], color=INK2, lw=1.8,
            zorder=2, solid_capstyle="round")
    arrow(c2[0], midy, c2[0], r2y + r2h)

    # ---- band 2: the holdout decision and the amendment ------------------
    chip(xs2[0], r2y, w2, r2h,
         "held-out policy evaluation\nIPW · doubly robust\nsingle use of the holdout",
         INK2, INK2)
    chip(xs2[1], r2y, w2, r2h, "deploy\nor refuse", CRIMSON, CRIMSON)
    chip(xs2[2], r2y, w2, r2h, "post-audit amendment\nrefusal stands\nclaim narrowed",
         "none", MUTED, tc=INK2, dashed=True)
    arrow(xs2[0] + w2, r2y + r2h / 2, xs2[1], r2y + r2h / 2)
    arrow(xs2[1] + w2, r2y + r2h / 2, xs2[2], r2y + r2h / 2)

    # ---- caption ----------------------------------------------------------
    ax.text(0.5, 0.055, CAPTION, fontsize=10, color=MUTED, ha="center",
            va="top", fontfamily="IBM Plex Mono", linespacing=1.45)

    # The gallery card box (.project-art, 320.7 x 160) shows previews with
    # object-fit: cover, so the tight render is padded to the box's exact
    # aspect — otherwise the centered crop amputates the title and the
    # caption line. The wings are the same #e4e4d7 as the card background,
    # making the padding invisible.
    buf = io.BytesIO()
    fig.savefig(buf, format="png", facecolor=SURFACE, bbox_inches="tight",
                pad_inches=0.2)  # the card's cover crop eats ~12px per end
    buf.seek(0)
    img = plt.imread(buf)
    h, w = img.shape[:2]
    target = 320.7 / 160
    wing = matplotlib.colors.to_rgba(SURFACE)
    if w < h * target:  # too tall: widen symmetrically
        pad = int(round(h * target)) - w
        wings = np.full((h, 1, 4), wing)
        img = np.concatenate([wings.repeat(pad // 2, 1), img,
                              wings.repeat(pad - pad // 2, 1)], axis=1)
    elif h < w / target:  # too wide: pad top and bottom
        pad = int(round(w / target)) - h
        wings = np.full((1, w, 4), wing)
        img = np.concatenate([wings.repeat(pad // 2, 0), img,
                              wings.repeat(pad - pad // 2, 0)], axis=0)
    plt.imsave(out, img)
    print(f"written: {out} ({img.shape[1]}x{img.shape[0]}, "
          f"aspect {img.shape[1] / img.shape[0]:.3f})")


if __name__ == "__main__":
    main()
