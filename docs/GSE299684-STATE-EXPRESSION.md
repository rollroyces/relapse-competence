# GSE299684 — is the relapse-competent state electrically readable?

**Audit ID:** `gse299684-state-expression-2026-11`
**Date of run:** 2026-11-07
**Dataset:** GSE299684 — the GEO deposit of PMID 42019833 (Stewart et al., *YAP1 Defines an Emergent, Plastic Population of Relapsed SCLC*, J Thorac Oncol 2026), public since 2026-05-15
**Reproduce:** `python scripts/download_gse299684.py && python scripts/gse299684_state_expression.py`
**Machine-readable artefacts:** `results/gse299684/state_expression.json`,
`results/gse299684/state_expression.tsv`

---

## 1. The question

The D0 window audit ended with a gate it could not fire. Bulk normal tissue
cannot distinguish *"conditionally selective"* from *"no window"*, because
conditional selectivity is a property of a **state** and bulk tissue has no
state ([`D0-TARGET-WINDOW-AUDIT.md`](D0-TARGET-WINDOW-AUDIT.md) §6). The
audit therefore deferred the gate to state-resolved expression and noted that
the anchor dataset of the programme is public, so the deferred gate does not
have to wait for a data-access application.

This document runs that measurement. The question is narrow and answerable:

> Do the cells of the relapse-competent state express the candidate ion
> channels more than the surrounding tumour — and more than the
> tumour-infiltrating immune cells?

The answer is **yes for two channels, and it differs between them in a way
that matters for the programme**.

---

## 2. The dataset, and a submission-side discrepancy

Fifteen single-cell libraries of relapsed SCLC from seven metastatic sites:
liver core needle biopsy (3), lung (4), head and neck (2), adrenal (2), brain
(2), retroperitoneum (1), lymph node (1). The four lung libraries are two core
needle biopsies, one surgical resection and one lung/mediastinal core needle
biopsy. The GEO record states every library is from a relapsed patient.

Two accessions carry **deposited file names that belong to the other
accession**: `GSM9043721` (GEO title *SC409_SC363A*, brain surgical
resection) holds files named `SC354_SC396-A`, and `GSM9043722` (GEO title
*SC354_SC396-A*, lung core needle biopsy) holds files named `SC409_SC363A`.
The accession identity comes from the GEO record, which is authoritative; the
discrepancy is recorded in `data/gse299684/manifest.tsv` and in the artefact
rather than silently resolved. It affects the site attribution of two
libraries and nothing else.

---

## 3. The state call, and how it was validated

The state is called by **YAP1 expression**, exactly as the paper defines it.
Because a state defined by the same axis as the feature under test would be
circular, the call is validated against an axis the paper reports
independently: YAP1(+) cells **coexpress CD276 (B7-H3), TACSTD2 (TROP2) and
ERBB2, and lose DLL3, SEZ6 and CEACAM5**. None of those six genes is an ion
channel.

**All six markers reproduce the reported direction, under all three state
definitions** (2,872 / 1,185 / 2,761 state cells respectively). Pooled over
all 15 libraries, at the primary definition:

| Marker | Expected | YAP1+ | YAP1− | Detection YAP1+ | Detection YAP1− | Reproduced |
|---|---|---:|---:|---:|---:|:--:|
| CD276 | up | 0.184 | 0.088 | 0.433 | 0.179 | yes |
| TACSTD2 | up | 1.464 | 0.234 | 0.796 | 0.145 | yes |
| ERBB2 | up | 0.252 | 0.052 | 0.487 | 0.095 | yes |
| DLL3 | down | 0.050 | 0.212 | 0.123 | 0.297 | yes |
| SEZ6 | down | 0.020 | 0.112 | 0.060 | 0.198 | yes |
| CEACAM5 | down | 0.042 | 0.172 | 0.045 | 0.116 | yes |

The values are mean log-normalised expression per cell, with the fraction of
cells expressing the gene alongside; both come from
`results/gse299684/state_expression.json` and are checked against it in CI.

