"""Offline contract check; execute in a dedicated venv with SDK 1.x installed."""
import asyncio
import hashlib
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import secrets
import sys
import tempfile
import threading
import time
from urllib.parse import parse_qsl, urlsplit

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

FIXTURE = {"articles": [{"title": "Synthetic — 新聞"}], "total": 1}
TOTALS = {"articles": 1234, "sources": 56, "countries": 7}
TOKEN = "fixture-" + secrets.token_hex(12)
CASES = {
    "get_feed": ("/v1/feed", dict(country="gb", topic="trade", language="en",
                  political_lean="neutral", audience="tech", min_score=4, days=3, limit=90),
                 dict(country="gb", topic="trade", language="en", political_lean="neutral",
                      audience="tech", min_score=4, days=3, page_size=50)),
    "search_news": ("/v1/search", dict(query="мир + AI", language="ru", min_score=3, days=1, limit=4),
                    dict(q="мир + AI", language="ru", min_score=3, days=1, page_size=4)),
    "get_breaking": ("/v1/breaking", {}, dict(min_score=7, page_size=20)),
    "list_sources": ("/v1/sources", dict(limit=102), dict(page_size=100)),
}


class API(BaseHTTPRequestHandler):
    def log_message(self, *_):
        pass

    def do_GET(self):
        target = urlsplit(self.path)
        self.server.seen.append((target.path, sorted(parse_qsl(target.query)),
                                 self.headers.get_all("X-API-Key", [])))
        mode = self.server.mode
        if mode == "slow":
            time.sleep(22)
            return
        status = mode if isinstance(mode, int) else 200
        payload = TOTALS if target.path == "/public/stats" else FIXTURE
        raw = b"not-json" if mode == "invalid" else json.dumps(payload).encode()
        self.send_response(status)
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)


async def exercise(server, cmd, keyed, full):
    env = {"NEWSAGENT_API_BASE": "http://127.0.0.1:" + str(server.server_port),
           "NO_PROXY": "*", "PYTHONDONTWRITEBYTECODE": "1", "PYTHONUTF8": "1"}
    if keyed:
        env["NEWSAGENT_API_KEY"] = TOKEN
    params = StdioServerParameters(command=cmd[0], args=cmd[1:], env=env)
    with tempfile.TemporaryFile(mode="w+b") as log:
        async with stdio_client(params, errlog=log) as channels:
            async with ClientSession(*channels) as client:
                await client.initialize()
                tools = (await client.list_tools()).tools
                assert len(tools) == 5
                schemas = {tool.name: tool.inputSchema for tool in tools}
                assert set(schemas) == set(CASES) | {"coverage_stats"}
                digest = hashlib.sha256(json.dumps(schemas, sort_keys=True).encode()).hexdigest()

                async def check(name, spec, mode, expected):
                    route, args, wanted = spec
                    server.mode = mode
                    before = len(server.seen)
                    result = await client.call_tool(name, arguments=args)
                    assert not result.isError and len(result.content) == 1
                    assert TOKEN not in result.model_dump_json()
                    got = json.loads(result.content[0].text)
                    assert len(server.seen) == before + 1
                    path, query, keys = server.seen[-1]
                    assert path == route and query == sorted((k, str(v)) for k, v in wanted.items())
                    assert keys == ([TOKEN] if keyed else [])
                    if isinstance(expected, str):
                        assert expected in got["error"]
                    else:
                        assert got == expected

                if not keyed:
                    await check("coverage_stats", ("/public/stats", {}, {}), 200, TOTALS)
                for name, spec in CASES.items():
                    await check(name, spec, 200 if keyed else 401, FIXTURE if keyed else "Auth error")
                if keyed and full:
                    for case, msg in [(401, "Auth error"), (403, "403"), (429, "429"),
                                      ("invalid", "non-JSON"), ("slow", "timed out")]:
                        await check("list_sources", CASES["list_sources"], case, msg)
        log.seek(0)
        assert TOKEN.encode() not in log.read()
    return digest


async def run(cmd, full):
    with ThreadingHTTPServer(("127.0.0.1", 0), API) as server:
        server.seen = []
        worker = threading.Thread(target=server.serve_forever, daemon=True)
        worker.start()
        try:
            a = await exercise(server, cmd, False, full)
            b = await exercise(server, cmd, True, full)
            assert a == b and len(server.seen) == (14 if full else 9)
            return {"schema": a, "calls": len(server.seen), "tools": 5,
                    "anonymous_stats": True, "private_401": 4, "keyed": 4, "errors": full}
        finally:
            server.shutdown()
            worker.join(5)


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Enable assertions")
    default = [sys.executable, "-IB", str(Path(__file__).resolve().parents[1] / "newsagent_mcp.py")]
    print(json.dumps(asyncio.run(asyncio.wait_for(run(sys.argv[1:] or default, True), 60))))
