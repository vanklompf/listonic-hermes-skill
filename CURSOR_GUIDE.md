# Cursor Guide: Building the Listonic Hermes Skill

This guide walks you through building a Hermes Agent skill for Listonic using Cursor.

## What you're building

A Hermes skill that lets the agent:
- Read your Listonic shopping lists
- Add items to lists
- Check/uncheck items
- Create/delete lists
- Delete items

## Project structure

```
listonic-hermes-skill/
├── references/          # API docs and reference implementations
│   ├── api.md           # Reverse-engineered Listonic API
│   ├── mcp-server.ts    # Working TypeScript MCP server (reference)
│   └── ha-integration.py # Working Python HA client (reference)
├── src/                 # Your implementation
│   ├── listonic_client.py
│   └── skill.py
├── SKILL.md             # Hermes skill definition
├── .cursorrules         # Cursor context rules
└── README.md
```

## Step-by-step

### Step 1: Understand the API
Read `references/api.md`. Key facts:
- Base URL: `https://api.listonic.com/api`
- Auth via refresh token (get from browser DevTools)
- PascalCase field names (`Id`, `Name`, `Checked`, `Amount`)
- Required headers: `Authorization: Bearer <token>`, `ClientAuthorization`

### Step 2: Build the Python client
Open `src/listonic_client.py`. It has a starter scaffold. Ask Cursor:
> "Implement the Listonic API client based on references/api.md and references/ha-integration.py"

The client should handle:
- Authentication (refresh token flow)
- Token refresh on 401
- Rate limiting
- All CRUD operations for lists and items

### Step 3: Build the Hermes skill tools
Open `src/skill.py`. Ask Cursor:
> "Implement Hermes tool registrations for Listonic using the client from listonic_client.py"

Hermes tools use `registry.register()` from `tools.registry`. Each tool needs:
- `name` — unique tool name
- `toolset` — group name (e.g., `listonic`)
- `schema` — OpenAI function schema
- `handler` — function that executes the tool
- `check_fn` — optional, checks if tool should be available

### Step 4: Write SKILL.md
Open `SKILL.md`. Ask Cursor:
> "Write a Hermes SKILL.md for the Listonic integration based on the API docs and tools"

A Hermes SKILL.md has:
- YAML frontmatter with `name`, `description`, `version`, etc.
- Markdown body with instructions for the agent

### Step 5: Test locally
1. Install the skill: copy files to `~/.hermes/skills/listonic/`
2. Set `LISTONIC_REFRESH_TOKEN` in `~/.hermes/.env`
3. Start Hermes and load the skill: `/skill listonic`
4. Test: "Show my Listonic lists"

### Step 6: Iterate
Use Cursor to fix bugs, add features, improve error handling.

## Key design decisions

### Auth approach
Use refresh token (not email/password). The refresh token is long-lived and safer to store. Get it from browser DevTools as described in README.md.

### Error handling
- 401 → refresh token → retry once → fail gracefully
- 429 → exponential backoff
- 5xx → retry with backoff
- Network errors → clear error message

### Field name mapping
The API uses PascalCase. Your Python dataclasses should use snake_case internally but map to PascalCase when serializing/deserializing.

### Hermes tool design
Expose these tools:
- `listonic_get_lists` — show all lists
- `listonic_get_list_items` — show items in a list
- `listonic_add_item` — add item to list
- `listonic_check_item` — mark item checked/unchecked
- `listonic_delete_item` — remove item
- `listonic_create_list` — create new list
- `listonic_delete_list` — delete list

## Tips for working with Cursor

1. **Use Composer for big refactors** — give it the full context
2. **Use Chat for quick questions** — "What's the PascalCase field for quantity?"
3. **Reference files explicitly** — "Based on references/ha-integration.py, implement..."
4. **Test incrementally** — implement auth first, then lists, then items
5. **Use @ mentions** — @ the file you want Cursor to read

## Common pitfalls

- Forgetting the `ClientAuthorization` header
- Using snake_case in API payloads (must be PascalCase)
- Not handling token refresh on 401
- Integer vs string IDs (API returns strings, use `int()`)
- `Checked` is 1/0, not true/false in the API

## When you're done

The skill should live in `~/.hermes/skills/listonic/`:
```
~/.hermes/skills/listonic/
├── SKILL.md
├── scripts/
│   └── listonic_client.py
└── templates/
    └── (optional config templates)
```

Hermes auto-discovers skills in `~/.hermes/skills/` on startup.