Two pipeline checks against the paper's own numbers:

| Check | This analysis | The paper |
|---|---:|---:|
| Cells passing QC | 72,185 | 69,677 |
| Cancer cells | 27,608 | 35,920 |

The cell count agrees closely. The cancer-cell count is lower because this
analysis calls malignant cells by marker module, whereas the paper used cell
calls, neuroendocrine genes **and inferred copy number**. A copy-number-based
*call* would recover more cells and is not implemented; what is implemented is
a copy-number-based *filter* (§6), which shows that the conclusions do not
depend on which cells were called malignant.

---

## 4. The result

72,185 cells pass QC; 27,608 are called malignant; 2,872 of them carry a
YAP1 transcript. The contrast that matters is **within the tumour**: state
cells against the other malignant cells of the same biopsies.

| Channel | Detection: state | Detection: other tumour | Detection: immune | Detection ratio | Linear fold vs other tumour | Linear fold vs immune | p (Mann-Whitney) | q (FDR) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| **KCNN4** | 0.314 | 0.086 | 0.046 | **3.64** | 2.55 | 2.46 | 8.2e-288 | 2.9e-287 |
| **PIEZO1** | 0.388 | 0.056 | 0.056 | **6.91** | 3.36 | 1.87 | <1e-300 | <1e-300 |
| CACNA1E | 0.014 | 0.016 | 0.002 | 0.89 | 1.11 | 1.51 | 0.45 | 0.45 |
| KCNA3 | 0.005 | 0.010 | 0.025 | 0.54 | 0.21 | 0.03 | 0.018 | 0.022 |
| TMEM150C | 0.135 | 0.177 | 0.010 | 0.76 | 0.36 | 3.50 | 2.3e-12 | 3.2e-12 |
| STOML3 | 0.001 | 0.028 | 0.000 | 0.037 | 0.019 | 30.2 | 1.9e-18 | 3.3e-18 |
| PIEZO2 | 0.049 | 0.101 | 0.007 | 0.48 | 0.16 | 0.97 | 7.7e-22 | 1.8e-21 |

"Detection" is the fraction of cells with at least one transcript; it is the
interpretable quantity, because a channel that is present in 39% of state
cells and 6% of neighbouring tumour cells is a different channel from one
present in both. "Linear fold" is the ratio of mean expression in counts per
10,000; the mean of log values is not a fold change, and both are reported.

**Two channels are enriched in the state: KCa3.1 (KCNN4) and Piezo1 (PIEZO1).**
The other five are not, and three of them — TMEM150C, STOML3 and PIEZO2 — are
significantly *depleted*. That depletion is real rather than a sequencing-depth
artefact: the state cells are **more** complex, not less (median 5,574 genes
detected per state cell against 3,788 in other tumour cells and 1,368 in
immune cells), and the housekeeping controls are higher in the state too
(ACTB detected in 98.9% of state cells against 95.2% of other tumour cells;
GAPDH 98.5% against 94.4%; RPL13A 98.6% against 94.6%).

Two of the results are worth naming separately because they are what a
reader would want to know anyway:

- **KCNA3 is an immune channel.** Detected in 2.5% of immune cells against
  0.5–1.0% of tumour cells, and *depleted* in the state. Kv1.3 is a
  T-cell channel, and the data agree with the plan's reading of it: the
  state-modulating arm, not a tumour-selective drug target.
- **The state has a PIEZO1-high / PIEZO2-low profile.** PIEZO2 falls to 0.16×
  its level in neighbouring tumour cells while PIEZO1 rises to 3.36×. The
  programme's objection to a Piezo1 drug was never PIEZO2 *inside the state* —
  it was PIEZO2 in normal tissue, where bulk expression is indistinguishable
  (window fold 1.043 in the D0 audit). This measurement does not remove that
  objection; it locates the problem precisely.

---

## 5. Where the state is electrically marked — and where it is not

