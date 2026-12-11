#!/usr/bin/env python3
"""
Figures of the project report (`report/rapport.tex`).

Reads the small tables of ``report/data/`` (closing of the 130 BraDiPho epochs,
fan reference, MeshFix, options A and B) and writes the figures to
``report/figures/``. The renders of closed meshes are copied from
``abstract/figures/`` by hand; they are not produced here.

Usage
-----
    python report/scripts/make_figures.py

Author: Guillaume Choquette, Université de Sherbrooke (SCIL), 2026.
"""

import csv
import sys
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
from matplotlib.patches import FancyArrowPatch, Polygon
from matplotlib.ticker import MaxNLocator

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from close_opening_scripts.close_planar_hole import untangle_projected_loop  # noqa: E402

DATA = ROOT / "report" / "data"
FIGURES = ROOT / "report" / "figures"

INK = "#2b2b2b"
MUTED = "#8a8a8a"
GRID = "#e4e4e4"
BLUE = "#2f6db5"
RED = "#c0392b"
ORANGE = "#e07b39"
GREEN = "#3c8d5a"

plt.rcParams.update({
    "font.size": 9, "axes.edgecolor": MUTED, "axes.labelcolor": INK, "xtick.color": INK, "ytick.color": INK,
    "axes.spines.top": False, "axes.spines.right": False, "axes.grid": True, "grid.color": GRID,
    "grid.linewidth": 0.6, "axes.axisbelow": True, "legend.frameon": False, "savefig.dpi": 200,
    "savefig.bbox": "tight",
})


def read_volumes() -> list[dict]:
    """Rows of ``volumes.csv``, with numbers converted."""
    rows = list(csv.DictReader(open(DATA / "volumes.csv", encoding="utf-8")))
    for r in rows:
        for key in ("volume_cm3", "fan_reference_cm3", "meshfix_cm3", "volume_2026_10_24_cm3"):
            r[key] = float(r[key])
        r["curved_caps"] = int(r["curved_caps"])
        r["curved_caps_2026_10_24"] = int(r["curved_caps_2026_10_24"])
    return rows


def fig_history() -> None:
    """Defects left on the 130 epochs after each stage of the corrections."""
    stages = ["Code\nd'origine", "Orientation\n(f6bc667)", "Cap courbe\n(5c81320)", "Triangle\n(53dccf5)",
              "Non-manifold\n(a0319f0)", "Passes finales\n(d4f9e04)"]
    open_edges = [52441, 660, 30, 15, 9, 0]
    conflicts = [72431, 2889, 784, 751, 176, 0]
    x = np.arange(len(stages))
    fig, ax = plt.subplots(figsize=(7.2, 3.0))
    floor = 0.5     # zero is drawn on the floor of the log axis
    for values, color, label, dx in ((open_edges, BLUE, "Arêtes ouvertes", -0.18),
                                     (conflicts, ORANGE, "Conflits d'orientation", 0.18)):
        shown = [max(v, floor) for v in values]
        ax.bar(x + dx, shown, width=0.34, color=color, label=label)
        for xi, v, s in zip(x, values, shown, strict=True):
            ax.text(xi + dx, s * 1.25, f"{v:,}".replace(",", " "), ha="center", va="bottom", fontsize=7,
                    color=INK)
    ax.set_yscale("log")
    ax.set_ylim(floor, 4e5)
    ax.set_xticks(x, stages, fontsize=7.5)
    ax.set_ylabel("Total sur les 130 époques")
    ax.legend(loc="upper right", fontsize=8)
    ax.grid(axis="x", visible=False)
    fig.savefig(FIGURES / "historique_defauts.png")
    plt.close(fig)


