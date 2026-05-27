"""Listonic API client for Hermes skill.

Based on reverse-engineered API from:
- https://github.com/omelhus/ha-listonic
- https://github.com/WavyWare/listonic-mcp
"""

from __future__ import annotations

import asyncio
import base64
import logging
import os
from dataclasses import dataclass, field
from typing import Any

import aiohttp

_LOGGER = logging.getLogger(__name__)

API_BASE_URL = "https://api.listonic.com/api"
CLIENT_ID = "listonicv2"
CLIENT_SECRET = "fjdfsoj9874jdfhjkh34jkhffdfff"
REDIRECT_URI = "https://listonicv2api.jestemkucharzem.pl"

_CLIENT_AUTH = base64.b64encode(f"{CLIENT_ID}:{CLIENT_SECRET}".encode()).decode()

_CLIENT_AUTH_ANDROID = "Basic bGlzdG9uaWNhbmRyb2lkOmkxZldYd3dYTzZVSVdlemNaeWt4"


class ListonicAuthError(Exception):
    """Authentication failed."""


class ListonicApiError(Exception):
    """API request failed."""

    def __init__(self, message: str, *, status: int | None = None, url: str | None = None, body: str | None = None) -> None:
        super().__init__(message)
        self.status = status
        self.url = url
        self.body = body


@dataclass
class ListonicItem:
    """Represents a shopping list item."""

    id: int
    name: str
    is_checked: bool = False
    quantity: str | None = None
    unit: str | None = None
    price: float | None = None
    description: str | None = None
    category_id: int | None = None

    @classmethod
    def from_api(cls, data: dict[str, Any]) -> ListonicItem:
        """Create from API response (PascalCase fields)."""
        item_id = data.get("IdAsNumber") or int(data.get("Id", 0))
        checked_raw = data.get("Checked", 0)
        is_checked = bool(checked_raw) if isinstance(checked_raw, int) else bool(checked_raw)

        return cls(
            id=item_id,
            name=data.get("Name", ""),
            is_checked=is_checked,
            quantity=data.get("Amount"),
            unit=data.get("Unit"),
            price=data.get("Price"),
            description=data.get("Description"),
            category_id=data.get("CategoryId"),
        )

    def to_api(self) -> dict[str, Any]:
        """Serialize to API format (PascalCase)."""
        payload: dict[str, Any] = {
            "Name": self.name,
            "Checked": 1 if self.is_checked else 0,
        }
        if self.quantity is not None:
            payload["Amount"] = self.quantity
        if self.unit is not None:
            payload["Unit"] = self.unit
        if self.price is not None:
            payload["Price"] = self.price
        if self.description is not None:
            payload["Description"] = self.description
        if self.category_id is not None:
            payload["CategoryId"] = self.category_id
        return payload


@dataclass
class ListonicList:
    """Represents a shopping list."""

    id: int
    name: str
    items: list[ListonicItem] = field(default_factory=list)
    is_archived: bool = False

    @classmethod
    def from_api(cls, data: dict[str, Any]) -> ListonicList:
        """Create from API response (PascalCase fields)."""
        items = [
            ListonicItem.from_api(item)
            for item in data.get("Items", [])
        ]
        list_id = int(data.get("Id", 0))
        is_archived = (
            data.get("Active", 1) == 0
            or data.get("Deleted", 0) == 1
        )
        return cls(
            id=list_id,
            name=data.get("Name", ""),
            items=items,
            is_archived=is_archived,
        )