This is the part that changes the programme, because the programme's target
tissue is lung and this dataset is mostly not lung.

| Site (as named by GEO) | Libraries | State cells | Other tumour cells | KCNN4 detection ratio | PIEZO1 detection ratio |
|---|---:|---:|---:|---:|---:|
| liver core needle biopsy | 3 | 2,415 | 4,827 | 1.49 | 2.15 |
| lung core needle biopsy | 2 | 60 | 5,940 | **0.92** | 2.16 |
| lung surgical resection | 1 | 37 | 571 | **0.00** | 6.17 |
| lung/mediastinal core needle biopsy | 1 | 24 | 296 | **0.37** | 6.17 |
| head and neck core needle biopsy | 2 | 175 | 5,995 | 5.71 | 14.52 |
| adrenal gland core needle biopsy | 2 | 24 | 4,499 | 1.73 | 24.45 |
| brain surgical resection | 2 | 120 | 682 | 14.21 | 2.68 |
| retroperitoneal core needle biopsy | 1 | 17 | 1,924 | 3.81 | 37.73 |
| lymph node core needle biopsy | 1 | 0 | 2 | — | — |

**PIEZO1 marks the state at every site, including lung.** Pooled by site, its
detection ratio exceeds 1 in all seven sites with state cells.
**KCNN4 does not mark the state in lung** (ratios 0.92, 0.00, 0.37), while it
does so in brain, head and neck, adrenal and retroperitoneum. That is a
finding about relapsed SCLC; the NSCLC replication
([`GSE353299-STATE-EXPRESSION.md`](GSE353299-STATE-EXPRESSION.md)) finds
KCNN4 marking the state in EGFR-mutant lung at 2.97×, so the SCLC result does
not generalise across diseases.

The lung estimates rest on 121 state cells across four libraries in three
groupings, so they are imprecise; but they are not positive, and the three
groupings do not agree with each other in the positive direction.

Per library the picture is close to the per-site one, but not identical, and
the exception matters: PIEZO1's detection ratio exceeds 1 in **13 of the 14**
libraries with a usable estimate, and falls below it in **one** —
`GSM9043722`, a lung core-needle biopsy with **9** state cells, where 0 of 9
state cells express PIEZO1 against 3.6% of the other tumour cells. That single
library is 7% of the lung state cells, so it moves the lung ratio from
"clearly positive" towards "positive but imprecise"; it does not reverse it.
KCNN4's ratio exceeds 1 in 5 libraries and falls below it in 7.

---

## 6. Robustness

**Leave-one-library-out.** The pooled estimate is not carried by one library:
for KCNN4 the detection ratio stays within **2.28–4.07** whichever library is
removed, with the largest p-value still at 8.5e-21; for PIEZO1 within
**5.77–11.72**, with p at the numerical floor. For the other five channels
the sign flips or the significance disappears as soon as a library is
removed, which is what a null result looks like.

**Definition sweep.** Every number above is computed under a permissive state
call (any YAP1 transcript). The analysis is repeated with a stricter call
(at least two transcripts) and with a quantile call (top decile of YAP1
expression among malignant cells). The conclusions do not move: KCNN4's
detection ratio is 3.64 / 3.45 / 3.58, PIEZO1's is 6.91 / 6.58 / 6.90, and the
other five stay negative under all three.

**Cell-calling robustness.** The malignant call decides which cells the
contrast is made on, so the whole analysis is recomputed under three stricter
calls. The published numbers are not moved by this; the point is to show the
conclusion does not depend on the call.

