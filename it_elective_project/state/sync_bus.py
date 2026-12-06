"""Direct server-to-client WebSocket broadcast bus for real-time cross-tab Reflex sync.

Pushes state deltas directly to all other connected WebSocket clients via Reflex's
native `app.event_namespace._token_manager` and `app.modify_state(...)`.
Also keeps Admin Active Carts (shoppers who added to cart without checking out) live.
"""

from __future__ import annotations

import asyncio
import datetime
import logging
from typing import Any

from reflex.istate.manager.token import BaseStateToken
from reflex_base.event.context import EventContext
from reflex_base.registry import RegistrationContext

from it_elective_project.models import ActiveCartSummary, InventoryItem

logger = logging.getLogger(__name__)

_SHARED_ITEMS: list[Any] | None = None
_SHARED_ORDERS: list[Any] | None = None
_USER_LOCATIONS: dict[str, str] = {}
_USER_CARTS: dict[str, list[Any]] = {}
_USER_CART_META: dict[str, dict[str, str]] = {}

# Strong references to in-flight push tasks so asyncio never drops them
_ACTIVE_PUSH_TASKS: set[asyncio.Task[Any]] = set()


def get_cached_snapshot() -> tuple[list[Any] | None, list[Any] | None]:
    """Return shallow copies of the latest cached inventory items and orders."""
    items = list(_SHARED_ITEMS) if _SHARED_ITEMS is not None else None
    orders = list(_SHARED_ORDERS) if _SHARED_ORDERS is not None else None
    return items, orders


def get_cached_user_location(user_id: str) -> str | None:
    if not user_id:
        return None
    return _USER_LOCATIONS.get(user_id)


def get_cached_user_cart(user_id: str) -> list[Any] | None:
    if not user_id or user_id not in _USER_CARTS:
        return None
    return list(_USER_CARTS[user_id])


def seed_sync_cache(
    items: list[Any] | None = None,
    orders: list[Any] | None = None,
) -> None:
    """Seed the shared snapshot cache on load without broadcasting."""
    global _SHARED_ITEMS, _SHARED_ORDERS
    if items is not None:
        _SHARED_ITEMS = list(items)
    if orders is not None:
        _SHARED_ORDERS = list(orders)


def build_active_carts_snapshot(
    live_items: list[InventoryItem],
    base_db_carts: list[ActiveCartSummary] | None = None,
) -> list[ActiveCartSummary]:
    """Merge Supabase persisted carts with live in-memory active carts for Admin visibility."""
    by_user: dict[str, ActiveCartSummary] = {}
    if base_db_carts:
        for entry in base_db_carts:
            uid = entry["user_id"]
            # Skip users whose live cart was cleared/checked out in memory
            if uid in _USER_CARTS and len(_USER_CARTS[uid]) == 0:
                continue
            by_user[uid] = entry

    items_by_id = {i["id"]: i for i in live_items}
    for uid, cart_items in list(_USER_CARTS.items()):
        if not cart_items:
            by_user.pop(uid, None)
            continue
        meta = _USER_CART_META.get(uid, {})
        parts: list[str] = []
        total_qty = 0
        total_amt = 0.0
        for c in cart_items:
            iid = int(c["item_id"])
            qty = int(c["quantity"])
            live = items_by_id.get(iid)
            if live:
                if not live["is_active"] or live["is_trashed"] or live["stock"] <= 0:
                    continue
                clamped = min(qty, live["stock"])
                unit_p = live["price"]
                name = live["name"]
            else:
                if live_items:
                    continue
                clamped = qty
                unit_p = float(c.get("unit_price", 0.0))
                name = str(c.get("name", "Item"))
            if clamped <= 0:
                continue
            sub = round(clamped * unit_p, 2)
            total_qty += clamped
            total_amt += sub
            parts.append(f"{clamped}x {name} (₱{sub:,.2f})")

        if total_qty <= 0:
            by_user.pop(uid, None)
            continue

        loc = _USER_LOCATIONS.get(uid) or meta.get("delivery_location") or "Not set yet"
        by_user[uid] = ActiveCartSummary(
            user_id=uid,
            username=meta.get("username") or by_user.get(uid, {}).get("username", "shopper"),
            full_name=meta.get("full_name") or by_user.get(uid, {}).get("full_name", "Shopper"),
            email=meta.get("email") or by_user.get(uid, {}).get("email", ""),
            delivery_location=loc,
            total_items=total_qty,
            total_amount=round(total_amt, 2),
            total_amount_fmt=f"₱{total_amt:,.2f}",
            items_summary=" • ".join(parts),
            updated_at_fmt=meta.get("updated_at_fmt") or "Just now",
        )

    return sorted(by_user.values(), key=lambda x: x["updated_at_fmt"], reverse=True)


