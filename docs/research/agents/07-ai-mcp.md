# 07 - MCP, local AI and dependency versions

Accessed: 2026-12-11. Read from specs, docs and source; nothing was installed or run, and no local AI server was contacted. Confidence **H** unless marked.

## Act on this first

`mcp>=1.10` with no upper bound resolves to **2.3.0**, where `from mcp.server.fastmcp import FastMCP` raises `ModuleNotFoundError`. Pin one line:

- `mcp>=2.3,<3` with `MCPServer` (recommended for new code), or
- `mcp>=1.30,<2` with `FastMCP`.

## MCP specification

Current: **2026-07-28** (previous 2025-11-25). Changes that matter here:

- The `initialize` handshake and protocol sessions are gone. Version and client capabilities travel in each request's `_meta`; servers must implement `server/discover`.
- `ping`, `logging/setLevel` and resource subscribe/unsubscribe removed; server-initiated requests replaced by multi-round-trip results. Every result carries `resultType`.
- Roots, Sampling and Logging are **deprecated**: do not build on them. Log to stderr.
- `inputSchema`/`outputSchema` accept any JSON Schema 2020-12; `structuredContent` may be any JSON value.
- `tools/list` should be in a deterministic order.

The Python SDK handles both protocol eras, so a stdio server needs no version-specific code.

Sources: https://modelcontextprotocol.io/specification/2026-07-28 , https://github.com/modelcontextprotocol/modelcontextprotocol/blob/main/docs/specification/2026-07-28/changelog.mdx

## Python SDK (`mcp`)

- 2.3.0 (2026-10-02), Python >=3.10, classifiers 3.10-3.14. Depends on `httpx2`, pydantic >=2.12, `pywin32` on Windows.
- 1.30.0 (2026-09-07) is the newest 1.x seen.
- `fastmcp` on PyPI (4.2.9) is a separate project, not the official SDK.

v2 pattern, assembled from the SDK docs (not executed here):

```python
from typing import Annotated

from pydantic import BaseModel, Field
from mcp.server import MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from mcp.types import ToolAnnotations

mcp = MCPServer("rangerdanger", instructions="Read-only diagnostics.")
READ_ONLY = ToolAnnotations(read_only_hint=True, open_world_hint=False)


class Dtc(BaseModel):
    code: str
    status: str


@mcp.tool(title="List stored DTCs", annotations=READ_ONLY)
def list_dtcs(limit: Annotated[int, Field(ge=1, le=100)] = 20) -> list[Dtc]:
    """Return DTCs from the latest saved scan."""
    raise ToolError("No scan saved yet.")


if __name__ == "__main__":
    mcp.run()  # stdio
```

- The return annotation is the output schema. A `BaseModel` maps to `structured_content` directly; scalars and lists are wrapped as `{"result": ...}`. Text `content` is filled automatically.
- Python attributes are snake_case in v2 (`read_only_hint`, `structured_content`, `is_error`); the wire stays camelCase (`readOnlyHint`). Use `by_alias=True` when dumping models yourself.
- Raise `ToolError` for failures the model should see. Do not return error text: it looks like success. Other exceptions are hidden from the model and logged.
- Argument constraints are enforced before the function runs. Plain `def` tools run in a thread.
- Annotations: `readOnlyHint` default false, `destructiveHint` default true, `idempotentHint` default false, `openWorldHint` default true. The destructive and idempotent hints only mean something when `readOnlyHint` is false. They are **hints, not enforcement**: the read-only guarantee must live in the transport allowlist.
- stdout is the protocol. Keep prints out of import time and log to stderr.
- Test in memory: `from mcp import Client`; `async with Client(mcp, raise_exceptions=True) as c: await c.call_tool("list_dtcs", {})`, with `@pytest.mark.anyio` and an `anyio_backend` fixture returning `"asyncio"`.

Sources: https://github.com/modelcontextprotocol/python-sdk/tree/v2.3.0/docs (`servers/tools.md`, `servers/structured-output.md`, `servers/handling-errors.md`, `get-started/testing.md`, `migration.md`), https://pypi.org/pypi/mcp/json

## Claude Code stdio config on Windows

`.mcp.json` in the project root:

```json
{
  "mcpServers": {
    "rangerdanger": {
      "type": "stdio",
      "command": "${CLAUDE_PROJECT_DIR:-.}/.venv/Scripts/python.exe",
      "args": ["-m", "rangerdanger.mcp_server"],
      "env": {}
    }
  }
}
```

The module name is an example. The shape follows the docs; this exact file is **untested (M)**.

