#!/usr/bin/env python3
"""Independent replication of the KRT17+ / KCNN4 enrichment in GSE292469.

The source cohort (GSE353299, MD Anderson, 10x 5' v1 single-cell RNA-seq, 25
libraries) established that KCNN4 is enriched in the KRT17+ drug-tolerant
persister state of EGFR-mutant lung adenocarcinoma. This script repeats that
measurement on an independent patient cohort: GSE292469 (MSKCC, 10x 3' v3.1 and
v4 single-nucleus RNA-seq, 74 libraries, 457,724 nuclei), which carries raw
counts, treatment-state labels and a tumour-cell flag.

Design notes
------------

**Only the within-dataset ratio transfers.** The assays differ in chemistry
(3' single-nucleus against 5' single-cell) and in nuclei against cells, so
absolute levels are not comparable with the source cohort's. What can transfer
is the contrast computed inside this dataset: the detection ratio and the
abundance fold of KCNN4 in KRT17+ against KRT17- malignant cells, and their
consistency across libraries and time points.

**The malignant compartment is the deposit's own flag.** ``is_tumor_cell`` is
used as the primary malignant call, because the deposit's authors called it
from their own analysis; ``cell_type == "Tumour Cell"`` is run as a
sensitivity. The source cohort's marker-module argmax is not reused here: it
was fitted to that cohort's cells and includes KRT5 and KRT6A, two of the four
basaloid validation genes.

**The source study's gate needs a sensitivity variant.** The gate is
KRT17+KRT5-, but 3' single-nucleus counts carry more ambient keratin than the
source cohort's 5' single-cell counts, so KRT5 <= 1 is run alongside KRT5 = 0.

Run
---
    data/.venv/bin/python scripts/gse292469_replication.py \\
        --datadir data/gse292469 --outdir results/gse292469
"""

from __future__ import annotations

import argparse
import csv
import gzip
import importlib.util
import json
import platform
import sys
from datetime import UTC, datetime
from pathlib import Path

import numpy as np

REPO = Path(__file__).resolve().parents[1]


