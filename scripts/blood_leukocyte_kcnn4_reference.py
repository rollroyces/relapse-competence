#!/usr/bin/env python3
"""What a blood leukocyte actually contributes to the plasma channel.

The plasma model's leukocyte compartment is the one place where a tissue
measurement enters a plasma number: the leukocyte channel level is 0.2165
counts per 10,000, measured in the tumour-infiltrating immune cells of
GSE353299 (10x 5' v1, 25 libraries, 72,834 immune cells). Plasma cell-free
nucleic acid is not dominated by tumour-infiltrating immune cells. It is
dominated by circulating leukocytes, so this script measures the same
statistic in a public blood reference and converts it into the model's own
parameter.

Reference
---------
GSE164378 (Hao et al., *Cell* 2021, PMID 34062119): CITE-seq of PBMC from
eight healthy donors at three **vaccination** time points (days 0, 2 and 7),
with a 10x 5' arm (49,147 cells) and a 10x 3' arm (161,764 cells) from the
same donors. The GEO record states the hashing antibodies were used "to keep
track of patients identity and their vaccination time points", so day 0 is the
baseline and days 2 and 7 are reported as an activation sensitivity analysis
rather than pooled into the baseline. Both arms are reported because the
tumour cohort is 5' and a candidate replication cohort is 3', so the same
donors give the chemistry effect directly.

What transfers between datasets, and what does not
--------------------------------------------------
``counts per 10,000`` is the mean over cells of the per-cell normalised value,
which is what the committed audits report. It is comparable across depths in
expectation, so it is the statistic this script compares. The pooled form
(sum of counts over sum of totals) is reported alongside it because it is what
a bulk assay sees. **Detection rates are not comparable across depths** -- a
shallow reference detects a rare transcript in fewer cells for the same
abundance -- so they are reported with the median depth of each group and are
not used for the comparison.

Controls
--------
1. The tumour side is recomputed through the repository's own loader, quality
   filter and normalisation, and must reproduce the committed GSE353299
   artefact exactly: the cell count, the per-lineage counts, and the pooled
   linear means and detection rates of all seven channels.
2. The blood side's recomputed per-cell totals are compared with the
   deposit's own ``nCount_RNA`` metadata column.
3. The 5' and 3' arms are the same donors at the same time points, so the
   difference between them is chemistry and depth rather than biology.

The model's own scale
---------------------
In ``src/relapse_competence/simulator.py`` the tumour's channel signal per
unit of tumour share is ``1 + (fold - 1) * state_fraction`` (line 599), which
normalises the *other-malignant* level to 1, and the leukocyte's is
``leukocyte_channel_fraction`` per unit of non-tumour share (line 618). The
model's leukocyte parameter is therefore a level ratio: the leukocyte's
channel level divided by the tumour's other-malignant level. The measured
tissue immune level is 0.2165 / 0.1404 = 1.54 of those units, above the
swept maximum of 0.99; this script reports where a blood leukocyte sits.

Run
---
    python scripts/blood_leukocyte_kcnn4_reference.py \\
        --blood-datadir data/gse164378 --tumour-datadir data/gse353299 \\
        --outdir results/blood_leukocyte_reference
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

#: The two arms of the blood reference, as (GEO sample, tag, chemistry).
BLOOD_ARMS: tuple[tuple[str, str, str], ...] = (
    ("GSM5008740", "5P", "10x 5'"),
    ("GSM5008737", "3P", "10x 3'"),
)

#: The repository's own quality filter, applied to the blood cells so that the
#: two datasets are measured on the same ruler.
QC_MIN_GENES = 200
QC_MIN_COUNTS = 500
QC_MAX_MITO = 0.20

#: The lineages the committed audit pools as "immune", and the blood labels
#: that stand in for them. Plasma cells are 24% of the tumour cohort's immune
#: compartment and are essentially absent from PBMC, so the B/plasma
#: comparison is the weakest of the three.
TUMOUR_IMMUNE = ("t_nk", "myeloid", "b_plasma")
BLOOD_LINEAGE = {
    "CD4 T": "t_nk",
    "CD8 T": "t_nk",
    "NK": "t_nk",
    "other T": "t_nk",
    "Mono": "myeloid",
    "DC": "myeloid",
    "B": "b_plasma",
}


def _load_module(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


core = _load_module(
    "gse299684_state_expression", REPO / "scripts" / "gse299684_state_expression.py"
)
tumour = _load_module(
    "gse353299_state_expression", REPO / "scripts" / "gse353299_state_expression.py"
)

CHANNELS: tuple[str, ...] = tuple(tumour.CHANNELS)
#: Reported for context rather than as a channel: PTPRC is the leukocyte
#: marker the plasma specification names, ACTB a depth control, and EPCAM and
#: KRT17 negative controls that a PBMC should not express.
CONTEXT_GENES: tuple[str, ...] = ("PTPRC", "ACTB", "EPCAM", "KRT17")
GENES: tuple[str, ...] = CHANNELS + CONTEXT_GENES


# =============================================================================
# blood reference
# =============================================================================
def read_features(path: Path) -> tuple[list[str], list[str]]:
    with gzip.open(path, "rt") as handle:
        rows = [line.rstrip("\n").split("\t") for line in handle if line.strip()]
    return [r[0] for r in rows], [r[1] for r in rows]


def read_barcodes(path: Path) -> list[str]:
    with gzip.open(path, "rt") as handle:
        return [line.strip() for line in handle if line.strip()]


def stream_counts(
    path: Path,
    n_rows: int,
    n_cols: int,
    target_rows: dict[str, int],
    mito_rows: np.ndarray,
    chunk_rows: int = 10_000_000,
) -> dict[str, np.ndarray]:
    """One pass over a 10x MTX, keeping only the rows this audit needs.

    The deposited matrices are 218 MB and 1.1 GB compressed; reading either
    into a sparse matrix costs several gigabytes of memory for counts this
    audit uses a dozen rows of. A single streaming pass keeps the per-cell
    totals, the per-cell feature counts, the mitochondrial counts and the
    target genes, and nothing else.
    """
    import pandas as pd

    totals = np.zeros(n_cols, dtype=np.int64)
    n_features = np.zeros(n_cols, dtype=np.int64)
    mito = np.zeros(n_cols, dtype=np.int64)
    values = {gene: np.zeros(n_cols, dtype=np.int64) for gene in target_rows}

    lookup = np.full(n_rows, -1, dtype=np.int32)
    for position, gene in enumerate(target_rows):
        lookup[target_rows[gene]] = position
    is_mito = np.zeros(n_rows, dtype=bool)
    is_mito[mito_rows] = True

    with gzip.open(path, "rt") as handle:
        header = None
        for line in handle:
            if line.startswith("%"):
                continue
            header = line.split()
            break
        if header is None:
            raise ValueError(f"{path}: no MatrixMarket header")
        declared = (int(header[0]), int(header[1]), int(header[2]))
        if declared[0] != n_rows or declared[1] != n_cols:
            raise ValueError(
                f"{path}: matrix is {declared[0]}x{declared[1]}, "
                f"expected {n_rows}x{n_cols}"
            )
        seen = 0
        for chunk in pd.read_csv(
            handle,
            sep=" ",
            header=None,
            dtype=np.int64,
            chunksize=chunk_rows,
            engine="c",
        ):
            row = chunk[0].to_numpy() - 1
            col = chunk[1].to_numpy() - 1
            val = chunk[2].to_numpy()
            seen += len(val)
            totals += np.bincount(col, weights=val, minlength=n_cols).astype(np.int64)
            n_features += np.bincount(col, minlength=n_cols)
            mito_mask = is_mito[row]
            if mito_mask.any():
                mito += np.bincount(
                    col[mito_mask], weights=val[mito_mask], minlength=n_cols
                ).astype(np.int64)
            tag = lookup[row]
            selected = tag >= 0
            if selected.any():
                for position, gene in enumerate(target_rows):
                    mask = selected & (tag == position)
                    if mask.any():
                        values[gene] += np.bincount(
                            col[mask], weights=val[mask], minlength=n_cols
                        ).astype(np.int64)
            print(
                f"  {path.name}: {seen:,} of {declared[2]:,} entries",
                flush=True,
            )
        if seen != declared[2]:
            raise ValueError(
                f"{path}: read {seen} entries, header declares {declared[2]}"
            )
    return {"totals": totals, "n_features": n_features, "mito": mito, **values}


def group_stats(
    counts: np.ndarray, totals: np.ndarray, n_features: np.ndarray, mask: np.ndarray
) -> dict:
    """The committed audits' statistic, plus the pooled form and the depth."""
    n = int(mask.sum())
    if n == 0:
        return {"n_cells": 0}
    cell_counts = counts[mask].astype(float)
    cell_totals = totals[mask].astype(float)
    per_10k = np.divide(
        cell_counts * 1e4,
        cell_totals,
        out=np.zeros_like(cell_counts),
        where=cell_totals > 0,
    )
    total_sum = float(cell_totals.sum())
    return {
        "n_cells": n,
        "linear_mean": float(per_10k.mean()),
        "linear_mean_se": (
            float(per_10k.std(ddof=1) / np.sqrt(n)) if n > 1 else None
        ),
        "pooled_per_10k": (
            float(cell_counts.sum() / total_sum * 1e4) if total_sum > 0 else None
        ),
        "detection": float((cell_counts > 0).mean()),
        "mean_raw_count": float(cell_counts.mean()),
        "median_total_counts": float(np.median(cell_totals)),
        "median_features": float(np.median(n_features[mask])),
    }


