# Laboratory guide

Use the workspace to compare two cell populations exposed to the same compound or to measure how the average drug-to-antibody ratio (DAR) changes over time. Each analysis addresses one question. Neither establishes clinical efficacy.

## Start and save a report

1. Install [uv](https://docs.astral.sh/uv/getting-started/installation/) if needed. On Windows, double-click [Start-ADCLens.cmd](../Start-ADCLens.cmd). On other systems, run `uv run --locked adclens lab` in the project directory. Initial setup needs internet access. After installation the analysis runs locally.
2. Open the loopback address printed by the launcher if a browser does not open automatically. Preview a synthetic example. The cell example gives a twofold concentration ratio and the DAR example gives 85% retention.
3. Download a blank template and an example workbook. Keep the headings in the Data sheet of the blank template and enter values from row 2 onward. Hidden and filtered rows are read, too.
4. Save as .xlsx and choose the file in the corresponding panel. Select **Generate report**. If a check fails, inspect the indicated row and the original record. Preserve missing values in the source file.
5. Download and extract the ZIP. Open report.html offline and print to PDF if needed. In summary.xlsx, **Summary** lists conditions, **Paired values** links observations to input rows, and **Metadata** records units, version and input digest. The same results are available as result.json.
6. Downloads are available in the originating browser session for up to 30 minutes. The local server keeps up to eight recent results in total. Save any results you need before stopping it with Ctrl+C. The exported files contain your identifiers. Use trusted workbooks without patient identifiers.

## What belongs in one row?

Each row represents **one independent experiment with two matched measurements**. Summarize technical replicates using the prespecified assay method first. Assigning separate IDs to replicate wells would exaggerate precision. The software cannot verify independence or pairing.

| Field | What to enter |
|---|---|
| Study, sample and protocol IDs | Distinguish study, chemical form, lot, assay method and conditions such as temperature. Use a different protocol ID when conditions change. |
| Cell background or matrix | The shared cell background for a cell contrast, or the matrix for a stability measurement. Keep distinct cell backgrounds, media and serum sources separate. |
| Time and experiment ID | Positive elapsed time in hours and a unique experimental run identifier within the condition. |
| Identifiers | Prefer text to retain leading zeros. DEMO is reserved for synthetic examples. Missing-value markers such as N/A, NA, NULL and missing are rejected. |

Use at most 5,000 rows. Requests are limited to 4 MB and uncompressed workbooks to 16 MB. Supply observed numbers. Formulas, inequalities, percentage formatting, dates, missing and censored measurements are unsupported. Preserve the original workbook separately.

### Cell-based potency

Enter concentrations from a completed, quality-checked curve fit. Use one concentration basis throughout a comparison, for example intact conjugate molarity. Distinguish free payload from conjugate. Supported endpoints are IC50, GI50 and EC50. Supported units are pM, nM, µM, μM, uM, mM and M. Raw optical signals, percent viability and mass concentrations need separate processing.

A 72-hour control IC50 of 10 nM and a test IC50 of 0.02 µM yield a test-to-control ratio of 2. A higher IC50 means more compound was required to reach the defined inhibition level. EC50 interpretation depends on the response definition. Cell differences alone cannot identify a transporter mechanism.

The example ratios are 2, 4 and 1. Their geometric mean is 2. The 95% interval spans approximately 0.3575 to 11.19. It includes 1, so the direction remains uncertain. Check sample size and the original paired measurements before interpreting the estimate.

### DAR retention

Enter absolute initial and follow-up DAR in the same row. If the initial DAR was 4 and the measured DAR after 96 hours was 3, enter 4 and 3. The resulting retention is 75%. A measured zero is allowed at follow-up. A reading below a detection limit cannot be entered as zero.

For 75%, 80% and 100%, the arithmetic mean is 85%. The observed range is 75% to 100%. The Excel and JSON ratio fields store 0.85. Review values above 100% for measurement variation, sample identity and assay conditions. DAR alone cannot establish antibody recovery, free drug concentration, cleavage kinetics or efficacy.

Each plot has its own axis. Concentration ratios use a logarithmic axis. DAR retention uses a linear axis starting at zero. Identical points can overlap. Consult the table for individual values. Reports with more than 50 conditions omit plots. See [methods](METHODS.md) for estimands and assumptions.

## Start with antibody sequences

Select **Check a VH/VL pair** on the laboratory page. Paste the paired variable domains as plain amino acid sequences. Add the antigen sequence if known. Choose **Review sequences** and print the result to PDF if needed. This check reports lengths and flags identical chains. It cannot verify chain identity, predict binding or measure developability. Keep a separate record of the clone ID and construct version.

## Compare evidence for the same antigen

Open **Evidence checklist**. Review one comparison at a time and select Yes, No or Unknown. Choose **Prepare printable review** and use your browser to save the page as a PDF. See the [evidence review](EVIDENCE_REVIEW.md) for published examples and limitations.
