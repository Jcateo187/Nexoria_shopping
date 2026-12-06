"""Admin Inventory CRUD, Marketing Carousel, Endless Scroll, Pagination, and WebSocket Sync State."""

from __future__ import annotations

import asyncio
import math

import reflex as rx

from it_elective_project.models import InventoryItem, OrderRecord
from it_elective_project.services.supabase_client import (
    DEFAULT_CATEGORY_IMAGES,
    FALLBACK_IMAGE_URL,
    create_inventory_item,
    delete_inventory_item,
    delete_order_in_db,
    fetch_inventory_items,
    fetch_orders,
    format_inventory_item,
    update_inventory_item,
    update_order_status_in_db,
)
from it_elective_project.state.auth_state import AuthState
from it_elective_project.state.sync_bus import bump_sync_version, get_sync_state

CATEGORIES: list[str] = [
    "All",
    "Electronics",
    "Peripherals",
    "Networking",
    "Storage",
    "Accessories",
]

INV_PAGE_SIZE: int = 6
ADMIN_ORDER_PAGE_SIZE: int = 5
# 5 rows x 3 columns = 15 items per endless scroll batch
SHOP_ENDLESS_BATCH_SIZE: int = 15

PROMO_SLIDES: list[dict[str, str]] = [
    {
        "tag": "NEXORIA MEGA SALE",
        "badge": "UP TO 50% OFF",
        "title": "11.11 Mega Tech & Gadgets Flash Sale",
        "subtitle": "Claim ₱1,500 off vouchers + Free instant campus delivery on top Electronics!",
        "cta": "Shop Electronics Deals",
        "category": "Electronics",
        "image": "https://images.unsplash.com/photo-1550745165-9bc0b252726f?auto=format&fit=crop&w=1400&q=80",
        "gradient": "linear-gradient(90deg, rgba(11,15,26,0.94) 0%, rgba(99,102,241,0.58) 60%, rgba(11,15,26,0.3) 100%)",
    },
    {
        "tag": "CREATOR GEAR PROMO",
        "badge": "FLASH VOUCHER",
        "title": "Pro Esports Peripherals & Streamer Gear",
        "subtitle": "Wireless mechanical keyboards, 240Hz OLED monitors & studio mics on promo.",
        "cta": "Explore Peripherals",
        "category": "Peripherals",
        "image": "https://images.unsplash.com/photo-1542751371-adc38448a05e?auto=format&fit=crop&w=1400&q=80",
        "gradient": "linear-gradient(90deg, rgba(11,15,26,0.94) 0%, rgba(16,185,129,0.50) 60%, rgba(11,15,26,0.3) 100%)",
    },
    {
        "tag": "SUPER BRAND DAY",
        "badge": "EXTRA 20% OFF",
        "title": "Next-Gen NVMe & Portable SSD Blowout",
        "subtitle": "Blazing 2,000MB/s rugged storage drives and SDXC cards at lowest prices.",
        "cta": "Shop Storage Promo",
        "category": "Storage",
        "image": "https://images.unsplash.com/photo-1526374965328-7f61d4dc18c5?auto=format&fit=crop&w=1400&q=80",
        "gradient": "linear-gradient(90deg, rgba(11,15,26,0.94) 0%, rgba(139,92,246,0.55) 60%, rgba(11,15,26,0.3) 100%)",
    },
    {
        "tag": "PAYDAY SPECIAL",
        "badge": "FREE SHIPPING",
        "title": "Wi-Fi 7 Mesh & 140W GaN Fast Chargers",
        "subtitle": "Upgrade your desk setup with Thunderbolt 4 docks and tri-band Wi-Fi 7 routers.",
        "cta": "View Accessories",
        "category": "Accessories",
        "image": "https://images.unsplash.com/photo-1518770660439-4636190af475?auto=format&fit=crop&w=1400&q=80",
        "gradient": "linear-gradient(90deg, rgba(11,15,26,0.94) 0%, rgba(245,158,11,0.52) 60%, rgba(11,15,26,0.3) 100%)",
    },
]