def read_metadata(path: Path) -> dict[str, dict[str, str]]:
    with gzip.open(path, "rt") as handle:
        return {row[""]: row for row in csv.DictReader(handle)}


def analyse_arm(datadir: Path, gsm: str, tag: str) -> dict:
    """One chemistry arm of the blood reference."""
    prefix = datadir / f"{gsm}_RNA_{tag}"
    required = [
        prefix.with_name(f"{gsm}_RNA_{tag}-features.tsv.gz"),
        prefix.with_name(f"{gsm}_RNA_{tag}-barcodes.tsv.gz"),
        prefix.with_name(f"{gsm}_RNA_{tag}-matrix.mtx.gz"),
        datadir / f"GSE164378_sc.meta.data_{tag}.csv.gz",
    ]
    missing = [p.name for p in required if not p.exists()]
    if missing:
        return {"status": "missing", "missing_files": missing}

    _, symbols = read_features(required[0])
    barcodes = read_barcodes(required[1])
    metadata = read_metadata(required[3])
    index = {symbol: i for i, symbol in enumerate(symbols)}

    target_rows = {gene: index[gene] for gene in GENES if gene in index}
    absent = [gene for gene in GENES if gene not in index]
    mito_rows = np.array(
        [i for i, symbol in enumerate(symbols) if symbol.startswith("MT-")],
        dtype=np.int64,
    )
    print(
        f"{gsm} {tag}: {len(symbols):,} features x {len(barcodes):,} cells, "
        f"{len(target_rows)} target genes, {len(mito_rows)} MT- genes",
        flush=True,
    )
    data = stream_counts(
        required[2], len(symbols), len(barcodes), target_rows, mito_rows
    )

    totals = data["totals"]
    n_features = data["n_features"]
    mito_fraction = np.divide(
        data["mito"].astype(float),
        totals,
        out=np.zeros_like(totals, dtype=float),
        where=totals > 0,
    )
    qc = (
        (n_features >= QC_MIN_GENES)
        & (totals >= QC_MIN_COUNTS)
        & (mito_fraction <= QC_MAX_MITO)
    )

    matched = [barcode in metadata for barcode in barcodes]
    deposit_totals = np.array(
        [int(metadata[b]["nCount_RNA"]) if b in metadata else -1 for b in barcodes],
        dtype=np.int64,
    )
    comparable = np.array(matched) & (deposit_totals >= 0)
    total_diff = np.abs(totals[comparable] - deposit_totals[comparable])

    labels = np.array(
        [metadata[b]["celltype.l1"] if b in metadata else "unmatched" for b in barcodes],
        dtype=object,
    )
    lineage = np.array(
        [BLOOD_LINEAGE.get(label, "other") for label in labels], dtype=object
    )
    donor = np.array(
        [metadata[b]["donor"] if b in metadata else "unmatched" for b in barcodes],
        dtype=object,
    )
    timepoint = np.array(
        [metadata[b]["time"] if b in metadata else "unmatched" for b in barcodes],
        dtype=object,
    )

    def per_gene(mask: np.ndarray) -> dict[str, dict]:
        return {
            gene: group_stats(data[gene], totals, n_features, mask)
            for gene in target_rows
        }

    groups: dict[str, dict] = {}
    groups["all_cells_as_deposited"] = {"mask": np.ones(len(barcodes), dtype=bool)}
    groups["qc_passed"] = {"mask": qc}
    groups["qc_passed_day0"] = {"mask": qc & (timepoint == "0")}
    for day in sorted(set(timepoint.tolist())):
        groups[f"qc_passed_day{day}"] = {"mask": qc & (timepoint == day)}
    for label in sorted(set(labels.tolist())):
        groups[f"qc_passed_day0_l1_{label}"] = {
            "mask": qc & (timepoint == "0") & (labels == label)
        }
    for name in sorted(set(lineage.tolist())):
        groups[f"qc_passed_day0_lineage_{name}"] = {
            "mask": qc & (timepoint == "0") & (lineage == name)
        }
        groups[f"qc_passed_lineage_{name}"] = {"mask": qc & (lineage == name)}
    for person in sorted(set(donor.tolist())):
        groups[f"qc_passed_day0_donor_{person}"] = {
            "mask": qc & (timepoint == "0") & (donor == person)
        }
        groups[f"qc_passed_donor_{person}"] = {"mask": qc & (donor == person)}

    out_groups = {}
    for name, spec in groups.items():
        entry = per_gene(spec["mask"])
        out_groups[name] = entry

    donors_day0 = {
        person: out_groups[f"qc_passed_day0_donor_{person}"]["KCNN4"]
        for person in sorted(set(donor.tolist()))
        if out_groups[f"qc_passed_day0_donor_{person}"]["KCNN4"]["n_cells"] > 0
    }
    donor_means = [v["linear_mean"] for v in donors_day0.values()]

    return {
        "status": "ok",
        "geo_sample": gsm,
        "n_features_in_matrix": len(symbols),
        "n_cells_in_matrix": len(barcodes),
        "nnz": int((totals > 0).sum()),
        "genes_absent_from_matrix": absent,
        "n_qc_passed": int(qc.sum()),
        "qc_thresholds": {
            "min_genes": QC_MIN_GENES,
            "min_counts": QC_MIN_COUNTS,
            "max_mito": QC_MAX_MITO,
        },
        "n_mito_genes": int(len(mito_rows)),
        "barcodes_matched_to_metadata": int(sum(matched)),
        "total_counts_check": {
            "n_compared": int(comparable.sum()),
            "n_exact_match": int((total_diff == 0).sum()),
            "max_abs_difference": int(total_diff.max()) if comparable.any() else None,
        },
        "median_total_counts_qc": float(np.median(totals[qc])) if qc.any() else None,
        "median_features_qc": float(np.median(n_features[qc])) if qc.any() else None,
        "day0_donor_kcnn4_linear_mean": donor_means,
        "day0_donor_kcnn4_min": float(min(donor_means)) if donor_means else None,
        "day0_donor_kcnn4_max": float(max(donor_means)) if donor_means else None,
        "groups": out_groups,
    }


