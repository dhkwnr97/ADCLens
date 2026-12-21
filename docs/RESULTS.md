# Local validation results for 0.2.0

These measurements describe one local research run on Windows, Python 3.13.18, using the pinned local inputs described in the [data card](DATA.md). See [methods](METHODS.md) for the estimands and definitions. The package is a retrospective auditing tool. No external ADC cohort was evaluated.

## Source coverage

The input inventory had 9,954 files across 9,921 distinct digests. The supplied supplemental manifest matched all 30 entries. Ten shortcuts were marked separately. The other 9,914 files had no matching manifest entry. Individual adapters also checked their own snapshot pins. No copy of the workbook under the reference repository was counted as independent validation.

## Workbook controls

The 435 ADC IDs yielded 164 zero and 271 one codes. Of 415 exact antibody–antigen–chemistry–DAR keys, 19 repeated and two contained conflicting codes. Raw DAR matching produced 422 complete rectangles from only 87 IDs and four antigen strings. Two antigens account for 409 rectangles. Matching numeric DAR produced 442 rectangles and omitting DAR produced 665.

Full-cohort leave-out Brier errors, rounded to six decimals, matched all 25 cells from the supplied reference audit.

| Removed matches | Train rows | Prevalence | DAR | Protein lengths | Chemical lengths | Length mean |
|---|---:|---:|---:|---:|---:|---:|
| Row | 434 | .235957 | .144520 | .149323 | .173011 | .143750 |
| Antibody | 346–434 | .239099 | .154228 | .197328 | .185334 | .163839 |
| Chemical pair | 359–434 | .239231 | .166397 | .167640 | .174171 | .161359 |
| Antibody or chemical pair | 276–434 | .242323 | .176324 | .217072 | .187505 | .184081 |
| Antigen or chemical pair | 264–434 | .249658 | .185517 | .185517 | .197174 | .189719 |

## Nested two-axis evaluation

Seventeen rows failed the standard amino-acid check. Four more failed RDKit parsing. The 414 complete rows each received one out-of-fold prediction per arm. The exact arm had 25 nonempty test cells and 254–271 training rows per cell. The clustered arm had 19 cells and 25–336 training rows. This design and its denominator differ from the rowwise audit above.

| Predictor | Exact Brier | Clustered Brier | Clustered average precision |
|---|---:|---:|---:|
| Prevalence | .241898 | .256618 | .542073 |
| DAR | .185068 | .182710 | .841432 |
| Paired chain composition | .238798 | .253943 | .546114 |
| Component chemistry | .260192 | .262746 | .597304 |
| Three-model mean | .210079 | .221236 | .798255 |
| Logistic stack | .199586 | .247342 | .626229 |

The largest antibody group covers 378 of 414 rows at the selected 0.80 threshold. Raising the threshold to 0.90 leaves 255 rows in the largest group. The largest chemical group covers 104 rows at 0.70. Combining the 17 antibody and 60 chemical groups connects **all 414 rows**. Even when exact features do not overlap, independence of study sources remains unknown.

The fixed stack was evaluated on 331 of 414 rows per policy at the 80% target. Each policy selected its own rows. The clustered Brier errors were .239829 for confidence, .215644 for antibody distance, .268785 for chemistry distance and .255877 for the combined ranker. The best simple risk minus combined risk was **−.040233**. Neither the stack nor the combined ranker earned promotion. The ten size-matched random DAR controls ranged from .187065 to .248821. A single within-antigen training-label permutation yielded .189800. Shared observations, sparse bins and the giant component rule out an independent superiority claim.

Split manifest SHA-256 was `5251dd595f0249ebef9c227a02d4010929d803b95c636b8b7955e7b629457676` on the recorded Windows run. Newline conventions can change file digests across platforms.

## FabSite

From 16,415 entries in the v0.3.0 archive, 12,841 had paired chains and 8,618 of those had an antigen. The pilot requested 64 training structures and 24 official evaluation structures under the additional selection constraints. One training structure (3CSY A/B) failed sequence correspondence. The resulting 63 training structures supplied 14,232 usable labels. The 24 evaluation structures had 5,491 mapped residues. At each distance cutoff 42 labels were unknown, leaving 5,449.

| Contact cutoff | Positive fraction | Position AP | Position plus residue AP |
|---|---:|---:|---:|
| 4.5 Å | .093595 | .630057 | .634295 |
| 5.0 Å | .104239 | .680693 | .674055 |

Mean per-structure recall at 20 was .667919 at 4.5 Å. The ordering of the two average precision (AP) values reverses at 5 Å. The [ESM-2 pilot](../research/esm/README.md) used a separate internal development split.

| Assembly 1 | Author H / L / antigen | Heavy contacts | Light contacts | Antigen contacts |
|---|---|---:|---:|---:|
| 1N8Z | B / A / C | 10 | 10 | 19 |
| 1S78 | D / C / A | 25 | 5 | 26 |
| 6OGE trastuzumab | E / D / A | 14 | 11 | 18 |
| 6OGE pertuzumab | C / B / A | 18 | 4 | 25 |

These are residue counts at 4.5 Å, not atom pairs. In 1N8Z, B30, B217 and A190 lack the lysine terminal nitrogen. Their negative contact labels are masked. The two 6OGE mappings share the same experiment.

## PayloadShift and study evidence

The 21,936 R098 screen rows and 312 R079 screen rows contain 6,729 numeric potency fields. There were 11,076 parent–resistant matches by SID and system. **Zero** passed the strict numeric shift gate. Some source exports omit unit and endpoint metadata. Reporting zero eligible contrasts avoids equating missing data with zero transport. The separate AUC panel contains 2,244 values including 22 with an unresolved column name.

[Roth et al., Table 3](https://www.oaepublish.com/articles/cdr.2025.151) provided 13 selected free compounds with three transporter contrasts each. The parser retained all 39 published relative resistance values, recomputed ratios from the rounded means separately and converted 11 nM, one µM and one pM row to a common nM scale. These contrasts share controls and cannot be counted as 39 independent compounds.

The site study produced 30 design records and zero exact 96-hour retention values. The format study produced 66 cell-level source locators across seven sheets. See the [study boundaries](DATA.md) before interpreting any combined report.

## Additional controls

- [Published cell and DAR summaries](../research/validation/README.md) test arithmetic and expose discrepancies due to precision or ambiguous reporting. They cannot validate prediction on new ADCs.
- [Four docking engines on 7OJH](DOCKING.md#orientation-sensitivity) failed to recover either reference below 2 Å. The second reference is a modeled proxy.
- [Held-out position baseline and frozen encoder QC](../research/esm/README.md#held-out-structures-and-sequence-quality-checks) distinguish contact AP from numbering accuracy. The separately filtered 36-complex subset had a position Macro AP of 0.6306.
- [Published evidence review](EVIDENCE_REVIEW.md) documents endpoint linkage and four SEC contrasts.
- [Independent X-ray controls](../research/cadd/README.md#independent-x-ray-controls) passed for both Vina and GNINA.
