#!/usr/bin/env python3
"""The per-patient localisation audit: per-molecule attribution, per tumour.

The localisation audit added the mechanism the assay specification proposes --
count only channel molecules that carry an informative tumour signature -- and
showed that it clears K3 where the bulk statistic inverts. It did so with
*pooled* inputs: one per-cell fold and one state fraction for a whole cohort.

The per-patient audit showed that a pooled fold need not describe any individual
tumour, and projected each library's own measured fold and state fraction --
but compartment-free, so the leukocyte background was absent and the statistic
it scored is the one the leukocyte audit has already shown to invert.

This script runs the combination neither audit has run: each library's own
measured fold and state fraction, with the leukocyte compartment switched on and
per-molecule attribution active. It answers the question the manuscript's
Figure 4 leaves open -- whether the positive claim survives when the inputs are
a real tumour's rather than a cohort average.

Two controls make the numbers comparable with what is already committed:

- the **pooled control** re-runs the pooled inputs on this code path and must
  reproduce the localisation audit's committed operating-point AUCs;
- the **per-patient control** re-runs each library compartment-free with the
  attribution off and must reproduce the per-patient audit's committed
  operating-point AUC, which proves the per-library inputs are identical.

    python scripts/per_patient_localisation_audit.py --patients 800

Outputs
-------
    results/per_patient_localisation/per_patient_localisation.json
    results/per_patient_localisation/per_patient_localisation.tsv
"""

from __future__ import annotations

import argparse
import json
import platform
import statistics
import sys
from dataclasses import replace
from datetime import UTC, datetime
from pathlib import Path

import numpy
import scipy

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "src"))

from relapse_competence.benchmark import _auc, collect_outcomes  # noqa: E402
from relapse_competence.config import Regime, SimulationConfig  # noqa: E402

#: The programme's operating point, unchanged: 200,000x, 200 loci, 25% of the
#: read budget on the electrical channel.
OPERATING_DEPTH = 200_000
OPERATING_LOCI = 200
ELECTRICAL_FRACTION = 0.25
TARGET_SPECIFICITY = 0.98

#: The thresholds set in advance, unchanged.
K1_THRESHOLD = 0.60
K3_THRESHOLD = 0.65

#: The state fraction of the MRD-positive patients who do not relapse. This is
#: an assumption the repository has never measured, so it is swept, not fixed.
PERSISTENT_FRACTIONS = (0.0, 0.05, 0.10, 0.20)
DEFAULT_PERSISTENT_FRACTION = 0.10

#: The leukocyte compartment's share of the channel signal. 0.99 is the regime
#: bulk plasma is in, and the value the localisation audit reports at.
LEUKOCYTE_FRACTIONS = (0.0, 0.5, 0.9, 0.99)
PRIMARY_LEUKOCYTE_FRACTION = 0.99

#: The per-molecule attribution rate. The specification leaves it to the pilot,
#: so the per-tumour result is swept over it rather than assumed.
ATTRIBUTION_RATES = (0.01, 0.05, 0.1, 0.25, 0.5, 1.0)
PRIMARY_ATTRIBUTION_RATE = 1.0

#: A deeper configuration, to ask whether a failing tumour is a depth problem.
DEEP_DEPTH = 2_000_000

#: The channels the gate review named as state candidates, per dataset.
CHANNELS = {
    "SCLC": ("KCNN4", "PIEZO1"),
    "NSCLC": ("KCNN4",),
}

#: The pooled inputs, as the localisation audit records them, for its control.
MEASURED = {
    ("NSCLC", "KCNN4"): {
        "fold": 3.6979371667856475,
        "state_fraction": 0.3916913946587537,
    },
    ("SCLC", "KCNN4"): {
        "fold": 2.5538652224413894,
        "state_fraction": 0.10402781802376122,
    },
    ("SCLC", "PIEZO1"): {
        "fold": 3.3631214355966152,
        "state_fraction": 0.10402781802376122,
    },
}

FOLDS_ARTEFACT = "results/per_library_folds/per_library_folds.json"
PER_PATIENT_ARTEFACT = "results/per_patient_audit/per_patient_audit.json"
LOCALISATION_ARTEFACT = "results/localisation_audit/localisation_audit.json"