# =============================================================================
# tumour side, on the repository's own machinery
# =============================================================================
def analyse_tumour(datadir: Path) -> dict:
    manifest_path = datadir / "manifest.tsv"
    if not manifest_path.exists():
        return {"status": "missing", "missing_files": [str(manifest_path)]}
    manifest = []
    for line in manifest_path.read_text(encoding="utf-8").splitlines()[1:]:
        parts = line.split("\t")
        manifest.append(
            {
                "accession": parts[0],
                "file_prefix": parts[1],
                "title": parts[2],
                "treatment": parts[4],
            }
        )

    n_by_label: dict[str, int] = {}
    sums: dict[str, dict[str, float]] = {gene: {} for gene in GENES}
    detections: dict[str, dict[str, int]] = {gene: {} for gene in GENES}
    totals_by_label: dict[str, list[float]] = {}
    depth_all: list[np.ndarray] = []
    per_library: list[dict] = []

    for record in manifest:
        accession = record["accession"]
        gene_names, raw = core.read_sample(datadir, accession, record["file_prefix"])
        gene_index = {g: i for i, g in enumerate(gene_names)}
        keep = core.qc_filter(raw, gene_names)
        if len(keep) == 0:
            print(f"{accession}: no cells passed QC", flush=True)
            continue
        raw = raw[:, keep]
        matrix = core.normalise(raw)
        labels = tumour.assign_cell_types(matrix, gene_index)
        state_counts = core.raw_counts(raw, gene_index, tumour.STATE_GENE)
        malignant = labels == "malignant"
        combined = labels.copy()
        combined[malignant & (state_counts >= 1)] = "malignant_krt17_positive"
        combined[malignant & (state_counts < 1)] = "malignant_krt17_negative"

        depth = np.asarray(raw.sum(axis=0)).ravel()
        depth_all.append(depth)
        values = {}
        for gene in GENES:
            log_values = core.gene_values(matrix, gene_index, gene)
            values[gene] = np.expm1(log_values)

        for label in sorted(set(combined.tolist())):
            mask = combined == label
            count = int(mask.sum())
            n_by_label[label] = n_by_label.get(label, 0) + count
            totals_by_label.setdefault(label, []).append(depth[mask])
            for gene in GENES:
                sums[gene][label] = sums[gene].get(label, 0.0) + float(
                    values[gene][mask].sum()
                )
                detections[gene][label] = detections[gene].get(label, 0) + int(
                    (values[gene][mask] > 0).sum()
                )
        per_library.append(
            {
                "accession": accession,
                "treatment": record["treatment"],
                "n_cells_qc": int(matrix.shape[1]),
                "n_malignant": int(malignant.sum()),
            }
        )
        print(
            f"{accession} ({record['treatment']}): {matrix.shape[1]} cells, "
            f"malignant={int(malignant.sum())}",
            flush=True,
        )

    def pooled(gene: str, label: str) -> dict:
        n = n_by_label.get(label, 0)
        if n == 0:
            return {"n_cells": 0}
        depth = np.concatenate(totals_by_label[label])
        return {
            "n_cells": n,
            "linear_mean": sums[gene][label] / n,
            "detection": detections[gene][label] / n,
            "median_total_counts": float(np.median(depth)),
        }

    labels_present = sorted(n_by_label)
    by_gene = {
        gene: {label: pooled(gene, label) for label in labels_present} for gene in GENES
    }
    return {
        "status": "ok",
        "n_libraries": len(per_library),
        "n_qc_passed": int(sum(n_by_label.values())),
        "label_counts": n_by_label,
        "immune_labels": list(TUMOUR_IMMUNE),
        "per_library": per_library,
        "by_gene": by_gene,
    }


