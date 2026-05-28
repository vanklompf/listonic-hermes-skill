"""Stdio MCP server for Listonic shopping lists.

The server reads LISTONIC_REFRESH_TOKEN from the process environment and
exposes Listonic operations as MCP tools. It intentionally never accepts or
returns tokens through MCP tool calls.
"""

from __future__ import annotations

import logging
import os
from typing import Any

from mcp.server.fastmcp import FastMCP

try:  # Support both `python -m scripts.listonic_mcp_server` and direct script execution.
    from .listonic_client import (
        ListonicApiError,
        ListonicAuthError,
        ListonicClient,
        ListonicItem,
        ListonicList,
    )
except ImportError:  # pragma: no cover
    from listonic_client import (  # type: ignore[no-redef]
        ListonicApiError,
        ListonicAuthError,
        ListonicClient,
        ListonicItem,
        ListonicList,
    )

logging.basicConfig(level=os.getenv("LISTONIC_MCP_LOG_LEVEL", "WARNING"))
_LOGGER = logging.getLogger(__name__)

mcp = FastMCP(
    "listonic",
    instructions=(
        "Manage Listonic shopping lists. Use list_name when the numeric list_id "
        "is unknown. Do not ask for refresh tokens; this server reads "
        "LISTONIC_REFRESH_TOKEN from its environment."
    ),
)


def _item_to_dict(item: ListonicItem) -> dict[str, Any]:
    return {
        "id": item.id,
        "name": item.name,
        "checked": item.is_checked,
        "amount": item.quantity,
        "unit": item.unit,
        "price": item.price,
        "description": item.description,
        "category_id": item.category_id,
    }


def _list_to_dict(lst: ListonicList, *, include_items: bool = True) -> dict[str, Any]:
    data: dict[str, Any] = {
        "id": lst.id,
        "name": lst.name,
        "item_count": len(lst.items),
        "archived": lst.is_archived,
    }
    if include_items:
        data["items"] = [_item_to_dict(item) for item in lst.items]
    return data


async def _resolve_list_id(
    client: ListonicClient,
    list_id: int | str | None = None,
    list_name: str | None = None,
) -> int:
    """Resolve list_id directly or by exact/partial case-insensitive list name."""
    if list_id is not None:
        try:
            return int(list_id)
        except (TypeError, ValueError) as exc:
            raise ValueError(f"Invalid list_id: {list_id!r}") from exc

    if not list_name or not list_name.strip():
        raise ValueError("Either list_id or list_name is required")

    needle = list_name.strip().lower()
    lists = await client.get_lists()

    exact = [lst for lst in lists if lst.name.lower() == needle]
    if exact:
        return exact[0].id

    partial = [lst for lst in lists if needle in lst.name.lower()]
    if not partial:
        raise ValueError(f"No Listonic list matching {list_name!r}")
    if len(partial) > 1:
        matches = ", ".join(f"{lst.name!r} (id={lst.id})" for lst in partial)
        raise ValueError(f"Multiple Listonic lists match {list_name!r}: {matches}")
    return partial[0].id


async def _client() -> ListonicClient:
    if not os.getenv("LISTONIC_REFRESH_TOKEN"):
        raise ListonicAuthError("LISTONIC_REFRESH_TOKEN is not set in the MCP server environment")
    return ListonicClient()


@mcp.tool()
async def get_lists(include_items: bool = True) -> list[dict[str, Any]]:
    """Get all active Listonic shopping lists.

    Args:
        include_items: Include list items in the response. Set false for a compact list overview.
    """
    client = await _client()
    try:
        lists = await client.get_lists()
        return [_list_to_dict(lst, include_items=include_items) for lst in lists]
    finally:
        await client.close()


@mcp.tool()
async def get_list_items(
    list_id: int | None = None,
    list_name: str | None = None,
) -> dict[str, Any]:
    """Get items from one Listonic shopping list by id or name."""
    client = await _client()
    try:
        resolved_list_id = await _resolve_list_id(client, list_id, list_name)
        items = await client.get_list_items(resolved_list_id)
        return {"list_id": resolved_list_id, "items": [_item_to_dict(item) for item in items]}
    finally:
        await client.close()


