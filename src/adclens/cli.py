"""Command-line entry point. Each computation owns a new output directory."""

import argparse
import json
import platform
import sys
from importlib.metadata import version
from pathlib import Path

from . import __version__
from .io import digest, save


def parser():
    p = argparse.ArgumentParser(
        prog="adclens", description="Local ADC evidence audits for research use"
    )
    p.add_argument("--version", action="version", version=__version__)
    sub = p.add_subparsers(dest="command", required=True)

    def cmd(name, help_text, *paths):
        q = sub.add_parser(name, help=help_text)
        for arg in (*paths, "out"):
            q.add_argument("--" + arg, required=True, type=Path)
        return q

    cmd("audit", "Inventory available assets and verify the supplied manifest", "root")
    cmd("benchmark", "Reproduce pinned ADCNet diagnostics and nested evaluation", "book")
    cmd("assays", "Audit R079 and R098 PubChem screens", "root")
    cmd("studies", "Map R062 and R171 evidence", "root")
    cmd("confirmation", "Extract R079 Table 3 summary measurements", "input")
    q = cmd("structure", "Measure contacts using author chain IDs", "input")
    q.add_argument("--chains", nargs=3, metavar=("VH", "VL", "AG"), required=True)
    q.add_argument("--assembly", required=True)
    q.add_argument("--predicted", action="store_true")
    q = cmd("contacts", "Evaluate SAbDab2 sequence controls", "archive")
    q.add_argument("--train", type=int, default=64)
    q.add_argument("--test", type=int, default=24)
    q = cmd("analyze", "Review candidate TSV and optional paired FASTA", "input")
    q.add_argument("--fasta", type=Path)
    q.add_argument("--reference", type=Path)
    q = sub.add_parser("lab", help="Open the local Excel workspace in your browser")
    q.add_argument("--port", type=int, default=0)
    q.add_argument("--no-browser", action="store_true")
    q = sub.add_parser("serve-mcp", help="Run a local, restricted stdio tool server")
    q.add_argument("--root", type=Path, required=True)
    return p


def execute(a):
    out = a.out
    if out.exists():
        raise ValueError("choose a new output directory")
    if hasattr(a, "root") and out.resolve().is_relative_to(a.root.resolve()):
        raise ValueError("output inside raw inputs")
    out.mkdir(parents=True)
    if a.command == "audit":
        from .ingest import audit_files

        return audit_files(a.root, out)
    if a.command == "analyze":
        from .report import analyze

        return analyze(a.input, out, a.fasta, a.reference)["qc"]
    if a.command == "benchmark":
        from .fusion import benchmark
        from .views import development

        m = benchmark(a.book, out)
        development(out, m)
        return dict(
            eligible=m["eligible"],
            scope=m["scope"],
            brier=m["clustered"]["models"]["fusion"]["brier"],
        )
    if a.command == "confirmation":
        from .confirmation import confirmation

        return confirmation(a.input, out)
    if a.command == "structure":
        from .views import structure

        return structure(a.input, out, a.chains, a.assembly, a.predicted)["summary"]
    if a.command == "contacts":
        from .contacts import contacts

        m = contacts(a.archive, out, a.train, a.test)
        return {"used": m["used"], "rejected": m["rejected"], "contact_45": m["contact_45"]}
    from .assays import read_screens, studies

    result = read_screens(a.root, out) if a.command == "assays" else studies(a.root, out)
    save(out / "qc.json", result)
    return result


def main(argv=None):
    a = parser().parse_args(argv)
    try:
        if a.command == "lab":
            from .lab import serve_lab

            serve_lab(a.port, not a.no_browser)
            return 0
        if a.command == "serve-mcp":
            from .mcp_server import serve

            serve(a.root)
            return 0
        files = {
            k: digest(v)
            for k, v in vars(a).items()
            if k not in ("root", "out") and isinstance(v, Path)
        }
        result = execute(a)
        packages = [
            "numpy",
            "scipy",
            "scikit-learn",
            "rapidfuzz",
            "rdkit",
            "pyarrow",
            "duckdb",
            "biopython",
            "openpyxl",
        ]
        save(
            a.out / "run_manifest.json",
            dict(
                version=__version__,
                python=platform.python_version(),
                command=a.command,
                parameters={k: v for k, v in vars(a).items() if not isinstance(v, Path)},
                input_sha256=files,
                packages={k: version(k) for k in packages},
                output_sha256={p.name: digest(p) for p in sorted(a.out.iterdir()) if p.is_file()},
            ),
        )
        print(json.dumps({"command": a.command, "out": str(a.out), "result": result}))
        return 0
    except (OSError, ValueError, KeyError, RuntimeError, ImportError) as exc:
        print(json.dumps({"error": str(exc)}), file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
