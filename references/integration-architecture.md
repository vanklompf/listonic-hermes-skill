# Listonic integration architecture notes

Use this when deciding whether to expose Listonic as Hermes-native tools or as an MCP server.

## Current state

The skill contains:
- `scripts/listonic_client.py` — async Python client for the reverse-engineered Listonic API.
- `scripts/listonic_mcp_server.py` — stdio MCP server exposing first-class Listonic tools.
- `scripts/run_listonic_mcp.sh` — launcher that loads `~/.hermes/.env` before starting the MCP server.
- `scripts/skill.py` — legacy Hermes registry tool handlers kept for compatibility.
- `LISTONIC_REFRESH_TOKEN` — required secret, stored in `~/.hermes/.env` without quotes.

## Recommended integration: MCP server

Prefer MCP for Listonic because it is an external API integration and does not need deep Hermes internals.

Benefits:
- Portable across Hermes, Cursor, Claude Desktop, and other MCP clients.
- Clean subprocess/server boundary.
- Hermes already auto-discovers MCP tools from `mcp_servers` at startup.
- Tool names become first-class callable tools, usually prefixed like `mcp_listonic_*`.

Typical target tools:
- `get_lists`
- `get_list_items`
- `add_item`
- `check_item`
- `rename_item`
- `delete_item`
- `create_list`
- `delete_list`

## Alternative: Hermes plugin

Use a Hermes plugin if the goal is a Hermes-only, polished integration with deeper setup/readiness behavior or platform-specific hooks.

Benefits:
- Native Hermes tool names such as `listonic_add_item`.
- Can integrate more tightly with Hermes config/setup UX.
- No separate MCP protocol layer.

Tradeoff:
- Hermes-specific and less reusable outside Hermes.

## Secret handling

Do not put the refresh token directly in `config.yaml`.

Preferred patterns:
1. Keep `LISTONIC_REFRESH_TOKEN` in `~/.hermes/.env` and start Hermes/MCP with that environment loaded.
2. Use a tiny wrapper script that loads `~/.hermes/.env` and then starts the MCP server.
3. If using `mcp_servers.<name>.env`, avoid hardcoding secrets unless Hermes supports env interpolation for that config path.

Remember: `.env` values are line-oriented. Do not wrap values in quotes.