def _run(
    patients: int,
    fold: float,
    state_fraction: float,
    leukocyte_fraction: float,
    attribution_rate: float = 0.0,
    informative_position_rate: float = 1.0,
    persistent_fraction: float = DEFAULT_PERSISTENT_FRACTION,
    depth: int = OPERATING_DEPTH,
    homogeneous_state: bool = False,
    matched_state: bool = False,
) -> dict:
    """One cohort, one set of inputs, the three statistics the audits report.

    ``homogeneous_state`` removes the simulator's between-patient spread in the
    state fraction, which is the per-patient audit's convention: the cohort then
    carries that library's own measured fraction and nothing else. The pooled
    control leaves the spread in place, because the committed pooled numbers
    were produced with it.
    """
    base = SimulationConfig(
        regime=Regime.POST_TREATMENT,
        seed=20261106,
        n_patients_per_arm=patients,
    )
    n_electrical = int(round(OPERATING_LOCI * ELECTRICAL_FRACTION))
    overrides: dict = {
        "electrical_fold_change": max(0.0, fold - 1.0),
        "state_fraction_resistant": state_fraction,
        "state_fraction_persistent": persistent_fraction,
        "sequencing_depth": depth,
        "n_loci": OPERATING_LOCI - n_electrical,
        "n_electrical_loci": n_electrical,
        "leukocyte_channel_fraction": leukocyte_fraction,
        "attribution_rate": attribution_rate,
        "informative_position_rate": informative_position_rate,
        "informative_positions_mean": 1.0,
    }
    if homogeneous_state:
        overrides["state_fraction_resistant_sd"] = 0.0
    if matched_state:
        # Both arms carry the same state fraction, so the only thing left
        # separating them is their burden.
        overrides["state_fraction_persistent"] = state_fraction
    config = replace(base, **overrides)

    outcomes, threshold = collect_outcomes(config, target_specificity=TARGET_SPECIFICITY)
    evaluation = [o for o in outcomes if o.split == "evaluation"]
    mrd = [o for o in evaluation if o.mrd_flagged]
    if not mrd:
        return {
            "read_threshold": threshold,
            "n_mrd_positive": 0,
            "n_relapsers": 0,
            "n_applicable": 0,
            "applicability": None,
            "auc_raw": None,
            "auc_localised": None,
            "auc_localised_corrected": None,
            "median_tumour_cfDNA_share": None,
        }

    # The participants the readout applies to: those with an informative
    # position. Counting a participant without one as a zero would measure the
    # fraction who are measurable rather than the discrimination.
    applicable = [o for o in mrd if o.has_informative_position]

    def _auc_of(field: str, rows: list) -> float | None:
        if len(rows) < 2:
            return None
        values = [getattr(o, field) for o in rows]
        if all(v == 0.0 for v in values):
            return None
        return _auc(values, [o.relapsed for o in rows])

    return {
        "read_threshold": threshold,
        "n_mrd_positive": len(mrd),
        "n_relapsers": sum(1 for o in mrd if o.relapsed),
        "n_applicable": len(applicable),
        "applicability": len(applicable) / len(mrd),
        "auc_raw": _auc_of("electrical_enrichment", mrd),
        "auc_localised": _auc_of("electrical_enrichment_localised", applicable),
        "auc_localised_corrected": _auc_of(
            "electrical_enrichment_localised_corrected", applicable
        ),
        "median_tumour_cfDNA_share": statistics.median(o.mutation_vaf for o in mrd),
    }


def _k_flags(auc: float | None) -> dict:
    return {
        "k1_fired": None if auc is None else auc <= K1_THRESHOLD,
        "k3_fired": None if auc is None else auc <= K3_THRESHOLD,
    }