| Cell call | Malignant kept | Dropped | State signature | KCNN4 ratio | PIEZO1 ratio | Lung KCNN4 (max) | Lung PIEZO1 (min) |
|---|---:|---:|:--:|---:|---:|---:|---:|
| `primary` — marker module, the published call | 27,608 | 0 | 6/6 | 3.64 | 6.91 | 0.92 | 2.16 |
| `cnv_tightened` — minus the calls that look non-malignant by copy number | 12,853 | 14,755 | 6/6 | 4.29 | 6.18 | 0.80 | 2.88 |
| `ptprc_filtered` — minus the calls expressing the pan-immune gene | 26,961 | 647 | 6/6 | 3.68 | 6.93 | 0.93 | 2.22 |
| `cnv_and_ptprc` — both filters | 12,550 | 15,058 | 6/6 | 4.34 | 6.26 | 0.82 | 3.01 |

Three readings. The state signature reproduces 6/6 under every call, so the
state is not an artefact of which cells were called malignant. KCNN4's
enrichment *strengthens* under the copy-number-tightened call (3.64 → 4.29):
the malignant calls that look non-malignant by copy number were diluting it,
not creating it. And the two load-bearing claims survive both filters — in
lung, KCNN4's detection ratio stays below 1 (0.80–0.93) and PIEZO1's stays
above 1 (2.16–3.01) under every call.

The copy-number filter is severe — it drops 53% of the malignant calls, and
the lung state cells fall to between 5 and 30 per grouping — so the lung
estimates under it are thin. The direction is preserved; the precision is not.

**What the copy-number proxy cannot do.** The proxy is the dispersion of a
coarsely positionally smoothed expression signal. It separates malignant from
non-malignant cells well enough to be useful — 92% to 96% of immune and
stromal cells per library fall below the malignant median — but it does
**not** reproduce the paper's finer copy-number-diversity comparison between
YAP1(+) and YAP1(-) cells: the YAP1(+) group has the higher dispersion in 5 of
the 13 libraries with enough cells, and the lower dispersion in the other 8.
That is recorded as a negative rather than used as a third validation axis:
this proxy computes a related quantity, not the paper's metric, and the paper's
finding is not re-verified here.

**The state fraction is concentrated, and the analysis says so.** One liver
library holds 1,965 of the 2,872 state cells (68%); **13 of the 15** libraries
have fewer than 200. That is why per-library estimates are noisy and why the
per-site table, not the pooled table, is the one to read for a site-specific
claim.

**A caveat on the malignant call.** 5.2% of the cells called YAP1(+) and
malignant express PTPRC, the pan-immune gene, against 2.0% of the other
malignant calls — so there is a small amount of immune contamination or
doublet content in the state group. This would bias the state group *towards*
immune expression, which would understate, not overstate, the channel
enrichment.

---

## 7. What this does and does not establish

**Established, on public data, with no application:**

1. The relapse-competent state of relapsed SCLC is electrically marked.
   Two of the seven candidate channels are expressed in substantially more
   state cells than in the surrounding tumour of the same biopsies, at
   p-values far below any correction, robust to leaving out any library,
   robust to how the state is called, and robust to how the malignant cells
   are called.
2. **PIEZO1 is the channel that marks the state at every site tested, pooled
   by site, including lung.** Per library it exceeds 1 in 13 of the 14
   libraries with a usable estimate; the exception is `GSM9043722`, a lung
   core-needle biopsy with nine state cells.
3. **KCNN4 marks the state at some metastatic sites but not in lung.**
4. The remaining candidates are not state markers, and several are
   *depleted* in the state — consistent with the paper's finding that the
   state abandons the SCLC programme.
5. The paper that defines this population never mentions an ion channel:
   zero occurrences of KCNN4, PIEZO, CACNA1E, KCNA3 or "ion channel" in its
   full text. The electrical reading of this state is not in the literature
   because it has not been done.

**Not established:**

- **Nothing here is about NSCLC.** This is relapsed SCLC. The risk
  register's "the state is not present in NSCLC (only SCLC)" — Medium
  likelihood, High impact — is untouched by this analysis.
- **Correlation is not mechanism.** The state expresses PIEZO1; nothing here
  shows that Piezo1 drives the state, and the plan's own risk register flags
  that Piezo1 acts as a *tumour suppressor* in one lung context.