def fig_volumes(rows: list[dict]) -> None:
    """Volume of every epoch along each dissection, with the MeshFix volume."""
    specimens = sorted({r["specimen"] for r in rows})
    fig, axes = plt.subplots(3, 4, figsize=(7.4, 5.4), sharex=False)
    for ax, spc in zip(axes.ravel(), specimens, strict=True):
        rs = sorted((r for r in rows if r["specimen"] == spc), key=lambda r: r["epoch"])
        main = [r for r in rs if not r["epoch"].endswith("b")]
        b = [r for r in rs if r["epoch"].endswith("b")]
        ep = [int(r["epoch"]) for r in main]
        vol = [r["volume_cm3"] for r in main]
        ax.plot(ep, [r["meshfix_cm3"] for r in main], color=MUTED, lw=1, ls="--", label="MeshFix")
        ax.plot(ep, vol, color=BLUE, lw=1.3, marker="o", ms=2.8, label="Notre fermeture")
        for i in range(len(main) - 1):
            if vol[i + 1] > vol[i]:
                ax.plot(ep[i:i + 2], vol[i:i + 2], color=RED, lw=2)
        if b:
            ax.scatter([int(r["epoch"][:-1]) for r in b], [r["volume_cm3"] for r in b], s=14,
                       facecolor="white", edgecolor=BLUE, lw=1, zorder=3, label="Époques « b »")
        curved = [r for r in rs if r["curved_caps"] > 0]
        if curved:
            ax.scatter([int(r["epoch"].rstrip("b")) for r in curved], [r["volume_cm3"] for r in curved],
                       marker="x", s=18, color=ORANGE, zorder=4, label="Cap courbe")
        ax.set_title(spc, fontsize=8.5, color=INK, pad=3)
        ax.xaxis.set_major_locator(MaxNLocator(integer=True))
        ax.tick_params(labelsize=7)
    handles, labels = [], []
    for ax in axes.ravel():
        for h, lab in zip(*ax.get_legend_handles_labels(), strict=True):
            if lab not in labels:
                handles.append(h)
                labels.append(lab)
    handles.append(plt.Line2D([], [], color=RED, lw=2))
    labels.append("Hausse de volume")
    fig.legend(handles, labels, loc="lower center", ncol=5, fontsize=7.5, bbox_to_anchor=(0.5, -0.02))
    fig.supxlabel("Époque", fontsize=8.5, y=0.03)
    fig.supylabel("Volume (cm³)", fontsize=8.5)
    fig.tight_layout(rect=(0, 0.04, 1, 1))
    fig.savefig(FIGURES / "volumes_par_epoque.png")
    plt.close(fig)


def fig_uncertainty(rows: list[dict]) -> None:
    """Our volumes against the fan reference and against MeshFix, per specimen."""
    specimens = sorted({r["specimen"] for r in rows})
    fig, axes = plt.subplots(1, 2, figsize=(7.4, 2.8), sharey=True)
    for ax, key, title in ((axes[0], "fan_reference_cm3", "a  Contre la référence en éventail"),
                           (axes[1], "meshfix_cm3", "b  Contre MeshFix")):
        for i, spc in enumerate(specimens):
            d = [(r["volume_cm3"] - r[key]) / r[key] * 100 for r in rows if r["specimen"] == spc]
            jitter = np.linspace(-0.18, 0.18, len(d))
            ax.scatter(np.full(len(d), i) + jitter, d, s=9, color=BLUE, alpha=0.8, lw=0)
        ax.axhline(0, color=MUTED, lw=0.8)
        ax.set_xticks(range(len(specimens)), [s.replace("spc-", "") for s in specimens], fontsize=7.5)
        ax.set_title(title, loc="left", fontsize=9, color=INK)
        ax.set_xlabel("Spécimen (spc-)")
        ax.grid(axis="x", visible=False)
    axes[0].set_ylabel("Écart de volume (%)")
    fig.tight_layout()
    fig.savefig(FIGURES / "incertitude_fermeture.png")
    plt.close(fig)


