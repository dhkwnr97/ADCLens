# Reviewing antibodies against the same antigen

Open **Evidence checklist** in the laboratory. Complete one review for each comparison. Print the result alongside the original data. The application records user declarations for the current page only. It cannot verify those declarations.

## Decision rule for evidence review

First decide which claims the data support. Do not infer a single candidate ranking when the endpoints disagree.

1. **Identity and comparability.** Keep clone, antigen construct, antibody format, conjugation lot, assay context, control and time point traceable. A shared target name alone cannot establish a matched comparison. Separate mismatched contexts and preserve missing values.
2. **Measurement uncertainty.** Use independent experiments as the unit of analysis. Technical wells, repeated images and time points from one experiment are dependent. Keep paired effects and intervals visible. If uncertainty spans scientifically important differences in both directions, record the direction as unresolved. Overlapping marginal intervals alone cannot resolve a paired difference.
3. **Mechanistic evidence.** Keep purified binding, apparent cell binding, uptake, localization and cell response in separate fields. Preserve epitope evidence when available. A competition bin is different from an atomic footprint. A paratope lies on the antibody, an epitope on the antigen.
4. **Product quality and safety.** Review the parent and conjugate separately. Flag missing normal-cell and nonspecific binding evidence. Cell potency ratios do not establish a clinical therapeutic index. No rank, safety clearance or universal cutoff follows from this review.

## What the publications actually link

| Source | Evidence available | Limit |
|---|---|---|
| [HER2 variants, Tables 3 and 7 and Fig. 5](https://pmc.ncbi.nlm.nih.gov/articles/PMC6938348/) | Binding kinetics, pH-sensitive uptake measurements and direct conjugate assays | An acidic compartment can be an endosome. The labelled antibody and the direct conjugate are different materials. |
| [GPC3 study, Figs. 1 and 2](https://pmc.ncbi.nlm.nih.gov/articles/PMC6482108/) | Cell binding, uptake and LAMP1 imaging in a shared antibody series | One parental backbone cannot resolve differences between independent clones. Spatial overlap cannot quantify net flux. |
| [Neuroblastoma panel](https://pmc.ncbi.nlm.nih.gov/articles/PMC8666002/) | Multiple cell backgrounds and resistance measurements | Cell response is context dependent. A cell-line panel cannot substitute for a matched clone panel. |

No study in this audit supplied a complete, replicate-level, multi-clone matrix of matched affinity, uptake, lysosomal flux, cell response and safety. Do not merge publications by antigen name or convert a missing endpoint to zero. The first two rows are manually curated interpretations with machine-checked source anchors. The third is contextual evidence.

## Changes after conjugation

Each row subtracts the reported reference percentage from the conjugate percentage. Differences are in percentage points. SEC means size-exclusion chromatography.

| Reference and product | Attribute | Reference | Conjugate | Change |
|---|---|---:|---:|---:|
| CHO trastuzumab and corresponding conjugate | Monomer | 99.8% | 99.4% | −0.4 |
| Conamax trastuzumab and corresponding conjugate | Monomer | 99.1% | 98.8% | −0.3 |
| Trastuzumab and T-DXd | Aggregation | 0.2% | 2.4% | +2.2 |
| Trastuzumab and Exo-Linker ADC | Aggregation | 0.2% | 1.6% | +1.4 |

The first two rows come from [Figure 4](https://pmc.ncbi.nlm.nih.gov/articles/PMC7143411/). The last two share the same reference in [Table 1](https://pmc.ncbi.nlm.nih.gov/articles/PMC12409547/). These four contrasts represent two papers and one antibody identity. Matched manufacturing lots and independent replicate variances are unverified. Monomer loss need not equal aggregate gain. No pooled effect, significance test or causal attribution is justified.

## Reproduce the audit

From the repository root in PowerShell, download the pinned public XML sources. The script verifies each SHA-256 digest before parsing.

```powershell
New-Item -ItemType Directory -Force data/external/validation | Out-Null
foreach ($record in 'PMC6938348.1','PMC6482108.1','PMC7143411.1','PMC12409547.1') {
  curl.exe -fsSL "https://pmc-oa-opendata.s3.amazonaws.com/$record/$record.xml" -o "data/external/validation/$record.xml"
}
uv run --locked python -m research.validation.evidence
uv run --locked python -m pytest -q research/validation
```

The two CSV files under `reports/validation` are `endpoint_coverage.csv` and `sec_comparisons.csv`. They contain published observations and review notes. They do not represent new experiments.
