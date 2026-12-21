# NewsAgent Data — MCP server

[![NewsAgent Data MCP server](https://glama.ai/mcp/servers/newsagentdata/newsagent-mcp/badges/card.svg)](https://glama.ai/mcp/servers/newsagentdata/newsagent-mcp)

Query scored, classified Russian & English news from any MCP client (Claude
Desktop, Cursor, Cline, etc.). The server wraps the
[NewsAgent Data API](https://newsagentdata.com) — every article it returns is
already scored for urgency (0–10), classified by political lean, topic, country
and audience, and de-duplicated.

## Tools

| Tool | What it does |
|------|--------------|
| `get_feed` | Filtered feed — by country, topic, language, political lean, audience, min urgency, date range |
| `search_news` | Full-text keyword search across the archive |
| `get_breaking` | Recent high-urgency news (urgency ≥ 7 by default) |
| `coverage_stats` | Live totals — articles, sources, countries, languages (no key) |
| `list_sources` | Source catalog metadata (Standard tier+) |

## Setup

Use Python 3.10+ and a **dedicated virtual environment**. The server imports
FastMCP from SDK 1.x. Use the same interpreter for pip and your client. For
public coverage statistics, no key is needed. For private methods, request
access at https://newsagentdata.com/signup/?plan=free (manual review).

**Downloaded script / repair a previous SDK 2.x installation.** Create a new
environment in the script directory; do not remove system packages. If you
already have a dedicated venv, skip the first command and run the install and
check using its interpreter. Restart the client after updating the command path.

POSIX:
```sh
python3.12 -m venv .venv-news
.venv-news/bin/python -m pip install "mcp>=1.30.0,<2" "httpx>=0.27.1"
.venv-news/bin/python -m pip check
```

Windows PowerShell:
```powershell
py -3.12 -m venv .venv-news
.\.venv-news\Scripts\python.exe -m pip install "mcp>=1.30.0,<2" "httpx>=0.27.1"
.\.venv-news\Scripts\python.exe -m pip check
```

From the repository, using the venv's Python: `python -m pip install -r requirements.txt`
or `python -m pip install .` (provides the `newsagent-mcp` executable). To select
the direct versions selected for Docker, use
`python -m pip install -c constraints.txt -r requirements.txt`.
For a script-only install with this venv activated:
`python -m pip install "mcp>=1.30.0,<2" "httpx>=0.27.1"`.

Add to your MCP client config. **Claude Desktop** (`claude_desktop_config.json`):

```json
{
  "mcpServers": {
    "newsagent": {
      "command": "/absolute/path/to/.venv-news/bin/python",
      "args": ["/absolute/path/to/newsagent_mcp.py"],
      "env": { "NEWSAGENT_API_KEY": "your_key_here" }
    }
  }
}
```

**Cursor / Cline**: point the MCP server command at `newsagent_mcp.py` the same way, with `NEWSAGENT_API_KEY` in the env.

On Windows use the absolute path ending in `.venv-news/Scripts/python.exe`.
Omit `env` for the public-only test. Restart the client and verify all five tools.

Docker, from this directory: `docker build --no-cache -t newsagent-mcp:local .`.
Connect via `docker run --rm -i newsagent-mcp:local` (stdin open, no TTY).
For private tools pass `-e NEWSAGENT_API_KEY` before the image name, inheriting
the value only from your secure environment. Never pass a key at build time.

## Example prompts

- *"Get breaking sanctions news from Russia scored 7 or higher."*
- *"Search the news for 'central bank rate' in the last 14 days, English only."*
- *"Compare how state vs opposition sources covered Ukraine this week."* (uses `get_feed` with `political_lean`)
- *"What's the live coverage — how many countries and sources?"*

The agent picks the right tool and filters; results come back pre-scored and
classified, so no NLP pipeline is needed on your side.

## Notes

- Free/Developer tiers have a history window (1–7 days) and daily quotas; the
  server surfaces 401/403/429 as clear errors.
- `list_sources` requires a Standard-tier key; channel handles are never exposed.
- Set `NEWSAGENT_API_BASE` to override the API host (defaults to
  `https://api.newsagentdata.com`).