def _current_client_token() -> str:
    try:
        return EventContext.get().token or ""
    except LookupError:
        return ""


def _log_task_error(task: asyncio.Task[Any]) -> None:
    _ACTIVE_PUSH_TASKS.discard(task)
    if task.cancelled():
        return
    exc = task.exception()
    if exc is not None:
        logger.warning("Cross-tab WebSocket sync push failed: %s", exc)


async def _push_to_client(
    app: Any,
    target_token: str,
    fresh_items: list[Any] | None,
    fresh_orders: list[Any] | None,
    user_id: str | None,
    delivery_location: str | None,
    user_cart: list[Any] | None,
    scope_user_id: str,
) -> None:
    """Apply live state diff to one connected client token and emit its WebSocket delta."""
    ns = app.event_namespace
    if ns is None:
        return
    token_manager = ns._token_manager
    if not await token_manager.is_token_connected(target_token):
        return

    from it_elective_project.state.auth_state import AuthState
    from it_elective_project.state.cart_state import CartState
    from it_elective_project.state.inventory_state import InventoryState

    fade_nonce = 0
    try:
        async with app.modify_state(
            BaseStateToken(ident=target_token, cls=app._state)
        ) as root_state:
            auth_state = await root_state.get_state(AuthState)
            if not auth_state.is_authenticated:
                return

            inv_state = await root_state.get_state(InventoryState)
            cart_state = await root_state.get_state(CartState)

            # User-scoped event (shopper cart or delivery location change)
            if scope_user_id:
                # 1. If target tab is an Admin -> keep Admin Active Carts synced in real time!
                if auth_state.current_role == "admin":
                    merged_carts = build_active_carts_snapshot(
                        inv_state.items, inv_state.active_carts
                    )
                    inv_state.active_carts = merged_carts
                    inv_state._clamp_pages()
                    inv_state.active_cart_changed_user_ids = [scope_user_id]
                    inv_state.highlight_nonce += 1
                    fade_nonce = inv_state.highlight_nonce
                # 2. If target tab is the SAME shopper -> sync their cart & delivery address
                elif auth_state.current_user_id == scope_user_id:
                    if user_cart is not None:
                        prev_cart_by_id = {c["item_id"]: c for c in cart_state.cart_items}
                        cart_state.cart_items = list(user_cart)
                        cart_state.has_loaded_cart = True
                        cart_state.is_loading_cart = False
                        if inv_state.items:
                            cart_state.sync_with_live_inventory(inv_state.items)
                        qty_changed = [
                            c["item_id"]
                            for c in cart_state.cart_items
                            if prev_cart_by_id.get(c["item_id"]) is None
                            or prev_cart_by_id[c["item_id"]]["quantity"] != c["quantity"]
                        ]
                        price_changed = [
                            c["item_id"]
                            for c in cart_state.cart_items
                            if prev_cart_by_id.get(c["item_id"]) is None
                            or prev_cart_by_id[c["item_id"]]["subtotal"] != c["subtotal"]
                        ]
                        if qty_changed or price_changed:
                            cart_state.cart_qty_changed_ids = qty_changed
                            cart_state.cart_price_changed_ids = price_changed
                            inv_state.highlight_nonce += 1
                            fade_nonce = inv_state.highlight_nonce
                    if delivery_location is not None:
                        auth_state.current_delivery_location = delivery_location
                        cart_state.delivery_location = delivery_location
                else:
                    return
            else:
                # Global inventory / archive / order update
                s_ids: list[int] = []
                t_ids: list[int] = []
                p_ids: list[int] = []
                i_ids: list[int] = []
                a_ids: list[int] = []
                o_ids: list[int] = []

                if fresh_items is not None:
                    s_ids, t_ids, p_ids, i_ids, a_ids = inv_state._diff_item_fields(
                        inv_state.items, fresh_items
                    )
                    inv_state.items = list(fresh_items)
                    inv_state.has_loaded_data = True
                    valid_item_ids = {i["id"] for i in fresh_items}
                    inv_state.selected_item_ids = [
                        x for x in inv_state.selected_item_ids if x in valid_item_ids
                    ]

                if fresh_orders is not None:
                    prev_orders_by_id = {o["id"]: o for o in inv_state.all_orders}
                    o_ids = [
                        o["id"]
                        for o in fresh_orders
                        if prev_orders_by_id.get(o["id"]) is None
                        or prev_orders_by_id[o["id"]]["status"] != o["status"]
                    ]
                    inv_state.all_orders = list(fresh_orders)
                    valid_order_ids = {o["id"] for o in fresh_orders}
                    inv_state.selected_order_ids = [
                        x for x in inv_state.selected_order_ids if x in valid_order_ids
                    ]
                    if inv_state.show_order_detail_modal and inv_state.selected_order["id"] > 0:
                        live_ord = next(
                            (o for o in fresh_orders if o["id"] == inv_state.selected_order["id"]),
                            None,
                        )
                        if live_ord:
                            inv_state.selected_order = live_ord
                        else:
                            inv_state.show_order_detail_modal = False

                if auth_state.current_role == "admin":
                    inv_state.active_carts = build_active_carts_snapshot(
                        inv_state.items, inv_state.active_carts
                    )

                inv_state._clamp_pages()

                # Sync shopper-specific cart, open product modal, orders, and location
                prev_cart_by_id = {c["item_id"]: c for c in cart_state.cart_items}
                if user_id and auth_state.current_user_id == user_id:
                    if user_cart is not None:
                        cart_state.cart_items = list(user_cart)
                    if delivery_location is not None:
                        auth_state.current_delivery_location = delivery_location
                        cart_state.delivery_location = delivery_location

                if fresh_orders is not None and auth_state.current_user_id:
                    cart_state.user_orders = [
                        o
                        for o in fresh_orders
                        if o["user_id"] == auth_state.current_user_id and not o["is_trashed"]
                    ]
                    if cart_state.show_receipt_modal and cart_state.receipt_order["id"] > 0:
                        live_rec = next(
                            (o for o in cart_state.user_orders if o["id"] == cart_state.receipt_order["id"]),
                            None,
                        )
                        if live_rec:
                            cart_state.receipt_order = live_rec
                    if cart_state.user_order_page > cart_state.user_order_total_pages:
                        cart_state.user_order_page = cart_state.user_order_total_pages

                if fresh_items is not None:
                    cart_state.sync_with_live_inventory(fresh_items)

                c_qty_ids = [
                    c["item_id"]
                    for c in cart_state.cart_items
                    if prev_cart_by_id.get(c["item_id"]) is not None
                    and prev_cart_by_id[c["item_id"]]["quantity"] != c["quantity"]
                ]
                c_price_ids = [
                    c["item_id"]
                    for c in cart_state.cart_items
                    if prev_cart_by_id.get(c["item_id"]) is not None
                    and prev_cart_by_id[c["item_id"]]["subtotal"] != c["subtotal"]
                ]

                fade_nonce = inv_state._apply_field_highlights(
                    stock_ids=s_ids,
                    tag_ids=t_ids,
                    price_ids=p_ids,
                    info_ids=i_ids,
                    status_ids=a_ids,
                    order_status_ids=o_ids,
                )
                if c_qty_ids or c_price_ids:
                    cart_state.cart_qty_changed_ids = c_qty_ids
                    cart_state.cart_price_changed_ids = c_price_ids
                    if fade_nonce == 0:
                        inv_state.highlight_nonce += 1
                        fade_nonce = inv_state.highlight_nonce
    except Exception as exc:
        logger.warning("Failed pushing WebSocket update to token %s: %s", target_token, exc)
        return

    # Clear temporary field highlights cleanly after 1.5s
    if fade_nonce:
        await asyncio.sleep(1.5)
        if not await token_manager.is_token_connected(target_token):
            return
        try:
            async with app.modify_state(
                BaseStateToken(ident=target_token, cls=app._state)
            ) as root_state:
                inv_state = await root_state.get_state(InventoryState)
                if inv_state.highlight_nonce == fade_nonce:
                    inv_state.stock_changed_ids = []
                    inv_state.stock_tag_changed_ids = []
                    inv_state.price_changed_ids = []
                    inv_state.info_changed_ids = []
                    inv_state.status_changed_ids = []
                    inv_state.order_status_changed_ids = []
                    inv_state.active_cart_changed_user_ids = []
                    cart_state = await root_state.get_state(CartState)
                    cart_state.cart_qty_changed_ids = []
                    cart_state.cart_price_changed_ids = []
        except Exception:
            pass


