#!/usr/bin/env python3
"""Figure 4 — per-molecule tumour attribution, drawn from the committed artefacts.

Reads ``results/per_patient_localisation/per_patient_localisation.json``,
``results/per_patient_audit/per_patient_audit.json`` and
``results/localisation_audit/localisation_audit.json``, and writes a five-panel
figure (PNG preview, PDF publication file) plus the exact plotted data as CSV.
Nothing is recomputed here: every value on the figure is read from one of the
three artefacts, so the figure cannot drift from the audits. The only arithmetic
is display scaling and the counts the artefacts already carry. Each CSV row
records the artefact its value came from, in the ``source`` column.

Panels
------
(a) The attribution mechanism, as a schematic. No data behind it.
(b) Specificity control: the matched state fraction of 0.10, in the three
    dataset-channel configurations.
(c) The operating point and the leukocyte sweep.
(d) The attribution-rate, state-fraction and depth sweeps, plus the applicability
    sweep from the pooled localisation audit: the floor-corrected attributed AUC
    against the realised applicability, at the operating point.
(e) The per-tumour projections under per-molecule attribution with the
    leukocyte compartment, with the compartment-free projections as a control.

Run
---
    python scripts/per_patient_localisation_figure4.py
"""

from __future__ import annotations

import csv
import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.lines import Line2D  # noqa: E402

REPO = Path(__file__).resolve().parents[1]
LOCALISATION_ARTEFACT = (
    REPO / "results" / "per_patient_localisation" / "per_patient_localisation.json"
)
AUDIT_ARTEFACT = REPO / "results" / "per_patient_audit" / "per_patient_audit.json"
LOCALISATION_AUDIT_ARTEFACT = (
    REPO / "results" / "localisation_audit" / "localisation_audit.json"
)
OUTDIR = REPO / "results" / "figures" / "figure4"

# The artefact every plotted value comes from, recorded in the plot-data CSV.
SOURCE_LOCALISATION = "results/per_patient_localisation/per_patient_localisation.json"
SOURCE_AUDIT = "results/per_patient_audit/per_patient_audit.json"
SOURCE_LOCALISATION_AUDIT = "results/localisation_audit/localisation_audit.json"

# Okabe-Ito colourblind-safe palette.
STATE = "#0072B2"
OTHER = "#7F7F7F"
IMMUNE = "#009E73"
SECOND = "#D55E00"

# The three dataset-channel configurations, in the order the legend names them.
CONFIGS = (("NSCLC", "KCNN4"), ("SCLC", "KCNN4"), ("SCLC", "PIEZO1"))
CONFIG_COLOURS = {
    ("NSCLC", "KCNN4"): STATE,
    ("SCLC", "KCNN4"): SECOND,
    ("SCLC", "PIEZO1"): IMMUNE,
}
CONFIG_LABELS = {
    ("NSCLC", "KCNN4"): "NSCLC / KCNN4",
    ("SCLC", "KCNN4"): "SCLC / KCNN4",
    ("SCLC", "PIEZO1"): "SCLC / PIEZO1",
}

GREY_LINE = "#999999"
GREY_TEXT = "#666666"
BOX_EDGE = "#555555"
DARK = "#222222"
LABEL_BOX = dict(facecolor="white", edgecolor="none", pad=0.6, alpha=0.9)


def _panel_label(ax, text: str, x: float = 0.0, y: float = 1.02) -> None:
    """Bold panel letter above the top-left corner, clear of the y label."""
    ax.text(
        x,
        y,
        text,
        transform=ax.transAxes,
        fontsize=11,
        fontweight="bold",
        va="bottom",
        ha="left",
    )


def _note(
    ax,
    text: str,
    x: float = 0.02,
    y: float = 0.98,
    ha: str = "left",
    fontsize: float = 6.5,
    linespacing: float = 1.5,
) -> None:
    """A small white-backed text block inside the axes."""
    ax.text(
        x,
        y,
        text,
        transform=ax.transAxes,
        fontsize=fontsize,
        va="top",
        ha=ha,
        color=DARK,
        linespacing=linespacing,
        zorder=4,
        bbox=dict(facecolor="white", edgecolor="none", pad=1.0, alpha=0.85),
    )


