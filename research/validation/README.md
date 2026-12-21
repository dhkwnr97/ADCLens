# Human serum DAR audit

The workspace reproduced three ratios calculated from printed absolute DAR values. **Neither of the two relative DAR values in Table 3 could be reproduced exactly at the reported precision.** The paper does not provide the full precision or identify which T-N-F sample the table represents.

[Ko et al., mAbs (2021)](https://doi.org/10.1080/19420862.2021.1914885) report baseline and day 7 values in the Results section on in vitro stability. Their methods identify LC-MS for drug-to-antibody ratio (DAR) and ELISA for remaining antibody concentration. We took human serum at 37 °C and 168 hours only. We excluded the rat measurements, antibody concentration percentages and unconjugated control. See [Table 3](https://pmc.ncbi.nlm.nih.gov/articles/PMC8081041/#t0003).

| Sample | Initial DAR | Day 7 DAR | Calculated retention (%) | Table 3 (%) | Difference (percentage points) | Possible retention under rounding (%) |
|---|---:|---:|---:|---:|---:|---:|
| T-N-F lower baseline | 1.5 | 1.6 | 106.67 | 101.4 | +5.27 | 100.00–113.79 |
| T-N-F higher baseline | 3.5 | 3.4 | 97.14 | 101.4 | −4.26 | 94.37–100.00 |
| T-C-F | 3.0 | 2.0 | 66.67 | 65.6 | +1.07 | 63.93–69.49 |

The two T-N-F rows test alternative mappings to **one** printed percentage. No mapping was selected. For a sensitivity check we allowed each printed DAR to vary by 0.05 assuming nearest-tenth rounding. The lower bound divides the smallest possible final value by the largest possible baseline. Reversing those choices gives the upper bound. These conservative bounds describe decimal precision only. They contain the table value for T-C-F and the lower-baseline T-N-F scenario. This cannot establish that rounding caused either discrepancy. A ratio above 100% was preserved without inferring a biological gain.

## Scope

This publication supplies a separate study from R062 and R171 in the [data card](../../docs/DATA.md). It does not fill the missing R062 medium measurements. Overlap of constructs or training data with other collections has not been ruled out. The text and table describe the same study and cannot count as independent confirmations. The two T-N-F preparations have different initial loading. Each workbook group represents one published summary with unknown run count. The workbook is a calculation check only. Do not pool the groups or use them to estimate variability, efficacy or prediction accuracy.

## Local reproduction

Use the repository root and the pinned [PMC XML](https://pmc-oa-opendata.s3.amazonaws.com/PMC8081041.1/PMC8081041.1.xml). The article declares [CC BY-NC 4.0](https://creativecommons.org/licenses/by-nc/4.0/). Keep the source and generated workbook local. Review applicable rights before reuse.

~~~powershell
New-Item -ItemType Directory -Force data/external/validation
Invoke-WebRequest https://pmc-oa-opendata.s3.amazonaws.com/PMC8081041.1/PMC8081041.1.xml -OutFile data/external/validation/PMC8081041.1.xml
uv run --locked python -m research.validation.ko_dar
uv run --locked python -m pytest -q research/validation
~~~

The adapter checks the source SHA-256 before parsing. It reads the absolute pairs in paragraph order, creates a DAR template and runs the laboratory workbook reader and analysis. A separate decimal calculation checks each ratio with relative tolerance 1e-14. The JSON records the source digest, version, comparison and rounding bounds. Files are written to reports/validation/ko_summary_only.xlsx and reports/validation/ko_audit.json. Without the local XML the source-dependent test skips.

## Independent cell study

[Robey et al., Table 2](https://pmc.ncbi.nlm.nih.gov/articles/PMC2394461/) reports four-day HEK-293 cytotoxicity assays. We selected the wild-type ABCG2 clone 482R-2 and its empty-vector comparator across all 12 listed compounds. We preserved the study's IC50 definition and nM units. This publication differs from the development screen and the three-day confirmation study. It supplies a separate measurement check. Shared chemical entities and the absence of study provenance for ADCNet prevent a claim of a chemically independent efficacy test.

All 12 ratios of printed concentrations matched the independent decimal calculation through the English Excel interface. Eleven agreed with the published relative resistance at printed precision using nearest rounding with ties upward. Topotecan gave 275/8 = 34.375 versus the printed 34. SN-38 gave 120/1.2 = 100 versus 96. Keep both values. Unpublished digits and aggregation could matter. Do not infer a correction to the paper. The table describes two to five experiments and lacks the raw matched pairs. Each row is a single published summary, so the output cannot quantify experimental uncertainty. Neither these cell responses nor their direction validates a particular docking pose.

```powershell
Invoke-WebRequest https://pmc-oa-opendata.s3.amazonaws.com/PMC2394461.1/PMC2394461.1.xml -OutFile data/external/validation/PMC2394461.1.xml
uv run --locked python -m research.validation.cell
uv run --locked python -m pytest -q research/validation
```

The resulting cell_summary_only.xlsx and cell_audit.json stay under reports/validation. Use these workbooks only to audit summary calculations. Any laboratory interface count of one refers to one input summary per condition. No raw biological replicates were supplied.

## External longitudinal records

[Figure 5b and source data](https://pmc.ncbi.nlm.nih.gov/articles/PMC10784567/) provide individual observations in a HER2-positive WHIM8 xenograft study with trastuzumab and 7C2 antibody backbones. Save the [source ZIP](https://pmc-oa-opendata.s3.amazonaws.com/PMC10784567.1/41467_2023_44533_MOESM4_ESM.zip) under `data/external/validation` using its original filename. Run `python -m research.validation.whim` from the repository root. The script verifies the archive digest and reads only the Figure 5b workbook.

The source contains 36 mouse IDs across six groups, consistent with the caption. The union of ten visit days gives 360 possible observations. One animal lacks five later observations starting on day 18. No reason is inferred and no values are imputed. All 355 recorded volumes agree with half the product of Cal X and squared Cal Y within an absolute tolerance of 0.00001. This is an internal arithmetic check of an external study. Some other workbooks contain fitted values and are ineligible as individual observations.

The mouse is the longitudinal unit. Shared cages and experimental batches can introduce dependence. Repeated visits cannot count as independent animals. The study does not isolate an antibody-only effect. Products differ in other attributes. These measurements cannot be entered as paired IC50 or DAR observations, and no efficacy model was validated. The separate [HER2 variant supplement](https://pmc.ncbi.nlm.nih.gov/articles/PMC6938348/) reports averages in Table S3 without the individual replicate values.