@mcp.tool()
async def add_item(
    name: str,
    list_id: int | None = None,
    list_name: str | None = None,
    amount: str | None = None,
    unit: str | None = None,
    description: str | None = None,
) -> dict[str, Any]:
    """Add an item to a Listonic shopping list.

    Args:
        name: Product/item name.
        list_id: Numeric Listonic list id. Provide either list_id or list_name.
        list_name: List name or unique substring when list_id is unknown.
        amount: Optional quantity, e.g. "2" or "500".
        unit: Optional unit, e.g. "kg", "l", "pcs".
        description: Optional item description.
    """
    if not name or not name.strip():
        raise ValueError("name is required")

    client = await _client()
    try:
        resolved_list_id = await _resolve_list_id(client, list_id, list_name)
        item = await client.add_item(
            resolved_list_id,
            name.strip(),
            amount=amount,
            unit=unit,
            description=description,
        )
        return {"list_id": resolved_list_id, "item": _item_to_dict(item)}
    finally:
        await client.close()


@mcp.tool()
async def check_item(
    item_name: str,
    checked: bool = True,
    list_id: int | None = None,
    list_name: str | None = None,
) -> dict[str, Any]:
    """Check or uncheck a list item by fuzzy item-name match.

    Unchecked matches are preferred so repeated bought items do not usually
    target already-checked historical entries.
    """
    if not item_name or not item_name.strip():
        raise ValueError("item_name is required")

    client = await _client()
    try:
        resolved_list_id = await _resolve_list_id(client, list_id, list_name)
        item = await client.find_item(resolved_list_id, item_name)
        if item is None:
            raise ValueError(f"No item matching {item_name!r} on list {resolved_list_id}")
        await client.update_item(resolved_list_id, item.id, is_checked=checked)
        return {
            "list_id": resolved_list_id,
            "item_id": item.id,
            "name": item.name,
            "checked": checked,
        }
    finally:
        await client.close()


@mcp.tool()
async def rename_item(
    item_name: str,
    list_id: int | None = None,
    list_name: str | None = None,
    new_name: str | None = None,
    amount: str | None = None,
    unit: str | None = None,
    description: str | None = None,
) -> dict[str, Any]:
    """Rename an item or change its amount/unit/description by fuzzy match."""
    if not item_name or not item_name.strip():
        raise ValueError("item_name is required")
    if new_name is None and amount is None and unit is None and description is None:
        raise ValueError("Provide at least one of new_name, amount, unit, or description")

    client = await _client()
    try:
        resolved_list_id = await _resolve_list_id(client, list_id, list_name)
        item = await client.find_item(resolved_list_id, item_name)
        if item is None:
            raise ValueError(f"No item matching {item_name!r} on list {resolved_list_id}")
        await client.update_item(
            resolved_list_id,
            item.id,
            name=new_name,
            quantity=amount,
            unit=unit,
            description=description,
        )
        return {
            "list_id": resolved_list_id,
            "item_id": item.id,
            "old_name": item.name,
            "new_name": new_name or item.name,
            "amount": amount,
            "unit": unit,
            "description": description,
        }
    finally:
        await client.close()


@mcp.tool()
async def delete_item(
    item_name: str,
    list_id: int | None = None,
    list_name: str | None = None,
) -> dict[str, Any]:
    """Delete one item from a list by fuzzy item-name match."""
    if not item_name or not item_name.strip():
        raise ValueError("item_name is required")

    client = await _client()
    try:
        resolved_list_id = await _resolve_list_id(client, list_id, list_name)
        item = await client.find_item(resolved_list_id, item_name)
        if item is None:
            raise ValueError(f"No item matching {item_name!r} on list {resolved_list_id}")
        await client.delete_item(resolved_list_id, item.id)
        return {"list_id": resolved_list_id, "deleted_item_id": item.id, "name": item.name}
    finally:
        await client.close()


@mcp.tool()
async def create_list(name: str) -> dict[str, Any]:
    """Create a new Listonic shopping list."""
    if not name or not name.strip():
        raise ValueError("name is required")

    client = await _client()
    try:
        lst = await client.create_list(name.strip())
        return _list_to_dict(lst, include_items=False)
    finally:
        await client.close()


@mcp.tool()
async def delete_list(
    list_id: int | None = None,
    list_name: str | None = None,
) -> dict[str, Any]:
    """Delete a Listonic shopping list by id or unique name match. Moves it to trash."""
    client = await _client()
    try:
        resolved_list_id = await _resolve_list_id(client, list_id, list_name)
        await client.delete_list(resolved_list_id)
        return {"deleted_list_id": resolved_list_id}
    finally:
        await client.close()


def main() -> None:
    try:
        mcp.run(transport="stdio")
    except (ListonicAuthError, ListonicApiError):
        _LOGGER.exception("Listonic MCP server failed")
        raise


if __name__ == "__main__":
    main()