def _load_module(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


core = _load_module(
    "gse299684_state_expression", REPO / "scripts" / "gse299684_state_expression.py"
)

CHANNELS: tuple[str, ...] = tuple(core.CHANNELS)
STATE_GENE = "KRT17"
BASALOID_MARKERS: tuple[str, ...] = ("KRT5", "KRT6A", "KRT14", "KRT15")
CONTROL_GENES: tuple[str, ...] = ("ACTB", "EPCAM", "KRT8", "PTPRC")
NEGATIVE_CONTROLS: tuple[str, ...] = ("EPCAM", "KRT17")
IMMUNE_CELL_TYPES: tuple[str, ...] = (
    "T-Cell",
    "Myeloid",
    "B-Cell",
    "Plasma cell",
    "Mast Cell",
)
TIMEPOINT_ORDER = ("TN", "MRD", "PD")

#: The committed pipeline's quality-control thresholds, from the core module.
QC_MIN_GENES = 200
QC_MIN_COUNTS = 500
QC_MAX_MITO = 0.20

#: A per-library fold is only reported as stable above this many state cells.
STABLE_STATE_CELLS = 30

#: The leukocyte levels measured in the blood reference, in model units.
MEASURED_LEUKOCYTE_LEVELS = {"blood_5p": 0.71, "blood_3p": 0.61}


# =============================================================================
# inputs
# =============================================================================
def read_metadata(path: Path) -> dict[str, list[str]]:
    """The deposit's cell metadata, as parallel lists in file order."""
    columns: dict[str, list[str]] = {}
    with gzip.open(path, "rt", newline="") as handle:
        reader = csv.DictReader(handle, delimiter="\t")
        for field in reader.fieldnames or []:
            columns[field] = []
        for row in reader:
            for field, value in row.items():
                columns[field].append(value)
    return columns


def _decode(values) -> list[str]:
    out: list[str] = []
    for value in values:
        if isinstance(value, bytes):
            out.append(value.decode("utf-8"))
        else:
            out.append(str(value))
    return out


def read_h5(path: Path, targets: tuple[str, ...], chunk: int = 2000) -> dict:
    """Stream the count matrix once, keeping per-cell totals and target genes.

    Returns per-cell arrays in the file's own cell order: the total counts, the
    number of detected genes, the mitochondrial counts and the raw count of
    each target gene. Both storage layouts are handled: the usual 10x layout
    with one column per cell, and the transposed layout with one row per cell.
    """
    import h5py

    with h5py.File(path, "r") as handle:
        group = handle["matrix"] if "matrix" in handle else handle
        barcodes = _decode(group["barcodes"][:])
        features = group["features"]
        if "name" in features:
            names = _decode(features["name"][:])
        elif "gene_names" in features:
            names = _decode(features["gene_names"][:])
        else:
            raise SystemExit(f"{path}: no feature names found")
        indptr = np.asarray(group["indptr"][:], dtype=np.int64)
        shape = np.asarray(group["shape"][:], dtype=np.int64)
        n_features, n_cells = int(shape[0]), int(shape[1])
        data_ds = group["data"]
        index_ds = group["indices"]

        rows_of: dict[str, list[int]] = {}
        for index, name in enumerate(names):
            rows_of.setdefault(name, []).append(index)
        missing = [gene for gene in targets if gene not in rows_of]
        mito_rows = np.array(
            [i for i, name in enumerate(names) if name.startswith("MT-")], dtype=np.int64
        )

        totals = np.zeros(n_cells, dtype=np.float64)
        n_detected = np.zeros(n_cells, dtype=np.int64)
        mito = np.zeros(n_cells, dtype=np.float64)
        counts = {gene: np.zeros(n_cells, dtype=np.float64) for gene in targets}

        if len(indptr) == n_cells + 1:
            layout = "cells_as_columns"
            for start in range(0, n_cells, chunk):
                end = min(start + chunk, n_cells)
                begin, stop = int(indptr[start]), int(indptr[end])
                n_local = end - start
                local = indptr[start : end + 1] - begin
                per_cell = np.diff(local)
                n_detected[start:end] = per_cell
                if stop == begin:
                    continue
                data = np.asarray(data_ds[begin:stop], dtype=np.float64)
                rows = np.asarray(index_ds[begin:stop], dtype=np.int64)
                cell_of = np.repeat(np.arange(n_local), per_cell)
                totals[start:end] = np.bincount(
                    cell_of, weights=data, minlength=n_local
                )
                if len(mito_rows):
                    mask = np.isin(rows, mito_rows)
                    if mask.any():
                        mito[start:end] = np.bincount(
                            cell_of[mask], weights=data[mask], minlength=n_local
                        )
                for gene in targets:
                    gene_rows = rows_of.get(gene)
                    if not gene_rows:
                        continue
                    mask = np.isin(rows, np.asarray(gene_rows, dtype=np.int64))
                    if mask.any():
                        counts[gene][start:end] = np.bincount(
                            cell_of[mask], weights=data[mask], minlength=n_local
                        )
        elif len(indptr) == n_features + 1:
            layout = "cells_as_rows"
            for start in range(0, n_features, chunk):
                end = min(start + chunk, n_features)
                begin, stop = int(indptr[start]), int(indptr[end])
                if stop == begin:
                    continue
                data = np.asarray(data_ds[begin:stop], dtype=np.float64)
                cells = np.asarray(index_ds[begin:stop], dtype=np.int64)
                totals += np.bincount(cells, weights=data, minlength=n_cells)
                n_detected += np.bincount(cells, minlength=n_cells)
                for offset, feature in enumerate(range(start, end)):
                    name = names[feature]
                    if name.startswith("MT-"):
                        lo = int(indptr[feature]) - begin
                        hi = int(indptr[feature + 1]) - begin
                        if hi > lo:
                            mito += np.bincount(
                                cells[lo:hi], weights=data[lo:hi], minlength=n_cells
                            )
                    if name in counts:
                        lo = int(indptr[feature]) - begin
                        hi = int(indptr[feature + 1]) - begin
                        if hi > lo:
                            counts[name] += np.bincount(
                                cells[lo:hi], weights=data[lo:hi], minlength=n_cells
                            )
        else:
            raise SystemExit(
                f"{path}: indptr of length {len(indptr)} matches neither "
                f"{n_cells + 1} cells nor {n_features + 1} features"
            )

    return {
        "barcodes": barcodes,
        "gene_names": names,
        "n_features": n_features,
        "n_cells": n_cells,
        "layout": layout,
        "totals": totals,
        "n_detected": n_detected,
        "mito": mito,
        "counts": counts,
        "missing_targets": missing,
        "n_mito_genes": int(len(mito_rows)),
    }


def align(metadata: dict[str, list[str]], barcodes: list[str]) -> tuple[np.ndarray, str]:
    """The metadata row of each matrix cell, and how the keys were matched."""
    index_of = {value: i for i, value in enumerate(metadata["cell_id"])}
    direct = np.array([index_of.get(b, -1) for b in barcodes], dtype=np.int64)
    if (direct >= 0).mean() >= 0.99:
        return direct, "exact"

    def stem(value: str) -> str:
        return value.split("_")[0]

    stem_index: dict[str, list[int]] = {}
    for i, value in enumerate(metadata["cell_id"]):
        stem_index.setdefault(stem(value), []).append(i)
    fallback = np.full(len(barcodes), -1, dtype=np.int64)
    ambiguous = 0
    for j, barcode in enumerate(barcodes):
        hits = stem_index.get(stem(barcode), [])
        if len(hits) == 1:
            fallback[j] = hits[0]
        elif len(hits) > 1:
            ambiguous += 1
    if (fallback >= 0).mean() >= 0.99:
        return fallback, f"barcode-stem (ambiguous: {ambiguous})"
    raise SystemExit(
        "cell identifiers do not align: "
        f"exact {float((direct >= 0).mean()):.4f}, "
        f"stem {float((fallback >= 0).mean()):.4f}"
    )


# =============================================================================
# statistics
# =============================================================================
def state_masks(
    definition: str,
    malignant: np.ndarray,
    krt17_counts: np.ndarray,
    krt17_expression: np.ndarray,
    krt5_counts: np.ndarray,
) -> tuple[np.ndarray, np.ndarray]:
    """(state, other malignant) masks under one state definition."""
    if definition == "detected":
        positive = malignant & (krt17_counts >= 1)
    elif definition == "two_transcripts":
        positive = malignant & (krt17_counts >= 2)
    elif definition == "top_decile":
        threshold = (
            float(np.quantile(krt17_expression[malignant], 0.9))
            if malignant.any()
            else 0.0
        )
        positive = malignant & (krt17_expression >= threshold)
    elif definition == "kab_zero":
        positive = malignant & (krt17_counts >= 1) & (krt5_counts == 0)
    elif definition == "kab_le1":
        positive = malignant & (krt17_counts >= 1) & (krt5_counts <= 1)
    elif definition == "kab_zero_two":
        positive = malignant & (krt17_counts >= 2) & (krt5_counts == 0)
    else:
        raise ValueError(f"unknown state definition: {definition}")
    return positive, malignant & ~positive


def comparator_masks(
    kind: str, malignant: np.ndarray, krt17_counts: np.ndarray, krt5_counts: np.ndarray
) -> np.ndarray:
    """The comparator used with the source study's gate."""
    if kind == "all_other_malignant":
        return malignant & (krt17_counts < 1)
    if kind == "krt17_negative_krt5_negative":
        return malignant & (krt17_counts < 1) & (krt5_counts == 0)
    raise ValueError(f"unknown comparator: {kind}")


def ratio_entry(values: np.ndarray, positive: np.ndarray, negative: np.ndarray) -> dict:
    """The per-library contrast, without a significance test."""
    pos, neg = values[positive], values[negative]
    if len(pos) == 0 or len(neg) == 0:
        return {"status": "empty_group", "n_state": int(len(pos)), "n_other": int(len(neg))}
    det_pos = float((pos > 0).mean())
    det_neg = float((neg > 0).mean())
    lin_pos = float(np.expm1(pos).mean())
    lin_neg = float(np.expm1(neg).mean())
    return {
        "status": "ok",
        "n_state": int(len(pos)),
        "n_other": int(len(neg)),
        "detection_state": det_pos,
        "detection_other": det_neg,
        "detection_ratio": det_pos / det_neg if det_neg > 0 else None,
        "linear_mean_state": lin_pos,
        "linear_mean_other": lin_neg,
        "linear_fold": lin_pos / lin_neg if lin_neg > 0 else None,
        "state_fraction_of_malignant": float(len(pos) / (len(pos) + len(neg))),
    }


def tsv(records: list[dict], fields: list[str]) -> str:
    lines = ["\t".join(fields)]
    for record in records:
        lines.append("\t".join(str(record.get(field, "")) for field in fields))
    return "\n".join(lines) + "\n"


# =============================================================================
# main
# =============================================================================
def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--datadir", default="data/gse292469")
    parser.add_argument("--outdir", default="results/gse292469")
    parser.add_argument("--chunk", type=int, default=2000)
    parser.add_argument(
        "--project",
        action="store_true",
        help="project each MRD library through the plasma model",
    )
    parser.add_argument("--patients", type=int, default=800)
    args = parser.parse_args(argv)

    datadir = Path(args.datadir)
    outdir = Path(args.outdir)
    outdir.mkdir(parents=True, exist_ok=True)

    matrix_path = datadir / "GSE292469_counts.h5"
    metadata_path = datadir / "GSE292469_cell_metadata.tsv.gz"
    if not matrix_path.exists():
        print(f"matrix not found: {matrix_path}", file=sys.stderr)
        return 1

    metadata = read_metadata(metadata_path)
    targets = tuple(
        dict.fromkeys(
            (*CHANNELS, STATE_GENE, "KRT5", *BASALOID_MARKERS, *CONTROL_GENES)
        )
    )
    print(f"reading {matrix_path} ({matrix_path.stat().st_size / 1e9:.2f} GB)", flush=True)
    matrix = read_h5(matrix_path, targets, chunk=args.chunk)
    print(
        f"read {matrix['n_cells']} cells x {matrix['n_features']} features "
        f"({matrix['layout']})",
        flush=True,
    )

    order, alignment = align(metadata, matrix["barcodes"])
    keep_cell = order >= 0
    if not keep_cell.all():
        print(f"dropping {int((~keep_cell).sum())} unaligned cells", flush=True)
    order = order[keep_cell]
    totals = matrix["totals"][keep_cell]
    n_detected = matrix["n_detected"][keep_cell]
    mito = matrix["mito"][keep_cell]
    counts = {gene: values[keep_cell] for gene, values in matrix["counts"].items()}
    n_cells = int(keep_cell.sum())

    cell_type = np.array(metadata["cell_type"], dtype=object)[order]
    sample_id = np.array(metadata["sample_id"], dtype=object)[order]
    core_id = np.array(metadata["core_id"], dtype=object)[order]
    time_point = np.array(metadata["time_point"], dtype=object)[order]
    is_tumor = np.array(
        [value.strip().upper() == "TRUE" for value in metadata["is_tumor_cell"]]
    )[order]
    deposited_counts = np.array(
        [float(value) for value in metadata["nCount_RNA"]], dtype=np.float64
    )[order]
    deposited_features = np.array(
        [float(value) for value in metadata["nFeature_RNA"]], dtype=np.float64
    )[order]

    # ------------------------------------------------------------------ controls
    controls: list[dict] = []

    def control(name: str, expected, observed, ok: bool) -> None:
        controls.append(
            {
                "control": name,
                "expected": expected,
                "observed": observed,
                "status": "pass" if ok else "FAIL",
            }
        )

    control(
        "cell identifier alignment",
        ">= 0.99 of matrix cells matched to the deposit's metadata",
        f"{alignment}; {n_cells}/{matrix['n_cells']} matched",
        n_cells >= 0.99 * matrix["n_cells"],
    )
    exact = int((totals == deposited_counts).sum())
    control(
        "recomputed total counts equal the deposit's nCount_RNA",
        n_cells,
        exact,
        exact == n_cells,
    )
    exact_features = int((n_detected == deposited_features).sum())
    control(
        "recomputed detected genes equal the deposit's nFeature_RNA",
        n_cells,
        exact_features,
        exact_features == n_cells,
    )
    control(
        "target genes present in the matrix",
        [],
        matrix["missing_targets"],
        not matrix["missing_targets"],
    )

    # ----------------------------------------------------------- normalisation
    scale = np.divide(
        1e4, totals, out=np.zeros_like(totals), where=totals > 0
    )
    expression = {gene: np.log1p(values * scale) for gene, values in counts.items()}
    linear = {gene: values * scale for gene, values in counts.items()}

    # ------------------------------------------------------------------- QC
    mito_fraction = np.divide(
        mito, totals, out=np.zeros_like(totals), where=totals > 0
    )
    qc_pass = (
        (n_detected >= QC_MIN_GENES)
        & (totals >= QC_MIN_COUNTS)
        & (mito_fraction <= QC_MAX_MITO)
    )
    control(
        "cells passing the committed quality-control thresholds",
        f">= 0.90 of {n_cells}",
        f"{int(qc_pass.sum())} ({qc_pass.mean():.4f})",
        qc_pass.mean() >= 0.90,
    )

    # ---------------------------------------------------------- compartments
    malignant_flag = is_tumor
    malignant_label = cell_type == "Tumor Cell"
    immune = np.isin(cell_type, IMMUNE_CELL_TYPES) & ~malignant_flag

    composition = {
        "n_cells": n_cells,
        "n_samples": int(len(set(sample_id.tolist()))),
        "n_cores": int(len(set(core_id.tolist()))),
        "cell_type_counts": {
            str(name): int((cell_type == name).sum())
            for name in sorted(set(cell_type.tolist()))
        },
        "timepoint_counts": {
            str(name): int((time_point == name).sum())
            for name in sorted(set(time_point.tolist()))
        },
        "n_tumour_flag": int(malignant_flag.sum()),
        "n_tumour_label": int(malignant_label.sum()),
        "n_immune": int(immune.sum()),
        "tumour_flag_by_cell_type": {
            str(name): int(((cell_type == name) & malignant_flag).sum())
            for name in sorted(set(cell_type.tolist()))
        },
        "tumour_flag_by_timepoint": {
            str(name): int(((time_point == name) & malignant_flag).sum())
            for name in sorted(set(time_point.tolist()))
        },
        "n_qc_passed": int(qc_pass.sum()),
        "n_tumour_flag_qc_passed": int((malignant_flag & qc_pass).sum()),
    }

    # ------------------------------------------------------- state definitions
    krt17_counts = counts[STATE_GENE]
    krt5_counts = counts["KRT5"]
    definitions = {
        "detected": "KRT17 with at least one transcript",
        "two_transcripts": "KRT17 with at least two transcripts",
        "top_decile": "the top decile of KRT17 expression among malignant cells",
        "kab_zero": "KRT17 with at least one transcript and no KRT5 transcript",
        "kab_le1": "KRT17 with at least one transcript and at most one KRT5 transcript",
        "kab_zero_two": "KRT17 with at least two transcripts and no KRT5 transcript",
    }

    def run_contrast(
        positive: np.ndarray,
        negative: np.ndarray,
        immune_mask: np.ndarray,
        scope: np.ndarray | None = None,
    ) -> dict:
        out: dict = {}
        pvalues: list[float] = []
        genes: list[str] = []
        for gene in CHANNELS:
            values = expression[gene]
            if scope is not None:
                stats = core.channel_statistics(
                    values, positive & scope, negative & scope, immune_mask & scope
                )
            else:
                stats = core.channel_statistics(values, positive, negative, immune_mask)
            out[gene] = stats
            if stats.get("status") == "ok":
                pvalues.append(stats["mannwhitney_p"])
                genes.append(gene)
        adjusted = core.benjamini_hochberg(pvalues)
        for gene, q in zip(genes, adjusted, strict=True):
            out[gene]["mannwhitney_q_bh"] = q
        return out

    pooled: dict = {}
    compartments = (
        ("tumour_flag", malignant_flag, immune),
        ("tumour_cell_label", malignant_label, immune),
        ("tumour_flag_committed_qc", malignant_flag & qc_pass, immune & qc_pass),
    )
    for compartment_name, malignant, immune_mask in compartments:
        for definition, description in definitions.items():
            positive, negative = state_masks(
                definition,
                malignant,
                krt17_counts,
                expression[STATE_GENE],
                krt5_counts,
            )
            entry = {
                "description": description,
                "n_state": int(positive.sum()),
                "n_other": int(negative.sum()),
                "channels": run_contrast(positive, negative, immune_mask),
            }
            if definition.startswith("kab"):
                for kind in ("all_other_malignant", "krt17_negative_krt5_negative"):
                    comparator = comparator_masks(
                        kind, malignant, krt17_counts, krt5_counts
                    )
                    entry[f"channels_vs_{kind}"] = run_contrast(
                        positive, comparator, immune_mask
                    )
            pooled[f"{compartment_name}:{definition}"] = entry

    primary = pooled["tumour_flag:detected"]
    state_mask, other_mask = state_masks(
        "detected",
        malignant_flag,
        krt17_counts,
        expression[STATE_GENE],
        krt5_counts,
    )

    # ------------------------------------------------------ basaloid and controls
    basaloid = {}
    for gene in BASALOID_MARKERS:
        basaloid[gene] = {
            "state": float(expression[gene][state_mask].mean()),
            "other": float(expression[gene][other_mask].mean()),
        }
    basaloid["programme_mean"] = {
        "state": float(
            np.mean([basaloid[gene]["state"] for gene in BASALOID_MARKERS])
        ),
        "other": float(
            np.mean([basaloid[gene]["other"] for gene in BASALOID_MARKERS])
        ),
    }
    basaloid["programme_without_krt5"] = {
        "state": float(
            np.mean([basaloid[gene]["state"] for gene in BASALOID_MARKERS[1:]])
        ),
        "other": float(
            np.mean([basaloid[gene]["other"] for gene in BASALOID_MARKERS[1:]])
        ),
    }
    control_genes = {}
    for gene in CONTROL_GENES:
        control_genes[gene] = {
            "detection_state": float((expression[gene][state_mask] > 0).mean()),
            "detection_other": float((expression[gene][other_mask] > 0).mean()),
            "detection_immune": float((expression[gene][immune] > 0).mean()),
        }
    negative_controls = {
        gene: {
            "linear_mean_in_immune_cells": float(linear[gene][immune].mean()),
            "detection_in_immune_cells": float((expression[gene][immune] > 0).mean()),
        }
        for gene in NEGATIVE_CONTROLS
    }

    # ---------------------------------------------------------- per library
    per_library: list[dict] = []
    for library in sorted(set(core_id.tolist())):
        scope = core_id == library
        row = {
            "library": str(library),
            "sample_id": str(sample_id[scope][0]),
            "time_point": str(time_point[scope][0]),
            "n_cells": int(scope.sum()),
            "n_tumour": int((scope & malignant_flag).sum()),
            "n_immune": int((scope & immune).sum()),
        }
        for gene in CHANNELS:
            row[gene] = ratio_entry(
                expression[gene], state_mask & scope, other_mask & scope
            )
        row["state_fraction_of_malignant"] = (
            float((state_mask & scope).sum() / (scope & malignant_flag).sum())
            if (scope & malignant_flag).any()
            else None
        )
        per_library.append(row)

    # ------------------------------------------------- leave-one-library-out
    accessions = sorted(set(core_id.tolist()))
    loso = core._leave_one_out(
        {gene: expression[gene] for gene in CHANNELS},
        state_mask,
        other_mask,
        immune,
        core_id,
        accessions,
    )

    # ---------------------------------------------------------- by timepoint
    by_timepoint: dict = {}
    for point in TIMEPOINT_ORDER:
        scope = time_point == point
        if not scope.any():
            continue
        by_timepoint[str(point)] = {
            "n_cells": int(scope.sum()),
            "n_state": int((state_mask & scope).sum()),
            "n_other": int((other_mask & scope).sum()),
            "channels": run_contrast(state_mask, other_mask, immune, scope=scope),
        }

    # ------------------------------------------------------------- projection
    projection: dict = {"status": "not run"}
    if args.project:
        audit = _load_module(
            "per_patient_localisation_audit",
            REPO / "scripts" / "per_patient_localisation_audit.py",
        )
        rows: list[dict] = []
        for row in per_library:
            if row["time_point"] != "MRD":
                continue
            entry = row["KCNN4"]
            if entry.get("status") != "ok" or entry.get("linear_fold") is None:
                continue
            if entry["n_state"] < STABLE_STATE_CELLS:
                continue
            fold = entry["linear_fold"]
            fraction = row["state_fraction_of_malignant"]
            record = {
                "library": row["library"],
                "sample_id": row["sample_id"],
                "n_state": entry["n_state"],
                "n_other": entry["n_other"],
                "fold": fold,
                "state_fraction": fraction,
                "runs": {},
            }
            record["runs"]["compartment_free"] = audit._run(
                args.patients,
                fold=fold,
                state_fraction=fraction,
                leukocyte_fraction=0.0,
                attribution_rate=0.0,
                homogeneous_state=True,
            )
            for label, level in (
                ("leukocyte_0.71", MEASURED_LEUKOCYTE_LEVELS["blood_5p"]),
                ("leukocyte_0.61", MEASURED_LEUKOCYTE_LEVELS["blood_3p"]),
                ("leukocyte_0.99", 0.99),
            ):
                record["runs"][label] = audit._run(
                    args.patients,
                    fold=fold,
                    state_fraction=fraction,
                    leukocyte_fraction=level,
                    attribution_rate=1.0,
                    homogeneous_state=True,
                )
            record["runs"]["matched_state_0.71"] = audit._run(
                args.patients,
                fold=fold,
                state_fraction=fraction,
                leukocyte_fraction=MEASURED_LEUKOCYTE_LEVELS["blood_5p"],
                attribution_rate=1.0,
                homogeneous_state=True,
                matched_state=True,
            )
            record["summary"] = {}
            for label, run in record["runs"].items():
                # With attribution off there is no localised statistic, so the
                # compartment-free control is read on the raw AUC, as the
                # committed per-tumour audit reads it.
                statistic = (
                    "auc_raw" if label == "compartment_free" else "auc_localised_corrected"
                )
                value = run[statistic]
                record["summary"][label] = {
                    "statistic": statistic,
                    "auc_raw": run["auc_raw"],
                    "auc_localised": run["auc_localised"],
                    "auc_localised_corrected": run["auc_localised_corrected"],
                    "clears_k3": (
                        None if value is None else value > audit.K3_THRESHOLD
                    ),
                    "fires_k1": (
                        None if value is None else value <= audit.K1_THRESHOLD
                    ),
                }
            rows.append(record)
            print(f"projected {row['library']}", flush=True)
        cohort: dict = {}
        for label in (
            "compartment_free",
            "leukocyte_0.71",
            "leukocyte_0.61",
            "leukocyte_0.99",
            "matched_state_0.71",
        ):
            values = [
                r["summary"][label][r["summary"][label]["statistic"]]
                for r in rows
                if r["summary"][label][r["summary"][label]["statistic"]] is not None
            ]
            raw = [
                r["summary"][label]["auc_raw"]
                for r in rows
                if r["summary"][label]["auc_raw"] is not None
            ]
            cohort[label] = {
                "n_libraries": len(rows),
                "statistic": rows[0]["summary"][label]["statistic"] if rows else None,
                "n_clearing_k3": sum(
                    1 for r in rows if r["summary"][label]["clears_k3"]
                ),
                "median_statistic": float(np.median(values)) if values else None,
                "median_auc_raw": float(np.median(raw)) if raw else None,
            }
        projection = {
            "status": "ok",
            "patients_per_arm": args.patients,
            "n_libraries": len(rows),
            "thresholds": {
                "k1_auc_threshold": audit.K1_THRESHOLD,
                "k3_auc_threshold": audit.K3_THRESHOLD,
            },
            "cohort": cohort,
            "libraries": rows,
        }

    # ------------------------------------------------------------------ output
    result = {
        "audit": {
            "id": "gse292469-replication-2026-12",
            "generated_by": "scripts/gse292469_replication.py",
            "generated_at": datetime.now(UTC).isoformat(),
            "command": " ".join(sys.argv),
            "python": platform.python_version(),
            "numpy": np.__version__,
            "dataset": "GSE292469 (MSKCC, 10x 3' single-nucleus RNA-seq)",
            "matrix_layout": matrix["layout"],
            "note": (
                "Only the within-dataset contrast transfers: the assay differs "
                "from the source cohort's 5' single-cell chemistry."
            ),
        },
        "controls": controls,
        "composition": composition,
        "definitions": definitions,
        "pooled": pooled,
        "basaloid_validation": basaloid,
        "control_genes": control_genes,
        "negative_controls_in_immune": negative_controls,
        "per_library": per_library,
        "leave_one_library_out": loso,
        "by_timepoint": by_timepoint,
        "projection": projection,
    }
    (outdir / "gse292469_replication.json").write_text(
        json.dumps(result, indent=1, default=float), encoding="utf-8"
    )
    flat = []
    for row in per_library:
        entry = row["KCNN4"]
        flat.append(
            {
                "library": row["library"],
                "sample_id": row["sample_id"],
                "time_point": row["time_point"],
                "n_cells": row["n_cells"],
                "n_tumour": row["n_tumour"],
                "n_state": entry.get("n_state"),
                "n_other": entry.get("n_other"),
                "state_fraction": row["state_fraction_of_malignant"],
                "detection_state": entry.get("detection_state"),
                "detection_other": entry.get("detection_other"),
                "detection_ratio": entry.get("detection_ratio"),
                "linear_mean_state": entry.get("linear_mean_state"),
                "linear_mean_other": entry.get("linear_mean_other"),
                "linear_fold": entry.get("linear_fold"),
            }
        )
    (outdir / "gse292469_per_library.tsv").write_text(
        tsv(
            flat,
            [
                "library",
                "sample_id",
                "time_point",
                "n_cells",
                "n_tumour",
                "n_state",
                "n_other",
                "state_fraction",
                "detection_state",
                "detection_other",
                "detection_ratio",
                "linear_mean_state",
                "linear_mean_other",
                "linear_fold",
            ],
        ),
        encoding="utf-8",
    )

    failed = [c for c in controls if c["status"] != "pass"]
    print(f"controls: {len(controls) - len(failed)}/{len(controls)} pass", flush=True)
    for control_entry in failed:
        print(f"  FAIL {control_entry}", file=sys.stderr)
    kcnn4 = primary["channels"]["KCNN4"]
    print(
        "KCNN4 state vs other malignant: "
        f"detection {kcnn4['detection_yap1_positive']:.4f} vs "
        f"{kcnn4['detection_yap1_negative']:.4f} "
        f"(ratio {kcnn4['detection_ratio_vs_yap1negative']:.4f}), "
        f"linear fold {kcnn4['linear_fold_vs_yap1negative']:.4f}, "
        f"P = {kcnn4['mannwhitney_p']:.3e}",
        flush=True,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
