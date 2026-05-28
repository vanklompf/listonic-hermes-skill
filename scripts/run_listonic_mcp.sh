#!/usr/bin/env bash
set -euo pipefail

SKILL_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
ENV_FILE="${HERMES_HOME:-$HOME/.hermes}/.env"

# Hermes MCP subprocesses receive a filtered environment. Load only the
# user-managed .env here so LISTONIC_REFRESH_TOKEN is available to the server.
if [[ -f "$ENV_FILE" ]]; then
  set -a
  # shellcheck disable=SC1090
  source "$ENV_FILE"
  set +a
fi

if [[ -z "${LISTONIC_REFRESH_TOKEN:-}" ]]; then
  echo "LISTONIC_REFRESH_TOKEN is not set; add it to $ENV_FILE" >&2
  exit 1
fi

cd "$SKILL_DIR"

if command -v uv >/dev/null 2>&1; then
  exec uv run --quiet --with 'mcp>=1.0.0' --with 'aiohttp>=3.9.0' python3 -m scripts.listonic_mcp_server
fi

exec python3 -m scripts.listonic_mcp_server
