# BidCheck as an MCP server

BidCheck ships a Model Context Protocol (MCP) server so any agent host
that speaks MCP can call tender qualification as a tool, instead of
shelling out to the CLI. It is Python standard library only: JSON-RPC
2.0 over stdio, one JSON object per line, no network calls, no API key.

## Run it

```bash
bidcheck mcp
# or, without installing:
PYTHONPATH=src python3 -m bidcheck.mcp_server
```

## Host config

Point your MCP host at the command. Generic shape (field names vary by
host):

```json
{
  "mcpServers": {
    "bidcheck": {
      "command": "bidcheck",
      "args": ["mcp"]
    }
  }
}
```

From a clone without installing:

```json
{
  "mcpServers": {
    "bidcheck": {
      "command": "python3",
      "args": ["-m", "bidcheck.mcp_server"],
      "env": { "PYTHONPATH": "/path/to/bidcheck/src" }
    }
  }
}
```

## Tools

| Tool | Input | Output |
|---|---|---|
| `qualify_tender` | `text` or `path`, optional `profile_path` / inline `profile`, `awards_path`, `today` | Qualification checklist JSON; with a profile, fit assessment and QUALIFY/HOLD/DECLINE verdict (schema: [json-schema.md](json-schema.md)) |
| `qualify_ted_notice` | TED notice JSON/XML as `text` or `path`, same options | Same checklist shape |
| `board_pack` | Same as `qualify_tender` | Bid board pack Markdown: opportunity, fit/route, questions, competitive read, timing, open questions |

Segment profile packs in [`profiles/`](../profiles/) work as
`profile_path` values out of the box; edit the keywords to your
catalogue first.

Example `tools/call` request:

```json
{"jsonrpc": "2.0", "id": 3, "method": "tools/call",
 "params": {"name": "qualify_tender",
            "arguments": {"path": "tender.md",
                          "profile_path": "profiles/eo-ir-supplier.json"}}}
```

Results carry both a text block (JSON or Markdown) and
`structuredContent`. Execution errors (missing document, bad profile,
unparseable TED notice) come back as tool results with `isError: true`
and a plain-language message, so the calling agent can recover.

## Safety rules

The same rules as the skill, carried in every tool description:
BidCheck never submits a bid, never contacts the buyer, flags
clearance/export terms as questions for human review, and its verdict
is a qualification aid, not a prediction of award. Tender text passed
to the server stays on the local machine.
