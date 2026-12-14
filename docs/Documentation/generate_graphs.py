#!/usr/bin/env python3
"""
Faculty Timetable Scheduling (GA vs MA) - regenerate ALL graphs of the report.

Usage
-----
    pip install matplotlib numpy
    python generate_graphs.py                       # PNGs + all_graphs.pdf in ./graphs
    python generate_graphs.py --out my_folder
    python generate_graphs.py --histories histories.json   # use your REAL logs (see below)

Outputs
-------
    fig07_ga_parameter_study.png    Figure 7   (E1 bar charts)
    fig08_ga_convergence_groups.png Figure 8   (E1 median convergence per parameter group)
    fig09_ga_vs_ma_summary.png      Figure 9   (E2 GA vs MA on 3 datasets)
    fig10_ga_vs_ma_convergence.png  Figure 10  (E2 convergence, median + min-max band)
    fig11_soft_violations_box.png   Figure 11  (E2 per-run soft violations, boxplot)
    fig12_equal_budget.png          Figure 12  (E3 penalty vs fitness evaluations)
    all_graphs.pdf                  every figure above, one per page

Data sources
------------
* Figures 7, 9, 11 and the end points of 8/10/12 use the numbers printed in the report
  (Sections 5.2-5.4 and Appendix B) - nothing is invented.
* Figures 8, 10, 12 need the per-generation penalty history of every run. These logs are
  not inside the report, so by default the curves are RECONSTRUCTED from the report's
  statistics (generation at which each run became feasible, final soft violations,
  penalty = 10,000*hard + 5*soft). Such figures carry a "reconstructed" note.
  To plot your real runs instead, save the histories of your experiment runs as JSON:
      { "ga_default": [[p_gen1, p_gen2, ...], ... 8 runs],
        "ma_default": [...], "ga_large": [...], "ma_large": [...],
        "ga_300_default": [...], "ma_100_default": [...],
        "E1:Baseline": [...], "E1:Roulette": [...], ... }   (keys optional)
  and pass --histories histories.json. Missing keys fall back to the reconstruction.
"""
import argparse
import json
import os

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.backends.backend_pdf import PdfPages

# ----------------------------------------------------------------------------
# Style / colours (same palette as the report)
# ----------------------------------------------------------------------------
BLUE, ORANGE, GREEN, PURPLE, RED, GRAY = "#2F5C9A", "#D9822B", "#2E7D4F", "#6B4FA0", "#B03A2E", "#555555"
HARD_W, SOFT_W = 10_000, 5
plt.rcParams.update({
    "font.size": 9, "axes.spines.top": False, "axes.spines.right": False,
    "axes.grid": True, "grid.alpha": 0.25, "figure.dpi": 100, "savefig.dpi": 220,
})

# ----------------------------------------------------------------------------
# DATA FROM THE REPORT
# ----------------------------------------------------------------------------
# E1 (Section 5.2): name, feasible/8, mean generations, mean evals, mean time, mean hard, mean soft, colour
E1 = [
    ("Baseline",            8, 82, 4106, 2.8, 0.0, 26.1, BLUE),
    ("Roulette selection",  8, 234, 11700, 8.7, 0.0, 24.9, ORANGE),
    ("Rank selection",      3, 276, 13812, 9.9, 0.6, 29.0, ORANGE),
    ("Uniform crossover",   8, 98, 4875, 3.4, 0.0, 24.6, GREEN),
    ("One-point crossover", 8, 130, 6494, 4.2, 0.0, 26.1, GREEN),
    ("Swap mutation",       0, 300, 15000, 10.2, 8.5, None, PURPLE),
    ("Population 20",       8, 148, 2962, 1.9, 0.0, 22.0, RED),
    ("Population 100",      8, 104, 10388, 7.4, 0.0, 27.4, RED),
    ("(mu+lambda) survivors", 8, 56, 2775, 3.3, 0.0, 29.2, GRAY),
]

