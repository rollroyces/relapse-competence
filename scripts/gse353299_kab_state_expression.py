#!/usr/bin/env python3
"""The KAB-restricted re-analysis: the source study's own state definition.

The state-expression audit defines the state as KRT17+ malignant cells. The
source study of GSE353299 defines its drug-tolerant persister population as
**KRT17+KRT5-** aberrant basaloid cells. The two gates are not the same
population, and the manuscript says so; this script runs the source study's
gate so the difference stops being a caveat and becomes a measurement.

The gate here is KRT17 with at least one raw transcript **and** no KRT5
transcript, mirrored on the primary definition's own use of raw counts. Two
robustness variants are reported: at least two KRT17 transcripts, and a
comparator restricted to KRT17-KRT5- malignant cells, which removes the
KRT17+KRT5+ cells from the other arm instead of leaving them in it.

Nothing committed is modified. The committed KRT17+ result is recomputed here
as a **control**: if this script does not reproduce the committed state counts
and KCNN4 statistics exactly, the KAB numbers are not comparable with them.

    python scripts/gse353299_kab_state_expression.py \
        --datadir data/gse353299 --outdir results/gse353299_kab

Outputs
-------
    results/gse353299_kab/state_expression_kab.json
    results/gse353299_kab/per_library_kab.tsv
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import sys
from datetime import UTC, datetime
from pathlib import Path

import numpy as np

REPO = Path(__file__).resolve().parents[1]

#: The committed artefact whose primary definition this script must reproduce.
COMMITTED_ARTEFACT = "results/gse353299/state_expression.json"


def _load_nsclc_module():
    """The committed NSCLC script, for its constants and its core machinery."""
    spec = importlib.util.spec_from_file_location(
        "gse353299_state_expression", REPO / "scripts" / "gse353299_state_expression.py"
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


nsclc = _load_nsclc_module()
core = nsclc.core
CHANNELS = nsclc.CHANNELS
BASALOID_MARKERS = nsclc.BASALOID_MARKERS
STATE_GENE = nsclc.STATE_GENE
TIMEPOINT_ORDER = nsclc.TIMEPOINT_ORDER

#: The second gate gene. The source study's population is KRT17+KRT5-.
EXCLUSION_GENE = "KRT5"

#: The basaloid programme with the exclusion gene removed: KRT5 is zero by
#: construction in the state, so validating on it would be circular.
BASALOID_MARKERS_EX_KRT5: tuple[str, ...] = tuple(
    g for g in BASALOID_MARKERS if g != EXCLUSION_GENE
)

CONTROL_GENES: tuple[str, ...] = ("PTPRC", "ACTB", "EPCAM", "KRT8")

#: The definitions this script reports. ``comparator`` names the other arm.
DEFINITIONS: tuple[tuple[str, str, str], ...] = (
    (
        "kab",
        "KRT17 with at least one transcript and no KRT5 transcript",
        "all other malignant cells",
    ),
    (
        "kab_two_transcripts",
        "KRT17 with at least two transcripts and no KRT5 transcript",
        "all other malignant cells",
    ),
    (
        "kab_vs_double_negative",
        "KRT17 with at least one transcript and no KRT5 transcript",
        "KRT17-KRT5- malignant cells only",
    ),
)

#: A per-library fold is flagged stable at 30 or more state cells, as the
#: committed per-library audit does.
FOLD_STABLE_MIN_STATE_CELLS = 30


def _close(a: float | None, b: float | None) -> bool:
    if a is None or b is None:
        return a is b
    return abs(a - b) <= max(1e-12, 1e-9 * abs(b))


def kab_masks(
    definition: str,
    labels: np.ndarray,
    krt17_counts: np.ndarray,
    krt5_counts: np.ndarray,
) -> tuple[np.ndarray, np.ndarray]:
    """(state-positive, comparator) masks among malignant cells."""
    malignant = labels == "malignant"
    threshold = 2 if definition == "kab_two_transcripts" else 1
    positive = malignant & (krt17_counts >= threshold) & (krt5_counts == 0)
    if definition == "kab_vs_double_negative":
        negative = malignant & (krt17_counts == 0) & (krt5_counts == 0)
    else:
        negative = malignant & ~positive
    return positive, negative


def _channel_rows(
    values: dict[str, np.ndarray],
    positive: np.ndarray,
    negative: np.ndarray,
    immune: np.ndarray,
) -> list[dict]:
    rows: list[dict] = []
    pvalues: list[float] = []
    for gene in CHANNELS:
        series = values.get(gene)
        if series is None:
            rows.append({"gene": gene, "status": "not_detected_in_any_sample"})
            continue
        stats = core.channel_statistics(series, positive, negative, immune)
        rows.append({"gene": gene, **stats})
        if stats.get("status") == "ok":
            pvalues.append(stats["mannwhitney_p"])
    adjusted = core.benjamini_hochberg(pvalues)
    for row, q in zip(rows, adjusted, strict=False):
        if row.get("status") == "ok":
            row["mannwhitney_p_fdr"] = q
    return rows


def _validation(
    values: dict[str, np.ndarray],
    positive: np.ndarray,
    negative: np.ndarray,
    markers: tuple[str, ...],
) -> dict:
    present = [g for g in markers if g in values]
    if not present or not positive.any() or not negative.any():
        return {"markers": list(present), "mean_state_positive": None, "mean_state_negative": None}
    state_mean = float(np.mean([values[g][positive].mean() for g in present]))
    other_mean = float(np.mean([values[g][negative].mean() for g in present]))
    return {
        "markers": present,
        "mean_state_positive": state_mean,
        "mean_state_negative": other_mean,
        "enriched_in_state": bool(state_mean > other_mean),
        "per_marker": {
            g: {
                "mean_state_positive": float(values[g][positive].mean()),
                "mean_state_negative": float(values[g][negative].mean()),
                "detection_state_positive": float((values[g][positive] > 0).mean()),
                "detection_state_negative": float((values[g][negative] > 0).mean()),
            }
            for g in present
        },
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--datadir", default="data/gse353299")
    parser.add_argument("--outdir", default="results/gse353299_kab")
    parser.add_argument("--samples", default="", help="comma-separated accessions")
    args = parser.parse_args(argv)

    datadir = Path(args.datadir)
    outdir = REPO / args.outdir
    outdir.mkdir(parents=True, exist_ok=True)

    manifest_path = datadir / "manifest.tsv"
    if not manifest_path.exists():
        print(f"manifest not found: {manifest_path}", file=sys.stderr)
        return 1
    manifest: list[dict] = []
    for line in manifest_path.read_text(encoding="utf-8").splitlines()[1:]:
        parts = line.split("\t")
        manifest.append(
            {
                "accession": parts[0],
                "file_prefix": parts[1],
                "title": parts[2],
                "tissue": parts[3],
                "treatment": parts[4],
                "genotype": parts[5] if len(parts) > 5 else "",
                "cell_type": parts[6] if len(parts) > 6 else "",
                "filename_mismatch": len(parts) > 7 and parts[7].strip().lower() == "yes",
            }
        )
    if args.samples:
        wanted = {s.strip() for s in args.samples.split(",")}
        manifest = [m for m in manifest if m["accession"] in wanted]

    pooled: dict[str, list[np.ndarray]] = {
        "labels": [],
        "krt17_counts": [],
        "krt5_counts": [],
        "sample": [],
        "treatment": [],
    }
    tracked = list(CHANNELS) + list(BASALOID_MARKERS) + list(CONTROL_GENES)
    for gene in tracked:
        pooled[gene] = []

    gate_genes_present: dict[str, dict[str, bool]] = {}

    for record in manifest:
        accession = record["accession"]
        gene_names, raw = core.read_sample(datadir, accession, record["file_prefix"])
        gene_index = {g: i for i, g in enumerate(gene_names)}
        keep = core.qc_filter(raw, gene_names)
        if len(keep) == 0:
            print(f"{accession}: no cells passed QC", flush=True)
            continue
        # A missing gate gene would silently make every cell pass the
        # exclusion, so its presence is recorded rather than assumed.
        gate_genes_present[accession] = {
            STATE_GENE: STATE_GENE in gene_index,
            EXCLUSION_GENE: EXCLUSION_GENE in gene_index,
        }
        if not gate_genes_present[accession][EXCLUSION_GENE]:
            print(
                f"  WARNING {accession}: {EXCLUSION_GENE} absent from the "
                f"feature list; every cell would pass the exclusion",
                flush=True,
            )
        raw = raw[:, keep]
        matrix = core.normalise(raw)
        labels = nsclc.assign_cell_types(matrix, gene_index)
        krt17_counts = core.raw_counts(raw, gene_index, STATE_GENE)
        krt5_counts = core.raw_counts(raw, gene_index, EXCLUSION_GENE)

        pooled["labels"].append(labels)
        pooled["krt17_counts"].append(krt17_counts)
        pooled["krt5_counts"].append(krt5_counts)
        pooled["sample"].append(np.full(matrix.shape[1], accession, dtype=object))
        pooled["treatment"].append(
            np.full(matrix.shape[1], record["treatment"].strip().lower(), dtype=object)
        )
        for gene in tracked:
            pooled[gene].append(core.gene_values(matrix, gene_index, gene))

        malignant = labels == "malignant"
        kab = malignant & (krt17_counts >= 1) & (krt5_counts == 0)
        print(
            f"{accession} ({record['treatment']}): {matrix.shape[1]} cells, "
            f"malignant={int(malignant.sum())}, KRT17+={int((malignant & (krt17_counts >= 1)).sum())}, "
            f"KRT17+KRT5-={int(kab.sum())}",
            flush=True,
        )

    if not pooled["labels"]:
        print("no samples could be read", file=sys.stderr)
        return 1

    labels = np.concatenate(pooled["labels"])
    krt17_counts = np.concatenate(pooled["krt17_counts"])
    krt5_counts = np.concatenate(pooled["krt5_counts"])
    sample_of = np.concatenate(pooled["sample"])
    treatment_of = np.concatenate(pooled["treatment"])
    values = {
        gene: np.concatenate(parts)
        for gene, parts in pooled.items()
        if gene not in ("labels", "krt17_counts", "krt5_counts", "sample", "treatment")
    }
    immune = np.isin(labels, ["t_nk", "myeloid", "b_plasma"])
    accessions = sorted(set(sample_of.tolist()))
    malignant = labels == "malignant"

    # --- control: the committed KRT17+ definition, recomputed here ---
    committed_path = REPO / COMMITTED_ARTEFACT
    control: dict = {"note": "", "checks": [], "all_match": False}
    if committed_path.exists():
        committed = json.loads(committed_path.read_text())
        primary = next(
            s
            for s in committed["state_definition_sweep"]
            if s["definition"] == committed["audit"]["primary_definition"]
        )
        committed_kcnn4 = next(
            r for r in primary["channels"] if r["gene"] == "KCNN4"
        )
        positive = malignant & (krt17_counts >= 1)
        negative = malignant & ~positive
        control_rows = _channel_rows(values, positive, negative, immune)
        recomputed = next(r for r in control_rows if r["gene"] == "KCNN4")
        checks = [
            ("cells_n_qc_passed", int(labels.shape[0]), committed["cells"]["n_qc_passed"]),
            ("n_state_positive", int(positive.sum()), primary["n_state_positive"]),
            ("n_state_negative", int(negative.sum()), primary["n_state_negative"]),
            (
                "kcnn4_detection_state_positive",
                recomputed.get("detection_yap1_positive"),
                committed_kcnn4.get("detection_yap1_positive"),
            ),
            (
                "kcnn4_detection_state_negative",
                recomputed.get("detection_yap1_negative"),
                committed_kcnn4.get("detection_yap1_negative"),
            ),
            (
                "kcnn4_detection_ratio",
                recomputed.get("detection_ratio_vs_yap1negative"),
                committed_kcnn4.get("detection_ratio_vs_yap1negative"),
            ),
            (
                "kcnn4_linear_fold",
                recomputed.get("linear_fold_vs_yap1negative"),
                committed_kcnn4.get("linear_fold_vs_yap1negative"),
            ),
            (
                "kcnn4_mannwhitney_p",
                recomputed.get("mannwhitney_p"),
                committed_kcnn4.get("mannwhitney_p"),
            ),
            (
                "kcnn4_mannwhitney_p_fdr",
                recomputed.get("mannwhitney_p_fdr"),
                committed_kcnn4.get("mannwhitney_p_fdr"),
            ),
        ]
        entries = []
        for name, mine, theirs in checks:
            if isinstance(mine, (int, float)) and isinstance(theirs, (int, float)):
                ok = _close(float(mine), float(theirs))
            else:
                ok = mine == theirs
            entries.append(
                {
                    "check": name,
                    "recomputed": mine,
                    "committed": theirs,
                    "matches": bool(ok),
                }
            )
            print(f"control {name}: {mine} vs committed {theirs} -> {'MATCH' if ok else 'MISMATCH'}")
        control = {
            "note": (
                "The committed KRT17+ definition, recomputed on this script's "
                "code path. If any check fails, the KAB numbers are not "
                "comparable with the committed artefact."
            ),
            "checks": entries,
            "all_match": all(e["matches"] for e in entries),
        }
        if not control["all_match"]:
            print(
                "the committed KRT17+ result was not reproduced; the KAB "
                "numbers are not comparable with it",
                file=sys.stderr,
            )
            return 1
    else:
        print(f"committed artefact not found: {committed_path}", file=sys.stderr)
        return 1

    # --- composition of the two gates among malignant cells ---
    composition = {
        "n_malignant": int(malignant.sum()),
        "n_krt17_positive": int((malignant & (krt17_counts >= 1)).sum()),
        "n_krt17_positive_krt5_positive": int(
            (malignant & (krt17_counts >= 1) & (krt5_counts >= 1)).sum()
        ),
        "n_krt17_positive_krt5_negative": int(
            (malignant & (krt17_counts >= 1) & (krt5_counts == 0)).sum()
        ),
        "n_krt17_negative_krt5_positive": int(
            (malignant & (krt17_counts == 0) & (krt5_counts >= 1)).sum()
        ),
        "n_krt17_negative_krt5_negative": int(
            (malignant & (krt17_counts == 0) & (krt5_counts == 0)).sum()
        ),
        "note": (
            "The source study's gate removes the KRT17+KRT5+ cells from the "
            "state and leaves them in the comparator."
        ),
    }

    # --- the definitions ---
    definitions: list[dict] = []
    for name, description, comparator in DEFINITIONS:
        positive, negative = kab_masks(name, labels, krt17_counts, krt5_counts)
        definitions.append(
            {
                "definition": name,
                "description": description,
                "comparator": comparator,
                "n_state_positive": int(positive.sum()),
                "n_state_negative": int(negative.sum()),
                "state_validation_ex_krt5": _validation(
                    values, positive, negative, BASALOID_MARKERS_EX_KRT5
                ),
                "state_validation_all_basaloid": _validation(
                    values, positive, negative, BASALOID_MARKERS
                ),
                "channels": _channel_rows(values, positive, negative, immune),
                "controls": [
                    {"gene": gene, **core.channel_statistics(values[gene], positive, negative, immune)}
                    for gene in CONTROL_GENES
                    if gene in values
                ],
            }
        )

    # --- per library ---
    per_library: list[dict] = []
    for accession in accessions:
        in_sample = sample_of == accession
        positive, negative = kab_masks("kab", labels, krt17_counts, krt5_counts)
        malignant_in = in_sample & malignant
        row: dict = {
            "accession": accession,
            "treatment": treatment_of[in_sample][0],
            "n_cells_qc": int(in_sample.sum()),
            "n_malignant": int(malignant_in.sum()),
            "n_state_positive": int((in_sample & positive).sum()),
            "n_state_negative": int((in_sample & negative).sum()),
            "state_positive_fraction_of_malignant": (
                float((in_sample & positive).sum() / malignant_in.sum())
                if malignant_in.sum()
                else None
            ),
            "n_krt17_positive": int((malignant_in & (krt17_counts >= 1)).sum()),
            "channels": {},
        }
        for gene in CHANNELS:
            series = values.get(gene)
            if series is None:
                continue
            stats = core.channel_statistics(
                series, in_sample & positive, in_sample & negative, in_sample & immune
            )
            row["channels"][gene] = {
                "status": stats.get("status"),
                "linear_fold": stats.get("linear_fold_vs_yap1negative"),
                "detection_ratio": stats.get("detection_ratio_vs_yap1negative"),
                "linear_mean_state": stats.get("linear_mean_yap1_positive"),
                "linear_mean_other": stats.get("linear_mean_yap1_negative"),
                "detection_state": stats.get("detection_yap1_positive"),
                "detection_other": stats.get("detection_yap1_negative"),
                "mannwhitney_p": stats.get("mannwhitney_p"),
                "n_state_cells": stats.get("n_yap1_positive"),
                "n_other_cells": stats.get("n_yap1_negative"),
                "fold_stable": bool(
                    stats.get("n_yap1_positive", 0) >= FOLD_STABLE_MIN_STATE_CELLS
                ),
            }
        per_library.append(row)

    # --- per timepoint ---
    positive, negative = kab_masks("kab", labels, krt17_counts, krt5_counts)
    per_timepoint: list[dict] = []
    for timepoint in TIMEPOINT_ORDER:
        mask = treatment_of == timepoint
        if not mask.any():
            continue
        entry: dict = {
            "treatment": timepoint,
            "n_libraries": len(set(sample_of[mask].tolist())),
            "n_cells": int(mask.sum()),
            "n_malignant": int((mask & malignant).sum()),
            "n_state_positive": int((mask & positive).sum()),
            "state_positive_fraction_of_malignant": (
                float((mask & positive).sum() / (mask & malignant).sum())
                if (mask & malignant).sum()
                else None
            ),
            "n_krt17_positive": int((mask & malignant & (krt17_counts >= 1)).sum()),
            "channels": {},
        }
        for gene in CHANNELS:
            series = values.get(gene)
            if series is None:
                continue
            stats = core.channel_statistics(
                series, mask & positive, mask & negative, mask & immune
            )
            entry["channels"][gene] = {
                "detection_state_positive": stats.get("detection_yap1_positive"),
                "detection_state_negative": stats.get("detection_yap1_negative"),
                "detection_ratio": stats.get("detection_ratio_vs_yap1negative"),
                "mannwhitney_p": stats.get("mannwhitney_p"),
            }
        per_timepoint.append(entry)

    # --- leave one library out ---
    leave_one_out: dict[str, dict] = {}
    for gene in CHANNELS:
        series = values.get(gene)
        if series is None:
            continue
        ratios: list[float | None] = []
        pvalues: list[float | None] = []
        for accession in accessions:
            keep = sample_of != accession
            stats = core.channel_statistics(
                series, keep & positive, keep & negative, keep & immune
            )
            ratios.append(stats.get("detection_ratio_vs_yap1negative"))
            pvalues.append(stats.get("mannwhitney_p"))
        usable = [r for r in ratios if r is not None]
        leave_one_out[gene] = {
            "detection_ratio_leaving_one_sample_out": {
                accession: ratio for accession, ratio in zip(accessions, ratios, strict=True)
            },
            "min_ratio": min(usable) if usable else None,
            "max_ratio": max(usable) if usable else None,
            "n_samples_with_ratio_above_one": sum(1 for r in usable if r > 1),
            "n_samples_with_ratio_below_one": sum(1 for r in usable if r < 1),
            "sign_is_stable": (
                all(r > 1 for r in usable) or all(r < 1 for r in usable)
            )
            if usable
            else None,
            "max_p_leaving_one_out": max(
                (p for p in pvalues if p is not None), default=None
            ),
        }

    payload = {
        "audit": {
            "id": "gse353299-kab-state-expression-2026-12",
            "generated_by": "scripts/gse353299_kab_state_expression.py",
            "generated_at": datetime.now(UTC).isoformat(),
            "dataset": "GSE353299",
            "state_definition": (
                "KRT17+KRT5- malignant cells, the source study's own definition "
                "of its drug-tolerant persister population, mirrored on the "
                "committed gate's use of raw transcript counts."
            ),
            "exclusion_gene": EXCLUSION_GENE,
            "definitions": [name for name, _, _ in DEFINITIONS],
            "channels": list(CHANNELS),
            "basaloid_markers": list(BASALOID_MARKERS),
            "basaloid_markers_ex_krt5": list(BASALOID_MARKERS_EX_KRT5),
            "fold_stable_min_state_cells": FOLD_STABLE_MIN_STATE_CELLS,
            "note": (
                "KRT5 is zero by construction in the state, so the basaloid "
                "validation is reported both with and without it."
            ),
        },
        "control": control,
        "gate_genes_present": gate_genes_present,
        "composition": composition,
        "definitions": definitions,
        "per_library": per_library,
        "per_timepoint": per_timepoint,
        "leave_one_out": leave_one_out,
    }

    (outdir / "state_expression_kab.json").write_text(json.dumps(payload, indent=2) + "\n")

    header = [
        "accession",
        "treatment",
        "n_cells_qc",
        "n_malignant",
        "n_krt17_positive",
        "n_state_positive",
        "state_fraction",
    ]
    for gene in CHANNELS:
        header += [
            f"{gene}_linear_fold",
            f"{gene}_detection_ratio",
            f"{gene}_fold_stable",
        ]
    lines = ["\t".join(header)]
    for row in per_library:
        cells = [
            row["accession"],
            row["treatment"],
            str(row["n_cells_qc"]),
            str(row["n_malignant"]),
            str(row["n_krt17_positive"]),
            str(row["n_state_positive"]),
            (
                f"{row['state_positive_fraction_of_malignant']:.6f}"
                if row["state_positive_fraction_of_malignant"] is not None
                else ""
            ),
        ]
        for gene in CHANNELS:
            entry = row["channels"].get(gene, {})
            fold = entry.get("linear_fold")
            ratio = entry.get("detection_ratio")
            cells += [
                f"{fold:.6f}" if fold is not None else "",
                f"{ratio:.6f}" if ratio is not None else "",
                "yes" if entry.get("fold_stable") else "no",
            ]
        lines.append("\t".join(cells))
    (outdir / "per_library_kab.tsv").write_text("\n".join(lines) + "\n")

    print()
    print("composition among malignant cells:")
    for key, value in composition.items():
        if key != "note":
            print(f"  {key}: {value}")
    print()
    for entry in definitions:
        kcnn4 = next((r for r in entry["channels"] if r["gene"] == "KCNN4"), {})
        print(
            f"{entry['definition']}: state {entry['n_state_positive']} vs "
            f"{entry['n_state_negative']} | KCNN4 detection "
            f"{kcnn4.get('detection_yap1_positive')} vs "
            f"{kcnn4.get('detection_yap1_negative')} "
            f"(ratio {kcnn4.get('detection_ratio_vs_yap1negative')}, "
            f"fold {kcnn4.get('linear_fold_vs_yap1negative')}, "
            f"p={kcnn4.get('mannwhitney_p')})"
        )
    print()
    print("per timepoint (KRT17+KRT5- fraction of malignant cells):")
    for entry in per_timepoint:
        print(
            f"  {entry['treatment']:<16} libs={entry['n_libraries']:<3} "
            f"malignant={entry['n_malignant']:<6} state+={entry['n_state_positive']:<5} "
            f"fraction={entry['state_positive_fraction_of_malignant']}"
        )
    print()
    print("leave-one-library-out (KRT17+KRT5- gate):")
    for gene, record in leave_one_out.items():
        print(
            f"  {gene:<10} min={record['min_ratio']} max={record['max_ratio']} "
            f"| above: {record['n_samples_with_ratio_above_one']} "
            f"below: {record['n_samples_with_ratio_below_one']} "
            f"| sign stable: {record['sign_is_stable']} "
            f"| max p: {record['max_p_leaving_one_out']}"
        )
    print(f"\nwrote {outdir}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