def _spearman(a: list[float], b: list[float]) -> float | None:
    """Rank correlation, so a single extreme library cannot drive the number."""
    if len(a) < 3 or len(a) != len(b):
        return None
    rank_a = {value: index for index, value in enumerate(sorted(a))}
    rank_b = {value: index for index, value in enumerate(sorted(b))}
    x = [rank_a[value] for value in a]
    y = [rank_b[value] for value in b]
    mean_x = statistics.fmean(x)
    mean_y = statistics.fmean(y)
    numerator = sum((i - mean_x) * (j - mean_y) for i, j in zip(x, y))
    denominator = (
        sum((i - mean_x) ** 2 for i in x) * sum((j - mean_y) ** 2 for j in y)
    ) ** 0.5
    return numerator / denominator if denominator else None


def _spread(values: list[float]) -> dict:
    return {
        "min": min(values) if values else None,
        "median": statistics.median(values) if values else None,
        "max": max(values) if values else None,
    }


def _pooled_control(patients: int) -> dict:
    """The pooled inputs on this code path must reproduce the localisation audit."""
    committed: dict[tuple[str, str], dict] = {}
    path = REPO / LOCALISATION_ARTEFACT
    if path.exists():
        artefact = json.loads(path.read_text())
        for row in artefact.get("sweep", []):
            if (
                row["leukocyte_fraction"] == PRIMARY_LEUKOCYTE_FRACTION
                and row["attribution_rate"] == PRIMARY_ATTRIBUTION_RATE
                and row["informative_position_rate"] == 1.0
                and row["sequencing_depth"] == OPERATING_DEPTH
            ):
                committed[(row["dataset"], row["channel"])] = row

    entries: list[dict] = []
    for (dataset, channel), values in sorted(MEASURED.items()):
        result = _run(
            patients,
            values["fold"],
            values["state_fraction"],
            PRIMARY_LEUKOCYTE_FRACTION,
            PRIMARY_ATTRIBUTION_RATE,
        )
        reference = committed.get((dataset, channel), {})
        entry = {
            "dataset": dataset,
            "channel": channel,
            "inputs": values,
            "recomputed": {
                "auc_raw": result["auc_raw"],
                "auc_localised": result["auc_localised"],
                "auc_localised_corrected": result["auc_localised_corrected"],
            },
            "committed": {
                "auc_raw": reference.get("auc_raw"),
                "auc_localised": reference.get("auc_localised"),
                "auc_localised_corrected": reference.get("auc_localised_corrected"),
            },
        }
        entry["matches"] = all(
            reference.get(key) is not None
            and entry["recomputed"][key] is not None
            and abs(entry["recomputed"][key] - reference[key]) < 1e-9
            for key in ("auc_raw", "auc_localised", "auc_localised_corrected")
        )
        entries.append(entry)
        print(
            f"pooled control {dataset}/{channel}: "
            f"raw {result['auc_raw']:.6f} localised {result['auc_localised']:.6f} "
            f"corrected {result['auc_localised_corrected']:.6f} -> "
            f"{'MATCH' if entry['matches'] else 'MISMATCH'}"
        )
    return {
        "note": (
            "The pooled inputs, re-run on this script's code path at the "
            "localisation audit's operating point, must reproduce its committed "
            "AUCs exactly."
        ),
        "entries": entries,
        "all_match": all(e["matches"] for e in entries) if entries else False,
    }


def _committed_per_patient(root: Path) -> dict[tuple[str, str, str], float]:
    """The per-patient audit's committed compartment-free operating-point AUCs."""
    path = root / PER_PATIENT_ARTEFACT
    if not path.exists():
        return {}
    artefact = json.loads(path.read_text())
    return {
        (row["dataset"], row["accession"], row["channel"]): row["operating_point"]["auc"]
        for row in artefact["per_library"]
    }


