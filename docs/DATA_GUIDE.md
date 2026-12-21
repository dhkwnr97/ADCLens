# ADCLens data guide

Research archive 0.2.1 · 21 December 2026 · Software baseline 0.2.0

Use this guide to locate study inputs, check a download and distinguish published evaluations from candidate data for 0.3.0. The application can run its synthetic preview without downloading any study. For a single task, obtain only its inputs.

## How to reproduce a local input

1. Start in the repository root, alongside pyproject.toml. Paths below use forward slashes. Create missing directories locally. Git excludes the study files.
2. Follow the source link and preserve the downloaded bytes. Use the exact filename in [DATA_FILES.tsv](DATA_FILES.tsv) for the selected snapshots. This index contains paths, byte counts, SHA-256 digests, source links and roles. Its scope is selected research inputs, excluding browser shortcuts, redundant copies, caches and most optional structural archives.
3. Run `Get-FileHash -Algorithm SHA256 -LiteralPath 'Ref_gitrepo/ADCNet-main/files/data.xlsx'` in PowerShell or `sha256sum Ref_gitrepo/ADCNet-main/files/data.xlsx` on Linux. Compare against the index. On mismatch retain the new export separately and check its version, schema, units and identifiers. Re-saving a workbook or changing line endings changes the digest.
4. See [DATA.md](DATA.md) for the full assay mapping and [EVIDENCE_REVIEW.md](EVIDENCE_REVIEW.md) for interpretation. The research archive supplement takes precedence over the older directory notes inside the preserved 0.2.0 ZIP.

## Released tasks

The raw root below is `data/raw/`. Paths beginning with `Ref_gitrepo/` start at the repository root. A Windows shortcut in ADCNet or FLAb does not contain the dataset.

