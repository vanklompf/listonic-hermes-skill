"""Hermes skill tools for Listonic integration.

Registers tools that let a Hermes agent read and manipulate Listonic
shopping lists via the reverse-engineered REST API.

Each handler is synchronous (per the Hermes tool contract). It wraps an
async coroutine with ``asyncio.run`` and returns a JSON string. Errors
are caught and returned as ``{"ok": false, "error": "..."}`` so the
agent can react gracefully instead of seeing a stack trace.
"""

from __future__ import annotations

import asyncio
import json
import logging
import os
from typing import Any, Awaitable, Callable, TypeVar

try:
    from tools.registry import registry
except ImportError:  # pragma: no cover - allows standalone import for tests
    registry = None  # type: ignore[assignment]

from .listonic_client import (
    ListonicApiError,
    ListonicAuthError,
    ListonicClient,
    ListonicItem,
    ListonicList,
)

_LOGGER = logging.getLogger(__name__)

T = TypeVar("T")


def _check_requirements() -> bool:
    """Check if Listonic refresh token is configured."""
    return bool(os.getenv("LISTONIC_REFRESH_TOKEN"))


def _ok(payload: Any) -> str:
    return json.dumps({"ok": True, "result": payload}, ensure_ascii=False)


def _err(message: str, **extra: Any) -> str:
    body: dict[str, Any] = {"ok": False, "error": message}
    body.update(extra)
    return json.dumps(body, ensure_ascii=False)


def _run(fn: Callable[[ListonicClient], Awaitable[T]]) -> T:
    """Run an async function with a freshly built client and ensure cleanup."""

    async def _wrapper() -> T:
        client = ListonicClient()
        try:
            return await fn(client)
        finally:
            await client.close()

    return asyncio.run(_wrapper())


def _item_to_dict(item: ListonicItem) -> dict[str, Any]:
    return {
        "id": item.id,
        "name": item.name,
        "checked": item.is_checked,
        "amount": item.quantity,
        "unit": item.unit,
    }


def _list_to_dict(lst: ListonicList, *, include_items: bool = True) -> dict[str, Any]:
    out: dict[str, Any] = {
        "id": lst.id,
        "name": lst.name,
        "item_count": len(lst.items),
    }
    if include_items:
        out["items"] = [_item_to_dict(it) for it in lst.items]
    return out


async def _resolve_list_id(client: ListonicClient, args: dict[str, Any]) -> int:
    """Return a numeric list id from either ``list_id`` or ``list_name``."""
    list_id = args.get("list_id")
    if list_id is not None:
        try:
            return int(list_id)
        except (TypeError, ValueError) as exc:
            raise ValueError(f"Invalid list_id: {list_id!r}") from exc

    name = args.get("list_name")
    if not name:
        raise ValueError("Either 'list_id' or 'list_name' is required")

    needle = str(name).strip().lower()
    lists = await client.get_lists()
    exact = [l for l in lists if l.name.lower() == needle]
    if exact:
        return exact[0].id
    partial = [l for l in lists if needle in l.name.lower()]
    if not partial:
        raise ValueError(f"No list matching {name!r}")
    if len(partial) > 1:
        names = ", ".join(repr(l.name) for l in partial)
        raise ValueError(f"Multiple lists match {name!r}: {names}")
    return partial[0].id


def _safe(handler: Callable[[dict[str, Any]], str]) -> Callable[[dict[str, Any], str | None], str]:
    """Wrap a handler so exceptions become JSON error payloads."""

    def wrapper(args: dict[str, Any], task_id: str | None = None) -> str:
        try:
            return handler(args or {})
        except ListonicAuthError as exc:
            _LOGGER.warning("Listonic auth error: %s", exc)
            return _err(f"Authentication failed: {exc}")
        except ListonicApiError as exc:
            _LOGGER.warning("Listonic API error: %s", exc)
            return _err(str(exc), status=exc.status)
        except ValueError as exc:
            return _err(str(exc))
        except Exception as exc:  # noqa: BLE001
            _LOGGER.exception("Unexpected error in Listonic handler")
            return _err(f"Unexpected error: {exc}")

    return wrapper


@_safe
def listonic_get_lists(args: dict[str, Any]) -> str:
    """Get all Listonic shopping lists."""

    async def run(client: ListonicClient) -> str:
        lists = await client.get_lists()
        return _ok([_list_to_dict(l, include_items=True) for l in lists])

    return _run(run)