class InventoryState(rx.State):
    """Manages inventory CRUD, promo carousel, endless scrolling feed, pagination, and WebSocket sync."""

    items: list[InventoryItem] = []
    all_orders: list[OrderRecord] = []
    is_loading: bool = False

    # Admin view tab ("inventory" | "orders") & mobile drawer state
    admin_active_tab: str = "inventory"
    mobile_nav_open: bool = False

    # Filtering & Search state
    search_query: str = ""
    selected_category: str = "All"
    selected_stock_filter: str = "All"
    order_status_filter: str = "All"

    # Marketing Promo Carousel state
    promo_slide_index: int = 0

    # Endless scrolling state for Nexoria Store (5 rows = 15 cards per batch)
    shop_visible_count: int = SHOP_ENDLESS_BATCH_SIZE
    is_loading_more_shop: bool = False

    # Pagination state for Admin Inventory and Admin Orders
    inv_page: int = 1
    admin_order_page: int = 1

    # Add / Edit Item Modal state
    show_item_modal: bool = False
    is_edit_mode: bool = False
    editing_item_id: int = 0
    form_sku: str = ""
    form_name: str = ""
    form_category: str = "Electronics"
    form_description: str = ""
    form_image_url: str = ""
    form_image_filename: str = ""
    is_uploading_image: bool = False
    form_price: str = "99.00"
    form_stock: str = "20"
    form_low_threshold: str = "10"
    form_over_threshold: str = "50"
    form_is_active: bool = True
    form_error: str = ""

    # Delete confirmation modal state
    show_delete_modal: bool = False
    deleting_item_id: int = 0
    deleting_item_name: str = ""
    deleting_item_sku: str = ""
    is_saving_item: bool = False
    is_deleting_item: bool = False
    is_mutating: bool = False

    # Internal WebSocket sync revision
    local_sync_version: int = 0
    watcher_running: bool = False
    watcher_generation: int = 0

    # -----------------------------------------------------------------------
    # Marketing Carousel Computed Vars & Controls
    # -----------------------------------------------------------------------

    @rx.var
    def current_promo(self) -> dict[str, str]:
        idx = self.promo_slide_index % len(PROMO_SLIDES)
        return PROMO_SLIDES[idx]

    def next_promo_slide(self) -> None:
        self.promo_slide_index = (self.promo_slide_index + 1) % len(PROMO_SLIDES)

    def prev_promo_slide(self) -> None:
        self.promo_slide_index = (self.promo_slide_index - 1) % len(PROMO_SLIDES)

    def set_promo_slide(self, idx: int) -> None:
        self.promo_slide_index = idx % len(PROMO_SLIDES)

    def apply_promo_category(self) -> rx.event.EventSpec:
        cat = self.current_promo.get("category", "All")
        self.selected_category = cat
        self.shop_visible_count = SHOP_ENDLESS_BATCH_SIZE
        return rx.toast.info(f"Showing {cat} promo deals!")

    # -----------------------------------------------------------------------
    # Filtered, Endless Scroll & Paginated Computed Vars
    # -----------------------------------------------------------------------

    @rx.var
    def filtered_items(self) -> list[InventoryItem]:
        q = self.search_query.strip().lower()
        cat = self.selected_category
        s_filter = self.selected_stock_filter

        result: list[InventoryItem] = []
        for item in self.items:
            if cat != "All" and item["category"] != cat:
                continue
            if s_filter != "All" and item["stock_tag"] != s_filter:
                continue
            if q and (
                q not in item["name"].lower()
                and q not in item["sku"].lower()
                and q not in item["description"].lower()
                and q not in item["category"].lower()
            ):
                continue
            result.append(item)
        return result

    @rx.var
    def inv_total_pages(self) -> int:
        total = len(self.filtered_items)
        return max(1, math.ceil(total / INV_PAGE_SIZE))

    @rx.var
    def paginated_filtered_items(self) -> list[InventoryItem]:
        page = max(1, min(self.inv_page, self.inv_total_pages))
        start = (page - 1) * INV_PAGE_SIZE
        return self.filtered_items[start : start + INV_PAGE_SIZE]

    @rx.var
    def active_shop_items(self) -> list[InventoryItem]:
        q = self.search_query.strip().lower()
        cat = self.selected_category
        s_filter = self.selected_stock_filter

        result: list[InventoryItem] = []
        for item in self.items:
            if not item["is_active"]:
                continue
            if cat != "All" and item["category"] != cat:
                continue
            if s_filter != "All" and item["stock_tag"] != s_filter:
                continue
            if q and (
                q not in item["name"].lower()
                and q not in item["sku"].lower()
                and q not in item["description"].lower()
            ):
                continue
            result.append(item)
        return result

    @rx.var
    def endless_shop_items(self) -> list[InventoryItem]:
        """Return endless stream of Nexoria Store items in batches of 5 rows (15 cards)."""
        base = self.active_shop_items
        if not base:
            return []
        target_count = max(SHOP_ENDLESS_BATCH_SIZE, self.shop_visible_count)
        feed: list[InventoryItem] = []
        idx = 0
        while len(feed) < target_count:
            src = base[idx % len(base)]
            feed.append(src)
            idx += 1
        return feed

    @rx.var
    def filtered_admin_orders(self) -> list[OrderRecord]:
        if self.order_status_filter == "All":
            return self.all_orders
        return [o for o in self.all_orders if o["status"] == self.order_status_filter]

    @rx.var
    def admin_order_total_pages(self) -> int:
        total = len(self.filtered_admin_orders)
        return max(1, math.ceil(total / ADMIN_ORDER_PAGE_SIZE))

    @rx.var
    def paginated_admin_orders(self) -> list[OrderRecord]:
        page = max(1, min(self.admin_order_page, self.admin_order_total_pages))
        start = (page - 1) * ADMIN_ORDER_PAGE_SIZE
        return self.filtered_admin_orders[start : start + ADMIN_ORDER_PAGE_SIZE]

    # -----------------------------------------------------------------------
    # KPI Computed Vars
    # -----------------------------------------------------------------------

    @rx.var
    def total_sku_count(self) -> int:
        return len(self.items)

    @rx.var
    def total_units_in_stock(self) -> int:
        return sum(i["stock"] for i in self.items)

    @rx.var
    def total_inventory_value_fmt(self) -> str:
        total_val = sum(i["price"] * i["stock"] for i in self.items)
        return f"₱{total_val:,.2f}"

    @rx.var
    def low_stock_count(self) -> int:
        return sum(1 for i in self.items if i["stock_tag"] in ("Low Stock", "Out of Stock"))

    @rx.var
    def over_stock_count(self) -> int:
        return sum(1 for i in self.items if i["stock_tag"] == "Over-Stock")

    @rx.var
    def total_orders_count(self) -> int:
        return len(self.all_orders)

    @rx.var
    def pending_orders_count(self) -> int:
        return sum(1 for o in self.all_orders if o["status"] == "Pending")

    @rx.var
    def total_revenue_fmt(self) -> str:
        rev = sum(o["total_amount"] for o in self.all_orders if o["status"] != "Cancelled")
        return f"₱{rev:,.2f}"

    # -----------------------------------------------------------------------
    # Endless Scroll & Pagination Event Handlers
    # -----------------------------------------------------------------------

    async def load_more_for_you_items(self) -> None:
        """Triggered when user scrolls past 5 rows; displays loading state and appends 5 more rows."""
        if self.is_loading_more_shop or not self.active_shop_items:
            return
        self.is_loading_more_shop = True
        yield
        await asyncio.sleep(0.95)
        self.shop_visible_count += SHOP_ENDLESS_BATCH_SIZE
        self.is_loading_more_shop = False

    def next_inv_page(self) -> None:
        if self.inv_page < self.inv_total_pages:
            self.inv_page += 1

    def prev_inv_page(self) -> None:
        if self.inv_page > 1:
            self.inv_page -= 1

    def next_admin_order_page(self) -> None:
        if self.admin_order_page < self.admin_order_total_pages:
            self.admin_order_page += 1

    def prev_admin_order_page(self) -> None:
        if self.admin_order_page > 1:
            self.admin_order_page -= 1

    def set_admin_active_tab(self, tab: str) -> None:
        self.admin_active_tab = tab
        self.mobile_nav_open = False

    def toggle_mobile_nav(self) -> None:
        self.mobile_nav_open = not self.mobile_nav_open

    def close_mobile_nav(self) -> None:
        self.mobile_nav_open = False

    def set_search_query(self, val: str) -> None:
        self.search_query = val
        self.inv_page = 1
        self.shop_visible_count = SHOP_ENDLESS_BATCH_SIZE

    def set_selected_category(self, val: str) -> None:
        self.selected_category = val
        self.inv_page = 1
        self.shop_visible_count = SHOP_ENDLESS_BATCH_SIZE

    def set_selected_stock_filter(self, val: str) -> None:
        self.selected_stock_filter = val
        self.inv_page = 1
        self.shop_visible_count = SHOP_ENDLESS_BATCH_SIZE

    def set_order_status_filter(self, val: str) -> None:
        self.order_status_filter = val
        self.admin_order_page = 1

    def reset_filters(self) -> None:
        self.search_query = ""
        self.selected_category = "All"
        self.selected_stock_filter = "All"
        self.inv_page = 1
        self.shop_visible_count = SHOP_ENDLESS_BATCH_SIZE

    # -----------------------------------------------------------------------
    # Form Field Setters
    # -----------------------------------------------------------------------

    def set_form_sku(self, val: str) -> None:
        self.form_sku = val
        self.form_error = ""

    def set_form_name(self, val: str) -> None:
        self.form_name = val
        self.form_error = ""

    def set_form_category(self, val: str) -> None:
        self.form_category = val
        if not self.form_image_url:
            self.form_image_url = DEFAULT_CATEGORY_IMAGES.get(val, FALLBACK_IMAGE_URL)

    def set_form_description(self, val: str) -> None:
        self.form_description = val

    def set_form_image_url(self, val: str) -> None:
        self.form_image_url = val
        self.form_image_filename = "Custom URL" if val.strip() else ""

    def sync_picked_local_image(self):
        """Triggered automatically after the user selects a local image file in File Explorer."""
        self.is_uploading_image = True
        self.form_error = ""
        yield
        yield rx.call_script(
            "window._pickedAdminImage || ''",
            callback=InventoryState.receive_local_image,
        )

    def receive_local_image(self, result: str):
        """Receive base64 Data URL and filename from the local file picker."""
        self.is_uploading_image = False
        raw = str(result or "").strip()
        if not raw or raw == "CANCEL":
            return
        if raw.startswith("OK|"):
            parts = raw.split("|", 2)
            if len(parts) == 3:
                _, fname, data_url = parts
                self.form_image_filename = fname
                self.form_image_url = data_url
                self.form_error = ""
                return rx.toast.success(f"Loaded local image: {fname}")
        err_msg = raw[4:] if raw.startswith("ERR|") else "Could not load the selected image file."
        self.form_error = err_msg
        return rx.toast.error(err_msg)

    def set_form_price(self, val: str) -> None:
        self.form_price = val
        self.form_error = ""

    def set_form_stock(self, val: str) -> None:
        self.form_stock = val
        self.form_error = ""

    def set_form_low_threshold(self, val: str) -> None:
        self.form_low_threshold = val
        self.form_error = ""

    def set_form_over_threshold(self, val: str) -> None:
        self.form_over_threshold = val
        self.form_error = ""

    def set_form_is_active(self, val: bool) -> None:
        self.form_is_active = val

    def set_show_item_modal(self, val: bool) -> None:
        self.show_item_modal = val

    def set_show_delete_modal(self, val: bool) -> None:
        self.show_delete_modal = val

    # -----------------------------------------------------------------------
    # Data Loading & Real-Time WebSocket Sync + Promo Auto-Slide
    # -----------------------------------------------------------------------

    def refresh_from_postgrest(self) -> None:
        self.items = fetch_inventory_items()
        self.all_orders = fetch_orders()
        ver, _, _ = get_sync_state()
        self.local_sync_version = ver

    def load_inventory_and_orders(self) -> None:
        self.is_loading = True
        self.shop_visible_count = SHOP_ENDLESS_BATCH_SIZE
        # Reset watcher flag on page load/refresh so background sync always restarts cleanly
        self.watcher_running = False
        self.watcher_generation += 1
        self.refresh_from_postgrest()
        self.is_loading = False

    @rx.event(background=True)
    async def start_realtime_sync(self) -> None:
        """WebSocket push watcher that keeps Admin & User views in real-time sync across tabs."""
        async with self:
            if self.watcher_running:
                return
            self.watcher_running = True
            my_gen = self.watcher_generation

        try:
            while True:
                await asyncio.sleep(1.2)
                async with self:
                    if not self.watcher_running or self.watcher_generation != my_gen:
                        return
                    current_local_ver = self.local_sync_version

                ver, msg, _ = get_sync_state()
                if ver != current_local_ver:
                    fresh_items = fetch_inventory_items()
                    fresh_orders = fetch_orders()
                    async with self:
                        if not self.is_loading:
                            self.items = fresh_items
                            self.all_orders = fresh_orders
                            self.local_sync_version = ver

                        # Also keep CartState (cart items & user orders) synchronized in real time
                        from it_elective_project.state.cart_state import CartState

                        cart_state = await self.get_state(CartState)
                        cart_state.sync_with_live_inventory(fresh_items)
                        auth_state = await self.get_state(AuthState)
                        if auth_state.is_authenticated and auth_state.current_user_id:
                            cart_state.user_orders = [
                                o for o in fresh_orders if o["user_id"] == auth_state.current_user_id
                            ]
                    yield rx.toast.info(msg)
        except Exception:
            async with self:
                if self.watcher_generation == my_gen:
                    self.watcher_running = False

    # -----------------------------------------------------------------------
    # Admin Inventory CRUD Operations
    # -----------------------------------------------------------------------

    async def _require_admin(self) -> bool:
        auth = await self.get_state(AuthState)
        return auth.is_authenticated and auth.current_role == "admin"

    def open_create_modal(self) -> None:
        self.is_edit_mode = False
        self.editing_item_id = 0
        self.form_sku = f"NX-{len(self.items) + 1001}"
        self.form_name = ""
        self.form_category = "Electronics"
        self.form_description = ""
        self.form_image_url = DEFAULT_CATEGORY_IMAGES["Electronics"]
        self.form_image_filename = "Default category image"
        self.is_uploading_image = False
        self.form_price = "149.00"
        self.form_stock = "25"
        self.form_low_threshold = "10"
        self.form_over_threshold = "50"
        self.form_is_active = True
        self.form_error = ""
        self.show_item_modal = True

    def open_edit_modal(self, item: InventoryItem) -> None:
        self.is_edit_mode = True
        self.editing_item_id = item["id"]
        self.form_sku = item["sku"]
        self.form_name = item["name"]
        self.form_category = item["category"]
        self.form_description = item["description"]
        self.form_image_url = item["image_url"]
        self.form_image_filename = (
            "Local image file"
            if str(item["image_url"]).startswith("data:image")
            else "Current product image"
        )
        self.is_uploading_image = False
        self.form_price = f"{item['price']:.2f}"
        self.form_stock = str(item["stock"])
        self.form_low_threshold = str(item["low_stock_threshold"])
        self.form_over_threshold = str(item["over_stock_threshold"])
        self.form_is_active = item["is_active"]
        self.form_error = ""
        self.show_item_modal = True

    async def save_inventory_item(self):
        if not await self._require_admin():
            yield rx.toast.error("Admin privileges required.")
            return

        sku = self.form_sku.strip().upper()
        name = self.form_name.strip()
        desc = self.form_description.strip()
        img = self.form_image_url.strip() or DEFAULT_CATEGORY_IMAGES.get(
            self.form_category, FALLBACK_IMAGE_URL
        )

        if not sku or not name:
            self.form_error = "SKU and Item Name are required."
            yield rx.toast.error(self.form_error)
            return

        try:
            price = round(float(self.form_price), 2)
            stock = int(self.form_stock)
            low_th = int(self.form_low_threshold)
            over_th = int(self.form_over_threshold)
        except ValueError:
            self.form_error = "Enter a valid price and integer stock values."
            yield rx.toast.error(self.form_error)
            return

        if price < 0 or stock < 0 or low_th < 0 or over_th <= low_th:
            self.form_error = "Over-Stock threshold must be greater than Low-Stock threshold."
            yield rx.toast.error(self.form_error)
            return

        self.is_saving_item = True
        self.form_error = ""
        yield

        payload = {
            "sku": sku,
            "name": name,
            "category": self.form_category,
            "description": desc,
            "image_url": img,
            "price": price,
            "stock": stock,
            "low_stock_threshold": low_th,
            "over_stock_threshold": over_th,
            "is_active": self.form_is_active,
        }

        if self.is_edit_mode and self.editing_item_id > 0:
            updated, msg = update_inventory_item(self.editing_item_id, payload)
            self.is_saving_item = False
            if not updated and ("Failed" in msg or "conflict" in msg):
                self.form_error = msg
                yield rx.toast.error(msg)
                return
            replacement = updated or format_inventory_item({"id": self.editing_item_id, **payload})
            self.items = [
                replacement if i["id"] == self.editing_item_id else i for i in self.items
            ]
            self.show_item_modal = False
            self.local_sync_version = bump_sync_version(f"Inventory updated: {name}")
            yield rx.toast.success(f"Updated '{name}'.")
        else:
            created, msg = create_inventory_item(payload)
            self.is_saving_item = False
            if not created:
                self.form_error = msg
                yield rx.toast.error(msg)
                return
            self.items = [*self.items, created]
            self.show_item_modal = False
            self.local_sync_version = bump_sync_version(f"New item added: {name}")
            yield rx.toast.success(f"Added '{name}'.")

    async def quick_adjust_stock(self, item_id: int, delta: int):
        if not await self._require_admin():
            yield rx.toast.error("Admin role required.")
            return

        target = next((i for i in self.items if i["id"] == item_id), None)
        if not target:
            yield rx.toast.error("Item not found.")
            return

        new_stock = max(0, target["stock"] + delta)
        # Optimistically update state immediately and yield so UI shows instant response
        optimistic_item = format_inventory_item({**target, "stock": new_stock})
        self.items = [optimistic_item if i["id"] == item_id else i for i in self.items]
        self.is_mutating = True
        yield

        updated, msg = update_inventory_item(item_id, {"stock": new_stock})
        self.is_mutating = False
        if updated is None and "Failed" in msg:
            self.refresh_from_postgrest()
            yield rx.toast.error(msg)
            return

        final_item = updated or optimistic_item
        self.items = [final_item if i["id"] == item_id else i for i in self.items]
        self.local_sync_version = bump_sync_version(f"{target['name']} stock -> {new_stock}")
        yield rx.toast.success(
            f"{target['name']}: {new_stock} in stock ({final_item['stock_tag']})."
        )

    async def toggle_item_active_status(self, item_id: int):
        if not await self._require_admin():
            yield rx.toast.error("Admin role required.")
            return

        target = next((i for i in self.items if i["id"] == item_id), None)
        if not target:
            yield rx.toast.error("Item not found.")
            return

        new_active = not target["is_active"]
        optimistic_item = format_inventory_item({**target, "is_active": new_active})
        self.items = [optimistic_item if i["id"] == item_id else i for i in self.items]
        self.is_mutating = True
        yield

        updated, msg = update_inventory_item(item_id, {"is_active": new_active})
        self.is_mutating = False
        if "Failed" in msg:
            self.refresh_from_postgrest()
            yield rx.toast.error(msg)
            return

        if updated:
            self.items = [updated if i["id"] == item_id else i for i in self.items]
        status_str = "Active" if new_active else "Archived"
        self.local_sync_version = bump_sync_version(f"{target['name']} marked {status_str}")
        yield rx.toast.info(f"'{target['name']}' is now {status_str}.")

    def confirm_delete_item(self, item: InventoryItem) -> None:
        self.deleting_item_id = item["id"]
        self.deleting_item_name = item["name"]
        self.deleting_item_sku = item["sku"]
        self.show_delete_modal = True

    async def execute_delete_item(self):
        if not await self._require_admin():
            yield rx.toast.error("Admin role required.")
            return

        if self.deleting_item_id <= 0:
            self.show_delete_modal = False
            yield rx.toast.warning("No item selected.")
            return

        self.is_deleting_item = True
        yield

        target_id = self.deleting_item_id
        item_name = self.deleting_item_name
        ok, msg = delete_inventory_item(target_id)
        self.is_deleting_item = False
        self.show_delete_modal = False
        self.deleting_item_id = 0

        if not ok:
            yield rx.toast.error(msg)
            return

        self.items = [i for i in self.items if i["id"] != target_id]
        if self.inv_page > self.inv_total_pages:
            self.inv_page = self.inv_total_pages
        self.local_sync_version = bump_sync_version(f"Removed item: {item_name}")
        yield rx.toast.success(f"Deleted '{item_name}'.")

    async def change_order_status(self, order_id: int, new_status: str):
        if not await self._require_admin():
            yield rx.toast.error("Admin role required.")
            return

        self.is_mutating = True
        yield

        ok, msg = update_order_status_in_db(order_id, new_status)
        self.is_mutating = False
        if not ok:
            yield rx.toast.error(msg)
            return

        bump_sync_version(f"Order #{order_id} -> {new_status}")
        self.refresh_from_postgrest()
        yield rx.toast.success(msg)

    async def delete_admin_order(self, order_id: int):
        if not await self._require_admin():
            yield rx.toast.error("Admin role required.")
            return

        self.is_mutating = True
        yield

        ok, msg = delete_order_in_db(order_id)
        self.is_mutating = False
        if not ok:
            yield rx.toast.error(msg)
            return

        bump_sync_version(f"Order #{order_id} deleted")
        self.refresh_from_postgrest()
        if self.admin_order_page > self.admin_order_total_pages:
            self.admin_order_page = self.admin_order_total_pages
        yield rx.toast.success(msg)
