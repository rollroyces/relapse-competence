#!/usr/bin/env python3
"""Figure 2 — the enrichment is not a copy-number effect and not an
independent transcriptional axis.

Reads ``results/kcnn4_copy_number/kcnn4_copy_number.json`` and
``results/driver_passenger_audit/driver_passenger_audit.json`` and writes a
four-panel figure (PNG preview, PDF publication file) plus the exact plotted
data as CSV. Nothing is recomputed here: every value on the figure is read
from the artefacts, so the figure cannot drift from the audits.

Panels
------
(a) Per-library copy-number fold: the KCNN4 locus, its +-50-gene
    neighbourhood and the genome-wide baseline (GSE353299, 16 libraries).
(b) Mean percentile of the KCNN4 locus among the control loci against the
    permutation null, with the small-cell cohort (GSE299684, 9 libraries).
(c) Within-state-cell association of channel detection with the basaloid
    programme score, in units of the permutation null's standard deviation
    (GSE353299, 9 libraries): the channel, KRT14 as the power control, KRT15
    as a second programme gene, and ACTB as the specificity control.
(d) Across-library Spearman correlation (GSE353299, 9 libraries) and the
    small-cell cohort (GSE299684, 5 libraries) with its failed specificity
    control.

Run
---
    python scripts/kcnn4_copy_number_figure2.py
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
COPY_NUMBER = REPO / "results" / "kcnn4_copy_number" / "kcnn4_copy_number.json"
DRIVER_PASSENGER = REPO / "results" / "driver_passenger_audit" / "driver_passenger_audit.json"
OUTDIR = REPO / "results" / "figures" / "figure2"

# Okabe-Ito colourblind-safe palette.
# The gene and the channel are the same object here, so they share a colour;
# the neighbourhood and the programme's power controls share the second
# series colour; the genome-wide baseline and the specificity control share
# the neutral grey; a second programme gene takes the green.
STATE = "#0072B2"
OTHER = "#7F7F7F"
SECOND = "#D55E00"
PROGRAMME = "#009E73"

NSCLC = "GSE353299"
SCLC = "GSE299684"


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


def _p_text(value: float) -> str:
    """A permutation p-value, as the manuscript quotes it."""
    return f"{value:.3f}"


def _role_note(figure_role: str, artefact_role: str) -> str:
    """The role as the figure labels it, with the artefact's own role when
    the two differ (the artefact's configured power control for GSE353299 is
    KRT14 alone, so it calls the second programme gene, KRT15, a candidate
    channel; the figure calls it a programme gene)."""
    if figure_role == artefact_role:
        return figure_role
    return f"{figure_role} [artefact role: {artefact_role}]"


def main() -> int:
    cn = json.loads(COPY_NUMBER.read_text(encoding="utf-8"))
    dp = json.loads(DRIVER_PASSENGER.read_text(encoding="utf-8"))

    window = cn["audit"]["window"]
    n_controls = cn["audit"]["n_control_loci"]
    n_permutations = cn["audit"]["permutations"]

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
    fig = plt.figure(figsize=(7.2, 8.4))
    outer = GridSpec(
        2, 2, figure=fig, hspace=0.62, wspace=0.58, height_ratios=[1.0, 1.12]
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
    cn_nsclc = cn["datasets"][NSCLC]["result"]
    cn_rows = cn_nsclc["per_library"]
    accessions = [row["accession"] for row in cn_rows]
    a_series = [
        ("KCNN4 locus", "fold_own", STATE, "median_fold_own", "o"),
        (
            f"±{window}-gene neighbourhood",
            "fold_neighbourhood",
            SECOND,
            "median_fold_neighbourhood",
            "s",
        ),
        (
            "Genome-wide baseline",
            "fold_genome_baseline",
            OTHER,
            "median_fold_genome_baseline",
            "^",
        ),
    ]
    n_a = len(cn_rows)

    ax = fig.add_subplot(outer[0, 0])
    dodge = 0.17
    for index, (name, key, colour, median_key, marker) in enumerate(a_series):
        offset = (index - 1) * dodge
        values = [row[key] for row in cn_rows]
        median = cn_nsclc["summary"][median_key]
        ax.plot(
            [position + offset for position in range(n_a)],
            values,
            marker=marker,
            ls="none",
            color=colour,
            ms=4.6,
            markeredgecolor="white",
            markeredgewidth=0.4,
            zorder=3,
            label=f"{name} (median ×{median:.2f})",
        )
        for accession, value in zip(accessions, values, strict=True):
            record(
                "a",
                key,
                accession,
                round(value, 5),
                n_a,
                "state / other malignant abundance ratio",
            )
        record(
            "a",
            median_key,
            "GSE353299",
            round(median, 5),
            n_a,
            f"median of {name}, shown in the legend",
        )
    ax.axhline(1.0, color="#666666", lw=0.8, ls="--", zorder=2)
    ax.annotate(
        "1.0",
        xy=(n_a - 0.35, 1.0),
        xytext=(0, 2),
        textcoords="offset points",
        fontsize=6,
        color="#666666",
        ha="left",
        va="bottom",
    )
    ax.set_yscale("log")
    ax.set_yticks([0.25, 0.5, 1, 2, 5, 10, 20, 40])
    ax.set_yticklabels(["0.25", "0.5", "1", "2", "5", "10", "20", "40"])
    ax.set_ylim(0.22, 48)
    ax.set_xlim(-0.7, n_a - 0.2)
    ax.set_xticks(range(n_a))
    ax.set_xticklabels(accessions, rotation=90, fontsize=5.5)
    ax.set_xlabel(f"Library ({NSCLC}, n = {n_a} libraries)")
    ax.set_ylabel("Abundance ratio (state / other malignant)")
    ax.legend(
        frameon=False,
        loc="lower left",
        bbox_to_anchor=(0.06, 1.02),
        handletextpad=0.4,
        borderaxespad=0.0,
    )
    _panel_label(ax, "a")
    ax.annotate(
        "the neighbourhood rises more than\n"
        f"the gene in "
        f"{cn_nsclc['summary']['libraries_where_the_neighbourhood_rises_more_than_the_gene']} "
        f"of {n_a} libraries",
        xy=(0.99, 0.05),
        xycoords="axes fraction",
        fontsize=6,
        color="#666666",
        ha="right",
        va="bottom",
        linespacing=1.3,
    )

    # ---------------------------------------------------------------- panel b
    b_cohorts = [
        ("NSCLC", NSCLC, cn["datasets"][NSCLC]["n_libraries"]),
        ("Small cell", SCLC, cn["datasets"][SCLC]["n_libraries"]),
    ]
    ax = fig.add_subplot(outer[0, 1])
    b_ticks: list[float] = []
    b_labels: list[str] = []
    for index, (label, accession, n_libs) in enumerate(b_cohorts):
        result = cn["datasets"][accession]["result"]
        observed = result["mean_percentile_among_control_loci"]
        null_mean = result["null_mean"]
        null_sd = result["null_sd"]
        p_value = result["permutation_p"]
        # The label states the denominator of the plotted mean percentile,
        # which the artefact averages over every library of the cohort
        # (16 of 16 for GSE353299, where the comparable count coincides; 9 of
        # 9 for GSE299684, whose 8 comparable libraries are the denominator
        # of the fold comparison instead). Both counts come from the
        # artefact's own summary, not from a literal.
        n_summary = result["summary"]["n_libraries"]
        x_null = index
        x_observed = index + 0.24
        ax.errorbar(
            x_null,
            null_mean,
            yerr=null_sd,
            fmt="s",
            color=OTHER,
            ms=4,
            capsize=3,
            elinewidth=1.0,
            zorder=2,
            label="Permutation null (mean ± SD)" if index == 0 else None,
        )
        ax.plot(
            [x_observed],
            [observed],
            "D",
            color=STATE,
            ms=5.5,
            markeredgecolor="white",
            markeredgewidth=0.5,
            zorder=3,
            label="Observed mean percentile" if index == 0 else None,
        )
        ax.annotate(
            f"{observed:.3f}",
            xy=(x_observed, observed),
            xytext=(0, 6),
            textcoords="offset points",
            ha="center",
            va="bottom",
            fontsize=6.5,
            color=STATE,
        )
        ax.annotate(
            f"{null_mean:.3f} ± {null_sd:.3f}\np = {_p_text(p_value)}",
            xy=(x_null, null_mean - null_sd),
            xytext=(0, -3),
            textcoords="offset points",
            ha="center",
            va="top",
            fontsize=6,
            color="#666666",
        )
        b_ticks.append(index + 0.12)
        b_labels.append(f"{label}\nn = {n_summary} libraries")
        ax.set_xticks(b_ticks)
        ax.set_xticklabels(b_labels)
        record(
            "b",
            "mean_percentile_among_control_loci",
            label,
            round(observed, 5),
            n_libs,
            f"mean over {n_libs} libraries, {n_controls} control loci",
        )
        record("b", "null_mean", label, round(null_mean, 5), n_permutations, "permutation null")
        record("b", "null_sd", label, round(null_sd, 5), n_permutations, "permutation null")
        record("b", "permutation_p", label, round(p_value, 6), n_permutations, "permutation null")
    ax.set_ylim(0, 0.78)
    ax.set_xlim(-0.55, 1.55)
    ax.set_ylabel(f"Mean percentile among {n_controls} control loci")
    ax.legend(
        frameon=False,
        loc="lower left",
        bbox_to_anchor=(0.09, 1.02),
        handletextpad=0.4,
        borderaxespad=0.0,
    )
    _panel_label(ax, "b")

    # ---------------------------------------------------------------- panel c
    dp_nsclc = dp["datasets"][NSCLC]["tests"]
    c_genes = [
        ("KCNN4", "channel", STATE),
        ("KRT14", "power control", SECOND),
        ("KRT15", "programme gene", PROGRAMME),
        ("ACTB", "specificity control", OTHER),
    ]
    ax = fig.add_subplot(outer[1, 0])
    c_handles: list[object] = []
    c_labels: list[str] = []
    for index, (gene, role, colour) in enumerate(c_genes):
        within = dp_nsclc[gene]["within_state_cells"]
        effect = within["effect_in_null_sd"]
        z_value = within["stouffer_z"]
        p_value = within["permutation_p"]
        n_libs = within["n_libraries"]
        bars = ax.bar(index, effect, color=colour, width=0.6, zorder=2, label=role)
        c_handles.append(bars)
        c_labels.append(role)
        if effect >= 0:
            ax.annotate(
                f"{effect:.2f}",
                xy=(index, effect),
                xytext=(0, 2),
                textcoords="offset points",
                ha="center",
                va="bottom",
                fontsize=6.5,
            )
        else:
            ax.annotate(
                f"{effect:.2f}",
                xy=(index, effect),
                xytext=(0, -2),
                textcoords="offset points",
                ha="center",
                va="top",
                fontsize=6.5,
            )
        block_y = effect if effect > 0 else 0.0
        role_note = _role_note(role, dp_nsclc[gene]["role"])
        ax.annotate(
            f"z = {z_value:.2f}\np = {_p_text(p_value)}\nn = {n_libs}",
            xy=(index, block_y),
            xytext=(0, 11),
            textcoords="offset points",
            ha="center",
            va="bottom",
            fontsize=5.5,
            color="#444444",
            linespacing=1.25,
        )
        record("c", "effect_in_null_sd", gene, round(effect, 5), n_libs, role_note)
        record("c", "stouffer_z", gene, round(z_value, 5), n_libs, role_note)
        record("c", "permutation_p", gene, round(p_value, 6), n_libs, role_note)
    ax.axhline(0.0, color="#666666", lw=0.8, zorder=1)
    ax.set_ylim(-12, 76)
    ax.set_xlim(-0.6, len(c_genes) - 0.4)
    ax.set_xticks(range(len(c_genes)))
    ax.set_xticklabels([gene for gene, _, _ in c_genes])
    ax.set_ylabel("Within-state-cell effect (permutation-null SD)")
    ax.set_xlabel("Channel and controls, GSE353299")
    role_handles: dict[str, object] = {}
    for (gene, role, colour), bars in zip(c_genes, c_handles, strict=True):
        role_handles.setdefault(role, bars[0])
    ax.legend(
        role_handles.values(),
        list(role_handles),
        frameon=False,
        loc="lower left",
        bbox_to_anchor=(0.09, 1.02),
        handletextpad=0.4,
        borderaxespad=0.0,
    )
    _panel_label(ax, "c")

    # ---------------------------------------------------------------- panel d
    inner_d = GridSpecFromSubplotSpec(2, 1, subplot_spec=outer[1, 1], hspace=0.95)
    dp_nsclc_libraries = dp["datasets"][NSCLC]["libraries"]
    across = dp_nsclc["KCNN4"]["across_libraries"]

    ax = fig.add_subplot(inner_d[0])
    for library in dp_nsclc_libraries:
        strength = library["programme_strength"]
        fold = library["folds"]["KCNN4"]["linear_fold"]
        ax.plot(
            strength,
            fold,
            "o",
            color=STATE,
            ms=4.6,
            markeredgecolor="white",
            markeredgewidth=0.4,
            zorder=3,
        )
        record(
            "d",
            "kcnn4_fold_vs_programme_strength",
            library["accession"],
            round(fold, 5),
            across["n_libraries"],
            f"programme strength {strength:.4f}",
        )
    ax.set_yscale("log", base=2)
    ax.set_yticks([1, 2, 4, 8, 16, 32])
    ax.set_yticklabels(["1", "2", "4", "8", "16", "32"])
    ax.set_ylim(0.85, 48)
    ax.axhline(1.0, color="#666666", lw=0.8, ls="--", zorder=2)
    ax.set_xlabel("Basaloid programme strength (log₂)")
    ax.set_ylabel("KCNN4 fold (state / other)")
    ax.annotate(
        f"{NSCLC}, n = {across['n_libraries']} libraries\n"
        f"Spearman ρ = {across['spearman_rho_vs_programme_strength']:.3f}, "
        f"p = {_p_text(across['permutation_p'])}",
        xy=(1.0, 1.02),
        xycoords="axes fraction",
        fontsize=6.5,
        color="#333333",
        ha="right",
        va="bottom",
        linespacing=1.3,
    )
    _panel_label(ax, "d")
    record(
        "d",
        "spearman_rho_vs_programme_strength",
        "KCNN4",
        round(across["spearman_rho_vs_programme_strength"], 5),
        across["n_libraries"],
        f"{NSCLC} across libraries",
    )
    record(
        "d",
        "across_libraries_permutation_p",
        "KCNN4",
        round(across["permutation_p"], 6),
        across["n_libraries"],
        f"{NSCLC} across libraries",
    )

    dp_sclc = dp["datasets"][SCLC]["tests"]
    d2_genes = [
        ("KCNN4", "channel", STATE),
        ("CD276", "power control", SECOND),
        ("ACTB", "specificity control", OTHER),
    ]
    ax = fig.add_subplot(inner_d[1])
    for index, (gene, role, colour) in enumerate(d2_genes):
        within = dp_sclc[gene]["within_state_cells"]
        effect = within["effect_in_null_sd"]
        z_value = within["stouffer_z"]
        p_value = within["permutation_p"]
        n_libs = within["n_libraries"]
        ax.barh(index, effect, color=colour, height=0.55, zorder=2)
        ax.annotate(
            f"{effect:.2f}",
            xy=(effect, index),
            xytext=(3, 0),
            textcoords="offset points",
            ha="left",
            va="center",
            fontsize=6.5,
        )
        role_note = _role_note(role, dp_sclc[gene]["role"])
        record("d", "sclc_effect_in_null_sd", gene, round(effect, 5), n_libs, role_note)
        record("d", "sclc_stouffer_z", gene, round(z_value, 5), n_libs, role_note)
        record("d", "sclc_permutation_p", gene, round(p_value, 6), n_libs, role_note)
    ax.set_ylim(-0.6, 2.6)
    ax.set_xlim(0, 24)
    ax.set_yticks(range(len(d2_genes)))
    ax.set_yticklabels([f"{gene}\n{role}" for gene, role, _ in d2_genes], fontsize=6.5)
    ax.set_xlabel("Within-state-cell effect (permutation-null SD)")
    ax.annotate(
        f"{SCLC}, n = {dp['datasets'][SCLC]['n_libraries']} libraries\n"
        "the specificity control is found too\n"
        f"(ACTB z = {dp_sclc['ACTB']['within_state_cells']['stouffer_z']:.2f}, "
        f"p = {_p_text(dp_sclc['ACTB']['within_state_cells']['permutation_p'])}, "
        f"n = {dp_sclc['ACTB']['within_state_cells']['n_libraries']}),\n"
        "so the cohort is uninterpretable",
        xy=(0.0, 1.02),
        xycoords="axes fraction",
        fontsize=5.5,
        color="#333333",
        ha="left",
        va="bottom",
        linespacing=1.3,
    )
    OUTDIR.mkdir(parents=True, exist_ok=True)
    fig.savefig(OUTDIR / "figure2.png", dpi=300, bbox_inches="tight")
    # No creation timestamp, so the PDF regenerates byte-identically.
    fig.savefig(
        OUTDIR / "figure2.pdf",
        bbox_inches="tight",
        metadata={"CreationDate": None},
    )

    with open(OUTDIR / "figure2.plot-data.csv", "w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(
            handle, fieldnames=["panel", "series", "category", "value", "n", "note"]
        )
        writer.writeheader()
        writer.writerows(plotted)

    print(f"wrote {OUTDIR/'figure2.png'}")
    print(f"wrote {OUTDIR/'figure2.pdf'}")
    print(f"wrote {OUTDIR/'figure2.plot-data.csv'} ({len(plotted)} rows)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