# =============================================================================
# controls and the comparison
# =============================================================================
def committed_controls(tumour_result: dict) -> list[dict]:
    path = REPO / "results" / "gse353299" / "state_expression.json"
    if not path.exists() or tumour_result.get("status") != "ok":
        return [{"control": "committed artefact", "status": "skipped"}]
    committed = json.loads(path.read_text())
    checks: list[dict] = []

    expected_cells = committed["cells"]["n_qc_passed"]
    observed_cells = tumour_result["n_qc_passed"]
    checks.append(
        {
            "control": "n_qc_passed reproduces the committed cell count",
            "expected": expected_cells,
            "observed": observed_cells,
            "status": "pass" if expected_cells == observed_cells else "fail",
        }
    )
    expected_labels = committed["cells"]["cell_type_counts"]
    observed_labels = dict(tumour_result["label_counts"])
    # the malignant compartment is stored here as its two state halves, which
    # is what the committed artefact's single "malignant" label sums to
    observed_labels["malignant"] = observed_labels.pop(
        "malignant_krt17_positive", 0
    ) + observed_labels.pop("malignant_krt17_negative", 0)
    for label, expected in sorted(expected_labels.items()):
        observed = observed_labels.get(label, 0)
        checks.append(
            {
                "control": f"label count reproduces for {label}",
                "expected": expected,
                "observed": observed,
                "status": "pass" if expected == observed else "fail",
            }
        )

    primary = next(
        entry
        for entry in committed["state_definition_sweep"]
        if entry["definition"] == "detected"
    )
    immune_n = sum(tumour_result["label_counts"].get(l, 0) for l in TUMOUR_IMMUNE)
    for channel in primary["channels"]:
        gene = channel["gene"]
        if gene not in tumour_result["by_gene"]:
            continue
        for label, key, expected in (
            ("malignant_krt17_positive", "linear_mean_yap1_positive", channel.get("linear_mean_yap1_positive")),
            ("malignant_krt17_negative", "linear_mean_yap1_negative", channel.get("linear_mean_yap1_negative")),
        ):
            observed = tumour_result["by_gene"][gene][label]["linear_mean"]
            checks.append(
                {
                    "control": f"{gene} linear mean reproduces for {label}",
                    "expected": expected,
                    "observed": observed,
                    "abs_difference": abs(observed - expected),
                    "status": "pass" if abs(observed - expected) <= 1e-10 else "fail",
                }
            )
        # the pooled immune compartment, rebuilt from the three lineages
        observed_immune = (
            sum(
                tumour_result["by_gene"][gene][label]["linear_mean"]
                * tumour_result["label_counts"][label]
                for label in TUMOUR_IMMUNE
            )
            / immune_n
        )
        expected_immune = channel.get("linear_mean_immune")
        checks.append(
            {
                "control": f"{gene} linear mean reproduces for the pooled immune compartment",
                "expected": expected_immune,
                "observed": observed_immune,
                "abs_difference": abs(observed_immune - expected_immune),
                "status": (
                    "pass" if abs(observed_immune - expected_immune) <= 1e-10 else "fail"
                ),
            }
        )
        observed_detection = (
            sum(
                tumour_result["by_gene"][gene][label]["detection"]
                * tumour_result["label_counts"][label]
                for label in TUMOUR_IMMUNE
            )
            / immune_n
        )
        expected_detection = channel.get("detection_immune")
        checks.append(
            {
                "control": f"{gene} detection reproduces for the pooled immune compartment",
                "expected": expected_detection,
                "observed": observed_detection,
                "abs_difference": abs(observed_detection - expected_detection),
                "status": (
                    "pass"
                    if abs(observed_detection - expected_detection) <= 1e-10
                    else "fail"
                ),
            }
        )
    return checks