def _draw_mechanism(ax) -> None:
    """Panel (a): the attribution mechanism, as a schematic. No numbers."""
    ax.set_axis_off()
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)

    def box(x0, y0, x1, y1, lines):
        ax.add_patch(
            plt.Rectangle(
                (x0, y0),
                x1 - x0,
                y1 - y0,
                facecolor="white",
                edgecolor=BOX_EDGE,
                lw=0.8,
                zorder=2,
            )
        )
        ax.text(
            (x0 + x1) / 2,
            (y0 + y1) / 2,
            "\n".join(lines),
            ha="center",
            va="center",
            fontsize=6.5,
            color=DARK,
            zorder=3,
            linespacing=1.35,
        )

    def arrow(x, y0, y1):
        ax.annotate(
            "",
            xy=(x, y1),
            xytext=(x, y0),
            arrowprops=dict(arrowstyle="-|>", color=BOX_EDGE, lw=0.9),
            zorder=2,
        )

    box(0.00, 0.74, 0.42, 1.00, ["Channel reads", "(tumour + leukocyte", "molecules)"])
    arrow(0.21, 0.74, 0.64)
    box(0.00, 0.38, 0.42, 0.62, ["Attributable reads", "(tumour-derived", "molecules only)"])
    arrow(0.21, 0.38, 0.32)
    box(
        0.00,
        0.00,
        0.42,
        0.30,
        [
            "Localised statistic",
            "(attributable reads ÷",
            "the participant's",
            "tumour cfDNA share)",
        ],
    )

    ax.text(
        0.46,
        1.00,
        "Attributable reads are a\n"
        "binomial thinning of the\n"
        "channel reads, at the rate:\n"
        "  (the tumour's share of the\n"
        "   channel signal)\n"
        "  × (the participant's\n"
        "   attribution rate)",
        ha="left",
        va="top",
        fontsize=6.5,
        color=DARK,
        linespacing=1.35,
    )
    ax.annotate(
        "",
        xy=(0.228, 0.685),
        xytext=(0.45, 0.74),
        arrowprops=dict(arrowstyle="-|>", color=BOX_EDGE, lw=0.8),
        zorder=2,
    )
    ax.text(
        0.46,
        0.40,
        "A leukocyte-derived molecule\n"
        "has no tumour signature, so it\n"
        "is never counted.",
        ha="left",
        va="top",
        fontsize=6.5,
        color=GREY_TEXT,
        linespacing=1.35,
    )