def fig_options(rows: list[dict]) -> None:
    """Options A and B against the script of 2026-10-26 and MeshFix, on the 8 epochs they change."""
    by_key = {f"{r['specimen']}_hem-{r['hemisphere']}_epo-{r['epoch']}": r for r in rows}
    comp = [r for r in csv.DictReader(open(DATA / "options_comparison.csv", encoding="utf-8"))
            if float(r["option_a_volume_change_%"]) != 0]
    comp.sort(key=lambda r: float(r["option_a_volume_change_%"]) != float(r["option_b_volume_change_%"]))
    names, before, a, b, mf = [], [], [], [], []
    for r in comp:
        v = by_key[r["epoch"]]
        current = v["volume_cm3"] / (1 + float(r["option_b_volume_change_%"]) / 100)
        names.append(r["epoch"].replace("_hem-L", "").replace("_hem-R", "").replace("_epo-", "\ne"))
        before.append(current)
        a.append(current * (1 + float(r["option_a_volume_change_%"]) / 100))
        b.append(v["volume_cm3"])
        mf.append(v["meshfix_cm3"])
    rel = lambda vals: [(x - m) / m * 100 for x, m in zip(vals, mf, strict=True)]  # noqa: E731
    x = np.arange(len(names))
    fig, ax = plt.subplots(figsize=(7.2, 2.9))
    for vals, color, label, dx in ((rel(before), MUTED, "Avant (démêlage ≤ 20 sommets)", -0.27),
                                   (rel(a), ORANGE, "Option A", 0.0), (rel(b), BLUE, "Option B (intégrée)", 0.27)):
        ax.bar(x + dx, vals, width=0.26, color=color, label=label)
    ax.axhline(0, color=INK, lw=0.8)
    n_same = sum(float(r["option_a_volume_change_%"]) == float(r["option_b_volume_change_%"]) for r in comp)
    ax.axvline(n_same - 0.5, color=MUTED, lw=0.8, ls=":")
    ax.text(n_same / 2 - 0.5, 10.5, "A = B", ha="center", fontsize=8, color=INK)
    ax.text(n_same + (len(names) - n_same) / 2 - 0.5, 10.5, "B refuse le cap plan (garde-fou)", ha="center",
            fontsize=8, color=INK)
    ax.set_ylim(-4, 12)
    ax.set_xticks(x, names, fontsize=7.5)
    ax.set_ylabel("Écart à MeshFix (%)")
    ax.legend(loc="lower left", fontsize=7.5, ncol=3, bbox_to_anchor=(0, -0.42))
    ax.grid(axis="x", visible=False)
    fig.savefig(FIGURES / "options_a_b.png")
    plt.close(fig)


def fig_curved_caps(rows: list[dict]) -> None:
    """Number of epochs with a curved cap at each stage of the fold straightening."""
    labels = ["Sans démêlage\n(24 oct.)", "Plis ≤ 20 sommets\n(26 oct.)", "Option B\n(4 nov.)"]
    values = [sum(r["curved_caps_2026_10_24"] > 0 for r in rows), 12, sum(r["curved_caps"] > 0 for r in rows)]
    fig, ax = plt.subplots(figsize=(4.4, 2.5))
    ax.bar(range(3), values, color=[MUTED, BLUE, BLUE], width=0.6)
    for i, v in enumerate(values):
        ax.text(i, v + 0.8, str(v), ha="center", fontsize=9, color=INK)
    ax.set_xticks(range(3), labels, fontsize=7.5)
    ax.set_ylabel("Époques avec un cap courbe")
    ax.set_ylim(0, max(values) * 1.18)
    ax.grid(axis="x", visible=False)
    fig.savefig(FIGURES / "caps_courbes.png")
    plt.close(fig)


def fig_untangle() -> None:
    """A projected loop with a micro-fold and a longer fold, before and after straightening."""
    t = np.linspace(0, 2 * np.pi, 48, endpoint=False)
    uv = np.c_[np.cos(t) * (1 + 0.08 * np.sin(5 * t)), 0.7 * np.sin(t)]
    folded = uv.copy()
    folded[[8, 9]] = folded[[9, 8]]                  # micro-fold of three vertices
    folded[26:34] = uv[26:34][::-1]                  # longer fold, 8 vertices
    fold_vertices = [8, 9, *range(26, 34)]
    straight = untangle_projected_loop(folded)
    fig, axes = plt.subplots(1, 2, figsize=(7.0, 2.7))
    for ax, loop, title in ((axes[0], folded, "a  Boucle projetée : elle se recoupe"),
                            (axes[1], straight, "b  Après untangle_projected_loop")):
        closed = np.vstack([loop, loop[:1]])
        ax.add_patch(Polygon(loop, closed=True, facecolor="#dbe7f5", edgecolor="none"))
        ax.plot(closed[:, 0], closed[:, 1], color=BLUE, lw=1)
        ax.scatter(loop[:, 0], loop[:, 1], s=3, color=BLUE)
        ax.scatter(loop[fold_vertices, 0], loop[fold_vertices, 1], s=10, color=RED, zorder=3)
        ax.set_title(title, loc="left", fontsize=9, color=INK)
        ax.set_aspect("equal")
        ax.axis("off")
    for (cx, cy), text in (((uv[8:10, 0].mean(), uv[8:10, 1].mean()), "micro-pli\n(3 sommets)"),
                           ((uv[26:34, 0].mean(), uv[26:34, 1].mean()), "pli de\n8 sommets")):
        axes[0].annotate(text, (cx, cy), xytext=(cx + 0.55 * np.sign(cx), cy + 0.12 * np.sign(cy)), fontsize=7.5,
                         color=RED, ha="left" if cx > 0 else "right", va="center",
                         arrowprops={"arrowstyle": "-", "color": RED, "lw": 0.7})
    fig.savefig(FIGURES / "demelage_plis.png")
    plt.close(fig)


