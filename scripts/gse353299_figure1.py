#!/usr/bin/env python3
"""Figure 1 — KCNN4 in the KRT17+ persister state of EGFR-mutant lung adenocarcinoma.

Reads the two committed artefacts

    results/gse353299/state_expression.json
    results/gse353299_kab/state_expression_kab.json

and writes a six-panel figure (PNG preview, PDF publication file) plus the exact
plotted data as CSV. Nothing is recomputed here: every value on the figure is
read from the artefacts, so the figure cannot drift from the audit. The only
arithmetic is display scaling (proportions x 100 for per cent) and counts of
the artefact's own entries.

Panels
------
(a) Cohort composition, by compartment and by timepoint.
(b) The state call under four definitions and its basaloid validation.
(c) Channel screen: detection of the seven candidates in three compartments.
(d) Consistency: per-library detection ratio and leave-one-library-out range.
(e) Controls: detection of ACTB, EPCAM, KRT8 and PTPRC in the tumour compartments.
(f) Per-library KRT17+ fraction of malignant cells by timepoint.

Run
---
    python scripts/gse353299_figure1.py
"""

from __future__ import annotations

import csv
import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.gridspec import GridSpec, GridSpecFromSubplotSpec  # noqa: E402
from matplotlib.legend_handler import HandlerBase  # noqa: E402
from matplotlib.lines import Line2D  # noqa: E402
from matplotlib.patches import Patch  # noqa: E402

REPO = Path(__file__).resolve().parents[1]
ARTEFACT = REPO / "results" / "gse353299" / "state_expression.json"
ARTEFACT_KAB = REPO / "results" / "gse353299_kab" / "state_expression_kab.json"
OUTDIR = REPO / "results" / "figures" / "figure1"

# Okabe-Ito colourblind-safe palette.
STATE = "#0072B2"
OTHER = "#7F7F7F"
IMMUNE = "#009E73"
SECOND = "#D55E00"
TP_COLOURS = {
    "treatment_naive": "#E69F00",
    "osi_mrd": "#56B4E9",
    "osi_progression": "#CC79A7",
    "progression": SECOND,
}
TP_LABELS = {
    "treatment_naive": "Treatment-naive",
    "osi_mrd": "Osimertinib MRD",
    "osi_progression": "Osimertinib progression",
    "progression": "Progression",
}
TP_TICKS = {
    "treatment_naive": "Treatment-\nnaive",
    "osi_mrd": "Osimertinib\nMRD",
    "osi_progression": "Osimertinib\nprogression",
    "progression": "Progression",
}
TP_ORDER = ["treatment_naive", "osi_mrd", "osi_progression", "progression"]

COMPARTMENT_LABELS = {
    "malignant": "Malignant",
    "t_nk": "T and NK cells",
    "b_plasma": "B and plasma cells",
    "myeloid": "Myeloid",
    "fibroblast": "Fibroblast",
    "endothelial": "Endothelial",
    "unassigned": "Unassigned",
}
COMPARTMENT_GROUP = {
    "malignant": "Malignant",
    "t_nk": "Immune",
    "b_plasma": "Immune",
    "myeloid": "Immune",
    "fibroblast": "Other",
    "endothelial": "Other",
    "unassigned": "Other",
}

WHITE_BOX = dict(facecolor="white", edgecolor="none", pad=0.2)


class TimepointKey:
    """Legend handle: one marker per timepoint colour, in axis order.

    The per-library markers in panels (d) and (f) are coloured by timepoint,
    so a single grey marker in the legend would misdescribe them.
    """

    def __init__(self, label: str, markersize: float = 4.0) -> None:
        self.label = label
        self.colours = [TP_COLOURS[tp] for tp in TP_ORDER]
        self.markersize = markersize

    def get_label(self) -> str:
        return self.label


class HandlerTimepointKey(HandlerBase):
    """Draw the key as evenly spaced markers inside the legend handle box."""

    def create_artists(
        self, legend, orig_handle, xdescent, ydescent, width, height, fontsize, trans
    ):
        count = len(orig_handle.colours)
        pitch = width / count
        size = min(orig_handle.markersize, pitch)
        artists = []
        for index, colour in enumerate(orig_handle.colours):
            artists.append(
                Line2D(
                    [xdescent + pitch * (index + 0.5)],
                    [ydescent + height / 2],
                    marker="o",
                    linestyle="none",
                    markersize=size,
                    color=colour,
                    markerfacecolor=colour,
                    markeredgecolor="white",
                    markeredgewidth=0.4,
                    transform=trans,
                )
            )
        return artists