- **No lineage, no plasma, no time ordering.** Every library is relapsed
  tissue. The emergent-versus-inherited question is untouched.
- **No treatment-naïve comparator**, so the "emergent" claim itself is not
  re-verified here.
- **The plasma readout is a separate question.** In plasma the state is a
  minority of tumour cells, so a per-cell enrichment does not translate
  directly into a detectable signal; the D1 simulation already bounds that
  dilution, and nothing here changes it.

---

## 8. What this changes in the plan

| Where | Before | After |
|---|---|---|
| The D0b gate | Deferred, awaiting state-resolved expression | **Partly answered.** The state is electrically marked, and the marking is channel- and site-specific |
| KCa3.1 as a lung drug target | "Conditional — needs tumour-directed delivery" | **Not closed on expression grounds.** In relapsed SCLC the state does not express KCNN4 more than the surrounding lung tumour (ratios 0.92, 0.00, 0.37 across the three lung groupings, four libraries). That is a statement about SCLC and it does not generalise: in EGFR-mutant NSCLC the state expresses KCNN4 2.97× more, in 22 of the 23 computable libraries ([`GSE353299-STATE-EXPRESSION.md`](GSE353299-STATE-EXPRESSION.md)). The D0 window verdict — lung expression 12× below minor salivary gland, loss-of-function intolerance, on-target neurological and cardiac liabilities — is unaffected, so the arm's difficulty is the window, not the target |
| Piezo1 as a lung drug target | No window vs PIEZO2; no clinical asset | Unchanged. PIEZO1 marks the state in lung (pooled by site), but the D0 window verdict and the absence of any clinical-stage asset still stand |
| The electrical readout | A bulk channel whose value was assumed | **Grounded.** PIEZO1 is expressed in 39% of state cells against 6% of neighbouring tumour cells; the simulator's assumed 3× electrical fold in state-bearing cells is consistent with the measured 3.4× |
| The D0/D2 electrical endpoint | "Channel expression per cell type within one tumour" | Executable now, on public data, before any tissue is cut |
| The lineage question | Needs serial plasma | Unchanged. This dataset has no lineage tag and no plasma |

The practical consequence: **the state-resolved measurement that the D0 audit
said could not be done on bulk tissue has now been done, and its answer
narrows the programme rather than widening it.** KCa3.1 leaves the lung
indication; PIEZO1 becomes the strongest *readout* candidate in the tissue,
and the case for it rests on a measurement anyone can repeat from the public
deposit.

---

## 9. Reproducing

```bash
python scripts/download_gse299684.py --outdir data/gse299684
python scripts/gse299684_state_expression.py --datadir data/gse299684 --outdir results/gse299684
```

The download is about 700 MB and the analysis about ten seconds. The raw
matrices are not committed to this repository; the analysis reads them from
`data/`, and every number in this document is in
`results/gse299684/state_expression.json`.

---

**Bottom line.** The relapse-competent state *is* electrically readable — in
public data, with no application, and with a state definition validated against
the source paper's own independent signature. Piezo1 marks it at every site
tested, pooled by site, including lung. KCa3.1 does not mark it in lung — but
that is a statement about SCLC, and the NSCLC replication
([`GSE353299-STATE-EXPRESSION.md`](GSE353299-STATE-EXPRESSION.md)) finds the
opposite in EGFR-mutant lung, where KCa3.1 marks the state 2.97× and in 22 of
the 23 computable libraries. The other candidates are not state markers, and
the paper that defines this population never looked.

---

## Corrections

**12 December 2026.** Two statements in this document that summarise the
EGFR-mutant NSCLC result were corrected: "in 25 of 25 patients" now reads "in
22 of the 23 computable libraries". The 25 counts leave-one-library-out pooled
ratios in `results/gse353299/state_expression.json`, not patients; the
per-library detection ratio exceeds one in 22 of the 23 libraries where it can
be computed. Nothing in this document's own small-cell measurements changed.
