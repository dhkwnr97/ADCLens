import asyncio
import json
import sys
from pathlib import Path

import pytest

pytest.importorskip("mcp")
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

from adclens.mcp_server import Workspace


@pytest.mark.parametrize(
    "name",
    [
        "../x.tsv",
        r"..\x.tsv",
        "C:/x.tsv",
        "/x.tsv",
        "sub/x.tsv",
        "x.py",
        "file.tsv:extra",
        "x.tsv.",
        "CON.tsv",
    ],
)
def test_root_boundary(tmp_path, name):
    with pytest.raises(ValueError):
        Workspace(tmp_path).candidate(name)


def test_stdio(tmp_path):
    (tmp_path / "q.tsv").write_bytes(Path("examples/candidates.tsv").read_bytes())

    async def exercise():
        server = StdioServerParameters(
            command=sys.executable, args=["-m", "adclens.cli", "serve-mcp", "--root", str(tmp_path)]
        )
        async with stdio_client(server) as (read, write), ClientSession(read, write) as client:
            await client.initialize()
            names = {v.name for v in (await client.list_tools()).tools}
            assert names == {"validate_inputs", "list_evidence", "run_analysis", "get_report"}
            for name in ("validate_inputs", "run_analysis", "list_evidence", "get_report"):
                result = await client.call_tool(name, {"name": "q.tsv"})
                assert not result.isError
                assert "ACDEFGHIK" not in result.model_dump_json()
            assert json.loads(result.content[0].text)["abstained"] == 3
            assert (await client.call_tool("validate_inputs", {"name": "../q.tsv"})).isError

    asyncio.run(exercise())
