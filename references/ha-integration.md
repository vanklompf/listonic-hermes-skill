# Working Python HA Integration for Listonic (from omelhus/ha-listonic)

This is the core API client from the Home Assistant integration.
Use it as reference for Python async patterns, error handling, and data models.

Source: https://github.com/omelhus/ha-listonic

## Key files
- `api.py` — Full API client (shown below)
- `const.py` — Constants (CLIENT_ID, CLIENT_SECRET, API_BASE_URL)
- `todo.py` — HA todo entity implementation
- `coordinator.py` — Data update coordinator

## API Client (api.py)

See `src/listonic_client.py` in this project for a simplified scaffold based on this.

## Constants (const.py)

```python
API_BASE_URL = "https://api.listonic.com"
API_LOGIN_ENDPOINT = "/api/loginextended"
API_LISTS_ENDPOINT = "/api/lists"
CLIENT_ID = "listonicv2"
CLIENT_SECRET = "fjdfsoj9874jdfhjkh34jkhffdfff"
REDIRECT_URI = "https://listonicv2api.jestemkucharzem.pl"
```

## Auth flow

1. POST `/api/loginextended?provider=password&autoMerge=1&autoDestruct=1`
2. Form data: username, password, client_id, client_secret, redirect_uri
3. Header: `clientauthorization: Bearer <base64(listonicv2:fjdfsoj9874jdfhjkh34jkhffdfff)>`
4. Response: access_token, refresh_token, expires_in
5. Use access_token in `Authorization: Bearer <token>` for subsequent requests
6. On 401, try refresh_token flow first, then full re-auth

## Data models

### ListonicItem
- `id: int` — from `IdAsNumber` or `int(Id)`
- `name: str` — from `Name`
- `is_checked: bool` — from `Checked` (1/0)
- `quantity: str | None` — from `Amount`
- `unit: str | None` — from `Unit`
- `price: float | None` — from `Price`
- `description: str | None` — from `Description`
- `category_id: int | None` — from `CategoryId`

### ListonicList
- `id: int` — from `int(Id)`
- `name: str` — from `Name`
- `items: list[ListonicItem]` — from `Items` array
- `is_archived: bool` — from `Active == 0` or `Deleted == 1`

## Error handling patterns

- `ListonicAuthError` — invalid credentials, missing token
- `ListonicApiError` — general API failure
- `ListonicRateLimitError` — 429 after retries
- Retry on 401 (auth refresh), 429 (backoff), 5xx (backoff)
- Max 3 auth retries, 3 backoff retries
- Rate limit: max 10 concurrent requests, 100ms between requests

## Differences from MCP server

1. Uses form-urlencoded login (not text/plain)
2. Uses `clientauthorization: Bearer <base64>` (not `Basic`)
3. No `Culture`, `RegionCode`, `DeviceId`, `Version` headers
4. Both approaches work — the API seems tolerant