TIMEPOINT_KEY_HANDLER = {TimepointKey: HandlerTimepointKey()}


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


def _bar_labels_right(ax, bars, fmt: str = "{:.1f}", fontsize: float = 7.0) -> None:
    """Value at the top-right corner of each bar, so neighbours cannot collide."""
    for bar in bars:
        height = bar.get_height()
        ax.annotate(
            fmt.format(height),
            xy=(bar.get_x() + bar.get_width(), height),
            xytext=(2, 0),
            textcoords="offset points",
            ha="left",
            va="center",
            fontsize=fontsize,
        )


def _detection_label(value_percent: float) -> str:
    """One decimal above 1%, two decimals above 0.1%, three below."""
    if value_percent >= 1:
        return f"{value_percent:.1f}"
    if value_percent >= 0.1:
        return f"{value_percent:.2f}"
    return f"{value_percent:.3f}"


def _jitter(count: int, span: float = 0.30) -> list[float]:
    """Deterministic horizontal offsets, so the figure regenerates identically."""
    if count <= 1:
        return [0.0]
    step = span / (count - 1)
    return [-span / 2 + i * step for i in range(count)]


def _libraries(n: int) -> str:
    return f"{n} librar{'y' if n == 1 else 'ies'}"


def main() -> int:
    data = json.loads(ARTEFACT.read_text(encoding="utf-8"))
    kab = json.loads(ARTEFACT_KAB.read_text(encoding="utf-8"))

    cells = data["cells"]
    n_qc = cells["n_qc_passed"]
    cell_type_counts = cells["cell_type_counts"]
    per_sample = data["per_sample"]
    per_patient = data["per_patient"]
    per_timepoint = {entry["treatment"]: entry for entry in data["per_timepoint"]}
    sweep = {entry["definition"]: entry for entry in data["state_definition_sweep"]}
    controls = {entry["gene"]: entry for entry in data["controls"]}
    loo = data["leave_one_sample_out"]["KCNN4"]
    kab_defs = {entry["definition"]: entry for entry in kab["definitions"]}
    n_libraries = len(per_sample)

    primary = sweep["detected"]
    channels = {entry["gene"]: entry for entry in primary["channels"]}
    n_state = primary["n_state_positive"]
    n_other = primary["n_state_negative"]
    n_immune = channels["KCNN4"]["n_immune"]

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
    fig = plt.figure(figsize=(7.2, 9.2))
    master = GridSpec(
        4,
        1,
        figure=fig,
        height_ratios=[1.05, 2.45, 1.40, 0.95],
        hspace=0.60,
        left=0.14,
        right=0.99,
        top=0.972,
        bottom=0.06,
    )
    row_a = GridSpecFromSubplotSpec(
        1, 2, subplot_spec=master[0], width_ratios=[1.0, 1.0], wspace=0.46
    )
    row_bc = GridSpecFromSubplotSpec(
        1, 2, subplot_spec=master[1], width_ratios=[1.0, 1.0], wspace=0.42
    )
    row_de = GridSpecFromSubplotSpec(
        1, 2, subplot_spec=master[2], width_ratios=[1.42, 0.68], wspace=0.42
    )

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
    ordered = sorted(cell_type_counts.items(), key=lambda item: item[1], reverse=True)
    names = [COMPARTMENT_LABELS[key] for key, _ in ordered]
    values = [value for _, value in ordered]
    colours = [
        {"Malignant": STATE, "Immune": IMMUNE, "Other": OTHER}[COMPARTMENT_GROUP[key]]
        for key, _ in ordered
    ]
    positions = list(range(len(ordered)))

    ax = fig.add_subplot(row_a[0, 0])
    bars = ax.barh(positions, values, color=colours, height=0.66)
    ax.invert_yaxis()
    for bar, value in zip(bars, values, strict=True):
        ax.annotate(
            f"{value:,}",
            xy=(bar.get_width(), bar.get_y() + bar.get_height() / 2),
            xytext=(3, 0),
            textcoords="offset points",
            ha="left",
            va="center",
            fontsize=7,
        )
    ax.set_yticks(positions)
    ax.set_yticklabels(names, fontsize=6.5)
    ax.set_xlabel(f"Cells (QC-passed); {n_qc:,} cells from {n_libraries} libraries")
    ax.set_xlim(0, max(values) * 1.30)
    ax.legend(
        handles=[
            Patch(facecolor=STATE, label="Malignant"),
            Patch(facecolor=IMMUNE, label="Immune"),
            Patch(facecolor=OTHER, label="Other"),
        ],
        loc="lower left",
        bbox_to_anchor=(0.10, 1.02),
        ncol=3,
        frameon=False,
        handlelength=1.1,
        handletextpad=0.4,
        columnspacing=1.0,
        borderaxespad=0.0,
    )
    _panel_label(ax, "a")
    for (key, value), name in zip(ordered, names, strict=True):
        record("a", "cell_count_by_compartment", name, value, value, COMPARTMENT_GROUP[key])

    ax = fig.add_subplot(row_a[0, 1])
    tp_cells = [per_timepoint[tp]["n_cells"] for tp in TP_ORDER]
    tp_malignant = [per_timepoint[tp]["n_malignant"] for tp in TP_ORDER]
    tp_libraries = [per_timepoint[tp]["n_libraries"] for tp in TP_ORDER]
    positions = list(range(len(TP_ORDER)))
    bars = ax.barh(
        positions,
        tp_cells,
        color=[TP_COLOURS[tp] for tp in TP_ORDER],
        height=0.62,
    )
    ax.invert_yaxis()
    for bar, total, malignant in zip(bars, tp_cells, tp_malignant, strict=True):
        ax.annotate(
            f"{total:,}\n({malignant:,} malignant)",
            xy=(bar.get_width(), bar.get_y() + bar.get_height() / 2),
            xytext=(4, 0),
            textcoords="offset points",
            ha="left",
            va="center",
            fontsize=6.5,
            linespacing=1.25,
        )
    ax.set_yticks(positions)
    ax.set_yticklabels(
        [
            f"{TP_LABELS[tp]}\n({_libraries(n)})"
            for tp, n in zip(TP_ORDER, tp_libraries, strict=True)
        ],
        fontsize=6.5,
        linespacing=1.35,
    )
    ax.set_xlabel("Cells (QC-passed)")
    ax.set_xlim(0, max(tp_cells) * 1.46)
    ax.set_xticks([0, 10000, 20000, 30000, 40000, 50000, 60000])
    for tp, total, malignant, n_lib in zip(
        TP_ORDER, tp_cells, tp_malignant, tp_libraries, strict=True
    ):
        record("a", "cells_by_timepoint", TP_LABELS[tp], total, n_lib, "all QC-passed cells")
        record("a", "malignant_cells_by_timepoint", TP_LABELS[tp], malignant, n_lib)

    # ---------------------------------------------------------------- panel b
    kab_gate = kab_defs["kab"]
    definitions = [
        ("KRT17 ≥ 1\ntranscript", "detected"),
        ("KRT17 ≥ 2\ntranscripts", "two_transcripts"),
        ("KRT17\ntop decile", "top_decile"),
        ("KRT17+KRT5−\nsource gate", "kab_gate"),
    ]
    state_means = []
    other_means = []
    state_ns = []
    other_ns = []
    for _, source in definitions:
        if source == "kab_gate":
            validation = kab_gate["state_validation_all_basaloid"]
            state_means.append(validation["mean_state_positive"])
            other_means.append(validation["mean_state_negative"])
            state_ns.append(kab_gate["n_state_positive"])
            other_ns.append(kab_gate["n_state_negative"])
        else:
            validation = sweep[source]["state_validation"]
            state_means.append(validation["basaloid_programme_mean_state_positive"])
            other_means.append(validation["basaloid_programme_mean_state_negative"])
            state_ns.append(sweep[source]["n_state_positive"])
            other_ns.append(sweep[source]["n_state_negative"])

    ax = fig.add_subplot(row_bc[0, 0])
    positions = list(range(len(definitions)))
    width = 0.26
    state_bars = ax.bar(
        [p - width / 2 - 0.015 for p in positions],
        state_means,
        width=width,
        color=STATE,
        label="State cells",
    )
    other_bars = ax.bar(
        [p + width / 2 + 0.015 for p in positions],
        other_means,
        width=width,
        color=OTHER,
        label="Other malignant cells",
    )
    for bar, value, n_cells in zip(state_bars, state_means, state_ns, strict=True):
        ax.annotate(
            f"{value:.3f}\nn = {n_cells:,}",
            xy=(bar.get_x() + bar.get_width() / 2, value),
            xytext=(0, 2),
            textcoords="offset points",
            ha="center",
            va="bottom",
            fontsize=5.5,
            linespacing=1.3,
        )
    _bar_labels_right(ax, other_bars, "{:.3f}", fontsize=5.5)
    ex_krt5 = kab_gate["state_validation_ex_krt5"]
    ax.annotate(
        "ex-KRT5:\n{:.3f} (state)\nvs {:.3f} (other)".format(
            ex_krt5["mean_state_positive"], ex_krt5["mean_state_negative"]
        ),
        xy=(positions[-1], 0.34),
        xytext=(positions[-1], 0.62),
        ha="center",
        va="bottom",
        fontsize=6,
        linespacing=1.35,
        arrowprops=dict(
            arrowstyle="-", color="#666666", lw=0.6, shrinkA=1, shrinkB=1
        ),
    )
    ax.set_xticks(positions)
    ax.set_xticklabels(
        [label for label, _ in definitions],
        fontsize=6.5,
        linespacing=1.35,
    )
    ax.set_ylabel("Mean log-normalised\nbasaloid programme")
    ax.set_ylim(0, max(state_means) * 1.45)
    ax.set_xlabel("State definition")
    ax.annotate(
        "programme: KRT5, KRT6A, KRT14, KRT15",
        xy=(0.02, 0.985),
        xycoords="axes fraction",
        ha="left",
        va="top",
        fontsize=6,
        color="#444444",
    )
    ax.legend(
        loc="lower left",
        bbox_to_anchor=(0.10, 1.02),
        ncol=2,
        frameon=False,
        handlelength=1.1,
        handletextpad=0.4,
        columnspacing=1.0,
        borderaxespad=0.0,
    )
    _panel_label(ax, "b")
    for (label, _), s_mean, o_mean, s_n, o_n in zip(
        definitions, state_means, other_means, state_ns, other_ns, strict=True
    ):
        clean = label.replace("\n", " ")
        record("b", "basaloid_programme_state", clean, round(s_mean, 6), s_n)
        record("b", "basaloid_programme_other_malignant", clean, round(o_mean, 6), o_n)
    record(
        "b",
        "basaloid_programme_state",
        "KRT17+KRT5− source gate (programme ex-KRT5)",
        round(ex_krt5["mean_state_positive"], 6),
        kab_gate["n_state_positive"],
        "programme ex-KRT5 (KRT6A, KRT14, KRT15)",
    )
    record(
        "b",
        "basaloid_programme_other_malignant",
        "KRT17+KRT5− source gate (programme ex-KRT5)",
        round(ex_krt5["mean_state_negative"], 6),
        kab_gate["n_state_negative"],
        "programme ex-KRT5 (KRT6A, KRT14, KRT15)",
    )

    # ---------------------------------------------------------------- panel c
    genes = [entry["gene"] for entry in primary["channels"]]
    ax = fig.add_subplot(row_bc[0, 1])
    series = [
        (f"State cells (n = {n_state:,})", STATE, "detection_yap1_positive", n_state),
        (f"Other malignant (n = {n_other:,})", OTHER, "detection_yap1_negative", n_other),
        (f"Immune (n = {n_immune:,})", IMMUNE, "detection_immune", n_immune),
    ]
    dodge = 0.32
    offsets = [-dodge, 0.0, dodge]
    positions = list(range(len(genes)))
    for (label, colour, key, _n_comp), offset in zip(series, offsets, strict=True):
        values = [channels[gene][key] * 100 for gene in genes]
        ys = [p + offset for p in positions]
        ax.barh(ys, values, height=0.26, color=colour, label=label)
        for y, value in zip(ys, values, strict=True):
            ax.annotate(
                _detection_label(value),
                xy=(value, y),
                xytext=(3, 0),
                textcoords="offset points",
                ha="left",
                va="center",
                fontsize=5.5,
                bbox=WHITE_BOX,
            )
    ax.set_yticks(positions)
    ax.set_yticklabels(genes)
    ax.invert_yaxis()
    ax.set_xlabel(
        "Cells detecting the gene (% of compartment)\n"
        "Mann-Whitney U (two-sided), BH-corrected"
    )
    ax.set_xlim(0, 62)
    ax.set_xticks([0, 10, 20, 30, 40, 50, 60])
    for gene, y in zip(genes, positions, strict=True):
        q_value = channels[gene]["mannwhitney_p_fdr"]
        q_text = f"{q_value:.1e}" if q_value < 0.01 else f"{q_value:.3g}"
        ax.annotate(
            q_text,
            xy=(54, y),
            ha="left",
            va="center",
            fontsize=6,
            color="#444444",
        )
    ax.annotate(
        "BH q",
        xy=(54, -0.66),
        ha="left",
        va="center",
        fontsize=6,
        color="#444444",
    )
    ax.legend(
        loc="lower left",
        bbox_to_anchor=(0.10, 1.02),
        ncol=1,
        frameon=False,
        handlelength=1.1,
        handletextpad=0.4,
        labelspacing=0.3,
        borderaxespad=0.0,
    )
    _panel_label(ax, "c")
    for gene in genes:
        for label, _, key, n_comp in series:
            record(
                "c",
                f"detection_percent_{key.split('detection_')[-1]}",
                gene,
                round(channels[gene][key] * 100, 6),
                n_comp,
                label,
            )
        record(
            "c",
            "bh_adjusted_p",
            gene,
            channels[gene]["mannwhitney_p_fdr"],
            n_state,
            "two-sided Mann-Whitney U, Benjamini-Hochberg",
        )

    # ---------------------------------------------------------------- panel d
    ax = fig.add_subplot(row_de[0, 0])
    loo_values = loo["detection_ratio_leaving_one_sample_out"]
    loo_min = loo["min_ratio"]
    loo_max = loo["max_ratio"]
    computable = [
        row
        for row in per_patient
        if row["channels"]["KCNN4"]["detection_ratio"] is not None
    ]
    undefined = [
        row["accession"]
        for row in per_patient
        if row["channels"]["KCNN4"]["detection_ratio"] is None
    ]
    # One slot per library, grouped by timepoint, so every library is visible.
    slot_x = {}
    group_span = {}
    cursor = 0.0
    for tp in TP_ORDER:
        rows = sorted(
            (row for row in per_patient if row["treatment"] == tp),
            key=lambda row: row["accession"],
        )
        group_span[tp] = []
        for row in rows:
            slot_x[row["accession"]] = cursor
            group_span[tp].append(cursor)
            cursor += 1.0
        cursor += 3.0
    ax.axhspan(loo_min, loo_max, color="#CCCCCC", alpha=0.55, zorder=1)
    ax.axhline(1.0, color="#666666", lw=0.8, ls="--", zorder=2)
    for tp in TP_ORDER:
        subset = [row for row in computable if row["treatment"] == tp]
        for row in subset:
            ratio = row["channels"]["KCNN4"]["detection_ratio"]
            ax.plot(
                slot_x[row["accession"]],
                ratio,
                "o",
                ms=4,
                color=TP_COLOURS[tp],
                markeredgecolor="white",
                markeredgewidth=0.4,
                zorder=3,
            )
        pooled = per_timepoint[tp]["channels"]["KCNN4"]["detection_ratio"]
        span = group_span[tp]
        ax.plot(
            [span[0] - 0.42, span[-1] + 0.42],
            [pooled, pooled],
            color="black",
            lw=1.8,
            zorder=4,
            solid_capstyle="butt",
        )
        ax.annotate(
            f"{pooled:.2f}",
            xy=((span[0] + span[-1]) / 2, pooled),
            xytext=(0, 7),
            textcoords="offset points",
            ha="center",
            va="bottom",
            fontsize=6.5,
            color="black",
            bbox=WHITE_BOX,
            zorder=5,
        )
    for row in computable:
        if row["channels"]["KCNN4"]["detection_ratio"] != 0:
            continue
        ax.annotate(
            f"{row['accession']}: ratio 0",
            xy=(slot_x[row["accession"]], 0.0),
            xytext=(-6, 14),
            textcoords="offset points",
            ha="right",
            va="bottom",
            fontsize=6,
            color="#444444",
            arrowprops=dict(
                arrowstyle="-", color="#888888", lw=0.6, shrinkA=1, shrinkB=3
            ),
        )
    ax.annotate(
        "not computable:\n" + ", ".join(undefined),
        xy=(0.0, 0.0),
        xycoords="axes fraction",
        xytext=(2, 3),
        textcoords="offset points",
        ha="left",
        va="bottom",
        fontsize=6,
        color="#444444",
        linespacing=1.35,
    )
    ax.set_yscale("symlog", linthresh=1.0)
    ax.set_ylim(-0.3, 60)
    ax.set_yticks([0, 1, 5, 20])
    ax.set_yticklabels(["0", "1", "5", "20"])
    ax.set_xlim(-1.5, cursor + 0.4)
    ax.set_xticks([(group_span[tp][0] + group_span[tp][-1]) / 2 for tp in TP_ORDER])
    ax.set_xticklabels([TP_TICKS[tp] for tp in TP_ORDER], fontsize=6, linespacing=1.35)
    ax.set_xlabel("Single-cell library, grouped by timepoint")
    ax.set_ylabel("KCNN4 detection ratio\n(state / other malignant)")
    ax.legend(
        handles=[
            TimepointKey(f"Per library (n = {len(computable)} computable)"),
            Line2D(
                [], [], color="black", linewidth=1.8, label="Pooled by timepoint",
            ),
            Patch(
                facecolor="#CCCCCC", alpha=0.55,
                label=f"Leave-one-out range {loo_min:.2f}–{loo_max:.2f} "
                f"({len(loo_values)} omissions)",
            ),
        ],
        handler_map=TIMEPOINT_KEY_HANDLER,
        loc="lower left",
        bbox_to_anchor=(0.06, 1.02),
        ncol=2,
        frameon=False,
        handlelength=2.5,
        handletextpad=0.4,
        columnspacing=0.8,
        borderaxespad=0.0,
    )
    _panel_label(ax, "d")
    for row in computable:
        record(
            "d",
            "per_library_detection_ratio",
            row["accession"],
            round(row["channels"]["KCNN4"]["detection_ratio"], 6),
            row["n_state_positive"],
            row["treatment"],
        )
    for name, value in (("min", loo_min), ("max", loo_max)):
        record(
            "d",
            "leave_one_out_pooled_detection_ratio",
            name,
            round(value, 6),
            len(loo_values),
            "library omitted",
        )
    for tp in TP_ORDER:
        record(
            "d",
            "pooled_detection_ratio_by_timepoint",
            TP_LABELS[tp],
            round(per_timepoint[tp]["channels"]["KCNN4"]["detection_ratio"], 6),
            per_timepoint[tp]["n_state_positive"],
        )

    # ---------------------------------------------------------------- panel e
    ax = fig.add_subplot(row_de[0, 1])
    control_genes = ["ACTB", "EPCAM", "KRT8", "PTPRC"]
    positions = list(range(len(control_genes)))
    dodge = 0.30
    state_bars = ax.barh(
        [p - dodge / 2 for p in positions],
        [controls[gene]["detection_yap1_positive"] * 100 for gene in control_genes],
        height=0.22,
        color=STATE,
        label="State cells",
    )
    other_bars = ax.barh(
        [p + dodge / 2 for p in positions],
        [controls[gene]["detection_yap1_negative"] * 100 for gene in control_genes],
        height=0.22,
        color=OTHER,
        label="Other malignant cells",
    )
    for bar in list(state_bars) + list(other_bars):
        ax.annotate(
            f"{bar.get_width():.1f}",
            xy=(bar.get_width(), bar.get_y() + bar.get_height() / 2),
            xytext=(3, 0),
            textcoords="offset points",
            ha="left",
            va="center",
            fontsize=6,
        )
    ax.set_yticks(positions)
    ax.set_yticklabels(control_genes)
    ax.invert_yaxis()
    ax.set_xlabel("Cells detecting the gene (%)")
    ax.set_xlim(0, 118)
    ax.set_xticks([0, 25, 50, 75, 100])
    ax.legend(
        loc="lower left",
        bbox_to_anchor=(0.10, 1.02),
        ncol=1,
        frameon=False,
        handlelength=1.1,
        handletextpad=0.4,
        labelspacing=0.3,
        borderaxespad=0.0,
    )
    _panel_label(ax, "e")
    for gene in control_genes:
        record(
            "e",
            "detection_percent_state",
            gene,
            round(controls[gene]["detection_yap1_positive"] * 100, 6),
            n_state,
            "State cells",
        )
        record(
            "e",
            "detection_percent_other_malignant",
            gene,
            round(controls[gene]["detection_yap1_negative"] * 100, 6),
            n_other,
            "Other malignant cells",
        )

    # ---------------------------------------------------------------- panel f
    ax = fig.add_subplot(master[3])
    positions = list(range(len(TP_ORDER)))
    per_library = []
    for tp in TP_ORDER:
        rows = [
            row
            for row in per_sample
            if row["treatment"].strip().lower() == tp
        ]
        per_library.append(rows)
    for index, (tp, rows) in enumerate(zip(TP_ORDER, per_library, strict=True)):
        offsets = _jitter(len(rows), span=0.52)
        for offset, row in zip(offsets, rows, strict=True):
            ax.plot(
                index + offset,
                row["state_positive_fraction_of_malignant"] * 100,
                "o",
                ms=4,
                color=TP_COLOURS[tp],
                markeredgecolor="white",
                markeredgewidth=0.4,
                zorder=3,
            )
        pooled = per_timepoint[tp]["state_positive_fraction_of_malignant"] * 100
        ax.plot([index], [pooled], "_", ms=15, mew=2.0, color="black", zorder=4)
        ax.annotate(
            f"{pooled:.1f}%",
            xy=(index, pooled),
            xytext=(0, 8),
            textcoords="offset points",
            ha="center",
            va="bottom",
            fontsize=6.5,
            color="black",
            bbox=WHITE_BOX,
            zorder=5,
        )
    ax.set_xlim(-0.62, 3.62)
    ax.set_ylim(0, 100)
    ax.set_yticks([0, 25, 50, 75, 100])
    ax.set_xticks(positions)
    ax.set_xticklabels(
        [
            f"{TP_TICKS[tp]}\n({_libraries(per_timepoint[tp]['n_libraries'])})"
            for tp in TP_ORDER
        ],
        fontsize=6.5,
        linespacing=1.35,
    )
    ax.set_ylabel("KRT17+ fraction of\nmalignant cells (%)")
    ax.legend(
        handles=[
            TimepointKey(f"Per library (n = {n_libraries})"),
            Line2D(
                [], [], marker="_", linestyle="none", color="black", markersize=9,
                markeredgewidth=2.0, label="Pooled by timepoint",
            ),
        ],
        handler_map=TIMEPOINT_KEY_HANDLER,
        loc="lower left",
        bbox_to_anchor=(0.10, 1.02),
        ncol=2,
        frameon=False,
        handlelength=2.6,
        handletextpad=0.4,
        columnspacing=1.0,
        borderaxespad=0.0,
    )
    _panel_label(ax, "f")
    for tp, rows in zip(TP_ORDER, per_library, strict=True):
        for row in rows:
            record(
                "f",
                "per_library_state_fraction_percent",
                row["accession"],
                round(row["state_positive_fraction_of_malignant"] * 100, 6),
                row["n_malignant"],
                TP_LABELS[tp],
            )
    for tp in TP_ORDER:
        record(
            "f",
            "pooled_state_fraction_percent",
            TP_LABELS[tp],
            round(per_timepoint[tp]["state_positive_fraction_of_malignant"] * 100, 6),
            per_timepoint[tp]["n_malignant"],
        )

    OUTDIR.mkdir(parents=True, exist_ok=True)
    fig.savefig(OUTDIR / "figure1.png", dpi=300, bbox_inches="tight")
    # No creation timestamp, so the PDF regenerates byte-identically.
    fig.savefig(
        OUTDIR / "figure1.pdf",
        bbox_inches="tight",
        metadata={"CreationDate": None},
    )

    with open(OUTDIR / "figure1.plot-data.csv", "w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(
            handle, fieldnames=["panel", "series", "category", "value", "n", "note"]
        )
        writer.writeheader()
        writer.writerows(plotted)

    print(f"wrote {OUTDIR/'figure1.png'}")
    print(f"wrote {OUTDIR/'figure1.pdf'}")
    print(f"wrote {OUTDIR/'figure1.plot-data.csv'} ({len(plotted)} rows)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
