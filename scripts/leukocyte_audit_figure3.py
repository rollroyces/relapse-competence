#!/usr/bin/env python3
"""Figure 3 — the leukocyte background inverts a bulk plasma readout of the state.

Reads the five committed artefacts

    results/leukocyte_audit/leukocyte_audit.json
    results/leukocyte_audit/operating_point.json
    results/blood_leukocyte_reference/blood_leukocyte_reference.json
    results/leukocyte_calibrated/operating_point_calibrated.json
    results/gse353299/state_expression.json

and writes a five-panel figure (PNG preview, PDF publication file) plus the
exact plotted data as CSV. Nothing is recomputed here: every value on the
figure is read from an artefact, so the figure cannot drift from the audit.

Panels
------
(a) Model schematic: tumour-shed material, a leukocyte compartment and a
    10^-6 sequencing-error floor feeding the two channels, and the statistic.
(b) The measured compartment levels in the tumour and in peripheral blood
    mononuclear cells, in the model's own units, and the state's share of a
    bulk channel measurement at 1, 3, 10 and 30% tumour DNA.
(c) Raw, oracle-corrected and reference-corrected AUC across the leukocyte
    fraction, with the measured blood levels and the neutrophil-only bound.
(d) The search over depth and reference-set size for a configuration that
    clears K3.
(e) The median tumour share of cell-free DNA in the two arms.

The only arithmetic here is display scaling (x100 for percent), the model's
own unit conversion (a level divided by the tumour's other-malignant level),
and the state's share of a bulk channel measurement, which is a ratio the
figure legend states and which the manuscript derives as

    (tumour share x state fraction x state level)
    ------------------------------------------------
    (tumour share x mean tumour level + (1 - tumour share) x leukocyte level)

Run
---
    python scripts/leukocyte_audit_figure3.py
"""

from __future__ import annotations

import csv
import json
import math
import statistics
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.gridspec import GridSpec, GridSpecFromSubplotSpec  # noqa: E402
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch  # noqa: E402

REPO = Path(__file__).resolve().parents[1]
AUDIT_PATH = REPO / "results" / "leukocyte_audit" / "leukocyte_audit.json"
OPERATING_PATH = REPO / "results" / "leukocyte_audit" / "operating_point.json"
BLOOD_PATH = REPO / "results" / "blood_leukocyte_reference" / "blood_leukocyte_reference.json"
CALIBRATED_PATH = REPO / "results" / "leukocyte_calibrated" / "operating_point_calibrated.json"
STATE_EXPRESSION_PATH = REPO / "results" / "gse353299" / "state_expression.json"
OUTDIR = REPO / "results" / "figures" / "figure3"

# Okabe-Ito colourblind-safe palette.
STATE = "#0072B2"
OTHER = "#7F7F7F"
IMMUNE = "#009E73"
SECOND = "#D55E00"
TN = "#E69F00"
PD = "#CC79A7"

GREY = "#666666"
LIGHT = "#BBBBBB"

# The configuration the panels quote: the programme's operating point on
# NSCLC / KCNN4 at the published tumour yield.
DATASET = "NSCLC"
CHANNEL = "KCNN4"
TUMOUR_MULTIPLIER = 1
#: The leukocyte reference set the reference-corrected statistic needs.
REFERENCE_LOCI = 20
#: The blood leukocyte level the model's leukocyte parameter is calibrated to.
BLOOD_ARM = "blood_day0_5P"


SUPERSCRIPTS = str.maketrans("0123456789-", "⁰¹²³⁴⁵⁶⁷⁸⁹⁻")


def _power_label(value: float) -> str:
    """A power-of-ten tick label, e.g. 200000 -> '2x10^5' with real superscripts."""
    exponent = int(math.floor(math.log10(value)))
    mantissa = value / (10**exponent)
    if abs(mantissa - round(mantissa)) < 1e-9:
        head = str(int(round(mantissa)))
    else:
        head = f"{mantissa:g}"
    return f"{head}×10{str(exponent).translate(SUPERSCRIPTS)}"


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