def build_comparison(tumour_result: dict, blood: dict) -> dict:
    """The numbers the manuscript's leukocyte term has to be judged against."""
    if tumour_result.get("status") != "ok":
        return {"status": "skipped"}
    gene = "KCNN4"
    state = tumour_result["by_gene"][gene]["malignant_krt17_positive"]["linear_mean"]
    other = tumour_result["by_gene"][gene]["malignant_krt17_negative"]["linear_mean"]
    immune_n = sum(tumour_result["label_counts"].get(l, 0) for l in TUMOUR_IMMUNE)
    tissue_immune = (
        sum(
            tumour_result["by_gene"][gene][label]["linear_mean"]
            * tumour_result["label_counts"][label]
            for label in TUMOUR_IMMUNE
        )
        / immune_n
    )

    entries: dict[str, dict] = {}
    for label, tag in (("5P", "5'"), ("3P", "3'")):
        arm = blood.get(label, {})
        if arm.get("status") != "ok":
            continue
        groups = arm["groups"]
        day0 = groups["qc_passed_day0"]["KCNN4"]
        if day0["n_cells"] == 0:
            continue
        entries[f"blood_day0_{label}"] = {
            "chemistry": tag,
            "n_cells": day0["n_cells"],
            "linear_mean": day0["linear_mean"],
            "linear_mean_se": day0["linear_mean_se"],
            "pooled_per_10k": day0["pooled_per_10k"],
            "detection": day0["detection"],
            "median_total_counts": day0["median_total_counts"],
            "donor_min": arm["day0_donor_kcnn4_min"],
            "donor_max": arm["day0_donor_kcnn4_max"],
            "model_units": day0["linear_mean"] / other,
            "state_to_leukocyte": state / day0["linear_mean"]
            if day0["linear_mean"] > 0
            else None,
        }
        for day in ("2", "7"):
            key = f"qc_passed_day{day}"
            if key in groups and groups[key]["KCNN4"]["n_cells"]:
                entries[f"blood_day{day}_{label}"] = {
                    "chemistry": tag,
                    "n_cells": groups[key]["KCNN4"]["n_cells"],
                    "linear_mean": groups[key]["KCNN4"]["linear_mean"],
                    "pooled_per_10k": groups[key]["KCNN4"]["pooled_per_10k"],
                    "detection": groups[key]["KCNN4"]["detection"],
                    "model_units": groups[key]["KCNN4"]["linear_mean"] / other,
                }
        # the same statistic re-weighted to the tumour cohort's own immune
        # composition, which isolates per-lineage expression from composition
        weighted = 0.0
        weight_total = 0.0
        for lineage_label in TUMOUR_IMMUNE:
            blood_key = f"qc_passed_day0_lineage_{lineage_label}"
            if blood_key not in groups:
                continue
            n = groups[blood_key]["KCNN4"]["n_cells"]
            if n == 0:
                continue
            tumour_n = tumour_result["label_counts"].get(lineage_label, 0)
            weighted += (
                groups[blood_key]["KCNN4"]["linear_mean"] * tumour_n
            )
            weight_total += tumour_n
        if weight_total:
            reweighted = weighted / weight_total
            entries[f"blood_day0_{label}_reweighted_to_tumour_immune"] = {
                "linear_mean": reweighted,
                "model_units": reweighted / other,
                "state_to_leukocyte": state / reweighted if reweighted > 0 else None,
                "note": (
                    "blood per-lineage levels weighted by the tumour cohort's "
                    "t_nk/myeloid/b_plasma composition"
                ),
            }

    return {
        "status": "ok",
        "gene": gene,
        "tumour_state_cells": state,
        "tumour_other_malignant": other,
        "tumour_tissue_immune": tissue_immune,
        "tumour_tissue_immune_model_units": tissue_immune / other,
        "model_swept_maximum": 0.99,
        "model_unit": (
            "the tumour's other-malignant level; simulator.py line 599 "
            "normalises it to 1 and line 618 sets the leukocyte level to "
            "leukocyte_channel_fraction in the same units"
        ),
        "entries": entries,
    }