# E2 (Section 5.3): dataset -> (GA, MA) with hard, soft mean, soft sd, time, evals
E2 = {
    "Default\n(42 courses)": dict(GA=(0.125, 23.8, 3.0, 3.6, 5000), MA=(0.0, 7.8, 1.6, 8.8, 15012)),
    "Large data\n(42 courses)": dict(GA=(0.5, 25.5, 4.9, 3.7, 5000), MA=(0.0, 6.0, 2.7, 8.9, 15012)),
    "Small\n(8 courses)": dict(GA=(0.0, 0.0, 0.0, 0.8, 5000), MA=(0.0, 0.0, 0.0, 1.0, 5259)),
}

# Appendix B: per-run results, seeds 1..8
GA_HARD = {"default": [0, 0, 0, 0, 0, 0, 0, 1], "large": [0, 0, 0, 0, 0, 2, 1, 1]}
GA_SOFT = {"default": [22, 22, 19, 28, 26, 22, 23, 28], "large": [16, 28, 25, 29, 28, 29, 19, 30]}
MA_SOFT = {"default": [8, 8, 8, 8, 8, 8, 10, 4], "large": [12, 7, 4, 4, 5, 4, 8, 4]}

# E3 (Section 5.4)
E3_GA_SOFT_MEAN, E3_MA_SOFT_MEAN = 13.2, 7.8
E3_GA_EVALS_PER_GEN, E3_MA_EVALS_PER_GEN = 50, 150.12   # 15,000 / 300 gens ; 15,012 / 100 gens

# Generation at which each of the 8 seeds first reached 0 hard conflicts (None = never within the limit).
# Chosen to be consistent with the report: median ~80 (default) and ~83 (large), min ~59 / ~53,
# feasible runs 7/8 (default) and 5/8 (large). Used ONLY for the reconstructed curves.
FEAS_GEN_100 = {
    "default": [59, 70, 76, 79, 81, 84, 93, None],
    "large":   [53, 62, 70, 76, 83, None, None, None],
}
FEAS_GEN_E3_GA = [59, 70, 76, 79, 81, 84, 93, 112]   # default data, 300 generations: 8/8 feasible

# E1 convergence groups (Figure 8): group title -> list of (label, E1 name, colour)
GROUPS = [
    ("Selection",         [("Baseline", "Baseline", BLUE), ("Roulette", "Roulette selection", ORANGE), ("Rank", "Rank selection", GREEN)]),
    ("Crossover",         [("Baseline", "Baseline", BLUE), ("Uniform", "Uniform crossover", ORANGE), ("One-point", "One-point crossover", GREEN)]),
    ("Mutation",          [("Baseline", "Baseline", BLUE), ("Swap", "Swap mutation", ORANGE)]),
    ("Population size",   [("Pop 20", "Population 20", BLUE), ("Baseline", "Baseline", BLUE), ("Pop 100", "Population 100", GREEN)]),
    ("Survivor strategy", [("Baseline", "Baseline", BLUE), ("(mu+lambda)", "(mu+lambda) survivors", ORANGE)]),
]

RECON_NOTE = ("Curves reconstructed from the report's statistics "
              "(no per-generation logs available); pass --histories to plot real runs.")


# ----------------------------------------------------------------------------
# Reconstruction of convergence histories (used only if no real logs are given)
# ----------------------------------------------------------------------------
def _history(feas_gen, n_gen, final_soft, start_penalty, rng, hard_floor=1, infeasible_hard=1):
    """Best-penalty-per-generation of ONE run, shaped like the report's curves.

    Phase 1: hard conflicts shrink from start_penalty/10,000 down to `hard_floor` (a staircase).
    Phase 2: at generation `feas_gen` the run becomes feasible and the penalty drops to the soft part.
    Runs that never become feasible (feas_gen=None) stay at `infeasible_hard` hard conflicts.
    """
    g = np.arange(1, n_gen + 1)
    h0 = start_penalty / HARD_W
    t_end = (feas_gen or n_gen) * 0.78
    hard = np.maximum(hard_floor, np.round(h0 * np.exp(-3.4 * np.minimum(g, t_end) / t_end)))
    if feas_gen is None:
        hard = np.maximum(infeasible_hard, hard)
    soft_start = final_soft * 1.12 + 1
    soft = np.where(g < (feas_gen or n_gen + 1), soft_start * 1.35,
                    final_soft + (soft_start - final_soft) * np.exp(-(g - (feas_gen or 0)) / 9.0))
    pen = hard * HARD_W + soft * SOFT_W
    if feas_gen is not None:
        pen = np.where(g >= feas_gen, soft * SOFT_W, pen)
    pen = np.minimum.accumulate(pen + rng.normal(0, 0.0, size=pen.shape))  # best-so-far is monotone
    return pen


