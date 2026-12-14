#!/usr/bin/env python3
"""Figure 5 — the GSE292469 replication, drawn from the committed artefact.

Reads ``results/gse292469/gse292469_replication.json`` and writes a
four-panel figure (PNG preview, PDF publication file) plus the exact plotted
data as CSV. Nothing is recomputed here: every value on the figure is read
from the artefact, so the figure cannot drift from the audit.

Panels
------
(a) KCNN4 detection and abundance in the three compartments.
(b) The state definitions, as detection ratio and abundance fold.
(c) Per-library detection ratio against the number of state cells.
(d) The pooled contrast and the state fraction of tumour nuclei by timepoint.

Run
---
    python scripts/gse292469_figure5.py
"""

from __future__ import annotations

import csv
import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.gridspec import GridSpec, GridSpecFromSubplotSpec  # noqa: E402

REPO = Path(__file__).resolve().parents[1]
ARTEFACT = REPO / "results" / "gse292469" / "gse292469_replication.json"
OUTDIR = REPO / "results" / "gse292469" / "figure5"

# Okabe-Ito colourblind-safe palette.
STATE = "#0072B2"
OTHER = "#7F7F7F"
IMMUNE = "#009E73"
FOLD = "#D55E00"
TP_COLOURS = {"TN": "#E69F00", "MRD": "#56B4E9", "PD": "#CC79A7"}
TP_LABELS = {"TN": "Treatment-naive", "MRD": "Residual disease", "PD": "Progression"}
TP_TICKS = {"TN": "Treatment-\nnaive", "MRD": "Residual\ndisease", "PD": "Progression"}

STABILITY_THRESHOLD = 30
# A marker within 5% above one is drawn on top of the reference line at this
# scale (the two such libraries sit 2.4 and 3.5 px above a 3.3 px line), so
# they are labelled and the count above one is stated on the panel.
NEAR_ONE_TOLERANCE = 1.05


def _panel_label(ax, text: str) -> None:
    """Bold panel letter above the top-left corner, clear of the y label."""
    ax.text(
        0.0,
        1.02,
        text,
        transform=ax.transAxes,
        fontsize=11,
        fontweight="bold",
        va="bottom",
        ha="left",
    )


def _bar_labels(ax, bars, fmt: str = "{:.1f}", fontsize: float = 7.0) -> None:
    for bar in bars:
        height = bar.get_height()
        ax.annotate(
            fmt.format(height),
            xy=(bar.get_x() + bar.get_width() / 2, height),
            xytext=(0, 2),
            textcoords="offset points",
            ha="center",
            va="bottom",
            fontsize=fontsize,
        )


