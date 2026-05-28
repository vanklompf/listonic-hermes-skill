---
name: listonic
description: "Manage Listonic shopping lists — read lists, add items, check them off, create/delete lists."
version: 0.1.1
author: Franek
license: MIT
platforms: [linux, macos, windows]
required_environment_variables:
  - name: LISTONIC_REFRESH_TOKEN
    prompt: "Paste the Listonic refresh_token from the loginextended response"
    help: "Open https://listonic.com, log in, DevTools → Network → loginextended → response.refresh_token. Store in ~/.hermes/.env as LISTONIC_REFRESH_TOKEN=... with no quotes."
    required_for: "Listonic API access"
metadata:
  hermes:
    tags: [shopping, listonic, groceries, todo]
    related_skills: []
---

# Listonic Shopping List Integration

This skill lets Hermes interact with your Listonic shopping lists.

## What it can do

- **Read lists**: Show all your shopping lists and their contents
- **Add items**: Add products to any list by name
- **Check/uncheck**: Mark items as bought or not bought
- **Create lists**: Make new shopping lists
- **Delete items/lists**: Remove items or entire lists

## Setup

1. Get your Listonic refresh token:
   - Open https://listonic.com in your browser
   - Log in
   - Open DevTools → Network tab
   - Look for `loginextended` request
   - Copy the `refresh_token` from the response

2. Set the environment variable:
   ```bash
   export LISTONIC_REFRESH_TOKEN="your_token_here"
   ```
   Or add it to `~/.hermes/.env` without quotes:
   ```bash
   LISTONIC_REFRESH_TOKEN=your_token_here
   ```

3. Load the skill in Hermes:
   ```
   /skill listonic
   ```

## Usage examples

- "Show my shopping lists"
- "Add milk to my groceries list"
- "Check off bread from the weekend list"
- "Rename bread to sourdough on the weekend list"
- "Create a new list called 'Party supplies'"
- "Delete eggs from the groceries list"

## API notes

- Uses reverse-engineered Listonic API at `https://api.listonic.com/api`
- Auth via refresh token (auto-refreshes on expiry)
- API uses PascalCase field names internally
- Rate limiting and retry logic built in

## Troubleshooting

- **"No refresh token"** — Set `LISTONIC_REFRESH_TOKEN` in `~/.hermes/.env`
- **"Authentication failed"** — Token may have expired; get a new one from the browser
- **Lists not showing** — Check network connectivity to `api.listonic.com`