def broadcast_live_update(
    items: list[Any] | None = None,
    orders: list[Any] | None = None,
    user_id: str | None = None,
    delivery_location: str | None = None,
    user_cart: list[Any] | None = None,
    user_meta: dict[str, str] | None = None,
    scope_user_id: str = "",
    source_token: str | None = None,
) -> list[asyncio.Task[Any]]:
    """Update shared cache and push real-time WebSocket deltas to every other connected tab."""
    global _SHARED_ITEMS, _SHARED_ORDERS

    if items is not None:
        _SHARED_ITEMS = list(items)
    if orders is not None:
        _SHARED_ORDERS = list(orders)
    if user_id and delivery_location is not None:
        _USER_LOCATIONS[user_id] = delivery_location
    if user_id and user_cart is not None:
        _USER_CARTS[user_id] = list(user_cart)
        now_fmt = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        existing_meta = _USER_CART_META.get(user_id, {})
        merged_meta = {**existing_meta, **(user_meta or {}), "updated_at_fmt": now_fmt}
        if delivery_location is not None:
            merged_meta["delivery_location"] = delivery_location
        _USER_CART_META[user_id] = merged_meta

    effective_scope = "" if (items is not None or orders is not None) else scope_user_id
    origin_token = source_token if source_token is not None else _current_client_token()

    try:
        app = RegistrationContext.get().app
    except Exception:
        return []

    if app is None or app.event_namespace is None or app._state is None:
        return []

    try:
        loop = asyncio.get_running_loop()
    except RuntimeError:
        return []

    token_manager = app.event_namespace._token_manager
    connected_tokens = list(token_manager.token_to_socket.keys())

    fresh_items = list(items) if items is not None else None
    fresh_orders = list(orders) if orders is not None else None
    fresh_cart = list(user_cart) if user_cart is not None else None

    tasks: list[asyncio.Task[Any]] = []
    for tok in connected_tokens:
        if not tok or tok == origin_token:
            continue
        task = loop.create_task(
            _push_to_client(
                app=app,
                target_token=tok,
                fresh_items=fresh_items,
                fresh_orders=fresh_orders,
                user_id=user_id,
                delivery_location=delivery_location,
                user_cart=fresh_cart,
                scope_user_id=effective_scope,
            )
        )
        _ACTIVE_PUSH_TASKS.add(task)
        task.add_done_callback(_log_task_error)
        tasks.append(task)
    return tasks