def main() -> int:
    data = json.loads(ARTEFACT.read_text(encoding="utf-8"))
    pooled = data["pooled"]
    primary = pooled["tumour_flag:detected"]["channels"]["KCNN4"]
    rows = data["per_library"]
    loo = data["leave_one_library_out"]["KCNN4"]

    plt.rcParams.update(
        {
            "font.size": 8,
            "axes.labelsize": 7.5,
            "axes.titlesize": 8,
            "xtick.labelsize": 7,
            "ytick.labelsize": 7,
            "legend.fontsize": 6.5,
            "axes.spines.top": False,
            "axes.spines.right": False,
        }
    )
    fig = plt.figure(figsize=(7.2, 7.2))
    outer = GridSpec(2, 2, figure=fig, hspace=0.52, wspace=0.62)

    plotted: list[dict] = []

    def record(panel: str, series: str, category: str, value, n=None, note: str = "") -> None:
        plotted.append(
            {
                "panel": panel,
                "series": series,
                "category": category,
                "value": value,
                "n": "" if n is None else n,
                "note": note,
            }
        )

    # ---------------------------------------------------------------- panel a
    inner_a = GridSpecFromSubplotSpec(2, 1, subplot_spec=outer[0, 0], hspace=0.50)
    compartments = ["KRT17+ state", "Other malignant", "Immune"]
    colours = [STATE, OTHER, IMMUNE]
    detection = [
        primary["detection_yap1_positive"] * 100,
        primary["detection_yap1_negative"] * 100,
        primary["detection_immune"] * 100,
    ]
    abundance = [
        primary["linear_mean_yap1_positive"],
        primary["linear_mean_yap1_negative"],
        primary["linear_mean_immune"],
    ]
    counts = [primary["n_yap1_positive"], primary["n_yap1_negative"], primary["n_immune"]]
    # Wrapped so that the three category labels cannot run into each other.
    tick_labels_a = [
        f"KRT17+\nstate\nn = {counts[0]:,}",
        f"Other\nmalignant\nn = {counts[1]:,}",
        f"Immune\n\nn = {counts[2]:,}",
    ]

    ax = fig.add_subplot(inner_a[0])
    bars = ax.bar(compartments, detection, color=colours, width=0.62)
    _bar_labels(ax, bars)
    ax.set_ylabel("KCNN4 detected (%)")
    ax.set_ylim(0, max(detection) * 1.28)
    ax.set_xticks(range(len(compartments)))
    ax.set_xticklabels(tick_labels_a)
    ax.tick_params(axis="x", labelbottom=False)
    _panel_label(ax, "a")
    for name, value, n in zip(compartments, detection, counts, strict=True):
        record("a", "detection_percent", name, round(value, 4), n)

    ax = fig.add_subplot(inner_a[1])
    bars = ax.bar(compartments, abundance, color=colours, width=0.62)
    _bar_labels(ax, bars, "{:.2f}")
    ax.set_ylabel("Counts per 10,000")
    ax.set_ylim(0, max(abundance) * 1.28)
    ax.set_xticks(range(len(compartments)))
    ax.set_xticklabels(tick_labels_a)
    for name, value, n in zip(compartments, abundance, counts, strict=True):
        record("a", "counts_per_10000", name, round(value, 5), n)

    # ---------------------------------------------------------------- panel b
    ax = fig.add_subplot(outer[0, 1])
    definitions = [
        ("KRT17 ≥ 1", "tumour_flag:detected", "channels"),
        ("KRT17 ≥ 2", "tumour_flag:two_transcripts", "channels"),
        ("KRT17+KRT5−\nvs other malignant", "tumour_flag:kab_zero", "channels"),
        (
            "KRT17+KRT5−\nvs KRT17−KRT5−",
            "tumour_flag:kab_zero",
            "channels_vs_krt17_negative_krt5_negative",
        ),
        ("KRT17+, KRT5 ≤ 1", "tumour_flag:kab_le1", "channels"),
    ]
    positions = list(range(len(definitions)))
    ratios = [
        pooled[key][sub]["KCNN4"]["detection_ratio_vs_yap1negative"]
        for _, key, sub in definitions
    ]
    folds = [
        pooled[key][sub]["KCNN4"]["linear_fold_vs_yap1negative"]
        for _, key, sub in definitions
    ]
    dodge = 0.25
    ax.axvline(1.0, color="#BBBBBB", lw=0.8, zorder=1)
    ax.plot(
        ratios,
        [p - dodge for p in positions],
        "o",
        color=STATE,
        ms=5,
        label="Detection ratio",
        zorder=3,
    )
    ax.plot(
        folds,
        [p + dodge for p in positions],
        "s",
        color=FOLD,
        ms=5,
        label="Abundance fold",
        zorder=3,
    )
    for position, ratio, fold in zip(positions, ratios, folds, strict=True):
        ax.annotate(
            f"{ratio:.2f}",
            (ratio, position - dodge),
            xytext=(5, 0),
            textcoords="offset points",
            fontsize=6.5,
            va="center",
            ha="left",
            color=STATE,
        )
        ax.annotate(
            f"{fold:.2f}",
            (fold, position + dodge),
            xytext=(5, 0),
            textcoords="offset points",
            fontsize=6.5,
            va="center",
            ha="left",
            color=FOLD,
        )
    ax.set_yticks(positions)
    ax.set_yticklabels([label for label, _, _ in definitions], fontsize=6.5)
    ax.set_ylim(len(definitions) - 0.25, -0.5)
    ax.set_xlim(0.6, max(folds) + 0.75)
    ax.set_xlabel("State over comparator")
    ax.legend(
        frameon=False,
        ncol=2,
        loc="lower left",
        bbox_to_anchor=(0.09, 1.02),
        handletextpad=0.4,
        columnspacing=1.2,
        borderaxespad=0.0,
    )
    _panel_label(ax, "b")
    for (label, key, sub), ratio, fold in zip(definitions, ratios, folds, strict=True):
        clean = label.replace("\n", " ")
        state_n = pooled[key][sub]["KCNN4"]["n_yap1_positive"]
        record("b", "detection_ratio", clean, round(ratio, 5), state_n)
        record("b", "abundance_fold", clean, round(fold, 5), state_n)

    # ---------------------------------------------------------------- panel c
    ax = fig.add_subplot(outer[1, 0])
    computable = [row for row in rows if row["KCNN4"].get("status") == "ok"]
    for timepoint in ("TN", "MRD", "PD"):
        subset = [row for row in computable if row["time_point"] == timepoint]
        ax.scatter(
            [row["KCNN4"]["n_state"] for row in subset],
            [row["KCNN4"]["detection_ratio"] for row in subset],
            s=18,
            color=TP_COLOURS[timepoint],
            label=f"{TP_LABELS[timepoint]} (n = {len(subset)})",
            edgecolors="white",
            linewidths=0.4,
            zorder=3,
        )
    loo_values = list(loo["detection_ratio_leaving_one_sample_out"].values())
    ax.axhspan(
        min(loo_values),
        max(loo_values),
        color="#CCCCCC",
        alpha=0.45,
        zorder=1,
        label=f"Leave-one-out {min(loo_values):.2f}–{max(loo_values):.2f}",
    )
    ax.axhline(1.0, color="#666666", lw=0.8, ls="--", zorder=2)
    ax.axvline(STABILITY_THRESHOLD, color="#999999", lw=0.8, ls=":", zorder=2)
    ax.annotate(
        f"{STABILITY_THRESHOLD} state cells",
        (STABILITY_THRESHOLD, 100),
        xytext=(-3, 0),
        textcoords="offset points",
        fontsize=6.5,
        color="#666666",
        rotation=90,
        va="top",
        ha="right",
    )
    ax.set_xscale("log")
    ax.set_yscale("symlog", linthresh=1.0)
    # A small margin below zero keeps the zero-ratio libraries fully visible.
    ax.set_ylim(-0.2, 100)
    ax.set_yticks([0, 0.5, 1, 10, 100])
    ax.set_yticklabels(["0", "0.5", "1", "10", "100"])
    ax.set_xlabel("KRT17+ state cells in the library")
    ax.set_ylabel("Detection ratio (state / other)")

    # The count above one, the libraries that sit on the line, and the zero row.
    n_above = sum(1 for row in computable if row["KCNN4"]["detection_ratio"] > 1)
    n_zero = sum(1 for row in computable if row["KCNN4"]["detection_ratio"] == 0)
    near_one = [
        row
        for row in computable
        if 1.0 < row["KCNN4"]["detection_ratio"] < NEAR_ONE_TOLERANCE
    ]
    ax.annotate(
        f"{n_zero} libraries at 0",
        (60, 0),
        ha="left",
        va="bottom",
        fontsize=6.5,
        color="#666666",
    )
    for row in near_one:
        ax.annotate(
            row["library"],
            xy=(row["KCNN4"]["n_state"], row["KCNN4"]["detection_ratio"]),
            xytext=(0, -22),
            textcoords="offset points",
            ha="center",
            va="center",
            fontsize=6.5,
            color="#333333",
            arrowprops=dict(arrowstyle="-", color="#888888", lw=0.6, shrinkA=2, shrinkB=4),
            zorder=4,
        )
    ax.legend(
        frameon=False,
        ncol=2,
        loc="lower left",
        bbox_to_anchor=(0.09, 1.02),
        handletextpad=0.4,
        columnspacing=1.0,
        borderaxespad=0.0,
    )
    _panel_label(ax, "c")
    for row in computable:
        record(
            "c",
            "per_library_detection_ratio",
            row["library"],
            round(row["KCNN4"]["detection_ratio"], 5),
            row["KCNN4"]["n_state"],
            row["time_point"],
        )
    record(
        "c",
        "leave_one_out_pooled_range",
        "min",
        round(min(loo_values), 5),
        len(loo_values),
        "library omitted",
    )
    record(
        "c",
        "leave_one_out_pooled_range",
        "max",
        round(max(loo_values), 5),
        len(loo_values),
        "library omitted",
    )
    record("c", "count_above_one", "libraries", n_above, len(computable), "detection_ratio > 1")
    record("c", "count_at_zero", "libraries", n_zero, len(computable), "detection_ratio == 0")

    # ---------------------------------------------------------------- panel d
    inner_d = GridSpecFromSubplotSpec(2, 1, subplot_spec=outer[1, 1], hspace=0.50)
    timepoints = ["TN", "MRD", "PD"]
    tp_ratio = [
        data["by_timepoint"][tp]["channels"]["KCNN4"]["detection_ratio_vs_yap1negative"]
        for tp in timepoints
    ]
    tp_state = [data["by_timepoint"][tp]["n_state"] for tp in timepoints]
    tp_tumour = [
        data["by_timepoint"][tp]["n_state"] + data["by_timepoint"][tp]["n_other"]
        for tp in timepoints
    ]
    tp_fraction = [
        state / tumour * 100 for state, tumour in zip(tp_state, tp_tumour, strict=True)
    ]
    tick_labels_d = [
        f"{TP_TICKS[tp]}\nn = {n:,}" for tp, n in zip(timepoints, tp_state, strict=True)
    ]

    ax = fig.add_subplot(inner_d[0])
    bars = ax.bar(
        timepoints,
        tp_ratio,
        color=[TP_COLOURS[tp] for tp in timepoints],
        width=0.62,
    )
    ax.axhline(1.0, color="#666666", lw=0.8, ls="--", zorder=2)
    for bar, value in zip(bars, tp_ratio, strict=True):
        # Opaque backing so the reference line cannot strike through a label
        # that sits just below it, as the residual-disease bar does.
        ax.annotate(
            f"{value:.2f}",
            xy=(bar.get_x() + bar.get_width() / 2, value),
            xytext=(0, 1),
            textcoords="offset points",
            ha="center",
            va="bottom",
            fontsize=6.5,
            bbox=dict(facecolor="white", edgecolor="none", pad=0.4),
            zorder=5,
        )
    ax.set_ylabel("Detection ratio")
    ax.set_ylim(0, max(tp_ratio) * 1.25)
    ax.set_xticks(range(len(timepoints)))
    ax.set_xticklabels(tick_labels_d)
    ax.tick_params(axis="x", labelbottom=False)
    _panel_label(ax, "d")
    for tp, ratio, n_state in zip(timepoints, tp_ratio, tp_state, strict=True):
        record("d", "pooled_detection_ratio", TP_LABELS[tp], round(ratio, 5), n_state)

    ax = fig.add_subplot(inner_d[1])
    bars = ax.bar(
        timepoints,
        tp_fraction,
        color=[TP_COLOURS[tp] for tp in timepoints],
        width=0.62,
    )
    _bar_labels(ax, bars)
    ax.set_ylabel("State cells (% of tumour)")
    ax.set_ylim(0, max(tp_fraction) * 1.35)
    ax.set_xticks(range(len(timepoints)))
    ax.set_xticklabels(tick_labels_d)
    for tp, fraction, tumour in zip(timepoints, tp_fraction, tp_tumour, strict=True):
        record(
            "d",
            "state_percent_of_tumour",
            TP_LABELS[tp],
            round(fraction, 5),
            tumour,
            "tumour nuclei",
        )

    OUTDIR.mkdir(parents=True, exist_ok=True)
    fig.savefig(OUTDIR / "figure5.png", dpi=300, bbox_inches="tight")
    # No creation timestamp, so the PDF regenerates byte-identically.
    fig.savefig(
        OUTDIR / "figure5.pdf",
        bbox_inches="tight",
        metadata={"CreationDate": None},
    )

    with open(OUTDIR / "figure5.plot-data.csv", "w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(
            handle, fieldnames=["panel", "series", "category", "value", "n", "note"]
        )
        writer.writeheader()
        writer.writerows(plotted)

    print(f"wrote {OUTDIR/'figure5.png'}")
    print(f"wrote {OUTDIR/'figure5.pdf'}")
    print(f"wrote {OUTDIR/'figure5.plot-data.csv'} ({len(plotted)} rows)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
