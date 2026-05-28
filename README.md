# Listonic Hermes Skill — Cursor Project

This is a self-contained project for building a Hermes Agent skill that integrates with Listonic shopping lists.

## What's inside

| File | Purpose |
|---|---|
| `references/api.md` | Reverse-engineered Listonic API docs (from omelhus/ha-listonic) |
| `references/mcp-server.md` | Working TypeScript MCP server implementation (from WavyWare/listonic-mcp) |
| `references/ha-integration.md` | Working Home Assistant Python API client (from omelhus/ha-listonic) |
| `scripts/listonic_client.py` | Async Python client for the Listonic API |
| `scripts/listonic_mcp_server.py` | Stdio MCP server exposing Listonic tools |
| `scripts/run_listonic_mcp.sh` | MCP launcher that loads `~/.hermes/.env` |
| `scripts/skill.py` | Legacy Hermes skill tool registrations |
| `SKILL.md` | Hermes skill definition (YAML frontmatter + instructions) |
| `.cursorrules` | Cursor IDE context rules |
| `CURSOR_GUIDE.md` | Step-by-step guide for building this in Cursor |

## Quick start for Cursor

1. Open this folder in Cursor
2. Read `CURSOR_GUIDE.md`
3. Ask Cursor's Composer: "Build a Hermes skill for Listonic using the API docs in references/"

## Authentication

You need a Listonic refresh token. Get it by:
1. Open https://listonic.com in your browser
2. Log in
3. Open DevTools → Network tab
4. Look for `loginextended` request
5. Copy the `refresh_token` from the response

Store it in `~/.hermes/.env` as `LISTONIC_REFRESH_TOKEN=...`

## Deploy

Install the skill into your local Hermes config:

```bash
mkdir -p ~/.hermes/skills/listonic
cp -r SKILL.md scripts ~/.hermes/skills/listonic/
echo 'LISTONIC_REFRESH_TOKEN=your_token_here' >> ~/.hermes/.env
```

Hermes auto-discovers skills under `~/.hermes/skills/` on startup.
Load it interactively with `/skill listonic`.

For native MCP tools, add the server to Hermes config:

```yaml
mcp_servers:
  listonic:
    command: "/home/terion/.hermes/skills/listonic/scripts/run_listonic_mcp.sh"
    timeout: 120
    connect_timeout: 60
```

Then restart Hermes or run `/reload-mcp`. Tools will be registered as `mcp_listonic_*`.

Smoke test the client directly (no Hermes needed):

```bash
export LISTONIC_REFRESH_TOKEN=...
python3 -m scripts.listonic_client
```

You should see `Auth OK!` followed by your shopping lists.

## Existing integrations you can reference

- **WavyWare/listonic-mcp** — TypeScript MCP server (same API, different protocol)
- **omelhus/ha-listonic** — Home Assistant custom component (Python, same API)
- **Sanji78/listonic** — Alternative HA integration (uses Google OAuth2)

## API Summary

- Base URL: `https://api.listonic.com/api`
- Auth: Bearer token via `loginextended` endpoint
- Headers required: `Authorization`, `ClientAuthorization` (base64 of `listonicv2:fjdfsoj9874jdfhjkh34jkhffdfff`)
- Field naming: PascalCase (`Id`, `Name`, `Checked`, `Amount`, `Unit`, `Price`, `Description`, `CategoryId`)

### Key endpoints

| Method | Endpoint | Description |
|---|---|---|
| POST | `/loginextended?provider=password` | Login with email/password |
| POST | `/loginextended?provider=refresh_token` | Login with refresh token |
| GET | `/lists?includeShares=true&archive=false&includeItems=true` | Get all lists |
| GET | `/lists/{id}` | Get single list |
| POST | `/lists` | Create list |
| DELETE | `/lists/{id}` | Delete list |
| GET | `/lists/{id}/items` | Get list items |
| POST | `/lists/{id}/items` | Add item |
| PATCH | `/lists/{id}/items/{itemId}` | Update item (check/uncheck/rename) |
| DELETE | `/lists/{id}/items/{itemId}` | Delete item |