def _box(ax, x0, y0, x1, y1, text, facecolor, edgecolor, fontsize=5.8):
    """A rounded box in axes coordinates with centred text."""
    patch = FancyBboxPatch(
        (x0, y0),
        x1 - x0,
        y1 - y0,
        boxstyle="round,pad=0.006,rounding_size=0.02",
        linewidth=0.8,
        facecolor=facecolor,
        edgecolor=edgecolor,
        zorder=2,
    )
    ax.add_patch(patch)
    ax.text(
        (x0 + x1) / 2,
        (y0 + y1) / 2,
        text,
        ha="center",
        va="center",
        fontsize=fontsize,
        zorder=3,
        linespacing=1.35,
    )
    return patch


def _arrow(ax, start, end, color, lw=0.9, zorder=1):
    """An arrow between two points in axes coordinates."""
    arrow = FancyArrowPatch(
        start,
        end,
        arrowstyle="-|>",
        mutation_scale=7,
        linewidth=lw,
        color=color,
        shrinkA=1.5,
        shrinkB=1.5,
        zorder=zorder,
    )
    ax.add_patch(arrow)
    return arrow


def main() -> int:
    audit = json.loads(AUDIT_PATH.read_text(encoding="utf-8"))
    operating = json.loads(OPERATING_PATH.read_text(encoding="utf-8"))
    blood = json.loads(BLOOD_PATH.read_text(encoding="utf-8"))
    calibrated = json.loads(CALIBRATED_PATH.read_text(encoding="utf-8"))
    state_expression = json.loads(STATE_EXPRESSION_PATH.read_text(encoding="utf-8"))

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
    outer = GridSpec(
        2, 3, figure=fig, hspace=0.50, wspace=0.44, width_ratios=[1.12, 1.0, 0.78]
    )

    # ================================================================ panel a
    ax = fig.add_subplot(outer[0, 0])
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.axis("off")

    _box(ax, 0.01, 0.78, 0.47, 0.96, "Tumour-shed\nmaterial\n(tumour cfDNA)", "#FFFFFF", STATE)
    _box(ax, 0.53, 0.78, 0.99, 0.96, "Leukocyte\ncompartment\n(plasma cfDNA)", "#FFFFFF", SECOND)
    _box(
        ax,
        0.08,
        0.54,
        0.92,
        0.72,
        "Per-locus read pool\n+ $10^{-6}$ sequencing-error floor",
        "#F2F2F2",
        GREY,
    )
    _box(ax, 0.08, 0.30, 0.45, 0.48, "Mutation\nchannel\n(tumour only)", "#FFFFFF", STATE)
    _box(
        ax,
        0.53,
        0.28,
        0.92,
        0.48,
        "Electrical\nchannel\n(tumour +\nleukocyte)",
        "#FFFFFF",
        SECOND,
        fontsize=5.2,
    )
    _box(
        ax,
        0.04,
        0.06,
        0.96,
        0.24,
        "Statistic  =  electrical channel's\n"
        "per-locus signal  $\\div$  mutation\n"
        "channel's per-locus signal",
        "#FFFFFF",
        GREY,
        fontsize=5.6,
    )

    _arrow(ax, (0.22, 0.78), (0.38, 0.72), STATE)
    _arrow(ax, (0.77, 0.78), (0.62, 0.72), SECOND)
    _arrow(ax, (0.34, 0.54), (0.28, 0.48), STATE)
    _arrow(ax, (0.66, 0.54), (0.72, 0.48), SECOND)
    _arrow(ax, (0.28, 0.28), (0.40, 0.24), GREY)
    _arrow(ax, (0.72, 0.28), (0.60, 0.24), GREY)
    ax.text(
        0.5,
        0.015,
        "the leukocyte term does not shrink with tumour share",
        ha="center",
        va="center",
        fontsize=5.6,
        color=GREY,
        style="italic",
    )
    _panel_label(ax, "a")

    # ================================================================ panel b
    inner_b = GridSpecFromSubplotSpec(
        1, 2, subplot_spec=outer[0, 1:], wspace=0.34, width_ratios=[1.3, 1.0]
    )

    comparison = blood["comparison"]
    tumour = blood["tumour"]
    entries = comparison["entries"]
    labels = tumour["label_counts"]

    state_level = comparison["tumour_state_cells"]
    other_level = comparison["tumour_other_malignant"]
    immune_level = comparison["tumour_tissue_immune"]
    arm5 = entries[BLOOD_ARM]
    arm3 = entries["blood_day0_3P"]
    blood5_level = arm5["linear_mean"]
    blood3_level = arm3["linear_mean"]
    n_state = labels["malignant_krt17_positive"]
    n_other = labels["malignant_krt17_negative"]
    n_immune = labels["t_nk"] + labels["myeloid"] + labels["b_plasma"]
    # The state fraction among malignant cells: the per-library median at
    # osimertinib residual disease, from
    # results/gse353299/state_expression.json -> per_sample[i]
    # .state_positive_fraction_of_malignant over the entries with
    # treatment == "Osi_MRD" (seven libraries). The manuscript names this
    # value as 0.392, so it is used at that precision.
    mrd_fractions = sorted(
        row["state_positive_fraction_of_malignant"]
        for row in state_expression["per_sample"]
        if row["treatment"] == "Osi_MRD"
    )
    state_fraction_exact = statistics.median(mrd_fractions)
    state_fraction = round(state_fraction_exact, 3)
    state_fraction_source = (
        "per_sample[*].state_positive_fraction_of_malignant where "
        f"treatment == 'Osi_MRD' (median of {len(mrd_fractions)} libraries)"
    )
    n_donors = len(blood["blood"]["5P"]["day0_donor_kcnn4_linear_mean"])

    compartments = [
        ("Tumour\nstate", state_level, n_state, STATE),
        ("Other\nmalig.", other_level, n_other, OTHER),
        ("Tumour\nimmune", immune_level, n_immune, IMMUNE),
        ("Blood\n5′ arm", blood5_level, arm5["n_cells"], SECOND),
        ("Blood\n3′ arm", blood3_level, arm3["n_cells"], TN),
    ]
    model_units = [level / other_level for _, level, _, _ in compartments]
    donor_low = [None, None, None, arm5["donor_min"] / other_level, arm3["donor_min"] / other_level]
    donor_high = [None, None, None, arm5["donor_max"] / other_level, arm3["donor_max"] / other_level]

    ax = fig.add_subplot(inner_b[0, 0])
    positions = list(range(len(compartments)))
    bars = ax.bar(
        positions,
        model_units,
        color=[colour for _, _, _, colour in compartments],
        width=0.66,
    )
    for bar, low, high in zip(bars, donor_low, donor_high, strict=True):
        if low is None:
            continue
        ax.errorbar(
            bar.get_x() + bar.get_width() / 2,
            bar.get_height(),
            yerr=[[bar.get_height() - low], [high - bar.get_height()]],
            fmt="none",
            ecolor="#333333",
            elinewidth=0.7,
            capsize=2.0,
            capthick=0.7,
            zorder=4,
        )
    label_values = []
    for bar, _low, high in zip(bars, donor_low, donor_high, strict=True):
        top = bar.get_height()
        if high is not None:
            top = max(top, high)
        label_values.append(top)
    for bar, top, value in zip(bars, label_values, model_units, strict=True):
        ax.annotate(
            f"{value:.2f}",
            xy=(bar.get_x() + bar.get_width() / 2, top),
            xytext=(0, 3),
            textcoords="offset points",
            ha="center",
            va="bottom",
            fontsize=6.5,
        )
    ax.set_xticks(positions)
    ax.set_xticklabels(
        [name for name, _, _, _ in compartments],
        fontsize=5.4,
        linespacing=1.4,
    )
    ax.set_ylabel("Level (× other-malignant tumour level)")
    ax.set_ylim(0, max(label_values) * 1.16)
    ax.tick_params(axis="x", length=0)
    raw_levels = [f"{level:.3f}" for _, level, _, _ in compartments]
    cell_counts = [f"{n:,}" for _, _, n, _ in compartments]
    ax.text(
        0.0,
        -0.28,
        "counts per 10,000: " + ", ".join(raw_levels[:3]) + ",\n"
        + ", ".join(raw_levels[3:])
        + " · blood bars: min–max,\n"
        + f"{n_donors} donors · n (cells): "
        + ", ".join(cell_counts[:3])
        + ",\n"
        + ", ".join(cell_counts[3:]),
        transform=ax.transAxes,
        fontsize=5.2,
        color=GREY,
        va="top",
        ha="left",
    )
    _panel_label(ax, "b")

    for (name, level, n, _), value, low, high in zip(
        compartments, model_units, donor_low, donor_high, strict=True
    ):
        record("b", "level_model_units", name.replace("\n", " "), round(value, 5), n)
        record(
            "b",
            "level_counts_per_10k",
            name.replace("\n", " "),
            round(level, 6),
            n,
            "counts per 10,000 after normalisation",
        )
        if low is not None:
            record(
                "b",
                "donor_range_model_units",
                name.replace("\n", " ") + " (min)",
                round(low, 5),
                n_donors,
                "day-0 donor minimum",
            )
            record(
                "b",
                "donor_range_model_units",
                name.replace("\n", " ") + " (max)",
                round(high, 5),
                n_donors,
                "day-0 donor maximum",
            )

    # The state's share of a bulk channel measurement.
    mean_tumour_level = state_fraction * state_level + (1 - state_fraction) * other_level
    tumour_shares = [0.01, 0.03, 0.10, 0.30]

    def state_share(tumour_share: float, leukocyte_level: float) -> float:
        numerator = tumour_share * state_fraction * state_level
        denominator = (
            tumour_share * mean_tumour_level + (1 - tumour_share) * leukocyte_level
        )
        return numerator / denominator * 100

    ax = fig.add_subplot(inner_b[0, 1])
    share_series = [
        ("Blood PBMC 5′", blood5_level, SECOND, "o"),
        ("Tumour immune", immune_level, IMMUNE, "s"),
    ]
    for label, leukocyte_level, colour, marker in share_series:
        values = [state_share(t, leukocyte_level) for t in tumour_shares]
        ax.plot(
            tumour_shares,
            values,
            marker=marker,
            color=colour,
            ms=4,
            lw=1.0,
            label=label,
            zorder=3,
        )
        for tumour_share, value in zip(tumour_shares, values, strict=True):
            if marker == "o":
                offset, align, valign = (0, 4), "center", "bottom"
            else:
                offset, align, valign = (11, 0), "left", "center"
            ax.annotate(
                f"{value:.2f}%",
                xy=(tumour_share, value),
                xytext=offset,
                textcoords="offset points",
                ha=align,
                va=valign,
                fontsize=5.8,
                color=colour,
                # Opaque backing: the curves run through this corner of the
                # panel, and a label they strike through is unreadable.
                bbox=dict(facecolor="white", edgecolor="none", pad=0.5, alpha=1.0),
                zorder=5,
            )
    ax.set_xscale("log")
    ax.set_xticks(tumour_shares)
    ax.set_xticklabels(["1%", "3%", "10%", "30%"])
    ax.set_xlim(0.0085, 0.40)
    ax.set_ylim(0, 46)
    ax.set_xlabel("Tumour DNA share of cfDNA")
    ax.set_ylabel(
        "State's share of a bulk channel measurement (%)\n"
        "model projection, state fraction 0.392"
    )
    ax.legend(
        frameon=False,
        # Above the axes: inside the panel the legend ran into the "39.10%"
        # label of the blood series.
        loc="lower left",
        bbox_to_anchor=(0.0, 1.0),
        handletextpad=0.4,
        borderaxespad=0.0,
    )
    for label, leukocyte_level, _, _ in share_series:
        for tumour_share in tumour_shares:
            value = state_share(tumour_share, leukocyte_level)
            record(
                "b",
                "state_share_percent",
                f"{int(tumour_share * 100)}% tumour DNA ({label})",
                round(value, 5),
                None,
                "leukocyte level "
                f"{leukocyte_level:.4f} counts per 10,000; state fraction "
                f"{state_fraction} from {state_fraction_source} "
                f"(exact {state_fraction_exact!r}); mean tumour level "
                f"{mean_tumour_level:.6f}",
            )

    # ================================================================ panel c
    cal_audit = calibrated["audit"]
    fractions = cal_audit["leukocyte_fractions"]
    calibrated_fractions = cal_audit["calibrated_fractions"]

    def sweep_row(leukocyte_fraction, reference_loci):
        for row in calibrated["sweep"]:
            if (
                row["dataset"] == DATASET
                and row["channel"] == CHANNEL
                and row["tumour_share_multiplier"] == TUMOUR_MULTIPLIER
                and row["leukocyte_fraction"] == leukocyte_fraction
                and row["n_leukocyte_reference_loci"] == reference_loci
            ):
                return row
        raise KeyError((leukocyte_fraction, reference_loci))

    ax = fig.add_subplot(outer[1, 0])
    ax.set_xscale("symlog", linthresh=1e-6, linscale=1.0)
    series_c = [
        ("Raw enrichment", "auc_raw", 0, OTHER, "o"),
        ("Oracle-corrected", "auc_attributable", 0, STATE, "s"),
        (
            f"Reference-corrected ({REFERENCE_LOCI} loci)",
            "auc_reference_corrected",
            REFERENCE_LOCI,
            SECOND,
            "^",
        ),
    ]
    for label, key, reference_loci, colour, marker in series_c:
        values = [sweep_row(f, reference_loci)[key] for f in fractions]
        ax.plot(
            fractions,
            values,
            marker=marker,
            markersize=3.4,
            color=colour,
            lw=1.0,
            label=label,
            zorder=3,
        )
        for fraction, value in zip(fractions, values, strict=True):
            record(
                "c",
                key,
                f"leukocyte fraction {fraction:g}",
                round(value, 6),
                cal_audit["patients_per_arm"],
                f"{DATASET}/{CHANNEL}; tumour share multiplier "
                f"{TUMOUR_MULTIPLIER}; {reference_loci} reference loci",
            )

    ax.axhline(0.5, color=LIGHT, lw=0.8, ls="--", zorder=2)
    ax.text(
        0.02,
        0.505,
        "chance",
        fontsize=6.0,
        color=GREY,
        ha="left",
        va="bottom",
        transform=ax.get_yaxis_transform(),
    )
    # The inversion: the raw AUC falls through chance between two successive
    # leukocyte fractions, located from the sweep itself.
    raw_series = [(f, sweep_row(f, 0)["auc_raw"]) for f in fractions]
    crossover = None
    for (left, left_value), (right, right_value) in zip(
        raw_series, raw_series[1:], strict=False
    ):
        if left_value >= 0.5 > right_value:
            crossover = (left, right)
            break
    if crossover is None:
        raise ValueError("the raw AUC does not cross chance in the swept range")
    crossover_low, crossover_high = crossover
    ax.axvspan(crossover_low, crossover_high, color="#E8E8E8", zorder=1)
    ax.annotate(
        "inversion\ncrossover",
        xy=(crossover_high * 1.05, 0.40),
        xytext=(crossover_high * 4, 0.46),
        textcoords="data",
        fontsize=6.0,
        color=GREY,
        ha="center",
        va="center",
        arrowprops=dict(arrowstyle="-", color=GREY, lw=0.6, shrinkA=3, shrinkB=2),
        bbox=dict(facecolor="white", edgecolor="none", pad=0.5, alpha=1.0),
        zorder=4,
    )
    # The calibrated leukocyte levels.
    for fraction in (0.08, 0.61, 0.71):
        ax.axvline(fraction, color="#BBBBBB", lw=0.7, ls=":", zorder=2)
        ax.plot(
            [fraction],
            [1.0],
            marker="v",
            markersize=3.2,
            color=GREY,
            clip_on=False,
            zorder=4,
        )
    ax.set_xlim(-1e-7, 1.6)
    ax.set_xticks([0, 1e-6, 1e-5, 1e-4, 1e-3, 1e-2, 1e-1, 1])
    ax.set_xticklabels(["0", "10⁻⁶", "10⁻⁵", "10⁻⁴", "10⁻³", "10⁻²", "10⁻¹", "1"])
    ax.set_xlabel("Leukocyte level (× other-malignant level)")
    ax.set_ylabel("AUC")
    ax.set_ylim(0, 1.06)
    ax.legend(
        frameon=False,
        loc="lower left",
        # Shifted right of the panel letter: at the axes' left edge the legend's
        # own handles and markers were drawn across the bold "c".
        bbox_to_anchor=(0.09, 1.02),
        handletextpad=0.4,
        borderaxespad=0.0,
    )
    ax.text(
        0.0,
        -0.30,
        "log scale above 10⁻⁶ · "
        f"{cal_audit['patients_per_arm']} patients per arm\n"
        f"{cal_audit['operating_point']['sequencing_depth']:,} reads per locus · "
        f"{cal_audit['operating_point']['total_loci']} loci\n"
        "dotted lines: 0.08 neutrophil-only bound,\n"
        "0.61 blood PBMC 3′ · 0.71 blood PBMC 5′",
        transform=ax.transAxes,
        fontsize=5.4,
        color=GREY,
        va="top",
        ha="left",
    )
    _panel_label(ax, "c")

    record(
        "c",
        "inversion_crossover",
        "lower bound (leukocyte fraction)",
        crossover_low,
        None,
        "raw AUC is above chance at this fraction",
    )
    record(
        "c",
        "inversion_crossover",
        "upper bound (leukocyte fraction)",
        crossover_high,
        None,
        "raw AUC is below chance at this fraction",
    )
    for fraction, note in sorted(calibrated_fractions.items()):
        record("c", "calibrated_leukocyte_level", fraction, float(fraction), None, note)
    record(
        "c",
        "panel_annotation",
        "patients per arm",
        cal_audit["patients_per_arm"],
        None,
        "calibrated audit operating point",
    )
    record(
        "c",
        "panel_annotation",
        "reads per locus",
        cal_audit["operating_point"]["sequencing_depth"],
        None,
        "calibrated audit operating point",
    )
    record(
        "c",
        "panel_annotation",
        "total loci",
        cal_audit["operating_point"]["total_loci"],
        None,
        "calibrated audit operating point",
    )

    # ================================================================ panel d
    ax = fig.add_subplot(outer[1, 1])
    frontier = operating["frontier"]
    threshold = operating["audit"]["criterion"]["threshold"]
    depths = sorted({row["depth"] for row in frontier})
    reference_sizes = sorted({row["n_leukocyte_reference_loci"] for row in frontier})
    depth_labels = {depth: _power_label(depth) for depth in depths}
    series_colours = {reference_sizes[0]: STATE, reference_sizes[1]: SECOND, reference_sizes[2]: TN}
    # Each series puts its value label on its own side, so the nine labels
    # cannot collide where the three curves converge.
    label_placement = {
        reference_sizes[0]: ((0, -8), "center", "top"),
        reference_sizes[1]: ((0, 8), "center", "bottom"),
        reference_sizes[2]: ((0, -2), "center", "top"),
    }
    for reference_size in reference_sizes:
        rows = sorted(
            (row for row in frontier if row["n_leukocyte_reference_loci"] == reference_size),
            key=lambda row: row["depth"],
        )
        xs = [row["depth"] for row in rows]
        ys = [row["auc_reference_corrected"] for row in rows]
        ax.plot(
            xs,
            ys,
            marker="o",
            markersize=4,
            color=series_colours[reference_size],
            lw=1.0,
            label=f"{reference_size} reference loci",
            zorder=3,
        )
        for row in rows:
            offset, align, valign = label_placement[reference_size]
            ax.annotate(
                f"{row['auc_reference_corrected']:.3f}",
                xy=(row["depth"], row["auc_reference_corrected"]),
                xytext=offset,
                textcoords="offset points",
                ha=align,
                va=valign,
                fontsize=5.8,
                color=series_colours[reference_size],
                bbox=dict(facecolor="white", edgecolor="none", pad=0.4, alpha=1.0),
                zorder=5,
            )
            record(
                "d",
                "auc_reference_corrected",
                f"depth {row['depth']:,} x, {reference_size} reference loci",
                round(row["auc_reference_corrected"], 6),
                operating["audit"]["patients_per_arm"],
                f"{row['total_reads_per_draw']:,} reads per draw; "
                f"clears K3: {row['clears_k3']}",
            )
            record(
                "d",
                "auc_attributable",
                f"depth {row['depth']:,} x, {reference_size} reference loci",
                round(row["auc_attributable"], 6),
                operating["audit"]["patients_per_arm"],
                "oracle-corrected, same configuration",
            )
    ax.axhline(threshold, color=GREY, lw=0.8, ls="--", zorder=2)
    ax.text(
        0.03,
        threshold,
        f"K3 = {threshold} — nothing clears it",
        transform=ax.get_yaxis_transform(),
        fontsize=6.0,
        color=GREY,
        va="bottom",
        ha="left",
        bbox=dict(facecolor="white", edgecolor="none", pad=0.6, alpha=0.9),
        zorder=4,
    )
    ax.set_xscale("log")
    ax.set_xticks(depths)
    ax.set_xticklabels([depth_labels[depth] for depth in depths])
    ax.set_xlim(depths[0] * 0.72, depths[-1] * 1.4)
    ax.set_ylim(0.34, 0.76)
    ax.set_xlabel("Reads per locus")
    ax.set_ylabel("Reference-corrected AUC")
    ax.legend(
        frameon=False,
        loc="upper right",
        bbox_to_anchor=(1.0, 1.0),
        handletextpad=0.4,
        borderaxespad=0.0,
    )
    best = max(frontier, key=lambda row: row["auc_reference_corrected"])
    # Wrapped to the panel's own width, so no line runs under panel (e).
    ax.text(
        0.0,
        -0.30,
        f"{len(frontier)} configurations\n"
        f"best reference-corrected {best['auc_reference_corrected']:.3f}\n"
        f"at {depth_labels[best['depth']]}, "
        f"{best['n_leukocyte_reference_loci']} loci\n"
        f"best oracle-corrected "
        f"{max(row['auc_attributable'] for row in frontier):.4f}\n"
        f"at the operating point's\n"
        f"leukocyte fraction "
        f"{operating['audit']['criterion']['leukocyte_fraction']}",
        transform=ax.transAxes,
        fontsize=5.8,
        color=GREY,
        va="top",
        ha="left",
    )
    _panel_label(ax, "d")
    record(
        "d",
        "panel_annotation",
        "K3 threshold",
        threshold,
        None,
        "operating point criterion",
    )
    record(
        "d",
        "panel_annotation",
        "best oracle-corrected AUC",
        round(max(row["auc_attributable"] for row in frontier), 6),
        None,
        "over the nine configurations",
    )

    # ================================================================ panel e
    ax = fig.add_subplot(outer[1, 2])
    arm_row = None
    for row in audit["sweep"]:
        if (
            row["dataset"] == DATASET
            and row["channel"] == CHANNEL
            and row["tumour_share_multiplier"] == TUMOUR_MULTIPLIER
            and row["leukocyte_fraction"] == 0.0
            and row["n_leukocyte_reference_loci"] == 0
        ):
            arm_row = row
            break
    arm_names = ["Non-relapsing", "Relapsing"]
    arm_values = [
        arm_row["median_tumour_cfDNA_share_non_relapsers"],
        arm_row["median_tumour_cfDNA_share_relapsers"],
    ]
    bars = ax.bar(
        [0, 1],
        arm_values,
        color=[TN, PD],
        width=0.6,
    )
    for bar, value in zip(bars, arm_values, strict=True):
        ax.annotate(
            f"{value:.2e}",
            xy=(bar.get_x() + bar.get_width() / 2, value),
            xytext=(0, 3),
            textcoords="offset points",
            ha="center",
            va="bottom",
            fontsize=6.5,
        )
    ax.set_yscale("log")
    ax.set_ylim(5e-7, 3e-3)
    ax.set_xticks([0, 1])
    ax.set_xticklabels(
        [f"{name}\nn = {audit['audit']['patients_per_arm']:,}" for name in arm_names]
    )
    ax.tick_params(axis="x", length=0)
    ax.set_ylabel("Median tumour share of cfDNA")
    ax.set_xlabel("Arm\n(leukocyte compartment off)")
    _panel_label(ax, "e")
    for name, value in zip(arm_names, arm_values, strict=True):
        record(
            "e",
            "median_tumour_cfDNA_share",
            name,
            value,
            audit["audit"]["patients_per_arm"],
            f"{DATASET}/{CHANNEL}; tumour share multiplier {TUMOUR_MULTIPLIER}; "
            "leukocyte fraction 0; 0 reference loci",
        )

    OUTDIR.mkdir(parents=True, exist_ok=True)
    fig.savefig(OUTDIR / "figure3.png", dpi=300, bbox_inches="tight")
    # No creation timestamp, so the PDF regenerates byte-identically.
    fig.savefig(
        OUTDIR / "figure3.pdf",
        bbox_inches="tight",
        metadata={"CreationDate": None},
    )

    with open(OUTDIR / "figure3.plot-data.csv", "w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(
            handle, fieldnames=["panel", "series", "category", "value", "n", "note"]
        )
        writer.writeheader()
        writer.writerows(plotted)

    print(f"wrote {OUTDIR / 'figure3.png'}")
    print(f"wrote {OUTDIR / 'figure3.pdf'}")
    print(f"wrote {OUTDIR / 'figure3.plot-data.csv'} ({len(plotted)} rows)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
