"""CI: python -IB tests/ci.py /absolute/path/to/verified-wheels (isolated network)."""
import ast
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import venv

ROOT = Path(__file__).resolve().parents[1]
DEPS = ["mcp>=1.30.0,<2", "httpx>=0.27.1"]
PINS = ["mcp==1.30.0", "httpx==0.29.0"]


def text(name):
    return (ROOT / name).read_text(encoding="utf-8")


def manifests():
    for path, want in (("requirements.txt", DEPS), ("constraints.txt", PINS)):
        assert [x.strip() for x in text(path).splitlines() if x.strip() and not x.startswith("#")] == want
    matches = re.findall(r"^dependencies\s*=\s*(.+)$", text("pyproject.toml"), re.M)
    assert len(matches) == 1 and ast.literal_eval(matches[0]) == DEPS
    cmd = " -m pip install " + " ".join(f'"{item}"' for item in DEPS)
    assert text("README.md").count(cmd) == 3
    assert not re.search(r"pip install (?:mcp|httpx)(?:\s|$)", text("README.md"))
    docker = text("Dockerfile")
    assert "COPY requirements.txt constraints.txt ./" in docker
    assert "-r requirements.txt -c constraints.txt" in docker
    assert "python -m pip check" in docker
    assert "COPY newsagent_mcp.py ./" in docker


def fresh(wheels):
    # All artifacts must already be verified by the calling CI job.
    bootstrap, = wheels.glob("pip-*-py3-none-any.whl")
    with tempfile.TemporaryDirectory(prefix="mcp-contract-") as work:
        root = Path(work)
        py = root / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
        venv.EnvBuilder(with_pip=False).create(root)
        env = {k: os.environ[k] for k in ("PATH", "SystemRoot", "WINDIR") if k in os.environ}
        env.update(HOME=work, TMPDIR=work, TEMP=work, TMP=work, PIP_CONFIG_FILE=os.devnull,
                   PIP_NO_INDEX="1", PIP_FIND_LINKS=wheels.as_uri(), PIP_NO_CACHE_DIR="1")
        def run(*cmd):
            return subprocess.run([py, "-IB", *cmd], cwd=root, env=env, check=True,
                                  timeout=100, stdout=subprocess.PIPE, text=True).stdout
        run("-c", "import runpy,sys; sys.path.insert(0,sys.argv.pop(1)); "
            "runpy.run_module('pip',run_name='__main__')", str(bootstrap),
            "install", "--no-index", "--no-compile", str(bootstrap), "-r", str(ROOT / "requirements.txt"))
        run("-m", "pip", "check")
        run("-c", "import importlib.metadata as m; from mcp.server.fastmcp import FastMCP; "
            "assert m.version('mcp').startswith('1.')")
        result = json.loads(run(str(ROOT / "tests" / "stdio_contract.py")))
        assert result["tools"] == 5 and result["calls"] == 14 and result["anonymous_stats"]
        print("PASS clean install and SDK client:", result)


if __name__ == "__main__":
    if not __debug__ or len(sys.argv) != 2:
        raise SystemExit("Pass --manifests or an absolute verified wheel directory; enable assertions")
    manifests()
    print("PASS manifests")
    if sys.argv[1] != "--manifests":
        fresh(Path(sys.argv[1]).resolve(strict=True))