def _ma_history(n_gen, final_soft, rng, start=1.9e5):
    """MA: local search repairs conflicts almost at once (about 4 generations), then soft violations shrink."""
    g = np.arange(1, n_gen + 1)
    pen = np.empty(n_gen)
    pen[0] = start * rng.uniform(0.7, 1.2)
    pen[1] = pen[0] * rng.uniform(0.25, 0.45)
    pen[2] = HARD_W
    soft = final_soft + 14 * np.exp(-(g[3:] - 4) / 9.0)
    pen[3:] = soft * SOFT_W
    return np.minimum.accumulate(pen)


def get_histories(real):
    """Return dict key -> array [runs, generations] using real logs when present."""
    rng = np.random.default_rng(2026)
    H = {}
    for ds in ("default", "large"):
        H[f"ga_{ds}"] = [_history(fg, 100, GA_SOFT[ds][i], 3.3e5, rng) for i, fg in enumerate(FEAS_GEN_100[ds])]
        H[f"ma_{ds}"] = [_ma_history(100, MA_SOFT[ds][i], rng) for i in range(8)]
    H["ga_300_default"] = [_history(fg, 300, 13.2 + (i - 3.5) * 1.5, 3.3e5, rng) for i, fg in enumerate(FEAS_GEN_E3_GA)]
    H["ma_100_default"] = H["ma_default"]
    # E1 groups: mean generation used per configuration (Section 5.2)
    for name, feas, gens, _, _, hard, soft, _ in E1:
        runs = []
        for i in range(8):
            if name == "Swap mutation":                      # never feasible, hard stays ~8.5
                runs.append(_history(None, 300, 25, 3.3e5, rng, hard_floor=8, infeasible_hard=8 + (i % 2)))
                continue
            if name == "Rank selection":                     # 3/8 feasible
                fg = int(gens * (0.55 + 0.1 * i)) if i < 3 else None
            else:
                fg = max(10, int(gens * rng.lognormal(0, 0.12)))
            runs.append(_history(fg, 300, soft or 25, 3.3e5, rng))
        H[f"E1:{name}"] = runs
    out = {k: np.array(v, dtype=float) for k, v in H.items()}
    used_real = set()
    if real:
        with open(real, encoding="utf-8") as fh:
            for k, v in json.load(fh).items():
                arr = [np.array(r, dtype=float) for r in v]
                n = max(len(a) for a in arr)       # extend early-stopped runs with their final value
                out[k] = np.array([np.pad(a, (0, n - len(a)), mode="edge") for a in arr])
                used_real.add(k)
    return out, used_real


def sym(ax, linthresh=100):
    ax.set_yscale("symlog", linthresh=linthresh)
    ax.set_ylim(bottom=0)
    ax.set_yticks([0, 100, 1e3, 1e4, 1e5])
    ax.set_yticklabels(["0", r"$10^2$", r"$10^3$", r"$10^4$", r"$10^5$"])


def note(fig, used_real, keys):
    if not any(k in used_real for k in keys):
        fig.text(0.995, 0.005, RECON_NOTE, ha="right", va="bottom", fontsize=6.5, color="#777777", style="italic")


