# NewsAgent Data MCP server — stdio transport
FROM python:3.12-slim

WORKDIR /app

COPY requirements.txt constraints.txt ./
RUN python -m pip install --no-cache-dir -r requirements.txt -c constraints.txt && python -m pip check

COPY newsagent_mcp.py ./

# Forward the key only at runtime (-e NEWSAGENT_API_KEY); public stats need none.
CMD ["python", "newsagent_mcp.py"]
