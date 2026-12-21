# Using ADCLens with a desktop assistant

1. Install [uv](https://docs.astral.sh/uv/getting-started/installation/). Download the [release source ZIP](https://github.com/dhkwnr97/ADCLens/archive/refs/tags/v0.2.0.zip), extract it and open the folder containing README.md in Codex or Claude Code.
2. Use a trusted project. The folder contains a [Codex skill](https://developers.openai.com/codex/skills/) and a [Claude Code skill](https://code.claude.com/docs/en/skills). Reopen the project if the skill list has not refreshed.
3. In Codex type `$adclens`. In Claude Code type `/adclens`. Add “Run the included candidate example and tell me where to open the report.” For a completed template try “Review my DAR workbook measurements.xlsx and save a report ZIP.”
4. Check the proposed local commands. Extract the output ZIP before opening report.html. Keep confidential workbooks in the local browser workflow unless your organization permits assistant access.

These are repository skills for coding agents. A general chat window may lack local execution. A standalone wheel does not install these skills.

## Optional local MCP connector

For a desktop client with local stdio support, merge the following entry into its MCP server settings. Replace both absolute paths. Keep the input folder dedicated to approved TSV files. Use the full path to uv.exe if the desktop client cannot find uv.

```json
{
  "mcpServers": {
    "adclens": {
      "command": "uv",
      "args": ["run", "--directory", "C:/ADCLens", "--locked", "--extra", "mcp", "adclens", "serve-mcp", "--root", "C:/ADCLens/examples"]
    }
  }
}
```

Restart the client and ask it to validate candidates.tsv before preparing a report. The connector accepts TSV basenames only. Excel uses the project skill. The desktop client may transmit tool responses to its provider.
