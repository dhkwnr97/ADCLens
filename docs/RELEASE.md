# ADCLens 0.2.0 release verification

This research preview is prepared for local review. No remote publication or clinical deployment is part of verification. The [laboratory guide](START.md) covers the English workbook interface. See [methods](METHODS.md), [sources](DATA.md) and [results](RESULTS.md) for scientific interpretation.

## Evidence from this candidate

| Check | Result | Scope |
|---|---|---|
| Windows Python 3.13.18 | 77 tests passed | Includes local source checks and MCP over stdio |
| Earlier Linux Python 3.11.12 check in WSL | 68 passed, 5 skipped | Isolated test directory without the workbook, local assay data, reference, confirmation PDF or assembly |
| Static checks | Ruff lint and formatting passed | Package, tests, research, infrastructure and workflow Python |
| Chrome | Both English workflows returned the expected synthetic values | Blank and example workbook downloads, file selection, report generation, ZIP download, 390-pixel viewport |
| Workbook | 25 reference Brier values agreed to six decimals | 435 development rows, 414 eligible for the separate grouped experiment |
| Scientific commands | Eleven completed local run directories | Includes four structure selections, contact, assay, confirmation, study, inventory, candidate and benchmark reports |
| [ESM-2](../research/esm/README.md) | 21 local tests passed, including the held-out audit. The earlier remote run passed 16 | Six fits each on a desktop GPU, two CPU processes, one remote GPU and two remote GPUs |
| [Pose recovery](DOCKING.md) | Six software tests passed | No recovery below 2 Å in 47 poses on one complex. Both DiffDock-L seeds had numerical warnings. Vina and GNINA passed on two separate X-ray controls. |
| [Published assay summaries](../research/validation/README.md) | Nine tests passed | Twelve cell comparisons, three DAR pairs and four SEC contrasts. Raw replicates were unavailable. |
| [Workflow](INFRASTRUCTURE.md) | One cache test passed, three artifacts read back with matching digests | Airflow DAG test, Snakemake, DuckDB and temporary SeaweedFS |
| Containers | Standalone Docker, kind and K3s jobs succeeded | Synthetic workbooks on one physical desktop, including explicit K3s agent placement |

## Reproduce the package checks

```bash
uv sync --locked --extra mcp
uv run --no-sync ruff check src tests workflow infra research
uv run --no-sync ruff format --check src tests workflow infra research
uv run --no-sync pytest -q
uv build
uv run --isolated --no-project --with ./dist/adclens-0.2.0-py3-none-any.whl adclens analyze --input examples/candidates.tsv --out reports/installed-example
```

The package tests exclude optional research environments. Windows and Linux CI jobs are configured for Python 3.11 and 3.13. Remote CI has not run. Wheel checks use a separate environment and compare the full benchmark metrics to the local reference. SHA256SUMS covers the source archive and wheel. The wheel contains application code, templates and the assay index. The source archive also includes tests, documentation and optional research scripts. No source datasets, personalized guides, run directories, model weights or cloud credentials belong in either artifact.

## Interpretation and remaining limits

- The original label provenance remains incomplete. The giant connected component prevents independent-group inference. The grouped fusion model and the combined error ranker did not beat their strongest simple controls.
- Experimental independence and chemical form depend on user-supplied IDs. Statistical calculations have numerical cross-checks and adversarial input tests. External biological accuracy remains unverified.
- Partial fine-tuning improved on frozen features but trailed the position control. Two-device numerical agreement demonstrates distributed execution. No throughput gain was observed in this pilot.
- Two of eight additional docking methods ran locally. Multi-host Kubernetes, routine production scheduling and cross-architecture deployment remain untested.
- Confirm distribution rights before redistributing any third-party input or model. The project code is licensed under MIT.