- `${VAR}` and `${VAR:-default}` expand in `command`, `args` and `env`. `CLAUDE_PROJECT_DIR` is set for the server process, not for expansion, so the `:-.` default is required.
- Calling `python.exe` directly avoids shims and starts faster than a wrapper.
- Optional `"timeout"` (ms, at least 1000) caps each tool call. Startup limit is `MCP_TIMEOUT`.
- Project servers need one-time interactive approval; reset with `claude mcp reset-project-choices`. Non-interactive `claude -p` loads them without asking.
- On Windows the server's stdin is closed, then the process tree is killed after 300 ms. Release the serial port promptly.
- Tool output limit defaults to 25,000 tokens: page or summarise large logs.
- Read-only tools may be called **in parallel**; serialise adapter access with one lock.

Source: https://code.claude.com/docs/en/mcp

## OpenAI-compatible local servers (llama.cpp)

Read from master; latest release tag seen v1.1.1 (2026-12-04). Older builds may differ.

- `POST /v1/chat/completions`, `GET /v1/models`, `GET /health` (no key needed).
- `response_format` accepts:
  - `{"type":"json_object"}`, optionally with `"schema": {...}`
  - `{"type":"json_schema","json_schema":{"name":"x","strict":true,"schema":{...}}}` (OpenAI form, the portable one)
  - other types are rejected.
- **`response_format` together with `tools` is rejected** ("Cannot use response_format or json_schema with tools."). Use two calls: a tool loop, then a final schema-constrained answer with no tools.
- The schema only constrains output; it is **not shown to the model**. Describe the fields in the prompt too. Only a subset of JSON Schema is supported, so keep schemas flat.
- Tool calling uses the jinja template (on by default). `parallel_tool_calls` is off by default.
- Thinking models may return text in `message.reasoning_content`; read the answer from `content` only. `chat_template_kwargs: {"enable_thinking": false}` turns it off on templates that support it.

Safe fallback order: `json_schema`, then on HTTP 400 `json_object`, then plain text with "return only JSON". At every level: extract, validate with Pydantic, retry once with the validation error, then fall back to the deterministic non-AI result. Check `finish_reason == "length"` before parsing (truncated JSON). The ordering is a recommendation, not from a source.

Sources: https://github.com/ggml-org/llama.cpp/blob/master/tools/server/README.md , https://github.com/ggml-org/llama.cpp/blob/master/tools/server/server-common.cpp , https://github.com/ggml-org/llama.cpp/blob/master/grammars/README.md , https://github.com/ggml-org/llama.cpp/blob/master/docs/function-calling.md

## Prompt injection and RAG

From OWASP LLM01:2026 (page has no explicit publication date) and the OWASP cheat sheet:

- Put external content in a separate, provenance-labelled channel. Labels help but are not an enforcement boundary.
- Enforce output schemas in application code; treat model output as untrusted everywhere.
- Keep credentials and state-changing ability in application code, with least privilege.
- Strip invisible Unicode (tag block, zero-width, variation selectors) at ingest and render.
- Rule of Two: avoid combining untrusted input, sensitive data, and state change or external communication.
- Pin and review MCP servers and their tool descriptions.

Applied to RangerDanger (recommendation): the model gets no tool that sends raw OBD or AT commands; retrieved text, DTC descriptions and **vehicle-supplied strings** (VIN, calibration ID) count as untrusted; citations are checked in code against the retrieved chunk ids; model text is rendered without raw HTML or remote images.

Sources: https://genai.owasp.org/llm2026/llm012026-prompt-injection/ , https://cheatsheetseries.owasp.org/cheatsheets/LLM_Prompt_Injection_Prevention_Cheat_Sheet.html

## Versions

PyPI (`https://pypi.org/pypi/<name>/json`):

| Package | Version | Requires | 3.14 classifier |
|---|---|---|---|
| fastapi | 0.168.0 | >=3.11 | yes |
| uvicorn | 0.56.0 | >=3.11 | yes |
| pydantic | 2.14.4 | >=3.10 | yes |
| pyserial | 3.5 (2020) | none stated | no; classifiers stop at 3.8, pure Python, 3.12+ not declared |
| pyyaml | 6.0.4 | >=3.10 | yes, cp314 Windows wheels |
| httpx | 0.29.0 | >=3.10 | yes |
| pytest | 9.2.0 | >=3.10 | yes |
| mcp | 2.3.0 | >=3.10 | yes |

npm (`npm view`, `latest` tag):

| Package | Version | Note |
|---|---|---|
| react, react-dom | 19.3.1 | |
| @types/react | 19.3.3 | |
| vite | 8.4.2 | Node ^20.19 or >=22.12 |
| @vitejs/plugin-react | 6.3.1 | peer vite ^8 |
| tailwindcss, @tailwindcss/vite | 4.3.5 | peer vite 5.2 to 8 |
| uplot | 1.6.32 | last registry change 2025-03 |
| echarts | 6.1.0 | |
| @playwright/test | 1.66.0 | Node >=20 |
| typescript | 7.0.2 | major version; check tool compatibility |

## Not verified

- No package combination was installed or tested together, including pyserial on Python 3.14.
- The `.mcp.json` and Python sample above were not run.
- Behaviour of the user's own llama.cpp build was not checked.