| Task | Location | Source and selection |
|---|---|---|
| Workbook benchmark | `Ref_gitrepo/ADCNet-main/files/data.xlsx` | [ADCNet](https://github.com/idrugLab/ADCNet/blob/main/data.xlsx), 435 rows. Retain one copy. |
| Antibody contacts | `SAbDab2_v0.3.0/splits.tar.gz` | [Zenodo 23343734](https://zenodo.org/records/23343734). Stream CIF members. The version here belongs to SAbDab2. |
| Structure review | `RCSBPDB/<PDB>/<PDB>-assembly1.cif.gz` | [1N8Z](https://www.rcsb.org/structure/1N8Z), [1S78](https://www.rcsb.org/structure/1S78), [6OGE](https://www.rcsb.org/structure/6OGE). Check assembly number, model and author chain IDs. |
| Resistance screens | `PubChem/AID<number>/*.csv` | [PubChem BioAssay](https://pubchem.ncbi.nlm.nih.gov/). Use 1346986–1346987, 2061304–2061306, 2061317–2061324 and 2202239. Match SID within assay context. 2202241 is a separate panel. |
| Confirmation | `PubChem/AID2061167/cdr-9-2.pdf` | [Roth et al.](https://www.oaepublish.com/articles/cdr.2025.151), Table 3. The 2061167 project index is metadata. |
| Site and linker design | `Linker*/bc4c00348.pdf` and `bc4c00348_si_001.pdf` in the same folder | [R062](https://pmc.ncbi.nlm.nih.gov/articles/PMC11488503/). Overlapping traces leave retention values unresolved. |
| Format comparisons | `Generation*/41467_2024_53730_MOESM4_ESM.xlsx` | [R171 Source Data](https://doi.org/10.1038/s41467-024-53730-3). Preserve figure-specific normalization. |

## External evidence

Use `data/external/validation/` for the earlier [WHIM8 source ZIP](https://doi.org/10.1038/s41467-023-44533-z), HER2 supplements and PMC article XML. The XML filename encodes the article identifier. Examples include [Ko](https://pmc.ncbi.nlm.nih.gov/articles/PMC8081041/) and [Robey](https://pmc.ncbi.nlm.nih.gov/articles/PMC2394461/).

All entries below are relative to `data/external/validation/v030_audit/`. They describe a local research snapshot. The 0.2.0 benchmark and its splits are unchanged.

| File or folder | Source | Permitted interpretation in this audit |
|---|---|---|
| `source/41467_2021_23793_MOESM4_ESM.xlsx` | [Dual payloads](https://doi.org/10.1038/s41467-021-23793-7), Source Data | Fig. 3a–d contributed 1,123 response cells. Fig. 3b has two blocks. Verify scales before pooling. |
| `source/41467_2026_68605_MOESM4_ESM.xlsx` | [Phosphoramidates](https://doi.org/10.1038/s41467-026-68605-y), Source Data | Fig. 2b,d,e and SI Fig. 8a–h contributed 3,545 response cells. Keep bystander assays separate. |
| `source/GDPa1_v1.4_20260819_full.xlsx` | [GDPa1 full workbook](https://huggingface.co/datasets/ginkgo-datapoints/GDPa1/tree/main), provider access required | Assay Data - tidy format has 1,673 rows. Numeric SEC monomer values occupy 554 rows across 244 antibodies. Each has technical_replicate = 1. Preserve production batch and run. |
| `incoming/datasets/GDPa1/GDPa1_v1.2_20250814.csv` | [Ginkgo benchmark](https://github.com/ginkgobioworks/abdev-benchmark) | 246 antibodies, 242 SEC summaries. Retain original cluster folds. Do not stack releases as independent cohorts. |
| `incoming/datasets/absci_her2/` | [Absci](https://github.com/AbSciBio/unlocking-de-novo-antibody-design) | Trastuzumab reference and 12 designs in the functionality table. Keep Fab, mAb and cellular assays separate. |
| `incoming/pmc_xml/` | [PubMed Central](https://pmc.ncbi.nlm.nih.gov/), 17 articles indexed by PMCID | Read XML before using merged table headers. PMC6698837 overlaps R198. PMC6999835 Table 1 contains summaries. |
| `acquisition/` | Local acquisition package and original manifest | Archival receipt. The sibling staging directory is unnecessary. The ZIP and extracted copies describe the same sources. |

### Finding the 47 three-arm comparisons

Filter [COMPARISONS.tsv](COMPARISONS.tsv) to `status=candidate`. Keep the 17 review rows for traceability. All 64 combinations come from [one study](https://doi.org/10.1038/s41467-026-68605-y), separate from the 414 benchmark records. This index contains no response values.

1. Save the [Source Data workbook](https://static-content.springer.com/esm/art%3A10.1038%2Fs41467-026-68605-y/MediaObjects/41467_2026_68605_MOESM4_ESM.xlsx) at `data/external/validation/v030_audit/source/41467_2026_68605_MOESM4_ESM.xlsx`. Verify its digest in DATA_FILES.tsv.
2. Open the indicated sheet. target_cells, iso_cells and free_cells list Excel A1 addresses for targeted ADC, isotype ADC and free drug. NA means no extracted observations. Read each arm's dose and replicate headers separately. Never align free drug by row position.
3. For example, S8-01 on SI Figure 8a links N87 to tras-9-ON013100, iso-9-ON013100 and ON013100. S8 IDs are snapshot-specific. Require 18 numeric cells per arm and nine distinct doses common to the ADC arms within the sheet and cell line. Flag any ordered dose, replicate label and response sequence repeated across extracted curves.

| SI Figure | 8a | 8b | 8c | 8d | 8e | 8f | 8g | 8h | Total |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Candidate | 8 | 7 | 6 | 5 | 5 | 7 | 3 | 6 | 47 |
| Review | 0 | 1 | 2 | 3 | 3 | 1 | 5 | 2 | 17 |

Eight rows have repeated_curve. Nine have free_count (fewer than 18 extracted free-drug values), including S8-56 with adc_coverage (17 targeted values). Missing entries may reflect extraction gaps. Check shared controls, exposure, dose units, normalization and conjugate comparability before interpreting differences. Completeness alone cannot establish target dependence or biological independence.

### Local audit outputs

The local files described here are excluded from the public source distribution. The published index lets readers verify inputs without the private acquisition ZIP.

- `manifest.csv` records 51 items including metadata, derived tables and pre-existing references. `SHA256SUMS.txt` covers this local audit directory. `sheets.csv` lists the 78 Nature workbook tabs.
- `response.csv` retains workbook year, sheet and cell. The 4,668 observations include repeated measurements. Independent experimental counts remain unresolved.
- `panel.csv` covers 64 material and cell-line combinations with nine shared ADC and isotype doses each. The exploratory completeness screen retained 47 with 18 numeric values per arm, including free drug, and no identical full curve detected across conditions. Review the other 17 for missing or repeated measurements. Free drug has its own dose axis. No efficacy or internalization claim follows from this screen.
- `dar_hold.csv` quarantines 203 cells. Fig. 2f and SI Fig. 6e disagree on product labels and terminal day. Fig. 4e has a replicate-count discrepancy. SI Fig. 6d has a distinct exposure and scale. Do not silently relabel or pool.
- `gdpa_overlap.csv` flags 32 v1.2 antibodies by ADCNet name or paired variable sequence, then 74 additional same-file VH and VL matches and 18 single-chain matches in SAbDab2. Of 122 without these flags, 121 have SEC summaries. Incomplete sequence parsing, aliases and variants limit sensitivity. Neither a structure match nor a missing flag proves measurement overlap or independence.
- `tables/` contains 18 XML tables with merged cells expanded. Avoid legacy `incoming/pmc_tables/`. `pubchem.csv` inventories 15 SID-bearing exports. No direct SID bridge to the new studies was established.

## Optional reference collections

| Repository-relative location | Origin and use |
|---|---|
| `Ref_gitrepo/FLAb-main/data/` | [FLAb](https://github.com/Graylab/FLAb), secondary assay tables. Deduplicate Absci by primary study. |
| `data/raw/Thera-SAbDab/`, `data/raw/TheraSAbDab/` | [Thera-SAbDab](https://opig.stats.ox.ac.uk/webapps/sabdab-sabpred/therasabdab/search/?all=true), XLSX and CSV snapshots. Check dates and aliases. |
| `data/raw/uniprot/` | [UniProt](https://www.uniprot.org/), canonical FASTA and TSV for P04626, P08183, P33527, Q7Z3Q1 and Q9UNQ0. |
| `data/raw/RCSBCCD/`, `data/raw/RCSBPDB/ligands/` | [RCSB](https://www.rcsb.org/), component and ligand references. Ideal conformations differ from observed poses. |
| `data/external/controls/`, `data/external/emdb/` | [RCSB](https://www.rcsb.org/) controls 1ABE, 1STP and 3PTB and [EMD-12951](https://www.ebi.ac.uk/emdb/EMD-12951). |
| `data/raw/zenodo_18770335/`, `data/raw/zenodo_22874923/` | Optional structural benchmarks [18770335](https://zenodo.org/records/18770335) and [22874923](https://zenodo.org/records/22874923). Keep separate from contact splits. |
| `data/raw/studies/`, `data/raw/In-Depth*/` | [R042](https://pmc.ncbi.nlm.nih.gov/articles/PMC5058630/), [R098](https://pmc.ncbi.nlm.nih.gov/articles/PMC6790066/) and [R198](https://pmc.ncbi.nlm.nih.gov/articles/PMC6698837/). Browser assets are not additional experiments. |
| `data/raw/GPC2_ADC_research/`, `data/raw/Sacituzumab_SN-38_research/`, `data/raw/T-DXd_research/` | [Neuroblastoma](https://pmc.ncbi.nlm.nih.gov/articles/PMC8666002/), [SN-38](https://www.sciencedirect.com/science/article/pii/S0304383526000170) and [T-DXd](https://pmc.ncbi.nlm.nih.gov/articles/PMC13045244/) articles and supplements. |

## Citation and reuse

Cite the original study and its dataset version for each measurement. Cite [archive 0.2.0](https://doi.org/10.5281/zenodo.25470305) for the original splits and results. The 0.2.1 supplement adds provenance and audit summaries only. Third-party terms remain with their providers. No third-party measurement files, gated data, credentials or model weights are included.
