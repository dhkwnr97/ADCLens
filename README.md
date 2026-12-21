# ADCLens 0.2.0

[![DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.25470305.svg)](https://doi.org/10.5281/zenodo.25470305)
[![ORCID](https://img.shields.io/badge/ORCID-0009--0000--6874--1575-A6CE39?logo=orcid&logoColor=white)](https://orcid.org/0009-0000-6874-1575)

**Review antibody–drug conjugate measurements on your own computer.** Start with an Excel workbook, check whether experiments are comparable and take an offline report back to your lab. Research use only. ADCLens does not estimate clinical benefit or recommend candidates.

[Download for Windows and other desktops](https://github.com/dhkwnr97/ADCLens/archive/refs/tags/v0.2.0.zip) · [First workbook](docs/START.md) · [Codex and Claude Code](docs/ASSISTANTS.md) · [Release assets](https://github.com/dhkwnr97/ADCLens/releases/tag/v0.2.0)

[Data guide and download locations](docs/DATA_GUIDE.md) · [Source checksums](docs/DATA_FILES.tsv)

## Your first five minutes

1. Install [uv](https://docs.astral.sh/uv/getting-started/installation/) once. On Windows 11, extract the ZIP and double-click **Start-ADCLens.cmd**. First launch downloads dependencies. On macOS or Linux, open a terminal in the extracted folder and run `uv run --locked adclens lab`.
2. Choose **Preview with synthetic data**. A ratio of 2 means that the test condition required twice the concentration for the same endpoint. It says nothing by itself about the cause.
3. Download a blank template. Enter one matched pair per independent experiment. Summarize technical wells first. Use fitted concentrations for cell assays.
4. Generate the report, download the ZIP and extract it. Open **report.html** for interpretation, **summary.xlsx** for tables or **result.json** for reuse. Close the terminal when finished.

No GPU, cloud account or assistant is required. The laboratory runs on loopback. For a natural-language demonstration, open the extracted project in Codex or Claude Code and ask the [ADCLens skill](docs/ASSISTANTS.md) to “Review the example TSV and show me the report.” Keep confidential data out of cloud-assisted sessions.

## What does the measurement mean?

An ADC links an antibody to a drug. Binding, intracellular localization, drug loading and cell response describe different stages. A contact in a structure does not establish uptake. A change in average drug loading cannot establish how much intact antibody remains. Compare like with like and record unknowns in the [evidence checklist](docs/EVIDENCE_REVIEW.md).

| Question | Calculation | Interpretation |
|---|---|---|
| Did the fitted concentration change? | For positive test and control concentrations in common units, $z_i=\log_2(T_i/C_i)$ and $R=2^{\bar z}$. | Each independent pair contributes equally on the log scale. A ratio above one indicates a higher test concentration. |
| How much average loading remains? | For positive initial drug-to-antibody ratio (DAR), average $100 D_{i,t}/D_{i,0}$ across pairs. | A change from 4 to 3 gives 75% retention. Values above 100% remain visible for review. |
| Does the model improve on simple controls? | For binary workbook codes, the Brier score is $n^{-1}\sum_i(p_i-y_i)^2$. | Lower error means closer agreement with those codes. Their incomplete provenance limits biological interpretation. |

For the concentration ratio, the pointwise 95% interval is

$$
2^{\bar z \;\pm\; t_{0.975,n-1}s_z/\sqrt n}.
$$

This assumes independent, approximately normal log ratios. The tool withholds intervals for fewer than three pairs or effectively constant ratios. Curve-fit uncertainty is excluded. DAR summaries use the observed range. See [mathematical methods](docs/METHODS.md) for assumptions and checks.

## Research milestones

| Evaluation | Observation | Scope |
|---|---|---|
| [ADCNet workbook](docs/RESULTS.md) | 435 rows, 414 eligible for grouped evaluation. All 25 reference Brier checks matched to six decimals. | The grouped fusion model trailed the DAR control. Shared groups limit inference. |
| [External source audit](research/validation/README.md) | 36 mice, 355 repeated observations and five missing visits. All recorded volume calculations reproduced. | Arithmetic and cohort checks only. The mice are the longitudinal units. |
| [Protein language models](research/esm/README.md) | ESM-2 8M final-block fine-tuning raised mean per-complex average precision from 0.530 to 0.588 on 24 development complexes. IMGT position reached 0.645. | The position baseline reached 0.631 on 36 cases after excluding overlap with earlier work. The task concerns antibody-side contacts. |
| Sequence quality checks | Frozen ESM C and AntiBERTy recovered 97.44% and 92.64% of IMGT annotations on 60 pairs. Simple alignment reached 96.52%. | Numbering accuracy cannot measure affinity. |
| [Docking](docs/DOCKING.md) | No pose among 47 on 7OJH fell below 2 Å against either the deposited ligand or a modeled orientation. Vina and GNINA both passed on 1STP and 3PTB. | One alternate orientation was modeled. Both DiffDock-L runs raised numerical warnings. |

### Compute and reproducibility

On RunPod, one host with two RTX 3070 GPUs ran PyTorch distributed data parallel training over NCCL. Each process handled a distinct shard of the same global batch. Across six matched single- and dual-GPU fits, the largest absolute difference in macro average precision was zero. There was no observed speedup. See the [training protocol](research/esm/README.md) and [two-GPU launcher](research/esm/two_gpu.sh).

In the [workflow demonstration](docs/INFRASTRUCTURE.md), Airflow launched Snakemake, DuckDB checked Parquet summaries and SeaweedFS provided S3-compatible storage. Three objects survived a checksum round trip. Local kind and K3s jobs exercised container scheduling on one physical desktop.

**Predicted structures.** AlphaFold 3, Protenix v2 and Boltz-2 were not run or benchmarked in this release. For an externally generated model, supply a compatible assembled mmCIF, verify the chain IDs and use `--predicted` with the structure command below. Record the upstream model version, input provenance and confidence separately. This is a generic import path. Native output compatibility for each model remains unverified.

[Source catalog](docs/DATA.md) · [Verification](docs/RELEASE.md) · [MIT license](LICENSE). Third-party data and model weights retain their own terms.


## Try the offline example

Install [uv](https://docs.astral.sh/uv/) and run from the repository root with Python 3.11–3.13.

```bash
uv sync --locked --extra mcp
uv run --no-sync adclens analyze --input examples/candidates.tsv --out reports/demo
```

Open `reports/demo/report.html`. The three synthetic rows exercise parsing and abstention. They do not represent experimental ADCs. Every CLI run needs a new output directory. Exit code 2 indicates invalid inputs or a failed check. Treat an output directory without a completed `run_manifest.json` as incomplete.

For a local wheel, install with `python -m pip install ./dist/adclens-0.2.0-py3-none-any.whl`. Add the optional `mcp` extra for the stdio server. The CLI needs no API key.

## Candidate TSV input contract

Provide a UTF-8 TSV with a header. See [the example](examples/candidates.tsv).

| Fields | Meaning |
|---|---|
| `ab_id`, `antigen_id` | Required local identifiers. The antigen name provides context only. |
| `payload_smiles`, `linker_smiles` | Required, separately parseable molecules without whitespace, CXSMILES extensions or dummy atoms. |
| `dar_raw` | Nonnegative number or ordered range such as `2-4`. |
| `record_id` | Optional unique row ID. A source-row ID is assigned if absent. |
| `vh`, `vl` | Supply both columns, paired FASTA via `--fasta`, or neither. Use FASTA IDs like `A1\|VH` and `A1\|VL` with the corresponding antibody ID. |

Identifiers start with an ASCII letter or digit and allow periods, underscores and hyphens up to 80 characters. The parser rejects conflicting sequences and unknown columns. For an optional local reference, pass `--reference path/to/data.xlsx`. Counts are rows with the same paired chain strings after whitespace and case normalization, the same canonical isomeric chemical pair, or both. Matching does not require equal DAR, antigen, cell, exposure or conjugation site. Chain lengths must correspond. A variable-domain query will not match an otherwise identical full-length antibody.

Reports include source row numbers, masked candidate summaries, calculated descriptors and reasons for abstention. Keep the run directory private. Parquet evidence can contain structures or raw study records. The MCP server exposes only aggregate and row-level diagnostics.

## Reproduce the research runs

Use the [data card](docs/DATA.md) to obtain the local inputs. The following paths are examples matching the reviewed layout. Any readable copy of the pinned workbook works. A Windows shortcut is not a workbook.

```bash
adclens audit --root data/raw --out reports/inventory
adclens benchmark --book Ref_gitrepo/ADCNet-main/data.xlsx --out reports/benchmark
adclens structure --input data/raw/RCSBPDB/1N8Z/1N8Z-assembly1.cif.gz --chains B A C --assembly 1 --out reports/structure
adclens contacts --archive data/raw/SAbDab2_v0.3.0/splits.tar.gz --train 64 --test 24 --out reports/contacts
adclens assays --root data/raw/PubChem --out reports/screens
adclens confirmation --input data/raw/PubChem/AID2061167/cdr-9-2.pdf --out reports/confirmation
adclens studies --root data/raw --out reports/studies
```

With uv, prefix each command with `uv run --no-sync`. Use `--predicted` for a supplied predicted coordinate model. The assembly argument records a declaration. Supply the actual assembled mmCIF. Chain arguments are author IDs in heavy, light, antigen order.

The benchmark reports the original 435-row audit and a separate 414-row development experiment. Under clustered double exclusion, the DAR baseline had lower Brier error than late fusion. A giant connected component precludes independent-group inference. See [local results](docs/RESULTS.md) and [methods and model card](docs/METHODS.md).

## Optional experiments

[Review evidence for antibodies against the same antigen](docs/EVIDENCE_REVIEW.md) in the local workspace. The printable checklist records missing observations without assigning a safety or efficacy score.

For an early clone, [review a VH/VL pair](docs/START.md#start-with-antibody-sequences) without a workbook or an antigen. For assay interpretation, see the [published summary checks](research/validation/README.md).

The [ESM-2 contact pilot](research/esm/README.md), [7OJH redocking control](research/cadd/README.md), [docking method comparison](docs/DOCKING.md) and [workflow and container checks](docs/INFRASTRUCTURE.md) have separate environments. The first two operate on public research structures. The workflow uses synthetic examples only. No GPU, cloud account or Kubernetes installation is needed for the Excel workspace.

## Integration and tests

```bash
uv run --no-sync adclens serve-mcp --root examples
uv run --no-sync pytest -q
uv run --no-sync ruff check src tests
uv run --no-sync ruff format --check src tests
uv build
```

The first command starts a long-lived stdio server for an MCP client. Use a dedicated directory of trusted TSVs. Tools accept a direct-child basename such as `candidates.tsv` containing only ASCII letters, digits, underscores and hyphens before the suffix. The limit is 512,000 bytes. Call `validate_inputs`, then `run_analysis`, then `list_evidence` or `get_report`. Each tool takes one argument named `name`. A changed file requires a new run. There are no upload, shell, path enumeration or clinical decision tools.

Local source-dependent tests skip when the corresponding data are absent. CI checks the package and synthetic examples. See [release verification](docs/RELEASE.md) for what was executed locally and which experiments remain outside this preview.

## Citation and research archive

ADCLens is developed by Gerard HAN ([ORCID](https://orcid.org/0009-0000-6874-1575)).

When citing the research data provenance, evaluation splits and validation results associated with this release, please use the version-specific Zenodo dataset citation.

> HAN, G. (2026). *ADCLens 0.2.0 research archive — data provenance, evaluation splits and validation results* (Version 0.2.0) [Dataset]. Zenodo. https://doi.org/10.5281/zenodo.25470305

The [published archive](https://zenodo.org/records/25470305) contains the research documentation, split identifiers and evaluation summaries. The software is available from the [v0.2.0 release](https://github.com/dhkwnr97/ADCLens/releases/tag/v0.2.0). Machine-readable citation metadata are provided in [CITATION.cff](CITATION.cff).
