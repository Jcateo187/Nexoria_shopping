"""User Nexoria Store Cart, Clickable Product Detail Modal, Live Totals, Pagination, and Checkout State."""

from __future__ import annotations

import asyncio
import math

import reflex as rx

from it_elective_project.models import CartItem, InventoryItem, OrderRecord, UserRecord
from it_elective_project.services.security import (
    CHECKOUT_RATE_LIMITER,
    format_retry_duration,
)
from it_elective_project.services.supabase_client import (
    fetch_inventory_items,
    fetch_order_items_for_reorder,
    fetch_orders,
    fetch_user_cart_from_db,
    fetch_user_cart_pairs_from_db,
    hydrate_cart_pairs,
    process_checkout_order,
    save_user_cart_in_db,
    save_user_onboarding_in_db,
    update_order_status_in_db,
)
from it_elective_project.state.auth_state import AuthState
from it_elective_project.state.inventory_state import SHOP_ENDLESS_BATCH_SIZE, InventoryState
from it_elective_project.state.sync_bus import (
    broadcast_live_update,
    get_cached_user_cart,
    seed_sync_cache,
)

USER_ORDER_PAGE_SIZE: int = 5


class CartState(rx.State):
    """Manages shopping cart items, clickable product detail modal, checkout, and paginated user orders."""

    cart_items: list[CartItem] = []
    delivery_location: str = ""
    payment_method: str = "Cash on Delivery (COD)"
    checkout_notes: str = ""
    is_checking_out: bool = False
    is_cancelling_order: bool = False
    is_loading_orders: bool = False
    has_loaded_orders: bool = False
    is_loading_cart: bool = False
    has_loaded_cart: bool = False
    cancelling_order_id: int = 0
    completing_order_id: int = 0
    cart_qty_changed_ids: list[int] = []
    cart_price_changed_ids: list[int] = []
    # Backend-only vars (_) excluded from WebSocket serialization
    _cart_mutation_version: int = 0
    _loaded_for_user_id: str = ""

    # User storefront active tab ("catalog" | "orders") & mobile cart drawer
    shop_active_tab: str = "catalog"
    mobile_cart_open: bool = False

    # Clickable Product Card Detail Modal state
    show_product_modal: bool = False
    selected_product_video_url: str = ""
    selected_product: InventoryItem = InventoryItem(
        id=0,
        sku="",
        name="",
        category="",
        description="",
        image_url="",
        price=0.0,
        price_fmt="₱0.00",
        original_price_fmt="₱0.00",
        stock=0,
        low_stock_threshold=10,
        over_stock_threshold=50,
        is_active=True,
        is_trashed=False,
        status_label="Active",
        stock_tag="Optimal Stock",
        stock_color="teal",
        created_at="",
        updated_at="",
    )
    detail_quantity: int = 1

    # User's personal order history, filter, sort, pagination & receipt modal
    user_orders: list[OrderRecord] = []
    user_order_status_filter: str = "All"
    user_order_sort_by: str = "Newest"
    user_order_page: int = 1
    last_completed_order_number: str = ""
    show_receipt_modal: bool = False
    receipt_order: OrderRecord = OrderRecord(
        id=0,
        order_number="",
        user_id="",
        customer_name="",
        customer_email="",
        total_items=0,
        total_amount=0.0,
        total_amount_fmt="₱0.00",
        status="Pending",
        status_color="amber",
        delivery_location="",
        payment_method="Cash on Delivery (COD)",
        notes="",
        created_at="",
        created_at_fmt="",
        created_at_ago="",
        is_new_order=False,
        is_trashed=False,
        items_summary="",
    )

    # -----------------------------------------------------------------------
    # Computed Vars for Live Cost Totals & Pagination
    # -----------------------------------------------------------------------

    @rx.var(cache=True)
    def cart_total_items(self) -> int:
        return sum(item["quantity"] for item in self.cart_items)

    @rx.var(cache=True)
    def cart_distinct_count(self) -> int:
        return len(self.cart_items)

    @rx.var(cache=True)
    def cart_subtotal(self) -> float:
        return round(sum(item["subtotal"] for item in self.cart_items), 2)

    @rx.var(cache=True)
    def cart_subtotal_fmt(self) -> str:
        return f"₱{self.cart_subtotal:,.2f}"

    @rx.var(cache=True)
    def cart_grand_total_fmt(self) -> str:
        return f"₱{self.cart_subtotal:,.2f}"

    @rx.var(cache=True)
    def is_cart_empty(self) -> bool:
        return len(self.cart_items) == 0

    @rx.var(cache=True)
    def show_cart_skeleton(self) -> bool:
        return (not self.has_loaded_cart) or (self.is_loading_cart and len(self.cart_items) == 0)

    @rx.var(cache=True)
    def show_orders_skeleton(self) -> bool:
        return (not self.has_loaded_orders) or (
            self.is_loading_orders and len(self.user_orders) == 0
        )

    @rx.var(cache=True)
    def detail_subtotal_fmt(self) -> str:
        sub = round(self.selected_product["price"] * self.detail_quantity, 2)
        return f"₱{sub:,.2f}"

    @rx.var(cache=True)
    def filtered_user_orders(self) -> list[OrderRecord]:
        result = [
            o
            for o in self.user_orders
            if not o["is_trashed"]
            and (self.user_order_status_filter == "All" or o["status"] == self.user_order_status_filter)
        ]
        if self.user_order_sort_by == "Oldest":
            result.sort(key=lambda x: x["id"])
        elif self.user_order_sort_by == "Highest Total":
            result.sort(key=lambda x: x["total_amount"], reverse=True)
        elif self.user_order_sort_by == "Lowest Total":
            result.sort(key=lambda x: x["total_amount"])
        else:
            result.sort(key=lambda x: x["id"], reverse=True)
        return result

    @rx.var(cache=True)
    def user_order_total_pages(self) -> int:
        total = len(self.filtered_user_orders)
        return max(1, math.ceil(total / USER_ORDER_PAGE_SIZE))

    @rx.var(cache=True)
    def paginated_user_orders(self) -> list[OrderRecord]:
        page = max(1, min(self.user_order_page, self.user_order_total_pages))
        start = (page - 1) * USER_ORDER_PAGE_SIZE
        return self.filtered_user_orders[start : start + USER_ORDER_PAGE_SIZE]

    # -----------------------------------------------------------------------
    # Clickable Product Card Modal Handlers
    # -----------------------------------------------------------------------

    def open_product_detail(self, item: InventoryItem) -> None:
        """Open Nexoria Store product detail dialog when a product card is clicked."""
        promo_videos = {
            "ELC-1001": "https://media.w3.org/2010/05/sintel/trailer.mp4",
            "PER-2005": "https://media.w3.org/2010/05/bunny/trailer.mp4",
        }
        self.selected_product = item
        self.selected_product_video_url = promo_videos.get(item["sku"], "")
        self.detail_quantity = 1
        self.show_product_modal = True

    async def shop_promoted_product(self, sku: str, video_url: str = "") -> rx.event.EventSpec:
        """Open product detail modal with live video for an active product featured in a video ad."""
        inv = await self.get_state(InventoryState)
        target = next((i for i in inv.active_items if i["sku"] == sku), None)
        if target:
            self.selected_product = target
            self.selected_product_video_url = video_url
            self.detail_quantity = 1
            self.show_product_modal = True
            return rx.toast.info(f"Viewing {target['name']}")
        return rx.toast.warning("This promoted product is currently archived or unavailable.")

    def set_show_product_modal(self, open_val: bool) -> None:
        self.show_product_modal = open_val

    def increment_detail_qty(self) -> None:
        max_s = self.selected_product["stock"]
        if self.detail_quantity < max_s:
            self.detail_quantity += 1

    def decrement_detail_qty(self) -> None:
        if self.detail_quantity > 1:
            self.detail_quantity -= 1

    async def _broadcast_user_cart(self, summary: str, focus_item_id: int = 0) -> int:
        """Persist cart in Supabase and broadcast to shopper's tabs & Admin Active Carts."""
        self._cart_mutation_version += 1
        auth = await self.get_state(AuthState)
        inv = await self.get_state(InventoryState)
        fade_nonce = 0
        if focus_item_id > 0:
            self.cart_qty_changed_ids = [focus_item_id]
            self.cart_price_changed_ids = [focus_item_id]
            inv.highlight_nonce += 1
            fade_nonce = inv.highlight_nonce
        if not auth.is_authenticated or not auth.current_user_id:
            return fade_nonce

        # Persist shopper's unchecked-out cart to Supabase
        await asyncio.to_thread(
            save_user_cart_in_db,
            auth.current_user_id,
            self.cart_items,
            auth.current_username,
        )

        broadcast_live_update(
            user_id=auth.current_user_id,
            user_cart=self.cart_items,
            delivery_location=self.delivery_location or auth.current_delivery_location,
            user_meta={
                "username": auth.current_username,
                "full_name": auth.current_full_name,
                "email": auth.current_email,
                "delivery_location": self.delivery_location or auth.current_delivery_location,
            },
            scope_user_id=auth.current_user_id,
        )
        return fade_nonce

    async def add_selected_product_to_cart(self):
        """Optimistically add the viewed product to cart immediately, then persist to Supabase."""
        item = self.selected_product
        qty_to_add = self.detail_quantity
        if not item["is_active"] or item["is_trashed"] or item["stock"] <= 0:
            yield rx.toast.error("Product is out of stock.")
            return

        updated_cart: list[CartItem] = []
        found = False
        for c in self.cart_items:
            if c["item_id"] == item["id"]:
                found = True
                new_qty = min(item["stock"], c["quantity"] + qty_to_add)
                new_sub = round(new_qty * item["price"], 2)
                updated_cart.append(
                    CartItem(
                        item_id=c["item_id"],
                        sku=c["sku"],
                        name=c["name"],
                        category=c["category"],
                        image_url=item["image_url"],
                        unit_price=item["price"],
                        unit_price_fmt=item["price_fmt"],
                        quantity=new_qty,
                        max_stock=item["stock"],
                        subtotal=new_sub,
                        subtotal_fmt=f"₱{new_sub:,.2f}",
                    )
                )
            else:
                updated_cart.append(c)

        if not found:
            actual_qty = min(item["stock"], qty_to_add)
            sub = round(actual_qty * item["price"], 2)
            updated_cart.append(
                CartItem(
                    item_id=item["id"],
                    sku=item["sku"],
                    name=item["name"],
                    category=item["category"],
                    image_url=item["image_url"],
                    unit_price=item["price"],
                    unit_price_fmt=item["price_fmt"],
                    quantity=actual_qty,
                    max_stock=item["stock"],
                    subtotal=sub,
                    subtotal_fmt=f"₱{sub:,.2f}",
                )
            )

        self.cart_items = updated_cart
        self.has_loaded_cart = True
        self.show_product_modal = False
        self.cart_qty_changed_ids = [item["id"]]
        self.cart_price_changed_ids = [item["id"]]
        # Optimistic immediate UI update (0ms perceived delay)
        yield
        fade_nonce = await self._broadcast_user_cart(
            f"Cart updated: {item['name']}", focus_item_id=item["id"]
        )
        yield [
            rx.toast.success(f"Added {qty_to_add}x {item['name']} to cart"),
            InventoryState.fade_focused_highlights(fade_nonce),
        ]

    # -----------------------------------------------------------------------
    # Pagination, Tab & Notes Setters
    # -----------------------------------------------------------------------

    def next_user_order_page(self) -> None:
        if self.user_order_page < self.user_order_total_pages:
            self.user_order_page += 1

    def prev_user_order_page(self) -> None:
        if self.user_order_page > 1:
            self.user_order_page -= 1

    def set_shop_active_tab(self, tab: str) -> None:
        self.shop_active_tab = tab
        self.user_order_page = 1

    def set_user_order_status_filter(self, val: str) -> None:
        self.user_order_status_filter = val
        self.user_order_page = 1

    def set_user_order_sort_by(self, val: str) -> None:
        self.user_order_sort_by = val
        self.user_order_page = 1

    def set_show_receipt_modal(self, val: bool) -> None:
        self.show_receipt_modal = val

    def open_order_receipt(self, order: OrderRecord) -> None:
        self.receipt_order = order
        self.show_receipt_modal = True

    def view_orders_from_receipt(self) -> None:
        self.show_receipt_modal = False
        self.shop_active_tab = "orders"
        self.user_order_page = 1

    def reset_cart_session(self) -> None:
        """Reset all per-account cart and order UI state cleanly upon sign out."""
        self.cart_items = []
        self.delivery_location = ""
        self.checkout_notes = ""
        self.user_orders = []
        self.user_order_status_filter = "All"
        self.user_order_sort_by = "Newest"
        self.user_order_page = 1
        self.shop_active_tab = "catalog"
        self.mobile_cart_open = False
        self.show_product_modal = False
        self.show_receipt_modal = False
        self.cart_qty_changed_ids = []
        self.cart_price_changed_ids = []
        self.has_loaded_cart = False
        self.is_loading_cart = False
        self.has_loaded_orders = False
        self.is_loading_orders = False
        self._loaded_for_user_id = ""

    def toggle_mobile_cart(self) -> None:
        self.mobile_cart_open = not self.mobile_cart_open

    def close_mobile_cart(self) -> None:
        self.mobile_cart_open = False

    def set_checkout_notes(self, notes: str) -> None:
        self.checkout_notes = notes

    def set_delivery_location(self, loc: str) -> None:
        self.delivery_location = loc

    def set_payment_method(self, method: str) -> None:
        self.payment_method = "Cash on Delivery (COD)"

    # -----------------------------------------------------------------------
    # Cart Manipulation Event Handlers
    # -----------------------------------------------------------------------

    async def add_to_cart(self, item: InventoryItem):
        if not item["is_active"] or item["is_trashed"]:
            yield rx.toast.error(f"'{item['name']}' is unavailable.")
            return
        if item["stock"] <= 0:
            yield rx.toast.error(f"'{item['name']}' is sold out.")
            return

        updated_cart: list[CartItem] = []
        found = False
        for c in self.cart_items:
            if c["item_id"] == item["id"]:
                found = True
                if c["quantity"] + 1 > item["stock"]:
                    yield rx.toast.warning(f"Max stock ({item['stock']}) reached.")
                    return
                new_qty = c["quantity"] + 1
                new_sub = round(new_qty * item["price"], 2)
                updated_cart.append(
                    CartItem(
                        item_id=c["item_id"],
                        sku=c["sku"],
                        name=c["name"],
                        category=c["category"],
                        image_url=item["image_url"],
                        unit_price=item["price"],
                        unit_price_fmt=item["price_fmt"],
                        quantity=new_qty,
                        max_stock=item["stock"],
                        subtotal=new_sub,
                        subtotal_fmt=f"₱{new_sub:,.2f}",
                    )
                )
            else:
                updated_cart.append(c)

        if not found:
            sub = round(item["price"], 2)
            updated_cart.append(
                CartItem(
                    item_id=item["id"],
                    sku=item["sku"],
                    name=item["name"],
                    category=item["category"],
                    image_url=item["image_url"],
                    unit_price=item["price"],
                    unit_price_fmt=item["price_fmt"],
                    quantity=1,
                    max_stock=item["stock"],
                    subtotal=sub,
                    subtotal_fmt=f"₱{sub:,.2f}",
                )
            )

        self.cart_items = updated_cart
        self.has_loaded_cart = True
        self.cart_qty_changed_ids = [item["id"]]
        self.cart_price_changed_ids = [item["id"]]
        # Optimistic immediate UI update (0ms perceived delay)
        yield
        fade_nonce = await self._broadcast_user_cart(
            f"Cart updated: {item['name']}", focus_item_id=item["id"]
        )
        yield [
            rx.toast.success(f"Added {item['name']} to cart"),
            InventoryState.fade_focused_highlights(fade_nonce),
        ]

    async def update_cart_quantity(self, item_id: int, delta: int):
        updated_cart: list[CartItem] = []

        for c in self.cart_items:
            if c["item_id"] == item_id:
                new_qty = c["quantity"] + delta
                if new_qty <= 0:
                    continue
                if new_qty > c["max_stock"]:
                    yield rx.toast.warning(f"Only {c['max_stock']} available.")
                    return
                new_sub = round(new_qty * c["unit_price"], 2)
                updated_cart.append(
                    CartItem(
                        item_id=c["item_id"],
                        sku=c["sku"],
                        name=c["name"],
                        category=c["category"],
                        image_url=c["image_url"],
                        unit_price=c["unit_price"],
                        unit_price_fmt=c["unit_price_fmt"],
                        quantity=new_qty,
                        max_stock=c["max_stock"],
                        subtotal=new_sub,
                        subtotal_fmt=f"₱{new_sub:,.2f}",
                    )
                )
            else:
                updated_cart.append(c)

        self.cart_items = updated_cart
        self.cart_qty_changed_ids = [item_id]
        self.cart_price_changed_ids = [item_id]
        # Optimistic immediate UI update
        yield
        fade_nonce = await self._broadcast_user_cart(
            "Cart quantities updated", focus_item_id=item_id
        )
        yield [
            rx.toast.info("Cart updated"),
            InventoryState.fade_focused_highlights(fade_nonce),
        ]

    async def remove_from_cart(self, item_id: int):
        self.cart_items = [c for c in self.cart_items if c["item_id"] != item_id]
        yield
        await self._broadcast_user_cart("Item removed from cart")
        yield rx.toast.info("Item removed")

    async def clear_cart(self):
        self.cart_items = []
        self.checkout_notes = ""
        yield
        await self._broadcast_user_cart("Cart cleared")
        yield rx.toast.info("Cart cleared")

    def sync_with_live_inventory(self, fresh_items: list[InventoryItem]) -> str:
        """Keep cart items AND open product detail modal synchronized with live stock, prices, and archive status."""
        by_id = {i["id"]: i for i in fresh_items}
        notice = ""

        # 1. Keep open Product Detail Modal synchronized (close if archived/deleted, clamp qty if stock dropped)
        if self.show_product_modal and self.selected_product["id"] > 0:
            live_sel = by_id.get(self.selected_product["id"])
            if not live_sel or not live_sel["is_active"] or live_sel["is_trashed"]:
                self.show_product_modal = False
                notice = f"'{self.selected_product['name']}' was archived or removed from store."
            else:
                self.selected_product = live_sel
                if live_sel["stock"] <= 0:
                    self.detail_quantity = 1
                elif self.detail_quantity > live_sel["stock"]:
                    self.detail_quantity = live_sel["stock"]

        # 2. Keep active Cart synchronized (remove archived/deleted/out-of-stock items, clamp qty, update prices)
        if not self.cart_items:
            return notice

        synced_cart: list[CartItem] = []
        removed_names: list[str] = []
        for c in self.cart_items:
            live = by_id.get(c["item_id"])
            if not live or not live["is_active"] or live["is_trashed"] or live["stock"] <= 0:
                removed_names.append(c["name"])
                continue
            clamped_qty = min(c["quantity"], live["stock"])
            new_sub = round(clamped_qty * live["price"], 2)
            synced_cart.append(
                CartItem(
                    item_id=live["id"],
                    sku=live["sku"],
                    name=live["name"],
                    category=live["category"],
                    image_url=live["image_url"],
                    unit_price=live["price"],
                    unit_price_fmt=live["price_fmt"],
                    quantity=clamped_qty,
                    max_stock=live["stock"],
                    subtotal=new_sub,
                    subtotal_fmt=f"₱{new_sub:,.2f}",
                )
            )
        self.cart_items = synced_cart
        if removed_names:
            notice = f"Cart updated: removed unavailable/archived item ({', '.join(removed_names[:2])})."
        return notice

    async def cancel_user_order(self, order_id: int):
        """Allow shopper to cancel their own Pending order and automatically restore stock in <0.5s."""
        auth = await self.get_state(AuthState)
        if not auth.is_authenticated or not auth.current_user_id:
            yield rx.toast.error("Please sign in first.")
            return

        target_order = next((o for o in self.user_orders if o["id"] == order_id), None)
        if not target_order:
            yield rx.toast.error("Order not found.")
            return
        if target_order["status"] != "Pending":
            yield rx.toast.warning("Only Pending orders can be cancelled.")
            return

        self.is_cancelling_order = True
        self.cancelling_order_id = order_id
        yield

        ok, msg = await asyncio.to_thread(update_order_status_in_db, order_id, "Cancelled")
        self.is_cancelling_order = False
        self.cancelling_order_id = 0
        if not ok:
            yield rx.toast.error(msg)
            return

        inv = await self.get_state(InventoryState)
        prev_items = list(inv.items)
        fresh_items, fresh_orders = await inv.async_refresh_from_postgrest()
        s_ids, t_ids, _, _, _ = inv._diff_item_fields(prev_items, fresh_items)
        self.user_orders = [
            o for o in fresh_orders if o["user_id"] == auth.current_user_id and not o["is_trashed"]
        ]
        fade_nonce = inv._apply_field_highlights(
            stock_ids=s_ids,
            tag_ids=t_ids,
            order_status_ids=[order_id],
        )
        broadcast_live_update(items=fresh_items, orders=fresh_orders)
        yield [
            rx.toast.info(msg),
            InventoryState.fade_focused_highlights(fade_nonce),
        ]

    async def confirm_order_received(self, order_id: int):
        """Allow shopper to confirm COD delivery received (Processing -> Completed) with instant sync."""
        auth = await self.get_state(AuthState)
        if not auth.is_authenticated or not auth.current_user_id:
            yield rx.toast.error("Please sign in first.")
            return

        target_order = next((o for o in self.user_orders if o["id"] == order_id), None)
        if not target_order:
            yield rx.toast.error("Order not found.")
            return
        if target_order["status"] != "Processing":
            yield rx.toast.warning("Only Preparing/Processing orders can be marked received.")
            return

        self.completing_order_id = order_id
        yield

        ok, msg = await asyncio.to_thread(update_order_status_in_db, order_id, "Completed")
        self.completing_order_id = 0
        if not ok:
            yield rx.toast.error(msg)
            return

        inv = await self.get_state(InventoryState)
        fresh_items, fresh_orders = await inv.async_refresh_from_postgrest()
        self.user_orders = [
            o for o in fresh_orders if o["user_id"] == auth.current_user_id and not o["is_trashed"]
        ]
        updated_rec = next((o for o in self.user_orders if o["id"] == order_id), None)
        if updated_rec and self.show_receipt_modal and self.receipt_order["id"] == order_id:
            self.receipt_order = updated_rec
        fade_nonce = inv._apply_field_highlights(order_status_ids=[order_id])
        broadcast_live_update(items=fresh_items, orders=fresh_orders)
        yield [
            rx.toast.success(f"Order {target_order['order_number']} marked Delivered!"),
            InventoryState.fade_focused_highlights(fade_nonce),
        ]

    # -----------------------------------------------------------------------
    # Checkout & Order History
    # -----------------------------------------------------------------------

    async def reorder_from_past_order(self, order_id: int):
        """Re-add all available active items from a past order back into the cart."""
        inv = await self.get_state(InventoryState)
        lines = await asyncio.to_thread(fetch_order_items_for_reorder, order_id)
        if not lines:
            return rx.toast.warning("No items found for this order.")

        by_id = {i["id"]: i for i in inv.items}
        updated_cart = list(self.cart_items)
        added_count = 0
        skipped_count = 0

        for iid, qty in lines:
            live = by_id.get(iid)
            if not live or not live["is_active"] or live["is_trashed"] or live["stock"] <= 0:
                skipped_count += 1
                continue
            existing = next((c for c in updated_cart if c["item_id"] == iid), None)
            if existing:
                new_qty = min(live["stock"], existing["quantity"] + qty)
                sub = round(new_qty * live["price"], 2)
                updated_cart = [
                    CartItem(
                        item_id=live["id"],
                        sku=live["sku"],
                        name=live["name"],
                        category=live["category"],
                        image_url=live["image_url"],
                        unit_price=live["price"],
                        unit_price_fmt=live["price_fmt"],
                        quantity=new_qty,
                        max_stock=live["stock"],
                        subtotal=sub,
                        subtotal_fmt=f"₱{sub:,.2f}",
                    )
                    if c["item_id"] == iid
                    else c
                    for c in updated_cart
                ]
            else:
                add_qty = min(live["stock"], qty)
                sub = round(add_qty * live["price"], 2)
                updated_cart.append(
                    CartItem(
                        item_id=live["id"],
                        sku=live["sku"],
                        name=live["name"],
                        category=live["category"],
                        image_url=live["image_url"],
                        unit_price=live["price"],
                        unit_price_fmt=live["price_fmt"],
                        quantity=add_qty,
                        max_stock=live["stock"],
                        subtotal=sub,
                        subtotal_fmt=f"₱{sub:,.2f}",
                    )
                )
            added_count += 1

        if added_count == 0:
            return rx.toast.warning("Items from this order are out of stock or archived.")

        self.cart_items = updated_cart
        await self._broadcast_user_cart("Reordered items into cart")
        if skipped_count:
            return rx.toast.info(
                f"Added {added_count} item(s) to cart ({skipped_count} unavailable)."
            )
        return rx.toast.success(f"Added {added_count} item(s) back to your cart.")

    async def load_shop_session(self):
        """Unified parallel loader for `/shop`: fetches catalog, user orders & saved DB cart in 1 batch."""
        auth = await self.get_state(AuthState)
        inv = await self.get_state(InventoryState)
        if not auth.is_authenticated or not auth.current_user_id:
            self.user_orders = []
            self.cart_items = []
            self._loaded_for_user_id = ""
            self.has_loaded_cart = True
            self.has_loaded_orders = True
            self.is_loading_cart = False
            self.is_loading_orders = False
            return

        if self._loaded_for_user_id != auth.current_user_id:
            self.cart_items = []
            self.user_orders = []
            self.has_loaded_cart = False
            self.has_loaded_orders = False
            self._loaded_for_user_id = auth.current_user_id

        if auth.current_delivery_location and not self.delivery_location:
            self.delivery_location = auth.current_delivery_location
        self.payment_method = "Cash on Delivery (COD)"

        inv.shop_visible_count = SHOP_ENDLESS_BATCH_SIZE
        needs_yield = False
        if not inv.has_loaded_data:
            inv.is_loading = True
            needs_yield = True
        if not self.has_loaded_cart:
            self.is_loading_cart = True
            needs_yield = True
        if not self.has_loaded_orders:
            self.is_loading_orders = True
            needs_yield = True
        if needs_yield:
            yield

        start_ver = self._cart_mutation_version
        fresh_items, orders_list, (cart_pairs, cart_ok) = await asyncio.gather(
            asyncio.to_thread(fetch_inventory_items),
            asyncio.to_thread(fetch_orders, auth.current_user_id),
            asyncio.to_thread(fetch_user_cart_pairs_from_db, auth.current_user_id),
        )

        inv.items = fresh_items
        inv.has_loaded_data = True
        inv.is_loading = False
        seed_sync_cache(items=fresh_items)
        inv._clamp_pages()

        self.user_orders = orders_list
        self.has_loaded_orders = True
        self.is_loading_orders = False

        if self._cart_mutation_version == start_ver:
            if cart_ok:
                self.cart_items = hydrate_cart_pairs(cart_pairs, fresh_items)
            elif not self.cart_items:
                cached_cart = get_cached_user_cart(auth.current_user_id)
                if cached_cart:
                    self.cart_items = cached_cart
            if self.cart_items and fresh_items:
                self.sync_with_live_inventory(fresh_items)
        self.has_loaded_cart = True
        self.is_loading_cart = False

    async def load_user_orders(self):
        auth = await self.get_state(AuthState)
        if auth.is_authenticated and auth.current_user_id:
            if self._loaded_for_user_id != auth.current_user_id:
                self.cart_items = []
                self.user_orders = []
                self.has_loaded_cart = False
                self.has_loaded_orders = False
                self._loaded_for_user_id = auth.current_user_id
            if not self.has_loaded_orders:
                self.is_loading_orders = True
                yield
            if auth.current_delivery_location and not self.delivery_location:
                self.delivery_location = auth.current_delivery_location
            self.payment_method = "Cash on Delivery (COD)"
            start_ver = self._cart_mutation_version
            inv = await self.get_state(InventoryState)
            live_catalog = list(inv.items) if inv.items else None
            orders_list, (db_cart, db_ok) = await asyncio.gather(
                asyncio.to_thread(fetch_orders, auth.current_user_id),
                asyncio.to_thread(fetch_user_cart_from_db, auth.current_user_id, live_catalog),
            )
            self.user_orders = orders_list
            self.has_loaded_orders = True
            self.is_loading_orders = False
            if self._cart_mutation_version == start_ver:
                if db_ok:
                    self.cart_items = db_cart
                elif not self.cart_items:
                    cached_cart = get_cached_user_cart(auth.current_user_id)
                    if cached_cart:
                        self.cart_items = cached_cart
                if self.cart_items and inv.items:
                    self.sync_with_live_inventory(inv.items)
            self.has_loaded_cart = True
            self.is_loading_cart = False
        else:
            self.user_orders = []
            self.cart_items = []
            self._loaded_for_user_id = ""
            self.has_loaded_cart = True
            self.has_loaded_orders = True
            self.is_loading_cart = False
            self.is_loading_orders = False

    async def submit_checkout(self, form_data: dict[str, str] | None = None):
        if self.is_checking_out:
            return
        if isinstance(form_data, dict):
            if "delivery_location" in form_data:
                self.delivery_location = str(form_data.get("delivery_location") or "")
            if "checkout_notes" in form_data:
                self.checkout_notes = str(form_data.get("checkout_notes") or "")

        auth = await self.get_state(AuthState)
        if not auth.is_authenticated or not auth.current_user_id:
            yield rx.toast.error("Please sign in to checkout.")
            return

        if not self.cart_items:
            yield rx.toast.warning("Your cart is empty.")
            return

        chk_ok, chk_retry = CHECKOUT_RATE_LIMITER.hit(f"uid:{auth.current_user_id}")
        if not chk_ok:
            wait_str = format_retry_duration(chk_retry)
            yield rx.toast.error(f"Too many orders placed recently. Try again in {wait_str}.")
            return

        active_location = self.delivery_location.strip() or auth.current_delivery_location.strip()
        if not active_location:
            auth.open_onboarding_modal()
            yield rx.toast.warning("Please enter your Delivery Location & confirm Cash on Delivery first.")
            return

        self.is_checking_out = True
        yield

        # Persist updated delivery location to user profile as well
        if active_location != auth.current_delivery_location:
            await asyncio.to_thread(
                save_user_onboarding_in_db,
                auth.current_user_id,
                active_location,
                "Cash on Delivery (COD)",
            )
            auth.current_delivery_location = active_location
        self.delivery_location = active_location
        self.payment_method = "Cash on Delivery (COD)"

        user_rec = UserRecord(
            id=auth.current_user_id,
            username=auth.current_username,
            email=auth.current_email,
            full_name=auth.current_full_name,
            role=auth.current_role,
            is_active=True,
            delivery_location=active_location,
            payment_method="Cash on Delivery (COD)",
            onboarding_completed=True,
            created_at="",
        )

        created_order, msg = await asyncio.to_thread(
            process_checkout_order,
            user_rec,
            self.cart_items,
            self.checkout_notes,
            active_location,
            "Cash on Delivery (COD)",
        )
        self.is_checking_out = False

        if not created_order:
            inv = await self.get_state(InventoryState)
            fresh_items, fresh_orders = await inv.async_refresh_from_postgrest()
            self.sync_with_live_inventory(fresh_items)
            broadcast_live_update(items=fresh_items, orders=fresh_orders)
            yield rx.toast.error(msg)
            return

        self._cart_mutation_version += 1
        self.cart_items = []
        self.checkout_notes = ""
        self.mobile_cart_open = False
        self.last_completed_order_number = created_order["order_number"]
        self.receipt_order = created_order
        self.show_receipt_modal = True

        # Clear shopper's persisted unchecked-out cart in Supabase upon successful checkout
        await asyncio.to_thread(
            save_user_cart_in_db, auth.current_user_id, [], auth.current_username
        )

        inv = await self.get_state(InventoryState)
        prev_items = list(inv.items)
        fresh_items, fresh_orders = await inv.async_refresh_from_postgrest()
        s_ids, t_ids, _, _, _ = inv._diff_item_fields(prev_items, fresh_items)
        self.user_orders = [
            o for o in fresh_orders if o["user_id"] == auth.current_user_id and not o["is_trashed"]
        ]
        fade_nonce = inv._apply_field_highlights(
            stock_ids=s_ids,
            tag_ids=t_ids,
            order_status_ids=[created_order["id"]],
        )
        broadcast_live_update(
            items=fresh_items,
            orders=fresh_orders,
            user_id=auth.current_user_id,
            delivery_location=active_location,
            user_cart=[],
        )

        yield [
            rx.toast.success(f"{msg} (Cash on Delivery to {active_location})"),
            InventoryState.fade_focused_highlights(fade_nonce),
        ]