def fig_side_band() -> None:
    """The two triangles of a quad of the side band: wrong and corrected winding."""
    a, b, ap, bp = np.array([0, 0]), np.array([2, 0]), np.array([0, 1.3]), np.array([2, 1.3])
    fig, axes = plt.subplots(1, 2, figsize=(6.4, 2.4))
    cases = ((axes[0], [(a, b, ap), (ap, bp, b)], [BLUE, RED], "a  Code d'origine : [a, b, a'] et [a', b', b]"),
             (axes[1], [(a, b, ap), (ap, b, bp)], [BLUE, BLUE], "b  Corrigé : [a, b, a'] et [a', b, b']"))
    for ax, tris, colors, title in cases:
        for tri, color in zip(tris, colors, strict=True):
            tri = np.array(tri, dtype=float)
            centre = tri.mean(axis=0)
            ax.add_patch(Polygon(tri, closed=True, facecolor=color, alpha=0.12, edgecolor=MUTED, lw=0.8))
            for k in range(3):
                p, q = tri[k], tri[(k + 1) % 3]
                p2, q2 = p + 0.22 * (centre - p), q + 0.22 * (centre - q)
                ax.add_patch(FancyArrowPatch(p2, q2, arrowstyle="-|>", mutation_scale=9, color=color, lw=1))
            (ux, uy), (vx, vy) = tri[1] - tri[0], tri[2] - tri[0]
            sign = ux * vy - uy * vx
            ax.text(*centre, "↺" if sign > 0 else "↻", fontsize=15, ha="center", va="center", color=color)
        for p, name in ((a, "a"), (b, "b"), (ap, "a'"), (bp, "b'")):
            ax.text(p[0] + (-0.12 if p[0] == 0 else 0.12), p[1], name, ha="center", va="center", fontsize=9)
        ax.text(1, -0.35, "boucle du mesh (3D)", ha="center", fontsize=7.5, color=MUTED)
        ax.text(1, 1.62, "boucle projetée sur le plan", ha="center", fontsize=7.5, color=MUTED)
        ax.set_title(title, loc="left", fontsize=8.5, color=INK)
        ax.set_xlim(-0.4, 2.4)
        ax.set_ylim(-0.5, 1.85)
        ax.set_aspect("equal")
        ax.axis("off")
    fig.savefig(FIGURES / "bande_laterale.png")
    plt.close(fig)


def write_volume_table(rows: list[dict]) -> None:
    """LaTeX rows of the appendix table: one line per epoch (``report/tables/volumes.tex``)."""
    lines = []
    for r in sorted(rows, key=lambda r: (r["specimen"], r["epoch"])):
        fan = (r["volume_cm3"] - r["fan_reference_cm3"]) / r["fan_reference_cm3"] * 100
        mf = (r["volume_cm3"] - r["meshfix_cm3"]) / r["meshfix_cm3"] * 100
        signed = [f"{d:+.2f}".replace("-", "$-$") if abs(d) >= 0.005 else "0.00" for d in (fan, mf)]
        lines.append(f"{r['specimen']} & {r['epoch']} & {r['volume_cm3']:.1f} & {r['curved_caps']} & "
                     f"{r['curved_caps_2026_10_24']} & {signed[0]} & {signed[1]} & {r['seconds']} \\\\")
    (ROOT / "report" / "tables").mkdir(exist_ok=True)
    (ROOT / "report" / "tables" / "volumes.tex").write_text("\n".join(lines).replace(".", "{,}") + "\n",
                                                          encoding="utf-8")


def main() -> None:
    """Write every figure of the report."""
    FIGURES.mkdir(parents=True, exist_ok=True)
    rows = read_volumes()
    write_volume_table(rows)
    fig_history()
    fig_volumes(rows)
    fig_uncertainty(rows)
    fig_options(rows)
    fig_curved_caps(rows)
    fig_untangle()
    fig_side_band()
    print(f"Figures written to {FIGURES}")


if __name__ == "__main__":
    main()
