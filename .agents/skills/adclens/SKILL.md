---
name: adclens
description: Review local ADCLens Excel measurements or candidate TSVs, explain evidence limits and prepare English reports.
---

Run from the ADCLens project root. Ask which file and assay to use if ambiguous. Use only the named local file. Do not upload data or display sequences. Explain that a cloud assistant may receive content you read. Use the browser workspace for confidential data.

- For an Excel template run `uv run --locked adclens lab`. Let the user complete the browser workflow.
- For an existing ADCLens workbook run `uv run --locked python tools/workbook.py potency "input.xlsx" "reports/review.zip"`. Substitute dar for DAR retention. Use a fresh output name.
- For candidate TSVs run `uv run --locked adclens analyze --input "examples/candidates.tsv" --out "reports/demo"` with the requested path and a new output folder.
- With a configured MCP server, use validate_inputs then run_analysis then get_report for the approved TSV basename only.

Quote paths safely. Stop on errors and explain the correction. Report the artifact location, usable experiment counts, units, missing data and limitations. Distinguish measured values from predictions. Never invent an efficacy estimate, clinical conclusion or candidate ranking.
