"""User Nexoria Store Cart, Clickable Product Detail Modal, Live Totals, Pagination, and Checkout State."""

from __future__ import annotations

import math

import reflex as rx

from it_elective_project.models import CartItem, InventoryItem, OrderRecord, UserRecord
from it_elective_project.services.supabase_client import (
    fetch_orders,
    process_checkout_order,
    save_user_onboarding_in_db,
    update_order_status_in_db,
)
from it_elective_project.state.auth_state import AuthState
from it_elective_project.state.inventory_state import InventoryState
from it_elective_project.state.sync_bus import bump_sync_version

USER_ORDER_PAGE_SIZE: int = 5


class CartState(rx.State):
    """Manages shopping cart items, clickable product detail modal, checkout, and paginated user orders."""

    cart_items: list[CartItem] = []
    delivery_location: str = ""
    payment_method: str = "Cash on Delivery (COD)"
    checkout_notes: str = ""
    is_checking_out: bool = False
    is_cancelling_order: bool = False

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
        status_label="Active",
        stock_tag="Optimal Stock",
        stock_color="teal",
        updated_at="",
    )
    detail_quantity: int = 1

    # User's personal order history & pagination
    user_orders: list[OrderRecord] = []
    user_order_page: int = 1
    last_completed_order_number: str = ""

    # -----------------------------------------------------------------------
    # Computed Vars for Live Cost Totals & Pagination
    # -----------------------------------------------------------------------

    @rx.var
    def cart_total_items(self) -> int:
        return sum(item["quantity"] for item in self.cart_items)

    @rx.var
    def cart_distinct_count(self) -> int:
        return len(self.cart_items)

    @rx.var
    def cart_subtotal(self) -> float:
        return round(sum(item["subtotal"] for item in self.cart_items), 2)

    @rx.var
    def cart_subtotal_fmt(self) -> str:
        return f"₱{self.cart_subtotal:,.2f}"

    @rx.var
    def cart_grand_total_fmt(self) -> str:
        return f"₱{self.cart_subtotal:,.2f}"

    @rx.var
    def is_cart_empty(self) -> bool:
        return len(self.cart_items) == 0

    @rx.var
    def detail_subtotal_fmt(self) -> str:
        sub = round(self.selected_product["price"] * self.detail_quantity, 2)
        return f"₱{sub:,.2f}"

    @rx.var
    def user_order_total_pages(self) -> int:
        total = len(self.user_orders)
        return max(1, math.ceil(total / USER_ORDER_PAGE_SIZE))

    @rx.var
    def paginated_user_orders(self) -> list[OrderRecord]:
        page = max(1, min(self.user_order_page, self.user_order_total_pages))
        start = (page - 1) * USER_ORDER_PAGE_SIZE
        return self.user_orders[start : start + USER_ORDER_PAGE_SIZE]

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
        """Open product detail modal with live video for a product featured in a video ad."""
        inv = await self.get_state(InventoryState)
        target = next((i for i in inv.items if i["sku"] == sku), None)
        if not target and inv.items:
            target = inv.items[0]
        if target:
            self.selected_product = target
            self.selected_product_video_url = video_url
            self.detail_quantity = 1
            self.show_product_modal = True
            return rx.toast.info(f"Viewing {target['name']}")
        return rx.toast.warning("Product unavailable.")

    def set_show_product_modal(self, open_val: bool) -> None:
        self.show_product_modal = open_val

    def increment_detail_qty(self) -> None:
        max_s = self.selected_product["stock"]
        if self.detail_quantity < max_s:
            self.detail_quantity += 1

    def decrement_detail_qty(self) -> None:
        if self.detail_quantity > 1:
            self.detail_quantity -= 1

    def add_selected_product_to_cart(self) -> rx.event.EventSpec:
        """Add the currently viewed product with chosen quantity into the cart."""
        item = self.selected_product
        qty_to_add = self.detail_quantity
        if not item["is_active"] or item["stock"] <= 0:
            return rx.toast.error("Product is out of stock.")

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
        self.show_product_modal = False
        return rx.toast.success(f"Added {qty_to_add}x {item['name']} to cart")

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

    def add_to_cart(self, item: InventoryItem) -> rx.event.EventSpec:
        if not item["is_active"]:
            return rx.toast.error(f"'{item['name']}' is unavailable.")
        if item["stock"] <= 0:
            return rx.toast.error(f"'{item['name']}' is sold out.")

        updated_cart: list[CartItem] = []
        found = False
        for c in self.cart_items:
            if c["item_id"] == item["id"]:
                found = True
                if c["quantity"] + 1 > item["stock"]:
                    return rx.toast.warning(f"Max stock ({item['stock']}) reached.")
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
        return rx.toast.success(f"Added {item['name']} to cart")

    def update_cart_quantity(self, item_id: int, delta: int) -> rx.event.EventSpec:
        updated_cart: list[CartItem] = []

        for c in self.cart_items:
            if c["item_id"] == item_id:
                new_qty = c["quantity"] + delta
                if new_qty <= 0:
                    continue
                if new_qty > c["max_stock"]:
                    return rx.toast.warning(f"Only {c['max_stock']} available.")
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
        return rx.toast.info("Cart updated")

    def remove_from_cart(self, item_id: int) -> rx.event.EventSpec:
        self.cart_items = [c for c in self.cart_items if c["item_id"] != item_id]
        return rx.toast.info("Item removed")

    def clear_cart(self) -> rx.event.EventSpec:
        self.cart_items = []
        self.checkout_notes = ""
        return rx.toast.info("Cart cleared")

    def sync_with_live_inventory(self, fresh_items: list[InventoryItem]) -> None:
        """Keep cart items synchronized with live stock, prices, and active status."""
        if not self.cart_items:
            return
        by_id = {i["id"]: i for i in fresh_items}
        synced_cart: list[CartItem] = []
        for c in self.cart_items:
            live = by_id.get(c["item_id"])
            if not live or not live["is_active"] or live["stock"] <= 0:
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

    async def cancel_user_order(self, order_id: int):
        """Allow shopper to cancel their own Pending order and automatically restore stock."""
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
        yield

        ok, msg = update_order_status_in_db(order_id, "Cancelled")
        self.is_cancelling_order = False
        if not ok:
            yield rx.toast.error(msg)
            return

        bump_sync_version(f"Order {target_order['order_number']} cancelled by shopper")
        inv = await self.get_state(InventoryState)
        inv.refresh_from_postgrest()
        self.user_orders = fetch_orders(user_id=auth.current_user_id)
        yield rx.toast.info(msg)

    # -----------------------------------------------------------------------
    # Checkout & Order History
    # -----------------------------------------------------------------------

    async def load_user_orders(self) -> None:
        auth = await self.get_state(AuthState)
        if auth.is_authenticated and auth.current_user_id:
            if auth.current_delivery_location and not self.delivery_location:
                self.delivery_location = auth.current_delivery_location
            self.payment_method = "Cash on Delivery (COD)"
            self.user_orders = fetch_orders(user_id=auth.current_user_id)
        else:
            self.user_orders = []

    async def submit_checkout(self):
        auth = await self.get_state(AuthState)
        if not auth.is_authenticated or not auth.current_user_id:
            yield rx.toast.error("Please sign in to checkout.")
            return

        if not self.cart_items:
            yield rx.toast.warning("Your cart is empty.")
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
            save_user_onboarding_in_db(auth.current_user_id, active_location, "Cash on Delivery (COD)")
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

        created_order, msg = process_checkout_order(
            user=user_rec,
            cart_items=self.cart_items,
            notes=self.checkout_notes,
            delivery_location=active_location,
            payment_method="Cash on Delivery (COD)",
        )
        self.is_checking_out = False

        if not created_order:
            inv = await self.get_state(InventoryState)
            inv.refresh_from_postgrest()
            yield rx.toast.error(msg)
            return

        self.cart_items = []
        self.checkout_notes = ""
        self.mobile_cart_open = False
        self.last_completed_order_number = created_order["order_number"]

        bump_sync_version(
            f"New COD Order {created_order['order_number']} ({created_order['total_amount_fmt']})"
        )

        inv = await self.get_state(InventoryState)
        inv.refresh_from_postgrest()
        self.user_orders = fetch_orders(user_id=auth.current_user_id)

        yield rx.toast.success(f"{msg} (Cash on Delivery to {active_location})")