@_safe
def listonic_get_list_items(args: dict[str, Any]) -> str:
    """Get items from a specific Listonic list."""

    async def run(client: ListonicClient) -> str:
        list_id = await _resolve_list_id(client, args)
        items = await client.get_list_items(list_id)
        return _ok(
            {
                "list_id": list_id,
                "items": [_item_to_dict(it) for it in items],
            }
        )

    return _run(run)


@_safe
def listonic_add_item(args: dict[str, Any]) -> str:
    """Add an item to a Listonic shopping list."""
    name = args.get("name")
    if not name:
        raise ValueError("'name' is required")

    async def run(client: ListonicClient) -> str:
        list_id = await _resolve_list_id(client, args)
        item = await client.add_item(
            list_id,
            str(name),
            amount=args.get("amount"),
            unit=args.get("unit"),
        )
        return _ok({"list_id": list_id, "item": _item_to_dict(item)})

    return _run(run)


@_safe
def listonic_check_item(args: dict[str, Any]) -> str:
    """Check or uncheck an item by (fuzzy) name."""
    item_name = args.get("item_name")
    if not item_name:
        raise ValueError("'item_name' is required")
    checked = bool(args.get("checked", True))

    async def run(client: ListonicClient) -> str:
        list_id = await _resolve_list_id(client, args)
        item = await client.find_item(list_id, str(item_name))
        if item is None:
            raise ValueError(f"No item matching {item_name!r} on list {list_id}")
        await client.update_item(list_id, item.id, is_checked=checked)
        return _ok(
            {
                "list_id": list_id,
                "item_id": item.id,
                "name": item.name,
                "checked": checked,
            }
        )

    return _run(run)


@_safe
def listonic_rename_item(args: dict[str, Any]) -> str:
    """Rename an item (or change its amount/unit) by fuzzy name match."""
    item_name = args.get("item_name")
    if not item_name:
        raise ValueError("'item_name' is required")
    new_name = args.get("new_name")
    amount = args.get("amount")
    unit = args.get("unit")
    if new_name is None and amount is None and unit is None:
        raise ValueError("Provide at least one of 'new_name', 'amount', 'unit'")

    async def run(client: ListonicClient) -> str:
        list_id = await _resolve_list_id(client, args)
        item = await client.find_item(list_id, str(item_name))
        if item is None:
            raise ValueError(f"No item matching {item_name!r} on list {list_id}")
        await client.update_item(
            list_id,
            item.id,
            name=new_name,
            quantity=amount,
            unit=unit,
        )
        return _ok(
            {
                "list_id": list_id,
                "item_id": item.id,
                "old_name": item.name,
                "new_name": new_name or item.name,
                "amount": amount,
                "unit": unit,
            }
        )

    return _run(run)


@_safe
def listonic_delete_item(args: dict[str, Any]) -> str:
    """Delete an item from a list by fuzzy name match."""
    item_name = args.get("item_name")
    if not item_name:
        raise ValueError("'item_name' is required")

    async def run(client: ListonicClient) -> str:
        list_id = await _resolve_list_id(client, args)
        item = await client.find_item(list_id, str(item_name))
        if item is None:
            raise ValueError(f"No item matching {item_name!r} on list {list_id}")
        await client.delete_item(list_id, item.id)
        return _ok(
            {
                "list_id": list_id,
                "deleted_item_id": item.id,
                "name": item.name,
            }
        )

    return _run(run)


@_safe
def listonic_create_list(args: dict[str, Any]) -> str:
    """Create a new Listonic shopping list."""
    name = args.get("name")
    if not name:
        raise ValueError("'name' is required")

    async def run(client: ListonicClient) -> str:
        lst = await client.create_list(str(name))
        return _ok(_list_to_dict(lst, include_items=False))

    return _run(run)


@_safe
def listonic_delete_list(args: dict[str, Any]) -> str:
    """Delete a Listonic shopping list (moves to trash)."""

    async def run(client: ListonicClient) -> str:
        list_id = await _resolve_list_id(client, args)
        await client.delete_list(list_id)
        return _ok({"deleted_list_id": list_id})

    return _run(run)


_LIST_TARGET_SCHEMA = {
    "list_id": {
        "type": "integer",
        "description": "Numeric Listonic list ID. Provide either this or 'list_name'.",
    },
    "list_name": {
        "type": "string",
        "description": "Case-insensitive name (or substring) of the list. Used when list_id is unknown.",
    },
}