# =============================================================================
# main
# =============================================================================
def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--blood-datadir", default="data/gse164378")
    parser.add_argument("--tumour-datadir", default="data/gse353299")
    parser.add_argument("--outdir", default="results/blood_leukocyte_reference")
    parser.add_argument(
        "--arms",
        default="5P,3P",
        help="comma-separated blood arms to analyse (5P, 3P)",
    )
    parser.add_argument(
        "--skip-tumour",
        action="store_true",
        help="analyse the blood arms only (no comparison, no controls)",
    )
    args = parser.parse_args(argv)

    blood_datadir = Path(args.blood_datadir)
    tumour_datadir = Path(args.tumour_datadir)
    outdir = Path(args.outdir)
    outdir.mkdir(parents=True, exist_ok=True)

    blood: dict[str, dict] = {}
    for gsm, tag, chemistry in BLOOD_ARMS:
        if tag not in {a.strip() for a in args.arms.split(",") if a.strip()}:
            continue
        print(f"=== blood arm {tag} ({chemistry}) ===", flush=True)
        result = analyse_arm(blood_datadir, gsm, tag)
        result["chemistry_label"] = chemistry
        blood[tag] = result
        if result.get("status") == "ok":
            day0 = result["groups"]["qc_passed_day0"]["KCNN4"]
            print(
                f"  {tag} day 0: KCNN4 linear mean "
                f"{day0['linear_mean']:.4f} (se {day0['linear_mean_se']:.4f}), "
                f"pooled {day0['pooled_per_10k']:.4f}, detection "
                f"{day0['detection']:.4f}, median depth "
                f"{day0['median_total_counts']:.0f}",
                flush=True,
            )

    tumour_result = {"status": "skipped"}
    controls: list[dict] = []
    if not args.skip_tumour:
        print("=== tumour side ===", flush=True)
        tumour_result = analyse_tumour(tumour_datadir)
        controls = committed_controls(tumour_result)
        failed = [c for c in controls if c.get("status") == "fail"]
        print(
            f"controls: {len(controls) - len(failed)} of {len(controls)} passed",
            flush=True,
        )
        for check in failed:
            print(f"  FAILED {check['control']}: {check}", flush=True)

    comparison = build_comparison(tumour_result, blood)

    import scipy

    payload = {
        "audit": {
            "id": "blood-leukocyte-kcnn4-reference-2026-12",
            "generated_by": "scripts/blood_leukocyte_kcnn4_reference.py",
            "generated_at": datetime.now(UTC).isoformat(),
            "command": " ".join(sys.argv),
            "python": platform.python_version(),
            "numpy": np.__version__,
            "scipy": scipy.__version__,
            "datasets": {
                "blood": "GSE164378 (Hao et al., Cell 2021, PMID 34062119)",
                "tumour": "GSE353299 (Morris et al., 10x 5' v1, 25 libraries)",
            },
            "description": (
                "The plasma model's leukocyte channel level measured in a public "
                "blood reference, on the committed audits' own statistic."
            ),
        },
        "controls": controls,
        "comparison": comparison,
        "blood": blood,
        "tumour": tumour_result,
    }
    (outdir / "blood_leukocyte_reference.json").write_text(
        json.dumps(payload, indent=2, sort_keys=False) + "\n", encoding="utf-8"
    )

    lines = [
        "\t".join(
            [
                "arm",
                "group",
                "gene",
                "n_cells",
                "linear_mean",
                "linear_mean_se",
                "pooled_per_10k",
                "detection",
                "median_total_counts",
                "median_features",
            ]
        )
    ]
    for tag, arm in blood.items():
        if arm.get("status") != "ok":
            continue
        for group, genes in arm["groups"].items():
            for gene, stats in genes.items():
                if stats["n_cells"] == 0:
                    continue
                lines.append(
                    "\t".join(
                        [
                            tag,
                            group,
                            gene,
                            str(stats["n_cells"]),
                            f"{stats['linear_mean']:.6f}",
                            (
                                f"{stats['linear_mean_se']:.6f}"
                                if stats["linear_mean_se"] is not None
                                else ""
                            ),
                            f"{stats['pooled_per_10k']:.6f}",
                            f"{stats['detection']:.6f}",
                            f"{stats['median_total_counts']:.0f}",
                            f"{stats['median_features']:.0f}",
                        ]
                    )
                )
    (outdir / "blood_leukocyte_reference.tsv").write_text(
        "\n".join(lines) + "\n", encoding="utf-8"
    )

    print(f"wrote {outdir / 'blood_leukocyte_reference.json'}")
    print(f"wrote {outdir / 'blood_leukocyte_reference.tsv'}")
    if comparison.get("status") == "ok":
        print(
            "comparison: tumour other-malignant "
            f"{comparison['tumour_other_malignant']:.4f}, tissue immune "
            f"{comparison['tumour_tissue_immune']:.4f} "
            f"({comparison['tumour_tissue_immune_model_units']:.3f} model units)",
            flush=True,
        )
        for name, entry in comparison["entries"].items():
            print(
                f"  {name}: {entry['linear_mean']:.4f} counts per 10,000"
                + (
                    f" = {entry['model_units']:.3f} model units"
                    if "model_units" in entry
                    else ""
                ),
                flush=True,
            )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
