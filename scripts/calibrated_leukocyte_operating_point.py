#!/usr/bin/env python3
"""The plasma operating point at the measured blood leukocyte level.

The leukocyte audit sweeps the leukocyte compartment's share of the channel
signal over 0, 0.5, 0.9 and 0.99. The blood-leukocyte reference
(``scripts/blood_leukocyte_kcnn4_reference.py``) measured where a circulating
leukocyte actually sits, and the answer falls in a region the committed sweep
never ran: below 0.5, and in the model's own units -- the leukocyte level
divided by the tumour's other-malignant level, which is what
``simulator.py`` line 599 normalises to 1 and line 618 sets
``leukocyte_channel_fraction`` to.

The three calibrated settings, and where each comes from:

===============  ==========================================================
0.08             neutrophil-only bound. Human Protein Atlas bulk sorted
                 neutrophils, 1.1 nTPM against 10.2 nTPM for total PBMC;
                 the nTPM/100 bridge is validated against this repository's
                 own PBMC measurement (10.2/100 = 0.102 against a measured
                 0.0993 per-cell and 0.1052 pooled). A pool that is entirely
                 granulocyte therefore sits an order of magnitude below the
                 mononuclear figure.
0.61             blood, 10x 3' arm, day 0: 0.0862 counts per 10,000 against
                 the tumour's other-malignant 0.1404.
0.71             blood, 10x 5' arm, day 0: 0.0993 counts per 10,000 against
                 0.1404. The 5' arm is the chemistry the source cohort was
                 measured on.
===============  ==========================================================

The committed fractions are re-run as controls, so this run is comparable
with the committed artefact, and five points between 1e-6 and 1e-2 are added
because the arithmetic in the reference audit puts the inversion's crossover
there -- which is where the measured settings are *not*, and that is the
result this script is for.

Nothing in the committed scripts or artefacts is modified: this script
imports the leukocyte audit's own ``_run`` and constants.

Run
---
    python scripts/calibrated_leukocyte_operating_point.py --patients 800
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import platform
import sys
from datetime import UTC, datetime
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]


def _load_module(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


audit = _load_module("leukocyte_audit", REPO / "scripts" / "leukocyte_audit.py")

#: The committed sweep's fractions, re-run here as controls.
COMMITTED_FRACTIONS: tuple[float, ...] = (0.0, 0.5, 0.9, 0.99)

#: The calibrated settings, with their provenance.
CALIBRATED_FRACTIONS: dict[float, str] = {
    0.08: (
        "neutrophil-only bound: HPA bulk sorted neutrophils 1.1 nTPM against "
        "10.2 nTPM total PBMC, bridged by nTPM/100 and divided by the tumour's "
        "other-malignant level 0.1404"
    ),
    0.61: (
        "blood 10x 3' day 0: 0.0862 counts per 10,000 divided by the tumour's "
        "other-malignant level 0.1404"
    ),
    0.71: (
        "blood 10x 5' day 0: 0.0993 counts per 10,000 divided by the tumour's "
        "other-malignant level 0.1404"
    ),
}

#: Where the inversion's crossover is expected, from the model's own
#: arithmetic rather than from a run.
CROSSOVER_FRACTIONS: tuple[float, ...] = (1e-6, 1e-5, 1e-4, 1e-3, 1e-2)

#: The leukocyte reference set sizes the manuscript reports: none, and the
#: 20 loci the operating-point derivation selected.
REFERENCE_LOCI: tuple[int, ...] = (0, 20)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--patients", type=int, default=800)
    parser.add_argument("--outdir", default="results/leukocyte_calibrated")
    args = parser.parse_args(argv)

    outdir = REPO / args.outdir
    outdir.mkdir(parents=True, exist_ok=True)

    # --- the committed control, unchanged ---
    control: list[dict] = []
    for (dataset, channel), values in audit.MEASURED.items():
        result = audit._run(
            args.patients, values["fold"], values["state_fraction"], 1, 0.0
        )
        published = audit.PUBLISHED_AUC.get((dataset, channel))
        matches = (
            published is not None
            and result["auc_raw"] is not None
            and abs(result["auc_raw"] - published) < 1e-9
        )
        control.append(
            {
                "dataset": dataset,
                "channel": channel,
                "recomputed_auc_raw": result["auc_raw"],
                "published_auc": published,
                "matches": matches,
            }
        )
        print(
            f"control {dataset}/{channel}: raw AUC {result['auc_raw']:.6f} vs "
            f"published {published} -> {'MATCH' if matches else 'MISMATCH'}",
            flush=True,
        )
    if not all(entry["matches"] for entry in control):
        print(
            "the control does not reproduce the published AUCs; the calibrated "
            "sweep would not be comparable with them",
            file=sys.stderr,
        )
        return 1

    fractions = sorted(
        set(COMMITTED_FRACTIONS)
        | set(CALIBRATED_FRACTIONS)
        | set(CROSSOVER_FRACTIONS)
    )

    rows: list[dict] = []
    for (dataset, channel), values in audit.MEASURED.items():
        for fraction in fractions:
            for n_reference in REFERENCE_LOCI:
                result = audit._run(
                    args.patients,
                    values["fold"],
                    values["state_fraction"],
                    1,
                    fraction,
                    n_reference_loci=n_reference,
                )
                rows.append(
                    {
                        "dataset": dataset,
                        "channel": channel,
                        "tumour_share_multiplier": 1,
                        "leukocyte_fraction": fraction,
                        "calibration": CALIBRATED_FRACTIONS.get(fraction, ""),
                        "n_leukocyte_reference_loci": n_reference,
                        "n_mrd_positive": result["n_mrd_positive"],
                        "n_relapsers": result["n_relapsers"],
                        "auc_raw": result["auc_raw"],
                        "auc_attributable": result["auc_attributable"],
                        "auc_reference_corrected": result["auc_reference_corrected"],
                        "median_tumour_cfDNA_share": result[
                            "median_tumour_cfDNA_share"
                        ],
                        "median_tumour_cfDNA_share_relapsers": result[
                            "median_tumour_cfDNA_share_relapsers"
                        ],
                        "median_tumour_cfDNA_share_non_relapsers": result[
                            "median_tumour_cfDNA_share_non_relapsers"
                        ],
                        "enrichment_noise_relapsers": result[
                            "enrichment_noise_relapsers"
                        ],
                        "enrichment_noise_non_relapsers": result[
                            "enrichment_noise_non_relapsers"
                        ],
                    }
                )
                print(
                    f"{dataset}/{channel} leuk={fraction:<8g} ref={n_reference:>2} "
                    f"n_mrd={result['n_mrd_positive']:>4}  "
                    f"raw={result['auc_raw']:.4f}  "
                    f"oracle={result['auc_attributable']:.4f}  "
                    f"reference={result['auc_reference_corrected']:.4f}",
                    flush=True,
                )

    import numpy
    import scipy

    document = {
        "audit": {
            "id": "calibrated-leukocyte-operating-point-2026-12",
            "generated_by": "scripts/calibrated_leukocyte_operating_point.py",
            "generated_at": datetime.now(UTC).isoformat(),
            "command": " ".join(sys.argv),
            "python": platform.python_version(),
            "numpy": numpy.__version__,
            "scipy": scipy.__version__,
            "patients_per_arm": args.patients,
            "operating_point": {
                "sequencing_depth": audit.OPERATING_DEPTH,
                "total_loci": audit.OPERATING_LOCI,
                "electrical_fraction": audit.ELECTRICAL_FRACTION,
            },
            "leukocyte_fractions": fractions,
            "calibrated_fractions": {
                str(k): v for k, v in sorted(CALIBRATED_FRACTIONS.items())
            },
            "reference_loci": list(REFERENCE_LOCI),
            "note": (
                "The leukocyte parameter is a level ratio in the model's own "
                "units (simulator.py lines 599 and 618): the leukocyte's "
                "channel level divided by the tumour's other-malignant level. "
                "The calibrated settings are that ratio for a blood leukocyte, "
                "measured by scripts/blood_leukocyte_kcnn4_reference.py."
            ),
        },
        "control": control,
        "sweep": rows,
    }
    (outdir / "operating_point_calibrated.json").write_text(
        json.dumps(document, indent=2) + "\n", encoding="utf-8"
    )

    header = [
        "dataset",
        "channel",
        "leukocyte_fraction",
        "calibration",
        "n_leukocyte_reference_loci",
        "n_mrd_positive",
        "n_relapsers",
        "auc_raw",
        "auc_attributable",
        "auc_reference_corrected",
        "median_tumour_cfDNA_share",
    ]
    lines = ["\t".join(header)]
    for row in rows:
        lines.append(
            "\t".join(
                [
                    row["dataset"],
                    row["channel"],
                    f"{row['leukocyte_fraction']:g}",
                    row["calibration"],
                    str(row["n_leukocyte_reference_loci"]),
                    str(row["n_mrd_positive"]),
                    str(row["n_relapsers"]),
                    f"{row['auc_raw']:.6f}",
                    f"{row['auc_attributable']:.6f}",
                    f"{row['auc_reference_corrected']:.6f}",
                    f"{row['median_tumour_cfDNA_share']:.6e}",
                ]
            )
        )
    (outdir / "operating_point_calibrated.tsv").write_text(
        "\n".join(lines) + "\n", encoding="utf-8"
    )
    print(f"wrote {outdir / 'operating_point_calibrated.json'}")
    print(f"wrote {outdir / 'operating_point_calibrated.tsv'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
