"""Local stdio tools limited to direct-child candidate files and redacted summaries."""

import re
from pathlib import Path
from tempfile import TemporaryDirectory

from .io import digest
from .report import analyze, inputs


class Workspace:
    def __init__(self, root: Path):
        self.root = root.resolve(strict=True)
        if not self.root.is_dir():
            raise ValueError("expected an input directory")
        self.cache = {}

    def candidate(self, name: str):
        if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,63}\.tsv", name):
            raise ValueError("expected a simple TSV file name")
        p = self.root / name
        if (
            p.is_symlink()
            or not p.is_file()
            or p.resolve().parent != self.root
            or p.stat().st_size > 512_000
        ):
            raise ValueError("file unavailable or exceeds 512000 bytes")
        return p

    def result(self, name):
        key = digest(self.candidate(name))
        if key not in self.cache:
            raise ValueError("run analysis first")
        return self.cache[key]


def serve(root: Path):
    from mcp.server.fastmcp import FastMCP

    server = FastMCP("ADCLens")
    workspace = Workspace(root)

    @server.tool()
    def validate_inputs(name: str) -> dict:
        """Check one local candidate TSV without returning sequence or structure strings."""
        path = workspace.candidate(name)
        try:
            rows = inputs(path)
        except Exception:
            raise ValueError("validation failed, inspect the input with the local CLI") from None
        return {"valid": len(rows)}

    @server.tool()
    def run_analysis(name: str) -> dict:
        """Compute an offline, research-only summary in temporary storage."""
        path = workspace.candidate(name)
        key = digest(path)
        try:
            with TemporaryDirectory() as tmp:
                report = analyze(path, Path(tmp))
        except Exception:
            raise ValueError("analysis failed, inspect the input with the local CLI") from None
        if digest(path) != key:
            raise ValueError("file changed during analysis")
        workspace.cache[key] = report
        return report["qc"]

    @server.tool()
    def list_evidence(name: str) -> dict:
        """List row numbers and hold reasons from a completed run."""
        return {
            "rows": [
                {"row": r["source_row"], "reasons": r["reasons"]}
                for r in workspace.result(name)["records"]
            ]
        }

    @server.tool()
    def get_report(name: str) -> dict:
        """Read counts for an unchanged candidate file from this session."""
        return workspace.result(name)["qc"]

    server.run(transport="stdio")
