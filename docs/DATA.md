# Data card and provenance

ADCLens runs on local copies. Keep third-party material outside Git. Public access does not establish rights to train, distribute, sublicense or use a dataset commercially. This preview provides code and aggregate diagnostics. No third-party model or raw study table ships in the distributions. Project code is licensed under MIT.

See the [data guide](DATA_GUIDE.md) for repository paths and the [snapshot index](DATA_FILES.tsv) for SHA-256 checksums.

## Required inputs by task

| Task | Source and expected local file | Evidence boundary |
|---|---|---|
| Workbook | [ADCNet data.xlsx](https://github.com/idrugLab/ADCNet/blob/main/data.xlsx) | Binary workbook code, 435 rows. Use one copy only. |
| Contacts | [SAbDab2 record 23343734](https://zenodo.org/records/23343734), `splits.tar.gz` | v0.3.0. Process in memory, no extraction to the data directory. |
| Structures | RCSB biological assemblies for [1N8Z](https://www.rcsb.org/structure/1N8Z), [1S78](https://www.rcsb.org/structure/1S78) and [6OGE](https://www.rcsb.org/structure/6OGE) | Author chain IDs, model 1. User selects a prepared assembly file. |
| Screens | [R098](https://pmc.ncbi.nlm.nih.gov/articles/PMC6790066/) and [R079](https://www.oaepublish.com/articles/cdr.2025.151) | One pinned CSV per AID directory. Different exports can contain different metadata. |
| Confirmation | [Roth et al.](https://www.oaepublish.com/articles/cdr.2025.151), `cdr-9-2.pdf` | Page 9, Table 3, three-day HEK confirmation. |
| Site design | [R062](https://pmc.ncbi.nlm.nih.gov/articles/PMC11488503/), `Linker*/bc4c00348.pdf` and `bc4c00348_si_001.pdf` | Fig. 5a, culture medium, 96 hours. |
| Format | [R171](https://www.nature.com/articles/s41467-024-53730-3), `Generation*/41467_2024_53730_MOESM4_ESM.xlsx` | Source data for Figures 4b–e and 5a–c. |

The workbook digest is `c7f1cdaf8ffd7cab528316ce5a3f95299b0036940f2ca5322155d02fa1721186`. The local SAbDab2 archive digest is `1bc39e5c132e4690edf67cdecf49ba1638afe376dd718bd5c265f08cb0413ddd`. The SAbDab and assay pins identify the local reviewed snapshots. They are not publisher attestations. The remaining pins live in the Python adapters and `src/adclens/screens.json`. A mismatch requires a review of the new version and its fields.

### PubChem crosswalk

Use `PubChem/AID<number>/*.csv` with exactly one export per listed AID. The project index [2061167](https://pubchem.ncbi.nlm.nih.gov/bioassay/2061167) is metadata. Its component assays belong to one study.

| Study | Hours | System | Parent | Resistant | Inhibitor arm |
|---|---:|---|---:|---:|---:|
| R098 | 72 | KB · ABCB1 | 1346986 | 1346987 | unavailable |
| R079 | 48 | KB · ABCB1 | 2061305 | 2061304 | 2202239 |
| R079 | 48 | HEK · ABCB1 | 2061306 | 2061318 | 2061317 |
| R079 | 48 | H460 · ABCG2 | 2061321 | 2061320 | 2061319 |
| R079 | 48 | HEK · ABCG2 | 2061324 | 2061323 | 2061322 |

Match on the depositor substance ID (SID) within a system. Confirm the compound ID (CID) and observed endpoint, units and study. Preserve missing values and flags, including inconsistent cell annotations in URLs and the incomplete curve at AID 2202239 tag 15. No inferred units or fitted replacements enter numeric shifts. The [2202241 panel](https://pubchem.ncbi.nlm.nih.gov/bioassay/2202241) is a separate AUC table. Its 102 columns include an unidentified column with numeric data. The publication describes a 99-line analysis. No automatic mapping reconciles these denominators.

### Independent evidence boundaries

The small-molecule confirmation table shares empty-vector controls within compounds. Potency in a screen, inhibition of growth in confirmation assays, internalization of a fluorophore and stability of an intact conjugate describe different endpoints. A shared drug name is insufficient to infer transport of a released catabolite.

R062 has a complete six-site by five-linker design. The plotted traces overlap and the reviewed supplement lacks an exact table. All 30 retention values remain null. R171 has twelve pHAb readouts including relative values, plus 54 subgroup-normalized values across 18 constructs. The last block of Figure 5c uses the figure's format annotation because the workbook leaves B15 blank. These 54 cells are related summaries. Do not pool them or interpret them as absolute IC50 measurements.

### Inventory interpretation

`audit` walks a trusted local input directory, reads an optional supplemental `manifest.tsv` and emits content digests, paths, bytes, declared source and permissions status. For new manifests provide columns `relative_path`, `sha256`, `bytes`, `source_url`, `acquisition_date`, `retrieval_mode` and `license_status`. Verification is limited to supplied checksums. Shortcut files do not supply source data. Where terms are unknown the permissions table records unverified rights. The inventory does not certify every archive member or license. Only the specified adapters read the listed biological endpoints.