def main() -> int:
    loc = json.loads(LOCALISATION_ARTEFACT.read_text(encoding="utf-8"))
    aud = json.loads(AUDIT_ARTEFACT.read_text(encoding="utf-8"))
    loc_audit = json.loads(LOCALISATION_AUDIT_ARTEFACT.read_text(encoding="utf-8"))

    audit = loc["audit"]
    op = audit["operating_point"]
    k3 = audit["k3_auc_threshold"]
    summaries = {(s["dataset"], s["channel"]): s for s in loc["summaries"]}
    pooled = {(e["dataset"], e["channel"]): e for e in loc["pooled_control"]["entries"]}
    audit_libs = {
        (r["dataset"], r["channel"], r["accession"]): r for r in aud["per_library"]
    }

    libs: dict[tuple[str, str], list[dict]] = {cfg: [] for cfg in CONFIGS}
    for row in loc["per_library"]:
        key = (row["dataset"], row["channel"])
        if key not in libs:
            continue
        entry = dict(row)
        entry["audit"] = audit_libs[(row["dataset"], row["channel"], row["accession"])]
        libs[key].append(entry)
    for key in libs:
        libs[key].sort(key=lambda r: r["accession"])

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
    # The bands are sized in inches, so every vertical gap can be made to hold
    # what it has to hold: the legends below panels (c1) and (d3), the panel
    # letters, and the axis labels.
    FIG_H = 8.72
    ROW = 1.54  # the (a)/(b), (c) and (e) bands
    D_ROW = 1.45  # the single row of the (d) block
    GAP_TOP = 0.30  # the figure-level legend
    GAP_AB_C = 0.55
    GAP_C_D = 0.70
    GAP_D_E = 1.05  # the depth legend and the panel letter (e)
    GAP_BOTTOM = 0.05
    budget = (
        GAP_BOTTOM
        + ROW
        + GAP_D_E
        + D_ROW
        + GAP_C_D
        + ROW
        + GAP_AB_C
        + ROW
        + GAP_TOP
    )
    assert abs(budget - FIG_H) < 1e-9, budget
    fig = plt.figure(figsize=(7.2, FIG_H))
    cursor = GAP_BOTTOM

    def band(height: float) -> tuple[float, float]:
        nonlocal cursor
        bottom = cursor / FIG_H
        cursor += height
        return bottom, cursor / FIG_H

    e_bottom, e_top = band(ROW)
    band(GAP_D_E)
    d_bottom, d_top = band(D_ROW)
    band(GAP_C_D)
    c_bottom, c_top = band(ROW)
    band(GAP_AB_C)
    ab_bottom, ab_top = band(ROW)

    inner_ab = fig.add_gridspec(
        1,
        2,
        left=0.125,
        right=0.9,
        bottom=ab_bottom,
        top=ab_top,
        wspace=0.34,
        width_ratios=[1.15, 1.0],
    )
    inner_c = fig.add_gridspec(
        1,
        3,
        left=0.125,
        right=0.9,
        bottom=c_bottom,
        top=c_top,
        wspace=0.40,
        width_ratios=[1.12, 1.0, 1.0],
    )
    # The (d) block is one row of four panels. Its gaps are sized in inches for
    # what each one has to hold: the tick labels of (d2) and (d3), which are
    # integer counts, and (d4)'s y-axis label, which is wider than a tick-label
    # gap. (d1) carries the shared y-axis label of the row in the figure's left
    # margin.
    D_SPAN = 7.2 * (0.9 - 0.125)
    D_GAP_TICKS = 0.25
    D_GAP_LABEL = 0.43
    d_panel_w = (D_SPAN - 2 * D_GAP_TICKS - D_GAP_LABEL) / 4
    d_lefts = (
        0.125,
        0.125 + (d_panel_w + D_GAP_TICKS) / 7.2,
        0.125 + (2 * d_panel_w + 2 * D_GAP_TICKS) / 7.2,
        0.9 - d_panel_w / 7.2,
    )

    def d_axes(index: int):
        return fig.add_axes(
            [d_lefts[index], d_bottom, d_panel_w / 7.2, d_top - d_bottom]
        )
    inner_e = fig.add_gridspec(1, 1, left=0.125, right=0.9, bottom=e_bottom, top=e_top)

    plotted: list[dict] = []

    def record(
        panel,
        series,
        category,
        value,
        n=None,
        note="",
        source=SOURCE_LOCALISATION,
    ) -> None:
        plotted.append(
            {
                "panel": panel,
                "series": series,
                "category": category,
                "value": value,
                "n": "" if n is None else n,
                "note": note,
                "source": source,
            }
        )

    # ---------------------------------------------------------------- panel a
    ax_a = fig.add_subplot(inner_ab[0, 0])
    _draw_mechanism(ax_a)
    _panel_label(ax_a, "a")

    # ---------------------------------------------------------------- panel b
    # Specificity control: every library re-run with the state fraction matched
    # at 0.10 in both arms, against the library's own realistic state fraction.
    ax_b = fig.add_subplot(inner_ab[0, 1])
    ax_b.plot([0, 1], [0, 1], color="#BBBBBB", lw=0.8, zorder=1)
    for cfg in CONFIGS:
        rows = libs[cfg]
        ax_b.scatter(
            [r["matched_state_control"]["auc_localised_corrected"] for r in rows],
            [r["primary"]["auc_localised_corrected"] for r in rows],
            s=16,
            color=CONFIG_COLOURS[cfg],
            label=f"{CONFIG_LABELS[cfg]} (n = {len(rows)})",
            edgecolors="white",
            linewidths=0.4,
            zorder=3,
        )
    ax_b.axvline(k3, color=GREY_LINE, lw=0.8, ls="--", zorder=1)
    ax_b.axvline(0.60, color="#CCCCCC", lw=0.8, ls=":", zorder=1)
    ax_b.annotate(
        "K3 = 0.65",
        xy=(k3, 0.01),
        xytext=(3, 0),
        textcoords="offset points",
        fontsize=6.5,
        color=GREY_TEXT,
        va="bottom",
        ha="left",
    )
    ax_b.annotate(
        "K1 = 0.60",
        xy=(0.60, 0.01),
        xytext=(-3, 0),
        textcoords="offset points",
        fontsize=6.5,
        color=GREY_TEXT,
        va="bottom",
        ha="right",
    )
    ax_b.set_xlim(0, 1)
    ax_b.set_ylim(0, 1)
    ax_b.set_xlabel("Matched state fraction 0.10 (floor-corrected AUC)")
    ax_b.set_ylabel("Realistic state fractions\n(floor-corrected AUC)")
    _panel_label(ax_b, "b")

    clearing = " · ".join(
        f"{summaries[cfg]['n_clearing_k3_corrected']}/{summaries[cfg]['n_libraries']}"
        for cfg in CONFIGS
    )
    matched_clearing = " · ".join(
        f"{sum(1 for r in libs[cfg] if r['matched_state_control']['auc_localised_corrected'] >= k3)}"
        f"/{summaries[cfg]['n_libraries']}"
        for cfg in CONFIGS
    )
    maxima = " · ".join(
        f"{summaries[cfg]['matched_state_control_auc_corrected']['max']:.2f}"
        for cfg in CONFIGS
    )
    # A library whose channel is not enriched in the state carries no state
    # signal, so its projection does not move with the state fraction and every
    # such library lands on the same point.
    no_signal = [
        row
        for cfg in CONFIGS
        for row in libs[cfg]
        if row["inputs"]["electrical_fold_change"] == 0
    ]
    no_signal_values = {
        round(row["primary"]["auc_localised_corrected"], 6) for row in no_signal
    }
    if len(no_signal_values) != 1:
        raise ValueError(f"expected one shared AUC, got {sorted(no_signal_values)}")
    no_signal_auc = no_signal_values.pop()
    ax_b.set_title(
        f"Realistic: {clearing} clear K3",
        fontsize=7,
        pad=6,
    )
    _note(
        ax_b,
        "Matched state:\n"
        f"{matched_clearing}\n"
        "clear K3 (max AUC\n"
        f"{maxima})",
        # At 6.5 pt the note is wider than the gap at x = 0.67, so it is set
        # further left; the whole right of panel (b) is free of data points.
        x=0.62,
        y=0.60,
        fontsize=6.5,
    )
    _note(
        ax_b,
        f"{len(no_signal)} libraries carry no\n"
        "state signal and sit at\n"
        f"{no_signal_auc:.3f} on both axes",
        # The top-left of panel (b) holds no data points: every library with a
        # matched-state AUC below 0.45 sits below 0.60 on the realistic axis.
        x=0.03,
        y=0.97,
        fontsize=6.5,
    )
    for cfg in CONFIGS:
        for row in libs[cfg]:
            key = f"{cfg[0]}/{cfg[1]}/{row['accession']}"
            record(
                "b",
                "auc_localised_corrected_realistic_state",
                key,
                round(row["primary"]["auc_localised_corrected"], 6),
                summaries[cfg]["n_libraries"],
                "floor-corrected AUC at the operating point",
            )
            record(
                "b",
                "auc_localised_corrected_matched_state_0.10",
                key,
                round(row["matched_state_control"]["auc_localised_corrected"], 6),
                summaries[cfg]["n_libraries"],
                "floor-corrected AUC, state fraction matched at 0.10",
            )

    # ---------------------------------------------------------------- panel c
    # (c1) the pooled operating point.
    ax_c1 = fig.add_subplot(inner_c[0, 0])
    pooled_stats = (
        ("auc_raw", "o", "Raw"),
        ("auc_localised", "s", "Localised (raw VAF)"),
        ("auc_localised_corrected", "^", "Localised, floor-corrected"),
    )
    for index, cfg in enumerate(CONFIGS):
        y = len(CONFIGS) - 1 - index
        entry = pooled[cfg]["committed"]
        for key, marker, _label in pooled_stats:
            ax_c1.plot(
                [entry[key]],
                [y],
                marker=marker,
                ms=5,
                color=CONFIG_COLOURS[cfg],
                markeredgecolor="white",
                markeredgewidth=0.4,
                linestyle="none",
                zorder=3,
            )
        ax_c1.annotate(
            f"{entry['auc_raw']:.3f}",
            xy=(entry["auc_raw"], y),
            xytext=(5, 0),
            textcoords="offset points",
            fontsize=6.5,
            va="center",
            ha="left",
            color=DARK,
            bbox=LABEL_BOX,
            zorder=5,
        )
        ax_c1.annotate(
            f"{entry['auc_localised_corrected']:.3f}",
            xy=(entry["auc_localised_corrected"], y),
            xytext=(-6, 0),
            textcoords="offset points",
            fontsize=6.5,
            va="center",
            ha="right",
            color=DARK,
            bbox=LABEL_BOX,
            zorder=5,
        )
        ax_c1.annotate(
            f"{entry['auc_localised']:.3f}",
            xy=(entry["auc_localised"], y),
            xytext=(0, 6),
            textcoords="offset points",
            fontsize=6.5,
            va="bottom",
            ha="center",
            color=DARK,
            bbox=LABEL_BOX,
            zorder=5,
        )
    ax_c1.axvline(k3, color=GREY_LINE, lw=0.8, ls="--", zorder=1)
    ax_c1.axvline(0.60, color="#CCCCCC", lw=0.8, ls=":", zorder=1)
    ax_c1.annotate(
        "K3 = 0.65",
        xy=(k3, 0.995),
        xycoords=("data", "axes fraction"),
        xytext=(2, 0),
        textcoords="offset points",
        fontsize=6.5,
        color=GREY_TEXT,
        va="bottom",
        ha="left",
    )
    ax_c1.annotate(
        "K1 = 0.60",
        xy=(0.60, 0.995),
        xycoords=("data", "axes fraction"),
        xytext=(-2, 0),
        textcoords="offset points",
        fontsize=6.5,
        color=GREY_TEXT,
        va="bottom",
        ha="right",
    )
    ax_c1.set_yticks(range(len(CONFIGS)))
    ax_c1.set_yticklabels(
        [CONFIG_LABELS[cfg] for cfg in reversed(CONFIGS)], fontsize=6.5
    )
    for tick, cfg in zip(ax_c1.get_yticklabels(), reversed(CONFIGS), strict=True):
        tick.set_color(CONFIG_COLOURS[cfg])
    ax_c1.set_ylim(-1.9, len(CONFIGS) - 0.4)
    ax_c1.set_xlim(0, 1.14)
    ax_c1.set_xlabel("Pooled AUC at the operating point")
    _panel_label(ax_c1, "c")
    ax_c1.legend(
        frameon=False,
        ncol=1,
        loc="lower left",
        bbox_to_anchor=(0.01, 0.0),
        handletextpad=0.4,
        borderaxespad=0.0,
        handlelength=1.2,
        labels=[label for _key, _marker, label in pooled_stats],
        handles=[
            Line2D([], [], marker=marker, ls="none", ms=4.5, mfc="#666666", mec="white")
            for _key, marker, _label in pooled_stats
        ],
    )
    for cfg in CONFIGS:
        entry = pooled[cfg]["committed"]
        for key, _marker, _label in pooled_stats:
            record(
                "c",
                f"pooled_{key}",
                f"{cfg[0]}/{cfg[1]}",
                round(entry[key], 6),
                audit["patients_per_arm"],
                "pooled control at the operating point, patients per arm",
            )

    # (c2) and (c3): the leukocyte sweep, raw and floor-corrected.
    fractions = [str(f) for f in audit["leukocyte_fractions"]]
    for column, kind, title, log_scale in (
        (1, "raw", "Raw AUC vs leukocyte fraction", True),
        (2, "corrected", "Floor-corrected AUC vs leukocyte fraction", False),
    ):
        ax = fig.add_subplot(inner_c[0, column])
        for cfg in CONFIGS:
            summary = summaries[cfg]
            table = summary[
                "auc_raw_by_leukocyte_fraction"
                if kind == "raw"
                else "auc_localised_corrected_by_leukocyte_fraction"
            ]
            medians = [table[f]["median"] for f in fractions]
            lower = [table[f]["min"] for f in fractions]
            upper = [table[f]["max"] for f in fractions]
            ax.errorbar(
                range(len(fractions)),
                medians,
                yerr=[
                    [m - lo for m, lo in zip(medians, lower)],
                    [hi - m for m, hi in zip(medians, upper)],
                ],
                fmt="o-",
                color=CONFIG_COLOURS[cfg],
                lw=1.0,
                ms=3.5,
                capsize=2,
                elinewidth=0.8,
                label=CONFIG_LABELS[cfg],
                zorder=3,
            )
            # The operating point, marked on the curve itself.
            ax.plot(
                [len(fractions) - 1],
                [medians[-1]],
                marker="o",
                ms=6,
                color=CONFIG_COLOURS[cfg],
                markeredgecolor="white",
                markeredgewidth=0.8,
                linestyle="none",
                zorder=4,
            )
        if log_scale:
            ax.set_yscale("log")
            ax.set_ylim(2e-3, 3.0)
            ax.set_yticks([0.005, 0.01, 0.1, 1.0])
            ax.set_yticklabels(["0.005", "0.01", "0.1", "1"])
            ax.set_ylabel("Raw AUC (log scale)")
        else:
            ax.set_ylim(0, 1)
            ax.set_ylabel("Floor-corrected AUC")
        ax.set_xticks(range(len(fractions)))
        ax.set_xticklabels(fractions)
        ax.set_xlabel("Leukocyte fraction\n(operating point 0.99)")
        ax.set_title(title, fontsize=7.5, pad=6)
        for cfg in CONFIGS:
            summary = summaries[cfg]
            table = summary[
                "auc_raw_by_leukocyte_fraction"
                if kind == "raw"
                else "auc_localised_corrected_by_leukocyte_fraction"
            ]
            for fraction in fractions:
                for stat in ("min", "median", "max"):
                    record(
                        "c",
                        f"leukocyte_sweep_{kind}_{stat}",
                        f"{cfg[0]}/{cfg[1]}/{fraction}",
                        round(table[fraction][stat], 6),
                        summary["n_libraries"],
                        "per-library AUC across the leukocyte sweep",
                    )

    # ---------------------------------------------------------------- panel d
    # (d1) the attribution-rate sweep.
    ax_d1 = d_axes(0)
    rates = [str(r) for r in audit["attribution_rates"]]
    for cfg in CONFIGS:
        counts = summaries[cfg]["n_clearing_k3_by_attribution_rate"]
        ax_d1.plot(
            [float(r) for r in rates],
            [counts[r] for r in rates],
            marker="o",
            ms=3.5,
            lw=1.0,
            color=CONFIG_COLOURS[cfg],
            label=CONFIG_LABELS[cfg],
            zorder=3,
        )
        ax_d1.plot(
            [float(rates[-1])],
            [counts[rates[-1]]],
            marker="o",
            ms=6,
            color=CONFIG_COLOURS[cfg],
            markeredgecolor="white",
            markeredgewidth=0.8,
            linestyle="none",
            zorder=4,
        )
    ax_d1.set_xscale("log")
    ax_d1.set_xlim(0.0085, 1.25)
    ax_d1.set_xticks([float(r) for r in rates])
    # Six rate labels do not fit side by side in a quarter-width panel, so they
    # are set at 45 degrees, each anchored at its own tick.
    ax_d1.set_xticklabels(rates, rotation=45, ha="right", rotation_mode="anchor")
    # Integer counts, so integer ticks: the 2.5-step labels of the wide layout
    # would run into the neighbouring panel. The ticks are set before the
    # limits, because setting ticks widens the view to hold all of them.
    ax_d1.set_yticks([0, 5, 10, 15])
    ax_d1.set_ylim(-0.8, 13.5)
    ax_d1.set_xlabel("Attribution rate\n(operating point 1.00)")
    ax_d1.set_ylabel("Libraries clearing K3")
    # Wrapped: the single line is as wide as the panel, so it would run into
    # the panel letter at the top left.
    ax_d1.set_title("Attribution-rate\nsweep", fontsize=7.5, pad=6)
    _panel_label(ax_d1, "d")

    # (d2) the state fraction of the MRD-positive non-relapsers, with the
    # applicability the artefact carries.
    ax_d2 = d_axes(1)
    fractions_d = [str(f) for f in audit["persistent_state_fractions"]]
    for cfg in CONFIGS:
        counts = summaries[cfg]["n_clearing_k3_by_persistent_fraction"]
        ax_d2.plot(
            [float(f) for f in fractions_d],
            [counts[f] for f in fractions_d],
            marker="o",
            ms=3.5,
            lw=1.0,
            color=CONFIG_COLOURS[cfg],
            label=CONFIG_LABELS[cfg],
            zorder=3,
        )
        ax_d2.plot(
            [float(op["state_fraction_persistent"])],
            [counts[str(op["state_fraction_persistent"])]],
            marker="o",
            ms=6,
            color=CONFIG_COLOURS[cfg],
            markeredgecolor="white",
            markeredgewidth=0.8,
            linestyle="none",
            zorder=4,
        )
    ax_d2.set_xlim(-0.012, 0.212)
    ax_d2.set_xticks([float(f) for f in fractions_d])
    ax_d2.set_xticklabels(fractions_d)
    ax_d2.set_yticks([0, 5, 10, 15])
    ax_d2.set_ylim(-0.8, 16.5)
    ax_d2.set_xlabel(
        "State fraction of the\nMRD-positive non-relapsers\n(operating point 0.10)"
    )
    # The y label is carried once for the row, by (d1); (d2) and (d3) share it.
    ax_d2.set_title("State-fraction sweep", fontsize=7.5, pad=6)
    applicable = [r["primary"]["applicability"] for cfg in CONFIGS for r in libs[cfg]]
    n_applicable = [r["primary"]["n_applicable"] for cfg in CONFIGS for r in libs[cfg]]
    # The wording is unchanged; at a quarter of the row's width the five lines
    # are set at 6.0 pt with 1.2 line spacing, which prints at 5.8 pt at a
    # 180 mm width.
    _note(
        ax_d2,
        f"Applicability {min(applicable):.2f} in\n"
        f"every library ({min(n_applicable)}–{max(n_applicable)}\n"
        "of each library's\nMRD-positive\nparticipants informative)",
        x=0.03,
        y=0.68,
        fontsize=6.0,
        linespacing=1.2,
    )

    # (d3) the depth sweep.
    ax_d3 = d_axes(2)
    depths = [op["sequencing_depth"], audit["deep_depth"]]
    for index, cfg in enumerate(CONFIGS):
        operating = summaries[cfg]["n_clearing_k3_corrected"]
        deep = summaries[cfg]["n_clearing_k3_at_depth_2m"]
        ax_d3.plot(
            [index, index],
            [operating, deep],
            color=CONFIG_COLOURS[cfg],
            lw=1.0,
            zorder=2,
        )
        ax_d3.plot(
            [index],
            [operating],
            marker="o",
            ms=5.5,
            color=CONFIG_COLOURS[cfg],
            markeredgecolor="white",
            markeredgewidth=0.4,
            linestyle="none",
            zorder=3,
        )
        ax_d3.plot(
            [index],
            [deep],
            marker="s",
            ms=5.5,
            markerfacecolor="white",
            markeredgecolor=CONFIG_COLOURS[cfg],
            markeredgewidth=1.0,
            linestyle="none",
            zorder=3,
        )
        ax_d3.annotate(
            f"{operating}",
            xy=(index, operating),
            # Five points on the left, where the y-axis spine is; seven on the
            # right, which still clears the next configuration's label.
            xytext=(-5, 0),
            textcoords="offset points",
            fontsize=6.5,
            ha="right",
            va="center",
            color=DARK,
        )
        ax_d3.annotate(
            f"{deep}",
            xy=(index, deep),
            xytext=(7, 0),
            textcoords="offset points",
            fontsize=6.5,
            ha="left",
            va="center",
            color=DARK,
        )
    ax_d3.set_xticks(range(len(CONFIGS)))
    ax_d3.set_xticklabels(
        [CONFIG_LABELS[cfg].replace(" / ", "\n") for cfg in CONFIGS], fontsize=6.5
    )
    for tick, cfg in zip(ax_d3.get_xticklabels(), CONFIGS, strict=True):
        tick.set_color(CONFIG_COLOURS[cfg])
    ax_d3.set_xlim(-0.55, len(CONFIGS) - 0.45)
    ax_d3.set_yticks([0, 5, 10, 15])
    ax_d3.set_ylim(-1.0, 16.5)
    ax_d3.set_title("Depth sweep", fontsize=7.5, pad=6)
    ax_d3.legend(
        frameon=False,
        ncol=1,
        loc="upper left",
        bbox_to_anchor=(0.0, -0.28),
        handletextpad=0.4,
        borderaxespad=0.0,
        handlelength=1.2,
        labels=[f"{depths[0]:,}× operating point", f"{depths[1]:,}× deep"],
        handles=[
            Line2D([], [], marker="o", ls="none", ms=4.5, mfc="#666666", mec="white"),
            Line2D(
                [], [], marker="s", ls="none", ms=4.5, mfc="white", mec="#666666", mew=1.0
            ),
        ],
    )

    # (d4) the applicability sweep, from the pooled localisation audit: the
    # floor-corrected attributed AUC against the realised applicability, at the
    # pooled operating point, for the four informative-position rates.
    ax_d4 = d_axes(3)
    applicability_sweep = {
        cfg: sorted(
            (
                entry
                for entry in loc_audit["sweep"]
                if entry["dataset"] == cfg[0]
                and entry["channel"] == cfg[1]
                and entry["sequencing_depth"] == op["sequencing_depth"]
                and entry["leukocyte_fraction"] == op["leukocyte_fraction"]
                and entry["attribution_rate"] == op["attribution_rate"]
            ),
            key=lambda entry: entry["informative_position_rate"],
        )
        for cfg in CONFIGS
    }
    # SCLC / PIEZO1 is drawn first and with the larger marker: at full
    # applicability the two small-cell configurations coincide to within 0.003
    # AUC, and the ring keeps both of them visible.
    marker_sizes = {CONFIGS[0]: 5.5, CONFIGS[1]: 4.5, CONFIGS[2]: 6.5}
    for cfg in (CONFIGS[2], CONFIGS[1], CONFIGS[0]):
        entries = applicability_sweep[cfg]
        ax_d4.plot(
            [entry["applicability"] for entry in entries],
            [entry["auc_localised_corrected"] for entry in entries],
            marker="o",
            ms=marker_sizes[cfg],
            lw=1.0,
            color=CONFIG_COLOURS[cfg],
            markeredgecolor="white",
            markeredgewidth=0.4,
            label=CONFIG_LABELS[cfg],
            zorder=3,
        )
    ax_d4.axvline(0.70, color=GREY_LINE, lw=0.8, ls="--", zorder=1)
    ax_d4.annotate(
        "70% stop rule",
        xy=(0.70, 0.74),
        xytext=(4, 0),
        textcoords="offset points",
        fontsize=6.5,
        color=GREY_TEXT,
        ha="left",
        va="center",
    )
    ax_d4.axhline(0.65, color=GREY_LINE, lw=0.8, ls="--", zorder=1)
    ax_d4.axhline(0.60, color="#CCCCCC", lw=0.8, ls=":", zorder=1)
    ax_d4.annotate(
        "K3 = 0.65",
        xy=(0.455, 0.653),
        xytext=(0, 0),
        textcoords="offset points",
        fontsize=6.5,
        color=GREY_TEXT,
        ha="left",
        va="bottom",
    )
    ax_d4.annotate(
        "K1 = 0.60",
        xy=(1.035, 0.603),
        xytext=(0, 0),
        textcoords="offset points",
        fontsize=6.5,
        color=GREY_TEXT,
        ha="right",
        va="bottom",
    )
    # The three NSCLC labels are staggered above and below the curve: the
    # points are close together, so a single row of labels would overlap.
    # The leftmost label is left-aligned and the rightmost right-aligned, so
    # both stay inside the axes; the rightmost also sits lower than the
    # leftmost, which at a quarter of the row's width it would otherwise meet.
    # The middle label sits above its own point, which is the lowest of the
    # three, so its white box has to clear the leftmost marker as well: at
    # 5 pt the box overlapped that marker by 0.035 in, and 11 pt clears it by
    # 0.049 in while staying 0.056 in below the top spine.
    label_placement = (
        {"ha": "left", "xytext": (-3, -16)},
        {"ha": "center", "xytext": (0, 11)},
        {"ha": "right", "xytext": (3, -28)},
    )
    for index, entry in enumerate(applicability_sweep[CONFIGS[0]]):
        if entry["informative_position_rate"] == 1.0:
            continue
        place = label_placement[index]
        ax_d4.annotate(
            f"{entry['auc_localised_corrected']:.4f} "
            f"({entry['applicability'] * 100:.1f}%)",
            xy=(entry["applicability"], entry["auc_localised_corrected"]),
            xytext=place["xytext"],
            textcoords="offset points",
            fontsize=6.5,
            color=CONFIG_COLOURS[CONFIGS[0]],
            ha=place["ha"],
            va="bottom",
            bbox=LABEL_BOX,
            zorder=5,
        )
    ax_d4.set_xlim(0.44, 1.04)
    ax_d4.set_ylim(0.48, 1.00)
    ax_d4.set_xticks([0.5, 0.7, 0.9, 1.0])
    ax_d4.set_xticklabels(["0.5", "0.7", "0.9", "1.0"])
    ax_d4.set_xlabel("Realised applicability\n(MRD-positive participants)")
    ax_d4.set_ylabel("Floor-corrected AUC")
    ax_d4.set_title("Applicability sweep", fontsize=7.5, pad=6)

    for cfg in CONFIGS:
        summary = summaries[cfg]
        for rate in rates:
            record(
                "d",
                "n_clearing_k3_by_attribution_rate",
                f"{cfg[0]}/{cfg[1]}/{rate}",
                summary["n_clearing_k3_by_attribution_rate"][rate],
                summary["n_libraries"],
                "libraries clearing K3 in the attribution-rate sweep",
            )
        for fraction in fractions_d:
            record(
                "d",
                "n_clearing_k3_by_persistent_state_fraction",
                f"{cfg[0]}/{cfg[1]}/{fraction}",
                summary["n_clearing_k3_by_persistent_fraction"][fraction],
                summary["n_libraries"],
                "libraries clearing K3 in the state-fraction sweep",
            )
        record(
            "d",
            "n_clearing_k3_by_depth",
            f"{cfg[0]}/{cfg[1]}/{op['sequencing_depth']}",
            summary["n_clearing_k3_corrected"],
            summary["n_libraries"],
            "libraries clearing K3 at the operating depth",
        )
        record(
            "d",
            "n_clearing_k3_by_depth",
            f"{cfg[0]}/{cfg[1]}/{audit['deep_depth']}",
            summary["n_clearing_k3_at_depth_2m"],
            summary["n_libraries"],
            "libraries clearing K3 at the deep depth",
        )
        record(
            "d",
            "applicability",
            f"{cfg[0]}/{cfg[1]}",
            min(r["primary"]["applicability"] for r in libs[cfg]),
            min(r["primary"]["n_applicable"] for r in libs[cfg]),
            "fraction of MRD-positive participants with an informative position",
        )
    for cfg in CONFIGS:
        for entry in applicability_sweep[cfg]:
            record(
                "d",
                "applicability_sweep_auc_localised_corrected",
                f"{cfg[0]}/{cfg[1]}/{entry['informative_position_rate']}",
                round(entry["auc_localised_corrected"], 6),
                entry["n_applicable"],
                f"informative position rate {entry['informative_position_rate']}; "
                f"realised applicability {entry['applicability']}; "
                f"n_mrd_positive {entry['n_mrd_positive']}",
                source=SOURCE_LOCALISATION_AUDIT,
            )

    # ---------------------------------------------------------------- panel e
    # Per-tumour projections: per-molecule attribution with the leukocyte
    # compartment against the compartment-free projections.
    ax_e = fig.add_subplot(inner_e[0, 0])
    ax_e.plot([0, 1], [0, 1], color="#BBBBBB", lw=0.8, zorder=1)
    for cfg in CONFIGS:
        rows = libs[cfg]
        ax_e.scatter(
            [r["audit"]["operating_point"]["auc"] for r in rows],
            [r["primary"]["auc_localised_corrected"] for r in rows],
            s=16,
            color=CONFIG_COLOURS[cfg],
            label=f"{CONFIG_LABELS[cfg]} (n = {len(rows)})",
            edgecolors="white",
            linewidths=0.4,
            zorder=3,
        )
    ax_e.axvline(k3, color=GREY_LINE, lw=0.8, ls="--", zorder=1)
    ax_e.axhline(k3, color=GREY_LINE, lw=0.8, ls="--", zorder=1)
    ax_e.axvline(0.60, color="#CCCCCC", lw=0.8, ls=":", zorder=1)
    ax_e.axhline(0.60, color="#CCCCCC", lw=0.8, ls=":", zorder=1)
    ax_e.annotate(
        "K3 = 0.65",
        xy=(k3, 0.02),
        xytext=(3, 0),
        textcoords="offset points",
        fontsize=6.5,
        color=GREY_TEXT,
        va="bottom",
        ha="left",
    )
    ax_e.annotate(
        "K1 = 0.60",
        xy=(0.60, 0.02),
        xytext=(-3, 0),
        textcoords="offset points",
        fontsize=6.5,
        color=GREY_TEXT,
        va="bottom",
        ha="right",
    )
    ax_e.set_xlim(0, 1)
    ax_e.set_ylim(0, 1)
    ax_e.set_xlabel("Compartment-free projection, raw enrichment (AUC)")
    ax_e.set_ylabel(
        "Per-molecule attribution\nwith the leukocyte compartment,\nfloor-corrected (AUC)"
    )
    _panel_label(ax_e, "e")
    counts_text = "\n".join(
        f"  {CONFIG_LABELS[cfg]}: {summaries[cfg]['n_clearing_k3_corrected']}/"
        f"{summaries[cfg]['n_libraries']} vs "
        f"{summaries[cfg]['n_clearing_k3_compartment_free']}/"
        f"{summaries[cfg]['n_libraries']}"
        for cfg in CONFIGS
    )
    _note(
        ax_e,
        "Clearing K3, attributed vs compartment-free:\n" + counts_text,
        x=0.015,
        y=0.975,
    )
    for cfg in CONFIGS:
        for row in libs[cfg]:
            key = f"{cfg[0]}/{cfg[1]}/{row['accession']}"
            record(
                "e",
                "auc_localised_corrected_attributed",
                key,
                round(row["primary"]["auc_localised_corrected"], 6),
                summaries[cfg]["n_libraries"],
                "per-molecule attribution with the leukocyte compartment",
            )
            record(
                "e",
                "auc_raw_compartment_free",
                key,
                round(row["audit"]["operating_point"]["auc"], 6),
                summaries[cfg]["n_libraries"],
                "compartment-free projection, per-patient audit operating point",
                source=SOURCE_AUDIT,
            )

    # One configuration legend for the whole figure, above panel (b).
    fig.legend(
        handles=[
            Line2D(
                [],
                [],
                marker="o",
                ls="none",
                ms=5,
                color=CONFIG_COLOURS[cfg],
                label=f"{CONFIG_LABELS[cfg]} (n = {summaries[cfg]['n_libraries']})",
            )
            for cfg in CONFIGS
        ],
        loc="lower right",
        bbox_to_anchor=(1.0, 1.0),
        ncol=3,
        frameon=False,
        handletextpad=0.4,
        columnspacing=1.6,
        borderaxespad=0.0,
    )

    OUTDIR.mkdir(parents=True, exist_ok=True)
    fig.savefig(OUTDIR / "figure4.png", dpi=300, bbox_inches="tight")
    # No creation timestamp, so the PDF regenerates byte-identically.
    fig.savefig(
        OUTDIR / "figure4.pdf",
        bbox_inches="tight",
        metadata={"CreationDate": None},
    )

    with open(
        OUTDIR / "figure4.plot-data.csv", "w", newline="", encoding="utf-8"
    ) as handle:
        writer = csv.DictWriter(
            handle,
            fieldnames=["panel", "series", "category", "value", "n", "note", "source"],
        )
        writer.writeheader()
        writer.writerows(plotted)

    print(f"wrote {OUTDIR/'figure4.png'}")
    print(f"wrote {OUTDIR/'figure4.pdf'}")
    print(f"wrote {OUTDIR/'figure4.plot-data.csv'} ({len(plotted)} rows)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