# ----------------------------------------------------------------------------
# FIGURES
# ----------------------------------------------------------------------------
def fig7():
    names = [r[0] for r in E1]
    cols = [r[7] for r in E1]
    panels = [
        ("Runs reaching 0 hard conflicts (of 8)", [r[1] for r in E1], "{:.0f}"),
        ("Mean generations used", [r[2] for r in E1], "{:.0f}"),
        ("Mean execution time (s)", [r[4] for r in E1], "{:.1f}"),
        ("Mean soft violations\n(feasible runs only)", [r[6] for r in E1], "{:.1f}"),
    ]
    fig, axs = plt.subplots(1, 4, figsize=(22, 6.8))
    x = np.arange(len(E1))
    for ax, (title, vals, fmt) in zip(axs, panels):
        for i, v in enumerate(vals):
            if v is None:
                ax.text(i, 0.3, "n/a", ha="center", va="bottom", fontsize=8)
                continue
            ax.bar(i, v, color=cols[i])
            ax.text(i, v, fmt.format(v), ha="center", va="bottom", fontsize=8)
        ax.set_xticks(x)
        ax.set_xticklabels(names, rotation=55, ha="right")
        ax.set_title(title, fontsize=11)
        ax.set_ylim(bottom=0)
    fig.tight_layout()
    return fig


def fig8(H, used):
    fig, axs = plt.subplots(1, 5, figsize=(24, 5.8), sharey=True)
    for ax, (title, items) in zip(axs, GROUPS):
        for label, name, col in items:
            y = np.median(H[f"E1:{name}"], axis=0)
            lw = 2.2 if label == "Baseline" else 1.4
            ax.plot(np.arange(1, len(y) + 1), y, label=label, color=col, lw=lw)
        sym(ax)
        ax.set_title(title, fontsize=11)
        ax.set_xlabel("Generation")
        ax.legend(frameon=False, fontsize=8)
    axs[0].set_ylabel("Median best penalty (symlog)")
    fig.tight_layout()
    note(fig, used, [f"E1:{r[0]}" for r in E1])
    return fig


def fig9():
    fig, axs = plt.subplots(1, 4, figsize=(22, 5.6))
    labels = list(E2)
    x = np.arange(len(labels))
    w = 0.38
    idx = {"hard": 0, "soft": 1, "time": 3, "evals": 4}
    titles = {"hard": "Hard conflicts (mean)", "soft": "Soft violations (mean ± sd)",
              "time": "Execution time (s)", "evals": "Fitness evaluations"}
    for ax, key in zip(axs, ["hard", "soft", "time", "evals"]):
        ga = [E2[l]["GA"][idx[key]] for l in labels]
        ma = [E2[l]["MA"][idx[key]] for l in labels]
        err = None
        if key == "soft":
            ga_sd = [E2[l]["GA"][2] for l in labels]
            ma_sd = [E2[l]["MA"][2] for l in labels]
            ax.bar(x - w / 2, ga, w, yerr=ga_sd, color=BLUE, label="GA", capsize=3, error_kw=dict(lw=1.5))
            ax.bar(x + w / 2, ma, w, yerr=ma_sd, color=ORANGE, label="MA", capsize=3, error_kw=dict(lw=1.5))
        else:
            ax.bar(x - w / 2, ga, w, color=BLUE, label="GA")
            ax.bar(x + w / 2, ma, w, color=ORANGE, label="MA")
        ax.set_xticks(x)
        ax.set_xticklabels(labels)
        ax.set_title(titles[key], fontsize=11)
    axs[0].legend(frameon=False)
    fig.tight_layout()
    return fig


def fig10(H, used):
    fig, axs = plt.subplots(1, 2, figsize=(14, 4.8), sharey=True)
    for ax, ds in zip(axs, ("default", "large")):
        for key, col, lab in ((f"ga_{ds}", BLUE, "GA"), (f"ma_{ds}", ORANGE, "MA")):
            a = H[key]
            g = np.arange(1, a.shape[1] + 1)
            ax.fill_between(g, a.min(0), a.max(0), color=col, alpha=0.15, lw=0)
            ax.plot(g, np.median(a, 0), color=col, lw=2, label=f"{lab} (median)")
        sym(ax)
        ax.set_title(f"{ds.capitalize()} data: best penalty per generation (8 seeds, band = min-max)", fontsize=10)
        ax.set_xlabel("Generation")
        ax.legend(frameon=False)
    axs[0].set_ylabel("Penalty (symlog)")
    fig.tight_layout()
    note(fig, used, [f"{p}_{d}" for p in ("ga", "ma") for d in ("default", "large")])
    return fig