def _per_library(patients: int) -> tuple[list[dict], dict, list[dict]]:
    folds_path = REPO / FOLDS_ARTEFACT
    if not folds_path.exists():
        raise SystemExit(
            "results/per_library_folds/per_library_folds.json is missing; run "
            "scripts/per_library_folds.py first"
        )
    folds = json.loads(folds_path.read_text())
    committed = _committed_per_patient(REPO)

    cache: dict[tuple, dict] = {}

    def cached(**kwargs) -> dict:
        key = tuple(sorted(kwargs.items()))
        if key not in cache:
            cache[key] = _run(patients, **kwargs)
        return cache[key]

    records: list[dict] = []
    control_entries: list[dict] = []
    for library in folds["per_library"]:
        dataset = library["dataset"]
        for channel in CHANNELS.get(dataset, ()):
            entry = library["channels"].get(channel)
            if entry is None or entry.get("status") != "ok":
                continue
            fold = entry.get("linear_fold")
            if fold is None:
                continue
            fraction = library["state_fraction"]

            # The compartment-free control, on the per-patient audit's own
            # settings: no leukocyte compartment, attribution off.
            control = cached(
                fold=fold,
                state_fraction=fraction,
                leukocyte_fraction=0.0,
                attribution_rate=0.0,
                persistent_fraction=DEFAULT_PERSISTENT_FRACTION,
                homogeneous_state=True,
            )
            reference = committed.get((dataset, library["accession"], channel))
            control_entries.append(
                {
                    "dataset": dataset,
                    "accession": library["accession"],
                    "channel": channel,
                    "recomputed_auc": control["auc_raw"],
                    "committed_auc": reference,
                    "matches": reference is not None
                    and control["auc_raw"] is not None
                    and abs(control["auc_raw"] - reference) < 1e-9,
                }
            )

            primary = cached(
                fold=fold,
                state_fraction=fraction,
                leukocyte_fraction=PRIMARY_LEUKOCYTE_FRACTION,
                attribution_rate=PRIMARY_ATTRIBUTION_RATE,
                persistent_fraction=DEFAULT_PERSISTENT_FRACTION,
                homogeneous_state=True,
            )
            primary_corrected = primary["auc_localised_corrected"]

            persistent_sweep = []
            for persistent in PERSISTENT_FRACTIONS:
                row = cached(
                    fold=fold,
                    state_fraction=fraction,
                    leukocyte_fraction=PRIMARY_LEUKOCYTE_FRACTION,
                    attribution_rate=PRIMARY_ATTRIBUTION_RATE,
                    persistent_fraction=persistent,
                    homogeneous_state=True,
                )
                persistent_sweep.append(
                    {
                        "state_fraction_persistent": persistent,
                        "auc_localised_corrected": row["auc_localised_corrected"],
                        **_k_flags(row["auc_localised_corrected"]),
                    }
                )

            leukocyte_sweep = []
            for leuk in LEUKOCYTE_FRACTIONS:
                row = cached(
                    fold=fold,
                    state_fraction=fraction,
                    leukocyte_fraction=leuk,
                    attribution_rate=PRIMARY_ATTRIBUTION_RATE,
                    persistent_fraction=DEFAULT_PERSISTENT_FRACTION,
                    homogeneous_state=True,
                )
                leukocyte_sweep.append(
                    {
                        "leukocyte_fraction": leuk,
                        "auc_raw": row["auc_raw"],
                        "auc_localised_corrected": row["auc_localised_corrected"],
                    }
                )

            attribution_sweep = []
            for rate in ATTRIBUTION_RATES:
                row = cached(
                    fold=fold,
                    state_fraction=fraction,
                    leukocyte_fraction=PRIMARY_LEUKOCYTE_FRACTION,
                    attribution_rate=rate,
                    persistent_fraction=DEFAULT_PERSISTENT_FRACTION,
                    homogeneous_state=True,
                )
                attribution_sweep.append(
                    {
                        "attribution_rate": rate,
                        "auc_localised_corrected": row["auc_localised_corrected"],
                        **_k_flags(row["auc_localised_corrected"]),
                    }
                )

            matched = cached(
                fold=fold,
                state_fraction=fraction,
                leukocyte_fraction=PRIMARY_LEUKOCYTE_FRACTION,
                attribution_rate=PRIMARY_ATTRIBUTION_RATE,
                homogeneous_state=True,
                matched_state=True,
            )

            deep = cached(
                fold=fold,
                state_fraction=fraction,
                leukocyte_fraction=PRIMARY_LEUKOCYTE_FRACTION,
                attribution_rate=PRIMARY_ATTRIBUTION_RATE,
                persistent_fraction=DEFAULT_PERSISTENT_FRACTION,
                depth=DEEP_DEPTH,
                homogeneous_state=True,
            )

            records.append(
                {
                    "dataset": dataset,
                    "accession": library["accession"],
                    "label": library["label"],
                    "treatment": library["treatment"],
                    "channel": channel,
                    "inputs": {
                        "n_malignant": library["n_malignant"],
                        "n_state": library["n_state"],
                        "state_fraction": fraction,
                        "abundance_fold": fold,
                        "electrical_fold_change": max(0.0, fold - 1.0),
                        "detection_ratio": entry.get("detection_ratio"),
                        "fold_stable": entry.get("fold_stable"),
                        "n_state_cells_for_fold": entry.get("n_state_cells"),
                    },
                    "compartment_free_control": {
                        "auc_raw": control["auc_raw"],
                        "read_threshold": control["read_threshold"],
                        **_k_flags(control["auc_raw"]),
                    },
                    "primary": {
                        "leukocyte_fraction": PRIMARY_LEUKOCYTE_FRACTION,
                        "attribution_rate": PRIMARY_ATTRIBUTION_RATE,
                        "state_fraction_persistent": DEFAULT_PERSISTENT_FRACTION,
                        "read_threshold": primary["read_threshold"],
                        "n_mrd_positive": primary["n_mrd_positive"],
                        "n_relapsers": primary["n_relapsers"],
                        "n_applicable": primary["n_applicable"],
                        "applicability": primary["applicability"],
                        "auc_raw": primary["auc_raw"],
                        "auc_localised": primary["auc_localised"],
                        "auc_localised_corrected": primary_corrected,
                        "median_tumour_cfDNA_share": primary[
                            "median_tumour_cfDNA_share"
                        ],
                        **_k_flags(primary_corrected),
                    },
                    "matched_state_control": {
                        "auc_raw": matched["auc_raw"],
                        "auc_localised": matched["auc_localised"],
                        "auc_localised_corrected": matched["auc_localised_corrected"],
                    },
                    "deep": {
                        "sequencing_depth": DEEP_DEPTH,
                        "auc_localised_corrected": deep["auc_localised_corrected"],
                        **_k_flags(deep["auc_localised_corrected"]),
                    },
                    "persistent_sensitivity": persistent_sweep,
                    "leukocyte_sweep": leukocyte_sweep,
                    "attribution_sweep": attribution_sweep,
                }
            )

    control = {
        "note": (
            "Each library re-run compartment-free with the attribution off must "
            "reproduce the per-patient audit's committed operating-point AUC, "
            "which proves the per-library inputs are identical."
        ),
        "entries": control_entries,
        "all_match": all(e["matches"] for e in control_entries)
        if control_entries
        else False,
        "n_checked": len(control_entries),
    }

    summaries: list[dict] = []
    for dataset, channels in CHANNELS.items():
        for channel in channels:
            subset = [
                r
                for r in records
                if r["dataset"] == dataset and r["channel"] == channel
            ]
            if not subset:
                continue
            corrected = [
                r["primary"]["auc_localised_corrected"]
                for r in subset
                if r["primary"]["auc_localised_corrected"] is not None
            ]
            raw = [
                r["primary"]["auc_raw"]
                for r in subset
                if r["primary"]["auc_raw"] is not None
            ]
            matched = [
                r["matched_state_control"]["auc_localised_corrected"]
                for r in subset
                if r["matched_state_control"]["auc_localised_corrected"] is not None
            ]
            compartment_free = [
                r["compartment_free_control"]["auc_raw"]
                for r in subset
                if r["compartment_free_control"]["auc_raw"] is not None
            ]
            summary = {
                    "dataset": dataset,
                    "channel": channel,
                    "n_libraries": len(subset),
                    "n_clearing_k3_corrected": sum(
                        1 for r in subset if r["primary"]["k3_fired"] is False
                    ),
                    "n_firing_k1_corrected": sum(
                        1 for r in subset if r["primary"]["k1_fired"] is True
                    ),
                    "auc_localised_corrected": {
                        "min": min(corrected) if corrected else None,
                        "median": statistics.median(corrected) if corrected else None,
                        "max": max(corrected) if corrected else None,
                    },
                    "auc_raw": {
                        "min": min(raw) if raw else None,
                        "median": statistics.median(raw) if raw else None,
                        "max": max(raw) if raw else None,
                    },
                    "matched_state_control_auc_corrected": {
                        "min": min(matched) if matched else None,
                        "median": statistics.median(matched) if matched else None,
                        "max": max(matched) if matched else None,
                    },
                    "compartment_free_control_auc": {
                        "min": min(compartment_free) if compartment_free else None,
                        "median": statistics.median(compartment_free)
                        if compartment_free
                        else None,
                        "max": max(compartment_free) if compartment_free else None,
                    },
                    "n_clearing_k3_compartment_free": sum(
                        1
                        for r in subset
                        if r["compartment_free_control"]["k3_fired"] is False
                    ),
                    "n_clearing_k3_at_persistent_0": sum(
                        1
                        for r in subset
                        if r["persistent_sensitivity"][0]["k3_fired"] is False
                    ),
                    "n_clearing_k3_at_persistent_020": sum(
                        1
                        for r in subset
                        if r["persistent_sensitivity"][-1]["k3_fired"] is False
                    ),
                    "n_clearing_k3_at_attribution_001": sum(
                        1
                        for r in subset
                        if r["attribution_sweep"][0]["k3_fired"] is False
                    ),
                    "n_clearing_k3_at_depth_2m": sum(
                        1 for r in subset if r["deep"]["k3_fired"] is False
                    ),
                }

            by_treatment: list[dict] = []
            for treatment in sorted({r["treatment"] or "unlabelled" for r in subset}):
                rows = [r for r in subset if (r["treatment"] or "unlabelled") == treatment]
                values = [
                    r["primary"]["auc_localised_corrected"]
                    for r in rows
                    if r["primary"]["auc_localised_corrected"] is not None
                ]
                by_treatment.append(
                    {
                        "treatment": treatment,
                        "n_libraries": len(rows),
                        "n_clearing_k3": sum(
                            1 for r in rows if r["primary"]["k3_fired"] is False
                        ),
                        "auc_localised_corrected": _spread(values),
                    }
                )
            summary["by_treatment"] = by_treatment

            summary["n_clearing_k3_by_persistent_fraction"] = {
                str(subset[0]["persistent_sensitivity"][index]["state_fraction_persistent"]): sum(
                    1
                    for r in subset
                    if r["persistent_sensitivity"][index]["k3_fired"] is False
                )
                for index in range(len(subset[0]["persistent_sensitivity"]))
            }
            summary["n_clearing_k3_by_attribution_rate"] = {
                str(subset[0]["attribution_sweep"][index]["attribution_rate"]): sum(
                    1
                    for r in subset
                    if r["attribution_sweep"][index]["k3_fired"] is False
                )
                for index in range(len(subset[0]["attribution_sweep"]))
            }
            summary["n_clearing_k3_by_leukocyte_fraction"] = {
                str(subset[0]["leukocyte_sweep"][index]["leukocyte_fraction"]): sum(
                    1
                    for r in subset
                    if r["leukocyte_sweep"][index]["auc_localised_corrected"] is not None
                    and r["leukocyte_sweep"][index]["auc_localised_corrected"]
                    > K3_THRESHOLD
                )
                for index in range(len(subset[0]["leukocyte_sweep"]))
            }
            summary["auc_localised_corrected_by_leukocyte_fraction"] = {
                str(subset[0]["leukocyte_sweep"][index]["leukocyte_fraction"]): _spread(
                    [
                        r["leukocyte_sweep"][index]["auc_localised_corrected"]
                        for r in subset
                        if r["leukocyte_sweep"][index]["auc_localised_corrected"]
                        is not None
                    ]
                )
                for index in range(len(subset[0]["leukocyte_sweep"]))
            }
            summary["auc_raw_by_leukocyte_fraction"] = {
                str(subset[0]["leukocyte_sweep"][index]["leukocyte_fraction"]): _spread(
                    [
                        r["leukocyte_sweep"][index]["auc_raw"]
                        for r in subset
                        if r["leukocyte_sweep"][index]["auc_raw"] is not None
                    ]
                )
                for index in range(len(subset[0]["leukocyte_sweep"]))
            }
            summary["spearman"] = {
                "corrected_vs_state_fraction": _spearman(
                    [
                        r["primary"]["auc_localised_corrected"]
                        for r in subset
                        if r["primary"]["auc_localised_corrected"] is not None
                    ],
                    [
                        r["inputs"]["state_fraction"]
                        for r in subset
                        if r["primary"]["auc_localised_corrected"] is not None
                    ],
                ),
                "corrected_vs_abundance_fold": _spearman(
                    [
                        r["primary"]["auc_localised_corrected"]
                        for r in subset
                        if r["primary"]["auc_localised_corrected"] is not None
                    ],
                    [
                        r["inputs"]["abundance_fold"]
                        for r in subset
                        if r["primary"]["auc_localised_corrected"] is not None
                    ],
                ),
                "compartment_free_vs_corrected": _spearman(
                    [
                        r["compartment_free_control"]["auc_raw"]
                        for r in subset
                        if r["primary"]["auc_localised_corrected"] is not None
                        and r["compartment_free_control"]["auc_raw"] is not None
                    ],
                    [
                        r["primary"]["auc_localised_corrected"]
                        for r in subset
                        if r["primary"]["auc_localised_corrected"] is not None
                        and r["compartment_free_control"]["auc_raw"] is not None
                    ],
                ),
            }
            summaries.append(summary)
    return records, control, summaries