class ListonicClient:
    """Async client for the Listonic API."""

    def __init__(
        self,
        refresh_token: str | None = None,
        session: aiohttp.ClientSession | None = None,
    ) -> None:
        """Initialize client.

        Args:
            refresh_token: Long-lived refresh token from browser DevTools.
            session: Optional external aiohttp session.
        """
        self._refresh_token = refresh_token or os.getenv("LISTONIC_REFRESH_TOKEN")
        self._session = session
        self._owns_session = session is None
        self._access_token: str | None = None

    async def _get_session(self) -> aiohttp.ClientSession:
        if self._session is None:
            self._session = aiohttp.ClientSession()
        return self._session

    async def close(self) -> None:
        if self._owns_session and self._session is not None:
            await self._session.close()
            self._session = None

    def _get_headers(self, auth: bool = True) -> dict[str, str]:
        headers = {
            "Content-Type": "application/json",
            "Accept": "application/json",
            "ClientAuthorization": f"Basic {_CLIENT_AUTH}",
            "Culture": "pl-PL",
            "RegionCode": "PL",
            "DeviceId": "hermes-agent",
            "Version": "a:8.34.1",
        }
        if auth and self._access_token:
            headers["Authorization"] = f"Bearer {self._access_token}"
        return headers

    async def _read_json_or_empty(self, response: aiohttp.ClientResponse) -> Any:
        """Parse response body as JSON; empty bodies become {}."""
        raw = await response.read()
        if not raw:
            return {}
        try:
            return await response.json(content_type=None)
        except (aiohttp.ContentTypeError, ValueError):
            text = raw.decode("utf-8", errors="replace").strip()
            return {} if not text else {"_raw": text}

    async def _request(
        self,
        method: str,
        endpoint: str,
        **kwargs: Any,
    ) -> Any:
        """Make authenticated request with auto-refresh on 401."""
        if self._access_token is None:
            await self._refresh_auth()

        session = await self._get_session()
        url = f"{API_BASE_URL}{endpoint}"
        headers = kwargs.pop("headers", {})
        headers = {**self._get_headers(), **headers}

        try:
            async with session.request(method, url, headers=headers, **kwargs) as response:
                if response.status == 401:
                    await self._refresh_auth()
                    headers["Authorization"] = f"Bearer {self._access_token}"
                    async with session.request(method, url, headers=headers, **kwargs) as retry_response:
                        if retry_response.status >= 400:
                            body = (await retry_response.read()).decode("utf-8", errors="replace")
                            raise ListonicApiError(
                                f"{method} {url} -> {retry_response.status} after refresh",
                                status=retry_response.status,
                                url=url,
                                body=body,
                            )
                        return await self._read_json_or_empty(retry_response)

                if response.status >= 400:
                    body = (await response.read()).decode("utf-8", errors="replace")
                    raise ListonicApiError(
                        f"{method} {url} -> {response.status}",
                        status=response.status,
                        url=url,
                        body=body,
                    )
                return await self._read_json_or_empty(response)
        except aiohttp.ClientError as exc:
            raise ListonicApiError(f"Network error {method} {url}: {exc}", url=url) from exc

    async def _refresh_auth(self) -> None:
        """Refresh access token using refresh token."""
        if not self._refresh_token:
            raise ListonicAuthError("No refresh token available")

        session = await self._get_session()
        url = f"{API_BASE_URL}/loginextended"
        headers = {
            "Content-Type": "text/plain",
            "ClientAuthorization": f"Basic {_CLIENT_AUTH}",
            "Culture": "pl-PL",
            "RegionCode": "PL",
        }
        payload = f"refresh_token={self._refresh_token}"

        try:
            async with session.post(
                url,
                params={"provider": "refresh_token"},
                headers=headers,
                data=payload,
            ) as response:
                if response.status >= 400:
                    body = (await response.read()).decode("utf-8", errors="replace")
                    raise ListonicAuthError(
                        f"Refresh failed: {response.status} {body[:200]}"
                    )
                data = await response.json(content_type=None)
        except aiohttp.ClientError as exc:
            raise ListonicAuthError(f"Network error during refresh: {exc}") from exc

        self._access_token = data.get("access_token")
        new_refresh = data.get("refresh_token")
        if new_refresh:
            self._refresh_token = new_refresh
        if not self._access_token:
            raise ListonicAuthError("No access token in refresh response")

    async def get_lists(self) -> list[ListonicList]:
        """Get all shopping lists (with items)."""
        params = {
            "includeShares": "true",
            "archive": "false",
            "includeItems": "true",
        }
        data = await self._request("GET", "/lists", params=params)
        if not isinstance(data, list):
            return []
        return [ListonicList.from_api(item) for item in data]

    async def get_list(self, list_id: int) -> ListonicList:
        """Get a single shopping list."""
        data = await self._request(
            "GET",
            f"/lists/{list_id}",
            params={"includeShares": "true"},
        )
        return ListonicList.from_api(data)

    async def get_list_items(self, list_id: int) -> list[ListonicItem]:
        """Get items for a specific list."""
        data = await self._request("GET", f"/lists/{list_id}/items")
        if not isinstance(data, list):
            return []
        return [ListonicItem.from_api(item) for item in data]

    async def add_item(
        self,
        list_id: int,
        name: str,
        *,
        amount: str | None = None,
        unit: str | None = None,
        price: float | None = None,
        description: str | None = None,
        category_id: int | None = None,
    ) -> ListonicItem:
        """Add an item to a list."""
        payload: dict[str, Any] = {"Name": name}
        if amount is not None:
            payload["Amount"] = amount
        if unit is not None:
            payload["Unit"] = unit
        if price is not None:
            payload["Price"] = price
        if description is not None:
            payload["Description"] = description
        if category_id is not None:
            payload["CategoryId"] = category_id

        data = await self._request("POST", f"/lists/{list_id}/items", json=payload)
        if isinstance(data, dict) and data:
            return ListonicItem.from_api(data)
        return ListonicItem(id=0, name=name)

    async def update_item(
        self,
        list_id: int,
        item_id: int,
        *,
        is_checked: bool | None = None,
        name: str | None = None,
        quantity: str | None = None,
        unit: str | None = None,
        price: float | None = None,
        description: str | None = None,
        category_id: int | None = None,
    ) -> None:
        """Update an item (check/uncheck, rename, change qty, etc.)."""
        payload: dict[str, Any] = {}
        if is_checked is not None:
            payload["Checked"] = 1 if is_checked else 0
        if name is not None:
            payload["Name"] = name
        if quantity is not None:
            payload["Amount"] = quantity
        if unit is not None:
            payload["Unit"] = unit
        if price is not None:
            payload["Price"] = price
        if description is not None:
            payload["Description"] = description
        if category_id is not None:
            payload["CategoryId"] = category_id

        if not payload:
            return

        await self._request(
            "PATCH",
            f"/lists/{list_id}/items/{item_id}",
            json=payload,
        )

    async def delete_item(self, list_id: int, item_id: int) -> None:
        """Delete an item from a list."""
        await self._request("DELETE", f"/lists/{list_id}/items/{item_id}")

    async def create_list(self, name: str) -> ListonicList:
        """Create a new shopping list."""
        payload = {
            "Name": name,
            "Active": 1,
            "SortMode": 0,
            "SortOrder": 4,
            "Shares": [],
            "Items": [],
        }
        data = await self._request("POST", "/lists", json=payload)
        if isinstance(data, dict) and data:
            return ListonicList.from_api(data)
        return ListonicList(id=0, name=name)

    async def delete_list(self, list_id: int) -> None:
        """Delete a shopping list (moves to trash)."""
        await self._request("DELETE", f"/lists/{list_id}")

    async def find_item(
        self,
        list_id: int,
        name_substring: str,
    ) -> ListonicItem | None:
        """Find an item by case-insensitive substring of its name.

        Prefers unchecked matches over checked ones so "check off bread"
        targets the active item rather than a previously bought one.
        """
        needle = name_substring.strip().lower()
        if not needle:
            return None

        items = await self.get_list_items(list_id)
        matches = [it for it in items if needle in it.name.lower()]
        if not matches:
            return None

        for it in matches:
            if not it.is_checked:
                return it
        return matches[0]


async def test_auth() -> None:
    """Test authentication and list retrieval."""
    client = ListonicClient()
    try:
        await client._refresh_auth()
        assert client._access_token is not None
        print(f"Auth OK! Token: {client._access_token[:20]}...")
        lists = await client.get_lists()
        print(f"Found {len(lists)} lists")
        for lst in lists:
            print(f"  - {lst.name} (id={lst.id}, {len(lst.items)} items)")
    except Exception as exc:
        print(f"Error: {exc}")
    finally:
        await client.close()


if __name__ == "__main__":
    asyncio.run(test_auth())