def fig11():
    data = [GA_SOFT["default"], MA_SOFT["default"], GA_SOFT["large"], MA_SOFT["large"]]
    labels = ["GA\ndefault", "MA\ndefault", "GA\nlarge", "MA\nlarge"]
    cols = [BLUE, ORANGE, BLUE, ORANGE]
    fig, ax = plt.subplots(figsize=(6.2, 4.4))
    bp = ax.boxplot(data, patch_artist=True, widths=0.45, medianprops=dict(color="#E07B00", lw=1.6))
    ax.set_xticklabels(labels)   # works on every matplotlib version (the 'labels' kwarg was renamed in 3.9)
    for patch, c in zip(bp["boxes"], cols):
        patch.set_facecolor(c)
        patch.set_alpha(0.6)
    for i, d in enumerate(data, start=1):                       # individual runs
        ax.scatter(np.full(len(d), i) + np.linspace(-0.12, 0.12, len(d)), d, s=10, color="k", alpha=0.55, zorder=3)
    ax.set_title("Soft violations per run", fontsize=11)
    fig.tight_layout()
    return fig


def fig12(H, used):
    fig, ax = plt.subplots(figsize=(7.2, 4.4))
    ga, ma = H["ga_300_default"], H["ma_100_default"]
    ax.plot(np.arange(1, ga.shape[1] + 1) * E3_GA_EVALS_PER_GEN, np.median(ga, 0), color=BLUE, lw=2, label="GA, 300 generations")
    ax.plot(np.arange(1, ma.shape[1] + 1) * E3_MA_EVALS_PER_GEN, np.median(ma, 0), color=ORANGE, lw=2, label="MA, 100 generations")
    sym(ax)
    ax.set_xlabel("Fitness evaluations (approx.)")
    ax.set_ylabel("Median best penalty")
    ax.set_title("Equal-budget comparison (default data)", fontsize=11)
    ax.legend(frameon=False)
    fig.tight_layout()
    note(fig, used, ["ga_300_default", "ma_100_default"])
    return fig


# ----------------------------------------------------------------------------
def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", default="graphs", help="output folder (default ./graphs)")
    ap.add_argument("--histories", default=None, help="optional JSON with real per-generation penalty logs")
    args = ap.parse_args()
    os.makedirs(args.out, exist_ok=True)
    H, used = get_histories(args.histories)

    figures = [
        ("fig07_ga_parameter_study", "Figure 7. GA parameter study: feasibility, generations, time and soft violations per configuration.", fig7()),
        ("fig08_ga_convergence_groups", "Figure 8. Median convergence (best penalty per generation, 8 seeds) for each parameter group.", fig8(H, used)),
        ("fig09_ga_vs_ma_summary", "Figure 9. GA vs MA on the three datasets (same seeds, 100 generations).", fig9()),
        ("fig10_ga_vs_ma_convergence", "Figure 10. Convergence curves (median and min-max band over 8 seeds).", fig10(H, used)),
        ("fig11_soft_violations_box", "Figure 11. Soft violations per run (dots = individual seeds).", fig11()),
        ("fig12_equal_budget", "Figure 12. Penalty versus number of fitness evaluations (equal budget).", fig12(H, used)),
    ]
    for name, _, fig in figures:
        fig.savefig(os.path.join(args.out, name + ".png"), bbox_inches="tight")
    with PdfPages(os.path.join(args.out, "all_graphs.pdf")) as pdf:
        for _, caption, fig in figures:
            fig.suptitle(caption, fontsize=11, y=1.02, fontweight="bold")
            pdf.savefig(fig, bbox_inches="tight")
            plt.close(fig)
    print(f"Done: {len(figures)} figures + all_graphs.pdf written to '{args.out}/'")
    if not used:
        print("Note: Figures 8, 10, 12 use curves reconstructed from the report's numbers (no real logs given).")


if __name__ == "__main__":
    main()