def _tsv(records: list[dict]) -> str:
    header = [
        "dataset",
        "accession",
        "label",
        "treatment",
        "channel",
        "n_malignant",
        "n_state",
        "state_fraction",
        "abundance_fold",
        "fold_stable",
        "auc_compartment_free_control",
        "auc_raw_primary",
        "auc_localised_primary",
        "auc_localised_corrected_primary",
        "k1_fired",
        "k3_fired",
        "auc_corrected_matched_state",
        "auc_corrected_depth_2m",
    ]
    for persistent in PERSISTENT_FRACTIONS:
        header.append(f"auc_corrected_persistent_{persistent:.2f}")
    for leuk in LEUKOCYTE_FRACTIONS:
        header.append(f"auc_raw_leuk_{leuk:.2f}")
        header.append(f"auc_corrected_leuk_{leuk:.2f}")
    for rate in ATTRIBUTION_RATES:
        header.append(f"auc_corrected_attribution_{rate:.2f}")

    lines = ["\t".join(header)]
    for r in records:
        primary = r["primary"]
        cells = [
            r["dataset"],
            r["accession"],
            r["label"],
            r["treatment"] or "",
            r["channel"],
            str(r["inputs"]["n_malignant"]),
            str(r["inputs"]["n_state"]),
            f"{r['inputs']['state_fraction']:.6f}",
            f"{r['inputs']['abundance_fold']:.6f}",
            "yes" if r["inputs"]["fold_stable"] else "no",
            f"{r['compartment_free_control']['auc_raw']:.6f}",
            f"{primary['auc_raw']:.6f}",
            f"{primary['auc_localised']:.6f}",
            f"{primary['auc_localised_corrected']:.6f}",
            "yes" if primary["k1_fired"] else "no",
            "yes" if primary["k3_fired"] else "no",
            f"{r['matched_state_control']['auc_localised_corrected']:.6f}",
            f"{r['deep']['auc_localised_corrected']:.6f}",
        ]
        for entry in r["persistent_sensitivity"]:
            cells.append(f"{entry['auc_localised_corrected']:.6f}")
        for entry in r["leukocyte_sweep"]:
            cells.append(f"{entry['auc_raw']:.6f}")
            cells.append(f"{entry['auc_localised_corrected']:.6f}")
        for entry in r["attribution_sweep"]:
            cells.append(f"{entry['auc_localised_corrected']:.6f}")
        lines.append("\t".join(cells))
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--patients", type=int, default=800)
    parser.add_argument("--outdir", default="results/per_patient_localisation")
    parser.add_argument(
        "--leukocyte-fractions",
        default="",
        help=(
            "comma-separated leukocyte fractions for the per-library sweep; "
            "empty keeps the committed tuple, which is what the committed "
            "artefact was generated with"
        ),
    )
    args = parser.parse_args(argv)

    global LEUKOCYTE_FRACTIONS
    audit_id = "per-patient-localisation-audit-2026-12"
    if args.leukocyte_fractions:
        LEUKOCYTE_FRACTIONS = tuple(
            float(part) for part in args.leukocyte_fractions.split(",") if part.strip()
        )
        audit_id += "-calibrated"

    outdir = REPO / args.outdir
    outdir.mkdir(parents=True, exist_ok=True)

    pooled_control = _pooled_control(args.patients)
    if not pooled_control["all_match"]:
        print(
            "the pooled inputs do not reproduce the localisation audit's "
            "committed AUCs; the per-library numbers are not comparable with "
            "them",
            file=sys.stderr,
        )
        return 1

    records, per_patient_control, summaries = _per_library(args.patients)
    for entry in per_patient_control["entries"]:
        if not entry["matches"]:
            print(
                f"per-patient control MISMATCH {entry['dataset']}/"
                f"{entry['accession']}/{entry['channel']}: recomputed "
                f"{entry['recomputed_auc']} committed {entry['committed_auc']}",
                file=sys.stderr,
            )
    if not per_patient_control["all_match"]:
        print(
            "the per-library inputs do not reproduce the per-patient audit's "
            "committed AUCs; the comparison with it is not valid",
            file=sys.stderr,
        )
        return 1
    print(
        f"per-patient control: {per_patient_control['n_checked']} libraries "
        f"reproduce the committed compartment-free AUCs"
    )

    document = {
        "audit": {
            "id": audit_id,
            "generated_by": "scripts/per_patient_localisation_audit.py",
            "generated_at": datetime.now(UTC).isoformat(),
            "command": " ".join(sys.argv),
            "python": platform.python_version(),
            "numpy": numpy.__version__,
            "scipy": scipy.__version__,
            "patients_per_arm": args.patients,
            "seed": 20261106,
            "operating_point": {
                "sequencing_depth": OPERATING_DEPTH,
                "total_loci": OPERATING_LOCI,
                "electrical_fraction": ELECTRICAL_FRACTION,
                "leukocyte_fraction": PRIMARY_LEUKOCYTE_FRACTION,
                "attribution_rate": PRIMARY_ATTRIBUTION_RATE,
                "informative_position_rate": 1.0,
                "state_fraction_persistent": DEFAULT_PERSISTENT_FRACTION,
            },
            "k1_auc_threshold": K1_THRESHOLD,
            "k3_auc_threshold": K3_THRESHOLD,
            "persistent_state_fractions": list(PERSISTENT_FRACTIONS),
            "leukocyte_fractions": list(LEUKOCYTE_FRACTIONS),
            "attribution_rates": list(ATTRIBUTION_RATES),
            "deep_depth": DEEP_DEPTH,
            "note": (
                "The per-library projection holds the relapsers' state fraction "
                "at that library's measured value with no between-patient "
                "spread, as the per-patient audit does. The MRD-positive "
                "patients who do not relapse are assigned a state fraction this "
                "repository has never measured, so it is swept. The leukocyte "
                "compartment and the attribution model are switched on here, "
                "which is the combination the per-patient audit left out."
            ),
        },
        "pooled_control": pooled_control,
        "per_patient_control": per_patient_control,
        "summaries": summaries,
        "per_library": records,
    }

    (outdir / "per_patient_localisation.json").write_text(
        json.dumps(document, indent=2) + "\n"
    )
    (outdir / "per_patient_localisation.tsv").write_text(_tsv(records))

    for summary in summaries:
        corrected = summary["auc_localised_corrected"]
        print(
            f"{summary['dataset']}/{summary['channel']}: "
            f"{summary['n_clearing_k3_corrected']}/{summary['n_libraries']} clear "
            f"K3 on the floor-corrected attributed statistic "
            f"(min {corrected['min']:.4f}, median {corrected['median']:.4f}, "
            f"max {corrected['max']:.4f}); "
            f"raw median {summary['auc_raw']['median']:.4f}; "
            f"matched-state median "
            f"{summary['matched_state_control_auc_corrected']['median']:.4f}"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