_TOOLS: list[dict[str, Any]] = [
    {
        "name": "listonic_get_lists",
        "handler": listonic_get_lists,
        "schema": {
            "name": "listonic_get_lists",
            "description": "Get all Listonic shopping lists with their items.",
            "parameters": {"type": "object", "properties": {}},
        },
    },
    {
        "name": "listonic_get_list_items",
        "handler": listonic_get_list_items,
        "schema": {
            "name": "listonic_get_list_items",
            "description": "Get the items of a single Listonic shopping list.",
            "parameters": {
                "type": "object",
                "properties": dict(_LIST_TARGET_SCHEMA),
            },
        },
    },
    {
        "name": "listonic_add_item",
        "handler": listonic_add_item,
        "schema": {
            "name": "listonic_add_item",
            "description": "Add a product to a Listonic shopping list.",
            "parameters": {
                "type": "object",
                "properties": {
                    **_LIST_TARGET_SCHEMA,
                    "name": {"type": "string", "description": "Product name (e.g. 'milk')."},
                    "amount": {"type": "string", "description": "Optional quantity, e.g. '2' or '500'."},
                    "unit": {"type": "string", "description": "Optional unit, e.g. 'kg', 'l', 'pcs'."},
                },
                "required": ["name"],
            },
        },
    },
    {
        "name": "listonic_check_item",
        "handler": listonic_check_item,
        "schema": {
            "name": "listonic_check_item",
            "description": "Check or uncheck an item on a Listonic list by name (fuzzy match).",
            "parameters": {
                "type": "object",
                "properties": {
                    **_LIST_TARGET_SCHEMA,
                    "item_name": {"type": "string", "description": "Item name or substring to look up."},
                    "checked": {
                        "type": "boolean",
                        "description": "True to mark bought, False to un-check. Defaults to True.",
                    },
                },
                "required": ["item_name"],
            },
        },
    },
    {
        "name": "listonic_rename_item",
        "handler": listonic_rename_item,
        "schema": {
            "name": "listonic_rename_item",
            "description": "Rename a Listonic item or change its amount/unit. Matches by fuzzy name.",
            "parameters": {
                "type": "object",
                "properties": {
                    **_LIST_TARGET_SCHEMA,
                    "item_name": {"type": "string", "description": "Existing item name or substring."},
                    "new_name": {"type": "string", "description": "New name for the item."},
                    "amount": {"type": "string", "description": "New quantity."},
                    "unit": {"type": "string", "description": "New unit."},
                },
                "required": ["item_name"],
            },
        },
    },
    {
        "name": "listonic_delete_item",
        "handler": listonic_delete_item,
        "schema": {
            "name": "listonic_delete_item",
            "description": "Delete an item from a Listonic list by fuzzy name match.",
            "parameters": {
                "type": "object",
                "properties": {
                    **_LIST_TARGET_SCHEMA,
                    "item_name": {"type": "string", "description": "Item name or substring to delete."},
                },
                "required": ["item_name"],
            },
        },
    },
    {
        "name": "listonic_create_list",
        "handler": listonic_create_list,
        "schema": {
            "name": "listonic_create_list",
            "description": "Create a new Listonic shopping list.",
            "parameters": {
                "type": "object",
                "properties": {
                    "name": {"type": "string", "description": "Name for the new list."},
                },
                "required": ["name"],
            },
        },
    },
    {
        "name": "listonic_delete_list",
        "handler": listonic_delete_list,
        "schema": {
            "name": "listonic_delete_list",
            "description": "Delete a Listonic shopping list (moves to trash).",
            "parameters": {
                "type": "object",
                "properties": dict(_LIST_TARGET_SCHEMA),
            },
        },
    },
]


def register_tools() -> None:
    """Register all Listonic tools with the Hermes registry, if available."""
    if registry is None:
        _LOGGER.debug("tools.registry not importable; skipping registration")
        return

    for tool in _TOOLS:
        handler = tool["handler"]
        registry.register(
            name=tool["name"],
            toolset="listonic",
            schema=tool["schema"],
            handler=lambda args, _h=handler, **kw: _h(args, kw.get("task_id")),
            check_fn=_check_requirements,
            requires_env=["LISTONIC_REFRESH_TOKEN"],
        )


register_tools()
